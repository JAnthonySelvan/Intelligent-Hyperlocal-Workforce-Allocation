"""Stage 3: Duplicate & Template-Repetition Quality-Control Agent.

Detects:
  1. Exact normalized text duplicates.
  2. Near duplicates via character n-gram TF-IDF cosine similarity and token
     Jaccard / spelling edit similarity.
  3. Excessive structural template repetition via domain-slot masking.

Marks duplicate occurrences with ``duplicate_flag = True`` (keeping one
canonical representative per cluster) and exports
``datasets/processed/service_requests_cleaned.csv`` containing only
``validation_status == "Validated"`` and ``duplicate_flag == False`` records.
"""

from __future__ import annotations

import argparse
import difflib
import re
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

SLOT_PATTERNS: list[tuple[str, str]] = [
    (r"\b\d+\b", "<NUM>"),
    (
        r"\b(bedroom|living room|hall|kitchen|bathroom|washroom|toilet|balcony|terrace|garage|office|shop|flat|apartment|house|room)\b",
        "<LOC>",
    ),
    (
        r"\b(ceiling fan|exhaust fan|pedestal fan|tube light|led light|bulb|switchboard|socket|mcb|inverter|tap|faucet|sink|flush tank|pipe|drain|door|cupboard|wardrobe|bed|table|chair|sofa|carpet|mattress|wall|ceiling|split ac|window ac|ac)\b",
        "<ITEM>",
    ),
    (r"\b(today|tomorrow|urgently|immediately|asap|morning|evening|tonight|now)\b", "<TIME>"),
]


class UnionFind:
    """Disjoint-set structure for clustering duplicate and family groups."""

    def __init__(self, n: int) -> None:
        self.parent = list(range(n))

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            if ra < rb:
                self.parent[rb] = ra
            else:
                self.parent[ra] = rb


def compute_skeleton(text: str) -> str:
    """Mask common room/object/number/time slots to detect rigid template clones."""
    s = normalize_text(text)
    for pat, token in SLOT_PATTERNS:
        s = re.sub(pat, token, s)
    return re.sub(r"\s+", " ", s).strip()


def token_jaccard(a_tokens: set[str], b_tokens: set[str]) -> float:
    if not a_tokens or not b_tokens:
        return 0.0
    return len(a_tokens & b_tokens) / len(a_tokens | b_tokens)


