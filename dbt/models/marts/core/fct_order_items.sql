with items as (
    select * from {{ ref('stg_olist__order_items') }}
),

orders as (
    select * from {{ ref('stg_olist__orders') }}
),

customers as (
    select customer_id, customer_unique_id from {{ ref('stg_olist__customers') }}
),

reviews as (
    -- one score per order (some orders have more than one review)
    select order_id, avg(review_score) as review_score
    from {{ ref('stg_olist__order_reviews') }}
    group by order_id
)

select
    {{ dbt_utils.generate_surrogate_key(['i.order_id', 'i.order_item_id']) }} as order_item_key,
    i.order_id,
    i.order_item_id,

    -- foreign keys to the dimensions
    dc.customer_key,
    dp.product_key,
    ds.seller_key,
    dd.date_key                                   as order_date_key,

    -- degenerate dimension
    o.order_status,

    -- measures
    i.price,
    i.freight_value,
    i.price + i.freight_value                     as item_total,
    date_diff(date(o.delivered_at), date(o.purchased_at), day) as delivery_days,
    o.delivered_at > o.estimated_delivery_at      as is_late,
    r.review_score

from items i
join orders o          on i.order_id = o.order_id
left join customers c  on o.customer_id = c.customer_id
left join {{ ref('dim_customers') }} dc
       on c.customer_unique_id = dc.customer_unique_id
left join {{ ref('dim_products') }} dp
       on i.product_id = dp.product_id
left join {{ ref('dim_sellers') }} ds                 -- SCD2 point-in-time join
       on i.seller_id = ds.seller_id
      and o.purchased_at >= ds.valid_from
      and o.purchased_at <  ds.valid_to
left join {{ ref('dim_date') }} dd
       on date(o.purchased_at) = dd.full_date
left join reviews r    on i.order_id = r.order_id
