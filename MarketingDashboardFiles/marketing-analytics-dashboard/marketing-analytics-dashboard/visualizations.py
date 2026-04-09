"""
visualizations.py
-----------------
All charts for the Marketing Analytics Dashboard.

Charts:
  1. Acquisition funnel by channel (stacked bar)
  2. CAC trend over time by channel (line)
  3. LTV:CAC ratio by channel (bar)
  4. Cohort retention heatmap
  5. Average retention curve
  6. MRR growth over time
  7. CRM engagement rates (email open / click / push) by plan
  8. Channel efficiency scorecard (bubble chart)
"""

import warnings
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import seaborn as sns
from pathlib import Path

warnings.filterwarnings("ignore")

OUT_DIR = Path(__file__).parent / "visualizations"
OUT_DIR.mkdir(exist_ok=True)

CHANNEL_COLORS = {
    "meta_paid"  : "#1877F2",
    "google_paid": "#EA4335",
    "affiliate"  : "#F9AB00",
    "ctv"        : "#9C27B0",
    "organic"    : "#34A853",
    "referral"   : "#00ACC1",
}

PLAN_COLORS = {
    "free"   : "#90A4AE",
    "core"   : "#42A5F5",
    "premium": "#AB47BC",
}

plt.rcParams.update({
    "font.family"      : "DejaVu Sans",
    "axes.spines.top"  : False,
    "axes.spines.right": False,
    "axes.grid"        : True,
    "grid.alpha"       : 0.3,
    "figure.dpi"       : 120,
})


def save(fig, name):
    path = OUT_DIR / f"{name}.png"
    fig.savefig(path, bbox_inches="tight", dpi=150)
    plt.close(fig)
    print(f"  Saved → {path.name}")


# ── Chart 1: Acquisition Funnel ───────────────────────────────────────────────

def plot_acquisition_funnel(funnel_df: pd.DataFrame):
    """Horizontal funnel showing conversion steps per channel."""
    steps = ["total_impressions", "total_landing_visits",
             "total_started_reg", "total_completed_reg", "total_activated"]
    labels = ["Impressions", "Landing Visits", "Started Reg",
              "Completed Reg", "Activated"]

    fig, axes = plt.subplots(2, 3, figsize=(16, 9))
    axes = axes.flatten()

    channels = funnel_df["channel"].tolist()
    for i, (ax, row) in enumerate(zip(axes[:len(channels)],
                                       funnel_df.itertuples())):
        values = [getattr(row, s) for s in steps]
        pcts   = [100] + [round(v / values[0] * 100, 1) for v in values[1:]]
        color  = CHANNEL_COLORS.get(row.channel, "#999")

        bars = ax.barh(labels[::-1], values[::-1],
                       color=color, alpha=0.80, edgecolor="white")
        for bar, pct in zip(bars, pcts[::-1]):
            ax.text(bar.get_width() * 0.02, bar.get_y() + bar.get_height() / 2,
                    f"{pct:.0f}%", va="center", fontsize=8, color="white",
                    fontweight="bold")

        ax.set_title(row.channel.replace("_", " ").title(),
                     fontsize=10, fontweight="bold",
                     color=color)
        ax.set_xlabel("Users", fontsize=8)
        ax.xaxis.set_major_formatter(mticker.FuncFormatter(
            lambda x, _: f"{x/1000:.0f}K" if x >= 1000 else str(int(x))))

    # Hide unused subplot
    if len(channels) < len(axes):
        for ax in axes[len(channels):]:
            ax.set_visible(False)

    fig.suptitle("Registration Funnel by Acquisition Channel\n"
                 "Impressions → Activated Accounts",
                 fontsize=13, fontweight="bold", y=1.01)
    fig.tight_layout()
    save(fig, "01_acquisition_funnel")


# ── Chart 2: CAC Trend Over Time ──────────────────────────────────────────────