def detect_duplicates(
    df: pd.DataFrame,
    char_threshold: float,
    jaccard_threshold: float,
    max_skeleton_group: int,
    min_words: int,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Identify exact, near, spelling-variant, and template-skeleton duplicates."""
    work = df.copy().reset_index(drop=True)
    n = len(work)
    if n == 0:
        return work, pd.DataFrame()

    norms = [normalize_text(t) for t in work["request_text"]]
    skeletons = [compute_skeleton(t) for t in work["request_text"]]
    token_sets = [set(nt.split()) for nt in norms]

    uf = UnionFind(n)
    pair_reasons: dict[int, set[str]] = defaultdict(set)

    # 1. Exact normalized duplicates
    norm_groups: dict[str, list[int]] = defaultdict(list)
    for idx, nt in enumerate(norms):
        norm_groups[nt].append(idx)
    for indices in norm_groups.values():
        if len(indices) > 1:
            base = indices[0]
            for other in indices[1:]:
                uf.union(base, other)
                pair_reasons[other].add("exact_normalized_duplicate")

    # 2. Near-duplicate detection via blocked character 3-5 gram TF-IDF cosine similarity
    eligible = [i for i, toks in enumerate(token_sets) if len(toks) >= min_words]
    if len(eligible) > 1:
        vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=1)
        mat = vec.fit_transform([norms[i] for i in eligible])
        block_size = 500
        for start in range(0, len(eligible), block_size):
            end = min(start + block_size, len(eligible))
            sims = (mat[start:end] @ mat.T).toarray()
            for local_i in range(end - start):
                row_idx = eligible[start + local_i]
                # Only inspect indices > start + local_i to avoid double work
                cand_cols = np.where(sims[local_i, start + local_i + 1 :] >= 0.78)[0]
                for offset in cand_cols:
                    col_pos = start + local_i + 1 + int(offset)
                    col_idx = eligible[col_pos]
                    cos_sim = float(sims[local_i, col_pos])
                    jacc = token_jaccard(token_sets[row_idx], token_sets[col_idx])
                    if cos_sim >= char_threshold and jacc >= 0.55:
                        uf.union(row_idx, col_idx)
                        pair_reasons[col_idx].add(f"near_duplicate(cos={cos_sim:.2f})")
                    elif jacc >= jaccard_threshold and cos_sim >= 0.78:
                        uf.union(row_idx, col_idx)
                        pair_reasons[col_idx].add(f"token_jaccard_duplicate(j={jacc:.2f})")
                    elif abs(len(norms[row_idx]) - len(norms[col_idx])) <= 4 and cos_sim >= 0.80:
                        seq_ratio = difflib.SequenceMatcher(
                            None, norms[row_idx], norms[col_idx]
                        ).ratio()
                        if seq_ratio >= 0.88:
                            uf.union(row_idx, col_idx)
                            pair_reasons[col_idx].add(f"minor_spelling_clone(seq={seq_ratio:.2f})")

    # Build clusters and pick 1 canonical representative per cluster (prefer Validated)
    clusters: dict[int, list[int]] = defaultdict(list)
    for idx in range(n):
        clusters[uf.find(idx)].append(idx)

    dup_flags = [False] * n
    dup_reasons = [""] * n
    cluster_ids = [""] * n
    cluster_records: list[dict[str, Any]] = []

    status_priority = {"Validated": 0, "Pending": 1, "Rejected": 2}
    cid_num = 1
    for members in clusters.values():
        if len(members) <= 1:
            continue
        ordered = sorted(
            members,
            key=lambda i: (
                status_priority.get(str(work.loc[i, "validation_status"]), 3),
                i,
            ),
        )
        cid = f"DUP-{cid_num:05d}"
        cid_num += 1
        canonical = ordered[0]
        cluster_ids[canonical] = cid
        cluster_records.append(
            {
                "cluster_id": cid,
                "request_id": work.loc[canonical, "request_id"],
                "category": work.loc[canonical, "category"],
                "validation_status": work.loc[canonical, "validation_status"],
                "is_canonical": True,
                "duplicate_type": "canonical_representative",
                "request_text": work.loc[canonical, "request_text"],
            }
        )
        for dup_i in ordered[1:]:
            dup_flags[dup_i] = True
            reason_str = ",".join(sorted(pair_reasons.get(dup_i, {"near_duplicate_cluster"})))
            dup_reasons[dup_i] = reason_str
            cluster_ids[dup_i] = cid
            cluster_records.append(
                {
                    "cluster_id": cid,
                    "request_id": work.loc[dup_i, "request_id"],
                    "category": work.loc[dup_i, "category"],
                    "validation_status": work.loc[dup_i, "validation_status"],
                    "is_canonical": False,
                    "duplicate_type": reason_str,
                    "request_text": work.loc[dup_i, "request_text"],
                }
            )

    # 3. Template-skeleton repetition cap across remaining non-duplicate validated rows
    skeleton_groups: dict[tuple[str, str], list[int]] = defaultdict(list)
    for idx in range(n):
        if not dup_flags[idx] and work.loc[idx, "validation_status"] != "Rejected":
            # Only enforce skeleton cap on skeletons with at least 4 tokens and at least 1 slot placeholder
            skel = skeletons[idx]
            if len(skel.split()) >= 4 and "<" in skel:
                skeleton_groups[(str(work.loc[idx, "category"]), skel)].append(idx)

    for (cat, skel), indices in skeleton_groups.items():
        if len(indices) > max_skeleton_group:
            cid = f"TPL-{cid_num:05d}"
            cid_num += 1
            for rank, idx in enumerate(indices):
                if rank >= max_skeleton_group:
                    dup_flags[idx] = True
                    dup_reasons[idx] = f"excessive_template_repetition(count={len(indices)})"
                    cluster_ids[idx] = cid
                    cluster_records.append(
                        {
                            "cluster_id": cid,
                            "request_id": work.loc[idx, "request_id"],
                            "category": cat,
                            "validation_status": work.loc[idx, "validation_status"],
                            "is_canonical": False,
                            "duplicate_type": dup_reasons[idx],
                            "request_text": work.loc[idx, "request_text"],
                        }
                    )

    work["duplicate_flag"] = dup_flags
    work["duplicate_reason"] = dup_reasons
    work["duplicate_cluster_id"] = cluster_ids
    work["skeleton"] = skeletons

    return work, pd.DataFrame(cluster_records)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Detect exact, near, and template duplicates; export cleaned dataset."
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("config/dataset_config.yaml"),
    )
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    cfg = load_config(args.config)
    merged_csv = Path(cfg["paths"]["validation_merged_csv"])
    cleaned_csv = Path(cfg["paths"]["cleaned_csv"])
    dup_log_csv = Path(cfg["paths"]["duplicate_clusters_csv"])
    pending_csv = Path(cfg["paths"]["pending_review_csv"])
    log_path = Path(cfg["paths"]["pipeline_log_jsonl"])

    ensure_safe_to_overwrite(
        cleaned_csv,
        bool(cfg["safety"]["allow_overwrite_approved"]),
        args.force,
    )

    df = pd.read_csv(merged_csv, dtype=str, keep_default_na=False)
    dd_cfg = cfg["duplicate_detection"]
    checked_df, clusters_df = detect_duplicates(
        df,
        char_threshold=float(dd_cfg["near_duplicate_char_ngram_threshold"]),
        jaccard_threshold=float(dd_cfg["near_duplicate_token_jaccard_threshold"]),
        max_skeleton_group=int(dd_cfg["template_skeleton_max_group_size"]),
        min_words=int(dd_cfg["min_words_for_similarity"]),
    )

    write_csv_strict(checked_df, merged_csv)
    if len(clusters_df) > 0:
        write_csv_strict(clusters_df, dup_log_csv)
    else:
        write_csv_strict(
            pd.DataFrame(
                columns=[
                    "cluster_id",
                    "request_id",
                    "category",
                    "validation_status",
                    "is_canonical",
                    "duplicate_type",
                    "request_text",
                ]
            ),
            dup_log_csv,
        )

    # Sync duplicate_flag into pending_review.csv if pending records were duplicates
    if pending_csv.exists():
        pending_df = pd.read_csv(pending_csv, dtype=str, keep_default_na=False)
        dup_lookup = dict(
            zip(checked_df["request_id"], checked_df["duplicate_flag"].astype(str))
        )
        if len(pending_df) > 0:
            pending_df["duplicate_flag"] = pending_df["request_id"].map(
                lambda x: dup_lookup.get(x, "False")
            )
            write_csv_strict(pending_df, pending_csv)

    cleaned_df = checked_df[
        (checked_df["validation_status"] == "Validated")
        & (~checked_df["duplicate_flag"].astype(bool))
        & (checked_df["category"].isin(VALID_CATEGORIES))
    ].copy()

    write_csv_strict(cleaned_df, cleaned_csv, columns=SCHEMA_COLUMNS)

    total_dups = int(checked_df["duplicate_flag"].astype(bool).sum())
    by_cat_dups = (
        checked_df[checked_df["duplicate_flag"].astype(bool)]["category"]
        .value_counts()
        .to_dict()
    )
    cleaned_counts = cleaned_df["category"].value_counts().to_dict()

    append_pipeline_log(
        log_path,
        "detect_duplicates",
        {
            "total_records_checked": int(len(checked_df)),
            "duplicates_flagged": total_dups,
            "duplicates_by_category": by_cat_dups,
            "cleaned_valid_unique_count": int(len(cleaned_df)),
            "cleaned_counts": cleaned_counts,
        },
    )

    print(f"Checked {len(checked_df)} records; flagged {total_dups} duplicates -> {dup_log_csv}")
    print(f"Exported {len(cleaned_df)} validated, deduplicated records -> {cleaned_csv}")
    for cat in VALID_CATEGORIES:
        print(f"  {cat:15s}: cleaned={cleaned_counts.get(cat, 0):4d} | dups={by_cat_dups.get(cat, 0):3d}")


if __name__ == "__main__":
    main()

