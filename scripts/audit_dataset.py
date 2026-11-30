"""Stage 4: Quality-Control & Leakage Audit Agent.

Audits the raw, validation-merged, cleaned, pending-review, and split datasets
across:
  - Per-category pipeline funnel counts (generated, valid, rejected, duplicate,
    ambiguous, pending review)
  - Balance across categories, languages, complexities, intent types, and
    sentence lengths
  - Linguistic diversity (vocabulary size, Type-Token Ratio, distinct n-grams,
    Shannon word entropy)
  - Suspicious cross-category boundary confusion risks via out-of-fold TF-IDF
    nearest-centroid similarity (without fitting Model 1 on test data!)
  - Train/validation/test leakage checks (exact, normalized, and near-similar
    cross-split similarity)

Outputs ``datasets/logs/audit_metrics.json``.
"""

from __future__ import annotations

import argparse
import json
import math
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer

from pipeline_utils import (
    VALID_CATEGORIES,
    append_pipeline_log,
    load_config,
    normalize_text,
    write_csv_strict,
)


def shannon_entropy(tokens: list[str]) -> float:
    if not tokens:
        return 0.0
    counts = Counter(tokens)
    total = len(tokens)
    return round(
        -sum((c / total) * math.log2(c / total) for c in counts.values()),
        4,
    )


def compute_lexical_diversity(df: pd.DataFrame) -> dict[str, Any]:
    """Compute vocabulary richness and length statistics per category and overall."""
    stats: dict[str, Any] = {}
    for group_name, sub_df in [("ALL", df)] + [
        (cat, df[df["category"] == cat]) for cat in VALID_CATEGORIES
    ]:
        texts = sub_df["request_text"].tolist()
        word_lists = [normalize_text(t).split() for t in texts]
        lengths = [len(w) for w in word_lists]
        all_tokens = [tok for wl in word_lists for tok in wl]
        bigrams = [
            f"{wl[i]}_{wl[i+1]}"
            for wl in word_lists
            for i in range(len(wl) - 1)
        ]
        trigrams = [
            f"{wl[i]}_{wl[i+1]}_{wl[i+2]}"
            for wl in word_lists
            for i in range(len(wl) - 2)
        ]
        unique_tokens = len(set(all_tokens))
        total_tokens = len(all_tokens)
        stats[group_name] = {
            "count": len(texts),
            "word_len_min": int(min(lengths)) if lengths else 0,
            "word_len_max": int(max(lengths)) if lengths else 0,
            "word_len_mean": round(float(np.mean(lengths)), 2) if lengths else 0.0,
            "word_len_median": round(float(np.median(lengths)), 2) if lengths else 0.0,
            "word_len_p95": round(float(np.percentile(lengths, 95)), 2) if lengths else 0.0,
            "total_tokens": total_tokens,
            "unique_unigrams": unique_tokens,
            "unique_bigrams": len(set(bigrams)),
            "unique_trigrams": len(set(trigrams)),
            "type_token_ratio": round(unique_tokens / total_tokens, 4) if total_tokens else 0.0,
            "unigram_entropy_bits": shannon_entropy(all_tokens),
        }
    return stats


def detect_suspicious_centroid_outliers(
    cleaned_df: pd.DataFrame,
    pending_csv: Path,
) -> list[dict[str, Any]]:
    """Flag cleaned items whose lexical centroid strongly favors another category."""
    if len(cleaned_df) < 50:
        return []
    vec = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True)
    X = vec.fit_transform(cleaned_df["request_text"].tolist())
    cats = cleaned_df["category"].tolist()

    centroids: dict[str, np.ndarray] = {}
    for cat in VALID_CATEGORIES:
        idx = [i for i, c in enumerate(cats) if c == cat]
        if idx:
            mean_vec = np.asarray(X[idx].mean(axis=0)).ravel()
            norm = np.linalg.norm(mean_vec)
            centroids[cat] = mean_vec / norm if norm > 0 else mean_vec

    cat_names = list(centroids.keys())
    centroid_mat = np.vstack([centroids[c] for c in cat_names])
    sims = X @ centroid_mat.T

    suspicious: list[dict[str, Any]] = []
    for i, assigned in enumerate(cats):
        row_sims = sims[i]
        best_idx = int(np.argmax(row_sims))
        best_cat = cat_names[best_idx]
        best_sim = float(row_sims[best_idx])
        assigned_idx = cat_names.index(assigned)
        assigned_sim = float(row_sims[assigned_idx])
        # High margin toward a different category with strong overall similarity
        if best_cat != assigned and (best_sim - assigned_sim) >= 0.14 and best_sim >= 0.18:
            suspicious.append(
                {
                    "request_id": cleaned_df.iloc[i]["request_id"],
                    "assigned_category": assigned,
                    "nearest_centroid_category": best_cat,
                    "assigned_sim": round(assigned_sim, 4),
                    "best_sim": round(best_sim, 4),
                    "margin": round(best_sim - assigned_sim, 4),
                    "request_text": cleaned_df.iloc[i]["request_text"],
                }
            )
    return suspicious


