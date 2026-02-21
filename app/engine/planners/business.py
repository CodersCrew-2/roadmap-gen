"""Business domain planner."""

from __future__ import annotations

from app.engine.planners.base import BasePlanner


class BusinessPlanner(BasePlanner):
    """Generates growth roadmaps for business, entrepreneurship, and leadership."""

    def get_domain(self) -> str:
        return "business"
