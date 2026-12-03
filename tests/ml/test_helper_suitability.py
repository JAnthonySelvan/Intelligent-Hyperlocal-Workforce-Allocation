"""Automated unit & integration tests for Model 3 (Helper Suitability)."""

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
from app.ml.helper_suitability.data_validation import validate_helper_suitability_df
from app.ml.helper_suitability.generate_data import generate_synthetic_dataset
from app.ml.helper_suitability.preprocessing import (
    INPUT_FEATURES,
    build_preprocessor,
    extract_features_and_target,
    grouped_stratified_split,
)
from app.ml.helper_suitability.train import train_and_tune
from app.services.helper_suitability_service import HelperSuitabilityService


def test_dataset_generation_and_reproducibility() -> None:
    df1 = generate_synthetic_dataset(n_records=300, seed=42, out_csv=None, labeling_report_path=None)
    df2 = generate_synthetic_dataset(n_records=300, seed=42, out_csv=None, labeling_report_path=None)
    assert len(df1) == 300
    assert df1.equals(df2)
    assert set(df1["suitability_label"].unique()).issubset({0, 1})


def test_dataset_validation_catches_invalid_ranges() -> None:
    df = generate_synthetic_dataset(n_records=100, seed=42, out_csv=None, labeling_report_path=None)
    ok = validate_helper_suitability_df(df, report_path=None)
    assert ok.is_valid is True

    bad = df.copy()
    bad.loc[0, "skill_match"] = 1.5
    bad.loc[1, "distance_km"] = -2.0
    fail = validate_helper_suitability_df(bad, report_path=None)
    assert fail.is_valid is False
    assert fail.invalid_records >= 2


def test_preprocessing_and_grouped_split_no_helper_leakage() -> None:
    df = generate_synthetic_dataset(n_records=400, seed=42, out_csv=None, labeling_report_path=None)
    tr, va, te = grouped_stratified_split(df, group_col="helper_id", seed=42, out_dir=None)
    assert len(tr) + len(va) + len(te) == len(df)
    assert set(tr["helper_id"]).isdisjoint(set(va["helper_id"]))
    assert set(tr["helper_id"]).isdisjoint(set(te["helper_id"]))
    assert set(va["helper_id"]).isdisjoint(set(te["helper_id"]))

    X_tr, y_tr = extract_features_and_target(tr)
    assert list(X_tr.columns) == INPUT_FEATURES
    pre = build_preprocessor()
    Xt = pre.fit_transform(X_tr)
    assert Xt.shape[0] == len(tr)
    assert len(y_tr) == len(tr)


def test_model_training_and_artifact_loading(tmp_path: Path) -> None:
    raw_csv = tmp_path / "synthetic.csv"
    generate_synthetic_dataset(
        n_records=300,
        seed=42,
        out_csv=raw_csv,
        labeling_report_path=None,
    )
    meta = train_and_tune(
        raw_csv=raw_csv,
        processed_dir=tmp_path / "processed",
        artifacts_dir=tmp_path / "artifacts",
        seed=42,
        validation_report_path=None,
    )
    assert meta["algorithm"] == "RandomForestClassifier"
    pipe = joblib.load(tmp_path / "artifacts" / "helper_suitability_pipeline.joblib")
    sample = pd.DataFrame(
        [
            {
                "required_skill": "Furniture Moving",
                "skill_match": 0.95,
                "distance_km": 2.1,
                "availability": 1,
                "experience_years": 4.0,
                "rating": 4.8,
                "completed_jobs": 85,
                "cancellation_rate": 0.03,
                "response_time_minutes": 5.0,
                "reliability_score": 0.92,
                "current_workload": 2,
            }
        ]
    )
    pred = int(pipe.predict(sample)[0])
    assert pred in {0, 1}


