from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_metrics_endpoint_includes_shape_model_results():
    response = client.get("/api/v1/metrics")

    assert response.status_code == 200
    shape_model = response.json()["shape_model"]
    assert shape_model["dataset"].startswith("AstroNet")
    assert "ablation" in shape_model
