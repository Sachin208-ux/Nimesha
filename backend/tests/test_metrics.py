from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_metrics_endpoint_includes_shape_model_results():
    response = client.get("/api/v1/metrics")

    assert response.status_code == 200
    metrics = response.json()
    shape_model = metrics["shape_model"]
    assert shape_model["dataset"].startswith("AstroNet")
    assert "ablation" in shape_model
    explainer_eval = metrics["explainer_eval"]
    assert any(run["label"] == "base" and run["n_scored"] > 0 for run in explainer_eval["runs"])
