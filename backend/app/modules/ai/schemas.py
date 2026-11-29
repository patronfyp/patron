"""Shapes the AI module sends. Each AI feature keeps its own answer schema in
its own module, next to its prompt."""

from pydantic import BaseModel


class AiStatus(BaseModel):
    """Whether AI features can be offered. False: hide or disable AI buttons."""

    available: bool
