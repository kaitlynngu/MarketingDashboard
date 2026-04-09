"""
generate_data.py
----------------
Generates realistic synthetic marketing analytics data for a
consumer fintech app (modeled after family banking products).

Tables produced:
  - customers        : one row per user, acquisition channel, signup date, demographics
  - events           : CRM engagement events (email open/click, push, in-app)
  - channel_spend    : weekly paid marketing spend by channel
  - registrations    : funnel steps from landing page to activated account
  - revenue          : monthly subscription revenue per customer

Data covers 24 months (Jan 2023 - Dec 2024), ~15,000 customers.
"""

import numpy as np
import pandas as pd
import sqlite3
from pathlib import Path
from datetime import datetime, timedelta

np.random.seed(42)

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
RAW_DIR  = DATA_DIR / "raw"
PROC_DIR = DATA_DIR / "processed"
DB_PATH  = DATA_DIR / "marketing.db"

RAW_DIR.mkdir(parents=True, exist_ok=True)
PROC_DIR.mkdir(parents=True, exist_ok=True)

# ── Config ────────────────────────────────────────────────────────────────────

START_DATE   = datetime(2023, 1, 1)
END_DATE     = datetime(2024, 12, 31)
N_CUSTOMERS  = 15_000

CHANNELS = {
    # channel: (share, cac_mean, cac_std, ltv_multiplier, conv_rate)
    "meta_paid":    (0.32, 38,  12, 1.10, 0.048),
    "google_paid":  (0.22, 45,  15, 1.20, 0.062),
    "affiliate":    (0.15, 28,   8, 0.90, 0.035),
    "ctv":          (0.08, 62,  20, 1.15, 0.028),
    "organic":      (0.18,  0,   0, 1.30, 0.110),
    "referral":     (0.05, 12,   5, 1.40, 0.095),
}

PLANS = {
    "free":    (0.35, 0.00),
    "core":    (0.45, 4.99),
    "premium": (0.20, 9.99),
}

# ── Customers ─────────────────────────────────────────────────────────────────

def make_customers() -> pd.DataFrame:
    print("Generating customers ...")
    date_range = (END_DATE - START_DATE).days
    signup_days = np.random.exponential(scale=date_range / 3, size=N_CUSTOMERS)
    signup_days = np.clip(signup_days, 0, date_range).astype(int)
    signup_dates = [START_DATE + timedelta(days=int(d)) for d in signup_days]

    channels  = list(CHANNELS.keys())
    ch_shares = [CHANNELS[c][0] for c in channels]
    ch_assigned = np.random.choice(channels, size=N_CUSTOMERS, p=ch_shares)

    plans      = list(PLANS.keys())
    plan_probs = [PLANS[p][0] for p in plans]
    plan_assigned = np.random.choice(plans, size=N_CUSTOMERS, p=plan_probs)

    # CAC: 0 for organic/referral, sampled for paid
    cac_vals = []
    for ch in ch_assigned:
        m, s = CHANNELS[ch][1], CHANNELS[ch][2]
        cac_vals.append(round(max(0, np.random.normal(m, s)), 2))

    # Churn: higher for free, lower for premium; higher in first 3 months
    churn_base = {"free": 0.08, "core": 0.04, "premium": 0.02}
    is_churned = []
    churn_dates = []
    for i, (plan, sd) in enumerate(zip(plan_assigned, signup_dates)):
        p_churn = churn_base[plan]
        churned = np.random.random() < p_churn * 12  # annual churn
        is_churned.append(churned)
        if churned:
            max_days = max(15, min(365, (END_DATE - sd).days + 1))
            days_active = np.random.randint(14, max_days)
            churn_dates.append(sd + timedelta(days=days_active))
        else:
            churn_dates.append(None)

    # Kids count (family app context)
    kids = np.random.choice([1, 2, 3, 4], size=N_CUSTOMERS, p=[0.40, 0.35, 0.18, 0.07])

    df = pd.DataFrame({
        "customer_id"  : [f"C{i:06d}" for i in range(N_CUSTOMERS)],
        "signup_date"  : signup_dates,
        "channel"      : ch_assigned,
        "plan"         : plan_assigned,
        "cac"          : cac_vals,
        "kids_count"   : kids,
        "is_churned"   : is_churned,
        "churn_date"   : churn_dates,
        "state"        : np.random.choice(
            ["CA","TX","FL","NY","WA","IL","GA","NC","OH","PA"],
            size=N_CUSTOMERS,
            p=[0.15,0.13,0.11,0.10,0.07,0.07,0.07,0.07,0.07,0.16]
        ),
    })
    df["signup_date"] = pd.to_datetime(df["signup_date"])
    df["churn_date"]  = pd.to_datetime(df["churn_date"])
    df["signup_month"] = df["signup_date"].dt.to_period("M").astype(str)
    df["signup_cohort"] = df["signup_date"].dt.to_period("Q").astype(str)
    print(f"  {len(df):,} customers across {df['channel'].nunique()} channels")
    return df


