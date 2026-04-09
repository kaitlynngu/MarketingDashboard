"""
analysis.py
-----------
Core analytical layer for the Marketing Analytics Dashboard.

Modules:
  - SQLQueryRunner      : runs SQL views, returns DataFrames
  - CohortAnalyzer      : monthly cohort retention matrices
  - AttributionModel    : last-touch and linear attribution
  - ChurnScorer         : rule-based churn risk scoring
  - ChannelOptimizer    : budget efficiency and ROI ranking
"""

import sqlite3
import warnings
import numpy as np
import pandas as pd
from pathlib import Path

warnings.filterwarnings("ignore")

DB_PATH  = Path(__file__).parent / "data" / "marketing.db"
SQL_PATH = Path(__file__).parent / "sql" / "queries.sql"


# ── SQL Runner ────────────────────────────────────────────────────────────────

class SQLQueryRunner:
    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
        self._init_views()

    def _init_views(self):
        sql_text = SQL_PATH.read_text()
        con = sqlite3.connect(self.db_path)
        current = []
        for line in sql_text.splitlines():
            stripped = line.strip()
            if stripped.startswith("--"):
                continue
            current.append(line)
            if stripped.endswith(";"):
                stmt = "\n".join(current).strip().rstrip(";")
                if stmt:
                    try:
                        con.execute(stmt)
                    except sqlite3.Error:
                        pass
                current = []
        con.commit()
        con.close()

    def query(self, sql: str) -> pd.DataFrame:
        con = sqlite3.connect(self.db_path)
        df  = pd.read_sql_query(sql, con)
        con.close()
        return df

    def get_cac(self)           -> pd.DataFrame:
        return self.query("SELECT * FROM v_cac_by_channel")
    def get_ltv(self)           -> pd.DataFrame:
        return self.query("SELECT * FROM v_ltv_by_channel")
    def get_payback(self)       -> pd.DataFrame:
        return self.query("SELECT * FROM v_payback_period")
    def get_funnel(self)        -> pd.DataFrame:
        return self.query("SELECT * FROM v_funnel_by_channel")
    def get_cohort_retention(self) -> pd.DataFrame:
        return self.query("SELECT * FROM v_cohort_retention")
    def get_crm_engagement(self)-> pd.DataFrame:
        return self.query("SELECT * FROM v_crm_engagement")
    def get_mrr_growth(self)    -> pd.DataFrame:
        return self.query("SELECT * FROM v_mrr_growth")
    def get_scorecard(self)     -> pd.DataFrame:
        return self.query("SELECT * FROM v_channel_scorecard")
    def get_customers(self)     -> pd.DataFrame:
        return self.query("SELECT * FROM customers")
    def get_revenue(self)       -> pd.DataFrame:
        return self.query("SELECT * FROM revenue")


# ── Cohort Analyzer ───────────────────────────────────────────────────────────

class CohortAnalyzer:
    """
    Builds a monthly cohort retention matrix.

    For each signup cohort (month), tracks what % of customers
    remain active at months 0, 1, 2, ... N after signup.
    """

    def build_retention_matrix(self, customers: pd.DataFrame,
                                max_periods: int = 12) -> pd.DataFrame:
        df = customers.copy()
        df["signup_date"] = pd.to_datetime(df["signup_date"])
        df["churn_date"]  = pd.to_datetime(df["churn_date"])
        df["cohort_month"] = df["signup_date"].dt.to_period("M")

        rows = []
        for cohort, grp in df.groupby("cohort_month"):
            n = len(grp)
            for period in range(max_periods + 1):
                cutoff_days = period * 30
                still_active = grp[
                    grp["churn_date"].isna() |
                    ((grp["churn_date"] - grp["signup_date"]).dt.days >= cutoff_days)
                ]
                rows.append({
                    "cohort"       : str(cohort),
                    "period_months": period,
                    "cohort_size"  : n,
                    "active"       : len(still_active),
                    "retention_pct": round(len(still_active) / n * 100, 1),
                })

        matrix_df = pd.DataFrame(rows)
        return matrix_df

    def pivot_matrix(self, matrix_df: pd.DataFrame) -> pd.DataFrame:
        """Return retention % as cohort × period pivot table."""
        return matrix_df.pivot(
            index="cohort", columns="period_months", values="retention_pct"
        )

    def avg_retention_curve(self, matrix_df: pd.DataFrame) -> pd.DataFrame:
        """Average retention % across all cohorts at each period."""
        return (matrix_df.groupby("period_months")["retention_pct"]
                .mean().round(1).reset_index()
                .rename(columns={"retention_pct": "avg_retention_pct"}))


# ── Attribution Model ─────────────────────────────────────────────────────────

