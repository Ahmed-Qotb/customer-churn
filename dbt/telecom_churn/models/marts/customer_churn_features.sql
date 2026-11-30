-- ===========================================================================
-- Gold · customer churn features
--
-- One row per customer. Training and online scoring both read this table, so
-- the column list is a contract: renaming something here breaks the model.
--
-- Both knobs are vars, so a run can be reproduced exactly:
--   --vars '{"snapshot_date": "2026-11-20", "window_days": 30}'
-- ===========================================================================

with snapshot as (
    -- One as-of date, so every customer is measured over the same window.
    select cast('{{ var("snapshot_date", "2026-11-20") }}' as date) as as_of_date
),

activity_window as (
    -- Per-customer totals over the window ending at the snapshot date.
    select
        a.customer_id,
        sum(a.usage_minutes) as total_minutes,
        sum(a.data_gb) as total_data_gb,
        sum(a.support_calls) as support_calls,
        sum(a.late_payments) as late_payments,
        count(distinct a.activity_date) as active_days,
        max(a.activity_date) as latest_activity
    from {{ ref('stg_daily_activity') }} as a
    cross join snapshot as s
    where a.activity_date <= s.as_of_date
      and a.activity_date > s.as_of_date - interval '{{ var("window_days", 30) }} days'
    group by a.customer_id
)

-- Customers drive the join, not activity: a subscriber with no events still has
-- a profile and still needs a churn prediction.
select
    c.customer_id,
    s.as_of_date as snapshot_date,
    c.age,
    c.region,
    c.plan_type,
    c.contract_type,
    c.tenure_months,
    c.monthly_fee,
    c.autopay,
    round(
        (coalesce(a.total_minutes, 0) / greatest(coalesce(a.active_days, 0), 1))::numeric,
        2
    ) as avg_daily_minutes,
    round(
        (coalesce(a.total_data_gb, 0) / greatest(coalesce(a.active_days, 0), 1))::numeric,
        3
    ) as avg_daily_data_gb,
    coalesce(a.support_calls, 0) as support_calls,
    coalesce(a.late_payments, 0) as late_payments,
    coalesce(
        s.as_of_date - a.latest_activity,
        {{ var("window_days", 30) }}
    ) as days_since_last_activity,
    coalesce(a.active_days, 0) as active_days,
    coalesce(a.total_minutes, 0) as total_minutes,
    coalesce(a.total_data_gb, 0) as total_data_gb,
    c.churned
from {{ ref('stg_customers') }} as c
cross join snapshot as s
left join activity_window as a on a.customer_id = c.customer_id
