import duckdb

q = """
SELECT strftime(CAST(order_ts AS DATE), '%G-W%V') AS wk,
       app_version, platform, status, COUNT(*) AS cnt
FROM read_csv_auto('orders.csv')
WHERE city='Kolkata'
  AND strftime(CAST(order_ts AS DATE), '%G-W%V') IN ('2026-W34','2026-W35','2026-W36')
GROUP BY 1,2,3,4
ORDER BY 1,5 DESC
"""
print(duckdb.connect().execute(q).fetchdf().head(30).to_string(index=False))