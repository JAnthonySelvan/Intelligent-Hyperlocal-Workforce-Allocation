# Phase A ML Service Stabilization — Complete Read-Only Git Audit

**Repository Root:** `C:\final year project\intelligent man power work distribution\Intelligent-Hyperlocal-Workforce-Allocation`  
**Audit Date:** 2026-12-03  
**Mode:** Strictly Read-Only Audit (created only `docs/PHASE_A_GIT_FINAL_AUDIT.md`; zero staging, committing, pushing, resetting, or modifying of code/tests/docs/artifacts/datasets)

---

## Step 1 – Repository State

### `git rev-parse --show-toplevel`
```text
C:/final year project/intelligent man power work distribution/Intelligent-Hyperlocal-Workforce-Allocation
```

### `git branch --show-current`
```text
main
```

### `git log -1 --oneline`
```text
e386b3c Implement Model 3 (Helper Suitability) and Model 4 (XGBoost Price Prediction)
```

### `git status --short --untracked-files=all`
*(Captured before creating `docs/PHASE_A_GIT_FINAL_AUDIT.md`; after creation, `?? docs/PHASE_A_GIT_FINAL_AUDIT.md` also appears.)*
```text
 M ml-service/app/main.py
 M ml-service/app/ml/helper_suitability/train.py
 M ml-service/app/ml/price_prediction/train.py
 M ml-service/app/services/classification_service.py
 M ml-service/app/services/helper_suitability_service.py
 M ml-service/app/services/price_prediction_service.py
 M ml-service/requirements.txt
 M ml-service/tests/test_classification_api.py
 M tests/ml/test_helper_suitability.py
 M tests/ml/test_price_prediction.py
?? docs/COMPLETE_ML_MODEL_STATUS_REPORT.md
?? docs/PHASE_B_STEP_1_TAXONOMY_AUDIT.md
?? docs/PHASE_B_STEP_2_CANONICAL_TAXONOMY_DESIGN.md
```

### `git status`
```text
On branch main
Your branch is up to date with 'origin/main'.

Changes not staged for commit:
  (use "git add <file>..." to update what will be committed)
  (use "git restore <file>..." to discard changes in working directory)
	modified:   ml-service/app/main.py
	modified:   ml-service/app/ml/helper_suitability/train.py
	modified:   ml-service/app/ml/price_prediction/train.py
	modified:   ml-service/app/services/classification_service.py
	modified:   ml-service/app/services/helper_suitability_service.py
	modified:   ml-service/app/services/price_prediction_service.py
	modified:   ml-service/requirements.txt
	modified:   ml-service/tests/test_classification_api.py
	modified:   tests/ml/test_helper_suitability.py
	modified:   tests/ml/test_price_prediction.py

Untracked files:
  (use "git add <file>..." to include in what will be committed)
	docs/COMPLETE_ML_MODEL_STATUS_REPORT.md
	docs/PHASE_B_STEP_1_TAXONOMY_AUDIT.md
	docs/PHASE_B_STEP_2_CANONICAL_TAXONOMY_DESIGN.md

no changes added to commit (use "git add" and/or "git commit -a")
```

---

## Step 2 – Staging Audit

### `git diff --cached --name-status`
```text
(empty output — 0 staged changes)
```

### `git diff --cached --stat`
```text
(empty output — 0 staged changes)
```

### `git diff --cached --check`
```text
(empty output — 0 whitespace/conflict markers in index; exit code 0)
```

**Staging Confirmation:** Confirmed that **zero changes are staged** in the Git index.

---

## Step 3 – Unstaged Change Inventory

### `git diff --name-status`
```text
warning: in the working copy of 'ml-service/tests/test_classification_api.py', LF will be replaced by CRLF the next time Git touches it
M	ml-service/app/main.py
M	ml-service/app/ml/helper_suitability/train.py
M	ml-service/app/ml/price_prediction/train.py
M	ml-service/app/services/classification_service.py
M	ml-service/app/services/helper_suitability_service.py
M	ml-service/app/services/price_prediction_service.py
M	ml-service/requirements.txt
M	ml-service/tests/test_classification_api.py
M	tests/ml/test_helper_suitability.py
M	tests/ml/test_price_prediction.py
```

### `git diff --stat`
```text
warning: in the working copy of 'ml-service/tests/test_classification_api.py', LF will be replaced by CRLF the next time Git touches it
 ml-service/app/main.py                             |  46 ++++++--
 ml-service/app/ml/helper_suitability/train.py      |   3 +-
 ml-service/app/ml/price_prediction/train.py        |   3 +-
 ml-service/app/services/classification_service.py  |  22 +++-
 .../app/services/helper_suitability_service.py     |  43 +++++--
 .../app/services/price_prediction_service.py       |  38 ++++--
 ml-service/requirements.txt                        |   2 +-
 ml-service/tests/test_classification_api.py        | 127 +++++++++++++++++++++
 tests/ml/test_helper_suitability.py                |  94 +++++++++++++++
 tests/ml/test_price_prediction.py                  |  95 +++++++++++++++
 10 files changed, 438 insertions(+), 35 deletions(-)
```

### `git diff --check`
```text
warning: in the working copy of 'ml-service/tests/test_classification_api.py', LF will be replaced by CRLF the next time Git touches it
EXIT:0
```

### Modified Tracked Files (`10`)
1. `ml-service/app/main.py`
2. `ml-service/app/ml/helper_suitability/train.py`
3. `ml-service/app/ml/price_prediction/train.py`
4. `ml-service/app/services/classification_service.py`
5. `ml-service/app/services/helper_suitability_service.py`
6. `ml-service/app/services/price_prediction_service.py`
7. `ml-service/requirements.txt`
8. `ml-service/tests/test_classification_api.py`
9. `tests/ml/test_helper_suitability.py`
10. `tests/ml/test_price_prediction.py`

### Untracked Files (`3` pre-audit; `+1` including this report)
1. `docs/COMPLETE_ML_MODEL_STATUS_REPORT.md`
2. `docs/PHASE_B_STEP_1_TAXONOMY_AUDIT.md`
3. `docs/PHASE_B_STEP_2_CANONICAL_TAXONOMY_DESIGN.md`
4. `docs/PHASE_A_GIT_FINAL_AUDIT.md` *(created by this audit)*

---

## Step 4 – Complete Source Code Diff (`--unified=5`)

### `git diff --unified=5 -- ml-service/app/main.py`
```diff
diff --git a/ml-service/app/main.py b/ml-service/app/main.py
index 6cc445c..75605d7 100644
--- a/ml-service/app/main.py
+++ b/ml-service/app/main.py
@@ -1,13 +1,14 @@
-"""FastAPI application entrypoint for Model 1 (Service Request Classification)."""
+"""FastAPI application entrypoint for Hyperlocal Workforce ML Service (Models 1, 3, 4)."""
 
 from __future__ import annotations
 
 import logging
 import sys
 from contextlib import asynccontextmanager
 from pathlib import Path
+from typing import Any
 
 from fastapi import FastAPI
 
 ML_SERVICE_ROOT = Path(__file__).resolve().parents[1]
 if str(ML_SERVICE_ROOT) not in sys.path:
@@ -22,24 +23,35 @@ from app.services.price_prediction_service import PricePredictionService
 
 logging.basicConfig(
     level=logging.INFO,
     format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
 )
+logger = logging.getLogger(__name__)
+
+
+def _load_model_service(name: str, service: Any, errors: dict[str, str]) -> Any:
+    """Load an individual model service without crashing healthy sibling models."""
+    try:
+        service.load()
+    except Exception as exc:
+        logger.exception("Failed to load %s during FastAPI startup: %s", name, exc)
+        errors[name] = f"{type(exc).__name__}: {exc}"
+    return service
 
 
 @asynccontextmanager
 async def lifespan(app: FastAPI):
-    cls_service = ClassificationService()
-    cls_service.load()
-    hs_service = HelperSuitabilityService()
-    hs_service.load()
-    pp_service = PricePredictionService()
-    pp_service.load()
+    load_errors: dict[str, str] = {}
+
+    cls_service = _load_model_service("model1", ClassificationService(), load_errors)
+    hs_service = _load_model_service("model3", HelperSuitabilityService(), load_errors)
+    pp_service = _load_model_service("model4", PricePredictionService(), load_errors)
 
     app.state.classification_service = cls_service
     app.state.helper_suitability_service = hs_service
     app.state.price_prediction_service = pp_service
+    app.state.model_load_errors = load_errors
     yield
 
 
 app = FastAPI(
     title="Intelligent Hyperlocal Workforce ML Service",
@@ -55,11 +67,21 @@ app.include_router(price_prediction_router)
 @app.get("/health")
 def health() -> dict[str, object]:
     cls_loaded = getattr(app.state, "classification_service", None)
     hs_loaded = getattr(app.state, "helper_suitability_service", None)
     pp_loaded = getattr(app.state, "price_prediction_service", None)
-    return {
-        "status": "ok",
-        "model1_loaded": bool(cls_loaded and cls_loaded.model is not None),
-        "model3_loaded": bool(hs_loaded and hs_loaded.pipeline is not None),
-        "model4_loaded": bool(pp_loaded and pp_loaded.pipeline is not None),
+    load_errors: dict[str, str] = getattr(app.state, "model_load_errors", {})
+
+    model1_ok = bool(cls_loaded and cls_loaded.model is not None) and "model1" not in load_errors
+    model3_ok = bool(hs_loaded and hs_loaded.pipeline is not None) and "model3" not in load_errors
+    model4_ok = bool(pp_loaded and pp_loaded.pipeline is not None) and "model4" not in load_errors
+    all_loaded = model1_ok and model3_ok and model4_ok and not load_errors
+
+    payload: dict[str, object] = {
+        "status": "ok" if all_loaded else "degraded",
+        "model1_loaded": model1_ok,
+        "model3_loaded": model3_ok,
+        "model4_loaded": model4_ok,
     }
+    if load_errors:
+        payload["model_errors"] = load_errors
+    return payload
```

### `git diff --unified=5 -- ml-service/app/ml/helper_suitability/train.py`
```diff
diff --git a/ml-service/app/ml/helper_suitability/train.py b/ml-service/app/ml/helper_suitability/train.py
index def8d30..b759e04 100644
--- a/ml-service/app/ml/helper_suitability/train.py
+++ b/ml-service/app/ml/helper_suitability/train.py
@@ -65,13 +65,14 @@ def compute_binary_metrics(
 def train_and_tune(
     raw_csv: Path = Path("datasets/raw/helper_suitability_synthetic.csv"),
     processed_dir: Path = Path("datasets/processed"),
     artifacts_dir: Path = Path("models/helper_suitability"),
     seed: int = 42,
+    validation_report_path: Path | None = Path("datasets/reports/helper_suitability_validation_report.md"),
 ) -> dict[str, Any]:
     df = pd.read_csv(raw_csv)
-    val_res = validate_helper_suitability_df(df)
+    val_res = validate_helper_suitability_df(df, report_path=validation_report_path)
     if not val_res.is_valid:
         raise ValueError(f"Dataset validation failed: {val_res.errors}")
 
     train_df, val_df, test_df = grouped_stratified_split(
         df, group_col="helper_id", seed=seed, out_dir=processed_dir
```

### `git diff --unified=5 -- ml-service/app/ml/price_prediction/train.py`
```diff
diff --git a/ml-service/app/ml/price_prediction/train.py b/ml-service/app/ml/price_prediction/train.py
index 8f17a2b..1c7d61a 100644
--- a/ml-service/app/ml/price_prediction/train.py
+++ b/ml-service/app/ml/price_prediction/train.py
@@ -53,13 +53,14 @@ def compute_regression_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[s
 def train_and_tune(
     raw_csv: Path = Path("datasets/raw/service_price_synthetic.csv"),
     processed_dir: Path = Path("datasets/processed"),
     artifacts_dir: Path = Path("models/price_prediction"),
     seed: int = 42,
+    validation_report_path: Path | None = Path("datasets/reports/service_price_validation_report.md"),
 ) -> dict[str, Any]:
     df = pd.read_csv(raw_csv)
-    val_res = validate_service_price_df(df)
+    val_res = validate_service_price_df(df, report_path=validation_report_path)
     if not val_res.is_valid:
         raise ValueError(f"Dataset validation failed: {val_res.errors}")
 
     train_df, val_df, test_df = group_split_service_price(
         df, group_col="booking_scenario_id", seed=seed, out_dir=processed_dir
```

### `git diff --unified=5 -- ml-service/app/services/classification_service.py`
```diff
diff --git a/ml-service/app/services/classification_service.py b/ml-service/app/services/classification_service.py
index aad0082..07ca8a3 100644
--- a/ml-service/app/services/classification_service.py
+++ b/ml-service/app/services/classification_service.py
@@ -67,19 +67,35 @@ class ClassificationService:
         self.metadata_path = (metadata_path or (Path(env_meta) if env_meta else DEFAULT_METADATA_PATH)).resolve()
         self.model: Any = None
         self.version: str = "1.0.0"
 
     def load(self) -> None:
+        self.model = None
+        self.version = "1.0.0"
+
         if not self.model_path.exists():
             logger.error("Model 1 artifact not found at %s", self.model_path)
             raise FileNotFoundError(f"Model 1 artifact not found at {self.model_path}")
-        self.model = joblib.load(self.model_path)
+
+        loaded_model = joblib.load(self.model_path)
+        loaded_version = "1.0.0"
         if self.metadata_path.exists():
             meta = json.loads(self.metadata_path.read_text(encoding="utf-8"))
-            self.version = str(meta.get("version", "1.0.0"))
+            if not isinstance(meta, dict):
+                raise ValueError(
+                    f"Model 1 metadata at {self.metadata_path} must be a JSON object."
+                )
+            loaded_version = str(meta.get("version", "1.0.0"))
         else:
-            logger.warning("Model 1 metadata file not found at %s; using default version %s", self.metadata_path, self.version)
+            logger.warning(
+                "Model 1 metadata file not found at %s; using default version %s",
+                self.metadata_path,
+                loaded_version,
+            )
+
+        self.model = loaded_model
+        self.version = loaded_version
         logger.info("Loaded Model 1 from %s", self.model_path)
 
     def _word_feature_nnz(self, text: str) -> int | None:
         features = getattr(self.model, "named_steps", {}).get("features")
         if features is None or not hasattr(features, "transformer_list"):
```

### `git diff --unified=5 -- ml-service/app/services/helper_suitability_service.py`
```diff
diff --git a/ml-service/app/services/helper_suitability_service.py b/ml-service/app/services/helper_suitability_service.py
index 84093b9..2d40c8c 100644
--- a/ml-service/app/services/helper_suitability_service.py
+++ b/ml-service/app/services/helper_suitability_service.py
@@ -2,10 +2,11 @@
 
 from __future__ import annotations
 
 import json
 import logging
+import os
 from pathlib import Path
 from typing import Any
 
 import joblib
 import pandas as pd
@@ -13,31 +14,55 @@ import pandas as pd
 from app.ml.helper_suitability.explainability import explain_single_prediction
 from app.ml.helper_suitability.preprocessing import INPUT_FEATURES
 
 logger = logging.getLogger(__name__)
 
+REPO_ROOT = Path(__file__).resolve().parents[3]
+DEFAULT_ARTIFACTS_DIR = REPO_ROOT / "models" / "helper_suitability"
+
 
 class HelperSuitabilityService:
     def __init__(
         self,
-        artifacts_dir: Path = Path("models/helper_suitability"),
+        artifacts_dir: Path | None = None,
     ) -> None:
-        self.artifacts_dir = artifacts_dir
+        env_dir = os.environ.get("MODEL3_ARTIFACTS_DIR")
+        self.artifacts_dir = (
+            artifacts_dir or (Path(env_dir) if env_dir else DEFAULT_ARTIFACTS_DIR)
+        ).resolve()
         self.pipeline: Any = None
         self.version: str = "1.0.0"
 
     def load(self) -> None:
+        self.pipeline = None
+        self.version = "1.0.0"
+
         pipe_path = self.artifacts_dir / "helper_suitability_pipeline.joblib"
         meta_path = self.artifacts_dir / "model_metadata.json"
-        if pipe_path.exists():
-            self.pipeline = joblib.load(pipe_path)
-            if meta_path.exists():
-                meta = json.loads(meta_path.read_text(encoding="utf-8"))
-                self.version = str(meta.get("model_version", "1.0.0"))
-            logger.info("Loaded Model 3 helper suitability pipeline (v%s)", self.version)
+        if not pipe_path.exists():
+            logger.error("Model 3 pipeline artifact not found at %s", pipe_path)
+            raise FileNotFoundError(f"Model 3 pipeline artifact not found at {pipe_path}")
+
+        loaded_pipeline = joblib.load(pipe_path)
+        loaded_version = "1.0.0"
+        if meta_path.exists():
+            meta = json.loads(meta_path.read_text(encoding="utf-8"))
+            if not isinstance(meta, dict):
+                raise ValueError(
+                    f"Model 3 metadata at {meta_path} must be a JSON object."
+                )
+            loaded_version = str(meta.get("model_version", "1.0.0"))
         else:
-            logger.warning("Model 3 pipeline artifact not found")
+            logger.warning(
+                "Model 3 metadata file not found at %s; using default version %s",
+                meta_path,
+                loaded_version,
+            )
+
+        self.pipeline = loaded_pipeline
+        self.version = loaded_version
+        logger.info("Loaded Model 3 helper suitability pipeline from %s (v%s)", pipe_path, self.version)
 
     def predict(self, payload: dict[str, Any]) -> dict[str, Any]:
         if self.pipeline is None:
             raise RuntimeError("Helper suitability model is not loaded.")
 
```

### `git diff --unified=5 -- ml-service/app/services/price_prediction_service.py`
```diff
diff --git a/ml-service/app/services/price_prediction_service.py b/ml-service/app/services/price_prediction_service.py
index 0c2a711..54a8f10 100644
--- a/ml-service/app/services/price_prediction_service.py
+++ b/ml-service/app/services/price_prediction_service.py
@@ -2,10 +2,11 @@
 
 from __future__ import annotations
 
 import json
 import logging
+import os
 from pathlib import Path
 from typing import Any
 
 import joblib
 import pandas as pd
@@ -18,25 +19,46 @@ REPO_ROOT = Path(__file__).resolve().parents[3]
 DEFAULT_ARTIFACTS_DIR = REPO_ROOT / "models" / "price_prediction"
 
 
 class PricePredictionService:
     def __init__(self, artifacts_dir: Path | None = None) -> None:
-        self.artifacts_dir = (artifacts_dir or DEFAULT_ARTIFACTS_DIR).resolve()
+        env_dir = os.environ.get("MODEL4_ARTIFACTS_DIR")
+        self.artifacts_dir = (
+            artifacts_dir or (Path(env_dir) if env_dir else DEFAULT_ARTIFACTS_DIR)
+        ).resolve()
         self.pipeline: Any = None
         self.version: str = "1.0.0"
 
     def load(self) -> None:
+        self.pipeline = None
+        self.version = "1.0.0"
+
         pipe_path = self.artifacts_dir / "xgboost_price_pipeline.joblib"
         meta_path = self.artifacts_dir / "model_metadata.json"
-        if pipe_path.exists():
-            self.pipeline = joblib.load(pipe_path)
-            if meta_path.exists():
-                meta = json.loads(meta_path.read_text(encoding="utf-8"))
-                self.version = str(meta.get("model_version", "1.0.0"))
-            logger.info("Loaded Model 4 price prediction pipeline (v%s)", self.version)
+        if not pipe_path.exists():
+            logger.error("Model 4 pipeline artifact not found at %s", pipe_path)
+            raise FileNotFoundError(f"Model 4 pipeline artifact not found at {pipe_path}")
+
+        loaded_pipeline = joblib.load(pipe_path)
+        loaded_version = "1.0.0"
+        if meta_path.exists():
+            meta = json.loads(meta_path.read_text(encoding="utf-8"))
+            if not isinstance(meta, dict):
+                raise ValueError(
+                    f"Model 4 metadata at {meta_path} must be a JSON object."
+                )
+            loaded_version = str(meta.get("model_version", "1.0.0"))
         else:
-            logger.warning("Model 4 pipeline artifact not found")
+            logger.warning(
+                "Model 4 metadata file not found at %s; using default version %s",
+                meta_path,
+                loaded_version,
+            )
+
+        self.pipeline = loaded_pipeline
+        self.version = loaded_version
+        logger.info("Loaded Model 4 price prediction pipeline from %s (v%s)", pipe_path, self.version)
 
     def predict(self, payload: dict[str, Any]) -> dict[str, Any]:
         if self.pipeline is None:
             raise RuntimeError("Price prediction model is not loaded.")
 
```

### `git diff --unified=5 -- ml-service/requirements.txt`
```diff
diff --git a/ml-service/requirements.txt b/ml-service/requirements.txt
index 5afdb11..7e444b7 100644
--- a/ml-service/requirements.txt
+++ b/ml-service/requirements.txt
@@ -2,11 +2,11 @@ fastapi>=0.115.0
 uvicorn>=0.30.0
 pydantic>=2.0.0
 numpy>=1.26.0
 pandas>=2.2.0
 scipy>=1.12.0
-scikit-learn>=1.5.0
+scikit-learn==1.8.0
 xgboost>=2.0.0
 joblib>=1.4.0
 matplotlib>=3.8.0
 pyyaml>=6.0.0
 pytest>=8.0.0
```

