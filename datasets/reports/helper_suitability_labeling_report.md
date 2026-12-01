# Helper Suitability Synthetic Labeling Report (Model 3)

> **Research Limitation**: This dataset uses synthetic rule-based labels generated from input features. Evaluation metrics reflect how well the model learns this synthetic policy and do **not** prove real-world workforce suitability performance.

## 1. Target Definition
- **Binary Target (`suitability_label`)**: `1` = Suitable for immediate task assignment; `0` = Unsuitable.
- **Concept Distinction**:
  - *Eligibility*: Satisfying hard task gates (availability, minimum skill compatibility, travel distance, workload capacity, cancellation risk).
  - *Predicted Suitability*: Model-estimated probability/label from pre-task features.
  - *Selection & Completion*: Downstream customer choice and post-task outcomes (excluded from pre-task features and never conflated with suitability).

## 2. Labeling Rules & Rationale
1. **Immediate Availability (`availability == 1`)**: Unavailable helpers cannot accept immediate hyperlocal tasks.
2. **Minimum Skill Compatibility (`skill_match >= 0.45`)**: Prevents assigning helpers who lack core or adjacent task skills.
3. **Distance Constraint (`distance_km <= 20.0`)**: Hyperlocal tasks require practical travel distance.
4. **Workload Capacity (`current_workload <= 10`)**: Overloaded helpers risk delays or non-fulfillment.
5. **Cancellation Risk (`cancellation_rate <= 0.45`)**: High historical cancellations indicate unreliability.
6. **Composite Operational Readiness (`score >= 0.5`)**: Weighted blend of skill match (0.35), distance proximity (0.20), reliability (0.15), rating (0.10, with 0.65 neutral prior for new helpers with 0 completed jobs), low cancellation (0.10), response speed (0.05), and experience (0.05), minus overload penalty above 5 active jobs.

## 3. Label Distribution
- **Total Records**: 5,000
- **Suitable (`1`)**: 2,083 (41.66%)
- **Unsuitable (`0`)**: 2,917 (58.34%)
- **Label Provenance**: `synthetic_rule_policy_v1`

## 4. Limitations & Potential Rule Bias
- Because labels are derived deterministically from input features, tree-based models can achieve artificially high accuracy by recovering the rule boundaries.
- Fixed thresholds (e.g., `distance_km <= 20.0`) may not reflect city-specific density or task-specific travel tolerance.
- Real-world deployment requires replacing synthetic labels with consent-based historical assignment and completion outcomes.
