with customers as (
    select * from {{ ref('stg_olist__customers') }}
),

orders as (
    select customer_id, purchased_at from {{ ref('stg_olist__orders') }}
),

ranked as (
    select
        c.customer_unique_id,
        c.customer_city,
        c.customer_state,
        c.customer_zip_code_prefix,
        min(o.purchased_at) over (partition by c.customer_unique_id) as first_order_at,
        count(*)            over (partition by c.customer_unique_id) as lifetime_orders,
        row_number() over (
            partition by c.customer_unique_id
            order by o.purchased_at desc
        ) as rn
    from customers c
    join orders o on c.customer_id = o.customer_id
)

select
    {{ dbt_utils.generate_surrogate_key(['customer_unique_id']) }} as customer_key,
    customer_unique_id,
    customer_city,
    customer_state,
    customer_zip_code_prefix,
    first_order_at,
    lifetime_orders
from ranked
where rn = 1