### `git diff --unified=5 -- ml-service/tests/test_classification_api.py`
```text
warning: in the working copy of 'ml-service/tests/test_classification_api.py', LF will be replaced by CRLF the next time Git touches it
```
```diff
diff --git a/ml-service/tests/test_classification_api.py b/ml-service/tests/test_classification_api.py
index e2a3213..61c7723 100644
--- a/ml-service/tests/test_classification_api.py
+++ b/ml-service/tests/test_classification_api.py
@@ -1,9 +1,10 @@
 """Integration and unit tests for Model 1 Classification & FastAPI service."""
 
 from __future__ import annotations
 
+import json
 import sys
 import warnings
 from pathlib import Path
 
 import pytest
@@ -127,5 +128,131 @@ def test_path_resolution_from_ml_service_dir_and_no_sklearn_warnings(
 
     # Missing artifact paths must fail explicitly rather than hiding errors
     missing_cls = ClassificationService(model_path=ML_SERVICE_ROOT / "does_not_exist.joblib")
     with pytest.raises(FileNotFoundError):
         missing_cls.load()
+
+
+def test_isolated_model_failure_degraded_health_and_strict_503(
+    monkeypatch: pytest.MonkeyPatch,
+    tmp_path: Path,
+) -> None:
+    monkeypatch.setenv("MODEL4_ARTIFACTS_DIR", str(tmp_path / "missing_model4"))
+    with TestClient(app) as client:
+        h = client.get("/health")
+        assert h.status_code == 200
+        h_json = h.json()
+        assert h_json["status"] == "degraded"
+        assert h_json["model1_loaded"] is True
+        assert h_json["model3_loaded"] is True
+        assert h_json["model4_loaded"] is False
+        assert "model4" in h_json["model_errors"]
+
+        # Healthy sibling models continue working
+        cls_res = client.post(
+            "/api/ml/classify",
+            json={"request_text": "My ceiling fan is sparking"},
+        )
+        assert cls_res.status_code == 200
+        assert cls_res.json()["predicted_category"] == "Electrician"
+
+        # Unavailable model health & predict fail strictly
+        pp_health = client.get("/api/v1/ml/price-prediction/health")
+        assert pp_health.status_code == 200
+        assert pp_health.json()["status"] == "unavailable"
+        assert pp_health.json()["model_loaded"] is False
+
+        pp_res = client.post(
+            "/api/v1/ml/price-prediction/predict",
+            json={
+                "workflow_type": "customer_to_helper",
+                "service_category": "Furniture Moving",
+                "task_complexity": "Medium",
+                "expected_duration_hours": 4,
+                "distance_km": 5,
+                "number_of_workers": 2,
+                "urgency": "Normal",
+                "demand_level": "Medium",
+                "worker_experience_years": 4,
+                "time_of_day": "Morning",
+                "day_type": "Weekend",
+                "location_zone": "Urban",
+                "material_required": 0,
+            },
+        )
+        assert pp_res.status_code == 503
+
+
+def test_malformed_metadata_json_leaves_model1_unloaded_and_degraded(
+    monkeypatch: pytest.MonkeyPatch,
+    tmp_path: Path,
+) -> None:
+    bad_meta = tmp_path / "bad_model1_meta.json"
+    bad_meta.write_text("{invalid json", encoding="utf-8")
+    list_meta = tmp_path / "list_model1_meta.json"
+    list_meta.write_text('["not", "a", "dict"]', encoding="utf-8")
+
+    # Even if loaded previously, a subsequent failed load must leave model unloaded
+    cls_svc = ClassificationService()
+    cls_svc.load()
+    assert cls_svc.model is not None
+
+    cls_svc.metadata_path = bad_meta
+    with pytest.raises(json.JSONDecodeError):
+        cls_svc.load()
+    assert cls_svc.model is None
+
+    cls_list = ClassificationService(metadata_path=list_meta)
+    with pytest.raises(ValueError):
+        cls_list.load()
+    assert cls_list.model is None
+
+    monkeypatch.setenv("MODEL1_METADATA_PATH", str(bad_meta))
+    with TestClient(app) as client:
+        h = client.get("/health")
+        assert h.status_code == 200
+        h_json = h.json()
+        assert h_json["status"] == "degraded"
+        assert h_json["model1_loaded"] is False
+        assert h_json["model3_loaded"] is True
+        assert h_json["model4_loaded"] is True
+        assert "model1" in h_json["model_errors"]
+
+        cls_res = client.post("/api/ml/classify", json={"request_text": "My ceiling fan is sparking"})
+        assert cls_res.status_code == 503
+
+        # Healthy sibling models remain operational
+        hs_res = client.post(
+            "/api/v1/ml/helper-suitability/predict",
+            json={
+                "required_skill": "Furniture Moving",
+                "helper_skills": ["Furniture Moving"],
+                "skill_match": 0.95,
+                "distance_km": 2.1,
+                "availability": 1,
+                "experience_years": 4,
+                "rating": 4.8,
+                "completed_jobs": 85,
+                "cancellation_rate": 0.03,
+                "response_time_minutes": 5,
+                "reliability_score": 0.92,
+                "current_workload": 2,
+            },
+        )
+        assert hs_res.status_code == 200
+
+
+def test_health_reports_degraded_even_if_partial_model_object_present(
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    def broken_load(self) -> None:
+        self.model = object()
+        raise RuntimeError("Simulated post-load metadata failure")
+
+    monkeypatch.setattr(ClassificationService, "load", broken_load)
+    with TestClient(app) as client:
+        h = client.get("/health")
+        assert h.status_code == 200
+        h_json = h.json()
+        assert h_json["status"] == "degraded"
+        assert h_json["model1_loaded"] is False
+        assert "model1" in h_json["model_errors"]
```

### `git diff --unified=5 -- tests/ml/test_helper_suitability.py`
```diff
diff --git a/tests/ml/test_helper_suitability.py b/tests/ml/test_helper_suitability.py
index ed2eaed..ea257fb 100644
--- a/tests/ml/test_helper_suitability.py
+++ b/tests/ml/test_helper_suitability.py
@@ -1,14 +1,18 @@
 """Automated unit & integration tests for Model 3 (Helper Suitability)."""
 
 from __future__ import annotations
 
+import json
+import shutil
 import sys
+import warnings
 from pathlib import Path
 
 import joblib
 import pandas as pd
+import pytest
 from fastapi.testclient import TestClient
 
 REPO_ROOT = Path(__file__).resolve().parents[2]
 ML_SERVICE_ROOT = REPO_ROOT / "ml-service"
 if str(ML_SERVICE_ROOT) not in sys.path:
@@ -22,10 +26,11 @@ from app.ml.helper_suitability.preprocessing import (
     build_preprocessor,
     extract_features_and_target,
     grouped_stratified_split,
 )
 from app.ml.helper_suitability.train import train_and_tune
+from app.services.helper_suitability_service import HelperSuitabilityService
 
 
 def test_dataset_generation_and_reproducibility() -> None:
     df1 = generate_synthetic_dataset(n_records=300, seed=42, out_csv=None, labeling_report_path=None)
     df2 = generate_synthetic_dataset(n_records=300, seed=42, out_csv=None, labeling_report_path=None)
@@ -74,10 +79,11 @@ def test_model_training_and_artifact_loading(tmp_path: Path) -> None:
     meta = train_and_tune(
         raw_csv=raw_csv,
         processed_dir=tmp_path / "processed",
         artifacts_dir=tmp_path / "artifacts",
         seed=42,
+        validation_report_path=None,
     )
     assert meta["algorithm"] == "RandomForestClassifier"
     pipe = joblib.load(tmp_path / "artifacts" / "helper_suitability_pipeline.joblib")
     sample = pd.DataFrame(
         [
@@ -148,5 +154,93 @@ def test_api_health_and_predictions() -> None:
         # Missing required field rejection
         missing_payload = dict(valid_payload)
         del missing_payload["distance_km"]
         miss_res = client.post("/api/v1/ml/helper-suitability/predict", json=missing_payload)
         assert miss_res.status_code == 422
+
+
+def test_path_resolution_from_ml_service_dir_and_no_sklearn_warnings(
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    monkeypatch.chdir(ML_SERVICE_ROOT)
+    hs_svc = HelperSuitabilityService()
+    with warnings.catch_warnings(record=True) as caught:
+        warnings.simplefilter("always")
+        hs_svc.load()
+    sklearn_warnings = [w for w in caught if "InconsistentVersionWarning" in w.category.__name__]
+    assert sklearn_warnings == []
+    assert hs_svc.pipeline is not None
+
+    missing_hs = HelperSuitabilityService(artifacts_dir=ML_SERVICE_ROOT / "does_not_exist_model3")
+    with pytest.raises(FileNotFoundError):
+        missing_hs.load()
+
+
+def test_malformed_metadata_json_leaves_model3_unloaded_and_degraded(
+    monkeypatch: pytest.MonkeyPatch,
+    tmp_path: Path,
+) -> None:
+    bad_dir = tmp_path / "bad_model3"
+    bad_dir.mkdir()
+    shutil.copy2(
+        REPO_ROOT / "models" / "helper_suitability" / "helper_suitability_pipeline.joblib",
+        bad_dir / "helper_suitability_pipeline.joblib",
+    )
+    (bad_dir / "model_metadata.json").write_text("{invalid json", encoding="utf-8")
+
+    hs_svc = HelperSuitabilityService()
+    hs_svc.load()
+    assert hs_svc.pipeline is not None
+
+    hs_svc.artifacts_dir = bad_dir
+    with pytest.raises(json.JSONDecodeError):
+        hs_svc.load()
+    assert hs_svc.pipeline is None
+
+    list_dir = tmp_path / "list_model3"
+    list_dir.mkdir()
+    shutil.copy2(
+        bad_dir / "helper_suitability_pipeline.joblib",
+        list_dir / "helper_suitability_pipeline.joblib",
+    )
+    (list_dir / "model_metadata.json").write_text('["not", "a", "dict"]', encoding="utf-8")
+    with pytest.raises(ValueError):
+        HelperSuitabilityService(artifacts_dir=list_dir).load()
+
+    monkeypatch.setenv("MODEL3_ARTIFACTS_DIR", str(bad_dir))
+    with TestClient(app) as client:
+        h = client.get("/health")
+        assert h.status_code == 200
+        h_json = h.json()
+        assert h_json["status"] == "degraded"
+        assert h_json["model1_loaded"] is True
+        assert h_json["model3_loaded"] is False
+        assert h_json["model4_loaded"] is True
+        assert "model3" in h_json["model_errors"]
+
+        hs_health = client.get("/api/v1/ml/helper-suitability/health")
+        assert hs_health.status_code == 200
+        assert hs_health.json()["status"] == "unavailable"
+        assert hs_health.json()["model_loaded"] is False
+
+        hs_res = client.post(
+            "/api/v1/ml/helper-suitability/predict",
+            json={
+                "required_skill": "Furniture Moving",
+                "helper_skills": ["Furniture Moving"],
+                "skill_match": 0.95,
+                "distance_km": 2.1,
+                "availability": 1,
+                "experience_years": 4,
+                "rating": 4.8,
+                "completed_jobs": 85,
+                "cancellation_rate": 0.03,
+                "response_time_minutes": 5,
+                "reliability_score": 0.92,
+                "current_workload": 2,
+            },
+        )
+        assert hs_res.status_code == 503
+
+        # Healthy sibling models remain operational
+        cls_res = client.post("/api/ml/classify", json={"request_text": "My ceiling fan is sparking"})
+        assert cls_res.status_code == 200
```

### `git diff --unified=5 -- tests/ml/test_price_prediction.py`
```diff
diff --git a/tests/ml/test_price_prediction.py b/tests/ml/test_price_prediction.py
index 09cd32a..e7c918e 100644
--- a/tests/ml/test_price_prediction.py
+++ b/tests/ml/test_price_prediction.py
@@ -1,14 +1,18 @@
 """Automated unit & integration tests for Model 4 (XGBoost Price Prediction)."""
 
 from __future__ import annotations
 
+import json
+import shutil
 import sys
+import warnings
 from pathlib import Path
 
 import joblib
 import pandas as pd
+import pytest
 from fastapi.testclient import TestClient
 
 REPO_ROOT = Path(__file__).resolve().parents[2]
 ML_SERVICE_ROOT = REPO_ROOT / "ml-service"
 if str(ML_SERVICE_ROOT) not in sys.path:
@@ -23,10 +27,11 @@ from app.ml.price_prediction.preprocessing import (
     build_preprocessor,
     extract_features_and_target,
     group_split_service_price,
 )
 from app.ml.price_prediction.train import train_and_tune
+from app.services.price_prediction_service import PricePredictionService
 
 
 def test_synthetic_data_generation_and_reproducibility() -> None:
     df1 = generate_service_price_dataset(n_records=250, seed=42, out_csv=None, rules_report_path=None)
     df2 = generate_service_price_dataset(n_records=250, seed=42, out_csv=None, rules_report_path=None)
@@ -72,10 +77,11 @@ def test_training_saving_loading_and_prediction(tmp_path: Path) -> None:
     meta = train_and_tune(
         raw_csv=raw_csv,
         processed_dir=tmp_path / "processed",
         artifacts_dir=tmp_path / "artifacts",
         seed=42,
+        validation_report_path=None,
     )
     assert meta["algorithm"] == "XGBRegressor"
     pipe_path = tmp_path / "artifacts" / "xgboost_price_pipeline.joblib"
     assert pipe_path.exists()
     pipe = joblib.load(pipe_path)
@@ -152,5 +158,94 @@ def test_api_health_prediction_and_validation() -> None:
 
         # Missing field rejected
         miss = dict(valid_payload)
         del miss["urgency"]
         assert client.post("/api/v1/ml/price-prediction/predict", json=miss).status_code == 422
+
+
+def test_path_resolution_from_ml_service_dir_and_no_sklearn_warnings(
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    monkeypatch.chdir(ML_SERVICE_ROOT)
+    pp_svc = PricePredictionService()
+    with warnings.catch_warnings(record=True) as caught:
+        warnings.simplefilter("always")
+        pp_svc.load()
+    sklearn_warnings = [w for w in caught if "InconsistentVersionWarning" in w.category.__name__]
+    assert sklearn_warnings == []
+    assert pp_svc.pipeline is not None
+
+    missing_pp = PricePredictionService(artifacts_dir=ML_SERVICE_ROOT / "does_not_exist_model4")
+    with pytest.raises(FileNotFoundError):
+        missing_pp.load()
+
+
+def test_malformed_metadata_json_leaves_model4_unloaded_and_degraded(
+    monkeypatch: pytest.MonkeyPatch,
+    tmp_path: Path,
+) -> None:
+    bad_dir = tmp_path / "bad_model4"
+    bad_dir.mkdir()
+    shutil.copy2(
+        REPO_ROOT / "models" / "price_prediction" / "xgboost_price_pipeline.joblib",
+        bad_dir / "xgboost_price_pipeline.joblib",
+    )
+    (bad_dir / "model_metadata.json").write_text("{invalid json", encoding="utf-8")
+
+    pp_svc = PricePredictionService()
+    pp_svc.load()
+    assert pp_svc.pipeline is not None
+
+    pp_svc.artifacts_dir = bad_dir
+    with pytest.raises(json.JSONDecodeError):
+        pp_svc.load()
+    assert pp_svc.pipeline is None
+
+    list_dir = tmp_path / "list_model4"
+    list_dir.mkdir()
+    shutil.copy2(
+        bad_dir / "xgboost_price_pipeline.joblib",
+        list_dir / "xgboost_price_pipeline.joblib",
+    )
+    (list_dir / "model_metadata.json").write_text('["not", "a", "dict"]', encoding="utf-8")
+    with pytest.raises(ValueError):
+        PricePredictionService(artifacts_dir=list_dir).load()
+
+    monkeypatch.setenv("MODEL4_ARTIFACTS_DIR", str(bad_dir))
+    with TestClient(app) as client:
+        h = client.get("/health")
+        assert h.status_code == 200
+        h_json = h.json()
+        assert h_json["status"] == "degraded"
+        assert h_json["model1_loaded"] is True
+        assert h_json["model3_loaded"] is True
+        assert h_json["model4_loaded"] is False
+        assert "model4" in h_json["model_errors"]
+
+        pp_health = client.get("/api/v1/ml/price-prediction/health")
+        assert pp_health.status_code == 200
+        assert pp_health.json()["status"] == "unavailable"
+        assert pp_health.json()["model_loaded"] is False
+
+        pp_res = client.post(
+            "/api/v1/ml/price-prediction/predict",
+            json={
+                "workflow_type": "customer_to_helper",
+                "service_category": "Furniture Moving",
+                "task_complexity": "Medium",
+                "expected_duration_hours": 4,
+                "distance_km": 5,
+                "number_of_workers": 2,
+                "urgency": "Normal",
+                "demand_level": "Medium",
+                "worker_experience_years": 4,
+                "time_of_day": "Morning",
+                "day_type": "Weekend",
+                "location_zone": "Urban",
+                "material_required": 0,
+            },
+        )
+        assert pp_res.status_code == 503
+
+        # Healthy sibling models remain operational
+        cls_res = client.post("/api/ml/classify", json={"request_text": "My ceiling fan is sparking"})
+        assert cls_res.status_code == 200
```

---

## Step 5 – Documentation Audit (Complete Contents of Untracked Documentation)

### 5.1 `docs/COMPLETE_ML_MODEL_STATUS_REPORT.md`

````markdown
# Complete Machine Learning Model Inventory and Status Report

**Project:** Intelligent Hyperlocal Workforce Allocation and Service Recommendation System Using Machine Learning  
**Repository:** `Intelligent-Hyperlocal-Workforce-Allocation`  
**Git Base Commit & State:** `main` @ `e386b3c` + **Phase A Stabilization Working Tree** (`10` modified tracked files under `ml-service/` and `tests/ml/`, uncommitted)  
**Updated:** 2026-12-03 (Post-Phase A Verification)  

> **Scope & Accuracy Notice:** This report reflects actual source code, datasets, saved artifacts, dependency state, and executed test results after Phase A ML service stabilization. Existing trained model artifacts (`models/*.joblib`), datasets (`datasets/`), and checked-in validation reports were preserved unmodified without retraining.

---

## Executive Environment & Verification Snapshot

- **Python Environment (`.venv`)**: Python `3.13.14`
- **Installed Key Packages**: `fastapi 0.165.0`, `uvicorn 0.55.0`, `pydantic 2.14.4`, `numpy 2.5.5`, `pandas 3.1.2`, `scipy 1.18.1`, `scikit-learn 1.8.0` (pinned `==1.8.0` in `ml-service/requirements.txt`), `xgboost 3.4.1` (`xgboost>=2.0.0` in `ml-service/requirements.txt`), `joblib 1.6.0`, `matplotlib 3.11.2`, `PyYAML 6.0.4`, `pytest 9.2.0`, `httpx 0.29.0`.
- **FastAPI Startup & Fault-Isolated Loading**: `ml-service/app/main.py` loads **Model 1**, **Model 3**, and **Model 4** independently via `_load_model_service(...)` during `lifespan`. All three models load cleanly at startup. If any model fails artifact loading or metadata validation, sibling healthy models still initialize and serve, `GET /health` reports `"status": "degraded"` alongside `"model_errors"`, and calls to an unavailable prediction endpoint strictly return **HTTP `503`**.
- **Atomic Model Loading & Metadata Validation**: `ClassificationService`, `HelperSuitabilityService`, and `PricePredictionService` reset state on `load()` entry, load `.joblib` artifacts and parse/validate `dict` JSON metadata into local variables first, and assign instance attributes only after all checks pass—preventing partial loads.
- **Latest Observed Verification Results**:
  - `.\.venv\Scripts\python.exe -m pytest ml-service/tests tests/ml -v` → **`20 passed, 1 warning in 36.27s`** (`6/6` Model 1 & isolation tests, `7/7` Model 3 tests, `7/7` Model 4 tests; single `StarletteDeprecationWarning` on `httpx` in `TestClient`).
  - `.\.venv\Scripts\python.exe ml-service/predict_model1.py "My kitchen tap is leaking"` → **Passed** (`Plumber`, `94.45%` confidence).
  - *Note*: Loading `models/price_prediction/xgboost_price_pipeline.joblib` under `xgboost 3.4.1` succeeds and predicts accurately, though standalone unpickling emits an XGBoost cross-version pickle `UserWarning` (the Phase A constraint preserved existing artifacts without retraining).
- **Validation Report Protection**: `train_and_tune()` in Model 3 and Model 4 accepts `validation_report_path`, and automated tests pass `validation_report_path=None`, ensuring pytest runs never overwrite checked-in files under `datasets/reports/`.
- **Application Tiers Outside Active ML Models**: **Model 2 (Workforce Recommendation Engine)** (`Design/documentation only`), **Express backend** (`backend/.gitkeep`), **MongoDB integration**, and **React frontend** (`frontend/.gitkeep`) are **not yet implemented**.

---

## SECTION 1 – COMPLETE MODEL INVENTORY

### Inventory Summary Matrix

