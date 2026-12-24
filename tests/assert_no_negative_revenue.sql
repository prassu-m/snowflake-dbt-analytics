-- Singular test: fails if any daily revenue is negative.
select revenue_date, gross_revenue
from {{ ref('fct_daily_revenue') }}
where gross_revenue < 0
