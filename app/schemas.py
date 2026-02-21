"""Request/response schemas for the roadmap service."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Input
# ---------------------------------------------------------------------------

class Profile(BaseModel):
    """Structured profile submitted by the client."""

    domain: str = Field(..., description="Growth domain: sports, creative, academics, tech, business, research")
    goal: str = Field(..., description="Primary goal the user wants to achieve")
    current_level: str | None = Field(None, description="Current proficiency level")
    skills: list[str] = Field(default_factory=list)
    experience_years: int | None = None
    timeline_months: int | None = None
    daily_hours: int | None = None
    age: int | None = None
    location: str | None = None
    constraints: list[str] = Field(default_factory=list)
    resources_access: list[str] = Field(default_factory=list)
    preferences: dict | None = None


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

NodeCategory = Literal[
    "technical",
    "physical",
    "creative",
    "strategic",
    "competition",
    "research",
    "portfolio",
    "exposure",
    "mental",
    "business",
]

NodeDifficulty = Literal["beginner", "intermediate", "advanced"]

ResourceType = Literal[
    "article",
    "video",
    "course",
    "documentation",
    "book",
    "tool",
    "podcast",
    "community",
]


class Resource(BaseModel):
    """A learning resource attached to a roadmap node."""

    title: str = Field(..., description="Name of the resource")
    url: str = Field(..., description="Link to the resource")
    type: ResourceType = Field(..., description="Kind of resource")
    free: bool = Field(True, description="Whether the resource is free")


class RoadmapNode(BaseModel):
    """Single milestone / learning step in the roadmap."""

    id: str
    label: str
    description: str
    category: NodeCategory
    difficulty: NodeDifficulty
    estimated_time: str
    prerequisites: list[str] = Field(default_factory=list)
    resources: list[Resource] = Field(
        default_factory=list,
        description="Curated learning resources for this node",
    )


class RoadmapEdge(BaseModel):
    """Directed dependency between two roadmap nodes."""

    source: str
    target: str


class RoadmapGraph(BaseModel):
    """Complete roadmap returned to the client."""

    title: str
    nodes: list[RoadmapNode]
    edges: list[RoadmapEdge]


# ---------------------------------------------------------------------------
# API wrappers
# ---------------------------------------------------------------------------

class RoadmapRequest(BaseModel):
    profile: Profile


class RoadmapResponse(BaseModel):
    graph: RoadmapGraph
