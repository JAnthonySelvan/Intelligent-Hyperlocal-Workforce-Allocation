# Model 2: Hybrid Recommendation System — Evaluation Report

> **Methodological Scope**: This evaluation uses **MovieLens 100K** (GroupLens Research) strictly as a methodological demonstration of Content-Based Filtering, Collaborative Filtering, and Hybrid Score Combination. MovieLens ratings do **not** represent real-world hyperlocal workforce interactions or worker suitability.

---

## 1. Dataset Details
- **Dataset**: MovieLens 100K (`datasets/external/movielens/ml-100k/`).
- **Scale**: 100,000 ratings (1–5) from 943 users across 1,682 movies and 19 multi-hot genre indicators.
- **Sparsity**: 93.70% (every user has >= 20 ratings).
- **Citation**: F. Maxwell Harper and Joseph A. Konstan. 2015. *The MovieLens Datasets: History and Context*. ACM TiiS 5, 4, Article 19. DOI: `10.1145/2827872`.

## 2. Data Preprocessing
Implemented in `ml-service/src/preprocessing/recommendation_preprocessing.py` and exported to `datasets/processed/movielens/`:
- Verified 0 out-of-range ratings, 0 duplicate `(user_id, item_id)` pairs, and 100% referential integrity across `u.data`, `u.item`, `u.user`, and `u.genre`.
- Missing `release_date` (1 row) and `imdb_url` (3 rows) preserved cleanly as empty strings; `video_release_date` (1,682 empty rows) retained as empty string without affecting genre features.
- Converted 19 binary genre columns into a `(1682, 19)` `float32` feature matrix (`movie_genre_matrix.npy`).

## 3. Content-Based Methodology
Implemented in `ml-service/src/recommendation/content_based.py`:
- Each movie is represented as an L2-normalized 19-dimensional multi-hot genre vector.
- For each user, a preference profile is built from training movies rated `>= 4` (weighted by `rating - 3.0`), falling back to items `>= user_mean` if a user has no ratings `>= 4`.
- Candidate unseen items are scored via cosine similarity between the user profile and item vectors, naturally supporting cold-start movies that have genre metadata.

## 4. Collaborative Filtering Methodology
Implemented in `ml-service/src/recommendation/collaborative_filtering.py`:
- Constructs a sparse `csr_matrix` of observed ratings only (missing ratings are **never** filled with 0).
- Computes per-user mean-centered ratings $r'_{u,i} = r_{u,i} - \mu_u$ on observed entries.
- Compares **User-Based CF** vs **Item-Based CF** (`k_neighbors = 30`, shrinkage $\beta = 3.0$).

## 5. Hybrid Recommendation Methodology
Implemented in `ml-service/src/recommendation/hybrid_recommender.py`:
- Applies per-user min-max calibration over unseen candidate items to bring Content-Based cosine scores and Collaborative Filtering predicted ratings onto `[0, 1]`.
- Computes:
  $$\text{Hybrid Score}(u, i) = \alpha \cdot \hat{s}_{\text{CB}}(u, i) + (1 - \alpha) \cdot \hat{s}_{\text{CF}}(u, i)$$
- Cold-start items (0 CF interactions) fall back to $\hat{s}_{\text{CB}}(u, i)$; cold-start users (0 training interactions) fall back to Popularity or explicit genre preferences.

## 6. Hyperparameter Selection (Internal Validation Split Only)
Tuned strictly on an internal 85%/15% per-user validation split carved out of `u1.base` (test folds `u1.test`–`u5.test` untouched):
- **CF Mode Selection**: `User-Based CF` (`NDCG@10 = 0.0990`, `Precision@10 = 0.0621`) outperformed `Item-Based CF` (`NDCG@10 = 0.0731`, `Precision@10 = 0.0496`) on internal validation, so `user_based` was selected.
- **Alpha Sweep (`[0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8]`)**:
  - `alpha = 0.2`: Val `NDCG@10 = 0.0662`, `P@10 = 0.0447`, `R@10 = 0.0702`
  - `alpha = 0.3`: Val `NDCG@10 = 0.0578`
  - `alpha = 0.4`: Val `NDCG@10 = 0.0499`
  - `alpha = 0.5`: Val `NDCG@10 = 0.0436`
  - `alpha = 0.6`: Val `NDCG@10 = 0.0400`
  - **Selected `alpha = 0.2`**.

## 7. Evaluation Methodology & Metrics
Evaluated across all 5 official MovieLens folds (`u1`–`u5`), excluding already-rated training items. Relevance threshold: test `rating >= 4`. Users with zero relevant test items in a fold are excluded from Precision/Recall/NDCG averaging (mean `evaluated_users = 743.4` per fold; `avg_recommendation_list_length = 10.0`; `total_recommendations_generated = 7,434.0` per fold).