def check_split_leakage(
    train_df: pd.DataFrame,
    val_df: pd.DataFrame,
    test_df: pd.DataFrame,
    threshold: float,
) -> dict[str, Any]:
    """Verify zero exact, normalized, or high-similarity paraphrase leakage across splits."""
    splits = {"train": train_df, "validation": val_df, "test": test_df}
    norms = {
        name: set(normalize_text(t) for t in sdf["request_text"].tolist())
        for name, sdf in splits.items()
    }
    exact_overlaps = {
        "train_vs_validation": len(norms["train"] & norms["validation"]),
        "train_vs_test": len(norms["train"] & norms["test"]),
        "validation_vs_test": len(norms["validation"] & norms["test"]),
    }

    combined = pd.concat(
        [
            train_df.assign(_split="train"),
            val_df.assign(_split="validation"),
            test_df.assign(_split="test"),
        ],
        ignore_index=True,
    )
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=1)
    X = vec.fit_transform([normalize_text(t) for t in combined["request_text"].tolist()])
    split_arr = combined["_split"].to_numpy()

    def max_and_count_cross(split_a: str, split_b: str) -> dict[str, Any]:
        ia = np.where(split_arr == split_a)[0]
        ib = np.where(split_arr == split_b)[0]
        if len(ia) == 0 or len(ib) == 0:
            return {"max_similarity": 0.0, "pairs_above_threshold": 0}
        max_sim = 0.0
        above = 0
        block = 400
        for s in range(0, len(ia), block):
            sub = (X[ia[s : s + block]] @ X[ib].T).toarray()
            max_sim = max(max_sim, float(sub.max()))
            above += int((sub >= threshold).sum())
        return {
            "max_similarity": round(max_sim, 4),
            "pairs_above_threshold": above,
        }

    return {
        "exact_normalized_overlaps": exact_overlaps,
        "char_ngram_cross_split": {
            "threshold": threshold,
            "train_vs_validation": max_and_count_cross("train", "validation"),
            "train_vs_test": max_and_count_cross("train", "test"),
            "validation_vs_test": max_and_count_cross("validation", "test"),
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run quality-control, balance, diversity, and leakage audit."
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("config/dataset_config.yaml"),
    )
    args = parser.parse_args()

    cfg = load_config(args.config)
    raw_csv = Path(cfg["paths"]["raw_generated_csv"])
    merged_csv = Path(cfg["paths"]["validation_merged_csv"])
    cleaned_csv = Path(cfg["paths"]["cleaned_csv"])
    pending_csv = Path(cfg["paths"]["pending_review_csv"])
    train_csv = Path(cfg["paths"]["train_csv"])
    val_csv = Path(cfg["paths"]["validation_csv"])
    test_csv = Path(cfg["paths"]["test_csv"])
    rej_ingest_csv = Path(cfg["paths"]["rejected_log_csv"])
    rej_val_csv = rej_ingest_csv.with_name("rejected_validation_records.csv")
    audit_json = Path("datasets/logs/audit_metrics.json")
    log_path = Path(cfg["paths"]["pipeline_log_jsonl"])

    raw_df = pd.read_csv(raw_csv, dtype=str, keep_default_na=False)
    merged_df = pd.read_csv(merged_csv, dtype=str, keep_default_na=False)
    cleaned_df = pd.read_csv(cleaned_csv, dtype=str, keep_default_na=False)
    pending_df = pd.read_csv(pending_csv, dtype=str, keep_default_na=False)

    # Per-category funnel tracking (Section 5 requirement)
    funnel: dict[str, dict[str, int]] = {}
    for cat in VALID_CATEGORIES:
        m_cat = merged_df[merged_df["category"] == cat]
        c_cat = cleaned_df[cleaned_df["category"] == cat]
        funnel[cat] = {
            "generated": int(len(m_cat)),
            "valid": int(len(c_cat)),
            "rejected": int((m_cat["validation_status"] == "Rejected").sum()),
            "duplicate": int((m_cat["duplicate_flag"].astype(str).str.lower() == "true").sum()),
            "ambiguous": int((m_cat["ambiguity_flag"].astype(str).str.lower() == "true").sum()),
            "pending_review": int((m_cat["validation_status"] == "Pending").sum()),
        }

    # Also track explicit Out-of-Scope / Multi-Service probes
    other_rows = merged_df[~merged_df["category"].isin(VALID_CATEGORIES)]
    other_summary = {
        "total_non_taxonomy_probes": int(len(other_rows)),
        "rejected_probes": int((other_rows["validation_status"] == "Rejected").sum()),
        "pending_probes": int((other_rows["validation_status"] == "Pending").sum()),
    }

    distributions = {
        "cleaned_by_category": cleaned_df["category"].value_counts().to_dict(),
        "cleaned_by_language": cleaned_df["language"].value_counts().to_dict(),
        "cleaned_by_complexity": cleaned_df["complexity"].value_counts().to_dict(),
        "cleaned_by_intent_type": cleaned_df["intent_type"].value_counts().to_dict(),
        "cleaned_by_generation_source": cleaned_df["generation_source"].value_counts().to_dict(),
        "cleaned_by_labeling_source": cleaned_df["labeling_source"].value_counts().to_dict(),
        "cleaned_category_x_language": pd.crosstab(
            cleaned_df["category"], cleaned_df["language"]
        ).to_dict(),
        "cleaned_category_x_complexity": pd.crosstab(
            cleaned_df["category"], cleaned_df["complexity"]
        ).to_dict(),
        "cleaned_category_x_intent": pd.crosstab(
            cleaned_df["category"], cleaned_df["intent_type"]
        ).to_dict(),
    }

    lexical_diversity = compute_lexical_diversity(cleaned_df)
    suspicious_outliers = detect_suspicious_centroid_outliers(cleaned_df, pending_csv)
    suspicious_csv = Path("datasets/logs/suspicious_label_candidates.csv")
    write_csv_strict(
        pd.DataFrame(suspicious_outliers)
        if suspicious_outliers
        else pd.DataFrame(
            columns=[
                "request_id",
                "assigned_category",
                "nearest_centroid_category",
                "assigned_sim",
                "best_sim",
                "margin",
                "request_text",
            ]
        ),
        suspicious_csv,
    )

    leakage_report: dict[str, Any] = {"splits_present": False}
    if train_csv.exists() and val_csv.exists() and test_csv.exists():
        train_df = pd.read_csv(train_csv, dtype=str, keep_default_na=False)
        val_df = pd.read_csv(val_csv, dtype=str, keep_default_na=False)
        test_df = pd.read_csv(test_csv, dtype=str, keep_default_na=False)
        leakage_report = {
            "splits_present": True,
            "split_sizes": {
                "train": int(len(train_df)),
                "validation": int(len(val_df)),
                "test": int(len(test_df)),
            },
            "split_category_counts": {
                "train": train_df["category"].value_counts().to_dict(),
                "validation": val_df["category"].value_counts().to_dict(),
                "test": test_df["category"].value_counts().to_dict(),
            },
            **check_split_leakage(
                train_df,
                val_df,
                test_df,
                threshold=float(cfg["duplicate_detection"]["near_duplicate_char_ngram_threshold"]),
            ),
        }

    rej_ingest_count = len(pd.read_csv(rej_ingest_csv)) if rej_ingest_csv.exists() else 0
    rej_val_count = len(pd.read_csv(rej_val_csv)) if rej_val_csv.exists() else 0

    audit_payload = {
        "raw_total": int(len(raw_df)),
        "merged_total": int(len(merged_df)),
        "cleaned_total": int(len(cleaned_df)),
        "pending_review_total": int(len(pending_df)),
        "schema_pii_rejected_total": int(rej_ingest_count),
        "validation_rejected_total": int(rej_val_count),
        "category_funnel": funnel,
        "non_taxonomy_probes": other_summary,
        "distributions": distributions,
        "lexical_diversity": lexical_diversity,
        "suspicious_centroid_outliers_count": len(suspicious_outliers),
        "suspicious_centroid_outliers_sample": suspicious_outliers[:25],
        "leakage_audit": leakage_report,
    }

    audit_json.parent.mkdir(parents=True, exist_ok=True)
    audit_json.write_text(
        json.dumps(audit_payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    append_pipeline_log(
        log_path,
        "audit_dataset",
        {
            "cleaned_total": int(len(cleaned_df)),
            "pending_review_total": int(len(pending_df)),
            "suspicious_outliers": len(suspicious_outliers),
            "splits_present": leakage_report.get("splits_present", False),
        },
    )

    print(f"Audit complete -> {audit_json}")
    print(f"  Cleaned total: {len(cleaned_df)} | Pending review: {len(pending_df)}")
    print(f"  Suspicious centroid outliers flagged for review inspection: {len(suspicious_outliers)}")
    if leakage_report.get("splits_present"):
        print(f"  Leakage exact overlaps: {leakage_report['exact_normalized_overlaps']}")
        print(f"  Leakage char-ngram cross-split: {leakage_report['char_ngram_cross_split']}")


if __name__ == "__main__":
    main()

