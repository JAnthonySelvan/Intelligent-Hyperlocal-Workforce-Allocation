"""Extract domain terminology from the ESCO v1.2.1 English CSV dataset.

This module reads the European Skills, Competences, Qualifications and
Occupations (ESCO v1.2.1) dataset located under ``datasets/model 1/`` and
produces structured occupation, ISCO group, skill group, and essential/optional
skill terminology per service category.

ESCO records are preserved solely as taxonomy and vocabulary reference metadata
and are never converted directly into customer service requests.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

import yaml

csv.field_size_limit(10**7)

# Curated ESCO v1.2.1 occupation codes mapped to the 7 hyperlocal service categories.
CATEGORY_OCCUPATION_CODES: dict[str, list[str]] = {
    "Electrician": [
        "7411.1",      # electrician
        "7411.1.1",    # building electrician
        "7411.1.1.1",  # domestic electrician
        "7411.1.3",    # event electrician
        "7412.6",      # household appliances repair technician
        "7413.1.1",    # cable jointer
    ],
    "Plumber": [
        "7126.8",      # plumber
        "7126.1",      # bathroom fitter
        "7126.2",      # drain technician
        "7126.7",      # pipeline maintenance worker
        "7126.9",      # septic tank servicer
        "7126.14",     # water network operative
    ],
    "Carpenter": [
        "7115.1",      # carpenter
        "7115.2",      # door installer
        "7115.4",      # kitchen unit installer
        "7115.5",      # staircase installer
        "7115.6",      # window installer
        "7522.2",      # cabinet maker
        "7522.5",      # furniture finisher
        "7522.6",      # furniture restorer
    ],
    "Cleaning": [
        "9111.1",      # domestic cleaner
        "9112.2",      # building cleaner
        "9112.3",      # furniture cleaner
        "9112.4",      # room attendant
        "9112.5",      # toilet attendant
        "5151.2",      # housekeeping supervisor
    ],
    "Helper": [
        "9333.4",      # mover
        "9333.3",      # materials handler
        "9333.8",      # warehouse worker
        "9622.1",      # handyperson
        "9313.1",      # building construction worker
    ],
    "Painter": [
        "7131.1",      # construction painter
        "7131.3",      # paperhanger
        "7132.1",      # lacquer spray gun operator
        "7132.2",      # surface treatment operator
    ],
    "AC Technician": [
        "7127.1",      # heating and ventilation service installer
        "3115.1.17",   # refrigeration air condition and heat pump technician
        "3115.1.5",    # heating, ventilation, air conditioning and refrigeration engineering technician
        "2144.1.8",    # heating, ventilation, air conditioning engineer
    ],
}

CATEGORY_SKILL_GROUP_CODES: dict[str, list[str]] = {
    "Electrician": ["S8.8", "S8.8.1", "S8.8.2", "S6.5.3", "S2.8.1"],
    "Plumber": ["S7.2.2"],
    "Carpenter": ["S7.1.2", "S7.1.7", "S6.7.0", "S6.7.4"],
    "Cleaning": ["S6.11", "S6.11.0", "S6.11.1", "S6.11.2", "S6.11.3"],
    "Helper": ["S6.2", "S6.2.0", "S6.2.1", "S6.2.2", "S6.2.3", "S6.2.4"],
    "Painter": ["S7.3", "S7.3.0", "S7.3.1", "S7.3.2", "S7.3.3", "S7.3.4"],
    "AC Technician": ["S7.2.1", "S7.2.3"],
}


def load_csv_rows(path: Path) -> list[dict[str, str]]:
    """Read a UTF-8 CSV file into a list of dictionary rows."""
    with path.open("r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def extract_esco_terminology(esco_dir: Path) -> dict[str, Any]:
    """Build structured ESCO reference terminology for all 7 service categories."""
    occ_rows = load_csv_rows(esco_dir / "occupations_en.csv")
    skill_rows = load_csv_rows(esco_dir / "skills_en.csv")
    sg_rows = load_csv_rows(esco_dir / "skillGroups_en.csv")
    isco_rows = load_csv_rows(esco_dir / "ISCOGroups_en.csv")
    rel_rows = load_csv_rows(esco_dir / "occupationSkillRelations_en.csv")
    dict_rows = load_csv_rows(esco_dir / "dictionary_en.csv")

    code_to_occ = {r["code"]: r for r in occ_rows}
    uri_to_skill = {r["conceptUri"]: r for r in skill_rows}
    code_to_sg = {r["code"]: r for r in sg_rows}
    code_to_isco = {r["code"]: r for r in isco_rows}

    uri_to_cat: dict[str, str] = {}
    categories_out: dict[str, Any] = {}

    for category, occ_codes in CATEGORY_OCCUPATION_CODES.items():
        occupations_info = []
        isco_groups = {}
        for code in occ_codes:
            occ = code_to_occ.get(code)
            if not occ:
                continue
            uri_to_cat[occ["conceptUri"]] = category
            alt_labels = [
                lbl.strip()
                for lbl in (occ.get("altLabels") or "").split("\n")
                if lbl.strip()
            ]
            occupations_info.append(
                {
                    "code": occ["code"],
                    "iscoGroup": occ["iscoGroup"],
                    "preferredLabel": occ["preferredLabel"],
                    "altLabels": alt_labels,
                    "description": occ["description"],
                    "conceptUri": occ["conceptUri"],
                }
            )
            isco_code = occ["iscoGroup"]
            if isco_code in code_to_isco and isco_code not in isco_groups:
                isco_groups[isco_code] = {
                    "code": isco_code,
                    "preferredLabel": code_to_isco[isco_code]["preferredLabel"],
                    "description": code_to_isco[isco_code]["description"],
                }

        skill_groups_info = []
        for sg_code in CATEGORY_SKILL_GROUP_CODES.get(category, []):
            sg = code_to_sg.get(sg_code)
            if sg:
                skill_groups_info.append(
                    {
                        "code": sg["code"],
                        "preferredLabel": sg["preferredLabel"],
                        "description": sg["description"],
                        "conceptUri": sg["conceptUri"],
                    }
                )

        categories_out[category] = {
            "occupations": occupations_info,
            "isco_groups": list(isco_groups.values()),
            "skill_groups": skill_groups_info,
            "essential_skills": [],
            "optional_skills": [],
        }

    seen_skills: dict[tuple[str, str, str], bool] = {}
    for rel in rel_rows:
        occ_uri = rel["occupationUri"]
        category = uri_to_cat.get(occ_uri)
        if not category:
            continue
        rel_type = rel["relationType"]
        skill_uri = rel["skillUri"]
        key = (category, rel_type, skill_uri)
        if key in seen_skills:
            continue
        seen_skills[key] = True
        skill_meta = uri_to_skill.get(skill_uri, {})
        alt_labels = [
            lbl.strip()
            for lbl in (skill_meta.get("altLabels") or "").split("\n")
            if lbl.strip()
        ][:8]
        entry = {
            "skillLabel": rel["skillLabel"],
            "skillType": rel["skillType"],
            "altLabels": alt_labels,
            "description": skill_meta.get("description", ""),
            "skillUri": skill_uri,
            "sourceOccupation": rel["occupationLabel"],
        }
        if rel_type == "essential":
            categories_out[category]["essential_skills"].append(entry)
        elif rel_type == "optional":
            categories_out[category]["optional_skills"].append(entry)

    return {
        "source_metadata": {
            "taxonomy": "ESCO Classification Dataset v1.2.1 (English CSV)",
            "esco_dir": str(esco_dir.as_posix()),
            "total_occupations_in_esco": len(occ_rows),
            "total_skills_in_esco": len(skill_rows),
            "total_occupation_skill_relations": len(rel_rows),
            "dictionary_columns_documented": len(dict_rows),
            "usage_boundary": (
                "Reference vocabulary and occupation/skill taxonomy only. "
                "ESCO occupation descriptions are never converted into synthetic "
                "customer service requests."
            ),
        },
        "categories": categories_out,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Extract ESCO v1.2.1 domain terminology per service category."
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("config/dataset_config.yaml"),
        help="Path to dataset_config.yaml",
    )
    args = parser.parse_args()

    cfg = yaml.safe_load(args.config.read_text(encoding="utf-8"))
    esco_dir = Path(cfg["paths"]["esco_dir"])
    out_path = Path(cfg["paths"]["esco_terminology"])
    out_path.parent.mkdir(parents=True, exist_ok=True)

    payload = extract_esco_terminology(esco_dir)
    out_path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print(f"Saved ESCO terminology reference to {out_path}")
    for cat, data in payload["categories"].items():
        print(
            f"  {cat:15s} | occupations={len(data['occupations']):2d} | "
            f"essential_skills={len(data['essential_skills']):3d} | "
            f"optional_skills={len(data['optional_skills']):3d}"
        )


if __name__ == "__main__":
    main()