# ── Revenue ───────────────────────────────────────────────────────────────────

def make_revenue(customers: pd.DataFrame) -> pd.DataFrame:
    print("Generating revenue ...")
    rows = []
    plan_prices = {p: PLANS[p][1] for p in PLANS}

    for _, cust in customers.iterrows():
        price = plan_prices[cust["plan"]]
        if price == 0:
            continue
        sd = cust["signup_date"]
        ed = cust["churn_date"] if pd.notna(cust["churn_date"]) else END_DATE
        month = sd.to_period("M")
        end_m = pd.Period(ed, "M")
        while month <= end_m and month <= pd.Period(END_DATE, "M"):
            # Add slight MRR noise
            mrr = round(price * np.random.uniform(0.97, 1.03), 2)
            rows.append({
                "customer_id": cust["customer_id"],
                "month"      : str(month),
                "mrr"        : mrr,
                "plan"       : cust["plan"],
                "channel"    : cust["channel"],
            })
            month += 1

    df = pd.DataFrame(rows)
    print(f"  {len(df):,} revenue rows")
    return df


# ── CRM Events ────────────────────────────────────────────────────────────────

def make_events(customers: pd.DataFrame) -> pd.DataFrame:
    print("Generating CRM events ...")
    event_types = ["email_sent", "email_open", "email_click",
                   "push_sent", "push_open", "in_app_view", "in_app_click"]
    rows = []

    # Sample 8k customers for event data (performance)
    sample = customers.sample(8000, random_state=42)

    for _, cust in sample.iterrows():
        sd = cust["signup_date"]
        ed = cust["churn_date"] if pd.notna(cust["churn_date"]) else END_DATE
        days_active = max(1, (ed - sd).days)
        n_events = np.random.poisson(lam=max(1, days_active / 7))

        for _ in range(min(n_events, 60)):
            evt_day  = sd + timedelta(days=np.random.randint(0, days_active))
            evt_type = np.random.choice(event_types,
                p=[0.20, 0.12, 0.06, 0.20, 0.14, 0.18, 0.10])
            rows.append({
                "customer_id": cust["customer_id"],
                "event_date" : evt_day.date(),
                "event_type" : evt_type,
                "channel"    : cust["channel"],
                "plan"       : cust["plan"],
            })

    df = pd.DataFrame(rows)
    df["event_date"] = pd.to_datetime(df["event_date"])
    df["event_month"] = df["event_date"].dt.to_period("M").astype(str)
    print(f"  {len(df):,} CRM events")
    return df


# ── Registration Funnel ───────────────────────────────────────────────────────

def make_registrations() -> pd.DataFrame:
    print("Generating registration funnel ...")
    rows = []
    # Weekly data across 2 years
    weeks = pd.date_range(START_DATE, END_DATE, freq="W")

    for week in weeks:
        for channel, (share, _, _, _, conv_rate) in CHANNELS.items():
            if channel in ("organic", "referral"):
                impressions = int(np.random.normal(8000 * share, 800))
            else:
                impressions = int(np.random.normal(25000 * share, 2500))

            impressions  = max(100, impressions)
            landing_visits = int(impressions * np.random.uniform(0.04, 0.08))
            started_reg  = int(landing_visits * np.random.uniform(0.30, 0.50))
            completed_reg= int(started_reg    * np.random.uniform(0.55, 0.75))
            activated    = int(completed_reg  * np.random.uniform(0.70, 0.90))

            rows.append({
                "week"          : week.date(),
                "channel"       : channel,
                "impressions"   : impressions,
                "landing_visits": landing_visits,
                "started_reg"   : started_reg,
                "completed_reg" : completed_reg,
                "activated"     : activated,
            })

    df = pd.DataFrame(rows)
    df["week"] = pd.to_datetime(df["week"])
    df["month"] = df["week"].dt.to_period("M").astype(str)
    print(f"  {len(df):,} funnel rows")
    return df


