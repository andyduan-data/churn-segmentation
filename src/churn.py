"""Churn model with a time-based split, so no future information leaks into the features.

Features: every transaction up to CUTOFF (90 days before the last date in the data).
Label: churned = 1 if the customer made no purchase in the 90 days after CUTOFF.
"""
import json
import duckdb
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

SEED, WINDOW = 42, 90
con = duckdb.connect("outputs/retail.duckdb")
end = con.execute("select max(invoice_date) from transactions").fetchall()[0][0]
cutoff = end - pd.Timedelta(days=WINDOW)

FEATURES = ["days_since_last_purchase", "orders", "total_spend", "avg_order_value",
            "tenure_days", "distinct_products", "returned_value_share", "is_uk"]

def features_at(as_of):
    return con.execute("""
        WITH t AS (SELECT * FROM transactions WHERE invoice_date <= $as_of),
             c AS (SELECT customer_id, SUM(cancelled_value) AS returned
                   FROM cancellations WHERE invoice_date <= $as_of GROUP BY 1)
        SELECT t.customer_id,
               DATE_DIFF('day', MAX(invoice_date), $as_of)         AS days_since_last_purchase,
               COUNT(DISTINCT invoice)                              AS orders,
               SUM(revenue)                                         AS total_spend,
               SUM(revenue) / COUNT(DISTINCT invoice)               AS avg_order_value,
               DATE_DIFF('day', MIN(invoice_date), $as_of)          AS tenure_days,
               COUNT(DISTINCT stock_code)                           AS distinct_products,
               COALESCE(ANY_VALUE(c.returned), 0) / SUM(revenue)    AS returned_value_share,
               (ANY_VALUE(country) = 'United Kingdom')::INT         AS is_uk
        FROM t LEFT JOIN c USING (customer_id) GROUP BY t.customer_id ORDER BY t.customer_id""",
        {"as_of": as_of}).df()

df = features_at(cutoff)
active_after = con.execute("SELECT DISTINCT customer_id FROM transactions WHERE invoice_date > $c",
                           {"c": cutoff}).df().customer_id
df["churned"] = (~df.customer_id.isin(active_after)).astype(int)

X = df[FEATURES].copy()
for col in ["orders", "total_spend", "avg_order_value", "distinct_products", "days_since_last_purchase"]:
    X[col] = np.log1p(X[col].clip(lower=0))          # tame the skew; coefficients stay comparable
y = df.churned
X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.25, stratify=y, random_state=SEED)

model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000)).fit(X_tr, y_tr)
pred = model.predict(X_te)
majority = int(y_tr.mode()[0])
results = {
    "cutoff": str(cutoff.date()), "end": str(end.date()), "window_days": WINDOW,
    "customers": int(len(df)), "churn_rate": round(float(y.mean()), 4),
    "test_size": int(len(y_te)),
    "accuracy": round(float(accuracy_score(y_te, pred)), 4),
    "baseline_accuracy": round(float((y_te == majority).mean()), 4),
    "baseline_rule": f"always predict {'churned' if majority else 'retained'}",
    "roc_auc": round(float(roc_auc_score(y_te, model.predict_proba(X_te)[:, 1])), 4),
    "coefficients": dict(sorted(
        zip(FEATURES, model[-1].coef_[0].round(3).tolist()), key=lambda kv: -abs(kv[1]))),
}
print(json.dumps(results, indent=2))
print(classification_report(y_te, pred, target_names=["retained", "churned"]))
json.dump(results, open("outputs/churn_results.json", "w"), indent=2)

# Score every customer as of the last date in the data: who is likely to churn next?
now = features_at(end)
Xn = now[FEATURES].copy()
for col in ["orders", "total_spend", "avg_order_value", "distinct_products", "days_since_last_purchase"]:
    Xn[col] = np.log1p(Xn[col].clip(lower=0))
now["churn_probability"] = model.predict_proba(Xn)[:, 1].round(4)
seg = pd.read_csv("outputs/segments.csv")[["customer_id", "segment"]]
now.merge(seg, on="customer_id").to_csv("outputs/churn_scores.csv", index=False)