def test_api_health_and_predictions() -> None:
    with TestClient(app) as client:
        # Existing Model 1 endpoint still works
        m1 = client.post(
            "/api/ml/classify",
            json={"request_text": "My ceiling fan is sparking"},
        )
        assert m1.status_code == 200

        # Model 3 health endpoint
        h = client.get("/api/v1/ml/helper-suitability/health")
        assert h.status_code == 200
        assert h.json()["model_loaded"] is True

        # Valid suitable prediction
        valid_payload = {
            "required_skill": "Furniture Moving",
            "helper_skills": ["Loading and Unloading", "Furniture Moving"],
            "skill_match": 0.95,
            "distance_km": 2.1,
            "availability": 1,
            "experience_years": 4,
            "rating": 4.8,
            "completed_jobs": 85,
            "cancellation_rate": 0.03,
            "response_time_minutes": 5,
            "reliability_score": 0.92,
            "current_workload": 2,
        }
        p = client.post("/api/v1/ml/helper-suitability/predict", json=valid_payload)
        assert p.status_code == 200
        body = p.json()
        assert body["success"] is True
        assert body["model"] == "Random Forest"
        assert body["data_provenance"] == "synthetic_training_data"
        assert body["prediction"]["suitability_label"] == 1
        assert body["prediction"]["suitability"] == "Suitable"
        assert 0.0 <= body["prediction"]["suitability_probability"] <= 1.0
        assert len(body["explanation"]["important_factors"]) >= 1

        # Invalid input rejection (out-of-range skill_match)
        bad_payload = {**valid_payload, "skill_match": 1.8}
        bad_res = client.post("/api/v1/ml/helper-suitability/predict", json=bad_payload)
        assert bad_res.status_code == 422

        # Missing required field rejection
        missing_payload = dict(valid_payload)
        del missing_payload["distance_km"]
        miss_res = client.post("/api/v1/ml/helper-suitability/predict", json=missing_payload)
        assert miss_res.status_code == 422


def test_path_resolution_from_ml_service_dir_and_no_sklearn_warnings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(ML_SERVICE_ROOT)
    hs_svc = HelperSuitabilityService()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        hs_svc.load()
    sklearn_warnings = [w for w in caught if "InconsistentVersionWarning" in w.category.__name__]
    assert sklearn_warnings == []
    assert hs_svc.pipeline is not None

    missing_hs = HelperSuitabilityService(artifacts_dir=ML_SERVICE_ROOT / "does_not_exist_model3")
    with pytest.raises(FileNotFoundError):
        missing_hs.load()


def test_malformed_metadata_json_leaves_model3_unloaded_and_degraded(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    bad_dir = tmp_path / "bad_model3"
    bad_dir.mkdir()
    shutil.copy2(
        REPO_ROOT / "models" / "helper_suitability" / "helper_suitability_pipeline.joblib",
        bad_dir / "helper_suitability_pipeline.joblib",
    )
    (bad_dir / "model_metadata.json").write_text("{invalid json", encoding="utf-8")

    hs_svc = HelperSuitabilityService()
    hs_svc.load()
    assert hs_svc.pipeline is not None

    hs_svc.artifacts_dir = bad_dir
    with pytest.raises(json.JSONDecodeError):
        hs_svc.load()
    assert hs_svc.pipeline is None

    list_dir = tmp_path / "list_model3"
    list_dir.mkdir()
    shutil.copy2(
        bad_dir / "helper_suitability_pipeline.joblib",
        list_dir / "helper_suitability_pipeline.joblib",
    )
    (list_dir / "model_metadata.json").write_text('["not", "a", "dict"]', encoding="utf-8")
    with pytest.raises(ValueError):
        HelperSuitabilityService(artifacts_dir=list_dir).load()

    monkeypatch.setenv("MODEL3_ARTIFACTS_DIR", str(bad_dir))
    with TestClient(app) as client:
        h = client.get("/health")
        assert h.status_code == 200
        h_json = h.json()
        assert h_json["status"] == "degraded"
        assert h_json["model1_loaded"] is True
        assert h_json["model3_loaded"] is False
        assert h_json["model4_loaded"] is True
        assert "model3" in h_json["model_errors"]

        hs_health = client.get("/api/v1/ml/helper-suitability/health")
        assert hs_health.status_code == 200
        assert hs_health.json()["status"] == "unavailable"
        assert hs_health.json()["model_loaded"] is False

        hs_res = client.post(
            "/api/v1/ml/helper-suitability/predict",
            json={
                "required_skill": "Furniture Moving",
                "helper_skills": ["Furniture Moving"],
                "skill_match": 0.95,
                "distance_km": 2.1,
                "availability": 1,
                "experience_years": 4,
                "rating": 4.8,
                "completed_jobs": 85,
                "cancellation_rate": 0.03,
                "response_time_minutes": 5,
                "reliability_score": 0.92,
                "current_workload": 2,
            },
        )
        assert hs_res.status_code == 503

        # Healthy sibling models remain operational
        cls_res = client.post("/api/ml/classify", json={"request_text": "My ceiling fan is sparking"})
        assert cls_res.status_code == 200
