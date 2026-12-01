# Workforce Recommendation Engine – Design Reference

> **Purpose**: This document preserves the reusable algorithmic concepts and architectural patterns explored earlier, reframed specifically for **Intelligent Hyperlocal Workforce Allocation and Service Recommendation**, without retaining unrelated public benchmark code or datasets in the active repository.

---

## 1. Domain Workflows to Support

The future Workforce Recommendation Engine will serve three hyperlocal matching workflows:
1. **Customer → Service Provider** (skilled trade matching: Electrician, Plumber, Carpenter, Cleaning, Painter, AC Technician)
2. **Customer → Helper** (manual assistance, shifting, loading, event setup)
3. **Service Provider → Helper** (trade professionals hiring nearby helpers for multi-person jobs)

---

## 2. Reusable Algorithmic Concepts

### 2.1 Hard Candidate Pre-Filtering (Before Scoring)
Unlike generic item catalogs, hyperlocal workforce allocation requires strict operational feasibility filtering before any ranking:
- **Category / Role Alignment**: Match the service category predicted by **Model 1** (and target worker role: Service Provider vs Helper).
- **Real-Time Availability & Capacity**: Exclude unavailable workers or workers whose active job count meets/exceeds their workload limit.
- **Geospatial Radius**: Filter candidates within acceptable Haversine / `2dsphere` distance from the job location.

### 2.2 Content-Based Skill & Profile Matching
- Represent each job's required skills (grounded in `datasets/metadata/esco_terminology.json` and `category_definitions.json`) and each worker's verified skill set as L2-normalized multi-hot or weighted skill vectors.
- Compute cosine similarity between the job requirement vector and candidate worker skill vectors:
  $$s_{\text{skill}}(j, w) = \frac{\mathbf{v}_j \cdot \mathbf{v}_w}{\|\mathbf{v}_j\|_2 \, \|\mathbf{v}_w\|_2}$$
- Naturally handles **cold-start workers** (newly onboarded workers with zero completed jobs) using explicit skills and trade metadata.

### 2.3 Sparse Collaborative Filtering (Post-Launch Interaction Signal)
- Once real job completion and customer/provider feedback logs accumulate, construct a **sparse observed-only interaction matrix** (`scipy.sparse.csr_matrix` — never zero-filling unobserved pairs).
- Apply per-requester mean-centering on observed ratings and **confidence shrinkage** $\frac{n_{\text{support}}}{n_{\text{support}} + \beta}$ so sparse neighbor signals do not overfit.
- **Important Adaptation Note**: In hyperlocal services, **Item-Based / Category-Context Collaborative Signals** and repeat-hire affinity are generally more informative than dense User-User overlap because individual customers book specific trades infrequently.

### 2.4 Bayesian-Damped Prior / Cold-Start Fallback (Not Primary Ranker)
- A Bayesian-damped quality prior:
  $$s_{\text{prior}}(w) = \frac{c_w}{c_w + m} \bar{r}_w + \frac{m}{c_w + m} \mu_{\text{global}}$$
  should **only** act as a stabilizing prior or cold-start fallback for new requesters—**never** as the primary ranker (to avoid popularity bias and give new reliable workers fair exposure).

### 2.5 Hybrid Score Calibration & Context-Aware Re-Ranking
- Normalize heterogeneous scoring components (e.g., skill similarity, historical affinity, suitability probability) across the **supported candidate subset** onto `[0, 1]` before weighted blending.
- Ensure zero-history cold-start workers receive a fair damped prior rather than an inflated `1.0` normalized score.
- Combine preference/skill score with operational workforce context features:
  - Geographical distance decay
  - Live availability & current workload balance
  - Experience, verified rating, job completion rate, and response time

### 2.6 Grounded Recommendation Explanations
- Every recommended worker must return transparent reasons derived strictly from observed signals (never fabricated templates), e.g.:
  - Matched ESCO/trade skills (`"Skills: MCB repair, Inverter wiring"`)
  - Proximity (`"1.6 km away"`)
  - Reliability & track record (`"97% completion rate across 38 jobs, avg response 6 min"`)
  - Cold-start transparency (`"New verified Electrician matching requested skills"`)

### 2.7 Ranking Evaluation Metrics
When offline workforce evaluation logs become available, evaluate Top-$K$ worker rankings using:
- **Precision@K**, **Recall@K**, **NDCG@K** (ranking quality with `log2(rank + 1)` discount)
- **Catalog / Worker Coverage** (ensuring recommendations distribute fairly across qualified workers rather than concentrating on a few popular profiles)
- **Operational Fairness & Latency Metrics** (workload balance, acceptance rate, response latency)
