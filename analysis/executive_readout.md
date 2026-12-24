# Tomato Ads (Boost) Incrementality & Diagnostics ? Executive Readout

## Page 1: Verdict, Incrementality & Data Quality
- **Decision:** Hold broad Boost budget scaling until staggered city-level DiD (using actual rollout dates, not a single 2026-W28 cutoff) and a geo-holdout confirm statistically significant lift.
- **Headline KPIs:** Net delivered GMV **₹44.02 Cr** (`440231221`), Boost spend **₹77.74 L**, viewable CTR **3.52%**, top-10 restaurant spend share **5.0%**.
- **Naive ROAS vs. DiD:** Sales reports **3.79x** naive ROAS vs. city-clustered DiD lift of **-0.09%** (95% CI: [-5.21, 5.3], p = 0.9728) across Bengaluru, Chennai, Hyderabad, Pune.
- **Data Audit:** Caught **1,200** duplicate `order_id` rows in `orders.csv`; deduplicated in both `api/main.py` and `app/streamlit_app.py`.

<div style="page-break-before: always;"></div>

## Page 2: Kolkata 2026-W35 Incident & Action Plan
- **Root Cause:** `android 7.4.0` payment-failure spike (**617** deduplicated failed orders; ~45% failure rate), while iOS and web stayed steady.
- **Impact:** ~**597** lost orders and ~**₹3.37L** GMV impact before recovery in `2026-W36`.
- **Actions:** Enforce `order_id` uniqueness at ingestion, add release-gated payment-failure alerts by `app_version`, pair Boost with AOV/margin guardrails, and keep `POST /api/ask` read-only with ambiguity prompts on ROAS and conversion rate.
