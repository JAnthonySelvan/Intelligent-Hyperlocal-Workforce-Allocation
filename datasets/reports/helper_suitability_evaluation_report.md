# Helper Suitability Evaluation Report (Model 3)

> **Preliminary Synthetic-Data Implementation**: All metrics below were measured on a synthetic rule-labeled dataset. They do **not** prove real-world workforce suitability performance.

## 1. Split Summary
- **Train**: 3,430 records
- **Validation**: 788 records
- **Test (Untouched until final evaluation)**: 782 records
- **Positive Class**: `1` (`Suitable`)

## 2. Baseline vs. Random Forest (Test Set)
| Model | Accuracy | Precision | Recall | F1-Score | ROC-AUC |
|---|---:|---:|---:|---:|---:|
| Dummy (Most Frequent) | 0.6355 | 0.0000 | 0.0000 | 0.0000 | 0.5 |
| Simple Heuristic | 0.8133 | 0.6936 | 0.8737 | 0.7733 | N/A |
| **Random Forest (Val)** | 0.9949 | 0.9894 | 0.9964 | 0.9929 | 0.9997 |
| **Random Forest (Test)** | **0.9872** | **0.9893** | **0.9754** | **0.9823** | **0.9995** |

## 3. Test Confusion Matrix & Error Analysis
- **True Negatives (TN)**: 494 — Unsuitable helpers correctly rejected.
- **True Positives (TP)**: 278 — Suitable helpers correctly identified.
- **False Positives (FP)**: 3 — Helpers predicted suitable despite failing task constraints (highest operational risk: poor service quality or cancellation).
- **False Negatives (FN)**: 7 — Capable helpers incorrectly excluded (reduces worker opportunity and matching pool).

## 4. Test Classification Report
```text
precision    recall  f1-score   support

Unsuitable (0)     0.9860    0.9940    0.9900       497
  Suitable (1)     0.9893    0.9754    0.9823       285

      accuracy                         0.9872       782
     macro avg     0.9877    0.9847    0.9862       782
  weighted avg     0.9872    0.9872    0.9872       782
```
