"""Automated unit & integration tests for Model 4 (XGBoost Price Prediction)."""

from __future__ import annotations

import json
import shutil
import sys
import warnings
from pathlib import Path

import joblib
import pandas as pd
import pytest
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[2]
ML_SERVICE_ROOT = REPO_ROOT / "ml-service"
if str(ML_SERVICE_ROOT) not in sys.path:
    sys.path.insert(0, str(ML_SERVICE_ROOT))

from app.main import app
from app.ml.price_prediction.data_validation import validate_service_price_df
from app.ml.price_prediction.generate_data import generate_service_price_dataset
from app.ml.price_prediction.preprocessing import (
    INPUT_FEATURES,
    TARGET_COLUMN,
    build_preprocessor,
    extract_features_and_target,
    group_split_service_price,
)
from app.ml.price_prediction.train import train_and_tune
from app.services.price_prediction_service import PricePredictionService


def test_synthetic_data_generation_and_reproducibility() -> None:
    df1 = generate_service_price_dataset(n_records=250, seed=42, out_csv=None, rules_report_path=None)
    df2 = generate_service_price_dataset(n_records=250, seed=42, out_csv=None, rules_report_path=None)
    assert len(df1) == 250
    assert df1.equals(df2)
    assert (df1["final_price"] > 0).all()


def test_data_validation_rejects_invalid_values() -> None:
    df = generate_service_price_dataset(n_records=100, seed=42, out_csv=None, rules_report_path=None)
    assert validate_service_price_df(df, report_path=None).is_valid is True

    bad = df.copy()
    bad.loc[0, "expected_duration_hours"] = 0.0
    bad.loc[1, "distance_km"] = -3.0
    bad.loc[2, "final_price"] = -100.0
    res = validate_service_price_df(bad, report_path=None)
    assert res.is_valid is False
    assert res.invalid_records >= 3


def test_preprocessing_and_group_split_no_leakage() -> None:
    df = generate_service_price_dataset(n_records=300, seed=42, out_csv=None, rules_report_path=None)
    tr, va, te = group_split_service_price(df, group_col="booking_scenario_id", seed=42, out_dir=None)
    assert len(tr) + len(va) + len(te) == len(df)
    assert set(tr["booking_scenario_id"]).isdisjoint(set(va["booking_scenario_id"]))
    assert set(tr["booking_scenario_id"]).isdisjoint(set(te["booking_scenario_id"]))
    assert set(va["booking_scenario_id"]).isdisjoint(set(te["booking_scenario_id"]))

    X_tr, y_tr = extract_features_and_target(tr)
    assert list(X_tr.columns) == INPUT_FEATURES
    assert TARGET_COLUMN not in X_tr.columns
    assert "record_id" not in X_tr.columns
    pre = build_preprocessor()
    Xt = pre.fit_transform(X_tr)
    assert Xt.shape[0] == len(tr)
    assert len(y_tr) == len(tr)


def test_training_saving_loading_and_prediction(tmp_path: Path) -> None:
    raw_csv = tmp_path / "price_syn.csv"
    generate_service_price_dataset(n_records=300, seed=42, out_csv=raw_csv, rules_report_path=None)
    meta = train_and_tune(
        raw_csv=raw_csv,
        processed_dir=tmp_path / "processed",
        artifacts_dir=tmp_path / "artifacts",
        seed=42,
        validation_report_path=None,
    )
    assert meta["algorithm"] == "XGBRegressor"
    pipe_path = tmp_path / "artifacts" / "xgboost_price_pipeline.joblib"
    assert pipe_path.exists()
    pipe = joblib.load(pipe_path)
    sample = pd.DataFrame(
        [
            {
                "expected_duration_hours": 4.0,
                "distance_km": 5.0,
                "number_of_workers": 2,
                "worker_experience_years": 4.0,
                "material_required": 0,
                "workflow_type": "customer_to_helper",
                "service_category": "Furniture Moving",
                "task_complexity": "Medium",
                "urgency": "Normal",
                "demand_level": "Medium",
                "time_of_day": "Morning",
                "day_type": "Weekend",
                "location_zone": "Urban",
            }
        ]
    )
    pred = float(pipe.predict(sample)[0])
    assert pred > 0.0


