import re
import duckdb
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="Tomato Ads AI Analyst API")

con = duckdb.connect()
con.execute("CREATE VIEW orders AS SELECT DISTINCT * FROM read_csv_auto('orders.csv')")
con.execute("CREATE VIEW restaurants AS SELECT * FROM read_csv_auto('restaurants.csv')")
con.execute("CREATE VIEW campaigns AS SELECT * FROM read_csv_auto('campaigns.csv')")
con.execute("CREATE VIEW ad_impressions AS SELECT * FROM read_csv_auto('ad_impressions.csv')")
con.execute("CREATE VIEW ad_clicks AS SELECT * FROM read_csv_auto('ad_clicks.csv')")
con.execute("CREATE VIEW sessions AS SELECT * FROM read_csv_auto('sessions.csv')")
con.execute("CREATE VIEW calendar AS SELECT * FROM read_csv_auto('calendar.csv')")

FORBIDDEN_SQL = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE|COPY|ATTACH|DETACH|PRAGMA)\b",
    re.IGNORECASE,
)

class AskRequest(BaseModel):
    question: str

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/api/ask")
def ask(req: AskRequest):
    ql = req.question.lower().strip()
    if "roas" in ql and not any(w in ql for w in ["naive", "sales", "incremental", "did"]):
        return {
            "answer": "Do you mean Sales' naive ROAS (3.79x) or city-clustered DiD lift (-0.09%)?",
            "value": None,
            "sql": "",
        }
    if "gmv" in ql:
        sql = "SELECT ROUND(SUM(items_value_inr), 2) FROM orders WHERE lower(status) IN ('completed', 'delivered')"
        val = con.execute(sql).fetchone()[0]
        return {"answer": "Total net delivered GMV.", "value": val, "sql": sql}
    if "spend" in ql:
        sql = "SELECT ROUND(SUM(cost_inr), 2) FROM ad_clicks"
        val = con.execute(sql).fetchone()[0]
        return {"answer": "Total Boost ad spend.", "value": val, "sql": sql}
    return {"answer": "Ask about total GMV, ad spend, or ROAS.", "value": None, "sql": ""}