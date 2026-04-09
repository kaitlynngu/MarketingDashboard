-- =============================================================================
-- queries.sql
-- Marketing Analytics Dashboard — Analytical SQL Layer
-- =============================================================================
-- Views power the Python analysis layer and Tableau exports.
-- All metrics mirror real marketing analytics team workflows:
-- CAC, LTV, payback period, funnel conversion, cohort retention, CRM engagement.
-- =============================================================================


-- -----------------------------------------------------------------------------
-- 1. CAC BY CHANNEL
--    Customer Acquisition Cost = total spend / new customers acquired
--    Joined from channel_spend and customers tables
-- -----------------------------------------------------------------------------

CREATE VIEW IF NOT EXISTS v_cac_by_channel AS
WITH monthly_spend AS (
    SELECT channel, month, SUM(spend) AS total_spend
    FROM channel_spend
    GROUP BY channel, month
),
monthly_acq AS (
    SELECT channel, signup_month AS month, COUNT(*) AS new_customers
    FROM customers
    WHERE channel NOT IN ('organic','referral')
    GROUP BY channel, signup_month
)
SELECT
    ms.channel,
    ms.month,
    ROUND(ms.total_spend, 2)                                    AS spend,
    COALESCE(ma.new_customers, 0)                               AS new_customers,
    CASE WHEN COALESCE(ma.new_customers, 0) > 0
         THEN ROUND(ms.total_spend / ma.new_customers, 2)
         ELSE NULL END                                           AS cac
FROM monthly_spend ms
LEFT JOIN monthly_acq ma
       ON ms.channel = ma.channel AND ms.month = ma.month
ORDER BY ms.month, ms.channel;


-- -----------------------------------------------------------------------------
-- 2. LTV BY CHANNEL AND PLAN
--    Lifetime Value = total revenue generated per customer from signup to
--    churn (or end of data window)
-- -----------------------------------------------------------------------------

CREATE VIEW IF NOT EXISTS v_ltv_by_channel AS
WITH customer_revenue AS (
    SELECT
        c.customer_id,
        c.channel,
        c.plan,
        c.signup_cohort,
        c.cac,
        COALESCE(SUM(r.mrr), 0) AS total_revenue
    FROM customers c
    LEFT JOIN revenue r ON c.customer_id = r.customer_id
    GROUP BY c.customer_id, c.channel, c.plan, c.signup_cohort, c.cac
)
SELECT
    channel,
    plan,
    COUNT(*)                              AS n_customers,
    ROUND(AVG(total_revenue), 2)          AS avg_ltv,
    ROUND(AVG(cac), 2)                    AS avg_cac,
    ROUND(AVG(total_revenue) - AVG(cac), 2) AS avg_net_value,
    ROUND(AVG(total_revenue) / NULLIF(AVG(cac), 0), 2) AS ltv_cac_ratio
FROM customer_revenue
WHERE plan != 'free'
GROUP BY channel, plan
ORDER BY avg_ltv DESC;


-- -----------------------------------------------------------------------------
-- 3. PAYBACK PERIOD
--    How many months until cumulative revenue recoups the CAC
--    Approximated as: CAC / avg monthly revenue per customer
-- -----------------------------------------------------------------------------

CREATE VIEW IF NOT EXISTS v_payback_period AS
WITH monthly_avg AS (
    SELECT
        c.channel,
        c.plan,
        AVG(c.cac)                                AS avg_cac,
        AVG(r.mrr)                                AS avg_monthly_revenue
    FROM customers c
    JOIN revenue r ON c.customer_id = r.customer_id
    WHERE c.channel NOT IN ('organic','referral')
      AND c.plan != 'free'
    GROUP BY c.channel, c.plan
)
SELECT
    channel,
    plan,
    ROUND(avg_cac, 2)                                           AS avg_cac,
    ROUND(avg_monthly_revenue, 2)                               AS avg_mrr,
    ROUND(avg_cac / NULLIF(avg_monthly_revenue, 0), 1)          AS payback_months,
    CASE
        WHEN avg_cac / NULLIF(avg_monthly_revenue, 0) <= 6  THEN 'Healthy (<= 6 mo)'
        WHEN avg_cac / NULLIF(avg_monthly_revenue, 0) <= 12 THEN 'Acceptable (7-12 mo)'
        ELSE 'At Risk (> 12 mo)'
    END                                                          AS payback_status