## 8–11. Actual 5-Fold Baseline Comparison Results

| Model | Precision@5 | Recall@5 | NDCG@5 | Precision@10 | Recall@10 | NDCG@10 (± std) | Coverage |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Popularity** | 0.1844 | 0.0641 | 0.2074 | 0.1543 | 0.1049 | 0.1928 (± 0.0299) | 0.0332 |
| **Content-Based** | 0.0251 | 0.0104 | 0.0282 | 0.0226 | 0.0170 | 0.0275 (± 0.0064) | 0.4880 |
| **User-Based CF** | 0.1588 | 0.0641 | 0.1798 | 0.1330 | 0.1010 | 0.1698 (± 0.0253) | 0.2891 |
| **Item-Based CF** | 0.1270 | 0.0524 | 0.1387 | 0.1134 | 0.0892 | 0.1381 (± 0.0219) | 0.5001 |
| **Hybrid (α=0.2)** | 0.1050 | 0.0435 | 0.1142 | 0.0920 | 0.0724 | 0.1128 (± 0.0162) | 0.3102 |

### Key Observations
- **Accuracy vs. Coverage Trade-off**: `Popularity` achieves the highest `NDCG@10` (`0.1928`) because MovieLens 100K has a strong popularity skew, but it only recommends **3.32%** of the catalog. `User-Based CF` achieves strong ranking accuracy (`NDCG@10 = 0.1698`) with **28.91%** catalog coverage (~8.7x higher diversity).
- **Honest Hybrid Assessment**: In this MovieLens demonstration, `Hybrid (alpha=0.2)` achieves higher catalog coverage (**31.02%**) and lower cross-fold variance (`std = 0.0162`) than `User-Based CF`, and enables cold-start item/user support, but scores lower on `NDCG@10` (`0.1128` vs `0.1698`) because MovieLens's 19 coarse binary genre flags are a weak standalone quality signal (`Content-Based NDCG@10 = 0.0275`).

## 12. Cold-Start Analysis
- **New User (0 interactions)**: Verified in unit and API integration tests (`user_id = 999999`). Without explicit genres, the system falls back to `PopularityRecommender` and labels the reason as `"Popular recommendation (cold-start fallback: no rating history)"`. With `preferred_genres`, it blends explicit genre matching (0.7) with popularity (0.3).
- **New Item (0 interactions)**: Collaborative Filtering returns 0 support; `HybridRecommender` routes scoring to `ContentBasedRecommender` using item metadata.

## 13–14. Limitations & Error Analysis
- **Coarse Content Features**: 19 binary genres cannot distinguish critically acclaimed dramas from unpopular ones, which explains Content-Based's low `Precision@10` (`0.0226`) and why blending 20% content weight pulls down User-Based CF accuracy on warm users.
- **Popularity Bias in Offline Top-K**: Held-out MovieLens test sets naturally contain more popular movies, favoring popularity-heavy methods in offline Precision/NDCG.

## 15. Future Hyperlocal Workforce Adaptation
To adapt this architecture to the **Intelligent Hyperlocal Workforce Allocation** domain (without training on MovieLens labels):

| MovieLens Concept | Hyperlocal Workforce Equivalent |
|---|---|
| User | Customer (or Service Provider seeking a Helper) |
| Movie | Service Provider / Helper |
| Rating | Post-job Feedback / Completion Signal |
| Genre Vector | Multi-hot / Weighted Worker Skills & Service Categories |
| Interaction History | Booking, Selection & Job Completion History |

### Domain-Specific Feature & Re-Ranking Pipeline
1. **Candidate Filtering**: Filter workers by required service category (from **Model 1**), active availability, and service radius.
2. **Content + Collaborative Scoring**: Match customer/job skill requirements against worker skill profiles + historical booking/feedback patterns across all three workflows:
   - **Customer → Service Provider**
   - **Customer → Helper**
   - **Service Provider → Helper**
3. **Context-Aware Re-Ranking**: Combine model score with real-time operational features: **Distance**, **Availability**, **Experience**, **Rating**, **Reliability**, **Response Time**, **Current Workload**, and **Completion History**.

## 16. Generated Charts
- `ml-service/reports/charts/baseline_comparison.png`
- `ml-service/reports/charts/hybrid_parameter_comparison.png`
- `ml-service/reports/charts/precision_at_k_comparison.png`
- `ml-service/reports/charts/recall_at_k_comparison.png`
- `ml-service/reports/charts/ndcg_at_k_comparison.png`