def plot_cac_trend(cac_df: pd.DataFrame):
    """Monthly CAC trend for each paid channel."""
    paid = cac_df[cac_df["cac"].notna() &
                  ~cac_df["channel"].isin(["organic", "referral"])]

    fig, ax = plt.subplots(figsize=(12, 5))
    for channel, grp in paid.groupby("channel"):
        grp = grp.sort_values("month")
        ax.plot(grp["month"], grp["cac"],
                label=channel.replace("_", " ").title(),
                color=CHANNEL_COLORS.get(channel, "#999"),
                linewidth=2, marker="o", markersize=3)

    # Annotate Q4 seasonality
    ax.axvspan("2023-10", "2023-12", alpha=0.08, color="#FF9800",
               label="Q4 spend surge")
    ax.axvspan("2024-10", "2024-12", alpha=0.08, color="#FF9800")

    ax.set_title("Customer Acquisition Cost (CAC) by Paid Channel — Monthly Trend",
                 fontsize=12, fontweight="bold", pad=10)
    ax.set_xlabel("Month")
    ax.set_ylabel("CAC ($)")
    ax.legend(fontsize=9)
    tick_step = max(1, len(paid["month"].unique()) // 12)
    months = sorted(paid["month"].unique())
    ax.set_xticks(months[::tick_step])
    ax.set_xticklabels(months[::tick_step], rotation=45, ha="right", fontsize=8)
    fig.tight_layout()
    save(fig, "02_cac_trend")


# ── Chart 3: LTV:CAC Ratio ────────────────────────────────────────────────────

def plot_ltv_cac(ltv_df: pd.DataFrame):
    """Grouped bar: LTV vs CAC per channel, with ratio annotation."""
    paid = ltv_df[~ltv_df["channel"].isin(["organic", "referral"])]
    summary = (paid.groupby("channel")
               [["avg_ltv", "avg_cac", "ltv_cac_ratio"]]
               .mean().reset_index().sort_values("ltv_cac_ratio", ascending=False))

    x = np.arange(len(summary))
    w = 0.35
    fig, ax = plt.subplots(figsize=(10, 5))

    bars_ltv = ax.bar(x - w/2, summary["avg_ltv"], w,
                      label="Avg LTV ($)", color="#42A5F5", alpha=0.85)
    bars_cac = ax.bar(x + w/2, summary["avg_cac"], w,
                      label="Avg CAC ($)", color="#EF5350", alpha=0.85)

    for bar, ratio in zip(bars_ltv, summary["ltv_cac_ratio"]):
        ax.text(bar.get_x() + bar.get_width() / 2,
                bar.get_height() + 1,
                f"LTV:CAC\n{ratio:.1f}x",
                ha="center", va="bottom", fontsize=7.5, color="#1565C0",
                fontweight="bold")

    ax.axhline(0, color="#999", lw=0.8)
    ax.set_xticks(x)
    ax.set_xticklabels([c.replace("_", " ").title()
                        for c in summary["channel"]], fontsize=9)
    ax.set_ylabel("$ Value")
    ax.set_title("LTV vs CAC by Paid Channel\n"
                 "Target LTV:CAC ratio ≥ 3x for healthy unit economics",
                 fontsize=11, fontweight="bold", pad=10)
    ax.legend(fontsize=9)
    fig.tight_layout()
    save(fig, "03_ltv_cac_ratio")


# ── Chart 4: Cohort Retention Heatmap ────────────────────────────────────────

def plot_cohort_heatmap(matrix_df: pd.DataFrame):
    """Heatmap of monthly cohort retention %."""
    from analysis import CohortAnalyzer
    analyzer = CohortAnalyzer()
    pivot = analyzer.pivot_matrix(matrix_df)

    # Keep last 18 cohorts for readability
    pivot = pivot.tail(18)

    fig, ax = plt.subplots(figsize=(14, 7))
    sns.heatmap(
        pivot, ax=ax,
        cmap="YlGn", vmin=0, vmax=100,
        annot=True, fmt=".0f", annot_kws={"size": 7},
        linewidths=0.3, linecolor="#eee",
        cbar_kws={"label": "Retention %", "shrink": 0.6},
    )
    ax.set_title("Monthly Cohort Retention Heatmap\n"
                 "Rows = signup month cohort  |  Columns = months since signup",
                 fontsize=11, fontweight="bold", pad=10)
    ax.set_xlabel("Months Since Signup")
    ax.set_ylabel("Signup Cohort")
    plt.yticks(rotation=0, fontsize=8)
    plt.xticks(fontsize=8)
    fig.tight_layout()
    save(fig, "04_cohort_retention_heatmap")


# ── Chart 5: Retention Curve ──────────────────────────────────────────────────

def plot_retention_curve(matrix_df: pd.DataFrame):
    """Average retention curve + retention by plan."""
    from analysis import CohortAnalyzer, load_tables
    analyzer = CohortAnalyzer()
    avg_curve = analyzer.avg_retention_curve(matrix_df)

    tables = load_tables()
    customers = tables["customers"]

    fig, axes = plt.subplots(1, 2, figsize=(14, 5))

    # Left: overall avg curve
    ax = axes[0]
    ax.plot(avg_curve["period_months"], avg_curve["avg_retention_pct"],
            color="#1565C0", linewidth=2.5, marker="o", markersize=4)
    ax.fill_between(avg_curve["period_months"],
                    avg_curve["avg_retention_pct"], alpha=0.15, color="#1565C0")
    ax.set_title("Average Retention Curve\n(All Cohorts)", fontweight="bold")
    ax.set_xlabel("Months Since Signup")
    ax.set_ylabel("Avg Retention %")
    ax.set_ylim(0, 105)

    # Right: retention by plan
    ax2 = axes[1]
    for plan in ["free", "core", "premium"]:
        plan_custs = customers[customers["plan"] == plan]
        plan_matrix = analyzer.build_retention_matrix(plan_custs, max_periods=12)
        plan_curve  = analyzer.avg_retention_curve(plan_matrix)
        ax2.plot(plan_curve["period_months"], plan_curve["avg_retention_pct"],
                 label=plan.title(), color=PLAN_COLORS[plan],
                 linewidth=2.5, marker="o", markersize=4)

    ax2.set_title("Retention by Plan\n(Free vs Core vs Premium)", fontweight="bold")
    ax2.set_xlabel("Months Since Signup")
    ax2.set_ylabel("Avg Retention %")
    ax2.set_ylim(0, 105)
    ax2.legend(fontsize=9)

    fig.suptitle("Customer Retention Analysis", fontsize=13,
                 fontweight="bold", y=1.01)
    fig.tight_layout()
    save(fig, "05_retention_curves")


# ── Chart 6: MRR Growth ───────────────────────────────────────────────────────

def plot_mrr_growth(mrr_df: pd.DataFrame):
    """MRR over time with MoM growth rate overlay."""
    mrr_df = mrr_df.sort_values("month")

    fig, ax1 = plt.subplots(figsize=(13, 5))
    ax2 = ax1.twinx()

    ax1.bar(range(len(mrr_df)), mrr_df["mrr"] / 1000,
            color="#42A5F5", alpha=0.7, label="MRR ($K)")
    ax2.plot(range(len(mrr_df)), mrr_df["mom_growth_pct"],
             color="#E53935", linewidth=2, marker="o",
             markersize=3, label="MoM Growth %")
    ax2.axhline(0, color="#999", lw=0.8, ls="--")

    tick_step = max(1, len(mrr_df) // 12)
    ax1.set_xticks(range(0, len(mrr_df), tick_step))
    ax1.set_xticklabels(mrr_df["month"].iloc[::tick_step],
                        rotation=45, ha="right", fontsize=8)
    ax1.set_ylabel("MRR ($K)", color="#1565C0")
    ax2.set_ylabel("MoM Growth %", color="#E53935")
    ax1.set_title("Monthly Recurring Revenue (MRR) and Month-over-Month Growth",
                  fontsize=12, fontweight="bold", pad=10)

    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, fontsize=9, loc="upper left")
    fig.tight_layout()
    save(fig, "06_mrr_growth")


# ── Chart 7: CRM Engagement ───────────────────────────────────────────────────

def plot_crm_engagement(engagement_df: pd.DataFrame):
    """Email open rate, click rate, and push open rate by plan."""
    by_plan = (engagement_df.groupby("plan")
               [["email_open_rate_pct", "email_click_rate_pct", "push_open_rate_pct"]]
               .mean().round(1).reset_index())

    x = np.arange(len(by_plan))
    w = 0.25
    fig, ax = plt.subplots(figsize=(9, 5))

    ax.bar(x - w,   by_plan["email_open_rate_pct"],  w,
           label="Email Open Rate",  color="#42A5F5", alpha=0.85)
    ax.bar(x,       by_plan["email_click_rate_pct"], w,
           label="Email Click Rate", color="#1565C0", alpha=0.85)
    ax.bar(x + w,   by_plan["push_open_rate_pct"],   w,
           label="Push Open Rate",   color="#AB47BC", alpha=0.85)

    for bars in ax.containers:
        ax.bar_label(bars, fmt="%.1f%%", fontsize=7.5, padding=2)

    ax.set_xticks(x)
    ax.set_xticklabels([p.title() for p in by_plan["plan"]], fontsize=10)
    ax.set_ylabel("Rate (%)")
    ax.set_title("CRM Engagement Rates by Plan\nEmail Open, Click, and Push Open Rates",
                 fontsize=11, fontweight="bold", pad=10)
    ax.legend(fontsize=9)
    ax.set_ylim(0, by_plan[["email_open_rate_pct","email_click_rate_pct",
                              "push_open_rate_pct"]].max().max() * 1.25)
    fig.tight_layout()
    save(fig, "07_crm_engagement")


# ── Chart 8: Channel Efficiency Bubble ───────────────────────────────────────

def plot_channel_efficiency(scorecard_df: pd.DataFrame):
    """Bubble chart: funnel conversion vs LTV:CAC, sized by total acquisitions."""
    df = scorecard_df.copy()
    paid = df[df["avg_cac"] > 0]

    fig, ax = plt.subplots(figsize=(10, 6))

    for _, row in paid.iterrows():
        color = CHANNEL_COLORS.get(row["channel"], "#999")
        size  = row["total_acquisitions"] / 10
        ax.scatter(row["funnel_conv_pct"], row["ltv_cac_ratio"],
                   s=size, color=color, alpha=0.80,
                   edgecolors="white", linewidth=1.5)
        ax.annotate(row["channel"].replace("_", " ").title(),
                    (row["funnel_conv_pct"], row["ltv_cac_ratio"]),
                    fontsize=9, xytext=(6, 4), textcoords="offset points",
                    color=color, fontweight="bold")

    ax.axhline(3.0, color="#E53935", lw=1, ls="--", alpha=0.6,
               label="LTV:CAC = 3x target")
    ax.set_xlabel("Overall Funnel Conversion Rate (%)", fontsize=10)
    ax.set_ylabel("LTV : CAC Ratio", fontsize=10)
    ax.set_title("Channel Efficiency — Funnel Conversion vs LTV:CAC\n"
                 "Bubble size = total activated customers",
                 fontsize=11, fontweight="bold", pad=10)
    ax.legend(fontsize=9)
    fig.tight_layout()
    save(fig, "08_channel_efficiency_bubble")


# ── Main ──────────────────────────────────────────────────────────────────────

def generate_all_charts(funnel_df, cac_df, ltv_df, cohort_matrix,
                         mrr_df, engagement_df, scorecard_df):
    print("Generating visualizations ...")
    plot_acquisition_funnel(funnel_df)
    plot_cac_trend(cac_df)
    plot_ltv_cac(ltv_df)
    plot_cohort_heatmap(cohort_matrix)
    plot_retention_curve(cohort_matrix)
    plot_mrr_growth(mrr_df)
    plot_crm_engagement(engagement_df)
    plot_channel_efficiency(scorecard_df)
    print(f"\nAll charts saved to: {OUT_DIR}")


if __name__ == "__main__":
    from analysis import (SQLQueryRunner, CohortAnalyzer, load_tables)

    runner   = SQLQueryRunner()
    tables   = load_tables()
    analyzer = CohortAnalyzer()

    cohort_matrix = analyzer.build_retention_matrix(tables["customers"])

    generate_all_charts(
        funnel_df     = runner.get_funnel(),
        cac_df        = runner.get_cac(),
        ltv_df        = runner.get_ltv(),
        cohort_matrix = cohort_matrix,
        mrr_df        = runner.get_mrr_growth(),
        engagement_df = runner.get_crm_engagement(),
        scorecard_df  = runner.get_scorecard(),
    )