| ID / Slot | Model Name | Algorithm / Approach | Status Classification | Blocking Caveats |
|---|---|---|---|---|
| **Model 1** | Service Request Classification | Word + Char TF-IDF (`FeatureUnion`) + `LogisticRegression` + rule-based post-processing | **Fully implemented and tested (offline & API suite)** | All `6/6` automated tests pass (including atomic load, degraded isolation & CWD-independence); trained on 100% AI-generated / AI-assisted text (no real-world production validation yet) |
| **Model 2 (Former — Removed)** | Movie Recommendation Model (MovieLens) | SVD + Item-Item Collaborative Filtering | **Removed from active project** | Cleanly deleted in commit `5a3fbf0`; `/api/ml/recommendations` returns `404` |
| **Workforce Recommendation Engine (Planned Model 2 Slot)** | Hyperlocal Worker Matching & Hybrid Ranking Engine | Hybrid Content-Based Skill Similarity + Hard Pre-Filtering + Bayesian Prior + Context Re-Ranking | **Design/documentation only** | Only `docs/WORKFORCE_RECOMMENDATION_DESIGN_REFERENCE.md` (plus Phase B taxonomy design docs) exist; zero Model 2 code, API routes, datasets, artifacts, or tests are implemented |
| **Model 3** | Helper Suitability Prediction | `RandomForestClassifier` (scikit-learn `Pipeline` + `ColumnTransformer`) | **Fully implemented and tested (synthetic-data suite)** | All `7/7` unit & API tests pass (including `REPO_ROOT` path resolution, env override, atomic metadata validation & `503` degradation); trained 100% on synthetic rule-labeled data (not validated on live outcomes) |
| **Model 4** | Service Price Prediction | `XGBRegressor` (XGBoost + `ColumnTransformer`) | **Fully implemented and tested (synthetic-data suite)** | All `7/7` unit & API tests pass (`xgboost 3.4.1` installed; atomic metadata validation, `REPO_ROOT` path & `503` verified); trained 100% on synthetic pricing rules (not calibrated on real market wages) |
| **Post-Launch Feedback Loop & App Stack** | Sparse Collaborative Filtering, Rating/Review Loop, Express Backend, MongoDB & React Frontend | Observed-only sparse matrix + Express/Mongoose + React UI | **Not implemented** | `backend/.gitkeep` and `frontend/.gitkeep` only; no MongoDB schemas, Express APIs, or React frontend implemented |

---

### Detailed Inventory Entries

#### 1. Model 1 – Service Request Classification
- **Model Name and Number**: Model 1 — Service Request Classification (`TF-IDF + Logistic Regression`).
- **Purpose**: Automatically classify free-text customer home-service requests (English and code-mixed Tanglish) into one of 7 service categories and flag out-of-scope, ambiguous, or multi-service requests for clarification.
- **Problem It Solves**: Eliminates manual category selection errors and routes unstructured user requests to the correct hyperlocal service trade (`Electrician`, `Plumber`, `Carpenter`, `Cleaning`, `Helper`, `Painter`, `AC Technician`).
- **Algorithm Used**: `scikit-learn` `Pipeline` combining `FeatureUnion` (`word_tfidf` + `char_tfidf`) and multiclass `LogisticRegression(C=1.0, max_iter=1000, class_weight="balanced", random_state=42)`, wrapped with calibrated confidence/margin/regex gating in `ClassificationService`.
- **Input Features**: Single raw text string `request_text` (2 to 2,000 characters after whitespace trimming).
- **Expected Output**: `ClassificationResponse` JSON with `predicted_category`, `confidence`, `probabilities` across all 7 categories, `status` (`classified` | `ambiguous` | `potential_multi_service` | `out_of_scope`), `needs_clarification`, `secondary_categories`, `clarification_reason`, and `model_version`.
- **Dataset Used**:
  - `datasets/raw/service_requests_generated.csv` (`8,947` raw rows; `8,947` marked `Pending` in raw export)
  - `datasets/processed/service_requests_cleaned.csv` (`5,530` cleaned rows: `5,063` English, `467` Tanglish; `100%` `AI-generated` and `AI-assisted`)
  - Splits: `service_requests_train.csv` (`3,868`), `service_requests_validation.csv` (`831`), `service_requests_test.csv` (`831`).
  - Domain taxonomy reference: ESCO v1.2.1 CSVs in `datasets/model 1/` (`19` files, extracted from `datasets/ESCO dataset - v1.2.1 - classification - en - csv.zip`) and `datasets/metadata/{category_definitions.json,esco_terminology.json}`.
- **Training Script Location**: `ml-service/train_model1.py` (CLI testing script: `ml-service/predict_model1.py`).
- **Saved Model Artifact Location**:
  - `models/model1/model1_tfidf_logreg.joblib` (`2,749,588` bytes)
  - `models/model1/model1_metadata.json` (`9,164` bytes)
  - `models/model1/model1_classification_report.txt` (`1,472` bytes)
  - `models/model1/model1_confusion_matrix.png` (`76,004` bytes)
- **API Endpoint**: `POST /api/ml/classify` (plus shared `GET /health`).
- **Current Implementation Status**: **Fully implemented and tested (offline & API suite)** *(CLI inference, atomic `ClassificationService` loading with `REPO_ROOT` + `MODEL1_PATH`/`MODEL1_METADATA_PATH` env overrides, and all `6/6` tests in `ml-service/tests/test_classification_api.py` pass; remaining caveat is that the training corpus consists of AI-generated / AI-assisted text without human-reviewed or real-world production requests).*

---

#### 2. Historical Model 2 (Removed) & Planned Workforce Recommendation Engine
- **Former Model 2 (MovieLens Recommendation — Removed)**:
  - Previously implemented movie recommendation (`TruncatedSVD` + `NearestNeighbors` on MovieLens) in commit `b16cb20`. Completely removed in commit `5a3fbf0` (`Remove MovieLens recommendation model`) because MovieLens movies were unrelated to hyperlocal workforce allocation. Confirmed inactive via `ml-service/tests/test_classification_api.py` (`"model2_loaded"` removed from `/health`, `POST /api/ml/recommendations` returns `404`).
- **Planned Model 2 Slot — Workforce Recommendation Engine**:
  - **Model Name and Number**: Workforce Recommendation Engine (Planned Core Matching & Ranking Engine; occupies the vacated Model 2 domain role).
  - **Purpose**: Rank eligible hyperlocal workers for three workflows: `Customer -> Service Provider`, `Customer -> Helper`, and `Service Provider -> Helper`.
  - **Problem It Solves**: Selects and explains Top-K feasible, skilled, available, nearby, and reliable workers using operational constraints and domain skill matching rather than generic item popularity.
  - **Algorithm Used (Planned)**: Hard pre-filtering (category/role, availability & capacity, Haversine/`2dsphere` radius) + L2-normalized ESCO/trade skill cosine similarity + Bayesian-damped cold-start quality prior + hybrid context-aware re-ranking + post-launch sparse observed-only collaborative filtering (`scipy.sparse.csr_matrix`).
  - **Input Features (Planned)**: Task category/skills (`esco_terminology.json`, `category_definitions.json`), worker verified skills, location distance, live availability/schedule & workload, experience, rating, completion rate, response time.
  - **Expected Output (Planned)**: Ordered Top-K worker recommendations with calibrated scores and grounded observed explanations.
  - **Dataset Used**: None (no worker profile or booking interaction datasets exist in `datasets/`).
  - **Training Script Location**: None.
  - **Saved Model Artifact Location**: None.
  - **API Endpoint**: None implemented in `ml-service/app/`.
  - **Current Implementation Status**: **Design/documentation only** (`docs/WORKFORCE_RECOMMENDATION_DESIGN_REFERENCE.md` and note in `ml-service/README.md`).

---

#### 3. Model 3 – Helper Suitability Prediction
- **Model Name and Number**: Model 3 — Helper Suitability Prediction (`RandomForestClassifier`).
- **Purpose**: Binary classification predicting whether a candidate helper is `Suitable` (`1`) or `Unsuitable` (`0`) for a given helper task, accompanied by probability score and rule-derived factor explanations.
- **Problem It Solves**: Filters/evaluates `(task, helper)` compatibility across skill overlap, hyperlocal proximity, immediate availability, workload capacity, reliability, and cancellation risk before assignment.
- **Algorithm Used**: `RandomForestClassifier` (`n_estimators=300`, `max_depth=None`, `min_samples_split=4`, `min_samples_leaf=2`, `class_weight="balanced"`, `random_state=42`) inside a `scikit-learn` `Pipeline` with `ColumnTransformer`.
- **Input Features**: `11` model features (`10` numeric + `1` categorical) plus `helper_skills` (`list[str]`) validated at the API schema boundary (`12` fields total in `HelperSuitabilityRequest`). Note: `helper_skills` is accepted/validated by Pydantic but excluded (`remainder="drop"`) by `ColumnTransformer`—the model consumes precomputed `skill_match` instead.
- **Expected Output**: `HelperSuitabilityResponse` JSON with `prediction.suitability_label` (`0` or `1`), `prediction.suitability` (`"Suitable"` | `"Unsuitable"`), `prediction.suitability_probability`, `explanation.important_factors` (up to 4 rule-based strings), `data_provenance="synthetic_training_data"`, and a `research_note` caveat.
- **Dataset Used**:
  - `datasets/raw/helper_suitability_synthetic.csv` (`5,000` synthetic records across `600` tasks and `400` helpers, `seed=42`, labeled deterministically via `synthetic_rule_policy_v1`).
  - Splits (grouped by `helper_id`): `helper_suitability_train.csv` (`3,430`), `helper_suitability_validation.csv` (`788`), `helper_suitability_test.csv` (`782`).
- **Training Script Location**: `ml-service/app/ml/helper_suitability/train.py` (orchestrated with `generate_data.py`, `labeling.py`, `data_validation.py`, `preprocessing.py`, `evaluate.py`, `explainability.py`).
- **Saved Model Artifact Location**:
  - `models/helper_suitability/helper_suitability_pipeline.joblib` (`6,241,723` bytes)
  - `models/helper_suitability/model_metadata.json` (`3,790` bytes)
  - `models/helper_suitability/feature_names.json` (`1,026` bytes)
  - `models/helper_suitability/class_names.json` (`45` bytes)
- **API Endpoints**: `GET /api/v1/ml/helper-suitability/health` and `POST /api/v1/ml/helper-suitability/predict`.
- **Current Implementation Status**: **Fully implemented and tested (synthetic-data suite)** *(All `7/7` tests in `tests/ml/test_helper_suitability.py` pass; `HelperSuitabilityService` uses `REPO_ROOT` + `MODEL3_ARTIFACTS_DIR` env override, atomic loading with dict-validated metadata, explicit `FileNotFoundError`, and `503` unavailability handling; training data remains 100% synthetic rule-labeled).*

---

#### 4. Model 4 – Service Price Prediction
- **Model Name and Number**: Model 4 — Service Price Prediction (`XGBRegressor`).
- **Purpose**: Predict the agreed service/labour price in **Indian Rupees (INR)** before taxes (GST), platform fees, discounts, or separately billed hardware/materials across all three workflows (`customer_to_provider`, `customer_to_helper`, `provider_to_helper`).
- **Problem It Solves**: Provides pre-booking price estimation accounting for non-linear multiplicative interactions between task duration, worker count, trade base rates, complexity, urgency, demand, location zone, time of day, and weekend pricing.
- **Algorithm Used**: `XGBRegressor` (`n_estimators=400`, `max_depth=4`, `learning_rate=0.05`, `subsample=0.85`, `colsample_bytree=0.85`, `min_child_weight=3`, `reg_alpha=0.1`, `reg_lambda=1.0`, `objective="reg:squarederror"`) inside a `scikit-learn` `Pipeline` with `ColumnTransformer`.
- **Input Features**: `13` pre-booking features (`5` numeric: `expected_duration_hours`, `distance_km`, `number_of_workers`, `worker_experience_years`, `material_required`; `8` categorical: `workflow_type`, `service_category`, `task_complexity`, `urgency`, `demand_level`, `time_of_day`, `day_type`, `location_zone`).
- **Expected Output**: `PricePredictionResponse` JSON containing `prediction.estimated_price` (INR rounded to 2 decimals, clamped `>= 0.0`), `prediction.currency="INR"`, `model_metadata` (`model_version`, `data_provenance="synthetic_training_data"`), and `research_note`.
- **Dataset Used**:
  - `datasets/raw/service_price_synthetic.csv` (`5,000` synthetic records across `1,250` `booking_scenario_id` templates, `seed=42`, generated via `PricingAssumptions` + multiplicative formula with `±6%` Gaussian noise).
  - Splits (via `GroupShuffleSplit` on `booking_scenario_id`): `service_price_train.csv` (`3,401`), `service_price_validation.csv` (`771`), `service_price_test.csv` (`828`).
- **Training Script Location**: `ml-service/app/ml/price_prediction/train.py` (with `pricing_rules.py`, `price_generation.py`, `generate_data.py`, `data_validation.py`, `preprocessing.py`, `evaluate.py`, `explainability.py`, `error_analysis.py`).
- **Saved Model Artifact Location**:
  - `models/price_prediction/xgboost_price_pipeline.joblib` (`685,337` bytes)
  - `models/price_prediction/model_metadata.json` (`5,073` bytes)
  - `models/price_prediction/feature_names.json` (`2,298` bytes)
  - `models/price_prediction/preprocessing_metadata.json` (`269` bytes)
- **API Endpoints**: `GET /api/v1/ml/price-prediction/health` and `POST /api/v1/ml/price-prediction/predict`.
- **Current Implementation Status**: **Fully implemented and tested (synthetic-data suite)** *(`xgboost 3.4.1` is installed in `.venv`; all `7/7` tests in `tests/ml/test_price_prediction.py` pass; `PricePredictionService` uses `REPO_ROOT` + `MODEL4_ARTIFACTS_DIR` env override, atomic loading with dict-validated metadata, explicit `FileNotFoundError`, and `503` unavailability handling; training prices remain 100% synthetic rule-derived estimates).*

---

## SECTION 2 – MODEL-WISE TECHNICAL ANALYSIS

### A. Model 1 – Service Request Classification (`TF-IDF + Logistic Regression`)

1. **How the Model Works**:
   - The trained scikit-learn `Pipeline` transforms raw input text into a combined sparse vector of word 1–2 grams and boundary-aware character 3–5 grams (`char_wb`), then applies L2-regularized multinomial Logistic Regression to produce probability estimates across 7 service categories.
   - At inference time, `ClassificationService.predict()` wraps model probabilities with decision rules:
     - Checks explicit out-of-scope regexes (`_OUT_OF_SCOPE_PATTERNS`, e.g., medical, legal, food delivery, software/laptops, automotive) unless overridden by strong home-service cues (`_IN_DOMAIN_OVERRIDE_PATTERN`), plus checks zero word-vocabulary overlap (`word_nnz == 0` with `top1_prob < 0.38`) → returns `status = "out_of_scope"`, `predicted_category = "Out-of-Scope"`.
     - Checks multi-service connectors (`and`, `also`, `along with`, `as well as`, `plus`, `additionally`, `ooda serthu`, `appuram`) when `top1_prob >= 0.38` and `top2_prob >= 0.12` → returns `status = "potential_multi_service"`.
     - Checks `top1_prob < 0.38` (`CONFIDENCE_THRESHOLD`) or `top1_prob - top2_prob < 0.15` (`MARGIN_THRESHOLD`) → returns `status = "ambiguous"`.
     - Otherwise returns `status = "classified"` with optional `secondary_categories` (`prob >= 0.18`).
2. **Why This Algorithm Was Selected**:
   - Word + character n-grams handle domain keywords alongside misspellings, transliterations, and Tamil-English (`Tanglish`) morphology without needing heavy transformer inference or GPUs.
   - Logistic Regression provides calibrated probability scores (`predict_proba`) suitable for margin-based ambiguity detection, low-latency CPU serving, and small artifact size (`~2.75 MB`).
3. **Data Preprocessing**:
   - Input CSVs loaded with `dtype=str, keep_default_na=False` in `train_model1.py`.
   - API input trimmed via Pydantic `ClassificationRequest.strip_request_text` validator (`min_length=2, max_length=2000`).
   - Built-in vectorizer normalization: `lowercase=True`, `strip_accents="unicode"` (on `word_tfidf`).
   - Upstream deduplication & leak prevention documented in `datasets/metadata/split_metadata.json`: `8,947` raw generated requests → `5,530` cleaned records (`342` rejected / `3,072` rows in `datasets/review/pending_review.csv`), clustered into `5,499` atomic paraphrase/template families (`char_wb` 3–5 gram TF-IDF cosine `>= 0.72` or identical slot-masked skeleton) before splitting.
4. **Feature Engineering**:
   - `FeatureUnion` (`ml-service/train_model1.py:42-67`):
     - `word_tfidf`: `TfidfVectorizer(lowercase=True, strip_accents="unicode", ngram_range=(1, 2), min_df=2, max_features=25000, sublinear_tf=True)`
     - `char_tfidf`: `TfidfVectorizer(lowercase=True, analyzer="char_wb", ngram_range=(3, 5), min_df=3, max_features=30000, sublinear_tf=True)`
5. **Training Procedure**:
   - Group-aware 70/15/15 split stratified by `(category, language)` (`random_seed=42`): Train `3,868`, Validation `831`, Test `831`.
   - Grid search over `C in [0.25, 0.5, 1.0, 2.0, 4.0, 8.0]` evaluated on the validation split only (`max_iter=1000`, `class_weight="balanced"`).
   - Selected `C = 1.0` (first candidate achieving peak `val_accuracy = 0.9964`, `val_macro_f1 = 0.9962`; `C = 2.0, 4.0, 8.0` tied).
6. **Validation and Testing**:
   - Tuning/threshold calibration performed strictly on `validation` (`CONFIDENCE_THRESHOLD = 0.38`, `MARGIN_THRESHOLD = 0.15` calibrated against `validation` clean p01 and Tanglish minima noted in `classification_service.py:20-23`).
   - Automated test suite in `ml-service/tests/test_classification_api.py` (**`6/6` passed**):
     - `test_health_and_classification_endpoint` & `test_model1_validation_and_edge_cases`: verifies `/health`, MovieLens route removal (`404`), whitespace/empty `422` rejection, all 7 English categories, Tanglish input, OOS rejection, ambiguous flagging, and multi-service detection.
     - `test_path_resolution_from_ml_service_dir_and_no_sklearn_warnings`: loads `ClassificationService` from `ml-service/` without `InconsistentVersionWarning` and verifies explicit `FileNotFoundError` when missing.
     - `test_isolated_model_failure_degraded_health_and_strict_503`, `test_malformed_metadata_json_leaves_model1_unloaded_and_degraded`, & `test_health_reports_degraded_even_if_partial_model_object_present`: verify atomic loading, dict-validated metadata, degraded `/health` when errors exist, `503` on unloaded prediction routes, and unaffected sibling models.
   - Standalone CLI `ml-service/predict_model1.py` → **Verified passing** (`"My kitchen tap is leaking"` → `Plumber`, `94.45%`).
7. **Evaluation Metrics** *(from `models/model1/model1_metadata.json` & `model1_classification_report.txt`)*:
   - **Train (`n=3,868`)**: Accuracy `1.0000`, Macro-F1 `1.0000`, Weighted-F1 `1.0000`.
   - **Validation (`n=831`)**: Accuracy `0.9964`, Macro-F1 `0.9962`, Weighted-F1 `0.9964`.
   - **Test (`n=831`, isolated)**: Accuracy `0.9988`, Macro-F1 `0.9987`, Weighted-F1 `0.9988` (`830/831` correct; 1 `Plumber` test sample misclassified as `Helper`).
   - **Test by Language**:
     - `English (n=760)`: Accuracy `0.9987`, Macro-F1 `0.9987`, Weighted-F1 `0.9987`.
     - `Tanglish (n=71)`: Accuracy `1.0000`, Macro-F1 `1.0000`, Weighted-F1 `1.0000`.
8. **Saved Artifacts**:
   - `models/model1/model1_tfidf_logreg.joblib` (`2,749,588` bytes)
   - `models/model1/model1_metadata.json` (`9,164` bytes)
   - `models/model1/model1_classification_report.txt` (`1,472` bytes)
   - `models/model1/model1_confusion_matrix.png` (`76,004` bytes)
9. **API Integration Status**:
   - Route `POST /api/ml/classify` (`ml-service/app/api/routes/classification.py`) and atomic `ClassificationService` (`REPO_ROOT` absolute path resolution, `MODEL1_PATH`/`MODEL1_METADATA_PATH` env overrides, dict-validated metadata, unloaded state reset on error) are wired cleanly into `ml-service/app/main.py` and verified (`6/6` tests passing).
   - If Model 1 fails to load, `GET /health` reports `status: "degraded"` with `model1_loaded: False` and `POST /api/ml/classify` returns HTTP `503`, without crashing Models 3 or 4.
   - Minor existing detail: `classification.py` relies on Pydantic (`min_length=2` + `strip_request_text`) to return `422` for empty/whitespace strings; CLI `predict_model1.py` still uses relative `Path("models/model1/model1_tfidf_logreg.joblib")` when invoked manually from the CLI.
10. **Known Limitations**:
    - `100%` of `service_requests_cleaned.csv` (`5,530` rows) has `generation_source = "AI-generated"` and `labeling_source = "AI-assisted"` — `0` real customer messages and `0` human-reviewed labels (`3,072` rows remain in `datasets/review/pending_review.csv`). Near-perfect accuracy (`99.88%`) reflects clean synthetic/LLM templates rather than noisy real-world user inputs.
    - No out-of-scope (`Out-of-Scope`) class in training data; OOS and multi-service detection depend on hardcoded English/Tanglish regex lists rather than learned decision boundaries.

