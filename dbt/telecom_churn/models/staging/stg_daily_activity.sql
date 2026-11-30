-- Spark already did the grouping; this layer only drops unusable days and
-- gives the mart a stable name to reference.
select
    customer_id,
    activity_date,
    usage_minutes,
    data_gb,
    support_calls,
    late_payments,
    event_count
from {{ source('bronze', 'daily_activity') }}
where event_count > 0