def test_api_health_prediction_and_validation() -> None:
    with TestClient(app) as client:
        h = client.get("/api/v1/ml/price-prediction/health")
        assert h.status_code == 200
        assert h.json()["model_loaded"] is True

        valid_payload = {
            "workflow_type": "customer_to_helper",
            "service_category": "Furniture Moving",
            "task_complexity": "Medium",
            "expected_duration_hours": 4,
            "distance_km": 5,
            "number_of_workers": 2,
            "urgency": "Normal",
            "demand_level": "Medium",
            "worker_experience_years": 4,
            "time_of_day": "Morning",
            "day_type": "Weekend",
            "location_zone": "Urban",
            "material_required": 0,
        }
        r = client.post("/api/v1/ml/price-prediction/predict", json=valid_payload)
        assert r.status_code == 200
        body = r.json()
        assert body["success"] is True
        assert body["model"] == "XGBoost Regressor"
        assert body["prediction"]["currency"] == "INR"
        assert body["prediction"]["estimated_price"] > 0.0
        assert body["model_metadata"]["data_provenance"] == "synthetic_training_data"

        # Negative distance rejected
        assert client.post(
            "/api/v1/ml/price-prediction/predict",
            json={**valid_payload, "distance_km": -1.0},
        ).status_code == 422

        # Zero duration rejected
        assert client.post(
            "/api/v1/ml/price-prediction/predict",
            json={**valid_payload, "expected_duration_hours": 0},
        ).status_code == 422

        # Invalid workflow <-> category combination rejected
        assert client.post(
            "/api/v1/ml/price-prediction/predict",
            json={**valid_payload, "service_category": "AC Technician"},
        ).status_code == 422

        # Missing field rejected
        miss = dict(valid_payload)
        del miss["urgency"]
        assert client.post("/api/v1/ml/price-prediction/predict", json=miss).status_code == 422


def test_path_resolution_from_ml_service_dir_and_no_sklearn_warnings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(ML_SERVICE_ROOT)
    pp_svc = PricePredictionService()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        pp_svc.load()
    sklearn_warnings = [w for w in caught if "InconsistentVersionWarning" in w.category.__name__]
    assert sklearn_warnings == []
    assert pp_svc.pipeline is not None

    missing_pp = PricePredictionService(artifacts_dir=ML_SERVICE_ROOT / "does_not_exist_model4")
    with pytest.raises(FileNotFoundError):
        missing_pp.load()


def test_malformed_metadata_json_leaves_model4_unloaded_and_degraded(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    bad_dir = tmp_path / "bad_model4"
    bad_dir.mkdir()
    shutil.copy2(
        REPO_ROOT / "models" / "price_prediction" / "xgboost_price_pipeline.joblib",
        bad_dir / "xgboost_price_pipeline.joblib",
    )
    (bad_dir / "model_metadata.json").write_text("{invalid json", encoding="utf-8")

    pp_svc = PricePredictionService()
    pp_svc.load()
    assert pp_svc.pipeline is not None

    pp_svc.artifacts_dir = bad_dir
    with pytest.raises(json.JSONDecodeError):
        pp_svc.load()
    assert pp_svc.pipeline is None

    list_dir = tmp_path / "list_model4"
    list_dir.mkdir()
    shutil.copy2(
        bad_dir / "xgboost_price_pipeline.joblib",
        list_dir / "xgboost_price_pipeline.joblib",
    )
    (list_dir / "model_metadata.json").write_text('["not", "a", "dict"]', encoding="utf-8")
    with pytest.raises(ValueError):
        PricePredictionService(artifacts_dir=list_dir).load()

    monkeypatch.setenv("MODEL4_ARTIFACTS_DIR", str(bad_dir))
    with TestClient(app) as client:
        h = client.get("/health")
        assert h.status_code == 200
        h_json = h.json()
        assert h_json["status"] == "degraded"
        assert h_json["model1_loaded"] is True
        assert h_json["model3_loaded"] is True
        assert h_json["model4_loaded"] is False
        assert "model4" in h_json["model_errors"]

        pp_health = client.get("/api/v1/ml/price-prediction/health")
        assert pp_health.status_code == 200
        assert pp_health.json()["status"] == "unavailable"
        assert pp_health.json()["model_loaded"] is False

        pp_res = client.post(
            "/api/v1/ml/price-prediction/predict",
            json={
                "workflow_type": "customer_to_helper",
                "service_category": "Furniture Moving",
                "task_complexity": "Medium",
                "expected_duration_hours": 4,
                "distance_km": 5,
                "number_of_workers": 2,
                "urgency": "Normal",
                "demand_level": "Medium",
                "worker_experience_years": 4,
                "time_of_day": "Morning",
                "day_type": "Weekend",
                "location_zone": "Urban",
                "material_required": 0,
            },
        )
        assert pp_res.status_code == 503

        # Healthy sibling models remain operational
        cls_res = client.post("/api/ml/classify", json={"request_text": "My ceiling fan is sparking"})
        assert cls_res.status_code == 200