---

### B. Planned Model 2 Slot – Workforce Recommendation Engine *(Design / Documentation Only)*

1. **How It Is Intended to Work** *(per `docs/WORKFORCE_RECOMMENDATION_DESIGN_REFERENCE.md`)*:
   - Serve three matching workflows (`Customer -> Service Provider`, `Customer -> Helper`, `Service Provider -> Helper`) via staged filtering and ranking: hard operational feasibility filtering → L2-normalized ESCO/trade skill cosine similarity → Bayesian-damped cold-start quality prior (`c_w/(c_w+m) * r_bar + m/(c_w+m) * mu_global`) → context-aware hybrid re-ranking (distance decay, availability, workload balance, experience, rating, completion rate, response time) → grounded observed explanations.
   - Post-launch collaborative filtering using a sparse observed-only `scipy.sparse.csr_matrix` with per-requester mean centering and confidence shrinkage.
2. **Implementation Reality**:
   - **Not implemented in code**: zero Python modules, schemas, endpoints, scripts, datasets, model artifacts, or tests exist under `ml-service/`, `models/`, `datasets/`, or `tests/`.

---

### C. Model 3 – Helper Suitability Prediction (`RandomForestClassifier`)

1. **How the Model Works**:
   - Supervised binary classifier predicting `suitability_label` (`1 = Suitable`, `0 = Unsuitable`) for a `(task, helper)` candidate pair using 11 pre-task operational and compatibility features.
   - Returns predicted binary class, `Suitable`/`Unsuitable` label, `predict_proba` probability for class `1`, and up to 4 rule-based human-readable factor explanations (`explain_single_prediction()` in `explainability.py`).
2. **Why This Algorithm Was Selected**:
   - Captures non-linear threshold interactions (availability gates, distance bounds, workload caps, cancellation cutoffs) without feature scaling, handles mixed numerical + one-hot categorical inputs, and outputs class probabilities for downstream ranking.
3. **Data Preprocessing**:
   - `ColumnTransformer` (`ml-service/app/ml/helper_suitability/preprocessing.py`):
     - Numerical (`10` features): `SimpleImputer(strategy="median")`
     - Categorical (`required_skill`): `SimpleImputer(strategy="most_frequent")` + `OneHotEncoder(handle_unknown="ignore", sparse_output=False)`
     - `remainder="drop"` explicitly excludes identifiers (`record_id`, `task_id`, `helper_id`), `helper_skills`, `label_source`, and `suitability_label`.
   - Leakage-free splitting (`grouped_stratified_split`): `70/15/15` greedy balanced allocation grouped strictly by `helper_id` (`seed=42`), ensuring zero overlap of helpers across Train (`3,430`), Validation (`788`), and Test (`782`).
4. **Feature Engineering**:
   - `11` pre-task model features: `skill_match`, `distance_km`, `availability`, `experience_years`, `rating`, `completed_jobs`, `cancellation_rate`, `response_time_minutes`, `reliability_score`, `current_workload`, and one-hot `required_skill` (`9` helper categories → `19` transformed columns).
   - Cold-start neutrality handled inside synthetic label generation (`labeling.py:46`): helpers with `completed_jobs == 0` receive a `0.65` rating prior in the composite score formula.
   - No post-task outcome leakage and no protected demographic attributes.
   - Note: API request schema (`HelperSuitabilityRequest`) requires `helper_skills: list[str]`, yet `HelperSuitabilityService.predict()` filters strictly to `INPUT_FEATURES` (`helper_skills` is neither converted to `skill_match` nor passed to the model; caller must precompute `skill_match`).
5. **Training Procedure**:
   - Generated `5,000` synthetic `(task_id, helper_id)` records (`600` tasks, `400` helpers, `seed=42`), labeled deterministically by `LabelingPolicy` (`availability==1`, `skill_match>=0.45`, `distance_km<=20.0`, `current_workload<=10`, `cancellation_rate<=0.45`, `composite_score>=0.50`) yielding `2,083` Suitable (`41.66%`) and `2,917` Unsuitable (`58.34%`).
   - Tuned `4` Random Forest parameter combinations on Validation against Dummy (`most_frequent`) and Simple Heuristic baselines; selected `n_estimators=300, max_depth=None, min_samples_split=4, min_samples_leaf=2, class_weight="balanced"`.
6. **Validation and Testing**:
   - Data quality checks (`data_validation.py`): `12` checks on synthetic dataset (ranges, nulls, duplicate IDs/pairs, valid categories, skill-match consistency).
   - **Validation Report Protection**: `train_and_tune()` accepts `validation_report_path` (defaulting to `datasets/reports/helper_suitability_validation_report.md` for CLI runs), and unit tests pass `validation_report_path=None` so running pytest never overwrites checked-in files under `datasets/reports/`. *(Note: the pre-Phase-A report committed in `e386b3c` on disk reflects a 300-row validation snapshot and was preserved untouched per Phase A read-only artifact/report rules.)*
   - Pytest (`tests/ml/test_helper_suitability.py`): **`7/7` passed** (`test_dataset_generation_and_reproducibility`, `test_dataset_validation_catches_invalid_ranges`, `test_preprocessing_and_grouped_split_no_helper_leakage`, `test_model_training_and_artifact_loading`, `test_api_health_and_predictions`, `test_path_resolution_from_ml_service_dir_and_no_sklearn_warnings`, `test_malformed_metadata_json_leaves_model3_unloaded_and_degraded`).
7. **Evaluation Metrics** *(from `models/helper_suitability/model_metadata.json` & `helper_suitability_evaluation_report.md`)*:
   - **Validation (`n=788`)**:
     - Dummy (`most_frequent`): Acc `0.6447`, Prec `0.0000`, Rec `0.0000`, F1 `0.0000`, ROC-AUC `0.5000`
     - Simple Heuristic: Acc `0.7868`, Prec `0.6497`, Rec `0.8679`, F1 `0.7431`
     - **Random Forest (Val)**: Acc `0.9949`, Prec `0.9894`, Rec `0.9964`, F1 `0.9929`, ROC-AUC `0.9997`
   - **Test (`n=782`, isolated by `helper_id`)**:
     - Dummy (`most_frequent`): Acc `0.6355`, Prec `0.0000`, Rec `0.0000`, F1 `0.0000`, ROC-AUC `0.5000`
     - Simple Heuristic: Acc `0.8133`, Prec `0.6936`, Rec `0.8737`, F1 `0.7733`
     - **Random Forest (Test)**: Accuracy `0.9872`, Precision `0.9893`, Recall `0.9754`, F1 `0.9823`, ROC-AUC `0.9995`
     - **Test Confusion Matrix**: `TN=494`, `FP=3`, `FN=7`, `TP=278` (Support: `497` Unsuitable, `285` Suitable).
   - **Top Held-Out Test Permutation Importances (F1 drop, `helper_suitability_feature_importance.csv`)**: `skill_match` (`0.21574`), `availability` (`0.20020`), `distance_km` (`0.17935`), `cancellation_rate` (`0.16951`), `current_workload` (`0.11072`).
8. **Saved Artifacts**:
   - `models/helper_suitability/helper_suitability_pipeline.joblib` (`6,241,723` bytes)
   - `models/helper_suitability/model_metadata.json` (`3,790` bytes)
   - `models/helper_suitability/feature_names.json` (`1,026` bytes)
   - `models/helper_suitability/class_names.json` (`45` bytes)
   - Reports/charts in `datasets/reports/`: `helper_suitability_{confusion_matrix.csv,evaluation_report.md,feature_importance.csv,feature_importance.png,labeling_report.md,metrics.json,validation_report.md}`.
9. **API Integration Status**:
   - Routes registered in `ml-service/app/main.py`: `GET /api/v1/ml/helper-suitability/health` and `POST /api/v1/ml/helper-suitability/predict`.
   - `HelperSuitabilityService` uses `REPO_ROOT = Path(__file__).resolve().parents[3]` (`DEFAULT_ARTIFACTS_DIR`) with `MODEL3_ARTIFACTS_DIR` env override, atomic `.joblib` + dict-validated metadata loading, and explicit `FileNotFoundError` when missing (verified from `ml-service/` working directory in pytest).
   - If Model 3 fails to load, `GET /health` reports `status: "degraded"` (`model3_loaded: False`), Model 3 `/health` reports `unavailable`, and `/predict` strictly returns HTTP `503`.
10. **Known Limitations**:
    - Trained exclusively on synthetic rule-labeled records (`synthetic_rule_policy_v1`); tree ensembles recover deterministic labeling boundaries, inflating offline Accuracy (`0.9872`) and ROC-AUC (`0.9995`). Must not be presented as real-world workforce suitability performance.
    - Fixed thresholds (`distance_km <= 20.0`, `current_workload <= 10`) do not adapt to city density or task urgency.
    - `helper_skills` is accepted/validated by `HelperSuitabilityRequest` but dropped before model inference unless the backend computes deterministic `skill_match` externally.
    - `required_skill` is validated only as a length-bounded string (`2..100`) at the API schema boundary, whereas the trained classifier supports only the 9 `TASK_SKILLS` categories.

---

### D. Model 4 – Service Price Prediction (`XGBRegressor`)

1. **How the Model Works**:
   - Supervised gradient-boosted tree regression predicting `final_price` in INR from `13` pre-booking task, workforce, demand, and location context features across 3 workflows (`customer_to_provider`, `customer_to_helper`, `provider_to_helper`), clamped at `>= 0.0` INR and rounded to 2 decimal places during API inference.
2. **Why This Algorithm Was Selected**:
   - `XGBRegressor` captures multiplicative interactions (`duration × workers^0.94 × base_rate × complexity × urgency × demand × zone × time × day`) natively, outperforming linear `Ridge` regression (`R2 = 0.9777` vs `0.8475`), without manual cross-feature expansion.
3. **Data Preprocessing**:
   - `ColumnTransformer` (`ml-service/app/ml/price_prediction/preprocessing.py`):
     - Numerical (`5`): `SimpleImputer(strategy="median")`
     - Categorical (`8`): `SimpleImputer(strategy="most_frequent")` + `OneHotEncoder(handle_unknown="ignore", sparse_output=False)` → `41` transformed columns total (`feature_names.json`).
     - `remainder="drop"` excludes `record_id`, `booking_scenario_id`, `data_source`, `final_price`.
   - Scenario-grouped `70/15/15` split (`GroupShuffleSplit` on `booking_scenario_id`, `seed=42`) yielding Train `3,401` (`68.02%`), Validation `771` (`15.42%`), Test `828` (`16.56%`) with zero scenario leakage.
4. **Feature Engineering**:
   - `5` numeric inputs: `expected_duration_hours`, `distance_km`, `number_of_workers`, `worker_experience_years`, `material_required`.
   - `8` categorical inputs: `workflow_type` (`3`), `service_category` (`15` valid workflow-scoped categories), `task_complexity` (`3`), `urgency` (`3`), `demand_level` (`3`), `time_of_day` (`4`), `day_type` (`2`), `location_zone` (`3`).
   - Strict schema cross-validation in `PricePredictionRequest` ensures `service_category` belongs to `WORKFLOW_CATEGORIES[workflow_type]`.
5. **Training Procedure**:
   - Generated `5,000` synthetic records (`1,250` scenario templates, `seed=42`) using configurable `PricingAssumptions` + travel surcharge beyond 2 km (`12 INR/km`) + `75 INR` setup fee + `±6%` Gaussian noise (`min 150 INR`).
   - Tuned `4` `XGBRegressor` configurations (`early_stopping_rounds=30`, `eval_metric="rmse"`, `objective="reg:squarederror"`) on Validation against `DummyRegressor(strategy="mean")` and `Ridge(alpha=1.0)`.
   - Selected `n_estimators=400, max_depth=4, learning_rate=0.05, subsample=0.85, colsample_bytree=0.85, min_child_weight=3, reg_alpha=0.1, reg_lambda=1.0` (`effective_n_estimators=400`); then cleared `early_stopping_rounds=None` and saved combined `[preprocessor, regressor]` pipeline.
6. **Validation and Testing**:
   - Data validation (`data_validation.py`): `16` checks passed on generated synthetic data.
   - **Validation Report Protection**: `train_and_tune()` accepts `validation_report_path`, and tests pass `validation_report_path=None` so running pytest does not modify `datasets/reports/service_price_validation_report.md`. *(The pre-Phase-A 300-row report committed in `e386b3c` remains untouched on disk.)*
   - Pytest (`tests/ml/test_price_prediction.py`): **`7/7` passed** under `.venv` (`xgboost 3.4.1`), covering synthetic generation reproducibility, validation rejection, grouped splitting, training/artifact loading, API health/predict/`422` workflow checks, CWD-independence from `ml-service/`, and malformed metadata atomic failure isolation (`503` + degraded health).
7. **Evaluation Metrics** *(offline recorded in `models/price_prediction/model_metadata.json` & `service_price_evaluation_report.md`)*:
   - **Validation (`n=771`)**:
     - Dummy (Mean): MAE `1489.04 INR`, RMSE `2114.26 INR`, Median AE `1257.28 INR`, R² `-0.0021`
     - Ridge Regression: MAE `532.87 INR`, RMSE `868.86 INR`, Median AE `334.67 INR`, R² `0.8308`
     - **XGBoost (Val)**: MAE `172.00 INR`, RMSE `313.71 INR`, Median AE `93.54 INR`, R² `0.9779`
   - **Test (`n=828`, isolated by `booking_scenario_id`)**:
     - Dummy (Mean): MAE `1409.50 INR`, RMSE `1894.18 INR`, Median AE `1242.28 INR`, R² `-0.0151`
     - Ridge Regression: MAE `487.81 INR`, RMSE `734.24 INR`, Median AE `345.44 INR`, R² `0.8475`
     - **XGBoost (Test)**: MAE `165.83 INR`, RMSE `280.99 INR`, Median AE `100.03 INR`, R² `0.9777` (Mean Actual `2128.64 INR` vs Mean Predicted `2132.69 INR`, bias `+4.05 INR`).
   - **Test Performance by Workflow**: `customer_to_provider` (`n=413`, MAE `148.78`, R² `0.9818`), `customer_to_helper` (`n=250`, MAE `181.23`, R² `0.9731`), `provider_to_helper` (`n=165`, MAE `185.20`, R² `0.9740`).
   - **Top Validation Permutation Importances (RMSE increase in INR, `service_price_feature_importance.csv`)**: `expected_duration_hours` (`1860.67`), `number_of_workers` (`1432.05`), `workflow_type` (`446.96`), `task_complexity` (`262.77`), `urgency` (`223.07`).
8. **Saved Artifacts**:
   - `models/price_prediction/xgboost_price_pipeline.joblib` (`685,337` bytes)
   - `models/price_prediction/model_metadata.json` (`5,073` bytes)
   - `models/price_prediction/feature_names.json` (`2,298` bytes)
   - `models/price_prediction/preprocessing_metadata.json` (`269` bytes)
   - Reports/charts in `datasets/reports/`: `service_price_{actual_vs_predicted.png,error_analysis.md,evaluation_report.md,feature_importance.csv,feature_importance.png,generation_rules.md,metrics.json,residuals.png,validation_report.md}`.
9. **API Integration Status**:
   - Routes `GET /api/v1/ml/price-prediction/health` and `POST /api/v1/ml/price-prediction/predict` are registered in `ml-service/app/main.py` using `REPO_ROOT`-resolved `DEFAULT_ARTIFACTS_DIR` (`MODEL4_ARTIFACTS_DIR` env override supported).
   - `PricePredictionService.load()` performs atomic artifact + dict-validated metadata loading, resets state on failure, and raises `FileNotFoundError` explicitly if missing. If Model 4 fails at startup, `GET /health` reports `status: "degraded"` (`model4_loaded: False`), Model 4 `/health` reports `unavailable`, and `/predict` returns HTTP `503`.
10. **Known Limitations**:
    - Trained 100% on synthetic pricing rules (`PricingAssumptions`); explicitly not calibrated on real-world Indian / Tamil Nadu wages, negotiation, or market seasonality, and all predictions must be treated as preliminary estimates.
    - Larger absolute errors on high-price multi-worker/long-duration tasks (`long_duration_gt_5h` MAE `347.36 INR`; `multi_worker` MAE `222.62 INR`; max single test error `-2831.43 INR` on a 6-worker 8.4h job).
    - `ml-service/requirements.txt` uses `xgboost>=2.0.0` (unbounded upper version); loading the pre-Phase-A pickle artifact under `xgboost 3.4.1` works cleanly (`7/7` tests pass) while emitting a cross-version XGBoost pickle `UserWarning`.
    - Cross-model taxonomy mismatch: Model 1 uses `"Cleaning"` and `"Helper"`, whereas Model 4 enforces 15 workflow-scoped `service_category` values (`"Cleaning Service"`, helper subcategories) via HTTP `422`, requiring a canonical adapter layer (documented in `docs/PHASE_B_STEP_1_TAXONOMY_AUDIT.md` and `docs/PHASE_B_STEP_2_CANONICAL_TAXONOMY_DESIGN.md`).

---

## SECTION 3 – WORKFORCE RECOMMENDATION & INTEGRATION READINESS

### 1. Genuineness & Integration Readiness Assessment

| Component | Ready for Dev/Prototype Integration? | Ready for Real-World Production? | Reason / Remaining Gap |
|---|---|---|---|
| **Model 1 (Request Classification)** | **Yes** (`6/6` automated tests pass; atomic loading + `503` degradation verified) | **No** | Trained on `100%` AI-generated / AI-assisted data (`0` human-reviewed labels); lacks live customer text calibration |
| **Workforce Recommendation Engine (Model 2)** | **No (0% implemented)** | **No** | Core matching/ranking engine (`Customer->Provider`, `Customer->Helper`, `Provider->Helper`) exists only in `docs/WORKFORCE_RECOMMENDATION_DESIGN_REFERENCE.md` |
| **Model 3 (Helper Suitability)** | **Yes** (`7/7` automated tests pass; `REPO_ROOT` path + atomic loading + `503` verified) | **No** | Trained purely on synthetic rule labels (`5,000` records); caller/backend must supply deterministic `skill_match` and valid `required_skill` |
| **Model 4 (Price Prediction)** | **Yes** (`7/7` automated tests pass under `xgboost 3.4.1`; atomic loading + `503` verified) | **No** | Trained purely on synthetic INR pricing rules; all prices are preliminary estimates rather than real market wages |
| **Express Backend, MongoDB & React Frontend** | **No (`0%` implemented)** | **No** | `backend/.gitkeep` and `frontend/.gitkeep` only; no Mongoose schemas, auth, Express routes, or React frontend exist yet |

### 2. Phase A Stabilizations Completed vs. Remaining Gaps

#### Resolved in Phase A (Verified: `20 passed, 1 warning in 36.27s`)
1. **Dependency Alignment**: `xgboost 3.4.1` installed in `.venv` (`xgboost>=2.0.0`) and `scikit-learn==1.8.0` pinned in `ml-service/requirements.txt`.
2. **Atomic Model Loading & Metadata Validation**: All three services (`ClassificationService`, `HelperSuitabilityService`, `PricePredictionService`) load artifacts and parse/validate `dict` JSON metadata into local variables before committing state, leaving the service cleanly unloaded (`None`) on any failure.
3. **Fault-Isolated Startup & Accurate Health/Error Contracts**: `ml-service/app/main.py` loads Models 1, 3, and 4 independently, requires `not load_errors` for `GET /health` `"status": "ok"`, reports `"degraded"` + `"model_errors"` on failure, keeps healthy sibling models serving `200`, and returns HTTP `503` for unavailable endpoints.
4. **CWD-Independent Paths & Env Overrides**: All three services resolve defaults via `REPO_ROOT = Path(__file__).resolve().parents[3]` with `MODEL1_PATH`/`MODEL1_METADATA_PATH`, `MODEL3_ARTIFACTS_DIR`, and `MODEL4_ARTIFACTS_DIR`.
5. **Validation Report Protection**: Unit tests pass `validation_report_path=None` into `train_and_tune()` so pytest does not overwrite `datasets/reports/*_validation_report.md`.

#### Remaining Integration & Production Gaps
1. **Unimplemented Core Components**: **Model 2 Workforce Recommendation Engine**, **Express backend**, **MongoDB schemas/persistence**, and **React frontend** are not yet implemented.
2. **Cross-Model Taxonomy & Feature Wiring**: Express / orchestration layer must implement the canonical taxonomy mapping and deterministic `skill_match` calculation designed in `docs/PHASE_B_STEP_1_TAXONOMY_AUDIT.md` and `docs/PHASE_B_STEP_2_CANONICAL_TAXONOMY_DESIGN.md` before chaining Models 1 → 2/3 → 4.
3. **Zero Real-World Data Across All Models**: All trained ML models (`Model 1`, `Model 3`, `Model 4`) are trained and evaluated exclusively on synthetic/AI-generated data; consent-based live data collection and retraining remain required prior to real-world deployment.
4. **XGBoost Pickle Warning**: Unbounded `xgboost>=2.0.0` with the pre-Phase-A `.joblib` artifact emits a non-fatal XGBoost cross-version pickle `UserWarning` under `xgboost 3.4.1` (safe today; future updates should pin `xgboost` and export boosters via `.ubj`/`.json`).

