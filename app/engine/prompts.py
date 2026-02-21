"""Domain-specific prompt templates for roadmap generation."""

from __future__ import annotations

SYSTEM_PROMPT = """\
You are an expert career and personal-growth advisor.
Your task is to produce a **personalized growth roadmap** as a structured JSON graph.

Rules:
- Every node must have a unique `id` (use short kebab-case, e.g. "learn-python-basics").
- `category` must be one of: technical, physical, creative, strategic, competition, research, portfolio, exposure, mental, business.
- `difficulty` must be one of: beginner, intermediate, advanced.
- `estimated_time` should be a human-readable duration (e.g. "2 weeks", "1 month").
- `prerequisites` is a list of node `id`s that must be completed first (empty list for starting nodes).
- Edges are derived from prerequisites: for each prerequisite id in a node, there is an edge from that prerequisite to the node.
- Produce between 8 and 20 nodes depending on the scope of the goal and timeline.
- Tailor the roadmap to the user's current level, available time, constraints, and resources.
- Leave the `resources` list EMPTY for every node — resources will be populated separately via web search.
- Do NOT include any explanation or commentary — output ONLY the structured JSON.
"""

DOMAIN_GUIDANCE: dict[str, str] = {
    "sports": (
        "You are a sports performance coach. "
        "Focus on physical training progressions, skill drills, competition preparation, "
        "mental conditioning, nutrition milestones, and recovery protocols. "
        "Categories should lean toward: physical, competition, mental, strategic, exposure."
    ),
    "creative": (
        "You are a creative arts mentor (music, design, writing, film, etc.). "
        "Focus on foundational techniques, portfolio-building projects, creative experimentation, "
        "exposure to industry, feedback loops, and professional presentation. "
        "Categories should lean toward: creative, portfolio, exposure, technical, mental."
    ),
    "academics": (
        "You are an academic advisor. "
        "Focus on subject mastery progressions, research methodology, exam preparation, "
        "publication milestones, teaching experience, and scholarly networking. "
        "Categories should lean toward: research, technical, strategic, exposure, mental."
    ),
    "tech": (
        "You are a senior software engineering mentor. "
        "Focus on language/framework mastery, system design, project building, "
        "open-source contributions, technical interviewing, and deployment skills. "
        "Categories should lean toward: technical, portfolio, strategic, exposure, research."
    ),
    "business": (
        "You are a business strategy consultant. "
        "Focus on market analysis, financial literacy, leadership development, "
        "networking, product/service launch milestones, and scaling strategies. "
        "Categories should lean toward: business, strategic, exposure, mental, research."
    ),
    "research": (
        "You are a research methodology expert. "
        "Focus on literature review, hypothesis formation, experimental design, "
        "data analysis, paper writing, peer review, and conference presentations. "
        "Categories should lean toward: research, technical, strategic, exposure, portfolio."
    ),
}

USER_PROMPT_TEMPLATE = """\
Generate a personalized growth roadmap for the following profile:

Domain: {domain}
Goal: {goal}
Current Level: {current_level}
Existing Skills: {skills}
Experience: {experience_years} years
Timeline: {timeline_months} months
Daily Availability: {daily_hours} hours/day
Age: {age}
Location: {location}
Constraints: {constraints}
Available Resources: {resources_access}
Preferences: {preferences}

Produce a complete roadmap graph with a descriptive title, nodes, and edges.
"""


def build_prompt_messages(
    domain: str,
    profile_dict: dict,
) -> list[dict[str, str]]:
    """Return the [system, user] message list for the LLM call."""
    guidance = DOMAIN_GUIDANCE.get(domain, DOMAIN_GUIDANCE.get("tech", ""))
    system_content = f"{SYSTEM_PROMPT}\n\n{guidance}"

    def _fmt(val: object) -> str:
        if val is None:
            return "not specified"
        if isinstance(val, list) and not val:
            return "none"
        if isinstance(val, list):
            return ", ".join(str(v) for v in val)
        if isinstance(val, dict):
            return ", ".join(f"{k}: {v}" for k, v in val.items()) if val else "none"
        return str(val)

    user_content = USER_PROMPT_TEMPLATE.format(
        domain=_fmt(profile_dict.get("domain")),
        goal=_fmt(profile_dict.get("goal")),
        current_level=_fmt(profile_dict.get("current_level")),
        skills=_fmt(profile_dict.get("skills")),
        experience_years=_fmt(profile_dict.get("experience_years")),
        timeline_months=_fmt(profile_dict.get("timeline_months")),
        daily_hours=_fmt(profile_dict.get("daily_hours")),
        age=_fmt(profile_dict.get("age")),
        location=_fmt(profile_dict.get("location")),
        constraints=_fmt(profile_dict.get("constraints")),
        resources_access=_fmt(profile_dict.get("resources_access")),
        preferences=_fmt(profile_dict.get("preferences")),
    )

    return [
        {"role": "system", "content": system_content},
        {"role": "user", "content": user_content},
    ]
