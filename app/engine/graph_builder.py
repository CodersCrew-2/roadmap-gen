"""Shared LangGraph StateGraph topology used by every domain planner.

Flow:  plan_nodes ──► build_dependencies ──► enrich_resources ──► format_output
                                                                       │
                                                          (retry once on failure)
                                                                       │
                                                                  plan_nodes
"""

from __future__ import annotations

import logging
from typing import Any, TypedDict

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph

from app.engine.prompts import build_prompt_messages
from app.engine.resource_enricher import enrich_nodes_with_resources
from app.schemas import RoadmapEdge, RoadmapGraph, RoadmapNode

logger = logging.getLogger(__name__)

MAX_RETRIES = 1


# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------

class PlannerState(TypedDict, total=False):
    profile_dict: dict[str, Any]
    domain: str
    prompt_messages: list[dict[str, str]]
    tavily_api_key: str
    graph: RoadmapGraph | None
    error: str | None
    retries: int


# ---------------------------------------------------------------------------
# Node functions
# ---------------------------------------------------------------------------

def _make_plan_nodes(llm: BaseChatModel):
    """Return a node function that calls the LLM with structured output."""

    structured_llm = llm.with_structured_output(RoadmapGraph)

    def plan_nodes(state: PlannerState) -> dict[str, Any]:
        messages = state["prompt_messages"]
        lc_messages = [
            SystemMessage(content=messages[0]["content"]),
            HumanMessage(content=messages[1]["content"]),
        ]
        try:
            result: RoadmapGraph = structured_llm.invoke(lc_messages)
            return {"graph": result, "error": None}
        except Exception as exc:
            logger.warning("LLM call failed: %s", exc)
            return {"graph": None, "error": str(exc)}

    return plan_nodes


def build_dependencies(state: PlannerState) -> dict[str, Any]:
    """Derive edges from node prerequisites and validate consistency."""
    graph = state.get("graph")
    if graph is None:
        return {"error": state.get("error") or "No graph produced by planner node"}

    node_ids = {n.id for n in graph.nodes}
    edges: list[RoadmapEdge] = []
    seen_edges: set[tuple[str, str]] = set()

    for node in graph.nodes:
        valid_prereqs: list[str] = []
        for prereq in node.prerequisites:
            if prereq in node_ids:
                valid_prereqs.append(prereq)
                pair = (prereq, node.id)
                if pair not in seen_edges:
                    edges.append(RoadmapEdge(source=prereq, target=node.id))
                    seen_edges.add(pair)
            else:
                logger.warning(
                    "Dropping invalid prerequisite %r on node %r", prereq, node.id
                )
        node.prerequisites = valid_prereqs

    updated_graph = graph.model_copy(update={"edges": edges})
    return {"graph": updated_graph, "error": None}


def enrich_resources(state: PlannerState) -> dict[str, Any]:
    """Search the web for real learning resources and attach them to nodes."""
    graph = state.get("graph")
    if graph is None:
        return {}

    tavily_key = state.get("tavily_api_key", "")
    if not tavily_key:
        logger.info("No TAVILY_API_KEY configured — skipping resource enrichment")
        return {}

    domain = state.get("domain", "general")
    enriched_nodes = enrich_nodes_with_resources(graph.nodes, domain, tavily_key)
    updated_graph = graph.model_copy(update={"nodes": enriched_nodes})
    return {"graph": updated_graph}


def format_output(state: PlannerState) -> dict[str, Any]:
    """Final validation pass."""
    graph = state.get("graph")
    if graph is None:
        retries = state.get("retries", 0)
        return {"error": state.get("error") or "Missing graph", "retries": retries + 1}

    try:
        RoadmapGraph.model_validate(graph.model_dump())
        return {"graph": graph, "error": None}
    except Exception as exc:
        retries = state.get("retries", 0)
        logger.warning("Validation failed (retry %d): %s", retries, exc)
        return {"graph": None, "error": str(exc), "retries": retries + 1}


def _should_retry(state: PlannerState) -> str:
    if state.get("error") and state.get("retries", 0) <= MAX_RETRIES:
        logger.info("Retrying planner (attempt %d)", state.get("retries", 0))
        return "retry"
    return "done"


# ---------------------------------------------------------------------------
# Graph construction
# ---------------------------------------------------------------------------

def build_planner_graph(llm: BaseChatModel) -> StateGraph:
    """Construct and compile the 4-node planner StateGraph."""
    graph = StateGraph(PlannerState)

    graph.add_node("plan_nodes", _make_plan_nodes(llm))
    graph.add_node("build_dependencies", build_dependencies)
    graph.add_node("enrich_resources", enrich_resources)
    graph.add_node("format_output", format_output)

    graph.add_edge(START, "plan_nodes")
    graph.add_edge("plan_nodes", "build_dependencies")
    graph.add_edge("build_dependencies", "enrich_resources")
    graph.add_edge("enrich_resources", "format_output")
    graph.add_conditional_edges(
        "format_output",
        _should_retry,
        {"retry": "plan_nodes", "done": END},
    )

    return graph.compile()
