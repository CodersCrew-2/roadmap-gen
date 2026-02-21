"""Abstract base class for all domain planners."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import Any

from langchain_core.language_models import BaseChatModel

from app.config import get_settings
from app.engine.graph_builder import build_planner_graph
from app.engine.prompts import build_prompt_messages
from app.schemas import Profile, RoadmapGraph

logger = logging.getLogger(__name__)


class BasePlanner(ABC):
    """Every domain planner must subclass this and set `domain`."""

    domain: str

    def __init__(self, llm: BaseChatModel) -> None:
        self._llm = llm
        self._compiled_graph = build_planner_graph(llm)

    @abstractmethod
    def get_domain(self) -> str:
        """Return the domain string this planner handles."""

    def build_graph(self, profile: Profile) -> RoadmapGraph:
        """Execute the LangGraph pipeline and return a validated RoadmapGraph."""
        domain = self.get_domain()
        profile_dict = profile.model_dump()
        messages = build_prompt_messages(domain, profile_dict)
        settings = get_settings()

        initial_state: dict[str, Any] = {
            "profile_dict": profile_dict,
            "domain": domain,
            "prompt_messages": messages,
            "tavily_api_key": settings.tavily_api_key,
            "graph": None,
            "error": None,
            "retries": 0,
        }

        result = self._compiled_graph.invoke(initial_state)

        if result.get("graph") is None:
            raise RuntimeError(
                f"Planner failed after retries: {result.get('error', 'unknown error')}"
            )

        return result["graph"]
