"""Stage 2: Independent Two-Pass Label Validation Agent.

Combines:
  - Pass 1: Independent semantic LLM Labeler predictions from blind shuffled
    slices (``datasets/review/pass1_batches/*.jsonl``), which evaluate ONLY
    ``request_text`` against ``category_definitions.json`` without access to the
    generator's proposed category.
  - Pass 2: Deterministic Rule, Category-Boundary, ESCO-Vocabulary &
    Tanglish/English Lexicon Validator implemented in Python.

Arbitration policy:
  - Out-of-scope or PII/malformed rows -> ``validation_status = "Rejected"``
  - Any ambiguity, multi-service request, or inter-pass disagreement ->
    ``validation_status = "Pending"`` and routed to ``pending_review.csv``
    (never silently broken by an arbitrary tie-breaker).
  - Unambiguous single-intent agreement -> ``validation_status = "Validated"``
    with ``labeling_source = "AI-assisted"`` (never marked Human-reviewed).
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

import pandas as pd

from pipeline_utils import (
    SCHEMA_COLUMNS,
    VALID_CATEGORIES,
    append_pipeline_log,
    contains_pii,
    ensure_safe_to_overwrite,
    load_config,
    normalize_text,
    write_csv_strict,
)

# Category boundary lexicons covering English + Indian English + Tanglish terms.
# Weighted tuples: (regex_pattern, weight)
PASS2_LEXICON: dict[str, list[tuple[str, float]]] = {
    "Electrician": [
        (r"\b(ceiling fan|exhaust fan|pedestal fan|table fan|wall fan|fan)\b", 2.2),
        (r"\b(switchboard|switch board|switches|switch|socket|plug point|plug|regulator|dimmer)\b", 2.4),
        (r"\b(tube ?light|led light|bulb|chandelier|spotlight|lamp|light fitting|flicker\w*)\b", 2.4),
        (r"\b(wiring|rewiring|wire|wires|short circuit|short-circuit|spark\w*|earthing|shock)\b", 2.8),
        (r"\b(mcb|rccb|fuse|distribution board|db box|main board|tripping|trip)\b", 2.5),
        (r"\b(inverter|ups|stabilizer|doorbell|bell|geyser switch|power point|16a|20a|voltage)\b", 2.2),
        (r"\b(electrician|electrical|current|katt|karant|minsaaram|switchu|fannu|lightu)\b", 2.2),
    ],
    "Plumber": [
        (r"\b(pipe|pipes|pipeline|cpvc|pvc|leak\w*|seepage|water leak|burst pipe)\b", 2.3),
        (r"\b(tap|taps|faucet|health faucet|jet spray|shower ?head|shower|angle valve|valve)\b", 2.6),
        (r"\b(sink|washbasin|wash basin|basin|flush tank|cistern|commode|toilet seat|urinal)\b", 2.5),
        (r"\b(drain|drainage|clog\w*|block\w*|choked|sewer\w*|floor trap|manhole|gutter)\b", 2.4),
        (r"\b(overhead tank|water tank|float valve|water pump|motor pipe|sump|plumb\w*)\b", 2.3),
        (r"\b(tanni|thanni|kuzhai|pipeu|tappu|bathroom pipe|kitchen pipe|adaippu|olugudhu)\b", 2.4),
    ],
    "Carpenter": [
        (r"\b(carpenter|woodwork|wooden|wood|plywood|teak|timber|carpentry)\b", 2.8),
        (r"\b(hinge|hinges|latch|aldrop|tower bolt|door lock|lock|door stopper|handle)\b", 2.6),
        (r"\b(cupboard|wardrobe|cabinet|almirah|drawer|sliding channel|runner|modular kitchen)\b", 2.5),
        (r"\b(bed frame|cot|dining table|study table|chair leg|sofa leg|shelf|shelves|rack)\b", 2.2),
        (r"\b(assemble|assembly|dismantle|door plan\w*|jammed door|window frame|curtain rod)\b", 2.3),
        (r"\b(maram|kadhavu|jannal|locker|handleu|cupboardu|katil|mesai|narkali)\b", 2.4),
    ],
    "Cleaning": [
        (r"\b(clean\w*|deep clean\w*|sanitize|sanitization|disinfect\w*|housekeeping)\b", 2.7),
        (r"\b(scrub\w*|mop\w*|sweep\w*|vacuum\w*|shampoo\w*|descal\w*|degreas\w*)\b", 2.6),
        (r"\b(stain\w*|grease|oil stain|cobweb\w*|dust\w*|mold|mildew|grime|dirt\w*)\b", 2.1),
        (r"\b(bathroom clean\w*|toilet clean\w*|kitchen clean\w*|sofa clean\w*|carpet|mattress)\b", 2.8),
        (r"\b(move-in|move-out|post[- ]renovation|glass clean\w*|balcony wash\w*|tank wash\w*)\b", 2.4),
        (r"\b(suthama|sutham|kazhuv\w*|thodaik\w*|kuppai|thoochu|karai|azhukku)\b", 2.5),
    ],
    "Helper": [
        (r"\b(helper|helpers|labour\w*|labor\w*|manpower|extra hands|manual help)\b", 2.8),
        (r"\b(shift\w*|relocat\w*|movers|move my|carry\w*|lift\w*|heavy items|heavy boxes)\b", 2.4),
        (r"\b(load\w*|unload\w*|truck|tempo|lorry|carton\w*|boxes|luggage|packing)\b", 2.6),
        (r"\b(event setup|arrange chairs|arranging chairs|tables and chairs|tent|function|stage)\b", 2.7),
        (r"\b(two people|three people|2 people|3 people|4 people|boys for shifting|stock stack\w*)\b", 2.6),
        (r"\b(aalu|aalunga|thookk\w*|maatha|saaman|petti|vandi|erakk\w*|eth\w*)\b", 2.4),
    ],
    "Painter": [
        (r"\b(paint\w*|repaint\w*|whitewash\w*|primer|putty|wall putty|distemper|emulsion)\b", 2.9),
        (r"\b(enamel|varnish|polish\w*|lacquer|texture wall|accent wall|touch[- ]?up|coat|coats)\b", 2.5),
        (r"\b(flaking|peeling paint|damp[- ]seal|crack fill\w*|scraping|roller|brush)\b", 2.4),
        (r"\b(interior wall|exterior wall|ceiling paint|iron grill paint|gate paint|colour|color)\b", 2.5),
        (r"\b(paintu|vannam|suvar|sevuru|varnishu|polish pan\w*|colour adikk\w*)\b", 2.5),
    ],
    "AC Technician": [
        (r"\b(split ac|window ac|cassette ac|central ac|ductable ac|air condition\w*|ac unit|ac)\b", 2.9),
        (r"\b(gas fill\w*|gas refill\w*|gas top[- ]?up|refrigerant|r32|r410a|r22|coolant)\b", 2.8),
        (r"\b(compressor|condenser|evaporator|copper pipe|pcb|thermostat|blower|ac coil)\b", 2.7),
        (r"\b(not cooling|low cooling|warm air|ac servicing|jet wash|ac service|ac install\w*|ac uninstall\w*)\b", 2.8),
        (r"\b(ac water|ac dripping|ac leaking|indoor unit|outdoor unit|inverter ac)\b", 2.7),
        (r"\b(ac work|ac repair|cooling illa|gas podanum|ac service pannanum|kulirchi)\b", 2.7),
    ],
}

OUT_OF_SCOPE_PATTERNS: list[str] = [
    r"\b(car engine|bike repair|scooter|motorcycle|puncture|tyre|car wash|auto mechanic)\b",
    r"\b(laptop|macbook|iphone|android phone|mobile screen|software install|printer|wifi router|broadband)\b",
    r"\b(pizza|grocery delivery|cook|chef|babysitter|nanny|tutor|tuition|tax filing|lawyer|doctor|dentist)\b",
    r"\b(salon|haircut|massage|facial|tailor|stitching|dry cleaning clothes)\b",
]

AMBIGUOUS_VAGUE_PATTERNS: list[str] = [
    r"^(need|want|looking for)\s+(someone|a person|help|technician|worker)\s*(today|urgently|asap|home|at home)?[.!?]*$",
    r"\b(something is broken|some issue|not working properly|fix my room|fix the bathroom|general repair|some maintenance)\b",
]

CROSS_BOUNDARY_CONFLICT_PATTERNS: list[tuple[str, str]] = [
    (r"\b(ac|air conditioner)\b.*\b(mcb|trip|tripping|socket|power)\b", "Electrician vs AC Technician boundary"),
    (r"\b(mcb|trip|tripping|socket)\b.*\b(ac|air conditioner)\b", "Electrician vs AC Technician boundary"),
    (r"\b(damp|wet wall|seepage)\b.*\b(paint|bubble|bubbling|peeling)\b", "Plumber vs Painter boundary"),
    (r"\b(water dripping)\b.*\b(wall|near ac|ceiling)\b", "Plumber vs AC Technician boundary"),
    (r"\b(geyser|water heater)\b.*\b(not heating|not working)\b", "Electrician vs Plumber boundary"),
]

MULTI_SERVICE_CONNECTORS = re.compile(
    r"\b(and also|also need|along with|as well as|plus need|plus also|additionally|and then|ooda serthu|appuram)\b"
)


def classify_pass2(text: str, pii_patterns: list[str]) -> dict[str, Any]:
    """Deterministic independent validator using category boundaries and lexicons."""
    if not text or len(text.strip()) < 5:
        return {
            "pass2_category": "Out-of-Scope",
            "pass2_score": 0.0,
            "pass2_margin": 0.0,
            "pass2_ambiguous": False,
            "pass2_multi_service": False,
            "pass2_out_of_scope": True,
            "pass2_note": "empty_or_too_short",
        }

    if contains_pii(text, pii_patterns):
        return {
            "pass2_category": "Out-of-Scope",
            "pass2_score": 0.0,
            "pass2_margin": 0.0,
            "pass2_ambiguous": False,
            "pass2_multi_service": False,
            "pass2_out_of_scope": True,
            "pass2_note": "pii_detected",
        }

    lowered = text.lower()
    norm = normalize_text(text)

    # Check explicit out-of-scope domains when no home-service category has strong evidence
    oos_hit = any(re.search(pat, lowered) for pat in OUT_OF_SCOPE_PATTERNS)

    scores: dict[str, float] = {cat: 0.0 for cat in VALID_CATEGORIES}
    matched_hits: dict[str, list[str]] = {cat: [] for cat in VALID_CATEGORIES}

    for cat, rules in PASS2_LEXICON.items():
        for pat, weight in rules:
            matches = re.findall(pat, lowered)
            if matches:
                scores[cat] += weight * min(len(matches), 2)
                matched_hits[cat].append(str(matches[0]))

    # Domain disambiguation adjustments per category_definitions.json boundary rules
    if scores["AC Technician"] > 0:
        # "ac" + "water leaking/dripping" belongs to AC Technician unless bathroom/kitchen sink/tap mentioned
        if re.search(r"\b(dripping|leaking|water)\b", lowered) and not re.search(
            r"\b(bathroom|kitchen|sink|tap|toilet|flush|washbasin)\b", lowered
        ):
            scores["Plumber"] = max(0.0, scores["Plumber"] - 2.3)
        # AC blower / condenser fan belongs to AC Technician, not ceiling fan Electrician
        if re.search(r"\b(ac fan|outdoor unit fan|condenser fan|ac blower)\b", lowered):
            scores["Electrician"] = max(0.0, scores["Electrician"] - 2.2)

    # "install 16A socket / power point for AC" -> Electrician
    if re.search(r"\b(16a|20a|power point|power socket|wall socket|separate mcb)\b", lowered) and not re.search(
        r"\b(gas|cool|servicing|jet wash|mount|uninstall|compressor)\b", lowered
    ):
        scores["Electrician"] += 2.5
        scores["AC Technician"] = max(0.0, scores["AC Technician"] - 2.0)

    # "shift/move sofa/bed/wardrobe" without "repair/broken/hinge/assemble" -> Helper
    if re.search(r"\b(shift\w*|move|carry|load|unload)\b", lowered) and not re.search(
        r"\b(broken|repair|hinge|lock|assemble|assembly|dismantle|paint|varnish|clean|wash)\b",
        lowered,
    ):
        scores["Helper"] += 1.8
        scores["Carpenter"] = max(0.0, scores["Carpenter"] - 1.5)

    # "kitchen chimney / tiles / bathroom deep clean / scrubbing" -> Cleaning, not Plumber
    if re.search(r"\b(clean\w*|scrub\w*|wash\w*|stain|grease|sanitiz\w*|descal\w*)\b", lowered) and not re.search(
        r"\b(leak\w*|clog\w*|block\w*|flush|tap|pipe|valve|dripping)\b", lowered
    ):
        scores["Plumber"] = max(0.0, scores["Plumber"] - 1.8)

    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    top_cat, top_score = ranked[0]
    second_cat, second_score = ranked[1]
    margin = round(top_score - second_score, 3)

    if oos_hit and top_score < 2.5:
        return {
            "pass2_category": "Out-of-Scope",
            "pass2_score": round(top_score, 3),
            "pass2_margin": margin,
            "pass2_ambiguous": False,
            "pass2_multi_service": False,
            "pass2_out_of_scope": True,
            "pass2_note": "out_of_scope_domain",
        }

    # Check multi-service evidence: two categories both scoring >= 2.2 AND explicit multi-task connector
    # or >= 2.4 each without being an expected overlap pair phrase.
    strong_cats = [c for c, s in ranked if s >= 2.3]
    multi_service = False
    if len(strong_cats) >= 2 and (
        bool(MULTI_SERVICE_CONNECTORS.search(lowered))
        or (second_score >= 2.6 and margin <= 1.2)
    ):
        multi_service = True

    # Check ambiguous / vague or explicit boundary-conflict patterns
    vague_hit = any(re.search(pat, norm) for pat in AMBIGUOUS_VAGUE_PATTERNS)
    boundary_note = ""
    for pat, bnote in CROSS_BOUNDARY_CONFLICT_PATTERNS:
        if re.search(pat, lowered):
            # Only flag boundary conflict if both competing categories have non-zero signal or text lacks clear disambiguator
            if second_score >= 1.5 or top_score < 4.5:
                boundary_note = bnote
                break

    ambiguous = bool(vague_hit or boundary_note or (top_score > 0 and margin < 0.7 and second_score >= 1.8))

    if top_score < 1.5:
        pred = "Undetermined"
    else:
        pred = top_cat

    note_parts = []
    if boundary_note:
        note_parts.append(boundary_note)
    if multi_service:
        note_parts.append(f"multi_service_candidates:{'+'.join(strong_cats[:3])}")
    if vague_hit:
        note_parts.append("underspecified_request")
    if not note_parts:
        note_parts.append(f"hits={matched_hits.get(top_cat, [])[:3]}")

    return {
        "pass2_category": pred,
        "pass2_score": round(top_score, 3),
        "pass2_margin": margin,
        "pass2_ambiguous": ambiguous,
        "pass2_multi_service": multi_service,
        "pass2_out_of_scope": False,
        "pass2_note": "; ".join(note_parts),
    }


def load_pass1_predictions(pass1_dir: Path, pass1_jsonl: Path) -> dict[str, dict[str, Any]]:
    """Load Pass 1 independent LLM Labeler predictions from batch JSONLs."""
    preds: dict[str, dict[str, Any]] = {}
    files: list[Path] = []
    if pass1_dir.exists():
        files.extend(sorted(pass1_dir.glob("*.jsonl")))
    if pass1_jsonl.exists():
        files.append(pass1_jsonl)

    for fp in files:
        with fp.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                rec = json.loads(line)
                rid = str(rec["request_id"])
                preds[rid] = rec
    return preds


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run two-pass independent label validation and arbitration."
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("config/dataset_config.yaml"),
    )
    parser.add_argument(
        "--require-pass1",
        action="store_true",
        help="Fail if Pass 1 blind predictions do not cover all records.",
    )
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    cfg = load_config(args.config)
    raw_csv = Path(cfg["paths"]["raw_generated_csv"])
    provenance_csv = raw_csv.with_suffix(".provenance.csv")
    pass1_dir = Path(cfg["paths"]["pass1_labels_dir"])
    pass1_jsonl = Path(cfg["paths"]["pass1_labels_jsonl"])
    merged_csv = Path(cfg["paths"]["validation_merged_csv"])
    pending_csv = Path(cfg["paths"]["pending_review_csv"])
    rejected_csv = Path(cfg["paths"]["rejected_log_csv"])
    log_path = Path(cfg["paths"]["pipeline_log_jsonl"])
    pii_patterns = cfg["safety"]["pii_patterns"]

    ensure_safe_to_overwrite(
        pending_csv,
        bool(cfg["safety"]["allow_overwrite_approved"]),
        args.force,
    )

    raw_df = pd.read_csv(raw_csv, dtype=str, keep_default_na=False)
    prov_df = (
        pd.read_csv(provenance_csv, dtype=str, keep_default_na=False)
        if provenance_csv.exists()
        else pd.DataFrame({"request_id": raw_df["request_id"]})
    )
    prov_map = prov_df.set_index("request_id").to_dict(orient="index")

    pass1_map = load_pass1_predictions(pass1_dir, pass1_jsonl)
    if args.require_pass1 and len(pass1_map) < len(raw_df):
        missing = len(raw_df) - len(pass1_map)
        raise RuntimeError(
            f"Pass 1 blind labels missing for {missing} of {len(raw_df)} records."
        )

    evaluated_rows: list[dict[str, Any]] = []
    pending_rows: list[dict[str, Any]] = []
    rejected_rows: list[dict[str, Any]] = []

    for row in raw_df.to_dict(orient="records"):
        rid = row["request_id"]
        text = row["request_text"]
        gen_cat = row["category"]
        p1 = pass1_map.get(rid, {})
        p2 = classify_pass2(text, pii_patterns)
        prov = prov_map.get(rid, {})
        gen_probe_amb = str(prov.get("ambiguity_flag", row.get("ambiguity_flag", "False"))).lower() == "true"

        p1_cat = str(p1.get("category") or p1.get("pass1_category") or "").strip()
        p1_amb = bool(p1.get("ambiguity_flag", False))
        p1_multi = bool(p1.get("multi_service_flag", False))
        p1_oos = bool(p1.get("out_of_scope_flag", False))
        p1_note = str(p1.get("reason", "")).strip()

        has_p1 = bool(p1)
        reasons: list[str] = []

        if p1_oos or p2["pass2_out_of_scope"] or gen_cat == "Out-of-Scope":
            val_status = "Rejected"
            amb_flag = False
            if p1_oos:
                reasons.append(f"pass1_out_of_scope:{p1_note}")
            if p2["pass2_out_of_scope"]:
                reasons.append(f"pass2_out_of_scope:{p2['pass2_note']}")
            if gen_cat == "Out-of-Scope":
                reasons.append("generator_out_of_scope_probe")
            rejected_rows.append(
                {
                    "request_id": rid,
                    "request_text": text,
                    "proposed_category": gen_cat,
                    "pass1_label": p1_cat,
                    "pass2_label": p2["pass2_category"],
                    "rejection_reason": "; ".join(reasons),
                }
            )
        else:
            if p1_multi or p2["pass2_multi_service"] or gen_cat == "Multi-Service":
                reasons.append("multi_service_detected")
            if p1_amb or p2["pass2_ambiguous"] or gen_probe_amb:
                reasons.append("ambiguous_or_boundary_overlap")
            if has_p1 and p1_cat and p1_cat != gen_cat:
                reasons.append(f"pass1_vs_generator_disagreement({p1_cat} vs {gen_cat})")
            if not has_p1:
                reasons.append("missing_pass1_blind_label")
            if (
                p2["pass2_category"] in VALID_CATEGORIES
                and p2["pass2_score"] >= 2.5
                and p2["pass2_margin"] >= 1.2
            ):
                reference_cat = p1_cat if (has_p1 and p1_cat in VALID_CATEGORIES) else gen_cat
                if p2["pass2_category"] != reference_cat:
                    reasons.append(
                        f"pass2_rule_disagreement({p2['pass2_category']} vs {reference_cat})"
                    )

            amb_flag = bool(
                p1_amb
                or p1_multi
                or p2["pass2_ambiguous"]
                or p2["pass2_multi_service"]
                or gen_probe_amb
                or gen_cat == "Multi-Service"
            )

            if reasons:
                val_status = "Pending"
                pending_rows.append(
                    {
                        "request_id": rid,
                        "request_text": text,
                        "category": gen_cat,
                        "language": row["language"],
                        "complexity": row["complexity"],
                        "intent_type": row["intent_type"],
                        "generation_source": "AI-generated",
                        "labeling_source": "AI-assisted",
                        "validation_status": "Pending",
                        "ambiguity_flag": amb_flag,
                        "duplicate_flag": False,
                        "pass1_label": p1_cat or "MISSING",
                        "pass2_label": p2["pass2_category"],
                        "pass2_score": p2["pass2_score"],
                        "pass2_margin": p2["pass2_margin"],
                        "review_reason": " | ".join(reasons),
                        "human_reviewed_category": "",
                        "reviewer_decision": "",
                        "reviewer_notes": "",
                    }
                )
            else:
                val_status = "Validated"

        evaluated_rows.append(
            {
                "request_id": rid,
                "request_text": text,
                "category": gen_cat,
                "language": row["language"],
                "complexity": row["complexity"],
                "intent_type": row["intent_type"],
                "generation_source": "AI-generated",
                "labeling_source": "AI-assisted",
                "validation_status": val_status,
                "ambiguity_flag": amb_flag,
                "duplicate_flag": False,
                "pass1_label": p1_cat,
                "pass2_label": p2["pass2_category"],
                "pass2_score": p2["pass2_score"],
                "pass2_margin": p2["pass2_margin"],
                "validation_notes": "; ".join(reasons) if reasons else "pass1_pass2_consistent",
                "batch_id": prov.get("batch_id", ""),
                "style_tag": prov.get("style_tag", ""),
            }
        )

    eval_df = pd.DataFrame(evaluated_rows)
    write_csv_strict(eval_df, merged_csv)

    pending_cols = SCHEMA_COLUMNS + [
        "pass1_label",
        "pass2_label",
        "pass2_score",
        "pass2_margin",
        "review_reason",
        "human_reviewed_category",
        "reviewer_decision",
        "reviewer_notes",
    ]
    pending_df = (
        pd.DataFrame(pending_rows)[pending_cols]
        if pending_rows
        else pd.DataFrame(columns=pending_cols)
    )
    write_csv_strict(pending_df, pending_csv)

    # Append/save validation rejections alongside any ingestion rejections
    if rejected_rows:
        rej_val_path = rejected_csv.with_name("rejected_validation_records.csv")
        write_csv_strict(pd.DataFrame(rejected_rows), rej_val_path)

    status_counts = eval_df["validation_status"].value_counts().to_dict()
    append_pipeline_log(
        log_path,
        "validate_labels",
        {
            "total_evaluated": int(len(eval_df)),
            "pass1_coverage": int(len(pass1_map)),
            "status_counts": status_counts,
            "pending_review_count": int(len(pending_rows)),
            "rejected_count": int(len(rejected_rows)),
        },
    )

    print(f"Label validation complete across {len(eval_df)} records:")
    print(f"  Status counts: {status_counts}")
    print(f"  Pending review queue: {len(pending_rows)} -> {pending_csv}")


if __name__ == "__main__":
    main()

