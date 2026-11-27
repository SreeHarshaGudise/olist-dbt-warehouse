-- Fails if joins dropped or duplicated rows: fact revenue must equal raw revenue
with fact as (
    select round(sum(price), 2) as total from {{ ref('fct_order_items') }}
),
src as (
    select round(sum(cast(price as numeric)), 2) as total
    from {{ source('olist', 'order_items') }}
)
select fact.total as fact_total, src.total as source_total
from fact cross join src
where fact.total != src.total
