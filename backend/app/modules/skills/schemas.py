"""Request and response shapes for the skills autocomplete (#174)."""

from pydantic import BaseModel


class SkillSuggestions(BaseModel):
    """Skill names, most used first. At most 10."""

    items: list[str]
