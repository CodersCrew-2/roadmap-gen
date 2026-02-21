"""Enriches roadmap nodes with real learning resources via Tavily web search."""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor, as_completed

from tavily import TavilyClient

from app.schemas import Resource, RoadmapNode

logger = logging.getLogger(__name__)

MAX_RESULTS_PER_NODE = 4
MAX_WORKERS = 6

_RESOURCE_TYPE_HINTS: dict[str, str] = {
    "youtube.com": "video",
    "youtu.be": "video",
    "udemy.com": "course",
    "coursera.org": "course",
    "edx.org": "course",
    "khanacademy.org": "course",
    "freecodecamp.org": "article",
    "medium.com": "article",
    "dev.to": "article",
    "docs.": "documentation",
    "documentation": "documentation",
    "wiki": "documentation",
    "github.com": "tool",
    "stackoverflow.com": "community",
    "reddit.com": "community",
    "discord": "community",
    "podcast": "podcast",
    "spotify.com": "podcast",
}


def _guess_resource_type(url: str, title: str) -> str:
    """Best-effort classification of a search result into a ResourceType."""
    combined = (url + " " + title).lower()
    for hint, rtype in _RESOURCE_TYPE_HINTS.items():
        if hint in combined:
            return rtype
    return "article"


def _search_for_node(client: TavilyClient, node: RoadmapNode, domain: str) -> list[Resource]:
    """Run a single Tavily search for one node and return Resource objects."""
    query = f"best resources to learn {node.label} for {domain} {node.difficulty}"
    try:
        response = client.search(
            query=query,
            max_results=MAX_RESULTS_PER_NODE,
            search_depth="basic",
            include_answer=False,
        )
    except Exception as exc:
        logger.warning("Tavily search failed for node %r: %s", node.id, exc)
        return []

    resources: list[Resource] = []
    for result in response.get("results", []):
        url = result.get("url", "")
        title = result.get("title", "")
        if not url or not title:
            continue
        resources.append(
            Resource(
                title=title,
                url=url,
                type=_guess_resource_type(url, title),
                free=True,
            )
        )
    return resources


def enrich_nodes_with_resources(
    nodes: list[RoadmapNode],
    domain: str,
    tavily_api_key: str,
) -> list[RoadmapNode]:
    """Search the web for each node in parallel and attach resources."""
    client = TavilyClient(api_key=tavily_api_key)
    enriched: dict[str, list[Resource]] = {}

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        futures = {
            pool.submit(_search_for_node, client, node, domain): node.id
            for node in nodes
        }
        for future in as_completed(futures):
            node_id = futures[future]
            try:
                enriched[node_id] = future.result()
            except Exception as exc:
                logger.warning("Resource enrichment failed for %r: %s", node_id, exc)
                enriched[node_id] = []

    updated_nodes: list[RoadmapNode] = []
    for node in nodes:
        resources = enriched.get(node.id, [])
        updated_nodes.append(node.model_copy(update={"resources": resources}))

    logger.info(
        "Enriched %d nodes with web resources (total %d resources)",
        len(updated_nodes),
        sum(len(n.resources) for n in updated_nodes),
    )
    return updated_nodes
