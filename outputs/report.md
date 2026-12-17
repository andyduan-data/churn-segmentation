# Customer churn and segmentation report

_Written by: template (set GEMINI_API_KEY to draft with Gemini)_

## Summary
- Cleaned 1,067,371 transaction rows; 25.2% were missing a customer ID or duplicated. 776,577 rows and 5,852 customers remain.
- United Kingdom accounts for 83.71% of revenue.
- High-value regulars are 19.0% of customers and 71.6% of revenue.
- The at-risk mid-value segment (25.1% of customers, 18.5% of revenue) last bought a median 157 days ago.
- The churn model scores 73.7% accuracy against a 56.5% baseline (ROC AUC 0.8019). Strongest predictors: orders and days_since_last_purchase.

## Recommendations
1. Send a time-limited discount to the 875 high-value and mid-value customers the model now scores above 50% churn risk (lifetime spend 1,567,967).
2. Trigger a win-back email once a mid-value customer goes 78 days without an order, half the at-risk segment's median gap of 157 days.
3. Protect the high-value regulars with account-style service rather than discounts: they already buy often, so discounts mostly cut margin.
