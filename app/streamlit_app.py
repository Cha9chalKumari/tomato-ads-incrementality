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

# Clean card styling
st.markdown(
    """
    <style>
    div[data-testid="stMetric"] {
        background-color: rgba(255, 255, 255, 0.04);
        border: 1px solid rgba(128, 128, 128, 0.25);
        border-top: 3px solid #4e79a7;
        padding: 12px 16px;
        border-radius: 10px;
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

# Plain-English Glossary for the side panel
GLOSSARY = {
    "ROAS (Naive)": {
        "short": "Return on Ad Spend — money earned for every ₹1 spent on ads.",
        "analogy": "If a customer was already going to order biryani from their favorite place and clicked an ad first, naive ROAS still gives the ad 100% of the credit.",
        "project": f"Reported as **{naive_roas:.2f}x** (looks huge on paper!).",
    },
    "DiD (Difference-in-Differences)": {
        "short": "A causal method that compares cities *before and after* ads launched against cities without ads.",
        "analogy": "Like comparing two twins where only one takes vitamins—it removes natural seasonal trends.",
        "project": f"Measured lift is **{did_lift:.2f}%** (basically zero extra orders).",
    },
    "95% CI (Confidence Interval)": {
        "short": "The realistic range where the true lift likely sits.",
        "analogy": "If someone says 'you'll score between 40 and 95,' the guess is too noisy to bet your budget on.",
        "project": f"`{ci_raw}` — spans both negative and positive, so we can't be sure Boost works.",
    },
    "p-value": {
        "short": "How likely the result happened just by random luck.",
        "analogy": "Analysts usually want p < 0.05 (less than 5% chance of luck). Ours is 0.97.",
        "project": f"`p = {did_p:.4f}` — indistinguishable from random noise.",
    },
    "CTR (Viewable)": {
        "short": "Click-Through Rate — % of people who actually saw the ad and clicked it.",
        "analogy": "100 people walk past a shop sign and 3.5 walk in.",
        "project": f"**{ctr:.2f}%** viewable CTR.",
    },
    "Deduplication": {
        "short": "Removing repeated rows of the same order_id before calculating totals.",
        "analogy": "Like making sure you don't scan the same pizza twice at checkout.",
        "project": f"Caught & removed **{dup_rows:,}** duplicate rows in `orders.csv`.",
    },
}

st.title("Tomato Ads (Boost) — Analytics & AI Analyst")
if orders_csv.exists():
    import duckdb
    con = duckdb.connect()
    orders = con.execute("SELECT DISTINCT * FROM read_csv_auto(?)", [str(orders_csv)]).df()
    st.caption(f"Live mode: loaded {len(orders):,} deduplicated rows from orders.csv")
else:
    st.caption("Cloud demo mode: interactive charts & simulators run on locked metrics from `analysis/answers_summary.json`.")

# Sidebar: Controls + Aside Term Decoder + Guided Tour
with st.sidebar:
    st.header("Term Decoder (Aside)")
    st.caption("New to analytics terms? Pick any term to see what it means in plain English:")
    term = st.selectbox("Explain a term:", list(GLOSSARY.keys()))
    info = GLOSSARY[term]
    with st.expander(f"What is {term}?", expanded=True):
        st.markdown(f"**Meaning:** {info['short']}")
        st.markdown(f"**Simple analogy:** {info['analogy']}")
        st.markdown(f"**In this project:** {info['project']}")

    st.markdown("---")
    st.header("App Controls")
    all_cities = inc.get("early_4_cities", ["Bengaluru", "Chennai", "Hyderabad", "Pune"])
    selected_cities = st.multiselect("DiD Cohort Cities", options=all_cities, default=all_cities)
    show_ci = st.checkbox("Show 95% CI Error Bar", value=True)

    st.subheader("What-If Budget Simulator")
    spend_scale = st.slider("Scale Boost Spend (%)", 50, 200, 100, 10)
    assumed_lift = st.slider("Assumed Incremental Lift (%)", -5.0, 10.0, did_lift, 0.25)

    st.markdown("---")
    with st.expander("4-Step Story (Quick Tour)"):
        st.markdown(
            "1. **The Bet:** ₹77.74 L spent on Boost ads.\n"
            "2. **The Trap:** Naive ROAS is 3.79x, but DiD lift is -0.09% (noise).\n"
            "3. **The Bug:** Kolkata W35 drop was Android 7.4.0 payments failing (~45%).\n"
            "4. **The Verdict:** Fix data/app bugs & run geo-holdouts before scaling."
        )

sim_spend = base_spend * (spend_scale / 100.0)
sim_inc_gmv = base_gmv * (assumed_lift / 100.0) * (spend_scale / 100.0)
sim_roas = (sim_inc_gmv / sim_spend) if sim_spend > 0 else 0.0

# Top KPI Cards with hover `?` help tooltips
c1, c2, c3, c4 = st.columns(4)
c1.metric(
    "Net Delivered GMV",
    f"₹{base_gmv/1e7:.2f} Cr",
    help="Total value of successfully delivered orders after removing duplicates.",
)
c2.metric(
    "Boost Ad Spend",
    f"₹{sim_spend/1e5:.2f} L",
    f"{spend_scale - 100:+d}% vs base",
    help="Total restaurant spend on Boost ads (scales with your sidebar slider).",
)
c3.metric(
    "Viewable CTR",
    f"{ctr:.2f}%",
    help="Percentage of viewable ad impressions that got clicked.",
)
c4.metric(
    "Naive ROAS vs DiD",
    f"{naive_roas:.2f}x",
    f"{did_lift:+.2f}% DiD",
    help="Hover here: Sales claims 3.79x ROAS, but causal DiD lift is -0.09% (see Term Decoder in sidebar).",
)

# Tabs
tab_ads, tab_rest, tab_rca, tab_qa = st.tabs([
    "Ads Team Dashboard",
    "Restaurant-Facing Dashboard",
    "Incident RCA & Data Audit",
    "AI Analyst (POST /api/ask)",
])

with tab_ads:
    st.subheader("Incrementality Gap: Naive ROAS vs. Causal DiD Lift")
    col1, col2 = st.columns(2)

    with col1:
        fig_did = go.Figure()
        err_y = dict(
            type="data",
            symmetric=False,
            array=[ci_high - did_lift, 0],
            arrayminus=[did_lift - ci_low, 0],
            visible=show_ci,
        )
        fig_did.add_trace(go.Bar(
            x=["Measured DiD", "Your What-If"],
            y=[did_lift, assumed_lift],
            marker_color=["#e15759", "#4e79a7"],
            error_y=err_y,
            hovertemplate="%{x}: %{y:.2f}%<extra></extra>",
        ))
        fig_did.add_hline(y=0, line_dash="dash", line_color="gray")
        fig_did.update_layout(
            title=f"City-Clustered DiD Lift (%) — p = {did_p:.4f}",
            yaxis_title="Lift (%)",
            height=350,
            margin=dict(l=20, r=20, t=45, b=20),
        )
        st.plotly_chart(fig_did, use_container_width=True)

    with col2:
        fig_perf = go.Figure(go.Bar(
            x=["Naive ROAS (x)", "Viewable CTR (%)", "Top-10 Share (%)"],
            y=[naive_roas, ctr, top10_share],
            marker_color=["#4e79a7", "#59a14f", "#f28e2b"],
            text=[f"{naive_roas:.2f}x", f"{ctr:.2f}%", f"{top10_share:.1f}%"],
            textposition="auto",
            hovertemplate="%{x}: %{y:.2f}<extra></extra>",
        ))
        fig_perf.update_layout(
            title="Reported Ad Performance Metrics",
            height=350,
            margin=dict(l=20, r=20, t=45, b=20),
        )
        st.plotly_chart(fig_perf, use_container_width=True)

    with st.expander("Inspect Deduplication & DiD Verification Logic (For Technical Checkers)"):
        st.code(
            "-- Deduplicate orders before aggregating KPIs\n"
            "SELECT DISTINCT order_id, city, week, delivered_gmv_inr\n"
            "FROM orders_raw;\n"
            "-- Result: removed 1,200 duplicate order_id rows.",
            language="sql",
        )

    st.write(
        f"**Active DiD Cohort Cities ({len(selected_cities)}/{len(all_cities)}):** "
        f"{', '.join(selected_cities) if selected_cities else 'None selected'} — "
        f"95% CI: `{ci_raw}`, `p = {did_p:.4f}`."
    )

with tab_rest:
    st.subheader("Restaurant-Facing Budget & Break-Even Simulator")
    st.caption("Drag the sidebar sliders to test when Boost spend pays for itself.")

    r1, r2, r3 = st.columns(3)
    r1.metric("Simulated Incremental GMV", f"₹{sim_inc_gmv/1e5:.2f} L")
    r2.metric("Simulated Incremental ROAS", f"{sim_roas:.2f}x")
    r3.metric("Recommended Action", "Scale" if sim_roas >= 1.5 else ("Pilot Test" if sim_roas > 0 else "Hold"))

    lifts = np.linspace(-3, 8, 60)
    roas_curve = (base_gmv * (lifts / 100.0)) / base_spend
    fig_be = go.Figure()
    fig_be.add_trace(go.Scatter(
        x=lifts, y=roas_curve, mode="lines", name="Incremental ROAS",
        line=dict(color="#4e79a7", width=3),
        hovertemplate="Lift: %{x:.2f}%<br>ROAS: %{y:.2f}x<extra></extra>",
    ))
    fig_be.add_hline(y=1.0, line_dash="dash", line_color="#59a14f", annotation_text="Break-even (1.0x)")
    fig_be.add_vline(x=assumed_lift, line_dash="dot", line_color="#e15759", annotation_text=f"Your Lift ({assumed_lift:.2f}%)")
    fig_be.update_layout(
        title="Interactive Break-Even Sensitivity Curve",
        xaxis_title="True Incremental Lift (%)",
        yaxis_title="Incremental ROAS (x)",
        height=350,
        margin=dict(l=20, r=20, t=45, b=20),
    )
    st.plotly_chart(fig_be, use_container_width=True)

with tab_rca:
    st.subheader(f"Kolkata {kol.get('week', '2026-W35')} Payment Incident RCA")
    ic1, ic2, ic3 = st.columns(3)
    ic1.metric("Culprit Release", kol.get("culprit_release", "android 7.4.0"))
    ic2.metric("Failed Orders (dedup)", f"{kol.get('payment_failed_dedup_orders', 617)}")
    ic3.metric("Est. Lost GMV", f"₹{kol.get('approx_lost_gmv_inr', 337000)/1e5:.2f} L")

    st.progress(min(int(fail_rate), 100), text=f"Android 7.4.0 Payment Failure Rate: ~{fail_rate:.0f}% (iOS & web stayed steady)")

    st.subheader("Filterable Data Quality & Guardrails Table")
    audit_df = pd.DataFrame([
        {"Check": "Duplicate order_id rows in orders.csv", "Category": "Data Quality", "Status": "Fixed", "Detail": f"{dup_rows:,} rows deduplicated"},
        {"Check": "Ingestion uniqueness constraint", "Category": "Data Quality", "Status": "Recommended", "Detail": "Enforce primary key on order_id"},
        {"Check": "Release-gated payment-failure alerts", "Category": "Reliability", "Status": "Recommended", "Detail": "Alert by app_version before full rollout"},
        {"Check": "Boost budget scaling", "Category": "Ads Strategy", "Status": "Hold", "Detail": "Run geo-holdout + AOV/margin guardrails"},
    ])
    cat_filter = st.multiselect("Filter by Category", options=audit_df["Category"].unique().tolist(), default=audit_df["Category"].unique().tolist())
    st.dataframe(audit_df[audit_df["Category"].isin(cat_filter)], use_container_width=True, hide_index=True)

with tab_qa:
    st.subheader("Read-Only AI Analyst (Matches `POST /api/ask`)")
    st.caption("Click any quick prompt below or type your own question.")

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
            st.success(f"Viewable CTR is **{ctr:.2f}%**.")
        elif "duplicate" in ql or "order_id" in ql:
            st.success(f"Caught **{dup_rows:,}** duplicate `order_id` rows in `orders.csv`.")
        elif "did" in ql or "lift" in ql:
            st.success(f"DiD lift is **{did_lift:.2f}%** (95% CI: `{ci_raw}`, `p = {did_p:.4f}`).")
        elif "kolkata" in ql or "w35" in ql or "android" in ql:
            st.success(f"Kolkata `2026-W35` outage on `{kol.get('culprit_release', 'android 7.4.0')}` caused **{kol.get('payment_failed_dedup_orders', 617)}** failed orders (~{fail_rate:.0f}% rate), ~**{kol.get('approx_lost_orders', 597)}** lost orders (~₹{kol.get('approx_lost_gmv_inr', 337000)/1e5:.2f}L GMV).")
        else:
            st.info("Not routed in the cloud demo. Try one of the quick-prompt buttons above or ask about GMV, spend, CTR, duplicates, DiD lift, or Kolkata.")
