import json
from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="Tomato Ads (Boost) — Interactive Diagnostics",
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
    st.info("Cloud demo mode: raw CSVs are gitignored, so interactive models run on analysis/answers_summary.json.")

# Sidebar controls
st.sidebar.header("Interactive Controls")
all_cities = inc.get("early_4_cities", ["Bengaluru", "Chennai", "Hyderabad", "Pune"])
selected_cities = st.sidebar.multiselect("DiD Cohort Cities", options=all_cities, default=all_cities)
show_ci = st.sidebar.checkbox("Show 95% CI Error Bar", value=True)
st.sidebar.markdown("---")
st.sidebar.subheader("What-If Spend Simulator")
spend_scale = st.sidebar.slider("Scale Boost Ad Spend (%)", min_value=50, max_value=200, value=100, step=10)
assumed_lift = st.sidebar.slider("Assumed Incremental Lift (%)", min_value=-5.0, max_value=10.0, value=float(inc.get("did_approx_lift_pct", -0.09)), step=0.25)

# Top KPI row
base_gmv = float(k.get("net_delivered_gmv_inr", 440231221))
base_spend = float(k.get("boost_ad_spend_inr", 7774000))
sim_spend = base_spend * (spend_scale / 100.0)
sim_inc_gmv = base_gmv * (assumed_lift / 100.0) * (spend_scale / 100.0)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Net Delivered GMV", f"₹{base_gmv/1e7:.2f} Cr")
c2.metric("Simulated Boost Spend", f"₹{sim_spend/1e5:.2f} L", f"{spend_scale - 100:+d}% vs base")
c3.metric("Viewable CTR", f"{k.get('viewable_ctr_pct', 3.52):.2f}%")
c4.metric(
    "Naive ROAS vs Assumed Lift",
    f"{inc.get('sales_naive_roas', 3.79):.2f}x",
    f"{assumed_lift:+.2f}% Lift",
)

