"""Sports domain planner."""

from __future__ import annotations

from app.engine.planners.base import BasePlanner


class SportsPlanner(BasePlanner):
    """Generates growth roadmaps for sports and athletic development."""

    def get_domain(self) -> str:
        return "sports"
