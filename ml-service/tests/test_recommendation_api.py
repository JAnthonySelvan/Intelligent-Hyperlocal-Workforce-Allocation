"""Integration tests for FastAPI Model 1 & Model 2 endpoints."""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient

ML_SERVICE_ROOT = Path(__file__).resolve().parents[1]
if str(ML_SERVICE_ROOT) not in sys.path:
    sys.path.insert(0, str(ML_SERVICE_ROOT))

from app.main import app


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
        assert c_res.json()["predicted_category"] == "Electrician"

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

        # Unknown user (cold-start)
        cold_res = client.post(
            "/api/ml/recommendations",
            json={"user_id": 999999, "top_k": 3},
        )
        assert cold_res.status_code == 200
        assert cold_res.json()["is_cold_start_user"] is True
        assert len(cold_res.json()["recommendations"]) == 3

        # Invalid top_k validation
        bad_res = client.post(
            "/api/ml/recommendations",
            json={"user_id": 196, "top_k": 0},
        )
        assert bad_res.status_code == 422
