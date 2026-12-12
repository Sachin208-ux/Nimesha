from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import Mission, RunStatus


class RunCreate(BaseModel):
    """What the user sends to start a search."""

    star_ids: list[str] = Field(min_length=1, max_length=500)
    mission: Mission = Mission.TESS
    goal: str | None = Field(default=None, max_length=500)  # plain-English goal (agent)


class RunOut(BaseModel):
    """Run status, as the API returns it."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    status: RunStatus
    mission: Mission
    total_stars: int
    processed_stars: int = 0
    candidates_found: int = 0
    created_at: datetime
    finished_at: datetime | None = None


class ReviewCreate(BaseModel):
    """A reviewer's accept/reject decision."""

    decision: Literal["accept", "reject"]
    note: str | None = Field(default=None, max_length=500)
