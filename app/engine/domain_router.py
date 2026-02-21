"""Maps domain strings to their corresponding planner classes."""

from __future__ import annotations

from typing import TYPE_CHECKING

from app.engine.planners.academics import AcademicsPlanner
from app.engine.planners.business import BusinessPlanner
from app.engine.planners.creative import CreativePlanner
from app.engine.planners.sports import SportsPlanner
from app.engine.planners.tech import TechPlanner

if TYPE_CHECKING:
    from app.engine.planners.base import BasePlanner

_REGISTRY: dict[str, type[BasePlanner]] = {
    "sports": SportsPlanner,
    "creative": CreativePlanner,
    "academics": AcademicsPlanner,
    "tech": TechPlanner,
    "business": BusinessPlanner,
}


class DomainRouter:
    """Resolves a domain name to a planner class.

    To add a new domain, register a planner with ``register``.
    """

    def __init__(self) -> None:
        self._registry: dict[str, type[BasePlanner]] = dict(_REGISTRY)

    @property
    def supported_domains(self) -> list[str]:
        return sorted(self._registry.keys())

    def register(self, domain: str, planner_cls: type[BasePlanner]) -> None:
        self._registry[domain.lower()] = planner_cls

    def resolve(self, domain: str) -> type[BasePlanner]:
        """Return the planner class for *domain*, or raise ``ValueError``."""
        key = domain.lower().strip()
        if key not in self._registry:
            raise ValueError(
                f"Unsupported domain: {domain!r}. "
                f"Supported: {self.supported_domains}"
            )
        return self._registry[key]
