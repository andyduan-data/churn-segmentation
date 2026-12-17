# Customer Churn & Segmentation Analysis

SQL cleaning and profiling, k-means customer segmentation, a logistic regression churn model,
a dashboard, and an LLM-drafted report, on real retail transactions.

Built December 2026.

## Data

[UCI Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii): 1,067,371
transaction lines from a UK online gift retailer, December 2009 to December 2011. Each line has
invoice, product, quantity, price, date, customer ID and country. The data has no age or
sales-channel fields, so spending is profiled by country, month and order size.

## Results

| Step | Result |
|---|---|
| Cleaning (SQL) | 25.2% of rows were missing a customer ID or were exact duplicates. After also dropping cancellations, non-positive prices and non-product codes: 776,577 rows, 5,852 customers. |
| Profiling (SQL) | United Kingdom is 83.7% of revenue. Orders of 2,000+ are 2.3% of orders but 24.2% of revenue. |
| Segmentation (k-means, k=4) | **High-value regulars are 19.0% of customers and 71.6% of revenue.** The others: at-risk mid-value (25.1% / 18.5%), recent light buyers (20.8% / 5.9%), lapsed one-timers (35.1% / 4.1%). |
| Churn model (logistic regression) | **73.7% test accuracy vs. a 56.5% baseline** (always predict "churned"), ROC AUC 0.80. Strongest predictors: number of orders (fewer = more likely to churn) and days since last purchase. |
| Recommendation | Targeted discount for the 875 high-value and mid-value customers currently scored above 50% churn risk. |

## Method notes

- **Duplicates and missing values** are counted per rule in the `clean_audit` table
  (`sql/01_clean.sql`), so every exclusion can be reported.
- **Choosing k.** Silhouette scores for k = 2..8 are saved in `outputs/k_selection.json`. k=2
  scores highest (0.44) but only separates active from lapsed customers. k=4 (0.37) scores
  higher than both k=3 and k=5, and it separates out an at-risk group that can be acted on.
- **Churn without leakage.** Features use only purchases up to 2011-09-10. The label is
  "no purchase in the following 90 days". The model is evaluated on a stratified 25% holdout.
- **Reproducible.** Fixed seeds and sorted inputs: two consecutive runs give byte-identical results.
- **Report.** `src/report.py` sends only aggregate figures (no customer IDs) to Gemini and asks
  it to draft the summary and recommendations without inventing figures. Without
  `GEMINI_API_KEY`, a template writes the same report from the same numbers.

## Run it

```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
# put online_retail_II.xlsx in data/raw/ and convert it to CSV once:
.venv/bin/python -c "import pandas as pd; pd.concat(pd.read_excel('data/raw/online_retail_II.xlsx', sheet_name=None, dtype={'Invoice':str,'StockCode':str}).values()).to_csv('data/raw/online_retail_ii.csv', index=False)"
./run_pipeline.sh                      # optional: export GEMINI_API_KEY=... first
.venv/bin/streamlit run app.py
```

## Layout

```
sql/01_clean.sql      cleaning rules + audit counts
sql/02_profile.sql    spend by country, month, order size; customer RFM table
src/segment.py        k-means, k selection, segment naming
src/churn.py          time-split churn model, current churn scores
src/report.py         Gemini (or template) summary and recommendations
app.py                Streamlit dashboard
outputs/              results (CSV/JSON/report.md)
```
