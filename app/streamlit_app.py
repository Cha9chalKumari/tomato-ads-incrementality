import json
from pathlib import Path
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="Tomato Ads (Boost) — Incrementality & Diagnostics",
    layout="wide",
)

root = Path(__file__).resolve().parent.parent
orders_csv = root / "orders.csv"
summary_path = root / "analysis" / "answers_summary.json"

summary = json.loads(summary_path.read_text(encoding="utf-8")) if summary_path.exists() else {}
k = summary.get("kpis", {})
inc = summary.get("incrementality", {})
dq = summary.get("data_quality", {})
kol = summary.get("kolkata_w35_incident", {})

st.title("Tomato Ads (Boost) — Incrementality & Diagnostics")

if orders_csv.exists():
    import duckdb
    con = duckdb.connect()
    orders = con.execute("SELECT DISTINCT * FROM read_csv_auto(?)", [str(orders_csv)]).df()
    st.caption(f"Live mode: loaded {len(orders):,} deduplicated rows from orders.csv")
else:
    st.info("Cloud demo mode: raw CSVs are gitignored, so metrics and charts are served from analysis/answers_summary.json.")

# Sidebar controls
st.sidebar.header("Dashboard Filters")
selected_cities = st.sidebar.multiselect(
    "DiD Cohort Cities",
    options=inc.get("early_4_cities", ["Bengaluru", "Chennai", "Hyderabad", "Pune"]),
    default=inc.get("early_4_cities", ["Bengaluru", "Chennai", "Hyderabad", "Pune"]),
)
show_ci = st.sidebar.checkbox("Show 95% CI Error Bar on DiD Chart", value=True)
st.sidebar.markdown("---")
st.sidebar.markdown("**Decision Status:** Hold broad Boost scaling")
st.sidebar.markdown(f"**Cutoff Week:** `{inc.get('cutoff_week', '2026-W28')}`")

# Top KPI row
c1, c2, c3, c4 = st.columns(4)
c1.metric("Net Delivered GMV", f"₹{k.get('net_delivered_gmv_inr', 0)/1e7:.2f} Cr")
c2.metric("Boost Ad Spend", f"₹{k.get('boost_ad_spend_inr', 0)/1e5:.2f} L")
c3.metric("Viewable CTR", f"{k.get('viewable_ctr_pct', 0):.2f}%")
c4.metric(
    "Naive ROAS vs DiD Lift",
    f"{inc.get('sales_naive_roas', 0):.2f}x",
    f"{inc.get('did_approx_lift_pct', 0):.2f}% DiD",
)

tab_ads, tab_ops, tab_qa = st.tabs([
    "Ads Team View",
    "Restaurant & Ops View",
    "Read-Only AI Analyst",
])

with tab_ads:
    st.subheader("Incrementality: Naive ROAS vs. Causal DiD Lift")
    col_l, col_r = st.columns(2)

    with col_l:
        did_lift = float(inc.get("did_approx_lift_pct", -0.09))
        ci_raw = inc.get("did_95_ci_pct", [-5.21, 5.30])
        ci_low, ci_high = (float(ci_raw[0]), float(ci_raw[1])) if isinstance(ci_raw, list) and len(ci_raw) == 2 else (-5.21, 5.30)

        fig, ax = plt.subplots(figsize=(5.5, 3.2))
        ax.axhline(0, color="gray", linestyle="--", linewidth=1)
        if show_ci:
            yerr = [[did_lift - ci_low], [ci_high - did_lift]]
            ax.bar(["DiD Lift (%)"], [did_lift], color="#d9534f", yerr=yerr, capsize=8)
        else:
            ax.bar(["DiD Lift (%)"], [did_lift], color="#d9534f")
        ax.set_ylabel("Lift (%)")
        ax.set_title(f"City-Clustered DiD Lift (p = {inc.get('did_p_value', 0.9728)})")
        ax.set_ylim(min(ci_low - 1.5, -7), max(ci_high + 1.5, 7))
        st.pyplot(fig)
        plt.close(fig)

    with col_r:
        fig2, ax2 = plt.subplots(figsize=(5.5, 3.2))
        naive_roas = float(inc.get("sales_naive_roas", 3.79))
        top10 = float(k.get("top_10_restaurant_spend_share_pct", 5.0))
        ax2.bar(["Naive ROAS (x)", "Viewable CTR (%)", "Top-10 Share (%)"], [naive_roas, float(k.get("viewable_ctr_pct", 3.52)), top10], color=["#4e79a7", "#59a14f", "#f28e2b"])
        ax2.set_title("Reported Ad Performance Metrics")
        st.pyplot(fig2)
        plt.close(fig2)

    st.write(
        f"**Selected Cohort Cities ({len(selected_cities)}):** {', '.join(selected_cities) if selected_cities else 'None selected'}\n\n"
        f"**Verdict:** Naive last-click attribution reports **{inc.get('sales_naive_roas', 0):.2f}x** ROAS, "
        f"but city-clustered DiD lift is **{inc.get('did_approx_lift_pct', 0):.2f}%** "
        f"(95% CI: `{inc.get('did_95_ci_pct', 'N/A')}`, `p = {inc.get('did_p_value', 'N/A')}`). "
        f"Hold broad scaling until staggered rollout dates and a geo-holdout confirm positive lift."
    )

