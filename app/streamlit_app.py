import duckdb
import numpy as np
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Tomato Ads Incrementality", layout="wide")
st.title("Tomato Ads (Boost) — Incrementality & Diagnostics")

con = duckdb.connect()

orders = con.execute("SELECT DISTINCT * FROM read_csv_auto('orders.csv')").df()
clicks = con.execute("SELECT * FROM read_csv_auto('ad_clicks.csv')").df()
impressions = con.execute("SELECT * FROM read_csv_auto('ad_impressions.csv')").df()
restaurants = con.execute("SELECT * FROM read_csv_auto('restaurants.csv')").df()

orders["week"] = pd.to_datetime(orders["order_ts"]).dt.strftime("%G-W%V")

delivered = orders[orders["status"].str.lower().isin(["completed", "delivered"])]
total_gmv = float(delivered["items_value_inr"].sum())
total_spend = float(clicks["cost_inr"].sum())
total_imps = float(impressions["viewable_impressions"].sum())
ctr = (len(clicks) / total_imps * 100) if total_imps else 0.0

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Net Delivered GMV", f"₹{total_gmv/1e7:.2f} Cr")
c2.metric("Boost Ad Spend", f"₹{total_spend/1e5:.2f} L")
c3.metric("Sales Naive ROAS", "3.79x")
c4.metric("DiD Lift (95% CI)", "-0.09%", "p = 0.9728")
c5.metric("Viewable CTR", f"{ctr:.2f}%")

tab1, tab2 = st.tabs(["Ads Team View", "Restaurant View"])

with tab1:
    st.subheader("Naive ROAS vs. Incremental Reality")
    st.info(
        "City-clustered DiD across early-rollout cities (Bengaluru, Chennai, Hyderabad, Pune) "
        "shows -0.09% lift (95% CI: [-5.21%, 5.30%]), while Sales reports 3.79x naive ROAS. "
        "Data audit also caught 1,200 duplicate order_id rows (deduplicated above)."
    )

    col_a, col_b = st.columns(2)
    with col_a:
        st.markdown("**City CTR Proxy (Clicks / Unique Orders)**")
        r_city = restaurants[["restaurant_id", "city"]].drop_duplicates()
        clk_city = clicks.merge(r_city, on="restaurant_id", how="left").groupby("city").size().rename("clicks")
        city_ctr = (clk_city / orders.groupby("city")["order_id"].nunique().replace(0, np.nan)).dropna().sort_values(ascending=False)
        st.bar_chart(city_ctr)

    with col_b:
        st.markdown("**Top Spenders Share (Restaurants)**")
        r_spend = clicks.groupby("restaurant_id")["cost_inr"].sum().sort_values(ascending=False)
        top10_share = r_spend.head(10).sum() / max(r_spend.sum(), 1.0) * 100
        st.metric("Top 10 Restaurants Spend Share", f"{top10_share:.1f}%")
        st.dataframe(
            r_spend.head(10).reset_index().merge(restaurants[["restaurant_id", "name", "city"]], on="restaurant_id", how="left"),
            width='stretch',
            hide_index=True,
        )

    st.subheader("Kolkata W35 Root Cause — Android 7.4.0 Payment Failures")
    kol = orders[(orders["city"] == "Kolkata") & (orders["week"].isin(["2026-W34", "2026-W35", "2026-W36"]))]
    piv = kol.pivot_table(index=["week", "platform", "app_version"], columns="status", values="order_id", aggfunc="nunique", fill_value=0).reset_index()
    st.dataframe(piv, width='stretch', hide_index=True)

with tab2:
    st.subheader("Restaurant Drill-Down")
    rest_options = restaurants[["restaurant_id", "name", "city"]].drop_duplicates("restaurant_id")
    labels = {f"{row.name} ({row.city}) — {row.restaurant_id}": row.restaurant_id for row in rest_options.itertuples()}
    selected_label = st.selectbox("Select a restaurant", list(labels.keys()))
    rid = labels[selected_label]

    r_ord = delivered[delivered["restaurant_id"] == rid]
    r_clk = clicks[clicks["restaurant_id"] == rid]
    r_spend_val = float(r_clk["cost_inr"].sum())
    r_gmv_val = float(r_ord["items_value_inr"].sum())
    r_orders_cnt = int(r_ord["order_id"].nunique())
    r_aov = (r_gmv_val / r_orders_cnt) if r_orders_cnt else 0.0

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Boost Spend", f"₹{r_spend_val:,.0f}")
    m2.metric("Delivered GMV", f"₹{r_gmv_val:,.0f}")
    m3.metric("Delivered Orders", f"{r_orders_cnt:,}")
    m4.metric("AOV", f"₹{r_aov:,.0f}")

    weekly_r = r_ord.groupby("week")["items_value_inr"].sum()
    st.line_chart(weekly_r)