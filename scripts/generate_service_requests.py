"""Stage 1: Data Generation Agent Orchestrator & Batch Ingestion.

Reads category definitions, ESCO reference terminology, and raw batch files
produced by the Data Generation Agent (or an optional live OpenAI-compatible
LLM endpoint), validates schema/PII constraints, assigns deterministic request
IDs, logs batch-level generation statistics, and exports
``datasets/raw/service_requests_generated.csv``.

Also supports exporting shuffled blind slices (stripping proposed labels) for
the independent Pass 1 Labeling Agent.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import urllib.request
from pathlib import Path
from typing import Any

import pandas as pd

from pipeline_utils import (
    SCHEMA_COLUMNS,
    VALID_CATEGORIES,
    append_pipeline_log,
    contains_pii,
    ensure_safe_to_overwrite,
    load_category_definitions,
    load_config,
    write_csv_strict,
)


def build_generation_prompt(
    category_def: dict[str, Any],
    esco_cat: dict[str, Any],
    batch_size: int,
    style_focus: str,
) -> str:
    """Build a structured prompt grounded in category boundaries and ESCO terms."""
    skills = [s["skillLabel"] for s in esco_cat.get("essential_skills", [])[:15]]
    occs = [o["preferredLabel"] for o in esco_cat.get("occupations", [])]
    return (
        f"Generate {batch_size} realistic, unique customer service requests for "
        f"category '{category_def['category_name']}'.\n"
        f"Style focus: {style_focus}\n"
        f"Included services: {'; '.join(category_def['included_services'])}\n"
        f"Excluded services: {'; '.join(category_def['excluded_services'])}\n"
        f"ESCO reference occupations: {', '.join(occs)}\n"
        f"ESCO reference domain skills (terminology only, do NOT copy verbatim): "
        f"{', '.join(skills)}\n"
        f"Return JSON lines with keys: request_text, proposed_category, language "
        f"(English|Tanglish), complexity (Simple|Medium|Complex), intent_type "
        f"(Repair|Installation|Maintenance|Assistance), style_tag, is_ambiguous_probe."
    )


def maybe_generate_live_batch(
    prompt: str,
    model_name: str,
    api_base: str,
    api_key: str,
) -> list[dict[str, Any]]:
    """Optional live OpenAI-compatible endpoint call when explicitly requested."""
    payload = {
        "model": model_name,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are a Dataset Generation Agent creating diverse, "
                    "non-repetitive customer home-service requests. Never include PII."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.9,
    }
    req = urllib.request.Request(
        f"{api_base.rstrip('/')}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    content = body["choices"][0]["message"]["content"]
    records: list[dict[str, Any]] = []
    for line in content.splitlines():
        line = line.strip()
        if line.startswith("{") and line.endswith("}"):
            records.append(json.loads(line))
    return records


def ingest_batches(
    batches_dir: Path,
    cfg: dict[str, Any],
) -> tuple[pd.DataFrame, list[dict[str, Any]], list[dict[str, Any]]]:
    """Load, schema-check, and PII-check all JSONL batches in deterministic order."""
    batch_files = sorted(batches_dir.glob("*.jsonl"))
    if not batch_files:
        raise FileNotFoundError(
            f"No batch JSONL files found in {batches_dir}. "
            "Run the Data Generation Agent or pass --mode live-llm."
        )

    allowed_lang = set(cfg["schema"]["allowed_languages"])
    allowed_comp = set(cfg["schema"]["allowed_complexities"])
    allowed_intent = set(cfg["schema"]["allowed_intent_types"])
    pii_patterns = cfg["safety"]["pii_patterns"]

    valid_rows: list[dict[str, Any]] = []
    rejected_rows: list[dict[str, Any]] = []
    batch_summaries: list[dict[str, Any]] = []

    seq = 1
    for bf in batch_files:
        accepted = 0
        rejected = 0
        with bf.open("r", encoding="utf-8") as fh:
            for line_no, raw_line in enumerate(fh, start=1):
                line = raw_line.strip()
                if not line:
                    continue
                try:
                    item = json.loads(line)
                except json.JSONDecodeError as exc:
                    rejected += 1
                    rejected_rows.append(
                        {
                            "batch_file": bf.name,
                            "line_no": line_no,
                            "request_text": line[:120],
                            "proposed_category": "",
                            "rejection_reason": f"malformed_json: {exc}",
                        }
                    )
                    continue

                text = str(item.get("request_text", "")).strip()
                cat = str(item.get("proposed_category") or item.get("category") or "").strip()
                lang = str(item.get("language", "English")).strip()
                comp = str(item.get("complexity", "Medium")).strip()
                intent = str(item.get("intent_type", "Repair")).strip()
                style_tag = str(item.get("style_tag", "standard")).strip()
                probe_flag = bool(item.get("is_ambiguous_probe", False))

                reason = None
                if len(text) < 5:
                    reason = "text_too_short"
                elif contains_pii(text, pii_patterns):
                    reason = "pii_detected"
                elif cat not in VALID_CATEGORIES and cat not in ("Out-of-Scope", "Multi-Service"):
                    reason = f"invalid_category:{cat}"
                elif lang not in allowed_lang:
                    reason = f"invalid_language:{lang}"
                elif comp not in allowed_comp:
                    reason = f"invalid_complexity:{comp}"
                elif intent not in allowed_intent:
                    reason = f"invalid_intent_type:{intent}"

                if reason is not None:
                    rejected += 1
                    rejected_rows.append(
                        {
                            "batch_file": bf.name,
                            "line_no": line_no,
                            "request_text": text,
                            "proposed_category": cat,
                            "rejection_reason": reason,
                        }
                    )
                    continue

                req_id = f"SR-{seq:06d}"
                seq += 1
                accepted += 1
                valid_rows.append(
                    {
                        "request_id": req_id,
                        "request_text": text,
                        "category": cat,
                        "language": lang,
                        "complexity": comp,
                        "intent_type": intent,
                        "generation_source": "AI-generated",
                        "labeling_source": "AI-assisted",
                        "validation_status": "Pending",
                        "ambiguity_flag": bool(probe_flag),
                        "duplicate_flag": False,
                        "batch_id": bf.stem,
                        "style_tag": style_tag,
                    }
                )

        batch_summaries.append(
            {
                "batch_file": bf.name,
                "accepted": accepted,
                "rejected": rejected,
            }
        )

    return pd.DataFrame(valid_rows), rejected_rows, batch_summaries


def export_blind_slices(
    raw_df: pd.DataFrame,
    out_dir: Path,
    slice_size: int,
    seed: int,
) -> int:
    """Write shuffled blind request slices (ID + text only) for Pass 1 labeling."""
    out_dir.mkdir(parents=True, exist_ok=True)
    for existing in out_dir.glob("blind_slice_*.jsonl"):
        existing.unlink()

    records = raw_df[["request_id", "request_text", "language"]].to_dict(orient="records")
    rng = random.Random(seed)
    rng.shuffle(records)

    num_slices = 0
    for idx in range(0, len(records), slice_size):
        num_slices += 1
        chunk = records[idx : idx + slice_size]
        slice_path = out_dir / f"blind_slice_{num_slices:02d}.jsonl"
        with slice_path.open("w", encoding="utf-8") as fh:
            for rec in chunk:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return num_slices


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Ingest or generate raw customer service request batches."
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("config/dataset_config.yaml"),
    )
    parser.add_argument(
        "--mode",
        choices=["ingest", "live-llm"],
        default="ingest",
        help="ingest existing agent batches or call an OpenAI-compatible endpoint.",
    )
    parser.add_argument(
        "--export-blind-slices",
        action="store_true",
        help="Also export shuffled blind slices for Pass 1 independent labeling.",
    )
    parser.add_argument(
        "--blind-slice-size",
        type=int,
        default=500,
    )
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    cfg = load_config(args.config)
    seed = int(cfg["project"]["random_seed"])
    batches_dir = Path(cfg["paths"]["raw_batches_dir"])
    raw_csv = Path(cfg["paths"]["raw_generated_csv"])
    rejected_csv = Path(cfg["paths"]["rejected_log_csv"])
    log_path = Path(cfg["paths"]["pipeline_log_jsonl"])

    ensure_safe_to_overwrite(
        raw_csv,
        bool(cfg["safety"]["allow_overwrite_approved"]),
        args.force,
    )

    if args.mode == "live-llm":
        api_key = os.environ.get("OPENAI_API_KEY", "")
        api_base = os.environ.get("LLM_BASE_URL", "https://api.openai.com/v1")
        model_name = os.environ.get("LLM_MODEL", "gpt-4o-mini")
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY is required when using --mode live-llm.")
        cat_defs = load_category_definitions(Path(cfg["paths"]["category_definitions"]))
        esco = json.loads(Path(cfg["paths"]["esco_terminology"]).read_text(encoding="utf-8"))
        batches_dir.mkdir(parents=True, exist_ok=True)
        for cat_def in cat_defs["categories"]:
            cat_name = cat_def["category_name"]
            prompt = build_generation_prompt(
                cat_def,
                esco["categories"].get(cat_name, {}),
                int(cfg["targets"]["batch_size"]),
                "mixed residential & urgent natural language",
            )
            generated = maybe_generate_live_batch(prompt, model_name, api_base, api_key)
            slug = cat_name.lower().replace(" ", "_")
            out_batch = batches_dir / f"{slug}_live_01.jsonl"
            with out_batch.open("w", encoding="utf-8") as fh:
                for rec in generated:
                    fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    raw_df, rejected_rows, batch_summaries = ingest_batches(batches_dir, cfg)

    # Save strict schema CSV to datasets/raw/service_requests_generated.csv
    write_csv_strict(raw_df, raw_csv, columns=SCHEMA_COLUMNS)
    # Save batch provenance sidecar for audit & reporting
    provenance_path = raw_csv.with_suffix(".provenance.csv")
    write_csv_strict(
        raw_df[["request_id", "category", "batch_id", "style_tag", "ambiguity_flag"]],
        provenance_path,
    )

    if rejected_rows:
        write_csv_strict(pd.DataFrame(rejected_rows), rejected_csv)
    else:
        write_csv_strict(
            pd.DataFrame(
                columns=[
                    "batch_file",
                    "line_no",
                    "request_text",
                    "proposed_category",
                    "rejection_reason",
                ]
            ),
            rejected_csv,
        )

    blind_slices_created = 0
    if args.export_blind_slices:
        blind_dir = Path(cfg["paths"]["pass1_labels_dir"]).parent / "pass1_inputs"
        blind_slices_created = export_blind_slices(
            raw_df, blind_dir, args.blind_slice_size, seed
        )

    cat_counts = raw_df["category"].value_counts().to_dict()
    append_pipeline_log(
        log_path,
        "generate_service_requests",
        {
            "mode": args.mode,
            "total_ingested": int(len(raw_df)),
            "schema_pii_rejected": int(len(rejected_rows)),
            "batches_processed": len(batch_summaries),
            "category_counts": cat_counts,
            "blind_slices_created": blind_slices_created,
        },
    )

    print(f"Generated/ingested {len(raw_df)} records -> {raw_csv}")
    print(f"Schema/PII rejected records: {len(rejected_rows)} -> {rejected_csv}")
    for cat in VALID_CATEGORIES:
        print(f"  {cat:15s}: {cat_counts.get(cat, 0)}")
    if blind_slices_created:
        print(f"Exported {blind_slices_created} shuffled blind slices for Pass 1 validation.")


if __name__ == "__main__":
    main()

