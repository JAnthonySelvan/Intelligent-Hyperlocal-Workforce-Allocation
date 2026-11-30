# MovieLens 100K Dataset Inspection Report (Model 2 Demonstration)

> **Scope Note**: MovieLens 100K contains movie ratings and movie genre metadata. It is used strictly as a methodological demonstration for Model 2 (Hybrid Recommendation System) and does not represent real-world hyperlocal workforce interactions.

## 1. Source, Attribution & Licensing
- **Source**: GroupLens Research, University of Minnesota (`datasets/external/movielens/ml-100k/`).
- **Citation**: F. Maxwell Harper and Joseph A. Konstan. 2015. *The MovieLens Datasets: History and Context*. ACM TiiS 5, 4, Article 19. DOI: `10.1145/2827872`.
- **License**: Non-commercial research use only; original dataset is not redistributed in generated deliverables.

## 2. Core Dataset Statistics
- **Total Ratings (`u.data`)**: 100,000
- **Unique Users**: 943 (all in `u.user`)
- **Unique Movies**: 1,682 (all in `u.item`)
- **Genres (`u.genre`)**: 19 multi-hot labels
- **Matrix Sparsity**: 93.70%
- **Rating Range**: 1 to 5 (mean = 3.5299, std = 1.1257)
- **Duplicate `(user_id, item_id)` Pairs**: 0
- **Timestamp Range (UTC)**: `1997-09-20T03:05:10+00:00` to `1998-04-22T23:10:38+00:00`

## 3. Missing Values & Data Quality
- `u.data` nulls: 0
- `u.item` missing `release_date`: 1
- `u.item` missing `imdb_url`: 3
- `u.item` missing `video_release_date`: 1682 (all rows empty in ml-100k)
- `u.user` nulls: 0

## 4. Rating Distribution
| Rating | Count | Percentage |
|---:|---:|---:|
| 1 | 6,110 | 6.11% |
| 2 | 11,370 | 11.37% |
| 3 | 27,145 | 27.15% |
| 4 | 34,174 | 34.17% |
| 5 | 21,201 | 21.20% |

## 5. Interaction Distributions
- **Ratings per User**: min=20, median=65.0, mean=106.04, max=737
- **Ratings per Movie**: min=1, median=27.0, mean=59.45, max=583

## 6. Genre Distribution
| Genre | Movies |
|---|---:|
| Drama | 725 |
| Comedy | 505 |
| Action | 251 |
| Thriller | 251 |
| Romance | 247 |
| Adventure | 135 |
| Children's | 122 |
| Crime | 109 |
| Sci-Fi | 101 |
| Horror | 92 |
| War | 71 |
| Mystery | 61 |
| Musical | 56 |
| Documentary | 50 |
| Animation | 42 |
| Western | 27 |
| Film-Noir | 24 |
| Fantasy | 22 |
| unknown | 2 |

## 7. Official 5-Fold Splits (`u1`–`u5`)
| Fold | Train Ratings | Test Ratings | Train Users | Test Users |
|---|---:|---:|---:|---:|
| u1 | 80,000 | 20,000 | 943 | 459 |
| u2 | 80,000 | 20,000 | 943 | 653 |
| u3 | 80,000 | 20,000 | 943 | 869 |
| u4 | 80,000 | 20,000 | 943 | 923 |
| u5 | 80,000 | 20,000 | 943 | 927 |

## 8. Limitations
- Explicit 1–5 integer ratings only; no implicit views or negative feedback reasons.
- Historical 1997–1998 movie catalog; every user has at least 20 ratings (cold-start users are absent in `u.data` and must be simulated/handled explicitly).
- Movie genres are coarse multi-hot tags and do not capture plot, cast, or worker-specific constraints (distance, availability, skill proficiency).

## 9. Generated Charts
- `ml-service/reports/charts/rating_distribution.png`
- `ml-service/reports/charts/genre_distribution.png`
- `ml-service/reports/charts/user_interaction_distribution.png`
- `ml-service/reports/charts/movie_interaction_distribution.png`
