"""Top-level orchestrator that wires domain routing, LLM init, and planner execution."""

from __future__ import annotations

import asyncio
import logging
import threading
from collections.abc import AsyncIterator
from typing import Any

from langchain.chat_models import init_chat_model
from langchain_core.language_models import BaseChatModel

from app.config import Settings, get_settings
from app.engine.domain_router import DomainRouter
from app.engine.prompts import build_prompt_messages
from app.schemas import Profile, RoadmapGraph

logger = logging.getLogger(__name__)

_llm_cache: BaseChatModel | None = None

_STEP_LABELS: dict[str, str] = {
    "plan_nodes": "Generating roadmap structure with LLM",
    "build_dependencies": "Validating prerequisites & building edges",
    "enrich_resources": "Searching the web for learning resources",
    "format_output": "Running final validation",
}


def _get_llm(settings: Settings) -> BaseChatModel:
    global _llm_cache
    if _llm_cache is None:
        _llm_cache = init_chat_model(
            model=settings.llm_model,
            model_provider=settings.llm_provider,
            api_key=settings.llm_api_key,
            temperature=settings.llm_temperature,
        )
    return _llm_cache


def _describe_update(node_name: str, state_update: dict[str, Any]) -> str:
    """Build a human-readable completion message from a state update."""
    graph = state_update.get("graph")
    error = state_update.get("error")

    if error:
        return f"Error: {error}"

    if node_name == "plan_nodes" and graph:
        return f"Generated {len(graph.nodes)} nodes"
    if node_name == "build_dependencies" and graph:
        return f"Built {len(graph.edges)} dependency edges"
    if node_name == "enrich_resources" and graph:
        total = sum(len(n.resources) for n in graph.nodes)
        return f"Found {total} resources across {len(graph.nodes)} nodes"
    if node_name == "format_output" and graph:
        return "Validation passed"

    return "Done"


class RoadmapEngine:
    """Stateless engine: resolves domain -> planner -> roadmap graph."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._llm = _get_llm(self._settings)
        self._router = DomainRouter()

    async def generate(self, profile: Profile) -> RoadmapGraph:
        """Generate a roadmap for *profile*, with timeout enforcement."""
        planner_cls = self._router.resolve(profile.domain)
        planner = planner_cls(llm=self._llm)

        timeout = self._settings.request_timeout_seconds
        logger.info(
            "Generating roadmap | domain=%s goal=%r timeout=%ds",
            profile.domain,
            profile.goal,
            timeout,
        )

        try:
            graph = await asyncio.wait_for(
                asyncio.to_thread(planner.build_graph, profile),
                timeout=timeout,
            )
        except asyncio.TimeoutError:
            raise TimeoutError(
                f"Roadmap generation timed out after {timeout}s"
            )

        logger.info(
            "Roadmap generated | nodes=%d edges=%d",
            len(graph.nodes),
            len(graph.edges),
        )
        return graph

    async def generate_stream(self, profile: Profile) -> AsyncIterator[dict[str, Any]]:
        """Stream progress events while generating a roadmap."""
        planner_cls = self._router.resolve(profile.domain)
        planner = planner_cls(llm=self._llm)
        timeout = self._settings.request_timeout_seconds

        yield {
            "event": "info",
            "message": f"Routed to {planner_cls.__name__} for domain '{profile.domain}'",
        }

        domain = planner.get_domain()
        profile_dict = profile.model_dump()
        messages = build_prompt_messages(domain, profile_dict)

        initial_state: dict[str, Any] = {
            "profile_dict": profile_dict,
            "domain": domain,
            "prompt_messages": messages,
            "tavily_api_key": self._settings.tavily_api_key,
            "graph": None,
            "error": None,
            "retries": 0,
        }

        queue: asyncio.Queue[tuple[str, Any]] = asyncio.Queue()
        loop = asyncio.get_running_loop()

        def _run_graph() -> None:
            try:
                for update in planner._compiled_graph.stream(
                    initial_state, stream_mode="updates"
                ):
                    loop.call_soon_threadsafe(queue.put_nowait, ("update", update))
                loop.call_soon_threadsafe(queue.put_nowait, ("done", None))
            except Exception as exc:
                loop.call_soon_threadsafe(queue.put_nowait, ("error", str(exc)))

        thread = threading.Thread(target=_run_graph, daemon=True)
        thread.start()

        final_graph: RoadmapGraph | None = None

        try:
            while True:
                msg_type, data = await asyncio.wait_for(queue.get(), timeout=timeout)

                if msg_type == "update" and isinstance(data, dict):
                    for node_name, state_update in data.items():
                        label = _STEP_LABELS.get(node_name, node_name)
                        detail = _describe_update(node_name, state_update)
                        yield {
                            "event": "step",
                            "step": node_name,
                            "label": label,
                            "message": detail,
                        }
                        if state_update.get("graph") is not None:
                            final_graph = state_update["graph"]

                elif msg_type == "done":
                    break

                elif msg_type == "error":
                    yield {"event": "error", "message": str(data)}
                    return

        except asyncio.TimeoutError:
            yield {"event": "error", "message": f"Timed out after {timeout}s"}
            return
        finally:
            thread.join(timeout=5)

        if final_graph is None:
            yield {"event": "error", "message": "Pipeline produced no result"}
            return

        yield {
            "event": "result",
            "graph": final_graph.model_dump(),
        }
