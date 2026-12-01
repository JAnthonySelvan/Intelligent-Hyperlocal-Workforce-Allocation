# Service Price Error Analysis Report (Model 4)

- **Overall Mean Signed Error (Predicted - Actual)**: +4.05 INR

## Slice Error Breakdown (Test Set)
| Slice | Count | MAE (INR) | Mean Bias (INR) |
|---|---:|---:|---:|
| low_duration_le_2h | 258 | 80.76 | +8.69 |
| long_duration_gt_5h | 159 | 347.36 | +9.71 |
| single_worker | 454 | 119.06 | +6.91 |
| multi_worker | 374 | 222.62 | +0.59 |
| normal_urgency | 527 | 162.48 | +8.89 |
| urgent_or_emergency | 301 | 171.70 | -4.41 |
| low_demand | 234 | 147.99 | +34.97 |
| high_demand | 190 | 208.71 | -22.08 |

## Top 5 Largest Absolute Errors (Test Set)
| record_id   | workflow_type        | service_category      |   expected_duration_hours |   number_of_workers |   final_price |   predicted_price |   signed_error |
|:------------|:---------------------|:----------------------|--------------------------:|--------------------:|--------------:|------------------:|---------------:|
| SP03848     | provider_to_helper   | Loading and Unloading |                      8.4  |                   6 |      17379.4  |          14548    |       -2831.43 |
| SP03746     | customer_to_provider | Electrician           |                      8.21 |                   2 |      12427.1  |          10038.6  |       -2388.46 |
| SP03574     | customer_to_helper   | Event Setup           |                      8.8  |                   4 |      10549    |           8336.4  |       -2212.59 |
| SP02247     | customer_to_helper   | Event Setup           |                      9.13 |                   2 |       8697.88 |           7068.7  |       -1629.18 |
| SP00898     | provider_to_helper   | Loading and Unloading |                      7.69 |                   3 |       8098.33 |           9335.65 |        1237.32 |
