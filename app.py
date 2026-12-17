"""Streamlit dashboard: run with  .venv/bin/streamlit run app.py"""
import json
import duckdb
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="Customer churn and segmentation", layout="wide")
con = duckdb.connect("outputs/retail.duckdb", read_only=True)
seg = pd.read_csv("outputs/segment_summary.csv")
scores = pd.read_csv("outputs/churn_scores.csv")
churn = json.load(open("outputs/churn_results.json"))
facts = json.load(open("outputs/report_facts.json"))
ORDER = ["High-value regulars", "At-risk mid-value", "Recent light buyers", "Lapsed one-timers"]
COLORS = dict(zip(ORDER, ["#2a6f97", "#d1495b", "#8ab17d", "#9a9a9a"]))

st.title("Customer churn and segmentation")
st.caption(f"UCI Online Retail II, {facts['raw_rows']:,} raw rows, {facts['customers']:,} customers, 2009-12 to 2011-12")

c = st.columns(4)
c[0].metric("Rows missing or duplicated", f"{facts['pct_missing_or_duplicate']}%")
hv = seg[seg.segment == "High-value regulars"].iloc[0]
c[1].metric("High-value regulars: % of customers", f"{hv.pct_customers:.1f}%", f"{hv.pct_revenue:.1f}% of revenue", delta_color="off")
c[2].metric("Churn model accuracy", f"{100*churn['accuracy']:.1f}%", f"{100*(churn['accuracy']-churn['baseline_accuracy']):+.1f} pts vs baseline")
c[3].metric("Valuable customers at risk now", f"{facts['valuable_customers_now_at_risk']:,}")

st.subheader("Segments")
long = seg.melt(id_vars="segment", value_vars=["pct_customers", "pct_revenue"], var_name="share", value_name="pct")
long["share"] = long.share.map({"pct_customers": "% of customers", "pct_revenue": "% of revenue"})
l, r = st.columns([3, 2])
l.plotly_chart(px.bar(long, x="segment", y="pct", color="share", barmode="group",
                      category_orders={"segment": ORDER}, labels={"pct": "%", "segment": ""},
                      color_discrete_sequence=["#b8c4cc", "#2a6f97"]), use_container_width=True)
r.dataframe(seg.set_index("segment").loc[ORDER, ["customers", "median_recency", "median_frequency",
            "median_monetary", "pct_revenue"]].round(1), use_container_width=True)

st.subheader("Spending profile")
l, r = st.columns(2)
month = con.sql("select * from profile_month").df()
month = month[month.month < month.month.max()]  # last month is partial
l.plotly_chart(px.line(month, x="month", y="revenue", title="Monthly revenue (last partial month dropped)"),
               use_container_width=True)
country = con.sql("select * from profile_country limit 10").df()
r.plotly_chart(px.bar(country, x="pct_revenue", y="country", orientation="h", title="Revenue share by country, top 10",
                      labels={"pct_revenue": "% of revenue", "country": ""}).update_yaxes(autorange="reversed"),
               use_container_width=True)

st.subheader("Churn model")
st.write(f"Logistic regression. Features from purchases up to {churn['cutoff']}; churned = no purchase in the next "
         f"{churn['window_days']} days. Test accuracy {100*churn['accuracy']:.1f}% vs {100*churn['baseline_accuracy']:.1f}% "
         f"for '{churn['baseline_rule']}'; ROC AUC {churn['roc_auc']}.")
coef = pd.DataFrame(churn["coefficients"].items(), columns=["feature", "coefficient"])
l, r = st.columns(2)
l.plotly_chart(px.bar(coef.iloc[::-1], x="coefficient", y="feature", orientation="h",
                      title="Standardized coefficients (positive = more likely to churn)",
                      color=coef.iloc[::-1].coefficient > 0, color_discrete_map={True: "#d1495b", False: "#2a6f97"})
               .update_layout(showlegend=False), use_container_width=True)
r.plotly_chart(px.histogram(scores, x="churn_probability", color="segment", nbins=40, category_orders={"segment": ORDER},
                            color_discrete_map=COLORS, title="Current churn risk by segment"), use_container_width=True)

st.subheader("Discount target list")
target = (scores[scores.segment.isin(ORDER[:2]) & (scores.churn_probability >= 0.5)]
          .sort_values("total_spend", ascending=False)
          [["customer_id", "segment", "churn_probability", "days_since_last_purchase", "orders", "total_spend"]])
st.dataframe(target.round(2), use_container_width=True, hide_index=True)

st.subheader("Report")
st.markdown(open("outputs/report.md").read().split("\n", 2)[2])
