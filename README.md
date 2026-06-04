# 📊 Consumer Marketing Analytics Dashboard

**End-to-end marketing analytics pipeline — customer acquisition, lifecycle, CRM, and channel ROI for a consumer fintech app (2023–2024)**

---

## Overview

This project replicates the core analytical workflow of a marketing data analyst at a consumer fintech company: building data pipelines, writing SQL to compute key marketing metrics, analyzing customer cohorts and CRM engagement, modeling churn risk, and surfacing channel efficiency insights for stakeholders.

It covers 15,000 synthetic customers, 280,000+ CRM events, 24 months of revenue, and paid channel spend data across six acquisition channels.

**Stack:** Python · SQLite · SQL · pandas · matplotlib · seaborn · Tableau

---

## Project Structure

```
marketing-analytics-dashboard/
│
├── generate_data.py          # Synthetic data generator (15K customers, CRM events, spend)
├── analysis.py               # SQLQueryRunner, CohortAnalyzer, AttributionModel,
│                             #   ChurnScorer, ChannelOptimizer
├── visualizations.py         # 8 charts (funnel, CAC, LTV:CAC, cohort heatmap, MRR...)
├── build_notebook.py         # Programmatically generates the Jupyter notebook
│
├── sql/
│   └── queries.sql           # 8 SQL views: CAC, LTV, payback, funnel, cohort,
│                             #   CRM engagement, MRR growth, channel scorecard
│
├── data/
│   ├── raw/                  # Generated CSVs (customers, revenue, events, spend)
│   ├── processed/            # tableau_export.csv
│   └── marketing.db          # SQLite database (5 tables, indexed)
│
├── notebooks/
│   └── analysis.ipynb        # Fully executed Jupyter notebook
│
└── visualizations/           # Output charts (PNG)
    ├── 01_acquisition_funnel.png
    ├── 02_cac_trend.png
    ├── 03_ltv_cac_ratio.png
    ├── 04_cohort_retention_heatmap.png
    ├── 05_retention_curves.png
    ├── 06_mrr_growth.png
    ├── 07_crm_engagement.png
    └── 08_channel_efficiency_bubble.png
```

---

## Data

Synthetic data generated to mirror a real consumer fintech product (family banking app). All distributions are calibrated to realistic marketing benchmarks.

**Tables:**

| Table | Rows | Description |
|-------|------|-------------|
| `customers` | 15,000 | One row per user: channel, plan, CAC, churn date, state |
| `revenue` | ~124,000 | Monthly MRR per paying customer |
| `crm_events` | ~281,000 | Email, push, and in-app engagement events |
| `registrations` | 630 | Weekly funnel data: impressions → activated accounts |
| `channel_spend` | 420 | Weekly paid media spend by channel |

**Acquisition channels:** Meta Paid · Google Paid · Affiliate · CTV · Organic · Referral  
**Plans:** Free · Core ($4.99/mo) · Premium ($9.99/mo)

---

## Database Schema

```sql
customers        -- customer_id, signup_date, channel, plan, cac, is_churned, churn_date
revenue          -- customer_id, month, mrr, plan, channel
crm_events       -- customer_id, event_date, event_type, channel, plan
registrations    -- week, channel, impressions, landing_visits, started_reg,
                 --   completed_reg, activated
channel_spend    -- week, channel, spend, month

-- SQL Views (queries.sql)
v_cac_by_channel        -- Monthly CAC = spend / new customers, per channel
v_ltv_by_channel        -- Avg LTV, CAC, net value, LTV:CAC ratio by channel + plan
v_payback_period        -- Months to recoup CAC: CAC / avg MRR
v_funnel_by_channel     -- Step conversion rates: impressions → activated
v_cohort_retention      -- % retained at M1, M3, M6, M12 by signup cohort
v_crm_engagement        -- Email open/click rates, push open rate by plan + channel
v_mrr_growth            -- Monthly MRR with MoM growth rate
v_channel_scorecard     -- Combined efficiency view: CAC, LTV, funnel, engagement
```

---

