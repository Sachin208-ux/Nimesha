import uuid
from datetime import datetime

from sqlalchemy import DateTime, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Run(Base):
    """One search job: a list of stars to process."""

    __tablename__ = "runs"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    status: Mapped[str] = mapped_column(String(20), default="queued", index=True)
    mission: Mapped[str] = mapped_column(String(10))
    star_ids: Mapped[list[str]] = mapped_column(JSONB)
    goal: Mapped[str | None] = mapped_column(Text)
    total_stars: Mapped[int] = mapped_column(Integer)
    processed_stars: Mapped[int] = mapped_column(Integer, default=0)
    candidates_found: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    candidates: Mapped[list["Candidate"]] = relationship(  # noqa: F821
        back_populates="run", cascade="all, delete-orphan"
    )