### 3. Could Not Be Verified in Current Repository State

- End-to-end Express-to-FastAPI, MongoDB geospatial/booking persistence, and React UI flows could **not** be verified because `backend/`, `frontend/`, and the Model 2 Workforce Recommendation Engine have not yet been built.
- Standalone real-world predictive accuracy on live customer requests, helper assignments, or real Tamil Nadu service pricing could **not** be verified because all current datasets are synthetic.
````

---

### 5.2 `docs/PHASE_B_STEP_1_TAXONOMY_AUDIT.md`

````markdown
# Phase B – Step 1: Complete Existing ML Taxonomy & Workflow Audit

**Project:** Intelligent Hyperlocal Workforce Allocation and Service Recommendation System Using Machine Learning  
**Repository:** `Intelligent-Hyperlocal-Workforce-Allocation`  
**Branch / Base Commit:** `main` @ `e386b3c` (with Phase A stabilization modifications in 9 tracked ML/test files and pre-existing untracked `docs/COMPLETE_ML_MODEL_STATUS_REPORT.md`)  
**Audit Date:** 2026-12-03  
**Mode:** Strictly Read-Only Audit (no source code, schemas, datasets, model artifacts, or existing reports modified)

---

## 1. Executive Summary

Direct inspection of the repository's FastAPI schemas, services, preprocessing pipelines, training scripts, datasets, and serialized `.joblib` model pipelines confirms that **Models 1, 3, and 4 use incompatible category/skill taxonomies and operate at different levels of task granularity**:

1. **Model 1 (`Service Request Classification`)** predicts **7 coarse domain labels** (`"Electrician"`, `"Plumber"`, `"Carpenter"`, `"Cleaning"`, `"Helper"`, `"Painter"`, `"AC Technician"`) plus rule-gated `"Out-of-Scope"`. It does **not** extract helper sub-skills, task complexity, intent type, or `workflow_type`.
2. **Model 3 (`Helper Suitability Prediction`)** expects **`required_skill` from 9 helper-only categories** (`"Cleaning Assistance"`, `"Construction Assistance"`, `"Electrical Assistance"`, `"Furniture Moving"`, `"Gardening"`, `"General Labour"`, `"Loading and Unloading"`, `"Painting Assistance"`, `"Plumbing Assistance"`) alongside a precomputed float `skill_match` and 9 operational/reputation features. It **ignores `helper_skills`** during inference, **lacks schema enum validation on `required_skill`** (silently zeroing unknown categories via `OneHotEncoder(handle_unknown="ignore")`), and has **no training coverage for skilled primary trades**.
3. **Model 4 (`Service Price Prediction`)** predicts labour price in `INR` across all **3 platform workflows** (`customer_to_provider`, `customer_to_helper`, `provider_to_helper`) using **15 workflow-scoped `service_category` strings** and **13 required inputs**. Unlike Model 3, Model 4 enforces **strict HTTP `422` validation** against `WORKFLOW_CATEGORIES[workflow_type]`.
4. **Model 2 (`Workforce Recommendation Engine`), `backend/` (Express/MongoDB), and `frontend/` are not implemented** (`backend/.gitkeep`, `frontend/.gitkeep`, and design note `docs/WORKFORCE_RECOMMENDATION_DESIGN_REFERENCE.md` only).

**Core Conclusion:** Model 1 cannot be chained directly into Model 3 or Model 4. A dedicated canonical taxonomy adapter, deterministic `skill_match` calculator, requester-role/workflow resolver, and booking-context collector are mandatory before ML-to-backend integration.

---

## 2. Model 1 – Service Request Classification (`TF-IDF + Logistic Regression`)

### 2.1 Supported Categories & Exact Strings
Verified identically across `config/dataset_config.yaml` (lines 7–14), `models/model1/model1_metadata.json` (lines 6–14), `datasets/processed/service_requests_cleaned.csv`, and `models/model1/model1_tfidf_logreg.joblib` (`model.classes_`):

1. `"Electrician"`
2. `"Plumber"`
3. `"Carpenter"`
4. `"Cleaning"`
5. `"Helper"`
6. `"Painter"`
7. `"AC Technician"`

Rule-generated non-trained fallback label returned by `ClassificationService.predict()` (`ml-service/app/services/classification_service.py:122`):
- `"Out-of-Scope"`

### 2.2 API Request & Response Contract
- **Endpoint**: `POST /api/ml/classify` (`ml-service/app/api/routes/classification.py:12-18`)
- **Request Schema (`ClassificationRequest`, `ml-service/app/schemas/classification_schema.py:10-18`)**:
  - `request_text: str` (`min_length=2`, `max_length=2000`, pre-validator strips leading/trailing whitespace).
- **Response Schema (`ClassificationResponse`, `ml-service/app/schemas/classification_schema.py:21-30`)**:
  - `success: bool = True`
  - `predicted_category: str`
  - `confidence: float` (`round(float(top1_prob), 4)`)
  - `probabilities: dict[str, float]` (all 7 trained categories rounded to 4 decimals)
  - `status: Literal["classified", "ambiguous", "potential_multi_service", "out_of_scope"] = "classified"`
  - `needs_clarification: bool = False`
  - `secondary_categories: list[str]`
  - `clarification_reason: Optional[str] = None`
  - `model_version: str` (loaded from `model1_metadata.json` -> `"1.0.0"`)

### 2.3 Classification Statuses, Secondary Categories & Clarification Rules
Implemented inside `ClassificationService.predict()` (`ml-service/app/services/classification_service.py:24-196`):

1. **`out_of_scope`** (`needs_clarification = True`):
   - Triggered when (`_OUT_OF_SCOPE_PATTERNS` matches AND `_IN_DOMAIN_OVERRIDE_PATTERN` does NOT match) OR (`word_nnz == 0` AND `top1_prob < 0.38`).
   - Returns `predicted_category = "Out-of-Scope"`, `secondary_categories = []`, plus clarification prompt naming the 7 supported categories.
2. **`potential_multi_service`** (`needs_clarification = True`):
   - Triggered when `_MULTI_SERVICE_CONNECTOR_PATTERN` (`and`, `also`, `along with`, `as well as`, `plus`, `additionally`, `ooda serthu`, `appuram`) matches AND `top1_prob >= 0.38` AND `top2_prob >= 0.12` (`MULTI_SERVICE_SECONDARY_THRESHOLD`).
   - `secondary_categories`: all remaining classes ordered descending with probability `>= 0.12`.
3. **`ambiguous`** (`needs_clarification = True`):
   - Triggered when `top1_prob < 0.38` (`CONFIDENCE_THRESHOLD`) OR `(top1_prob - top2_prob) < 0.15` (`MARGIN_THRESHOLD`).
   - `secondary_categories`: classes ordered descending with probability `>= 0.18` (`SECONDARY_PROB_THRESHOLD`); if none reach `0.18` and `margin < 0.15`, falls back to `[top2_cat]`.
4. **`classified`** (`needs_clarification = False`):
   - All confident single-service predictions. `secondary_categories` still populates any other class with probability `>= 0.18` (and `clarification_reason = None`).

### 2.4 Capability Boundaries (Verified)
- **Sub-skill identification**: **NOT supported.** Outputs only the 7 top-level categories. (Note: `complexity` and `intent_type` exist in `service_requests_cleaned.csv`, `datasets/metadata/category_definitions.json`, and `esco_terminology.json`, **but are not predicted or returned by Model 1**.)
- **Workflow type identification**: **NOT supported.** Model 1 has no `workflow_type` concept and cannot tell whether `"Helper"` is requested by a Customer (`customer_to_helper`) or a Service Provider (`provider_to_helper`).

---

## 3. Model 3 – Helper Suitability Prediction (`RandomForestClassifier`)

### 3.1 Accepted `required_skill` Values
Verified identically across `TASK_SKILLS` (`ml-service/app/ml/helper_suitability/generate_data.py:17-27`), `models/helper_suitability/feature_names.json` (lines 26–34), `datasets/raw/helper_suitability_synthetic.csv`, and `OneHotEncoder.categories_` inside `models/helper_suitability/helper_suitability_pipeline.joblib`:

1. `"Cleaning Assistance"`
2. `"Construction Assistance"`
3. `"Electrical Assistance"`
4. `"Furniture Moving"`
5. `"Gardening"`
6. `"General Labour"`
7. `"Loading and Unloading"`
8. `"Painting Assistance"`
9. `"Plumbing Assistance"`

### 3.2 Feature Breakdown & Preprocessing
Verified in `ml-service/app/ml/helper_suitability/preprocessing.py` (lines 15–54):
- **Numerical Input Features (`10`)**:
  1. `skill_match` (`float`, `[0.0, 1.0]`)
  2. `distance_km` (`float`, `[0.0, 100.0]`)
  3. `availability` (`int`, `0` or `1`)
  4. `experience_years` (`float`, `[0.0, 50.0]`)
  5. `rating` (`float`, `[1.0, 5.0]`)
  6. `completed_jobs` (`int`, `>= 0`)
  7. `cancellation_rate` (`float`, `[0.0, 1.0]`)
  8. `response_time_minutes` (`float`, `[0.0, 1440.0]`)
  9. `reliability_score` (`float`, `[0.0, 1.0]`)
  10. `current_workload` (`int`, `[0, 50]`)
- **Categorical Input Features (`1`)**:
  - `required_skill` (`str`), imputed (`most_frequent`) and encoded with `OneHotEncoder(handle_unknown="ignore", sparse_output=False)` → `19` total transformed features.
- **Excluded / Ignored Columns**: `record_id`, `task_id`, `helper_id`, `helper_skills`, `label_source`, `suitability_label`.

### 3.3 Exact API Input & Output Schemas
- **Endpoints** (`ml-service/app/api/routes/helper_suitability.py`):
  - `GET /api/v1/ml/helper-suitability/health` → `HelperSuitabilityHealthResponse` (`status`, `model_loaded`, `model_version`, `data_provenance`)
  - `POST /api/v1/ml/helper-suitability/predict` → `HelperSuitabilityResponse`
- **Input Schema (`HelperSuitabilityRequest`, `ml-service/app/schemas/helper_suitability.py:10-30`)**:
  - Requires all `10` numeric fields + `required_skill: str` (`min_length=2`, `max_length=100`) + `helper_skills: list[str]` (`min_length=1`, validator strips whitespace and requires at least one non-empty skill string).
- **Output Schema (`HelperSuitabilityResponse`, `ml-service/app/schemas/helper_suitability.py:43-50`)**:
  - `success: bool = True`, `model: str = "Random Forest"`, `model_version: str`, `prediction: {suitability_label: Literal[0, 1], suitability: Literal["Suitable", "Unsuitable"], suitability_probability: float}`, `explanation: {important_factors: list[str]}`, `data_provenance: str = "synthetic_training_data"`, `research_note: str`.

### 3.4 `skill_match`, `helper_skills`, Unknown Skills & Workflow Scope
- **How `skill_match` is handled at inference**: Caller must compute and send `skill_match` (`0.0–1.0`). `HelperSuitabilityService.predict()` (`helper_suitability_service.py:44`) constructs `pd.DataFrame([{col: payload[col] for col in INPUT_FEATURES}])`. Therefore:
  - **`helper_skills` is NOT used by the model or explainability module at inference time.** It is validated at Pydantic ingress and immediately dropped (`remainder="drop"`).
  - The synthetic training `compute_skill_match()` function in `generate_data.py:48-67` injects `rng.uniform(...)` random noise and is **not** wired into runtime inference.
- **Unknown / invalid skills**:
  - Empty `helper_skills` or blank strings or `required_skill` length `< 2` / `> 100` → HTTP `422`.
  - **Gap**: `HelperSuitabilityRequest.required_skill` has **no Literal/Enum check against `TASK_SKILLS`**. Passing `"Helper"`, `"Electrician"`, or `"Invalid"` passes API validation and silently produces an all-zero one-hot vector (`OneHotEncoder(handle_unknown="ignore")`) instead of raising `422`.
- **Workflow applicability**: Designed exclusively for helper assignments (`customer_to_helper` and `provider_to_helper`). Skilled trades in `customer_to_provider` (`"Electrician"`, `"AC Technician"`, etc.) are out of distribution for Model 3.

---

## 4. Model 4 – Service Price Prediction (`XGBRegressor`)

### 4.1 Supported Workflows & `service_category` Taxonomy
Verified identically across `ml-service/app/ml/price_prediction/pricing_rules.py` (lines 18–55), `datasets/raw/service_price_synthetic.csv`, and `OneHotEncoder.categories_` inside `models/price_prediction/xgboost_price_pipeline.joblib`:

1. **`customer_to_provider`** (`6` allowed categories):
   - `"Electrician"`
   - `"Plumber"`
   - `"Carpenter"`
   - `"Painter"`
   - `"AC Technician"`
   - `"Cleaning Service"`
2. **`customer_to_helper`** (`7` allowed categories):
   - `"Furniture Moving"`
   - `"Loading and Unloading"`
   - `"Packing Assistance"`
   - `"Gardening"`
   - `"Event Setup"`
   - `"General Labour"`
   - `"Cleaning Assistance"`
3. **`provider_to_helper`** (`6` allowed categories):
   - `"Construction Assistance"`
   - `"Painting Assistance"`
   - `"Loading and Unloading"`
   - `"General Labour"`
   - `"Event Setup"`
   - `"Cleaning Assistance"`

Total distinct `service_category` strings (`ALL_SERVICE_CATEGORIES`): **15** (exact case-sensitive strings above).

### 4.2 All 13 Input Features, Types, Allowed Values & Encoding
Verified across `PricePredictionRequest` (`ml-service/app/schemas/price_prediction.py:22-46`), `preprocessing.py` (lines 16–55), and `pricing_rules.py` (lines 57–63):

- **Numeric Features (`5`, imputed with median)**:
  1. `expected_duration_hours`: `float` (`gt=0.0, le=72.0`)
  2. `distance_km`: `float` (`ge=0.0, le=100.0`)
  3. `number_of_workers`: `int` (`ge=1, le=50`)
  4. `worker_experience_years`: `float` (`ge=0.0, le=50.0`)
  5. `material_required`: `int` (`ge=0, le=1`, binary flag `0` or `1`)
- **Categorical Features (`8`, imputed with `most_frequent`, encoded via `OneHotEncoder(handle_unknown="ignore", sparse_output=False)` → `41` total transformed features)**:
  6. `workflow_type`: `Literal["customer_to_provider", "customer_to_helper", "provider_to_helper"]`
  7. `service_category`: `str` (`min_length=2, max_length=100`, validated against `ALL_SERVICE_CATEGORIES` & `WORKFLOW_CATEGORIES[workflow_type]`)
  8. `task_complexity`: `Literal["Low", "Medium", "High"]`
  9. `urgency`: `Literal["Normal", "Urgent", "Emergency"]`
  10. `demand_level`: `Literal["Low", "Medium", "High"]`
  11. `time_of_day`: `Literal["Morning", "Afternoon", "Evening", "Night"]`
  12. `day_type`: `Literal["Weekday", "Weekend"]`
  13. `location_zone`: `Literal["Urban", "Semi-Urban", "Rural"]`
- **Required vs. Optional Inputs**: **All 13 fields are strictly required (`...`)** in `PricePredictionRequest`. None are optional.

### 4.3 Output Structure & Invalid Category Handling
- **Endpoints** (`ml-service/app/api/routes/price_prediction.py`):
  - `GET /api/v1/ml/price-prediction/health` → `PricePredictionHealthResponse`
  - `POST /api/v1/ml/price-prediction/predict` → `PricePredictionResponse`
- **Output (`PricePredictionResponse`, `price_prediction.py:49-67`)**:
  - `success: bool = True`, `model: str = "XGBoost Regressor"`, `prediction: {estimated_price: float, currency: "INR"}` (`round(max(0.0, raw_pred), 2)` in `INR` — agreed service/labour charge excluding taxes, platform fees, discounts, and separately billed materials per `pricing_rules.py:9-11`), `model_metadata: {model_version: str, data_provenance: "synthetic_training_data"}`, `research_note: str`.
- **Invalid / Unknown Categories**: Rejected at schema validation via `@model_validator(mode="after")` (`validate_category_and_workflow`) returning **HTTP `422 Unprocessable Entity`**, including valid categories used under the wrong `workflow_type` (e.g., `"AC Technician"` under `"customer_to_helper"` → `422`).

---

## 5. Three-Workflow Analysis

> Note: `backend/`, `frontend/`, and the Workforce Recommendation Engine (`Model 2`) are not implemented yet; Express/MongoDB and booking-form input sources below represent target application integration requirements against current ML contracts.

### Workflow 1: `customer_to_provider`
- **Requester Role**: Customer
- **Recipient Worker Role**: Skilled Service Provider (`Electrician`, `Plumber`, `Carpenter`, `Painter`, `AC Technician`, `Cleaning Service`)
- **Expected Service/Task Info**: Free-text issue description + structured booking duration, worker count, urgency, material readiness, scheduled window, and service address.
- **Participating ML Models**:
  - **Model 1** (classifies free-text request)
  - **Planned Model 2 / Workforce Recommendation Engine** (not implemented — ranks eligible providers)
  - **Model 4** (estimates INR labour charge)
  - **Model 3 does NOT participate** (Model 3 has no skilled-trade training categories).
- **Direct Inputs Available from Model 1**: Trade category for 5 exact matches (`Electrician`, `Plumber`, `Carpenter`, `Painter`, `AC Technician`); `"Cleaning"` requires translation to `"Cleaning Service"`.
- **Inputs Required from Express / MongoDB**: Requester role (`"customer"`), `workflow_type = "customer_to_provider"`, candidate provider geolocation (`distance_km`), candidate `worker_experience_years`, live `demand_level`, `location_zone`, derived `time_of_day` and `day_type` from `job_start`, plus provider availability/capacity/rating telemetry for planned Model 2.
- **Inputs Required from Booking Form**: Free-text `request_text`, address/coordinates, `job_start`, `expected_duration_hours`, `task_complexity`, `urgency`, `number_of_workers` (typically 1–2), `material_required`.
- **Missing / Ambiguous Mappings**:
  - `"Cleaning"` → `"Cleaning Service"` requires an adapter map.
  - Multi-service Model 1 outputs (e.g., `Plumber` + `Electrician`) or `"Helper"` cannot enter `customer_to_provider` without clarification/workflow branching.
  - `NEEDS DECISION`: Whether `customer_to_provider` supports a pre-selection price range (using zone averages for `distance_km` and `worker_experience_years`) vs. quoting only after candidate matching/selection.

### Workflow 2: `customer_to_helper`
- **Requester Role**: Customer
- **Recipient Worker Role**: General Helper
- **Expected Service/Task Info**: Moving, loading/unloading, packing, gardening, event setup, cleaning assistance, or general manual labour.
- **Participating ML Models**:
  - **Model 1** (predicts `"Helper"` from free text — unless user explicitly picks a helper subcategory)
  - **Model 3** (predicts helper suitability for `required_skill`)
  - **Planned Model 2 / Workforce Recommendation Engine** (not implemented)
  - **Model 4** (estimates INR labour charge)
- **Direct Inputs Available from Model 1**: Only `"Helper"` (or `needs_clarification=True`). **No helper subcategory or `required_skill` is produced by Model 1.**
- **Inputs Required from Express / MongoDB**: Requester role (`"customer"`), `workflow_type = "customer_to_helper"`, helper profile (`helper_skills`, `experience_years`, `rating`, `completed_jobs`, `cancellation_rate`, `response_time_minutes`, `reliability_score`, `availability`, `current_workload`), geospatial `distance_km`, deterministic `skill_match`, `demand_level`, `location_zone`, `time_of_day`, `day_type`.
- **Inputs Required from Booking Form**: Helper sub-task selection (or text for sub-skill extraction), address, `job_start`, `expected_duration_hours`, `task_complexity`, `number_of_workers`, `urgency`, `material_required`.
- **Missing / Ambiguous Mappings (`NEEDS DECISION`)**:
  - How coarse Model 1 `"Helper"` maps to Model 3 (`9` `TASK_SKILLS`) vs Model 4 `customer_to_helper` (`7` categories).
  - Model 4 `customer_to_helper` includes `"Event Setup"` and `"Packing Assistance"` (absent from Model 3 `TASK_SKILLS`), while Model 3 includes `"Construction Assistance"`, `"Electrical Assistance"`, `"Painting Assistance"`, and `"Plumbing Assistance"` (all 4 rejected with `422` by Model 4 `customer_to_helper`!).

