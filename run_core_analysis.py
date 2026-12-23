import duckdb
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

con = duckdb.connect()

weekly_city = con.execute("""
WITH cal AS (
    SELECT CAST(date AS DATE) AS dt, city,
           MAX(CAST(COALESCE(is_festival, 0) AS DOUBLE)) AS is_festival,
           AVG(CAST(COALESCE(rain_mm, 0) AS DOUBLE)) AS rain_mm
    FROM read_csv_auto('calendar.csv')
    GROUP BY 1, 2
),
ord AS (
    SELECT CAST(order_ts AS DATE) AS dt, city,
           COUNT(*) AS orders_cnt,
           SUM(CAST(COALESCE(items_value_inr, 0) AS DOUBLE)) AS gmv
    FROM read_csv_auto('orders.csv')
    WHERE lower(status) IN ('completed', 'delivered')
    GROUP BY 1, 2
),
clk AS (
    SELECT CAST(k.click_ts AS DATE) AS dt, r.city,
           SUM(CAST(COALESCE(k.cost_inr, 0) AS DOUBLE)) AS spend
    FROM read_csv_auto('ad_clicks.csv') k
    JOIN read_csv_auto('restaurants.csv') r USING (restaurant_id)
    GROUP BY 1, 2
),
sess AS (
    SELECT CAST(date AS DATE) AS dt, city,
           SUM(CAST(COALESCE(sessions, 0) AS DOUBLE)) AS sessions
    FROM read_csv_auto('sessions.csv')
    GROUP BY 1, 2
)
SELECT strftime(o.dt, '%G-W%V') AS week,
       o.city,
       SUM(o.orders_cnt) AS orders_cnt,
       SUM(o.gmv) AS gmv,
       COALESCE(SUM(c.spend), 0.0) AS spend,
       COALESCE(SUM(s.sessions), 0.0) AS sessions,
       COALESCE(MAX(cal.is_festival), 0.0) AS is_festival,
       COALESCE(AVG(cal.rain_mm), 0.0) AS rain_mm
FROM ord o
LEFT JOIN clk c ON o.dt = c.dt AND o.city = c.city
LEFT JOIN sess s ON o.dt = s.dt AND o.city = s.city
LEFT JOIN cal ON o.dt = cal.dt AND o.city = cal.city
GROUP BY 1, 2
""").df()

weekly_city["city"] = weekly_city["city"].astype(str)
weekly_city["week"] = weekly_city["week"].astype(str)
weekly_city = weekly_city.dropna(subset=["city", "week"]).copy()

for col in ["orders_cnt", "gmv", "spend", "sessions", "is_festival", "rain_mm"]:
    weekly_city[col] = pd.to_numeric(weekly_city[col], errors="coerce").fillna(0.0).astype(float)

city_launch = (
    weekly_city[weekly_city["spend"] > 0]
    .groupby("city")["week"]
    .min()
    .sort_values()
)
early_cities = set(city_launch.head(4).index)

weeks_sorted = sorted(weekly_city["week"].unique())
cutoff_week = weeks_sorted[len(weeks_sorted) // 2]

weekly_city["treated"] = weekly_city["city"].isin(early_cities).astype(int)
weekly_city["post"] = (weekly_city["week"] >= cutoff_week).astype(int)
weekly_city["did"] = weekly_city["treated"] * weekly_city["post"]
weekly_city["log_orders"] = np.log(weekly_city["orders_cnt"].clip(lower=1.0))

# Guard patsy against any stray NaN/inf in regression inputs
reg_df = weekly_city.replace([np.inf, -np.inf], np.nan).dropna(
    subset=["log_orders", "did", "city", "week", "is_festival", "rain_mm"]
).copy()

model = smf.ols(
    "log_orders ~ did + C(city) + C(week) + is_festival + rain_mm",
    data=reg_df,
).fit(cov_type="cluster", cov_kwds={"groups": reg_df["city"]})

coef = float(model.params["did"])
ci_low, ci_high = [float(x) for x in model.conf_int().loc["did"]]

print("Early 4 cities:", sorted(early_cities))
print("Cutoff week:", cutoff_week)
print(f"DiD log-orders coef: {coef:.4f} (95% CI: [{ci_low:.4f}, {ci_high:.4f}]), p={float(model.pvalues['did']):.4f}")
print(f"Approx % lift: {(np.exp(coef) - 1) * 100:.2f}% (95% CI: [{(np.exp(ci_low) - 1) * 100:.2f}%, {(np.exp(ci_high) - 1) * 100:.2f}%])")

kol = weekly_city[weekly_city["city"] == "Kolkata"].sort_values("week").copy()
kol["aov"] = kol["gmv"] / kol["orders_cnt"].replace(0.0, np.nan)
kol["cvr"] = kol["orders_cnt"] / kol["sessions"].replace(0.0, np.nan)
for col in ["sessions", "cvr", "aov", "gmv"]:
    kol[f"dlog_{col}"] = np.log(kol[col].clip(lower=1e-9)).diff()

print("\nKolkata tail weeks:")
print(kol[["week", "gmv", "sessions", "cvr", "aov", "dlog_sessions", "dlog_cvr", "dlog_aov"]].tail(6).to_string(index=False))