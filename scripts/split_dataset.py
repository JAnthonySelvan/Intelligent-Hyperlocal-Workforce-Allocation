"""Stage 5: Group-Aware Stratified Dataset Splitter (70 / 15 / 15).

Splits ``datasets/processed/service_requests_cleaned.csv`` into isolated
Train (70%), Validation (15%), and Test (15%) CSVs while guaranteeing that
related paraphrase / near-duplicate request families stay together in a single
split to prevent cross-split data leakage.
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer

from pipeline_utils import (
    SCHEMA_COLUMNS,
    VALID_CATEGORIES,
    append_pipeline_log,
    ensure_safe_to_overwrite,
    load_config,
    normalize_text,
    write_csv_strict,
)
from detect_duplicates import UnionFind, compute_skeleton


def build_paraphrase_families(
    df: pd.DataFrame,
    family_threshold: float,
) -> list[int]:
    """Cluster closely related paraphrases / shared skeletons into atomic groups."""
    n = len(df)
    uf = UnionFind(n)
    norms = [normalize_text(t) for t in df["request_text"].tolist()]

    # Group by identical normalized skeleton within the same category
    skel_groups: dict[tuple[str, str], list[int]] = defaultdict(list)
    for i, t in enumerate(df["request_text"].tolist()):
        skel = compute_skeleton(t)
        if len(skel.split()) >= 4 and "<" in skel:
            skel_groups[(str(df.iloc[i]["category"]), skel)].append(i)
    for idxs in skel_groups.values():
        for other in idxs[1:]:
            uf.union(idxs[0], other)

    # Group by char_wb 3-5 gram cosine >= family_threshold
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=1)
    X = vec.fit_transform(norms)
    block = 500
    for start in range(0, n, block):
        end = min(start + block, n)
        sims = (X[start:end] @ X.T).toarray()
        for local_i in range(end - start):
            r = start + local_i
            cols = np.where(sims[local_i, r + 1 :] >= family_threshold)[0]
            for offset in cols:
                c = r + 1 + int(offset)
                uf.union(r, c)

    root_to_gid: dict[int, int] = {}
    group_ids: list[int] = []
    for i in range(n):
        root = uf.find(i)
        if root not in root_to_gid:
            root_to_gid[root] = len(root_to_gid)
        group_ids.append(root_to_gid[root])
    return group_ids


def group_stratified_split(
    df: pd.DataFrame,
    group_ids: list[int],
    ratios: dict[str, float],
    seed: int,
) -> dict[int, str]:
    """Assign each atomic family group to train / validation / test cleanly."""
    rng = np.random.default_rng(seed)
    work = df.copy().reset_index(drop=True)
    work["_group"] = group_ids

    # Build per-group counts of (category, language)
    groups: dict[int, list[int]] = defaultdict(list)
    for idx, gid in enumerate(group_ids):
        groups[gid].append(idx)

    # Target counts per split for overall total, each category, and each (category, language)
    total_n = len(work)
    split_names = ["train", "validation", "test"]
    split_targets = {s: ratios[s] * total_n for s in split_names}
    cat_counts = work["category"].value_counts().to_dict()
    stratum_counts = (
        work.groupby(["category", "language"]).size().to_dict()
    )

    cat_targets = {
        s: {cat: ratios[s] * cnt for cat, cnt in cat_counts.items()}
        for s in split_names
    }
    stratum_targets = {
        s: {k: ratios[s] * cnt for k, cnt in stratum_counts.items()}
        for s in split_names
    }

    current_total = {s: 0 for s in split_names}
    current_cat = {s: defaultdict(int) for s in split_names}
    current_stratum = {s: defaultdict(int) for s in split_names}

    # Sort groups: largest groups first (for tight balancing), randomized tie-break
    shuffled_gids = list(groups.keys())
    rng.shuffle(shuffled_gids)
    ordered_gids = sorted(shuffled_gids, key=lambda g: len(groups[g]), reverse=True)

    group_to_split: dict[int, str] = {}
    for gid in ordered_gids:
        members = groups[gid]
        g_size = len(members)
        g_cats = work.loc[members, "category"].value_counts().to_dict()
        g_strata = (
            work.loc[members].groupby(["category", "language"]).size().to_dict()
        )

        best_split = "train"
        best_score = float("inf")

        for s in split_names:
            # Penalize deficit/overshoot across stratum, category, and total split targets
            # Score is relative squared error after tentatively placing group in split s
            score = 0.0
            for st, cnt in g_strata.items():
                tgt = max(stratum_targets[s][st], 1.0)
                new_val = current_stratum[s][st] + cnt
                old_err = ((current_stratum[s][st] - tgt) / tgt) ** 2
                new_err = ((new_val - tgt) / tgt) ** 2
                score += 3.0 * (new_err - old_err)

            for cat, cnt in g_cats.items():
                tgt = max(cat_targets[s][cat], 1.0)
                new_val = current_cat[s][cat] + cnt
                old_err = ((current_cat[s][cat] - tgt) / tgt) ** 2
                new_err = ((new_val - tgt) / tgt) ** 2
                score += 2.0 * (new_err - old_err)

            tot_tgt = max(split_targets[s], 1.0)
            old_t_err = ((current_total[s] - tot_tgt) / tot_tgt) ** 2
            new_t_err = ((current_total[s] + g_size - tot_tgt) / tot_tgt) ** 2
            score += 1.5 * (new_t_err - old_t_err)

            # Slight bias to fill deficits cleanly
            if current_total[s] < split_targets[s]:
                score -= 0.001 * (split_targets[s] - current_total[s]) / tot_tgt

            if score < best_score:
                best_score = score
                best_split = s

        group_to_split[gid] = best_split
        current_total[best_split] += g_size
        for cat, cnt in g_cats.items():
            current_cat[best_split][cat] += cnt
        for st, cnt in g_strata.items():
            current_stratum[best_split][st] += cnt

    return group_to_split


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Group-aware stratified 70/15/15 dataset splitter."
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("config/dataset_config.yaml"),
    )
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    cfg = load_config(args.config)
    seed = int(cfg["project"]["random_seed"])
    cleaned_csv = Path(cfg["paths"]["cleaned_csv"])
    train_csv = Path(cfg["paths"]["train_csv"])
    val_csv = Path(cfg["paths"]["validation_csv"])
    test_csv = Path(cfg["paths"]["test_csv"])
    split_meta_json = Path("datasets/metadata/split_metadata.json")
    log_path = Path(cfg["paths"]["pipeline_log_jsonl"])

    for p in (train_csv, val_csv, test_csv):
        ensure_safe_to_overwrite(
            p,
            bool(cfg["safety"]["allow_overwrite_approved"]),
            args.force,
        )

    df = pd.read_csv(cleaned_csv, dtype=str, keep_default_na=False)
    fam_thresh = float(cfg["splitting"]["family_similarity_threshold"])
    ratios = {
        "train": float(cfg["splitting"]["train_ratio"]),
        "validation": float(cfg["splitting"]["validation_ratio"]),
        "test": float(cfg["splitting"]["test_ratio"]),
    }

    group_ids = build_paraphrase_families(df, fam_thresh)
    group_to_split = group_stratified_split(df, group_ids, ratios, seed)

    assigned_splits = [group_to_split[gid] for gid in group_ids]
    df_with_split = df.copy()
    df_with_split["_split"] = assigned_splits
    df_with_split["_family_group"] = group_ids

    # Deterministically shuffle row order within each split using fixed seed
    train_df = df_with_split[df_with_split["_split"] == "train"].sample(
        frac=1.0, random_state=seed
    )
    val_df = df_with_split[df_with_split["_split"] == "validation"].sample(
        frac=1.0, random_state=seed + 1
    )
    test_df = df_with_split[df_with_split["_split"] == "test"].sample(
        frac=1.0, random_state=seed + 2
    )

    # Assert zero family leakage across splits
    tr_fams = set(train_df["_family_group"])
    va_fams = set(val_df["_family_group"])
    te_fams = set(test_df["_family_group"])
    assert len(tr_fams & va_fams) == 0, "Family leakage between train and validation!"
    assert len(tr_fams & te_fams) == 0, "Family leakage between train and test!"
    assert len(va_fams & te_fams) == 0, "Family leakage between validation and test!"

    write_csv_strict(train_df, train_csv, columns=SCHEMA_COLUMNS)
    write_csv_strict(val_df, val_csv, columns=SCHEMA_COLUMNS)
    write_csv_strict(test_df, test_csv, columns=SCHEMA_COLUMNS)

    num_total = len(df)
    split_meta: dict[str, Any] = {
        "random_seed": seed,
        "methodology": (
            "Group-aware stratified splitting: records are first clustered into atomic "
            f"paraphrase/template families (char_wb 3-5 gram TF-IDF cosine >= {fam_thresh} "
            "or identical slot-masked sentence skeleton), then allocated atomically to "
            "70% Train / 15% Validation / 15% Test while stratifying by category and language."
        ),
        "family_similarity_threshold": fam_thresh,
        "total_cleaned_records": num_total,
        "total_atomic_families": len(set(group_ids)),
        "multi_member_families": sum(
            1 for gid, cnt in pd.Series(group_ids).value_counts().items() if cnt > 1
        ),
        "splits": {
            "train": {
                "count": int(len(train_df)),
                "ratio": round(len(train_df) / num_total, 4),
                "category_counts": train_df["category"].value_counts().to_dict(),
                "language_counts": train_df["language"].value_counts().to_dict(),
            },
            "validation": {
                "count": int(len(val_df)),
                "ratio": round(len(val_df) / num_total, 4),
                "category_counts": val_df["category"].value_counts().to_dict(),
                "language_counts": val_df["language"].value_counts().to_dict(),
            },
            "test": {
                "count": int(len(test_df)),
                "ratio": round(len(test_df) / num_total, 4),
                "category_counts": test_df["category"].value_counts().to_dict(),
                "language_counts": test_df["language"].value_counts().to_dict(),
            },
        },
        "test_set_isolation_policy": (
            "Test set is strictly isolated and must not be inspected for feature engineering, "
            "hyperparameter tuning, or prompt adjustments."
        ),
    }

    split_meta_json.parent.mkdir(parents=True, exist_ok=True)
    split_meta_json.write_text(
        json.dumps(split_meta, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    append_pipeline_log(
        log_path,
        "split_dataset",
        {
            "seed": seed,
            "train_count": int(len(train_df)),
            "validation_count": int(len(val_df)),
            "test_count": int(len(test_df)),
            "atomic_families": len(set(group_ids)),
        },
    )

    print(
        f"Split {num_total} records across {len(set(group_ids))} atomic families "
        f"(seed={seed}):"
    )
    print(f"  Train     : {len(train_df):5d} ({len(train_df)/num_total:.2%}) -> {train_csv}")
    print(f"  Validation: {len(val_df):5d} ({len(val_df)/num_total:.2%}) -> {val_csv}")
    print(f"  Test      : {len(test_df):5d} ({len(test_df)/num_total:.2%}) -> {test_csv}")


if __name__ == "__main__":
    main()

