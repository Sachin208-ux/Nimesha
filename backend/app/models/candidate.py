import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Candidate(Base):
    """One transit signal found in one star."""

    __tablename__ = "candidates"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("runs.id", ondelete="CASCADE"), index=True
    )
    star_id: Mapped[str] = mapped_column(String(50), index=True)
    mission: Mapped[str] = mapped_column(String(10))

    # Transit parameters (from Anveshana + fitting)
    period_days: Mapped[float] = mapped_column(Float)
    t0: Mapped[float] = mapped_column(Float)
    depth_ppm: Mapped[float] = mapped_column(Float)
    duration_hours: Mapped[float] = mapped_column(Float)
    rp_earth: Mapped[float | None] = mapped_column(Float)
    snr: Mapped[float] = mapped_column(Float)
    sde: Mapped[float] = mapped_column(Float)

    # Host star (from the TIC/KIC catalogue)
    star_radius: Mapped[float | None] = mapped_column(Float)  # solar radii
    star_mass: Mapped[float | None] = mapped_column(Float)  # solar masses
    star_teff: Mapped[float | None] = mapped_column(Float)  # kelvin

    # Vetting results (from Viveka)
    confidence: Mapped[int | None] = mapped_column(Integer, index=True)
    verdict: Mapped[str | None] = mapped_column(String(10), index=True)
    tests: Mapped[dict] = mapped_column(JSONB, default=dict)
    cnn_global: Mapped[float | None] = mapped_column(Float)
    cnn_local: Mapped[float | None] = mapped_column(Float)
    explanation: Mapped[str | None] = mapped_column(Text)

    # Plot arrays for Drishti (raw / cleaned / folded)
    plots: Mapped[dict | None] = mapped_column(JSONB)

    review_status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    run: Mapped["Run"] = relationship(back_populates="candidates")  # noqa: F821
    reviews: Mapped[list["Review"]] = relationship(  # noqa: F821
        back_populates="candidate", cascade="all, delete-orphan"
    )