class AttributionModel:
    """
    Simple attribution models for paid channel revenue.

    last_touch  : 100% of credit to acquisition channel
    linear      : equal credit split across all channels proportionally
                  (approximated here using channel revenue share)
    """

    def last_touch_attribution(self, customers: pd.DataFrame,
                                revenue: pd.DataFrame) -> pd.DataFrame:
        """Revenue attributed to each channel via last-touch (acquisition channel)."""
        # revenue already contains channel and plan columns
        attr = (
            revenue.groupby("channel")
            .agg(total_revenue=("mrr", "sum"),
                 n_customers=("customer_id", "nunique"),
                 avg_mrr=("mrr", "mean"))
            .reset_index()
            .round(2)
        )
        total = attr["total_revenue"].sum()
        attr["revenue_share_pct"] = (attr["total_revenue"] / total * 100).round(1)
        return attr.sort_values("total_revenue", ascending=False)

    def channel_roi(self, customers: pd.DataFrame, revenue: pd.DataFrame,
                    spend: pd.DataFrame) -> pd.DataFrame:
        """
        ROI per paid channel:
          ROI = (attributed revenue - total spend) / total spend * 100
        """
        attribution = self.last_touch_attribution(customers, revenue)
        total_spend = (spend.groupby("channel")["spend"]
                       .sum().reset_index()
                       .rename(columns={"spend": "total_spend"}))

        roi_df = attribution.merge(total_spend, on="channel", how="left")
        roi_df["total_spend"]  = roi_df["total_spend"].fillna(0)
        roi_df["roi_pct"] = (
            (roi_df["total_revenue"] - roi_df["total_spend"]) /
            roi_df["total_spend"].replace(0, np.nan) * 100
        ).round(1)
        roi_df["roas"] = (
            roi_df["total_revenue"] / roi_df["total_spend"].replace(0, np.nan)
        ).round(2)
        return roi_df.sort_values("roas", ascending=False).round(2)


# ── Churn Scorer ──────────────────────────────────────────────────────────────

class ChurnScorer:
    """
    Rule-based churn risk scoring for active customers.

    Risk factors (additive score 0-100):
      - Plan type          : free=40pts, core=15pts, premium=5pts
      - Days since signup  : <30 days = 20pts (new user risk)
      - Low engagement     : few CRM events = up to 20pts
      - No revenue         : free plan with no upgrade signal = 20pts
    """

    def score(self, customers: pd.DataFrame,
              events: pd.DataFrame) -> pd.DataFrame:
        active = customers[customers["is_churned"] == 0].copy()
        active["signup_date"] = pd.to_datetime(active["signup_date"])

        # Days since signup (reference: end of data window)
        ref_date = pd.Timestamp("2024-12-31")
        active["days_active"] = (ref_date - active["signup_date"]).dt.days

        # Event count per customer
        evt_counts = (events.groupby("customer_id")["event_type"]
                      .count().reset_index()
                      .rename(columns={"event_type": "n_events"}))
        active = active.merge(evt_counts, on="customer_id", how="left")
        active["n_events"] = active["n_events"].fillna(0)

        # Scoring
        plan_score = active["plan"].map({"free": 40, "core": 15, "premium": 5})
        new_user_score = np.where(active["days_active"] < 30, 20, 0)
        low_eng_score  = np.where(active["n_events"] < 3, 20,
                         np.where(active["n_events"] < 10, 10, 0))
        free_score     = np.where(active["plan"] == "free", 20, 0)

        active["churn_risk_score"] = (plan_score + new_user_score +
                                       low_eng_score + free_score).clip(0, 100)

        active["risk_segment"] = pd.cut(
            active["churn_risk_score"],
            bins=[0, 30, 60, 100],
            labels=["Low Risk", "Medium Risk", "High Risk"],
            include_lowest=True
        )

        return (active[["customer_id", "channel", "plan", "days_active",
                         "n_events", "churn_risk_score", "risk_segment"]]
                .sort_values("churn_risk_score", ascending=False))


# ── Channel Optimizer ─────────────────────────────────────────────────────────

class ChannelOptimizer:
    """
    Ranks channels by efficiency and recommends budget reallocation.
    Uses LTV:CAC ratio and payback period as primary signals.
    """

    def rank_channels(self, scorecard: pd.DataFrame) -> pd.DataFrame:
        df = scorecard.copy()
        df["efficiency_rank"] = df["ltv_cac_ratio"].rank(ascending=False).astype(int)
        df["recommendation"] = df["ltv_cac_ratio"].apply(
            lambda x: "Scale Up"     if x >= 3.0 else
                      "Maintain"     if x >= 1.5 else
                      "Optimize"     if x >= 0.8 else
                      "Review / Cut"
        )
        return df.sort_values("efficiency_rank")

    def budget_reallocation(self, scorecard: pd.DataFrame,
                             total_budget: float = 200_000) -> pd.DataFrame:
        """
        Suggest budget allocation proportional to LTV:CAC ratio
        for paid channels only.
        """
        paid = scorecard[scorecard["avg_cac"] > 0].copy()
        paid["weight"]            = paid["ltv_cac_ratio"] / paid["ltv_cac_ratio"].sum()
        paid["suggested_budget"]  = (paid["weight"] * total_budget).round(0)
        paid["budget_share_pct"]  = (paid["weight"] * 100).round(1)
        return paid[["channel", "ltv_cac_ratio", "weight",
                     "suggested_budget", "budget_share_pct"]].sort_values(
            "suggested_budget", ascending=False)


# ── Convenience loaders ───────────────────────────────────────────────────────

def load_tables() -> dict:
    con = sqlite3.connect(DB_PATH)
    tables = {}
    for tbl in ["customers", "revenue", "crm_events",
                "registrations", "channel_spend"]:
        tables[tbl] = pd.read_sql_query(f"SELECT * FROM {tbl}", con)
    con.close()
    return tables


if __name__ == "__main__":
    runner = SQLQueryRunner()
    print("Channel scorecard:")
    print(runner.get_scorecard().to_string(index=False))
    print("\nPayback period:")
    print(runner.get_payback().to_string(index=False))
