SELECT 'dup_orders' AS test_name, COUNT(*) - COUNT(DISTINCT order_id) AS failures FROM read_csv_auto('orders.csv');
SELECT 'null_order_id' AS test_name, COUNT(*) AS failures FROM read_csv_auto('orders.csv') WHERE order_id IS NULL;
SELECT 'dup_restaurants' AS test_name, COUNT(*) - COUNT(DISTINCT restaurant_id) AS failures FROM read_csv_auto('restaurants.csv');
SELECT 'dup_campaigns' AS test_name, COUNT(*) - COUNT(DISTINCT campaign_id) AS failures FROM read_csv_auto('campaigns.csv');
SELECT 'dup_clicks' AS test_name, COUNT(*) - COUNT(DISTINCT click_id) AS failures FROM read_csv_auto('ad_clicks.csv');
SELECT 'orphan_order_rest' AS test_name, COUNT(*) AS failures FROM read_csv_auto('orders.csv') o LEFT JOIN read_csv_auto('restaurants.csv') r USING (restaurant_id) WHERE r.restaurant_id IS NULL;
SELECT 'orphan_click_rest' AS test_name, COUNT(*) AS failures FROM read_csv_auto('ad_clicks.csv') k LEFT JOIN read_csv_auto('restaurants.csv') r USING (restaurant_id) WHERE r.restaurant_id IS NULL;