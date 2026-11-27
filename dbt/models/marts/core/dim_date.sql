with spine as (
    {{ dbt_utils.date_spine(
        datepart="day",
        start_date="cast('2016-01-01' as date)",
        end_date="cast('2019-01-01' as date)"
    ) }}
),

days as (
    select cast(date_day as date) as d from spine
)

select
    cast(format_date('%Y%m%d', d) as int64) as date_key,
    d                                       as full_date,
    extract(year from d)                    as year,
    extract(quarter from d)                 as quarter,
    extract(month from d)                   as month,
    format_date('%B', d)                    as month_name,
    format_date('%Y-%m', d)                 as year_month,
    format_date('%A', d)                    as day_name,
    extract(dayofweek from d) in (1, 7)     as is_weekend
from days
