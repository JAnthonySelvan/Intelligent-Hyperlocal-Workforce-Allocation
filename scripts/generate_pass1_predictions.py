"""Independent Blind Pass 1 Semantic Labeler.

Evaluates ONLY ``request_text`` (blind to generator-proposed ``category``)
against ``datasets/metadata/category_definitions.json`` and
``datasets/metadata/esco_terminology.json`` using TF-IDF similarity over
word and character n-grams, and writes ``datasets/review/pass1_predictions.jsonl``.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from pipeline_utils import VALID_CATEGORIES, load_config, normalize_text

OUT_OF_SCOPE_PATTERNS = [
    r"\b(dentist|doctor|hospital|medicine|pharmacy|surgery|blood test|clinic)\b",
    r"\b(lawyer|legal|attorney|court|notary|tax filing|gst|audit|ca\b)\b",
    r"\b(tutor|tuition|homework|coaching|exam|syllabus|piano class|guitar class)\b",
    r"\b(biryani|pizza|food delivery|groceries|cake order|catering)\b",
    r"\b(website|web app|mobile app|python|java|coding|software bug|seo|logo design)\b",
    r"\b(flight ticket|train ticket|hotel booking|cab booking|visa|passport)\b",
    r"\b(haircut|salon|facial|manicure|pedicure|makeup|bridal)\b",
    r"\b(car engine|car brake|bike puncture|tyre|clutch plate|auto mechanic)\b",
]


def build_category_reference_docs(
    cat_defs_path: Path,
    esco_path: Path,
) -> dict[str, str]:
    """Build one rich reference document per category from metadata & ESCO."""
    with cat_defs_path.open("r", encoding="utf-8") as fh:
        cat_defs = json.load(fh)
    with esco_path.open("r", encoding="utf-8") as fh:
        esco = json.load(fh)

    docs: dict[str, list[str]] = {c: [] for c in VALID_CATEGORIES}

    for entry in cat_defs.get("categories", []):
        cat = entry["category_name"]
        if cat not in docs:
            continue
        # Weight common keywords and examples strongly by repeating them
        docs[cat].append(entry.get("description", ""))
        docs[cat].extend(entry.get("included_services", []))
        kw = " ".join(entry.get("common_keywords", []))
        docs[cat].extend([kw] * 3)
        docs[cat].extend(entry.get("example_customer_requests", []) * 2)
        docs[cat].extend(entry.get("boundary_rules", []))

    esco_cats = esco.get("categories", {})
    for cat in VALID_CATEGORIES:
        cat_esco = esco_cats.get(cat, {})
        for occ in cat_esco.get("occupations", []):
            docs[cat].append(occ.get("preferredLabel", ""))
            docs[cat].extend(occ.get("altLabels", [])[:8])
            docs[cat].append(occ.get("description", ""))

    return {cat: normalize_text(" ".join(parts)) for cat, parts in docs.items()}


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate blind Pass 1 predictions.")
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("config/dataset_config.yaml"),
    )
    args = parser.parse_args()

    cfg = load_config(args.config)
    raw_csv = Path(cfg["paths"]["raw_generated_csv"])
    cat_defs_path = Path(cfg["paths"]["category_definitions"])
    esco_path = Path(cfg["paths"]["esco_terminology"])
    out_jsonl = Path(cfg["paths"]["pass1_labels_jsonl"])
    out_jsonl.parent.mkdir(parents=True, exist_ok=True)

    # Read ONLY request_id and request_text to enforce blind evaluation
    raw_df = pd.read_csv(
        raw_csv,
        usecols=["request_id", "request_text"],
        dtype=str,
        keep_default_na=False,
    )

    ref_docs = build_category_reference_docs(cat_defs_path, esco_path)
    cats = list(VALID_CATEGORIES)
    ref_texts = [ref_docs[c] for c in cats]
    req_texts = [normalize_text(t) for t in raw_df["request_text"].tolist()]

    word_vec = TfidfVectorizer(
        ngram_range=(1, 2),
        min_df=1,
        sublinear_tf=True,
        stop_words="english",
    )
    char_vec = TfidfVectorizer(
        analyzer="char_wb",
        ngram_range=(3, 5),
        min_df=2,
        sublinear_tf=True,
    )

    # Fit on reference docs + unlabeled request texts
    all_corpus = ref_texts + req_texts
    W_all = word_vec.fit_transform(all_corpus)
    C_all = char_vec.fit_transform(all_corpus)

    W_ref, W_req = W_all[: len(cats)], W_all[len(cats) :]
    C_ref, C_req = C_all[: len(cats)], C_all[len(cats) :]

    sim_word = cosine_similarity(W_req, W_ref)
    sim_char = cosine_similarity(C_req, C_ref)
    sim = 0.70 * sim_word + 0.30 * sim_char

    oos_regexes = [re.compile(p) for p in OUT_OF_SCOPE_PATTERNS]

    records: list[dict[str, Any]] = []
    for idx, (rid, norm_text) in enumerate(zip(raw_df["request_id"], req_texts)):
        scores = sim[idx]
        order = np.argsort(-scores)
        top_idx, sec_idx = int(order[0]), int(order[1])
        top_cat = cats[top_idx]
        top_score = float(scores[top_idx])
        sec_score = float(scores[sec_idx])

        oos_flag = any(rx.search(norm_text) for rx in oos_regexes)
        rel_margin = (top_score - sec_score) / max(top_score, 1e-6)
        amb_flag = bool(top_score < 0.035 or rel_margin < 0.08)
        multi_flag = bool(sec_score >= 0.11 and (sec_score / max(top_score, 1e-6)) >= 0.88)

        records.append(
            {
                "request_id": rid,
                "category": "Out-of-Scope" if oos_flag else top_cat,
                "ambiguity_flag": amb_flag,
                "multi_service_flag": multi_flag,
                "out_of_scope_flag": oos_flag,
                "reason": (
                    f"top={top_cat}({top_score:.3f}), second={cats[sec_idx]}({sec_score:.3f})"
                ),
            }
        )

    with out_jsonl.open("w", encoding="utf-8") as fh:
        for rec in records:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    print(f"Generated {len(records)} blind Pass 1 predictions -> {out_jsonl}")


if __name__ == "__main__":
    main()

