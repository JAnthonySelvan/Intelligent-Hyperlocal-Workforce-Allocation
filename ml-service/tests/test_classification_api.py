"""Integration and unit tests for Model 1 Classification & FastAPI service."""

from __future__ import annotations

import sys
import warnings
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ML_SERVICE_ROOT = Path(__file__).resolve().parents[1]
if str(ML_SERVICE_ROOT) not in sys.path:
    sys.path.insert(0, str(ML_SERVICE_ROOT))

from app.main import app
from app.services.classification_service import ClassificationService


def test_health_and_classification_endpoint() -> None:
    with TestClient(app) as client:
        h = client.get("/health")
        assert h.status_code == 200
        h_json = h.json()
        assert h_json["status"] == "ok"
        assert h_json["model1_loaded"] is True
        assert "model2_loaded" not in h_json

        # Movie recommendation route must no longer be active
        removed_res = client.post("/api/ml/recommendations", json={"user_id": 196, "top_k": 5})
        assert removed_res.status_code == 404

        # Model 1 classification remains operational
        c_res = client.post(
            "/api/ml/classify",
            json={"request_text": "My ceiling fan is sparking and making noise"},
        )
        assert c_res.status_code == 200
        c_json = c_res.json()
        assert c_json["success"] is True
        assert c_json["predicted_category"] == "Electrician"
        assert c_json["status"] == "classified"
        assert c_json["needs_clarification"] is False
        assert "probabilities" in c_json
        assert "model_version" in c_json


def test_model1_validation_and_edge_cases() -> None:
    with TestClient(app) as client:
        # Empty and whitespace-only inputs must be rejected
        for bad_text in ("   ", "\t\n  ", ""):
            res = client.post("/api/ml/classify", json={"request_text": bad_text})
            assert res.status_code == 422

        # Representative English requests across all 7 categories
        english_cases = [
            ("My bedroom ceiling fan is making noise and sparking near the switchboard.", "Electrician"),
            ("My kitchen tap is leaking badly and water is dripping under the sink.", "Plumber"),
            ("My wooden main door hinge is loose and the wardrobe drawer is jammed.", "Carpenter"),
            ("Need deep cleaning and bathroom scrubbing for my 2BHK apartment.", "Cleaning"),
            ("Need two helpers to shift heavy boxes and furniture to the second floor.", "Helper"),
            ("Need wall putty and repainting for my living room ceiling and walls.", "Painter"),
            ("My split AC is not cooling properly and needs gas refilling.", "AC Technician"),
        ]
        for text, expected in english_cases:
            res = client.post("/api/ml/classify", json={"request_text": text})
            assert res.status_code == 200
            data = res.json()
            assert data["predicted_category"] == expected
            assert data["status"] == "classified"
            assert data["needs_clarification"] is False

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


def test_path_resolution_from_ml_service_dir_and_no_sklearn_warnings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(ML_SERVICE_ROOT)
    cls_svc = ClassificationService()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        cls_svc.load()
    sklearn_warnings = [w for w in caught if "InconsistentVersionWarning" in w.category.__name__]
    assert sklearn_warnings == []
    assert cls_svc.model is not None

    # Missing artifact paths must fail explicitly rather than hiding errors
    missing_cls = ClassificationService(model_path=ML_SERVICE_ROOT / "does_not_exist.joblib")
    with pytest.raises(FileNotFoundError):
        missing_cls.load()
