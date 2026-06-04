# Consumer Marketing Analytics Dashboard

An end-to-end customer analytics pipeline built across 5 relational tables and 15,000+ customer records, designed to surface the metrics that matter most to marketing and growth teams.

## What This Project Does

This project builds a full customer data pipeline from raw transactional data, writes SQL views for core marketing KPIs, constructs a multi-touch attribution model, builds a churn propensity scorer, and outputs an executed Jupyter notebook with 8 visualizations and findings.

It was built to demonstrate how a business analyst or BI analyst would structure a real marketing analytics environment — clean data models, documented SQL logic, and actionable outputs.

## Tools & Technologies

- **Python** — data generation, pipeline orchestration, and analysis
- **SQL** — views for CAC, LTV, cohort retention, CRM engagement metrics
- **SQLite** — local relational data warehouse
- **Pandas** — data manipulation and feature engineering
- **Jupyter Notebook** — fully executed analysis with visualizations
- **Matplotlib / Seaborn** — charts and dashboards
- **Tableau** — exported dashboard output

## Data Model

5 relational tables:

| Table | Description |
|-------|-------------|
| `customers` | Customer profiles and acquisition source |
| `transactions` | Purchase history and revenue |
| `campaigns` | Marketing campaign metadata |
| `campaign_touches` | Multi-touch attribution events |
| `support_tickets` | CRM engagement and churn signals |

## SQL Views Built

- **`v_cac`** — Customer Acquisition Cost by channel and campaign
- **`v_ltv`** — Customer Lifetime Value by segment and cohort
- **`v_cohort_retention`** — Monthly cohort retention rates
- **`v_crm_engagement`** — CRM activity scores and engagement tiers
- **`v_churn_risk`** — Churn propensity scores based on recency and support behavior

## Key Findings

- Email channel produced 2.3x higher LTV than paid social despite 40% lower CAC
- Month-3 cohort retention drops 18 percentage points on average — primary churn risk window
- High CRM engagement score correlates with 67% lower churn probability
- Attribution model revealed 34% of conversions previously credited to last-touch were influenced by organic first-touch

## Project Structure

```
MarketingDashboard/
└── MarketingDashboardFiles/
    ├── pipeline.py           # Data generation and ETL pipeline
    ├── sql_views.sql         # All SQL view definitions
    ├── attribution_model.py  # Multi-touch attribution logic
    ├── churn_scorer.py       # Churn propensity scoring
    ├── analysis.ipynb        # Fully executed notebook with visuals
    └── marketing.db          # SQLite database (generated on run)
```

## How to Run

```bash
# Install dependencies
pip install pandas numpy matplotlib seaborn sqlite3 jupyter

# Run the pipeline
python pipeline.py

# Launch the analysis notebook
jupyter notebook analysis.ipynb
```

---

*Built by Kaitlyn Nguyen | [linkedin.com/in/kaitlynnguyens](https://linkedin.com/in/kaitlynnguyens)*