# ── Channel Spend ─────────────────────────────────────────────────────────────

def make_channel_spend() -> pd.DataFrame:
    print("Generating channel spend ...")
    rows = []
    weeks = pd.date_range(START_DATE, END_DATE, freq="W")
    paid_channels = ["meta_paid", "google_paid", "affiliate", "ctv"]

    # Weekly budget baseline per channel
    budgets = {"meta_paid": 18000, "google_paid": 14000,
               "affiliate": 8000,  "ctv": 6000}

    for week in weeks:
        # Simulate seasonal spend bumps (Q4 higher)
        season = 1.3 if week.month in [10, 11, 12] else 1.0
        for ch in paid_channels:
            spend = round(np.random.normal(budgets[ch] * season,
                                           budgets[ch] * 0.10), 2)
            rows.append({
                "week"   : week.date(),
                "channel": ch,
                "spend"  : max(0, spend),
                "month"  : str(week.to_period("M")),
            })

    df = pd.DataFrame(rows)
    df["week"] = pd.to_datetime(df["week"])
    print(f"  {len(df):,} spend rows")
    return df


# ── Load to SQLite ─────────────────────────────────────────────────────────────

def load_to_db(customers, revenue, events, registrations, spend):
    print(f"\nLoading to SQLite: {DB_PATH}")
    con = sqlite3.connect(DB_PATH)

    customers.to_sql("customers",      con, if_exists="replace", index=False)
    revenue.to_sql(  "revenue",        con, if_exists="replace", index=False)
    events.to_sql(   "crm_events",     con, if_exists="replace", index=False)
    registrations.to_sql("registrations", con, if_exists="replace", index=False)
    spend.to_sql(    "channel_spend",  con, if_exists="replace", index=False)

    # Indexes
    for stmt in [
        "CREATE INDEX IF NOT EXISTS idx_cust_channel  ON customers(channel)",
        "CREATE INDEX IF NOT EXISTS idx_cust_cohort   ON customers(signup_cohort)",
        "CREATE INDEX IF NOT EXISTS idx_rev_customer  ON revenue(customer_id)",
        "CREATE INDEX IF NOT EXISTS idx_rev_month     ON revenue(month)",
        "CREATE INDEX IF NOT EXISTS idx_evt_customer  ON crm_events(customer_id)",
        "CREATE INDEX IF NOT EXISTS idx_reg_channel   ON registrations(channel)",
        "CREATE INDEX IF NOT EXISTS idx_spend_channel ON channel_spend(channel)",
    ]:
        con.execute(stmt)

    con.commit()
    con.close()
    print("  All tables loaded and indexed.")


# ── Main ───────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 55)
    print("  MARKETING ANALYTICS DASHBOARD — DATA GENERATOR")
    print("=" * 55)

    customers     = make_customers()
    revenue       = make_revenue(customers)
    events        = make_events(customers)
    registrations = make_registrations()
    spend         = make_channel_spend()

    # Save CSVs
    customers.to_csv(    RAW_DIR / "customers.csv",      index=False)
    revenue.to_csv(      RAW_DIR / "revenue.csv",        index=False)
    events.to_csv(       RAW_DIR / "crm_events.csv",     index=False)
    registrations.to_csv(RAW_DIR / "registrations.csv",  index=False)
    spend.to_csv(        RAW_DIR / "channel_spend.csv",  index=False)

    load_to_db(customers, revenue, events, registrations, spend)

    print("\n" + "=" * 55)
    print("  Data generation complete.")
    print(f"  DB: {DB_PATH}")
    print("=" * 55)