### Workflow 3: `provider_to_helper`
- **Requester Role**: Verified Service Provider (Electrician, Plumber, Carpenter, Painter, AC Technician, Cleaner/Contractor)
- **Recipient Worker Role**: Helper assisting the service provider on a multi-person job
- **Expected Service/Task Info**: Trade assistance (e.g., construction/painting/cleaning assistance, heavy loading/unloading, event setup, general site labour), team headcount, duration, location, and schedule.
- **Participating ML Models**:
  - **Model 1**: Usually bypassed if provider selects a structured helper sub-skill directly; if free text is entered, Model 1 would likely classify `"Helper"` (or possibly the provider's underlying trade like `"Electrician"` / `"Painter"`, creating ambiguity!).
  - **Model 3**: Evaluates helper candidates on `required_skill`.
  - **Planned Model 2 / Workforce Recommendation Engine** (not implemented).
  - **Model 4**: Estimates helper hiring cost in `INR` under `workflow_type = "provider_to_helper"` (`0.92` workflow multiplier).
- **Direct Inputs Available from ML**: None without structured provider task input or Model 1 + adapter.
- **Inputs Required from Express / MongoDB**: Authenticated provider role + parent trade, helper profiles, deterministic `skill_match`, `distance_km`, live `demand_level`, `location_zone`, `time_of_day`, `day_type`.
- **Inputs Required from Booking Form**: Required helper skill/role, `number_of_workers` (1–6+), `expected_duration_hours`, `task_complexity`, `urgency`, `material_required`, site coordinates, `job_start`.
- **Missing / Ambiguous Mappings (`NEEDS DECISION`)**:
  - Model 3 supports `"Electrical Assistance"` and `"Plumbing Assistance"`, **neither of which exists in Model 4** under `provider_to_helper` (or any Model 4 workflow). If an Electrician or Plumber hires a helper via Model 3 `"Electrical Assistance"` / `"Plumbing Assistance"`, calling Model 4 with that string throws HTTP `422`.
  - Model 4 `provider_to_helper` supports `"Event Setup"` which does not exist in Model 3 `TASK_SKILLS`.
  - Model 3 supports `"Furniture Moving"` and `"Gardening"` which are valid in Model 4 `customer_to_helper` but **invalid (`422`) in Model 4 `provider_to_helper`**.

---

## 6. Taxonomy Compatibility Matrix

Sources compared:
- **M1**: `models/model1/model1_tfidf_logreg.joblib` & `classification_service.py`
- **M3**: `TASK_SKILLS` (`ml-service/app/ml/helper_suitability/generate_data.py:17-27`) & `models/helper_suitability/feature_names.json`
- **M4**: `WORKFLOW_CATEGORIES` (`ml-service/app/ml/price_prediction/pricing_rules.py:25-51`) & `PricePredictionRequest`

| Model 1 Category | Model 3 `required_skill` | Model 4 `service_category` (`workflow_type`) | Compatibility Classification | Source Evidence & Notes |
|---|---|---|---|---|
| `"Electrician"` | *(Not in M3)* *(nearest: `"Electrical Assistance"`)* | `"Electrician"` (`customer_to_provider`) | **M1↔M4 Exact Match**; **M1↔M3 Not Direct** | `pricing_rules.py:27`. Skilled trade workflow does not use Model 3; provider hiring an electrician's helper maps to M3 `"Electrical Assistance"` (`NEEDS DECISION` for M4 `provider_to_helper`). |
| `"Plumber"` | *(Not in M3)* *(nearest: `"Plumbing Assistance"`)* | `"Plumber"` (`customer_to_provider`) | **M1↔M4 Exact Match**; **M1↔M3 Not Direct** | `pricing_rules.py:28`. Same gap: Model 4 has no `"Plumbing Assistance"`. |
| `"Carpenter"` | *(Not in M3)* *(nearest: `"Construction Assistance"` / `"Furniture Moving"`?)* | `"Carpenter"` (`customer_to_provider`) | **M1↔M4 Exact Match**; **M1↔M3 Missing** | `pricing_rules.py:29`. No `"Carpentry Assistance"` exists in M3 or M4. `NEEDS DECISION` if a carpenter hires a helper. |
| `"Painter"` | *(Not in M3)* *(nearest: `"Painting Assistance"`)* | `"Painter"` (`customer_to_provider`) | **M1↔M4 Exact Match**; **M1↔M3 Not Direct** | `pricing_rules.py:30`. Provider hiring a painting helper maps to `"Painting Assistance"` (`customer_to_provider` → M1 `"Painter"`; `provider_to_helper` → M3 & M4 `"Painting Assistance"`). |
| `"AC Technician"` | *(Not in M3)* | `"AC Technician"` (`customer_to_provider`) | **M1↔M4 Exact Match**; **M3 Not Applicable** | `pricing_rules.py:31`. Skilled HVAC trade only; no M3 or helper equivalent exists. |
| `"Cleaning"` | *(Nearest: `"Cleaning Assistance"`)* | `"Cleaning Service"` (`c2p`) / `"Cleaning Assistance"` (`c2h`, `p2h`) | **Naming Mismatch (M1↔M4 `422`)**; **One-to-Many** | `pricing_rules.py:32,41,49`. Model 1 `"Cleaning"` is rejected by Model 4 (`422`); requires workflow-aware mapping (`customer_to_provider` → `"Cleaning Service"`, helper workflows → `"Cleaning Assistance"`). |
| `"Helper"` | *(Maps 1-to-9 across all `TASK_SKILLS`)* | *(Maps 1-to-7 `c2h` / 1-to-6 `p2h`)* | **One-to-Many / Missing Sub-Skill Mapping** | `generate_data.py:17-27`, `pricing_rules.py:34-50`. `"Helper"` is invalid (`422`) in M4 and unseen (`all-zero` OHE) in M3. Must be refined via UI/sub-classifier before M3/M4. |
| `"Out-of-Scope"` | *(Not applicable)* | *(Not applicable)* | **Do Not Map Automatically** | `classification_service.py:122`. Must reject/clarify immediately after Model 1. |
| *(No M1 equivalent — under `"Helper"`)* | `"Furniture Moving"` | `"Furniture Moving"` (`customer_to_helper` ONLY) | **M3↔M4 Exact in `c2h`; Invalid (`422`) in `p2h`** | `generate_data.py:19`, `pricing_rules.py:35` (absent in lines 43–50). |
| *(No M1 equivalent — under `"Helper"`)* | `"Loading and Unloading"` | `"Loading and Unloading"` (`c2h`, `p2h`) | **M3↔M4 Exact Match (Helper Workflows)** | `generate_data.py:18`, `pricing_rules.py:36,46`. |
| *(No M1 equivalent — under `"Helper"`)* | `"Cleaning Assistance"` | `"Cleaning Assistance"` (`c2h`, `p2h`) | **M3↔M4 Exact Match (Helper Workflows)** | `generate_data.py:20`, `pricing_rules.py:41,49`. |
| *(No M1 equivalent — under `"Helper"`)* | `"General Labour"` | `"General Labour"` (`c2h`, `p2h`) | **M3↔M4 Exact Match (Helper Workflows)** | `generate_data.py:26`, `pricing_rules.py:40,47`. |
| *(No M1 equivalent — under `"Helper"`)* | `"Gardening"` | `"Gardening"` (`customer_to_helper` ONLY) | **M3↔M4 Exact in `c2h`; Invalid (`422`) in `p2h`** | `generate_data.py:23`, `pricing_rules.py:38` (absent in lines 43–50). |
| *(No M1 equivalent — under `"Helper"`)* | `"Construction Assistance"` | `"Construction Assistance"` (`provider_to_helper` ONLY) | **M3↔M4 Exact in `p2h`; Invalid (`422`) in `c2h`** | `generate_data.py:21`, `pricing_rules.py:44` (absent in lines 34–42). |
| *(No M1 equivalent — under `"Helper"`)* | `"Painting Assistance"` | `"Painting Assistance"` (`provider_to_helper` ONLY) | **M3↔M4 Exact in `p2h`; Invalid (`422`) in `c2h`** | `generate_data.py:22`, `pricing_rules.py:45` (absent in lines 34–42). |
| *(No M1 equivalent — under `"Helper"`)* | `"Electrical Assistance"` | *(Not in M4 at all)* | **Missing in M4 (`422` across all workflows)** | `generate_data.py:25`; absent in `pricing_rules.py:25-51`. `NEEDS DECISION`. |
| *(No M1 equivalent — under `"Helper"`)* | `"Plumbing Assistance"` | *(Not in M4 at all)* | **Missing in M4 (`422` across all workflows)** | `generate_data.py:24`; absent in `pricing_rules.py:25-51`. `NEEDS DECISION`. |
| *(No M1 equivalent — under `"Helper"`)* | *(Not in M3)* | `"Event Setup"` (`c2h`, `p2h`) | **Missing in M3 (Silent zero OHE)** | `pricing_rules.py:39,48`; absent from `TASK_SKILLS` in `generate_data.py:17-27`. `NEEDS DECISION`. |
| *(No M1 equivalent — under `"Helper"`)* | *(Not in M3)* | `"Packing Assistance"` (`customer_to_helper` ONLY) | **Missing in M3 (Silent zero OHE); Invalid in `p2h`** | `pricing_rules.py:37`; absent from `TASK_SKILLS` in `generate_data.py:17-27`. `NEEDS DECISION`. |

---

## 7. Integration Gaps and Risks

### 7.1 Model 1 Outputs That Cannot Pass Directly to Model 3 or Model 4
- **To Model 3**: None of Model 1's 7 category strings match Model 3's 9 `TASK_SKILLS`. Because Model 3 lacks schema-level category validation, passing `"Helper"` or `"Electrician"` silently triggers unknown-category zero-encoding instead of raising an error.
- **To Model 4**:
  - `"Cleaning"` → HTTP `422` (Model 4 requires `"Cleaning Service"` for `customer_to_provider` or `"Cleaning Assistance"` for helper workflows).
  - `"Helper"` → HTTP `422` (not in `ALL_SERVICE_CATEGORIES`).
  - `"Out-of-Scope"` → HTTP `422`.
  - Multiple categories (`secondary_categories` under `potential_multi_service`) → Model 4 only prices a single `service_category` per call.

### 7.2 Model 3 Inputs That Express Must Calculate
- **`skill_match` (`float`, `[0.0, 1.0]`)**: Must be computed deterministically from task `required_skill` + helper `helper_skills` (`HelperSuitabilityService` ignores `helper_skills`).
- **Operational/reputation metrics (`9` fields)**: `distance_km` (geospatial Haversine/`2dsphere`), `availability` (`0`/`1`), `experience_years`, `rating`, `completed_jobs`, `cancellation_rate`, `response_time_minutes`, `reliability_score`, and `current_workload` must be computed/fetched from MongoDB worker profiles and job history.

### 7.3 Model 4 Inputs Requiring Booking or Worker Context
- **Worker-dependent**: `distance_km` and `worker_experience_years` (only known accurately per matched worker or approximated via pre-selection range).
- **Booking-form dependent**: `expected_duration_hours`, `task_complexity`, `number_of_workers`, `urgency`, `material_required`.
- **Context/telemetry dependent**: `workflow_type`, mapped `service_category`, `demand_level`, `location_zone`, `time_of_day`, `day_type`.

### 7.4 Clarification Cases That Must Stop Downstream Processing
Per `ClassificationService.predict()`, any response with **`needs_clarification == True`** must halt candidate retrieval, Model 3, and Model 4 until resolved:
1. `status == "out_of_scope"` → reject/inform user (request outside supported home-service domain).
2. `status == "ambiguous"` → prompt user to choose between `predicted_category` and `secondary_categories`.
3. `status == "potential_multi_service"` → prompt user to confirm primary service or split into separate requests (each needing its own workflow/suitability/price calculation).

### 7.5 Duplicate Scoring & Conflicting Business Logic Risks
1. **Model 3 vs. Planned Recommendation Engine Feature Overlap**: `labeling.py:51-62` blends `skill_match`, `distance_km`, `reliability_score`, `rating`, `cancellation_rate`, `response_time_minutes`, `experience_years`, and `current_workload` — the same context signals planned for the Workforce Recommendation Engine (`WORKFORCE_RECOMMENDATION_DESIGN_REFERENCE.md:43-46`). Combining both unadjusted double-counts those features.
2. **Hard Eligibility Gate Duplication & Synthetic Threshold Conflict**: Model 3's labeler hard-codes `availability==1`, `skill_match>=0.45`, `distance_km<=20.0`, `current_workload<=10`, and `cancellation_rate<=0.45` (`labeling.py:67-76`). If Express/Model 2 uses different city radius or peak-concurrent schedule capacity rules, Model 3 could contradict backend eligibility.
3. **Cold-Start Rating Inconsistency**: `labeling.py:46` applies a `0.65` normalized rating step when `completed_jobs == 0`, while the RF pipeline receives raw `rating` (`3.2–4.6` in synthetic data), whereas `WORKFORCE_RECOMMENDATION_DESIGN_REFERENCE.md:36-38` calls for Bayesian shrinkage (`c_w/(c_w+m)*r_bar + m/(c_w+m)*mu_global`).
4. **Silent Failure vs. Strict Schema Enforcement**: Model 4 rejects unknown categories (`422`), whereas Model 3 silently zero-encodes unknown `required_skill` strings.

---

## 8. Decisions Requiring Developer Confirmation (`NEEDS DECISION`)

1. **Helper Sub-Category Resolution Flow (`M1 → M3/M4`)**: When Model 1 classifies a request as `"Helper"` (or a provider opens `provider_to_helper`), should sub-category selection be (a) chosen by the user on the booking form (`required_skill` / `service_category` dropdown), or (b) inferred by a rule/keyword extractor from `request_text` with UI confirmation?
2. **Canonical Bridge for Non-Overlapping M3 ↔ M4 Categories**:
   - How should Model 3's `"Electrical Assistance"` and `"Plumbing Assistance"` map into Model 4 (since Model 4 rejects both with `422` — e.g., map to `"Construction Assistance"` or `"General Labour"` in `provider_to_helper`)?
   - How should Model 4's `"Event Setup"` and `"Packing Assistance"` map into Model 3 (since Model 3 lacks both — e.g., map `"Event Setup"` → `"General Labour"` or `"Loading and Unloading"`, and `"Packing Assistance"` → `"Loading and Unloading"`), or should an adapter avoid Model 3 / fall back gracefully?
   - How should `"Furniture Moving"` and `"Gardening"` be handled if requested in `provider_to_helper` (accepted by Model 3, rejected `422` by Model 4 `provider_to_helper`)?
3. **Carpenter Helper Sub-Skill**: There is no `"Carpentry Assistance"` in Model 3 or Model 4. Should a carpenter hiring a helper map to `"Construction Assistance"` or `"General Labour"`?
4. **Price Prediction Timing (`Model 4`)**: Should Model 4 be invoked (a) *after* worker ranking/selection using actual candidate `distance_km` and `worker_experience_years`, (b) across the Top-K workers to display a min–max quote band, or (c) both (initial estimate + final worker-specific quote)?
5. **Model 3 Validation Strictness & Role in Ranking**: Should `HelperSuitabilityRequest.required_skill` be tightened to validate against the 9 known `TASK_SKILLS` (returning `422` instead of silent zero OHE), and should Model 3 act purely as an auxiliary score/explanation or part of the blended helper ranking weight?
6. **Deterministic Production `skill_match` Formula**: Confirm the exact formula (e.g., exact match `1.0`, ESCO/adjacent overlap partial weight, `0.0` unrelated — without random noise) to replace `generate_data.py`'s stochastic helper during live inference.
7. **Unimplemented Components Scope**: Confirm whether the taxonomy adapter belongs inside `ml-service` (e.g., behind a unified `/api/ml/recommend-workers` / orchestration module) or inside the future Express `backend/` (or both).

---

## 9. Exact Source File References

| Component / Finding | Exact File Path & Lines |
|---|---|
| Model 1 Config & Categories | `config/dataset_config.yaml` (L7–14, L16–50) |
| Model 1 Schemas | `ml-service/app/schemas/classification_schema.py` (L10–30) |
| Model 1 Service, Thresholds & OOS/Multi Rules | `ml-service/app/services/classification_service.py` (L16–196) |
| Model 1 Route | `ml-service/app/api/routes/classification.py` (L12–18) |
| Model 1 Metadata & Pipeline Classes | `models/model1/model1_metadata.json` (L6–14), `models/model1/model1_tfidf_logreg.joblib` |
| Domain Taxonomy & ESCO Mapping | `datasets/metadata/category_definitions.json` (L1–333), `datasets/metadata/esco_terminology.json` |
| Model 3 Synthetic Skills & Match Generator | `ml-service/app/ml/helper_suitability/generate_data.py` (L17–67, L95–96) |
| Model 3 Labeling Rules & Cold-Start Prior | `ml-service/app/ml/helper_suitability/labeling.py` (L19–80) |
| Model 3 Features & Preprocessing | `ml-service/app/ml/helper_suitability/preprocessing.py` (L15–54), `models/helper_suitability/feature_names.json` |
| Model 3 Data Quality Skill Validation | `ml-service/app/ml/helper_suitability/data_validation.py` (L128–149) |
| Model 3 Schemas, Service & Route | `ml-service/app/schemas/helper_suitability.py` (L10–57), `ml-service/app/services/helper_suitability_service.py` (L20–67), `ml-service/app/api/routes/helper_suitability.py` (L16–40) |
| Model 4 Workflows, Categories & Multipliers | `ml-service/app/ml/price_prediction/pricing_rules.py` (L18–157) |
| Model 4 Pricing Calculation | `ml-service/app/ml/price_prediction/price_generation.py` (L13–74) |
| Model 4 Features & Preprocessing | `ml-service/app/ml/price_prediction/preprocessing.py` (L16–55), `models/price_prediction/feature_names.json` |
| Model 4 Data Validation | `ml-service/app/ml/price_prediction/data_validation.py` (L118–141) |
| Model 4 Schemas, Service & Route | `ml-service/app/schemas/price_prediction.py` (L22–74), `ml-service/app/services/price_prediction_service.py` (L18–62), `ml-service/app/api/routes/price_prediction.py` (L16–40) |
| Workforce Recommendation Design Note | `docs/WORKFORCE_RECOMMENDATION_DESIGN_REFERENCE.md` (L1–59) |
| FastAPI Lifespan & Health Check | `ml-service/app/main.py` (L29–87) |
````

---

### 5.3 `docs/PHASE_B_STEP_2_CANONICAL_TAXONOMY_DESIGN.md`

````markdown
# Phase B – Step 2: Canonical Taxonomy & Cross-Model Integration Design

**Project:** Intelligent Hyperlocal Workforce Allocation and Service Recommendation System Using Machine Learning  
**Repository:** `Intelligent-Hyperlocal-Workforce-Allocation`  
**Status:** Design Specification (Pre-Implementation — Zero Code / Artifact Modifications)  
**Grounded In:** `docs/PHASE_B_STEP_1_TAXONOMY_AUDIT.md`, existing schemas/pipelines across Models 1, 3, and 4, and `docs/WORKFORCE_RECOMMENDATION_DESIGN_REFERENCE.md`  
**Date:** 2026-12-03

> **Design Constraints:** All existing trained `.joblib` artifacts, category strings, schemas, datasets, and training pipelines are preserved unmodified. Unsupported cross-model combinations are documented explicitly rather than forced into approximate categories. Where business or input-source decisions remain open, they are marked **UNRESOLVED (Requires Approval)**.

---

## SECTION 1 – CANONICAL SERVICE TAXONOMY

Every service category and helper skill present in the codebase is mapped below without altering trained model labels.

### Canonical Key & Source Mapping Table

| Canonical Service / Skill Name | Source Model | Supported Workflow(s) | Exact Source Category | Mapping Status | Explanation |
|---|---|---|---|---|---|
| `electrician` | Model 1 | `customer_to_provider` | `"Electrician"` | **Direct** | Identical string accepted by Model 1 and Model 4 (`customer_to_provider`). |
| `electrician` | Model 4 | `customer_to_provider` | `"Electrician"` | **Direct** | Matches `WORKFLOW_CATEGORIES["customer_to_provider"]` (`pricing_rules.py:27`). Model 3 does not apply. |
| `plumber` | Model 1 | `customer_to_provider` | `"Plumber"` | **Direct** | Identical string accepted by Model 1 and Model 4 (`customer_to_provider`). |
| `plumber` | Model 4 | `customer_to_provider` | `"Plumber"` | **Direct** | Matches `WORKFLOW_CATEGORIES["customer_to_provider"]` (`pricing_rules.py:28`). Model 3 does not apply. |
| `carpenter` | Model 1 | `customer_to_provider` | `"Carpenter"` | **Direct** | Identical string accepted by Model 1 and Model 4 (`customer_to_provider`). |
| `carpenter` | Model 4 | `customer_to_provider` | `"Carpenter"` | **Direct** | Matches `WORKFLOW_CATEGORIES["customer_to_provider"]` (`pricing_rules.py:29`). Model 3 does not apply. |
| `painter` | Model 1 | `customer_to_provider` | `"Painter"` | **Direct** | Identical string accepted by Model 1 and Model 4 (`customer_to_provider`). |
| `painter` | Model 4 | `customer_to_provider` | `"Painter"` | **Direct** | Matches `WORKFLOW_CATEGORIES["customer_to_provider"]` (`pricing_rules.py:30`). Model 3 does not apply. |
| `ac_technician` | Model 1 | `customer_to_provider` | `"AC Technician"` | **Direct** | Identical string accepted by Model 1 and Model 4 (`customer_to_provider`). |
| `ac_technician` | Model 4 | `customer_to_provider` | `"AC Technician"` | **Direct** | Matches `WORKFLOW_CATEGORIES["customer_to_provider"]` (`pricing_rules.py:31`). Model 3 does not apply. |
| `cleaning_service` | Model 1 | `customer_to_provider` | `"Cleaning"` | **Workflow-Specific** | Model 1 predicts `"Cleaning"`; must be translated to `"Cleaning Service"` when `workflow_type == "customer_to_provider"`. |
| `cleaning_service` | Model 4 | `customer_to_provider` | `"Cleaning Service"` | **Workflow-Specific** | Exact string in `WORKFLOW_CATEGORIES["customer_to_provider"]` (`pricing_rules.py:32`). Passing `"Cleaning"` causes HTTP `422`. |
| `helper_unspecified` | Model 1 | `customer_to_helper`, `provider_to_helper` | `"Helper"` | **Unresolved (Needs Sub-Skill)** | Model 1 identifies helper intent only. Cannot pass directly to Model 3 (`TASK_SKILLS`) or Model 4 (`422`); user must confirm a canonical helper task. |
| `out_of_scope` | Model 1 | None | `"Out-of-Scope"` | **Unsupported** | Rule-gated non-home-service output (`classification_service.py:122`); stops all downstream workflows immediately. |
| `cleaning_assistance` | Model 3 | `customer_to_helper`, `provider_to_helper` | `"Cleaning Assistance"` | **Direct** | Exact string in `TASK_SKILLS` (`generate_data.py:20`) and Model 4 (`customer_to_helper`, `provider_to_helper`). Distinct from `cleaning_service`. |
| `cleaning_assistance` | Model 4 | `customer_to_helper`, `provider_to_helper` | `"Cleaning Assistance"` | **Direct** | Exact match across `WORKFLOW_CATEGORIES["customer_to_helper"]` (`pricing_rules.py:41`) and `WORKFLOW_CATEGORIES["provider_to_helper"]` (`pricing_rules.py:49`). |
| `loading_and_unloading` | Model 3 | `customer_to_helper`, `provider_to_helper` | `"Loading and Unloading"` | **Direct** | Exact match in `TASK_SKILLS` (`generate_data.py:18`). |
| `loading_and_unloading` | Model 4 | `customer_to_helper`, `provider_to_helper` | `"Loading and Unloading"` | **Direct** | Exact match in both helper workflows (`pricing_rules.py:36,46`). |
| `general_labour` | Model 3 | `customer_to_helper`, `provider_to_helper` | `"General Labour"` | **Direct** | Exact match in `TASK_SKILLS` (`generate_data.py:26`). |
| `general_labour` | Model 4 | `customer_to_helper`, `provider_to_helper` | `"General Labour"` | **Direct** | Exact match in both helper workflows (`pricing_rules.py:40,47`). |
| `furniture_moving` | Model 3 | `customer_to_helper` *(Model 4 `p2h` unsupported)* | `"Furniture Moving"` | **Workflow-Specific** | Exact match in `TASK_SKILLS` (`generate_data.py:19`). Model 3 has no workflow flag, but downstream Model 4 accepts it **only** in `customer_to_helper`. |
| `furniture_moving` | Model 4 | `customer_to_helper` ONLY | `"Furniture Moving"` | **Workflow-Specific** | Accepted in `WORKFLOW_CATEGORIES["customer_to_helper"]` (`pricing_rules.py:35`); **unsupported** (`422`) in `provider_to_helper`. |
| `gardening` | Model 3 | `customer_to_helper` *(Model 4 `p2h` unsupported)* | `"Gardening"` | **Workflow-Specific** | Exact match in `TASK_SKILLS` (`generate_data.py:23`). Downstream Model 4 supports it **only** in `customer_to_helper`. |
| `gardening` | Model 4 | `customer_to_helper` ONLY | `"Gardening"` | **Workflow-Specific** | Accepted in `WORKFLOW_CATEGORIES["customer_to_helper"]` (`pricing_rules.py:38`); **unsupported** (`422`) in `provider_to_helper`. |
| `construction_assistance` | Model 3 | `provider_to_helper` *(Model 4 `c2h` unsupported)* | `"Construction Assistance"` | **Workflow-Specific** | Exact match in `TASK_SKILLS` (`generate_data.py:21`). Downstream Model 4 accepts it **only** in `provider_to_helper`. |
| `construction_assistance` | Model 4 | `provider_to_helper` ONLY | `"Construction Assistance"` | **Workflow-Specific** | Accepted in `WORKFLOW_CATEGORIES["provider_to_helper"]` (`pricing_rules.py:44`); **unsupported** (`422`) in `customer_to_helper`. |
| `painting_assistance` | Model 3 | `provider_to_helper` *(Model 4 `c2h` unsupported)* | `"Painting Assistance"` | **Workflow-Specific** | Exact match in `TASK_SKILLS` (`generate_data.py:22`). Downstream Model 4 accepts it **only** in `provider_to_helper`. |
| `painting_assistance` | Model 4 | `provider_to_helper` ONLY | `"Painting Assistance"` | **Workflow-Specific** | Accepted in `WORKFLOW_CATEGORIES["provider_to_helper"]` (`pricing_rules.py:45`); **unsupported** (`422`) in `customer_to_helper`. |
| `electrical_assistance` | Model 3 | Helper suitability only (`c2h` / `p2h`) | `"Electrical Assistance"` | **Unresolved / M4 Unsupported** | Valid in Model 3 `TASK_SKILLS` (`generate_data.py:25`), **absent from Model 4** (HTTP `422` in all Model 4 workflows). |
| `plumbing_assistance` | Model 3 | Helper suitability only (`c2h` / `p2h`) | `"Plumbing Assistance"` | **Unresolved / M4 Unsupported** | Valid in Model 3 `TASK_SKILLS` (`generate_data.py:24`), **absent from Model 4** (HTTP `422` in all Model 4 workflows). |
| `event_setup` | Model 4 | `customer_to_helper`, `provider_to_helper` | `"Event Setup"` | **Unresolved / M3 Unsupported** | Valid in Model 4 (`pricing_rules.py:39,48`), **absent from Model 3 `TASK_SKILLS`** (would silently zero-encode in OHE). |
| `packing_assistance` | Model 4 | `customer_to_helper` ONLY | `"Packing Assistance"` | **Unresolved / M3 Unsupported** | Valid in Model 4 `customer_to_helper` (`pricing_rules.py:37`), **unsupported** in Model 4 `provider_to_helper` (`422`) and **absent from Model 3 `TASK_SKILLS`**. |
| `carpentry_assistance` *(candidate)* | None | *(None)* | *(None in M1, M3, or M4)* | **Unsupported** | Neither Model 3 nor Model 4 contains `"Carpentry Assistance"`. Do not force into `"Construction Assistance"` without approval. |

---

## SECTION 2 – WORKFLOW-SPECIFIC MAPPING

### A. Customer to Provider (`workflow_type = "customer_to_provider"`)
- **Initiator**: Authenticated Customer submitting `request_text` (or selecting a trade directly).
- **Model 1 Classification → Adapter → Model 4 Category**:

| Model 1 `predicted_category` | Action / Adapter Translation | Model 4 `service_category` | Model 3 Used? |
|---|---|---|---|
| `"Electrician"` | Direct pass-through (`status == "classified"`) | `"Electrician"` | No |
| `"Plumber"` | Direct pass-through (`status == "classified"`) | `"Plumber"` | No |
| `"Carpenter"` | Direct pass-through (`status == "classified"`) | `"Carpenter"` | No |
| `"Painter"` | Direct pass-through (`status == "classified"`) | `"Painter"` | No |
| `"AC Technician"` | Direct pass-through (`status == "classified"`) | `"AC Technician"` | No |
| `"Cleaning"` | **Rename** `"Cleaning"` → `"Cleaning Service"` | `"Cleaning Service"` | No |
| `"Helper"` | Route away from `customer_to_provider` to `customer_to_helper` | *(Reject from `c2p`)* | Route to `c2h` |
| `"Out-of-Scope"` | Stop pipeline; return clarification message (`needs_clarification=True`) | *(Not called)* | No |

- **Supported skilled trades (`6`)**: `"Electrician"`, `"Plumber"`, `"Carpenter"`, `"Painter"`, `"AC Technician"`, `"Cleaning Service"`.
- **Unsupported in `customer_to_provider`**:
  - Any helper subcategory (`"Furniture Moving"`, `"General Labour"`, `"Cleaning Assistance"`, etc.) → Model 4 rejects with `422`.
  - Model 3 (`HelperSuitabilityService`) is never called for skilled trades.
- **Handling of `Out-of-Scope`**: Requests classified with `status == "out_of_scope"` (`predicted_category == "Out-of-Scope"`) must terminate immediately after Model 1 with a user-facing domain guidance response. No candidate retrieval, Model 3, or Model 4 calls are permitted.

---

### B. Customer to Helper (`workflow_type = "customer_to_helper"`)
- **Initiator**: Authenticated Customer.
- **Model 1 Output `"Helper"`**:
  - Model 1 outputs only `"Helper"` (with `status == "classified"`) and **cannot determine** whether the customer needs `"Furniture Moving"`, `"Loading and Unloading"`, `"Packing Assistance"`, `"Gardening"`, `"Event Setup"`, `"General Labour"`, or `"Cleaning Assistance"`.
- **Mandatory User Confirmation Gate**:
  - Whenever Model 1 predicts `"Helper"` in a customer flow, the UI/booking flow **must require the customer to select/confirm a specific canonical helper task** before running Model 3 suitability or Model 4 price prediction.
- **Model 3 & Model 4 Compatibility Matrix (`customer_to_helper`)**:

| Confirmed Helper Task | Model 3 `required_skill` | Model 4 `service_category` (`c2h`) | Pipeline Status |
|---|---|---|---|
| Furniture Moving | `"Furniture Moving"` | `"Furniture Moving"` | **Fully Supported (M3 + M4)** |
| Loading and Unloading | `"Loading and Unloading"` | `"Loading and Unloading"` | **Fully Supported (M3 + M4)** |
| Gardening | `"Gardening"` | `"Gardening"` | **Fully Supported (M3 + M4)** |
| General Labour | `"General Labour"` | `"General Labour"` | **Fully Supported (M3 + M4)** |
| Cleaning Assistance | `"Cleaning Assistance"` | `"Cleaning Assistance"` | **Fully Supported (M3 + M4)** |
| Event Setup | **Unsupported** (not in `TASK_SKILLS`) | `"Event Setup"` | **Partial / Unresolved (M4 only; cannot call M3)** |
| Packing Assistance | **Unsupported** (not in `TASK_SKILLS`) | `"Packing Assistance"` | **Partial / Unresolved (M4 only; cannot call M3)** |
| Electrical Assistance | `"Electrical Assistance"` | **Unsupported** (`422`) | **Partial / Unresolved (M3 only; cannot call M4)** |
| Plumbing Assistance | `"Plumbing Assistance"` | **Unsupported** (`422`) | **Partial / Unresolved (M3 only; cannot call M4)** |
| Construction Assistance | `"Construction Assistance"` | **Unsupported** (`422`) | **Unsupported combo for `c2h` in M4** |
| Painting Assistance | `"Painting Assistance"` | **Unsupported** (`422`) | **Unsupported combo for `c2h` in M4** |

---

### C. Provider to Helper (`workflow_type = "provider_to_helper"`)
- **Initiator**: Authenticated Service Provider hiring temporary helper(s) for an ongoing or scheduled trade job.
- **Model 1 Classification Bypass**:
  - When a service provider uses the structured "Hire Helper" workflow and chooses a task from the canonical helper-task selector, **Model 1 classification SHOULD be bypassed** (Model 1 is designed for unstructured free-text customer requests, and free text from a trade provider risks misclassifying into the provider's trade rather than `"Helper"`).
  - If optional free text is ever classified first and returns `"Helper"`, the same mandatory structured sub-skill confirmation applies.
- **Model 3 & Model 4 Compatibility Matrix (`provider_to_helper`)**:

| Confirmed Helper Task | Model 3 `required_skill` | Model 4 `service_category` (`p2h`) | Pipeline Status |
|---|---|---|---|
| Construction Assistance | `"Construction Assistance"` | `"Construction Assistance"` | **Fully Supported (M3 + M4)** |
| Painting Assistance | `"Painting Assistance"` | `"Painting Assistance"` | **Fully Supported (M3 + M4)** |
| Loading and Unloading | `"Loading and Unloading"` | `"Loading and Unloading"` | **Fully Supported (M3 + M4)** |
| General Labour | `"General Labour"` | `"General Labour"` | **Fully Supported (M3 + M4)** |
| Cleaning Assistance | `"Cleaning Assistance"` | `"Cleaning Assistance"` | **Fully Supported (M3 + M4)** |
| Event Setup | **Unsupported** (not in `TASK_SKILLS`) | `"Event Setup"` | **Partial / Unresolved (M4 only; cannot call M3)** |
| Electrical Assistance | `"Electrical Assistance"` | **Unsupported** (`422`) | **Partial / Unresolved (M3 only; cannot call M4)** |
| Plumbing Assistance | `"Plumbing Assistance"` | **Unsupported** (`422`) | **Partial / Unresolved (M3 only; cannot call M4)** |
| Furniture Moving | `"Furniture Moving"` | **Unsupported** (`422`) | **Unsupported in M4 `p2h`** |
| Gardening | `"Gardening"` | **Unsupported** (`422`) | **Unsupported in M4 `p2h`** |
| Packing Assistance | **Unsupported** (not in `TASK_SKILLS`) | **Unsupported** (`422`) | **Unsupported in both M3 and M4 `p2h`** |
| Carpenter helper task | **Unsupported** | **Unsupported** | **Unsupported / Needs Domain Confirmation** |

---

## SECTION 3 – EXPLICIT UNSUPPORTED COMBINATIONS & GAPS

All gaps from Step 1 are classified strictly below without modifying trained categories:

| Gap / Term | Model 1 | Model 3 | Model 4 (`c2p`) | Model 4 (`c2h`) | Model 4 (`p2h`) | Classification & Rule |
|---|---|---|---|---|---|---|
| **Electrical Assistance** | Not a class | **Supported** | Unsupported (`422`) | Unsupported (`422`) | Unsupported (`422`) | **Requires Domain Confirmation.** M3 supports it; M4 rejects it across all workflows. Do not silently rename to `"Construction Assistance"` or `"General Labour"` without explicit approval; if unmapped, disable M4 pricing for `"Electrical Assistance"` tasks. |
| **Plumbing Assistance** | Not a class | **Supported** | Unsupported (`422`) | Unsupported (`422`) | Unsupported (`422`) | **Requires Domain Confirmation.** Same as above: supported in M3 only; unsupported in M4 (`422`). |
| **Event Setup** | Under `"Helper"` | **Unsupported** (OHE unseen) | Unsupported (`422`) | **Supported** | **Supported** | **Requires Domain Confirmation.** Supported by M4 in both helper workflows; unsupported in M3 (`TASK_SKILLS`). Skip Model 3 scoring for `"Event Setup"` (rely on Model 2 / hard filters) unless approved to retrain M3 or add fallback handling. |
| **Packing Assistance** | Under `"Helper"` | **Unsupported** (OHE unseen) | Unsupported (`422`) | **Supported** | Unsupported (`422`) | **Requires Domain Confirmation (M3) / Unsupported (`p2h`).** Supported in M4 `customer_to_helper` only; unsupported in M3 and in M4 `provider_to_helper`. |
| **Furniture Moving** | Under `"Helper"` | **Supported** | Unsupported (`422`) | **Supported** | Unsupported (`422`) | **Supported in `c2h`; Unsupported in `p2h` (M4 `422`).** Do not pass `"Furniture Moving"` to Model 4 when `workflow_type == "provider_to_helper"`. |
| **Gardening** | Under `"Helper"` | **Supported** | Unsupported (`422`) | **Supported** | Unsupported (`422`) | **Supported in `c2h`; Unsupported in `p2h` (M4 `422`).** Disallow Model 4 calls for `"Gardening"` under `provider_to_helper` (or exclude `"Gardening"` from `p2h` selector). |
| **Carpenter-related helper tasks** | No helper sub-label | **Unsupported** | Unsupported | Unsupported | Unsupported | **Unsupported / Requires Domain Confirmation.** Neither `"Carpentry Assistance"` nor `"Woodwork Assistance"` exists in M3 or M4. Carpenters hiring helpers must explicitly choose an existing supported task (e.g., `"Loading and Unloading"`, `"Construction Assistance"`, or `"General Labour"`) if offered; backend must not auto-translate `"Carpenter"` → `"Construction Assistance"`. |
| **Construction Assistance** | Not a class | **Supported** | Unsupported (`422`) | Unsupported (`422`) | **Supported** | **Supported in `p2h`; Unsupported in `c2h` (M4 `422`).** Exclude `"Construction Assistance"` from `customer_to_helper` M4 pricing or restrict it to `provider_to_helper`. |
| **Cleaning Service vs. Cleaning Assistance** | `"Cleaning"` (ambiguous granularity) | `"Cleaning Assistance"` (helper) | `"Cleaning Service"` | `"Cleaning Assistance"` | `"Cleaning Assistance"` | **Workflow-Specific Split (Do Not Conflate).** `"Cleaning"` in `customer_to_provider` maps to `"Cleaning Service"` (trained professional deep cleaning). `"Cleaning Assistance"` applies only when booking a helper in `c2h` or `p2h`. Mixing them causes M4 `422` errors or mispriced quotes (`260 INR/hr` vs `185 INR/hr` base rate in `pricing_rules.py:84,92`). |

*(Note: `"Painting Assistance"` follows the same pattern as `"Construction Assistance"` — supported in Model 3 and Model 4 `provider_to_helper`, **unsupported (`422`)** in Model 4 `customer_to_helper`.)*

---

## SECTION 4 – SKILL MATCHING CONTRACT

Because `HelperSuitabilityService` ignores `helper_skills` (`helper_suitability_service.py:44`) and `generate_data.py`'s `compute_skill_match()` contains random uniform jitter, the backend/orchestration layer must implement the **approved deterministic matching contract**:

### 4.1 Deterministic Matching Rules
1. **Normalization**:
   - Trim leading and trailing whitespace.
   - Collapse repeated internal whitespace characters into a single ASCII space (`" "`).
   - Convert to lowercase (`norm(s) = " ".join(s.strip().lower().split())`).
2. **Exact Normalized Match (`1.0`)**:
   - If `norm(required_skill)` equals `norm(worker_skill)` for any entry in `worker_skills`, `skill_match = 1.0`.
3. **Explicitly Approved Aliases Only (`1.0` or approved weight — UNRESOLVED until any alias table is approved)**:
   - Aliases are permitted **only** when explicitly listed in a reviewed, version-controlled alias dictionary (default: **empty `{}`**).
4. **No Match (`0.0`)**:
   - If neither exact normalized match nor an approved alias matches, `skill_match = 0.0`.
5. **Strictly Prohibited**:
   - No fuzzy string matching (Levenshtein, Jaro-Winkler, difflib).
   - No random jitter (`np.random` / `rng.uniform`).
   - No inferred equivalence between distinct skills (e.g., `"General Labour"` MUST NOT auto-match `"Furniture Moving"` or `"Electrical Assistance"`).

### 4.2 Utility Interface Specification
- **Inputs**:
  - `required_skill: str` (non-empty canonical required skill string)
  - `worker_skills: list[str]` (verified skills stored on the helper/worker profile)
  - `approved_aliases: Mapping[str, frozenset[str]] | None = None` *(default: `None` / empty — no implicit aliases)*
- **Output (`SkillMatchResult`)**:
  - `skill_match: float` (`1.0` or `0.0` under default exact-only rule; bounded strictly within `[0.0, 1.0]`)
  - `matched_via: Literal["exact", "approved_alias", "none"]`
  - `matched_skill: str | None` (the normalized/original `worker_skill` that satisfied the match, or `None`)

---

## SECTION 5 – MODEL RESPONSIBILITIES

### Model 1 – Service Request Classification
- **Scope**: Classifies unstructured free-text service requests (`request_text`, English and Tanglish) into 7 top-level categories (`Electrician`, `Plumber`, `Carpenter`, `Cleaning`, `Helper`, `Painter`, `AC Technician`) or rule-detected `"Out-of-Scope"`.
- **Limits**: Does **not** extract helper sub-skills, complexity, duration, worker count, or `workflow_type`.
- **Gatekeeping Role**: Any clarification status (`ambiguous`, `potential_multi_service`, `out_of_scope` where `needs_clarification == True`) **must halt downstream matching, Model 3, and Model 4** until the user clarifies or splits the request.

### Model 2 – Workforce Recommendation Engine *(Not Implemented Yet)*
- **Current Status**: Design/documentation only (`docs/WORKFORCE_RECOMMENDATION_DESIGN_REFERENCE.md`); no active code, endpoint, or trained artifacts exist in the repository.
- **Intended Scope**: Must perform deterministic hard operational eligibility filtering (category/role alignment, live availability/schedule & concurrent workload capacity, geospatial radius) followed by contextual candidate ranking across all three workflows.
- **Boundary**: Must not be confused with or replaced by Model 3; Model 2 handles cross-workflow eligibility filtering and ranking, whereas Model 3 scores only pre-task helper suitability.

### Model 3 – Helper Suitability Prediction (`RandomForestClassifier`)
- **Scope**: **Helper workflows only** (`customer_to_helper`, `provider_to_helper`) and **only** when `required_skill` belongs to the 9 trained `TASK_SKILLS`.
- **Role**: Provides an **advisory suitability probability and factor explanation**, **not** the sole hard eligibility gate (hard gates remain deterministic in Express/Model 2).
- **Input Ownership**: Backend must deterministically compute `skill_match` and supply all `10` operational/profile numeric features + `required_skill`; `helper_skills` passed to Model 3 is not used internally by the classifier.
- **Exclusion**: **Must never be used for skilled primary trades** (`customer_to_provider`: Electrician, Plumber, Carpenter, Painter, AC Technician, Cleaning Service).

### Model 4 – Service Price Prediction (`XGBRegressor`)
- **Scope**: Predicts service/labour price in **INR** (before taxes, platform fees, discounts, and separately billed materials) across supported `(workflow_type, service_category)` pairs.
- **Strict Contract**: Requires **all 13 features** defined in `PricePredictionRequest`; enforces valid `(workflow_type, service_category)` pairs via HTTP `422`. Backend must block or skip Model 4 calls for unsupported pairs (e.g., `"Electrical Assistance"`, `"Plumbing Assistance"`, `"Furniture Moving"` in `p2h`).
- **Provenance Disclaimer**: Currently trained exclusively on synthetic rule-generated data (`service_price_synthetic.csv`, `data_provenance="synthetic_training_data"`). All outputs must be surfaced clearly as **preliminary estimates**, not guaranteed binding quotes.

---

## SECTION 6 – CLARIFICATION AND VALIDATION RULES

| Condition / State | Downstream Action | System / API Handling Rule |
|---|---|---|
| Model 1 `status == "classified"` (`Electrician`, `Plumber`, `Carpenter`, `Painter`, `AC Technician`, `Cleaning`) | **Proceed** *(customer flow)* | Map `"Cleaning"` → `"Cleaning Service"` if `customer_to_provider`; proceed to booking details, Model 2 candidate filtering/ranking, and Model 4 pricing. *(Model 3 skipped.)* |
| Model 1 `status == "classified"` and `predicted_category == "Helper"` without selected sub-skill | **Stop & Prompt** | Halt before candidate ranking/Model 3/Model 4. Present customer with canonical helper task selector (`WORKFLOW_CATEGORIES["customer_to_helper"]` / supported `TASK_SKILLS`). Proceed only after concrete task selection. |
| Model 1 `status == "ambiguous"` (`needs_clarification == True`) | **Stop & Prompt** | Return `predicted_category`, `secondary_categories`, and `clarification_reason` to UI. Do not invoke Express candidate retrieval, Model 3, or Model 4 until customer picks one category. |
| Model 1 `status == "potential_multi_service"` (`needs_clarification == True`) | **Stop & Prompt** | Ask requester to confirm a single primary service or split into separate service requests (`predicted_category` + `secondary_categories`). Each resulting request runs its own workflow. |
| Model 1 `status == "out_of_scope"` (`needs_clarification == True`) | **Stop & Reject/Inform** | Terminate flow cleanly; inform customer request is outside supported home services. Do not call candidate retrieval, Model 3, or Model 4. |
| Unsupported `(workflow_type, service_category)` combination (e.g., `"Gardening"` in `p2h`, `"Electrical Assistance"` in M4, `"Cleaning"` in M4) | **Stop ML Call / Return Validation Error** | Adapter must detect unsupported pair *before* calling Model 4 (either block selection at booking UI or skip Model 4 with explicit `"estimate_unavailable"` notice rather than letting FastAPI fail with unhandled `422`). Direct Model 4 endpoint calls with invalid pairs fail with HTTP `422`. |
| Invalid Model 3 `required_skill` (outside the 9 `TASK_SKILLS`, e.g., `"Event Setup"`, `"Helper"`) | **Do Not Call Model 3** | Currently `HelperSuitabilityRequest` accepts arbitrary `str` (`len 2..100`) and silently zero-encodes unknown strings (`handle_unknown="ignore"`). Adapter must **skip Model 3** for non-`TASK_SKILLS` categories until a future schema enum lock (`422`) or retrain is approved. |
| Missing any of the 13 Model 4 input features (or out-of-range numeric/enum value) | **Stop Model 4 Call** | Model 4 Pydantic schema rejects with HTTP `422`. Express/orchestrator must collect all required booking + context + candidate inputs before calling Model 4, or withhold price prediction until fields are complete (never fabricate missing values silently). |

---

## SECTION 7 – PRICE PREDICTION INPUT COLLECTION (`13` Model 4 Features)

Schema source: `ml-service/app/schemas/price_prediction.py:22-46` and `pricing_rules.py:57-63`.

| # | Feature Name | Data Type & Validation Bounds | Source Category | User-Supplied vs. Backend-Derived | Notes & Unresolved Source Items |
|---|---|---|---|---|---|
| 1 | `workflow_type` | `Literal["customer_to_provider", "customer_to_helper", "provider_to_helper"]` | `requester_context` | **Backend-derived** | Determined from authenticated role (`customer` vs `provider`) + resolved workflow intent. |
| 2 | `service_category` | `str` (`min_len=2, max_len=100`, must belong to `WORKFLOW_CATEGORIES[workflow_type]`) | `booking_form` + `requester_context` | **Adapter-mapped / User-confirmed** | From Model 1 + adapter (`"Cleaning"` → `"Cleaning Service"`) or confirmed helper subcategory. |
| 3 | `task_complexity` | `Literal["Low", "Medium", "High"]` | `booking_form` *(or **UNRESOLVED**)* | **UNRESOLVED** *(User-selected vs. backend rubric)* | **UNRESOLVED**: Confirm whether booking UI asks user to select `Low/Medium/High` (or size tier) or backend maps task attributes into these 3 levels. Must not invent a silent default without approval. |
| 4 | `expected_duration_hours` | `float` (`> 0.0` and `<= 72.0`) | `booking_form` | **User-supplied** | Entered on booking form by customer/provider (`estimated job hours`). Required `> 0`. |
| 5 | `distance_km` | `float` (`>= 0.0` and `<= 100.0`) | `worker_profile` + `booking_form` (coords) | **Backend-derived** | Haversine / geospatial distance from worker's location to job coordinates. *(In Stage 1 pre-selection pricing, derived over candidate pool; in Stage 2, exact selected worker distance.)* |
| 6 | `number_of_workers` | `int` (`>= 1` and `<= 50`) | `booking_form` | **User-supplied** | Entered by customer/provider (`workers needed`). **UNRESOLVED**: Confirm whether `customer_to_provider` form fixes `1` by default or allows `>= 1`. |
| 7 | `urgency` | `Literal["Normal", "Urgent", "Emergency"]` | `booking_form` | **User-supplied** | Selected by requester on booking form (`Standard/Normal` vs `Urgent` vs `Emergency`). |
| 8 | `demand_level` | `Literal["Low", "Medium", "High"]` | `backend_operational` | **Backend-derived** | Computed from active open requests vs available workers in the area/time window. **UNRESOLVED**: Exact threshold formula (ratio cutoffs for `Low`/`Medium`/`High`) not yet defined in Express. |
| 9 | `worker_experience_years` | `float` (`>= 0.0` and `<= 50.0`) | `worker_profile` | **Backend-derived** | Read from candidate/selected worker profile in MongoDB. **UNRESOLVED**: Exact value choice if computing an aggregate estimate before individual candidates are evaluated (see Two-Stage approach below). |
| 10 | `time_of_day` | `Literal["Morning", "Afternoon", "Evening", "Night"]` | `booking_form` (`job_start`) → `backend_operational` | **Backend-derived** | Derived deterministically from requested `job_start` local timestamp. **UNRESOLVED**: Exact hour boundaries (e.g., `06-12` Morning, `12-17` Afternoon, `17-21` Evening, `21-06` Night) need confirmation. |
| 11 | `day_type` | `Literal["Weekday", "Weekend"]` | `booking_form` (`job_start`) → `backend_operational` | **Backend-derived** | Derived deterministically from requested `job_start` day-of-week (Mon–Fri → `Weekday`, Sat–Sun → `Weekend`). |
| 12 | `location_zone` | `Literal["Urban", "Semi-Urban", "Rural"]` | `booking_form` (address/pin) → `backend_operational` | **Backend-derived** | Mapped from service address pin code / service city zone lookup table. **UNRESOLVED**: Zone lookup dataset/rules not yet defined in backend. |
| 13 | `material_required` | `int` (`0` or `1`) | `booking_form` | **User-supplied** | Checkbox/toggle indicating whether worker brings basic consumable setup (`1`) or customer supplies (`0`). (`pricing_rules.py:155`, `price_generation.py:67-68`.) |

### Two-Stage Pricing Approach (Because Worker Features `distance_km` & `worker_experience_years` Are Required)
Since Model 4 strictly requires `distance_km` and `worker_experience_years` (`None` is rejected with `422`) and we must **not invent arbitrary fake defaults**, Express should apply a two-stage flow:
1. **Stage 1 – Candidate-Level Estimated Price Range (Post-Retrieval / Ranking)**:
   - After candidate filtering/ranking produces the Top-K eligible workers (`K` candidates, each having real `distance_km` and `worker_experience_years`), Express evaluates Model 4 across those real Top-K candidate profiles (when `service_category` is supported by Model 4) to present a grounded **estimated range (`min_inr` – `max_inr`)** alongside each candidate's individual estimate.
   - *(Note: If zero eligible candidates exist, Stage 1 does not run Model 4; return "No available workers nearby" without fabricating worker stats.)*
2. **Stage 2 – Selected-Worker Price Estimate (Final Booking Confirmation)**:
   - When the requester selects a specific worker from the Top-K list, Model 4 is invoked (or read from the Stage 1 result for that worker) using that chosen worker's exact `distance_km` and `worker_experience_years`, displayed with a clear disclaimer that the `INR` figure is a **preliminary synthetic-model labour estimate** (excluding GST, platform fees, and separately billed materials).

---

## SECTION 8 – FINAL CONTRACT SUMMARY & ILLUSTRATIVE FLOWS

### Backend Implementation Checklist Contract
1. **Determine requester context**: Auth session gives `requester_role` (`"customer"` | `"provider"`).
2. **Identify service & halt on clarification**:
   - Customers with free text call `POST /api/ml/classify`. If `needs_clarification == True`, return prompt and **stop**.
   - If `"Helper"` (customer) or structured `provider_to_helper`, require explicit selection from canonical workflow-valid categories before proceeding.
3. **Apply canonical taxonomy validation**:
   - Translate `"Cleaning"` → `"Cleaning Service"` in `customer_to_provider`.
   - Record support flags per target model: `supports_model3 = task_label in TASK_SKILLS and workflow != "customer_to_provider"`; `supports_model4 = task_label in WORKFLOW_CATEGORIES[workflow]`.
4. **Compute deterministic `skill_match`** (for helper matching / Model 3): Exact normalized lowercase-whitespace match = `1.0` (`0.0` otherwise; optional approved alias map).
5. **Filter & Rank Candidates (Planned Model 2 + Optional Advisory Model 3)**:
   - Filter strictly in backend (`role`, `availability`, `schedule/capacity`, `radius`).
   - Call `POST /api/v1/ml/helper-suitability/predict` **only** when `supports_model3 == True` (as an advisory suitability signal + explanation, never for skilled trades).
6. **Compute Two-Stage Price Estimate (Model 4)**:
   - Call `POST /api/v1/ml/price-prediction/predict` **only** when `supports_model4 == True` AND all `13` validated inputs exist (using actual candidate `distance_km` and `worker_experience_years`).

---

### Illustrative Workflow Examples *(Examples Only — Not Actual Production Predictions)*

#### Example 1: `customer_to_provider`
- **User Input**: Free text `"Bathroom tiles have heavy stains and need deep scrubbing"`, `job_start = "2026-12-06T10:00:00"` (Sunday morning), `expected_duration_hours = 3.0`, `number_of_workers = 1`, `urgency = "Normal"`, `task_complexity = "Medium"`, `material_required = 1`, customer urban coordinates.
- **Step 1 (Model 1)**: `POST /api/ml/classify` → illustrative result `predicted_category = "Cleaning"`, `status = "classified"`, `needs_clarification = False`.
- **Step 2 (Taxonomy Adapter)**: `requester_role = "customer"` + `"Cleaning"` → `workflow_type = "customer_to_provider"`, Model 4 `service_category = "Cleaning Service"`, `supports_model3 = False`, `supports_model4 = True`.
- **Step 3 (Express / Planned Model 2)**: Retrieve & rank available Cleaning Service providers (say Candidate A: `distance_km = 2.4`, `worker_experience_years = 5.0`; Candidate B: `distance_km = 6.1`, `worker_experience_years = 2.0`). *Model 3 skipped.*
- **Step 4 (Model 4 Two-Stage Pricing)**:
  - Derive context: `time_of_day = "Morning"`, `day_type = "Weekend"`, `location_zone = "Urban"`, `demand_level = "Medium"`.
  - Stage 1 calls `POST /api/v1/ml/price-prediction/predict` for Candidate A & B → shows ranked providers with illustrative candidate price range (e.g., `~950–1,080 INR` label *"Estimated labour charge; excludes GST/materials"*).
  - Stage 2 upon picking Candidate A locks Candidate A's exact estimate.

#### Example 2: `customer_to_helper`
- **User Input**: Free text `"Need two helpers to shift my sofa and wardrobe to another flat"`, `job_start = "2026-12-07T16:00:00"`, `expected_duration_hours = 4.0`, `number_of_workers = 2`, `urgency = "Normal"`, `task_complexity = "Medium"`, `material_required = 0`.
- **Step 1 (Model 1)**: `POST /api/ml/classify` → illustrative result `predicted_category = "Helper"`, `status = "classified"`, `needs_clarification = False`.
- **Step 2 (User Sub-Skill Confirmation + Adapter)**: Because `"Helper"` is coarse, UI prompts confirmation and customer selects `"Furniture Moving"`.
  - Adapter resolves: `workflow_type = "customer_to_helper"`, Model 3 `required_skill = "Furniture Moving"` (`supports_model3 = True`), Model 4 `service_category = "Furniture Moving"` (`supports_model4 = True`).
- **Step 3 (Deterministic `skill_match` + Model 3 + Planned Model 2)**:
  - Helper H1 has `helper_skills = ["Furniture Moving", "Loading and Unloading"]` → deterministic `skill_match = 1.0`.
  - Helper H2 has `helper_skills = ["General Labour"]` → deterministic `skill_match = 0.0` (no unapproved fuzzy inference).
  - Backend sends H1 & H2 features to `POST /api/v1/ml/helper-suitability/predict`; advisory suitability probabilities + explanations inform Model 2 re-ranking.
- **Step 4 (Model 4 Two-Stage Pricing)**: Backend invokes `POST /api/v1/ml/price-prediction/predict` using Top-K helpers' `distance_km` & `worker_experience_years`, returning estimated INR labour charge range and selected helper quote.

#### Example 3: `provider_to_helper`
- **User Input**: Verified Painter selects `"Hire Helper"` in app → picks `"Painting Assistance"` from structured helper task list (`number_of_workers = 2`, `expected_duration_hours = 5.0`, `task_complexity = "Medium"`, `urgency = "Urgent"`, `material_required = 1`, `job_start = "2026-12-08T09:00:00"`).
- **Step 1 (Model 1)**: **Bypassed** (structured helper task selected directly by authenticated service provider).
- **Step 2 (Taxonomy Adapter)**: `workflow_type = "provider_to_helper"`, `"Painting Assistance"` verified in both `TASK_SKILLS` (`supports_model3 = True`) and `WORKFLOW_CATEGORIES["provider_to_helper"]` (`supports_model4 = True`).
- **Step 3 (Deterministic `skill_match` + Model 3 + Planned Model 2)**: Helpers with `"Painting Assistance"` get `skill_match = 1.0`; others get `0.0`. Hard filters + Model 3 advisory score + Model 2 ranking return Top-K site helpers.
- **Step 4 (Model 4 Two-Stage Pricing)**: Model 4 estimates helper cost under `workflow_type = "provider_to_helper"` and `service_category = "Painting Assistance"` for the ranked/selected helpers.
````

---

## Step 6 – Model Artifact and Dataset Safety

### `git status --short -- models datasets reports`
```text
(empty output — 0 changes in models, datasets, or reports)
```

### `git diff -- models datasets reports`
```text
(empty output — 0 tracked diffs in models, datasets, or reports)
```

### Model Directory Contents & SHA-256 Hashes

#### `models/model1/`
| File | Size | SHA-256 |
|---|---:|---|
| `model1_classification_report.txt` | `1,472` bytes | `947C718B4D080F89CFCE5861E4301D70AD983AC5E63FA4226002AC2EA78422E5` |
| `model1_confusion_matrix.png` | `76,004` bytes | `B31C4120DDC258C9BCB79C8456899EA2393BF1AC1CFA023F06C411DEBC637C47` |
| `model1_metadata.json` | `9,164` bytes | `48DED9E3E0026F1D331EDAA0B5E7EFFD6A1C664B2B1F12FCB544D4CE14D17A66` |
| `model1_tfidf_logreg.joblib` | `2,749,588` bytes | `09BB1A20F57200D9DEACB686502024170F28965C6954E931065EA8852E203C39` |

#### `models/helper_suitability/`
| File | Size | SHA-256 |
|---|---:|---|
| `class_names.json` | `45` bytes | `7BE1F1CD3292CB670999F627B01E5B2C7267860297D833E62DED26D7D5683C2C` |
| `feature_names.json` | `1,026` bytes | `824B821E7756BFA5597DA0FC767EF6A9997FEDF9511F5A008429436770FBEE9D` |
| `helper_suitability_pipeline.joblib` | `6,241,723` bytes | `7F84DE1CD36B4B8C53E1573D6CFD5CD4883572D22F51A025129F18C55FBB1312` |
| `model_metadata.json` | `3,790` bytes | `6E8DC1C93C3ACCC38D4CE7F09BEA4FA492044C696074B07D4D29F4046138C3D0` |

#### `models/price_prediction/`
| File | Size | SHA-256 |
|---|---:|---|
| `feature_names.json` | `2,298` bytes | `AB41F02F288F85A917BB136D6B178FD2FE70BB86527D986339F91A5AACB68A95` |
| `model_metadata.json` | `5,073` bytes | `08BB8BCC988B2B62E73FEAD6F9CC2100AFD7D38FCA1790C9707AC1861342A33C` |
| `preprocessing_metadata.json` | `269` bytes | `03E7A4AE5F3B91C10D1E7C3D69E8698953061227D1C160EA8E0A252EFDB19A52` |
| `xgboost_price_pipeline.joblib` | `685,337` bytes | `BC6A863403E5E246E59933956A44FAE777E73FB6677A46C3570EB9FEA4B2894D` |

---

## Step 7 – Final Verification Summary

1. **Current branch and HEAD commit**: `main` @ `e386b3c` (`Implement Model 3 (Helper Suitability) and Model 4 (XGBoost Price Prediction)`), up to date with `origin/main`.
2. **Staged changes**: **None** (zero staged modifications in the Git index).
3. **Modified tracked files**: **10** (`+438 / -35` lines across `ml-service/` and `tests/ml/`).
4. **Untracked files**: **3** prior documentation files (`docs/COMPLETE_ML_MODEL_STATUS_REPORT.md`, `docs/PHASE_B_STEP_1_TAXONOMY_AUDIT.md`, `docs/PHASE_B_STEP_2_CANONICAL_TAXONOMY_DESIGN.md`), plus **`1`** audit report (`docs/PHASE_A_GIT_FINAL_AUDIT.md`) created for this task (`4` total untracked files after audit output creation).
5. **Complete list of changed files**:
   - *Modified tracked*: `ml-service/app/main.py`, `ml-service/app/ml/helper_suitability/train.py`, `ml-service/app/ml/price_prediction/train.py`, `ml-service/app/services/classification_service.py`, `ml-service/app/services/helper_suitability_service.py`, `ml-service/app/services/price_prediction_service.py`, `ml-service/requirements.txt`, `ml-service/tests/test_classification_api.py`, `tests/ml/test_helper_suitability.py`, `tests/ml/test_price_prediction.py`.
   - *Untracked*: `docs/COMPLETE_ML_MODEL_STATUS_REPORT.md`, `docs/PHASE_B_STEP_1_TAXONOMY_AUDIT.md`, `docs/PHASE_B_STEP_2_CANONICAL_TAXONOMY_DESIGN.md`, `docs/PHASE_A_GIT_FINAL_AUDIT.md`.
6. **Unexpected or unrelated changes**: None in code, tests, models, or datasets. *(Note that `docs/PHASE_B_STEP_1_TAXONOMY_AUDIT.md` and `docs/PHASE_B_STEP_2_CANONICAL_TAXONOMY_DESIGN.md` are Phase B planning/design docs sitting untracked alongside Phase A code/status doc edits—keep separate if committing Phase A and Phase B docs in distinct commits.)*
7. **Model artifacts, datasets, and validation reports unchanged**: **Confirmed unchanged** (empty `git status --short -- models datasets reports`, empty `git diff -- models datasets reports`, matching SHA-256 checksums).
8. **Whitespace or line-ending warnings**:
   - `git diff --check` and `git diff --cached --check` reported **zero whitespace errors**.
   - Git emitted `warning: in the working copy of 'ml-service/tests/test_classification_api.py', LF will be replaced by CRLF the next time Git touches it` (line-ending normalization warning on Windows; Git also treated the stderr warning under PowerShell cleanly with exit code 0).
9. **Command failures**: **Zero** command failures (all read-only commands exited `0`).
10. **Consistency between `git status`, `git diff --name-status`, and `git diff --stat`**: **100% consistent** — all three report the exact same `10` modified tracked files (`438` insertions, `35` deletions).
