import uuid
from datetime import UTC, datetime
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.api.deps import get_candidate_service
from app.main import app
from app.schemas.candidate import CandidateOut, CandidatePage
from app.services import candidate_service as candidate_service_module
from app.services.candidate_service import CandidateService

client = TestClient(app)


class FakeSession:
    def __init__(self) -> None:
        self.committed = False

    async def commit(self) -> None:
        self.committed = True

    async def refresh(self, _candidate: SimpleNamespace) -> None:
        pass


class FakeCandidates:
    def __init__(self, candidate: SimpleNamespace) -> None:
        self.candidate = candidate

    async def get(self, candidate_id: uuid.UUID) -> SimpleNamespace | None:
        return self.candidate if self.candidate.id == candidate_id else None


def _candidate() -> SimpleNamespace:
    return SimpleNamespace(
        id=uuid.uuid4(),
        run_id=uuid.uuid4(),
        star_id="Kepler-16",
        mission="Kepler",
        period_days=41.0,
        t0=0.0,
        depth_ppm=1000.0,
        duration_hours=3.0,
        rp_earth=None,
        snr=20.0,
        sde=10.0,
        star_radius=None,
        star_mass=None,
        star_teff=None,
        confidence=90,
        verdict="PC",
        tests={},
        cnn_global=0.5,
        cnn_local=None,
        explanation="Old note",
        review_status="pending",
        created_at=datetime.now(UTC),
    )


def _candidate_out() -> CandidateOut:
    return CandidateOut(
        id=uuid.uuid4(),
        run_id=uuid.uuid4(),
        star_id="Kepler-16",
        mission="Kepler",
        period_days=41.0,
        t0=0.0,
        depth_ppm=1000.0,
        duration_hours=3.0,
        snr=20.0,
        sde=10.0,
        confidence=90,
        verdict="PC",
        cnn_global=1.0,
        created_at=datetime.now(UTC),
    )


def test_investigate_route_persists_fixed_rule_assessment(monkeypatch) -> None:
    candidate = _candidate()
    session = FakeSession()
    service = CandidateService(session)  # type: ignore[arg-type]
    service.candidates = FakeCandidates(candidate)  # type: ignore[assignment]

    def fake_investigate(evidence: dict) -> dict:
        assert evidence["star_id"] == "Kepler-16"
        return {
            "verdict_before": "PC",
            "confidence_before": 90,
            "verdict_after": "EB",
            "confidence_after": 5,
            "steps": [{"tool": "simbad_object_type", "finding": "Catalogued binary"}],
            "notes": ["Catalogued eclipsing binary"],
        }

    monkeypatch.setattr(candidate_service_module, "investigate", fake_investigate)
    app.dependency_overrides[get_candidate_service] = lambda: service
    try:
        response = client.post(f"/api/v1/candidates/{candidate.id}/investigate")
    finally:
        app.dependency_overrides.pop(get_candidate_service, None)

    assert response.status_code == 200
    result = response.json()
    assert result["changed"] is True
    assert result["steps"][0]["result"] == "Catalogued binary"
    assert candidate.verdict == "EB"
    assert candidate.confidence == 5
    assert candidate.explanation != "Old note"
    assert session.committed


def test_candidate_export_supports_json_and_csv() -> None:
    candidate = _candidate_out()

    class FakeService:
        async def list_candidates(self, *, verdict, run_id, limit, offset) -> CandidatePage:
            assert verdict is None
            assert run_id is None
            return CandidatePage(items=[candidate], total=1, limit=limit, offset=offset)

    app.dependency_overrides[get_candidate_service] = lambda: FakeService()
    try:
        json_response = client.get("/api/v1/candidates/export?format=json")
        csv_response = client.get("/api/v1/candidates/export?format=csv")
    finally:
        app.dependency_overrides.pop(get_candidate_service, None)

    assert json_response.status_code == 200
    assert "nimesha-candidates.json" in json_response.headers["content-disposition"]
    assert json_response.json()[0]["cnn_global"] == 1.0
    assert csv_response.status_code == 200
    assert csv_response.headers["content-type"].startswith("text/csv")
    assert "cnn_global" in csv_response.text.splitlines()[0]
    assert "1.0" in csv_response.text.splitlines()[1]
