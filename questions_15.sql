-- Q1: Total GMV over the six months (completed orders, items_value_inr)
SELECT ROUND(SUM(items_value_inr), 2) AS total_gmv_inr
FROM read_csv_auto('orders.csv')
WHERE lower(status) IN ('completed', 'delivered');

-- Q2: How many restaurants ran Boost at least once?
SELECT COUNT(DISTINCT restaurant_id) AS boost_restaurants
FROM read_csv_auto('campaigns.csv');

-- Q3: Overall CTR of Boost (viewable_impressions denominator)
WITH imp AS (
  SELECT SUM(viewable_impressions) AS viewable_imps
  FROM read_csv_auto('ad_impressions.csv')
),
clk AS (
  SELECT COUNT(*) AS clicks
  FROM read_csv_auto('ad_clicks.csv')
)
SELECT ROUND(clk.clicks * 1.0 / NULLIF(imp.viewable_imps, 0), 6) AS ctr
FROM imp CROSS JOIN clk;

-- Q4: Share of Boost clicks that led to an order (7-day last-click window)
WITH clk AS (
  SELECT click_id, restaurant_id, customer_id, CAST(click_ts AS TIMESTAMP) AS click_ts
  FROM read_csv_auto('ad_clicks.csv')
),
ord AS (
  SELECT order_id, restaurant_id, customer_id, CAST(order_ts AS TIMESTAMP) AS order_ts
  FROM read_csv_auto('orders.csv')
  WHERE lower(status) IN ('completed', 'delivered')
),
matched AS (
  SELECT DISTINCT clk.click_id
  FROM clk
  JOIN ord
    ON clk.restaurant_id = ord.restaurant_id
   AND clk.customer_id = ord.customer_id
   AND ord.order_ts >= clk.click_ts
   AND ord.order_ts <= clk.click_ts + INTERVAL '7 days'
)
SELECT ROUND(COUNT(m.click_id) * 1.0 / NULLIF((SELECT COUNT(*) FROM clk), 0), 6) AS click_to_order_share
FROM matched m;

-- Q5: Total ad spend
SELECT ROUND(SUM(cost_inr), 2) AS total_spend_inr
FROM read_csv_auto('ad_clicks.csv');

-- Q6: ROAS the way Sales measures it (naive attributed revenue / spend)
WITH clk AS (
  SELECT click_id, restaurant_id, customer_id, CAST(click_ts AS TIMESTAMP) AS click_ts, cost_inr
  FROM read_csv_auto('ad_clicks.csv')
),
ord AS (
  SELECT order_id, restaurant_id, customer_id, CAST(order_ts AS TIMESTAMP) AS order_ts, items_value_inr
  FROM read_csv_auto('orders.csv')
  WHERE lower(status) IN ('completed', 'delivered')
),
attr_orders AS (
  SELECT DISTINCT ord.order_id, ord.items_value_inr
  FROM ord
  JOIN clk
    ON ord.restaurant_id = clk.restaurant_id
   AND ord.customer_id = clk.customer_id
   AND ord.order_ts >= clk.click_ts
   AND ord.order_ts <= clk.click_ts + INTERVAL '7 days'
)
SELECT ROUND(
  (SELECT COALESCE(SUM(items_value_inr), 0) FROM attr_orders)
  / NULLIF((SELECT SUM(cost_inr) FROM clk), 0),
  4
) AS naive_roas;

-- Q7: Which city has the highest CTR?
WITH imp_city AS (
  SELECT r.city, SUM(i.viewable_impressions) AS imps
  FROM read_csv_auto('ad_impressions.csv') i
  JOIN read_csv_auto('campaigns.csv') c ON i.campaign_id = c.campaign_id
  JOIN read_csv_auto('restaurants.csv') r ON c.restaurant_id = r.restaurant_id
  GROUP BY r.city
),
clk_city AS (
  SELECT r.city, COUNT(*) AS clicks
  FROM read_csv_auto('ad_clicks.csv') k
  JOIN read_csv_auto('restaurants.csv') r ON k.restaurant_id = r.restaurant_id
  GROUP BY r.city
)
SELECT imp_city.city,
       ROUND(COALESCE(clk_city.clicks, 0) * 1.0 / NULLIF(imp_city.imps, 0), 6) AS ctr
FROM imp_city
LEFT JOIN clk_city USING (city)
ORDER BY ctr DESC
LIMIT 1;

-- Q8: Which cuisine converts clicks to orders best?
WITH clk AS (
  SELECT k.click_id, k.restaurant_id, k.customer_id, CAST(k.click_ts AS TIMESTAMP) AS click_ts, r.cuisine
  FROM read_csv_auto('ad_clicks.csv') k
  JOIN read_csv_auto('restaurants.csv') r ON k.restaurant_id = r.restaurant_id
),
ord AS (
  SELECT restaurant_id, customer_id, CAST(order_ts AS TIMESTAMP) AS order_ts
  FROM read_csv_auto('orders.csv')
  WHERE lower(status) IN ('completed', 'delivered')
),
conv AS (
  SELECT DISTINCT clk.click_id, clk.cuisine
  FROM clk
  JOIN ord
    ON clk.restaurant_id = ord.restaurant_id
   AND clk.customer_id = ord.customer_id
   AND ord.order_ts >= clk.click_ts
   AND ord.order_ts <= clk.click_ts + INTERVAL '7 days'
)
SELECT clk.cuisine,
       COUNT(DISTINCT conv.click_id) * 1.0 / NULLIF(COUNT(DISTINCT clk.click_id), 0) AS conv_rate
