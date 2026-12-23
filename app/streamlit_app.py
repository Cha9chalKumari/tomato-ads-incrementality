import json
from pathlib import Path
import streamlit as st

st.set_page_config(page_title="Tomato Ads (Boost) — Incrementality & Diagnostics", layout="wide")
st.title("Tomato Ads (Boost) — Incrementality & Diagnostics")

root = Path(__file__).resolve().parent.parent
orders_csv = root / "orders.csv"
summary_path = root / "analysis" / "answers_summary.json"

summary = json.loads(summary_path.read_text(encoding="utf-8")) if summary_path.exists() else {}
k = summary.get("kpis", {})
inc = summary.get("incrementality", {})
dq = summary.get("data_quality", {})
kol = summary.get("kolkata_w35_incident", {})

if orders_csv.exists():
    import duckdb
    con = duckdb.connect()
    orders = con.execute("SELECT DISTINCT * FROM read_csv_auto(?)", [str(orders_csv)]).df()
    st.caption(f"Live mode: loaded {len(orders):,} deduplicated rows from orders.csv")
else:
    st.info("Cloud demo mode: raw CSVs are gitignored, so KPIs are served from analysis/answers_summary.json.")

c1, c2, c3, c4 = st.columns(4)
c1.metric("Net Delivered GMV", f"₹{k.get('net_delivered_gmv_inr', 0)/1e7:.2f} Cr")
c2.metric("Boost Spend", f"₹{k.get('boost_ad_spend_inr', 0)/1e5:.2f} L")
c3.metric("Viewable CTR", f"{k.get('viewable_ctr_pct', 0):.2f}%")
c4.metric("Naive ROAS vs DiD", f"{inc.get('sales_naive_roas', 0):.2f}x", f"{inc.get('did_approx_lift_pct', 0):.2f}% DiD")

st.subheader("Data Quality & Incrementality")
st.write(
    f"- Duplicate `order_id` rows caught in `orders.csv`: **{dq.get('duplicate_order_ids_orders_csv', 0):,}**\n"
    f"- DiD 95% CI: `{inc.get('did_95_ci_pct', 'N/A')}`, p-value: `{inc.get('did_p_value', 'N/A')}`"
)

st.subheader("Kolkata 2026-W35 Incident")
st.write(
    f"- Culprit release: `{kol.get('culprit_release', 'Android 7.4.0')}`\n"
    f"- Failed orders (dedup): **{kol.get('payment_failed_dedup_orders', 0)}** (~{kol.get('approx_failure_rate_pct', 0):.0f}% failure rate)\n"
    f"- Estimated impact: ~**{kol.get('approx_lost_orders', 0)}** lost orders (\~₹{kol.get('approx_lost_gmv_inr', 0)/1e5:.2f}L GMV)"
)