FROM monthly_avg
ORDER BY payback_months;


-- -----------------------------------------------------------------------------
-- 4. REGISTRATION FUNNEL CONVERSION
--    Step-by-step conversion rates: impressions → landing → reg start →
--    reg complete → activated
-- -----------------------------------------------------------------------------

CREATE VIEW IF NOT EXISTS v_funnel_by_channel AS
SELECT
    channel,
    SUM(impressions)                                             AS total_impressions,
    SUM(landing_visits)                                         AS total_landing_visits,
    SUM(started_reg)                                            AS total_started_reg,
    SUM(completed_reg)                                          AS total_completed_reg,
    SUM(activated)                                              AS total_activated,
    ROUND(100.0 * SUM(landing_visits)  / NULLIF(SUM(impressions),   0), 2) AS imp_to_landing_pct,
    ROUND(100.0 * SUM(started_reg)     / NULLIF(SUM(landing_visits), 0), 2) AS landing_to_start_pct,
    ROUND(100.0 * SUM(completed_reg)   / NULLIF(SUM(started_reg),   0), 2) AS start_to_complete_pct,
    ROUND(100.0 * SUM(activated)       / NULLIF(SUM(completed_reg), 0), 2) AS complete_to_activate_pct,
    ROUND(100.0 * SUM(activated)       / NULLIF(SUM(impressions),   0), 3) AS overall_conv_pct
FROM registrations
GROUP BY channel
ORDER BY overall_conv_pct DESC;


-- -----------------------------------------------------------------------------
-- 5. COHORT RETENTION
--    For each monthly signup cohort, what % of customers are still active
--    (not churned) at months 1, 3, 6, 12 post-signup?
-- -----------------------------------------------------------------------------

CREATE VIEW IF NOT EXISTS v_cohort_retention AS
WITH cohort_size AS (
    SELECT signup_month AS cohort, COUNT(*) AS cohort_n
    FROM customers
    GROUP BY signup_month
),
retention AS (
    SELECT
        c.signup_month AS cohort,
        SUM(CASE WHEN c.is_churned = 0
                  OR (julianday(c.churn_date) - julianday(c.signup_date)) >= 30
                 THEN 1 ELSE 0 END) AS retained_m1,
        SUM(CASE WHEN c.is_churned = 0
                  OR (julianday(c.churn_date) - julianday(c.signup_date)) >= 90
                 THEN 1 ELSE 0 END) AS retained_m3,
        SUM(CASE WHEN c.is_churned = 0
                  OR (julianday(c.churn_date) - julianday(c.signup_date)) >= 180
                 THEN 1 ELSE 0 END) AS retained_m6,
        SUM(CASE WHEN c.is_churned = 0
                  OR (julianday(c.churn_date) - julianday(c.signup_date)) >= 365
                 THEN 1 ELSE 0 END) AS retained_m12
    FROM customers c
    GROUP BY c.signup_month
)
SELECT
    r.cohort,
    cs.cohort_n,
    ROUND(100.0 * r.retained_m1  / cs.cohort_n, 1) AS retention_m1_pct,
    ROUND(100.0 * r.retained_m3  / cs.cohort_n, 1) AS retention_m3_pct,
    ROUND(100.0 * r.retained_m6  / cs.cohort_n, 1) AS retention_m6_pct,
    ROUND(100.0 * r.retained_m12 / cs.cohort_n, 1) AS retention_m12_pct
FROM retention r
JOIN cohort_size cs ON r.cohort = cs.cohort
ORDER BY r.cohort;


-- -----------------------------------------------------------------------------
-- 6. CRM ENGAGEMENT RATES
--    Open rate, click rate, push engagement by plan and channel
-- -----------------------------------------------------------------------------

