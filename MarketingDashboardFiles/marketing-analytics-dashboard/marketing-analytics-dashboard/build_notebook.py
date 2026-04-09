"""
build_notebook.py — generates notebooks/analysis.ipynb
"""
import nbformat as nbf
from pathlib import Path

nb  = nbf.v4.new_notebook()
OUT = Path(__file__).parent / "notebooks" / "analysis.ipynb"
OUT.parent.mkdir(exist_ok=True)

def md(text):   return nbf.v4.new_markdown_cell(text)
def code(text): return nbf.v4.new_code_cell(text)

nb.cells = [

md("""# 📊 Consumer Marketing Analytics Dashboard
### Customer Acquisition, Lifecycle & CRM Analysis — Fintech App (2023–2024)

**Author:** Kaitlyn Nguyen  
**Stack:** Python · SQL · SQLite · pandas · scikit-learn · matplotlib · seaborn  

---

This notebook walks through a full marketing analytics workflow:

1. Data overview & database schema  
2. Registration funnel analysis by channel  
3. CAC trends over time  
4. LTV:CAC ratio and unit economics  
5. Cohort retention analysis  
6. MRR growth and subscriber trends  
7. CRM engagement rates (email, push, in-app)  
8. Channel efficiency scorecard  
9. Churn risk scoring  
10. Attribution modeling and channel ROI  
11. Budget reallocation recommendations  
12. Tableau export  

> **To reproduce:** run `python generate_data.py` then open this notebook.
"""),

md("## 0. Setup"),
code("""\
import sys, warnings
sys.path.insert(0, '..')
warnings.filterwarnings('ignore')

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

from analysis import (
    SQLQueryRunner, CohortAnalyzer, AttributionModel,
    ChurnScorer, ChannelOptimizer, load_tables
)
from visualizations import generate_all_charts

runner  = SQLQueryRunner()
tables  = load_tables()

customers     = tables["customers"]
revenue       = tables["revenue"]
events        = tables["crm_events"]
registrations = tables["registrations"]
spend         = tables["channel_spend"]

print(f"Customers  : {len(customers):,}")
print(f"Revenue rows: {len(revenue):,}")
print(f"CRM events : {len(events):,}")
print(f"Reg funnel : {len(registrations):,} weekly rows")
print(f"Spend rows : {len(spend):,}")
display(customers.head(4))
"""),

md("---\n## 1. Registration Funnel by Channel\n\nHow do users move from impression to activated account across each acquisition channel?"),
code("""\
funnel = runner.get_funnel()
display(funnel.style
    .background_gradient(subset=["overall_conv_pct"], cmap="Greens")
    .format({
        "total_impressions": "{:,.0f}",
        "total_activated"  : "{:,.0f}",
        "imp_to_landing_pct": "{:.2f}%",
        "landing_to_start_pct": "{:.1f}%",
        "start_to_complete_pct": "{:.1f}%",
        "complete_to_activate_pct": "{:.1f}%",
        "overall_conv_pct": "{:.3f}%",
    })
    .set_caption("Registration Funnel Conversion by Channel"))
"""),
code("""\
from visualizations import plot_acquisition_funnel
plot_acquisition_funnel(funnel)
"""),

md("---\n## 2. CAC Trends\n\nCustomer Acquisition Cost per channel over time. Q4 seasonality drives spend up — watch CAC closely during these periods."),
code("""\
cac = runner.get_cac()
# Summary stats per channel
display(
    cac[cac["cac"].notna()]
    .groupby("channel")["cac"]
    .agg(["mean","min","max","std"]).round(2)
    .style.background_gradient(subset=["mean"], cmap="RdYlGn_r")
    .set_caption("CAC Summary by Channel ($)")
)
"""),
code("""\
from visualizations import plot_cac_trend
plot_cac_trend(cac)
"""),

md("---\n## 3. LTV:CAC Ratio & Unit Economics\n\nThe industry benchmark for a healthy LTV:CAC ratio is **≥ 3x**. Below 1x means you are spending more to acquire a customer than they will ever return."),
code("""\
ltv = runner.get_ltv()
display(ltv.style
    .background_gradient(subset=["ltv_cac_ratio"], cmap="RdYlGn")
    .format({
        "avg_ltv": "${:.2f}", "avg_cac": "${:.2f}",
        "avg_net_value": "${:.2f}", "ltv_cac_ratio": "{:.2f}x"
    })
    .set_caption("LTV, CAC, and Net Value by Channel and Plan"))
"""),
code("""\
from visualizations import plot_ltv_cac
plot_ltv_cac(ltv)
"""),

md("---\n## 4. Payback Period\n\nHow many months does it take to recoup the acquisition cost? Healthy SaaS benchmark: **≤ 12 months**."),
code("""\
payback = runner.get_payback()
display(payback.style
    .background_gradient(subset=["payback_months"], cmap="RdYlGn_r")
    .format({"avg_cac": "${:.2f}", "avg_mrr": "${:.2f}",
             "payback_months": "{:.1f} mo"})
    .set_caption("Payback Period by Channel and Plan"))
"""),

md("---\n## 5. Cohort Retention Analysis\n\nCohort analysis answers the key question: **are we retaining the customers we acquire?** Each row is a monthly signup cohort; columns show % still active at month N."),
code("""\
analyzer     = CohortAnalyzer()
cohort_matrix= analyzer.build_retention_matrix(customers, max_periods=12)
avg_curve    = analyzer.avg_retention_curve(cohort_matrix)

print("Average retention by period (all cohorts):")
display(avg_curve.style
    .background_gradient(cmap="Greens")
    .format({"avg_retention_pct": "{:.1f}%"})
    .set_caption("Avg Retention % at Each Month Post-Signup"))
"""),
code("""\
from visualizations import plot_cohort_heatmap, plot_retention_curve
plot_cohort_heatmap(cohort_matrix)
plot_retention_curve(cohort_matrix)
"""),
code("""\
# Retention by channel
print("M3 retention by acquisition channel:")
display(
    cohort_matrix[cohort_matrix["period_months"] == 3]
    .merge(customers[["customer_id","channel"]], how="left",
           left_on="cohort", right_on="signup_month")
    .groupby("channel")["retention_pct"].mean().round(1)
    .sort_values(ascending=False)
    .to_frame()
    .style.background_gradient(cmap="Greens")
    .format("{:.1f}%")
    .set_caption("Average 3-Month Retention by Channel")
)
"""),

md("---\n## 6. MRR Growth\n\nMonthly Recurring Revenue trend and month-over-month growth rate."),
code("""\
mrr = runner.get_mrr_growth()
print(f"Total MRR (latest month): ${mrr.iloc[-1]['mrr']:,.0f}")
print(f"MoM growth (latest):      {mrr.iloc[-1]['mom_growth_pct']:.1f}%")
print(f"Peak MRR month:           {mrr.loc[mrr['mrr'].idxmax(), 'month']}")
display(mrr.tail(6).style
    .background_gradient(subset=["mrr"], cmap="Blues")
    .format({"mrr": "${:,.0f}", "mom_growth_pct": "{:.1f}%"})
    .set_caption("Recent MRR Trend"))
"""),
code("""\
from visualizations import plot_mrr_growth
plot_mrr_growth(mrr)
"""),

md("---\n## 7. CRM Engagement Rates\n\nEmail open rate, click rate, and push open rate segmented by plan. Higher-plan users tend to be more engaged — this informs campaign targeting and lifecycle strategy."),
code("""\
engagement = runner.get_crm_engagement()
by_plan = (engagement.groupby("plan")
           [["email_open_rate_pct","email_click_rate_pct","push_open_rate_pct"]]
           .mean().round(1))
display(by_plan.style
    .background_gradient(cmap="Blues")
    .format("{:.1f}%")
    .set_caption("CRM Engagement Rates by Plan"))
"""),
code("""\
from visualizations import plot_crm_engagement
plot_crm_engagement(engagement)
"""),

md("---\n## 8. Channel Efficiency Scorecard\n\nCombines CAC, LTV, funnel conversion, and email engagement into a single ranking."),
code("""\
scorecard = runner.get_scorecard()
optimizer = ChannelOptimizer()
ranked    = optimizer.rank_channels(scorecard)

display(ranked[["channel","avg_cac","avg_ltv","ltv_cac_ratio",
                "funnel_conv_pct","efficiency_rank","recommendation"]]
    .style
    .background_gradient(subset=["ltv_cac_ratio"], cmap="RdYlGn")
    .format({"avg_cac":"${:.2f}","avg_ltv":"${:.2f}",
             "ltv_cac_ratio":"{:.2f}x","funnel_conv_pct":"{:.3f}%"})
    .set_caption("Channel Efficiency Scorecard"))
"""),
code("""\
from visualizations import plot_channel_efficiency
plot_channel_efficiency(scorecard)
"""),

md("---\n## 9. Churn Risk Scoring\n\nRule-based scoring for active customers. High-risk customers are candidates for re-engagement campaigns."),
code("""\
scorer     = ChurnScorer()
churn_df   = scorer.score(customers, events)

print("Churn risk distribution:")
display(churn_df["risk_segment"].value_counts().rename_axis("Segment")
    .reset_index(name="Count")
    .style.background_gradient(subset=["Count"], cmap="Reds")
    .set_caption("Active Customer Churn Risk Segments"))

print("\\nTop 10 highest-risk active customers:")
display(churn_df.head(10).style
    .background_gradient(subset=["churn_risk_score"], cmap="Reds")
    .set_caption("High Risk Customers — Re-engagement Candidates"))
"""),

md("---\n## 10. Attribution Modeling & Channel ROI"),
code("""\
attributor = AttributionModel()
attr       = attributor.last_touch_attribution(customers, revenue)

display(attr.style
    .background_gradient(subset=["total_revenue"], cmap="Blues")
    .format({"total_revenue":"${:,.0f}","avg_mrr":"${:.2f}",
             "revenue_share_pct":"{:.1f}%"})
    .set_caption("Last-Touch Revenue Attribution by Channel"))
"""),
code("""\
roi_df = attributor.channel_roi(customers, revenue, spend)
display(roi_df[["channel","total_revenue","total_spend","roi_pct","roas"]]
    .style
    .background_gradient(subset=["roas"], cmap="RdYlGn")
    .format({"total_revenue":"${:,.0f}","total_spend":"${:,.0f}",
             "roi_pct":"{:.1f}%","roas":"{:.2f}x"})
    .set_caption("Channel ROI and ROAS (Return on Ad Spend)"))
"""),

md("---\n## 11. Budget Reallocation Recommendation"),
code("""\
realloc = optimizer.budget_reallocation(scorecard, total_budget=200_000)
display(realloc.style
    .background_gradient(subset=["suggested_budget"], cmap="Greens")
    .format({"ltv_cac_ratio":"{:.2f}x","suggested_budget":"${:,.0f}",
             "budget_share_pct":"{:.1f}%"})
    .set_caption("Suggested Budget Allocation ($200K total) Based on LTV:CAC Efficiency"))

print("\\nKey insight: Affiliate and Meta Paid offer the best LTV:CAC efficiency")
print("among paid channels and should receive the largest budget share.")
"""),

md("---\n## 12. Tableau Export"),
code("""\
# Merge all key metrics into one flat Tableau-ready CSV
churn_scores = scorer.score(customers, events)[
    ["customer_id","churn_risk_score","risk_segment"]
]
tableau_df = (
    customers
    .merge(churn_scores, on="customer_id", how="left")
    .merge(
        revenue.groupby("customer_id")["mrr"]
        .sum().reset_index().rename(columns={"mrr":"total_revenue"}),
        on="customer_id", how="left"
    )
)
tableau_df["total_revenue"] = tableau_df["total_revenue"].fillna(0).round(2)

out = "../data/processed/tableau_export.csv"
tableau_df.to_csv(out, index=False)
print(f"Tableau export saved: {out}")
print(f"Shape: {tableau_df.shape}")
display(tableau_df.head(4))
"""),

md("""---
## Summary of Key Findings

| Metric | Finding |
|--------|---------|
| **Best LTV:CAC channel** | Affiliate (lowest CAC, solid LTV) |
| **Best funnel conversion** | Google Paid and Organic |
| **Fastest payback** | Affiliate + Premium plan (2.8 months) |
| **Highest churn risk** | Free-plan new users (<30 days) |
| **Strongest CRM engagement** | Referral channel customers |
| **MRR trend** | Consistent growth with Q4 seasonality spikes |
| **Budget recommendation** | Shift budget toward Affiliate and Meta; review CTV (>12mo payback on Core plan) |

---
*Synthetic data generated to mirror real consumer fintech marketing analytics workflows.*
"""),
]

nb.metadata = {
    "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
    "language_info": {"name": "python", "version": "3.11.0"}
}

OUT.write_text(nbf.writes(nb))
print(f"Notebook written → {OUT}  ({len(nb.cells)} cells)")
