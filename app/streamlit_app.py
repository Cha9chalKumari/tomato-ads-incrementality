import json
from pathlib import Path
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(
    page_title="Tomato Ads (Boost) — Analytics & AI App",
    layout="wide",
)

# Enhanced HTML/CSS styling with hoverable cards, pill badges & clean hierarchy
st.markdown(
    """
    <style>
    .block-container {padding-top: 1.4rem; padding-bottom: 2rem;}
    .hero-banner {
        background: linear-gradient(135deg, #e23744 0%, #b42318 100%);
        color: #ffffff;
        padding: 18px 22px;
        border-radius: 14px;
        margin-bottom: 1rem;
        box-shadow: 0 6px 20px rgba(226, 55, 68, 0.18);
    }
    .hero-banner h1 {margin: 0; font-size: 1.75rem; font-weight: 700; color: #fff;}
    .hero-banner p {margin: 6px 0 0 0; font-size: 0.92rem; opacity: 0.95; color: #fff;}
    .pill-row {display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px;}
    .pill {
        background: rgba(255,255,255,0.18);
        border: 1px solid rgba(255,255,255,0.32);
        padding: 4px 12px; border-radius: 999px;
        font-size: 0.78rem; font-weight: 600; color: #fff;
    }
    div[data-testid="stMetric"] {
        background: rgba(255, 255, 255, 0.04);
        border: 1px solid rgba(128, 128, 128, 0.24);
        border-top: 3px solid #e23744;
        padding: 14px 16px;
        border-radius: 12px;
        transition: transform 0.18s ease, box-shadow 0.18s ease;
    }
    div[data-testid="stMetric"]:hover {
        transform: translateY(-2px);
        box-shadow: 0 6px 16px rgba(0,0,0,0.08);
    }
    .rest-card {
        border: 1px solid rgba(128,128,128,0.28);
        border-left: 4px solid #2563eb;
        border-radius: 10px;
        padding: 12px 16px;
        background: rgba(37, 99, 235, 0.04);
        margin-bottom: 0.75rem;
    }
    button[data-baseweb="tab"] {
        border-radius: 8px 8px 0 0;
        font-weight: 600;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

root = Path(__file__).resolve().parent.parent
orders_csv = root / "orders.csv"
summary_path = root / "analysis" / "answers_summary.json"

summary = json.loads(summary_path.read_text(encoding="utf-8")) if summary_path.exists() else {}
k = summary.get("kpis", {})
inc = summary.get("incrementality", {})
dq = summary.get("data_quality", {})
kol = summary.get("kolkata_w35_incident", {})

base_gmv = float(k.get("net_delivered_gmv_inr", 440231221))
base_spend = float(k.get("boost_ad_spend_inr", 7774000))
naive_roas = float(inc.get("sales_naive_roas", 3.79))
did_lift = float(inc.get("did_approx_lift_pct", -0.09))
ci_raw = inc.get("did_95_ci_pct", [-5.21, 5.30])
ci_low, ci_high = (float(ci_raw[0]), float(ci_raw[1])) if isinstance(ci_raw, list) and len(ci_raw) == 2 else (-5.21, 5.30)
did_p = float(inc.get("did_p_value", 0.9728))
ctr = float(k.get("viewable_ctr_pct", 3.52))
top10_share = float(k.get("top_10_restaurant_spend_share_pct", 5.0))
dup_rows = int(dq.get("duplicate_order_ids_orders_csv", 1200))
fail_rate = float(kol.get("approx_failure_rate_pct", 45))

GLOSSARY = {
    "ROAS (Naive)": ("Money earned per ₹1 of ad spend.", "Like giving a billboard 100% credit when a regular walks in.", f"{naive_roas:.2f}x reported"),
    "DiD (Difference-in-Differences)": ("Before/after city comparison vs. control cities.", "Like subtracting seasonal weather before judging a promo.", f"{did_lift:.2f}% lift"),
    "95% CI": ("Plausible range for the true effect.", "Wide band = high uncertainty.", f"{ci_raw}"),
    "p-value": ("Chance of seeing this result under zero effect.", "Above 0.05 means no confident signal.", f"p = {did_p:.4f}"),
    "CTR (Viewable)": ("Clicks divided by seen impressions.", "Shelf appeal at eye level.", f"{ctr:.2f}%"),
    "Deduplication": ("Dropping repeated order_id records.", "Scanning each receipt once.", f"{dup_rows:,} dupes removed"),
}

# Branded Hero Banner (HTML/CSS)
st.markdown(
    f"""
    <div class="hero-banner">
        <h1>Tomato Ads (Boost) — Analytics &amp; AI Analyst</h1>
        <p>Causal incrementality audit, order-deduplication checks, Kolkata checkout RCA, and read-only AI Q&amp;A.</p>
        <div class="pill-row">
            <span class="pill">VERDICT: HOLD SCALING</span>
            <span class="pill">{dup_rows:,} DUPES CLEANED</span>
            <span class="pill">KOLKATA {kol.get('week', '2026-W35')} RCA</span>
            <span class="pill">DiD p = {did_p:.4f}</span>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

if orders_csv.exists():
    import duckdb
    con = duckdb.connect()
    orders = con.execute("SELECT DISTINCT * FROM read_csv_auto(?)", [str(orders_csv)]).df()
    st.caption(f"Live mode: {len(orders):,} deduplicated orders loaded via DuckDB")
else:
    st.caption("Cloud demo mode: interactive Plotly views & simulators backed by `analysis/answers_summary.json` (raw CSVs gitignored).")

with st.sidebar:
    st.markdown("### Controls")
    all_cities = inc.get("early_4_cities", ["Bengaluru", "Chennai", "Hyderabad", "Pune"])
    selected_cities = st.multiselect("DiD Cohort Cities", options=all_cities, default=all_cities)
    show_ci = st.checkbox("Shade 95% CI Band", value=True)

    st.markdown("### What-If Simulator")
    spend_scale = st.slider("Scale Boost Spend (%)", 50, 200, 100, 10)
    assumed_lift = st.slider("Assumed Lift (%)", -5.0, 10.0, did_lift, 0.25)

    st.markdown("---")
    st.markdown("### Term Decoder")
    term = st.selectbox("Pick a term", list(GLOSSARY.keys()), label_visibility="collapsed")
    meaning, analogy, proj = GLOSSARY[term]
    st.caption(f"**{meaning}**\n\n*Analogy:* {analogy}\n\n*Project:* {proj}")

    with st.expander("4-Step Story"):
        st.markdown("1. **Bet:** ₹77.74 L Boost spend\n2. **Trap:** 3.79x naive vs -0.09% DiD\n3. **Bug:** Android 7.4.0 (~45% fail)\n4. **Call:** Hold, fix, geo-holdout")

sim_spend = base_spend * (spend_scale / 100.0)
sim_inc_gmv = base_gmv * (assumed_lift / 100.0) * (spend_scale / 100.0)
sim_roas = (sim_inc_gmv / sim_spend) if sim_spend > 0 else 0.0

c1, c2, c3, c4 = st.columns(4)
c1.metric("Net Delivered GMV", f"₹{base_gmv/1e7:.2f} Cr", help="Deduplicated delivered order value.")
c2.metric("Boost Ad Spend", f"₹{sim_spend/1e5:.2f} L", f"{spend_scale - 100:+d}% vs base", help="Scales with sidebar slider.")
c3.metric("Viewable CTR", f"{ctr:.2f}%", help="Clicks per viewable impression.")
c4.metric("Naive ROAS vs DiD", f"{naive_roas:.2f}x", f"{did_lift:+.2f}% DiD", help="See Term Decoder in sidebar.")

tab_ads, tab_rest, tab_rca, tab_qa = st.tabs([
    "Ads Team",
    "Restaurant View & Simulator",
    "Incident & Audit",
    "AI Analyst",
])

with tab_ads:
    col1, col2 = st.columns(2)
    with col1:
        fig_did = go.Figure()
        if show_ci:
            fig_did.add_hrect(y0=ci_low, y1=ci_high, fillcolor="rgba(226,55,68,0.10)", line_width=0, annotation_text="95% CI band", annotation_position="top left")
        fig_did.add_trace(go.Bar(
            x=["Measured DiD", "What-If Scenario"],
            y=[did_lift, assumed_lift],
            marker=dict(color=["#e23744", "#2563eb"], cornerradius=6),
            text=[f"{did_lift:+.2f}%", f"{assumed_lift:+.2f}%"],
            textposition="outside",
        ))
        fig_did.add_hline(y=0, line_dash="dash", line_color="#64748b")
        fig_did.update_layout(
            title=f"DiD Lift vs Scenario (p = {did_p:.4f} • Null)",
            yaxis_title="Lift (%)",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            height=340,
            margin=dict(l=16, r=16, t=48, b=16),
        )
        st.plotly_chart(fig_did, use_container_width=True)

    with col2:
        fig_perf = go.Figure(go.Bar(
            x=["Naive ROAS", "Viewable CTR", "Top-10 Share"],
            y=[naive_roas, ctr, top10_share],
            marker=dict(color=["#2563eb", "#16a34a", "#f59e0b"], cornerradius=6),
            text=[f"{naive_roas:.2f}x", f"{ctr:.2f}%", f"{top10_share:.1f}%"],
            textposition="outside",
        ))
        fig_perf.update_layout(
            title="Reported Ad Metrics",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            height=340,
            margin=dict(l=16, r=16, t=48, b=16),
        )
        st.plotly_chart(fig_perf, use_container_width=True)

    with st.expander("SQL Deduplication Check"):
        st.code("SELECT DISTINCT order_id, city, week, delivered_gmv_inr FROM orders_raw; -- 1,200 dupes removed", language="sql")

with tab_rest:
    st.subheader("Restaurant-Facing Perspective (Illustrative Archetypes)")
    st.caption(f"Raw restaurant rows are gitignored; archetypes below scale off the locked **{top10_share:.1f}% top-10 spend share** and **₹{base_spend/1e5:.2f} L** total Boost spend.")

    ARCHETYPES = {
        "Top-10 Anchor Restaurant": {
            "share_pct": top10_share / 10.0,
            "note": "High repeat base — highest risk of Boost simply taking credit for organic regulars.",
            "tip": "Run a 2-week pause/holdout in 1–2 outlets before increasing spend.",
        },
        "Mid-Tier Growing Brand": {
            "share_pct": 0.15,
            "note": "Moderate discovery upside during dinner peaks if checkout stays reliable.",
            "tip": "Pair Boost with new-customer-only discounts and track AOV/margin.",
        },
        "Long-Tail Local Kitchen": {
            "share_pct": 0.04,
            "note": "Small budget — vulnerable to high CPC and app glitches eating up slim margins.",
            "tip": "Cap daily spend and prioritize ratings/delivery SLA before Boost.",
        },
    }

    chosen_rest = st.radio(
        "Select a Restaurant Archetype:",
        options=list(ARCHETYPES.keys()),
        horizontal=True,
    )
    arch = ARCHETYPES[chosen_rest]
    est_rest_spend = sim_spend * (arch["share_pct"] / 100.0)
    est_naive_rev = est_rest_spend * naive_roas
    est_inc_rev = est_rest_spend * sim_roas

    st.markdown(
        f"""
        <div class="rest-card">
            <strong>{chosen_rest}</strong> (est. {arch['share_pct']:.2f}% of Boost spend)<br>
            <span>{arch['note']}</span><br>
            <em>Actionable tip: {arch['tip']}</em>
        </div>
        """,
        unsafe_allow_html=True,
    )

    r1, r2, r3 = st.columns(3)
    r1.metric("Est. Boost Spend", f"₹{est_rest_spend:,.0f}")
    r2.metric("Naive Claimed Revenue", f"₹{est_naive_rev:,.0f}", f"{naive_roas:.2f}x naive")
    r3.metric("Simulated Incremental Rev", f"₹{est_inc_rev:,.0f}", f"{sim_roas:.2f}x iROAS")

    lifts = np.linspace(-3, 8, 60)
    roas_curve = (base_gmv * (lifts / 100.0)) / base_spend
    fig_be = go.Figure()
    fig_be.add_trace(go.Scatter(x=lifts, y=roas_curve, mode="lines", line=dict(color="#2563eb", width=3), name="iROAS"))
    fig_be.add_hline(y=1.0, line_dash="dash", line_color="#16a34a", annotation_text="Break-even 1.0x")
    fig_be.add_vline(x=assumed_lift, line_dash="dot", line_color="#e23744", annotation_text=f"{assumed_lift:+.2f}%")
    fig_be.update_layout(
        title="Platform Break-Even Sensitivity Curve",
        xaxis_title="Assumed Lift (%)",
        yaxis_title="Incremental ROAS (x)",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=320,
        margin=dict(l=16, r=16, t=44, b=16),
    )
    st.plotly_chart(fig_be, use_container_width=True)

with tab_rca:
    ic1, ic2, ic3 = st.columns(3)
    ic1.metric("Culprit Release", kol.get("culprit_release", "android 7.4.0"))
    ic2.metric("Failed Orders (dedup)", f"{kol.get('payment_failed_dedup_orders', 617)}")
    ic3.metric("Est. Lost GMV", f"₹{kol.get('approx_lost_gmv_inr', 337000)/1e5:.2f} L")
    st.progress(min(int(fail_rate), 100), text=f"Android 7.4.0 Payment Failure Rate: ~{fail_rate:.0f}%")

    audit_df = pd.DataFrame([
        {"Check": "Duplicate order_id rows", "Category": "Data Quality", "Status": "Fixed", "Detail": f"{dup_rows:,} deduplicated"},
        {"Check": "Ingestion uniqueness", "Category": "Data Quality", "Status": "Recommended", "Detail": "Enforce PK on order_id"},
        {"Check": "Release-gated alerts", "Category": "Reliability", "Status": "Recommended", "Detail": "Alert by app_version"},
        {"Check": "Boost scaling", "Category": "Ads Strategy", "Status": "Hold", "Detail": "Geo-holdout + AOV guardrails"},
    ])
    cat_filter = st.multiselect("Category", options=audit_df["Category"].unique().tolist(), default=audit_df["Category"].unique().tolist())
    st.dataframe(audit_df[audit_df["Category"].isin(cat_filter)], use_container_width=True, hide_index=True)

with tab_qa:
    if "qa_input" not in st.session_state:
        st.session_state["qa_input"] = ""
    b1, b2, b3, b4, b5 = st.columns(5)
    if b1.button("GMV"): st.session_state["qa_input"] = "What is net delivered GMV?"
    if b2.button("DiD Lift"): st.session_state["qa_input"] = "What is the DiD lift?"
    if b3.button("Kolkata"): st.session_state["qa_input"] = "What happened in Kolkata W35?"
    if b4.button("Vague ROAS"): st.session_state["qa_input"] = "What is ROAS?"
    if b5.button("DELETE"): st.session_state["qa_input"] = "DELETE FROM orders"

    q = st.text_input("Ask a question (read-only POST /api/ask contract):", key="qa_input")
    if q:
        ql = q.lower()
        if any(w in ql for w in ["delete", "drop", "update", "insert", "alter"]):
            payload = {"answer": "Refused: read-only endpoint.", "value": None, "sql": None}
            st.error(payload["answer"])
        elif "roas" in ql and "naive" not in ql and "did" not in ql:
            payload = {"answer": "Ambiguous: specify Naive ROAS (3.79x) or DiD Lift (-0.09%).", "value": None, "sql": None}
            st.warning(payload["answer"])
        elif "gmv" in ql:
            payload = {"answer": f"Net Delivered GMV is ₹{base_gmv/1e7:.2f} Cr.", "value": base_gmv, "sql": "SELECT SUM(delivered_gmv_inr) FROM orders_dedup;"}
            st.success(payload["answer"])
        elif "did" in ql or "lift" in ql:
            payload = {"answer": f"DiD lift is {did_lift:.2f}% (p={did_p:.4f}).", "value": did_lift, "sql": "SELECT did_lift_pct FROM did_summary;"}
            st.success(payload["answer"])
        elif "kolkata" in ql or "w35" in ql:
            payload = {"answer": f"Kolkata W35 Android 7.4.0 outage: ~{fail_rate:.0f}% failure rate, ~₹3.37L GMV.", "value": kol.get("approx_lost_gmv_inr", 337000), "sql": "SELECT app_version, COUNT(*) FROM payments_failed GROUP BY app_version;"}
            st.success(payload["answer"])
        else:
            payload = {"answer": "Try GMV, DiD Lift, Kolkata, Vague ROAS, or DELETE.", "value": None, "sql": None}
            st.info(payload["answer"])
        st.json(payload)