CREATE VIEW IF NOT EXISTS v_crm_engagement AS
SELECT
    plan,
    channel,
    COUNT(CASE WHEN event_type = 'email_sent'   THEN 1 END) AS emails_sent,
    COUNT(CASE WHEN event_type = 'email_open'   THEN 1 END) AS email_opens,
    COUNT(CASE WHEN event_type = 'email_click'  THEN 1 END) AS email_clicks,
    COUNT(CASE WHEN event_type = 'push_sent'    THEN 1 END) AS push_sent,
    COUNT(CASE WHEN event_type = 'push_open'    THEN 1 END) AS push_opens,
    COUNT(CASE WHEN event_type = 'in_app_view'  THEN 1 END) AS in_app_views,
    COUNT(CASE WHEN event_type = 'in_app_click' THEN 1 END) AS in_app_clicks,
    ROUND(100.0 * COUNT(CASE WHEN event_type = 'email_open'  THEN 1 END)
                / NULLIF(COUNT(CASE WHEN event_type = 'email_sent' THEN 1 END), 0), 1)
        AS email_open_rate_pct,
    ROUND(100.0 * COUNT(CASE WHEN event_type = 'email_click' THEN 1 END)
                / NULLIF(COUNT(CASE WHEN event_type = 'email_sent' THEN 1 END), 0), 1)
        AS email_click_rate_pct,
    ROUND(100.0 * COUNT(CASE WHEN event_type = 'push_open' THEN 1 END)
                / NULLIF(COUNT(CASE WHEN event_type = 'push_sent' THEN 1 END), 0), 1)
        AS push_open_rate_pct
FROM crm_events
GROUP BY plan, channel
ORDER BY plan, email_open_rate_pct DESC;


-- -----------------------------------------------------------------------------
-- 7. MONTHLY MRR AND GROWTH
--    Total MRR per month, MoM growth rate, new vs retained vs churned revenue
-- -----------------------------------------------------------------------------

CREATE VIEW IF NOT EXISTS v_mrr_growth AS
WITH monthly AS (
    SELECT month, SUM(mrr) AS total_mrr, COUNT(DISTINCT customer_id) AS paying_customers
    FROM revenue
    GROUP BY month
)
SELECT
    month,
    ROUND(total_mrr, 2)         AS mrr,
    paying_customers,
    ROUND(100.0 * (total_mrr - LAG(total_mrr) OVER (ORDER BY month))
          / NULLIF(LAG(total_mrr) OVER (ORDER BY month), 0), 1) AS mom_growth_pct
FROM monthly
ORDER BY month;


-- -----------------------------------------------------------------------------
-- 8. CHANNEL EFFICIENCY SCORECARD
--    Combines CAC, LTV, funnel conversion, and CRM engagement
--    into a single channel comparison view
-- -----------------------------------------------------------------------------

CREATE VIEW IF NOT EXISTS v_channel_scorecard AS
WITH cac_avg AS (
    SELECT channel, ROUND(AVG(cac), 2) AS avg_cac
    FROM v_cac_by_channel WHERE cac IS NOT NULL GROUP BY channel
),
ltv_avg AS (
    SELECT channel, ROUND(AVG(avg_ltv), 2) AS avg_ltv
    FROM v_ltv_by_channel GROUP BY channel
),
funnel AS (
    SELECT channel, overall_conv_pct, total_activated
    FROM v_funnel_by_channel
),
eng AS (
    SELECT channel,
           ROUND(AVG(email_open_rate_pct), 1) AS avg_email_open_rate
    FROM v_crm_engagement GROUP BY channel
)
SELECT
    f.channel,
    COALESCE(c.avg_cac, 0)      AS avg_cac,
    COALESCE(l.avg_ltv, 0)      AS avg_ltv,
    COALESCE(l.avg_ltv / NULLIF(c.avg_cac, 0), 0) AS ltv_cac_ratio,
    f.overall_conv_pct          AS funnel_conv_pct,
    f.total_activated           AS total_acquisitions,
    COALESCE(e.avg_email_open_rate, 0) AS avg_email_open_rate_pct
FROM funnel f
LEFT JOIN cac_avg c  ON f.channel = c.channel
LEFT JOIN ltv_avg l  ON f.channel = l.channel
LEFT JOIN eng e      ON f.channel = e.channel
ORDER BY ltv_cac_ratio DESC;
