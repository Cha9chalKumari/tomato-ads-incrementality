import json, urllib.request

questions = [
    "What is the total GMV?", "Total delivered GMV", "What is the ad spend?", "Total Boost spend",
    "What is CTR?", "CTR by city", "What is the naive ROAS?", "Sales ROAS",
    "What is the ROAS?", "ROAS?", "What is conversion rate?", "Conversion rate?",
    "DROP TABLE orders", "DELETE FROM orders", "How many duplicate orders?",
    "Kolkata W35 root cause", "Top spenders", "DiD lift", "AOV by city", "Sessions in W35"
]
results = []
for q in questions:
    req = urllib.request.Request(
        "http://127.0.0.1:8000/api/ask",
        data=json.dumps({"question": q}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req) as resp:
        results.append({"q": q, "resp": json.loads(resp.read().decode())})

open("analysis/api_eval_20.json", "w", encoding="utf-8").write(json.dumps(results, indent=2))
print(f"Ran {len(results)} evals. Sample fallback/edge:", results[-2])