tab_ads, tab_sim, tab_ops, tab_qa = st.tabs([
    "Ads Team View",
    "Budget & ROI Simulator",
    "Restaurant & Ops View",
    "Interactive AI Analyst",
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
            ax.bar(["Measured DiD", "Your Scenario"], [did_lift, assumed_lift], color=["#d9534f", "#4e79a7"], yerr=[yerr[0] + [0], yerr[1] + [0]], capsize=8)
        else:
            ax.bar(["Measured DiD", "Your Scenario"], [did_lift, assumed_lift], color=["#d9534f", "#4e79a7"])
        ax.set_ylabel("Lift (%)")
        ax.set_title(f"DiD Lift (p = {inc.get('did_p_value', 0.9728)}) vs What-If")
        ax.set_ylim(min(ci_low - 1.5, assumed_lift - 1.5, -7), max(ci_high + 1.5, assumed_lift + 1.5, 7))
        st.pyplot(fig)
        plt.close(fig)

    with col_r:
        fig2, ax2 = plt.subplots(figsize=(5.5, 3.2))
        ax2.bar(
            ["Naive ROAS (x)", "Viewable CTR (%)", "Top-10 Share (%)"],
            [float(inc.get("sales_naive_roas", 3.79)), float(k.get("viewable_ctr_pct", 3.52)), float(k.get("top_10_restaurant_spend_share_pct", 5.0))],
            color=["#4e79a7", "#59a14f", "#f28e2b"],
        )
        ax2.set_title("Reported Ad Performance Metrics")
        st.pyplot(fig2)
        plt.close(fig2)

    st.write(
        f"**Active Cities ({len(selected_cities)}/{len(all_cities)}):** {', '.join(selected_cities) if selected_cities else 'None selected'}\n\n"
        f"**Verdict:** Naive attribution claims **{inc.get('sales_naive_roas', 3.79):.2f}x** ROAS, "
        f"while city-clustered DiD lift is **{did_lift:.2f}%** (95% CI: `{ci_raw}`, `p = {inc.get('did_p_value', 0.9728)}`)."
    )

with tab_sim:
    st.subheader("What-If Budget Scaling Simulator")
    st.caption("Adjust the sliders in the left sidebar to test when Boost spend breaks even on incremental GMV.")

    sc1, sc2, sc3 = st.columns(3)
    sim_roas = (sim_inc_gmv / sim_spend) if sim_spend > 0 else 0.0
    sc1.metric("Incremental GMV", f"₹{sim_inc_gmv/1e5:.2f} L")
    sc2.metric("Incremental ROAS", f"{sim_roas:.2f}x")
    sc3.metric("Decision Signal", "Scale" if sim_roas >= 1.5 else ("Test" if sim_roas > 0 else "Hold"))

    lifts = np.linspace(-3, 8, 50)
    roas_curve = (base_gmv * (lifts / 100.0)) / base_spend
    fig3, ax3 = plt.subplots(figsize=(8, 3.2))
    ax3.plot(lifts, roas_curve, color="#4e79a7", linewidth=2, label="Incremental ROAS")
    ax3.axhline(1.0, color="green", linestyle="--", linewidth=1, label="Break-even (1.0x)")
    ax3.axvline(assumed_lift, color="#d9534f", linestyle=":", linewidth=2, label=f"Your Lift ({assumed_lift:.2f}%)")
    ax3.set_xlabel("True Incremental Lift (%)")
    ax3.set_ylabel("Incremental ROAS (x)")
    ax3.set_title("Break-Even Sensitivity Curve")
    ax3.legend()
    st.pyplot(fig3)
    plt.close(fig3)

with tab_ops:
    st.subheader(f"Kolkata {kol.get('week', '2026-W35')} Incident Breakdown")
    ic1, ic2, ic3 = st.columns(3)
    ic1.metric("Culprit Release", kol.get("culprit_release", "android 7.4.0"))
    ic2.metric("Failed Orders (dedup)", f"{kol.get('payment_failed_dedup_orders', 617)}")
    ic3.metric("Est. Lost GMV", f"₹{kol.get('approx_lost_gmv_inr', 337000)/1e5:.2f} L")

    st.progress(min(int(kol.get("approx_failure_rate_pct", 45)), 100), text=f"Android 7.4.0 Payment Failure Rate: ~{kol.get('approx_failure_rate_pct', 45):.0f}%")

    st.subheader("Filterable Audit & Guardrails Table")
    audit_df = pd.DataFrame([
        {"Check": "Duplicate order_id rows in orders.csv", "Category": "Data Quality", "Status": "Fixed", "Value": f"{dq.get('duplicate_order_ids_orders_csv', 1200):,} rows"},
        {"Check": "Ingestion uniqueness constraint", "Category": "Data Quality", "Status": "Recommended", "Value": "Primary key on order_id"},
        {"Check": "Android release payment-failure alert", "Category": "Reliability", "Status": "Recommended", "Value": "Gate by app_version"},
        {"Check": "Boost budget scaling", "Category": "Ads Strategy", "Status": "Hold", "Value": "Run geo-holdout + AOV guardrails"},
    ])
    cat_filter = st.multiselect("Filter by Category", options=audit_df["Category"].unique().tolist(), default=audit_df["Category"].unique().tolist())
    st.dataframe(audit_df[audit_df["Category"].isin(cat_filter)], use_container_width=True, hide_index=True)

with tab_qa:
    st.subheader("Interactive Read-Only AI Analyst")
    st.caption("Click a quick prompt below or type your own question (mirrors POST /api/ask rules).")

    if "qa_input" not in st.session_state:
        st.session_state["qa_input"] = ""

    b1, b2, b3, b4, b5 = st.columns(5)
    if b1.button("What is GMV?"):
        st.session_state["qa_input"] = "What is net delivered GMV?"
    if b2.button("Show DiD lift"):
        st.session_state["qa_input"] = "What is the DiD lift?"
    if b3.button("Kolkata incident"):
        st.session_state["qa_input"] = "What happened in Kolkata W35?"
    if b4.button("Ask vague ROAS"):
        st.session_state["qa_input"] = "What is ROAS?"
    if b5.button("Try DELETE"):
        st.session_state["qa_input"] = "DELETE FROM orders"

    q = st.text_input("Ask a question about Tomato Ads (Boost):", key="qa_input")
    if q:
        ql = q.lower()
        if any(w in ql for w in ["delete", "drop", "update", "insert", "alter"]):
            st.error("Refused: this analyst interface is strictly read-only and cannot modify data.")
        elif "roas" in ql and "naive" not in ql and "did" not in ql:
            st.warning("Ambiguous metric: do you mean **Sales Naive ROAS (3.79x)** or **Incremental DiD Lift (-0.09%)**?")
        elif "conversion" in ql or "cvr" in ql:
            st.warning("Ambiguous metric: please specify impression-to-order or click-to-order conversion rate.")
        elif "gmv" in ql:
            st.success(f"Net Delivered GMV is **₹{base_gmv/1e7:.2f} Cr** (`{base_gmv:,.0f}`).")
        elif "spend" in ql:
            st.success(f"Boost Ad Spend is **₹{base_spend/1e5:.2f} L**.")
        elif "ctr" in ql:
            st.success(f"Viewable CTR is **{k.get('viewable_ctr_pct', 3.52):.2f}%**.")
        elif "duplicate" in ql or "order_id" in ql:
            st.success(f"Caught **{dq.get('duplicate_order_ids_orders_csv', 1200):,}** duplicate `order_id` rows in `orders.csv`.")
        elif "did" in ql or "lift" in ql:
            st.success(f"DiD lift is **{inc.get('did_approx_lift_pct', -0.09):.2f}%** (95% CI: `{inc.get('did_95_ci_pct', [-5.21, 5.3])}`, `p = {inc.get('did_p_value', 0.9728)}`).")
        elif "kolkata" in ql or "w35" in ql or "android" in ql:
            st.success(f"Kolkata `2026-W35` outage on `{kol.get('culprit_release', 'android 7.4.0')}` caused **{kol.get('payment_failed_dedup_orders', 617)}** failed orders (~{kol.get('approx_failure_rate_pct', 45):.0f}% rate), ~**{kol.get('approx_lost_orders', 597)}** lost orders (~₹{kol.get('approx_lost_gmv_inr', 337000)/1e5:.2f}L GMV).")
        else:
            st.info("Not routed in the cloud demo. Click one of the quick-prompt buttons above or ask about GMV, spend, CTR, duplicates, DiD lift, or Kolkata.")
