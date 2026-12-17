"""K-means segmentation on RFM features. Picks k from silhouette, reports every k tried."""
import json
import duckdb
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

SEED = 42
con = duckdb.connect("outputs/retail.duckdb")
rfm = con.sql("select * from customer_rfm order by customer_id").df()

# RFM is heavily right-skewed: log-transform, then standardize.
X = np.column_stack([np.log1p(rfm.recency_days), np.log1p(rfm.frequency), np.log1p(rfm.monetary)])
X = StandardScaler().fit_transform(X)

scores = {}
for k in range(2, 9):
    km = KMeans(n_clusters=k, n_init=20, random_state=SEED).fit(X)
    scores[k] = {"silhouette": round(float(silhouette_score(X, km.labels_, sample_size=None)), 4),
                 "inertia": round(float(km.inertia_), 1)}
print("k  silhouette  inertia")
for k, s in scores.items():
    print(k, s["silhouette"], s["inertia"])

if __name__ == "__main__":
    import sys
    K = int(sys.argv[1]) if len(sys.argv) > 1 else max(scores, key=lambda k: scores[k]["silhouette"])
    km = KMeans(n_clusters=K, n_init=20, random_state=SEED).fit(X)
    rfm["cluster"] = km.labels_
    summary = (rfm.groupby("cluster")
               .agg(customers=("customer_id", "size"), median_recency=("recency_days", "median"),
                    median_frequency=("frequency", "median"), median_monetary=("monetary", "median"),
                    revenue=("monetary", "sum"))
               .assign(pct_customers=lambda d: 100 * d.customers / d.customers.sum(),
                       pct_revenue=lambda d: 100 * d.revenue / d.revenue.sum()))
    print(f"\nk={K}\n", summary.round(1).to_string())
    rfm.to_csv("outputs/segments_raw.csv", index=False)
    json.dump({"k": K, "scores": scores}, open("outputs/k_selection.json", "w"), indent=2)

    # Name clusters from their profile, by rule rather than by hand, so a rerun stays consistent.
    s = summary.copy()
    names = {}
    names[s.median_monetary.idxmax()] = "High-value regulars"
    names[s.median_recency.idxmax()] = "Lapsed one-timers"
    rest = s.drop(index=list(names)).sort_values("median_recency")
    if len(rest) == 2:
        names[rest.index[0]] = "Recent light buyers"
        names[rest.index[1]] = "At-risk mid-value"
    rfm["segment"] = rfm.cluster.map(names).fillna(rfm.cluster.astype(str))
    summary["segment"] = summary.index.map(names)
    rfm.to_csv("outputs/segments.csv", index=False)
    summary.round(2).reset_index().to_csv("outputs/segment_summary.csv", index=False)
    print(summary[["segment", "customers", "pct_customers", "pct_revenue"]].round(1).to_string())
