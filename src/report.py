"""Write the analysis summary and recommendations.

With GEMINI_API_KEY set, the numbers are sent to Gemini, which drafts the summary from them.
Without a key, a fixed template writes the same summary from the same numbers, so the
pipeline always runs. Only aggregate figures are sent: no customer IDs, no transactions.
"""
import json
import os
import urllib.request

import duckdb
import pandas as pd

con = duckdb.connect("outputs/retail.duckdb")
audit = dict(con.execute("select step, n_rows from clean_audit").fetchall())
seg = pd.read_csv("outputs/segment_summary.csv")
churn = json.load(open("outputs/churn_results.json"))
scores = pd.read_csv("outputs/churn_scores.csv")
top_country = con.execute("select country, pct_revenue from profile_country limit 1").fetchall()[0]

at_risk = scores[(scores.segment.isin(["At-risk mid-value", "High-value regulars"]))
                 & (scores.churn_probability >= 0.5)]
facts = {
    "raw_rows": audit["raw rows"],
    "pct_missing_or_duplicate": round(100 * audit["missing OR duplicate"] / audit["raw rows"], 1),
    "clean_rows": audit["clean rows kept"],
    "customers": int(seg.customers.sum()),
    "top_country": top_country[0], "top_country_pct_revenue": top_country[1],
    "segments": seg[["segment", "customers", "pct_customers", "pct_revenue",
                     "median_recency", "median_frequency", "median_monetary"]]
                .round(1).to_dict("records"),
    "churn": {k: churn[k] for k in ["accuracy", "baseline_accuracy", "roc_auc", "churn_rate",
                                    "window_days", "coefficients"]},
    "valuable_customers_now_at_risk": int(len(at_risk)),
    "their_lifetime_spend": round(float(at_risk.total_spend.sum()), 0),
}

def template(f):
    hv = next(s for s in f["segments"] if s["segment"] == "High-value regulars")
    ar = next(s for s in f["segments"] if s["segment"] == "At-risk mid-value")
    c = f["churn"]
    top2 = list(c["coefficients"])[:2]
    return f"""## Summary
- Cleaned {f['raw_rows']:,} transaction rows; {f['pct_missing_or_duplicate']}% were missing a customer ID or duplicated. {f['clean_rows']:,} rows and {f['customers']:,} customers remain.
- {f['top_country']} accounts for {f['top_country_pct_revenue']}% of revenue.
- High-value regulars are {hv['pct_customers']}% of customers and {hv['pct_revenue']}% of revenue.
- The at-risk mid-value segment ({ar['pct_customers']}% of customers, {ar['pct_revenue']}% of revenue) last bought a median {ar['median_recency']:.0f} days ago.
- The churn model scores {100*c['accuracy']:.1f}% accuracy against a {100*c['baseline_accuracy']:.1f}% baseline (ROC AUC {c['roc_auc']}). Strongest predictors: {top2[0]} and {top2[1]}.

## Recommendations
1. Send a time-limited discount to the {f['valuable_customers_now_at_risk']:,} high-value and mid-value customers the model now scores above 50% churn risk (lifetime spend {f['their_lifetime_spend']:,.0f}).
2. Trigger a win-back email once a mid-value customer goes {ar['median_recency']/2:.0f} days without an order, half the at-risk segment's median gap of {ar['median_recency']:.0f} days.
3. Protect the high-value regulars with account-style service rather than discounts: they already buy often, so discounts mostly cut margin.
"""

def gemini(f):
    model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
    prompt = ("You are writing a short business report for a retailer. Using ONLY the figures in this "
              "JSON, write a '## Summary' section of 5 bullets and a '## Recommendations' section of "
              "3 numbered, specific actions. Do not invent any figure that is not in the JSON.\n\n"
              + json.dumps(f, indent=1))
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        data=json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode(),
        headers={"Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"]})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)["candidates"][0]["content"]["parts"][0]["text"]

if os.environ.get("GEMINI_API_KEY"):
    body, source = gemini(facts), f"Gemini ({os.environ.get('GEMINI_MODEL', 'gemini-2.5-flash')})"
else:
    body, source = template(facts), "template (set GEMINI_API_KEY to draft with Gemini)"
open("outputs/report.md", "w").write(f"# Customer churn and segmentation report\n\n_Written by: {source}_\n\n{body}")
json.dump(facts, open("outputs/report_facts.json", "w"), indent=2, default=str)
print(open("outputs/report.md").read())
