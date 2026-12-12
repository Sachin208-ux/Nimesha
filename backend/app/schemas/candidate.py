from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import Mission, ReviewStatus, Verdict


class PhysicsTests(BaseModel):
    """Results of Viveka's five physics tests."""

    odd_even_ratio: float | None = None  # ~1.0 for planets
    secondary_depth_ppm: float | None = None  # ~0 for planets
    v_shape_score: float | None = None  # 0 = U-shaped, 1 = V-shaped
    density_ratio: float | None = None  # ~1.0 if duration fits the star
    depth_stability_pct: float | None = None  # low for planets


class PlotData(BaseModel):
    """Downsampled arrays for the three Drishti views."""

    raw_time: list[float] = []
    raw_flux: list[float] = []
    clean_time: list[float] = []
    clean_flux: list[float] = []
    fold_phase: list[float] = []
    fold_flux: list[float] = []
    model_phase: list[float] = []
    model_flux: list[float] = []


class CandidateOut(BaseModel):
    """One candidate, as the API returns it in lists."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    run_id: UUID
    star_id: str
    mission: Mission
    period_days: float = Field(gt=0)
    t0: float
    depth_ppm: float = Field(ge=0)
    duration_hours: float = Field(gt=0)
    rp_earth: float | None = None
    snr: float
    sde: float
    star_radius: float | None = None
    star_mass: float | None = None
    star_teff: float | None = None
    confidence: int | None = Field(default=None, ge=0, le=100)
    verdict: Verdict | None = None
    tests: dict = Field(default_factory=dict)
    cnn_global: float | None = None
    cnn_local: float | None = None
    explanation: str | None = None
    review_status: ReviewStatus = ReviewStatus.PENDING
    created_at: datetime


class CandidateDetail(CandidateOut):
    """Full candidate, including plot data for Drishti."""

    plots: PlotData | None = None


class CandidatePage(BaseModel):
    """One page of candidates, plus paging info."""

    items: list[CandidateOut]
    total: int
    limit: int
    offset: int
