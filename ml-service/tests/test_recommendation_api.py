"""Integration tests for FastAPI Model 1 & Model 2 endpoints."""

from __future__ import annotations

import sys
from pathlib import Path
import warnings

import pytest
from fastapi.testclient import TestClient

ML_SERVICE_ROOT = Path(__file__).resolve().parents[1]
if str(ML_SERVICE_ROOT) not in sys.path:
    sys.path.insert(0, str(ML_SERVICE_ROOT))

from app.main import app
from app.services.classification_service import ClassificationService
from app.services.recommendation_service import RecommendationService


def test_health_and_endpoints() -> None:
    with TestClient(app) as client:
        h = client.get("/health")
        assert h.status_code == 200
        h_json = h.json()
        assert h_json["status"] == "ok"
        assert h_json["model1_loaded"] is True
        assert h_json["model2_loaded"] is True

        # Model 1 classification remains operational
        c_res = client.post(
            "/api/ml/classify",
            json={"request_text": "My ceiling fan is sparking and making noise"},
        )
        assert c_res.status_code == 200
        c_json = c_res.json()
        assert c_json["predicted_category"] == "Electrician"
        assert c_json["status"] == "classified"
        assert c_json["needs_clarification"] is False

        # Model 2 recommendation for known user
        r_res = client.post(
            "/api/ml/recommendations",
            json={"user_id": 196, "top_k": 5},
        )
        assert r_res.status_code == 200
        r_json = r_res.json()
        assert r_json["success"] is True
        assert r_json["is_cold_start_user"] is False
        assert len(r_json["recommendations"]) == 5
        first = r_json["recommendations"][0]
        assert {"item_id", "item_title", "content_score", "collaborative_score", "hybrid_score", "reason"}.issubset(
            first.keys()
        )

        # Unknown user (cold-start): popular MovieLens items should NOT be marked cold-start items
        cold_res = client.post(
            "/api/ml/recommendations",
            json={"user_id": 999999, "top_k": 3},
        )
        assert cold_res.status_code == 200
        cold_json = cold_res.json()
        assert cold_json["is_cold_start_user"] is True
        assert len(cold_json["recommendations"]) == 3
        assert all(item["is_cold_start"] is False for item in cold_json["recommendations"])

        # Invalid top_k validation
        bad_res = client.post(
            "/api/ml/recommendations",
            json={"user_id": 196, "top_k": 0},
        )
        assert bad_res.status_code == 422


def test_model1_validation_and_edge_cases() -> None:
    with TestClient(app) as client:
        # Whitespace-only input must be rejected
        for bad_text in ("   ", "\t\n  ", ""):
            res = client.post("/api/ml/classify", json={"request_text": bad_text})
            assert res.status_code == 422

        # Normal Tanglish input
        tan_res = client.post(
            "/api/ml/classify",
            json={"request_text": "Enaku electrician venum, switch board la spark varudhu."},
        )
        assert tan_res.status_code == 200
        assert tan_res.json()["predicted_category"] == "Electrician"
        assert tan_res.json()["status"] == "classified"

        # Unrelated / out-of-scope input
        oos_res = client.post(
            "/api/ml/classify",
            json={"request_text": "I want to order a chicken biryani and pizza"},
        )
        assert oos_res.status_code == 200
        oos_json = oos_res.json()
        assert oos_json["predicted_category"] == "Out-of-Scope"
        assert oos_json["status"] == "out_of_scope"
        assert oos_json["needs_clarification"] is True

        # Ambiguous input
        amb_res = client.post(
            "/api/ml/classify",
            json={"request_text": "Fix my room"},
        )
        assert amb_res.status_code == 200
        amb_json = amb_res.json()
        assert amb_json["status"] == "ambiguous"
        assert amb_json["needs_clarification"] is True
        assert len(amb_json["secondary_categories"]) >= 1

        # Potential multi-service input
        multi_res = client.post(
            "/api/ml/classify",
            json={"request_text": "My kitchen tap is leaking and the ceiling fan switch is sparking"},
        )
        assert multi_res.status_code == 200
        multi_json = multi_res.json()
        assert multi_json["status"] == "potential_multi_service"
        assert multi_json["needs_clarification"] is True
        assert "Plumber" in multi_json["secondary_categories"]


def test_model2_invalid_preferred_genres_api() -> None:
    with TestClient(app) as client:
        res = client.post(
            "/api/ml/recommendations",
            json={"user_id": 999999, "top_k": 3, "preferred_genres": ["Plumbing"]},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["ignored_genres"] == ["Plumbing"]
        assert data["validation_message"] is not None
        assert data["recommendations"][0]["hybrid_score"] == 1.0


def test_path_resolution_from_ml_service_dir_and_no_sklearn_warnings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(ML_SERVICE_ROOT)
    cls_svc = ClassificationService()
    rec_svc = RecommendationService()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        cls_svc.load()
        rec_svc.load()
    sklearn_warnings = [w for w in caught if "InconsistentVersionWarning" in w.category.__name__]
    assert sklearn_warnings == []
    assert cls_svc.model is not None
    assert rec_svc.recommender is not None

    # Missing artifact paths must fail explicitly rather than hiding errors
    missing_cls = ClassificationService(model_path=ML_SERVICE_ROOT / "does_not_exist.joblib")
    with pytest.raises(FileNotFoundError):
        missing_cls.load()
