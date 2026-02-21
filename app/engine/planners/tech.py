"""Tech domain planner."""

from __future__ import annotations

from app.engine.planners.base import BasePlanner


class TechPlanner(BasePlanner):
    """Generates growth roadmaps for software engineering and technology careers."""

    def get_domain(self) -> str:
        return "tech"