with tab_ops:
    st.subheader(f"Kolkata {kol.get('week', '2026-W35')} Incident Breakdown")
    ic1, ic2, ic3 = st.columns(3)
    ic1.metric("Culprit Release", kol.get("culprit_release", "android 7.4.0"))
    ic2.metric("Failed Orders (dedup)", f"{kol.get('payment_failed_dedup_orders', 0)}")
    ic3.metric("Est. Lost GMV", f"₹{kol.get('approx_lost_gmv_inr', 0)/1e5:.2f} L")

    st.write(
        f"- Payment failure rate jumped to approx. **{kol.get('approx_failure_rate_pct', 0):.0f}%** on `{kol.get('culprit_release', 'android 7.4.0')}` "
        f"(approx. **{kol.get('approx_lost_orders', 0)}** lost orders before recovery in `2026-W36`), while iOS and web stayed steady."
    )

    st.subheader("Data Quality & Recommended Guardrails")
    audit_df = pd.DataFrame([
        {"Check": "Duplicate order_id rows in orders.csv", "Status": "Caught & Deduplicated", "Value": f"{dq.get('duplicate_order_ids_orders_csv', 0):,} rows"},
        {"Check": "Ingestion uniqueness constraint", "Status": "Recommended", "Value": "Enforce primary key on order_id"},
        {"Check": "Android release payment-failure alert", "Status": "Recommended", "Value": "Gate rollouts by app_version"},
        {"Check": "Boost budget scaling", "Status": "Hold", "Value": "Run geo-holdout + AOV/margin guardrails"},
    ])
    st.dataframe(audit_df, use_container_width=True, hide_index=True)

with tab_qa:
    st.subheader("Read-Only Metric Q&A (Matches POST /api/ask Rules)")
    st.caption("Try asking about: GMV, spend, CTR, duplicates, DiD, Kolkata, ROAS, or conversion rate.")
    q = st.text_input("Ask a question about Tomato Ads (Boost):")
    if q:
        ql = q.lower()
        if any(w in ql for w in ["delete", "drop", "update", "insert", "alter"]):
            st.error("Refused: this analyst interface is strictly read-only and cannot modify data.")
        elif "roas" in ql and "naive" not in ql and "did" not in ql:
            st.warning("Ambiguous metric: do you mean **Sales Naive ROAS (3.79x)** or **Incremental DiD Lift (-0.09%)**?")
        elif "conversion" in ql or "cvr" in ql:
            st.warning("Ambiguous metric: please specify whether you want impression-to-order or click-to-order conversion rate.")
        elif "gmv" in ql:
            st.success(f"Net Delivered GMV is **₹{k.get('net_delivered_gmv_inr', 0)/1e7:.2f} Cr** (`{k.get('net_delivered_gmv_inr', 0):,.0f}`).")
        elif "spend" in ql:
            st.success(f"Boost Ad Spend is **₹{k.get('boost_ad_spend_inr', 0)/1e5:.2f} L**.")
        elif "ctr" in ql:
            st.success(f"Viewable CTR is **{k.get('viewable_ctr_pct', 0):.2f}%**.")
        elif "duplicate" in ql or "order_id" in ql:
            st.success(f"Caught **{dq.get('duplicate_order_ids_orders_csv', 0):,}** duplicate `order_id` rows in `orders.csv`.")
        elif "did" in ql or "lift" in ql:
            st.success(f"DiD lift is **{inc.get('did_approx_lift_pct', 0):.2f}%** (95% CI: `{inc.get('did_95_ci_pct', 'N/A')}`, `p = {inc.get('did_p_value', 'N/A')}`).")
        elif "kolkata" in ql or "w35" in ql or "android" in ql:
            st.success(f"Kolkata `2026-W35` outage on `{kol.get('culprit_release', 'android 7.4.0')}` caused **{kol.get('payment_failed_dedup_orders', 0)}** failed orders (~{kol.get('approx_failure_rate_pct', 0):.0f}% rate), ~**{kol.get('approx_lost_orders', 0)}** lost orders (~₹{kol.get('approx_lost_gmv_inr', 0)/1e5:.2f}L GMV).")
        else:
            st.info("Not routed in the cloud demo. Try asking about GMV, spend, CTR, duplicate orders, DiD lift, or the Kolkata incident.")
