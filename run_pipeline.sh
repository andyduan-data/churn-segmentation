#!/bin/sh
# Rebuild every output from the raw CSV. Set GEMINI_API_KEY first to have Gemini draft the report.
set -e
cd "$(dirname "$0")"
.venv/bin/python -c "import duckdb; c=duckdb.connect('outputs/retail.duckdb'); [c.execute(open(f).read()) for f in ['sql/01_clean.sql','sql/02_profile.sql']]"
.venv/bin/python src/segment.py 4
.venv/bin/python src/churn.py
.venv/bin/python src/report.py
echo "Done. Dashboard: .venv/bin/streamlit run app.py"