FROM clk
LEFT JOIN conv USING (click_id)
GROUP BY clk.cuisine
ORDER BY conv_rate DESC
LIMIT 1;

-- Q9: After launch, is AOV different at restaurants that ran Boost?
WITH boost_rest AS (
  SELECT DISTINCT restaurant_id FROM read_csv_auto('campaigns.csv')
),
launch AS (
  SELECT MIN(CAST(start_date AS DATE)) AS launch_date FROM read_csv_auto('campaigns.csv')
)
SELECT CASE WHEN b.restaurant_id IS NOT NULL THEN 'Boost' ELSE 'Non-Boost' END AS cohort,
       ROUND(AVG(o.items_value_inr), 2) AS post_launch_aov
FROM read_csv_auto('orders.csv') o
CROSS JOIN launch
LEFT JOIN boost_rest b ON o.restaurant_id = b.restaurant_id
WHERE lower(o.status) IN ('completed', 'delivered')
  AND CAST(o.order_ts AS DATE) >= launch.launch_date
GROUP BY 1;

-- Q10: Which week had the lowest GMV in Kolkata, and by how much did it fall?
WITH weekly AS (
  SELECT strftime(CAST(order_ts AS DATE), '%G-W%V') AS iso_week,
         SUM(items_value_inr) AS gmv
  FROM read_csv_auto('orders.csv')
  WHERE city = 'Kolkata' AND lower(status) IN ('completed', 'delivered')
  GROUP BY 1
),
diffs AS (
  SELECT iso_week,
         gmv,
         gmv - LAG(gmv) OVER (ORDER BY iso_week) AS abs_change_vs_prev_week,
         (gmv - LAG(gmv) OVER (ORDER BY iso_week)) * 100.0 / NULLIF(LAG(gmv) OVER (ORDER BY iso_week), 0) AS pct_change
  FROM weekly
)
SELECT * FROM diffs ORDER BY gmv ASC LIMIT 1;

-- Q11: Share of orders cancelled and share failed at payment
SELECT
  ROUND(SUM(CASE WHEN lower(status) LIKE '%cancel%' THEN 1 ELSE 0 END) * 1.0 / COUNT(*), 6) AS cancel_share,
  ROUND(SUM(CASE WHEN lower(status) LIKE '%fail%' OR lower(status) LIKE '%payment%' THEN 1 ELSE 0 END) * 1.0 / COUNT(*), 6) AS payment_fail_share
FROM read_csv_auto('orders.csv');

-- Q12: Which restaurant spent the most on Boost, and how much?
SELECT k.restaurant_id, r.name, ROUND(SUM(k.cost_inr), 2) AS total_spend
FROM read_csv_auto('ad_clicks.csv') k
LEFT JOIN read_csv_auto('restaurants.csv') r USING (restaurant_id)
GROUP BY 1, 2
ORDER BY total_spend DESC
LIMIT 1;

-- Q13: Share of all ad spend from the top 10% of advertisers
WITH spend_by_rest AS (
  SELECT restaurant_id, SUM(cost_inr) AS spend
  FROM read_csv_auto('ad_clicks.csv')
  GROUP BY restaurant_id
),
ranked AS (
  SELECT restaurant_id, spend, NTILE(10) OVER (ORDER BY spend DESC) AS decile
  FROM spend_by_rest
)
SELECT ROUND(
  SUM(CASE WHEN decile = 1 THEN spend ELSE 0 END) * 1.0 / NULLIF(SUM(spend), 0),
  6
) AS top_10pct_share
FROM ranked;

-- Q14: All-India GMV change in Week 21 vs Week 20
WITH wk AS (
  SELECT CAST(strftime(CAST(order_ts AS DATE), '%V') AS INT) AS wk_num,
         SUM(items_value_inr) AS gmv
  FROM read_csv_auto('orders.csv')
  WHERE lower(status) IN ('completed', 'delivered')
  GROUP BY 1
)
SELECT w21.gmv AS week_21_gmv,
       w20.gmv AS week_20_gmv,
       w21.gmv - w20.gmv AS abs_diff,
       ROUND((w21.gmv - w20.gmv) * 100.0 / NULLIF(w20.gmv, 0), 2) AS pct_diff
FROM wk w21
JOIN wk w20 ON w21.wk_num = 21 AND w20.wk_num = 20;

-- Q15: Distinct customers who clicked an ad and then ordered from that restaurant
SELECT COUNT(DISTINCT k.customer_id) AS distinct_customers
FROM read_csv_auto('ad_clicks.csv') k
JOIN read_csv_auto('orders.csv') o
  ON k.restaurant_id = o.restaurant_id
 AND k.customer_id = o.customer_id
 AND lower(o.status) IN ('completed', 'delivered')
 AND CAST(o.order_ts AS TIMESTAMP) >= CAST(k.click_ts AS TIMESTAMP)
 AND CAST(o.order_ts AS TIMESTAMP) <= CAST(k.click_ts AS TIMESTAMP) + INTERVAL '7 days';