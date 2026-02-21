"""Creative domain planner."""

from __future__ import annotations

from app.engine.planners.base import BasePlanner


class CreativePlanner(BasePlanner):
    """Generates growth roadmaps for creative arts (music, design, writing, film, etc.)."""

    def get_domain(self) -> str:
        return "creative"
