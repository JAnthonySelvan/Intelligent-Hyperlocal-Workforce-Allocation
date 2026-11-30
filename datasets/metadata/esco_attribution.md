# ESCO v1.2.1 Dataset Integration & Attribution

## Source Dataset Preserved
- **Archive**: `datasets/ESCO dataset - v1.2.1 - classification - en - csv.zip`
- **Extracted Directory**: `datasets/model 1/` (19 English CSV files, preserved unmodified)
- **Provider / Authority**: European Commission — European Skills, Competences, Qualifications and Occupations (ESCO) classification, v1.2.1.
- **Original Licensing & Attribution**: ESCO is published by the European Commission. All original ESCO files, URIs (`http://data.europa.eu/esco/...`), ISCO-2008 group notations, and taxonomy definitions remain intact in `datasets/model 1/` and in the original archive. Any downstream reuse must retain European Commission ESCO v1.2.1 attribution.

## Files Inspected & Utilized
1. `occupations_en.csv` (3,043 occupations) — Mapped occupation `preferredLabel`, `altLabels`, `iscoGroup`, `code`, `description`, and `conceptUri` to each of the 7 service categories.
2. `skills_en.csv` (13,960 skills) — Extracted `skillType`, `altLabels`, and `description` for technical domain vocabulary.
3. `occupationSkillRelations_en.csv` — Linked `essential` and `optional` skills to the mapped ESCO occupations for each service category.
4. `skillGroups_en.csv` (640 skill groups) — Used high-level skill hierarchies (`S8.8`, `S7.2.2`, `S7.1.2`, `S7.1.7`, `S6.11`, `S6.2`, `S7.3`, `S7.2.1`) to cross-verify category boundaries.
5. `ISCOGroups_en.csv` — Verified ISCO-08 occupational group alignment (`7411/7412/7413`, `7126`, `7115/7522`, `9111/9112/5151`, `9333/9622/9313`, `7131/7132`, `7127/3115`).
6. `dictionary_en.csv` — Verified SKOS/ESCO column semantics (`prefLabel`, `altLabel`, `hiddenLabel`, `relatedEssentialSkill`, `relatedOptionalSkill`).
7. `conceptSchemes_en.csv` — Verified ESCO concept scheme metadata and URIs.

## Strict Separation Policy
- **What ESCO supports**:
  - Domain vocabulary and synonym discovery (`altLabels` such as *domestic electrician*, *drain technician*, *handyperson*, *construction painter*, *refrigeration air condition and heat pump technician*).
  - Category boundary verification (`category_definitions.json`) and independent rule/lexicon validation (`validate_labels.py`).
  - Related skill identification (`datasets/metadata/esco_terminology.json`) for future workforce-skill matching (beyond Model 1).
- **What ESCO is NOT used for**:
  - ESCO occupation descriptions (e.g., *"Domestic electricians install and repair residential electrical systems..."*) are **never** rewritten or passed off as customer service requests.
  - All customer requests in `datasets/raw/` and `datasets/processed/` are clearly tagged as `generation_source = AI-generated` and kept strictly separate from ESCO taxonomy tables.

