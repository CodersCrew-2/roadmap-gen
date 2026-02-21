"""Academics domain planner."""

from __future__ import annotations

from app.engine.planners.base import BasePlanner


class AcademicsPlanner(BasePlanner):
    """Generates growth roadmaps for academic and scholarly pursuits."""

    def get_domain(self) -> str:
        return "academics"