## Analytical Modules

### `SQLQueryRunner`
Initializes all SQL views from `queries.sql` and exposes each as a named method returning a pandas DataFrame.

### `CohortAnalyzer`
Builds monthly cohort retention matrices. Tracks what % of each signup cohort remains active at 0–12 months post-signup. Supports segmentation by plan and channel.

### `AttributionModel`
Last-touch attribution: assigns 100% of revenue credit to the acquisition channel. Computes ROAS (Return on Ad Spend) and ROI per paid channel.

### `ChurnScorer`
Rule-based churn risk scoring (0–100) for active customers using plan type, tenure, and CRM engagement signals. Segments users into Low / Medium / High risk for re-engagement targeting.

### `ChannelOptimizer`
Ranks channels by LTV:CAC efficiency and generates budget reallocation suggestions proportional to each channel's return ratio.

---

## Key Metrics Covered

| Metric | Definition |
|--------|------------|
| **CAC** | Customer Acquisition Cost = spend ÷ new customers |
| **LTV** | Lifetime Value = total MRR generated per customer |
| **LTV:CAC** | Unit economics ratio — target ≥ 3x |
| **Payback Period** | Months to recoup CAC = CAC ÷ avg MRR |
| **ROAS** | Return on Ad Spend = attributed revenue ÷ spend |
| **Funnel CVR** | Overall conversion: impressions → activated accounts |
| **Cohort Retention** | % of signup cohort still active at month N |
| **Email Open Rate** | Opens ÷ sends per plan/channel segment |
| **Churn Risk Score** | 0–100 composite risk score for active customers |

---

## Key Findings

| Finding | Detail |
|---------|--------|
| **Best LTV:CAC** | Affiliate channel — lowest CAC ($28 avg), healthy LTV |
| **Fastest payback** | Affiliate + Premium plan: 2.8 months |
| **Highest churn risk** | Free-plan new users under 30 days tenure |
| **Strongest CRM engagement** | Referral customers — highest email open + click rates |
| **Budget recommendation** | Shift toward Affiliate and Meta Paid; CTV Core plan at 12+ month payback needs review |
| **Retention insight** | Premium plan retains significantly better than Free at every cohort period |

---

## Visualizations

| Chart | Description |
|-------|-------------|
| `01_acquisition_funnel` | Step-by-step funnel conversion for each channel |
| `02_cac_trend` | Monthly CAC trend with Q4 seasonality annotations |
| `03_ltv_cac_ratio` | LTV vs CAC grouped bar with ratio labels |
| `04_cohort_retention_heatmap` | Cohort × period retention heatmap |
| `05_retention_curves` | Avg retention curve + breakdown by plan |
| `06_mrr_growth` | MRR bar chart with MoM growth rate overlay |
| `07_crm_engagement` | Email open, click, push open rates by plan |
| `08_channel_efficiency_bubble` | Funnel CVR vs LTV:CAC bubble chart |

---

## Setup & Usage

```bash
git clone https://github.com/YOUR_USERNAME/marketing-analytics-dashboard
cd marketing-analytics-dashboard
pip install -r requirements.txt

# Generate data
python generate_data.py

# Run full analysis + charts
python visualizations.py

# Open notebook
jupyter notebook notebooks/analysis.ipynb
```

---

## Requirements

```
pandas>=2.0
numpy>=1.24
matplotlib>=3.7
seaborn>=0.12
nbformat>=5.9
```

---

## Skills Demonstrated

- **Marketing analytics:** CAC, LTV, ROAS, payback period, funnel conversion, cohort retention, CRM engagement rates
- **SQL:** Multi-table views, window functions (LAG for MoM growth), conditional aggregation for funnel steps
- **Python analytics:** Cohort analysis, churn scoring, attribution modeling, budget optimization
- **Data visualization:** Funnel charts, heatmaps, dual-axis MRR charts, bubble charts
- **Tableau-ready output:** Clean flat export with all metrics merged for dashboard building

---

*Synthetic data generated to mirror real consumer fintech marketing analytics workflows.*
