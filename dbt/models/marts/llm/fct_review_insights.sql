-- Grain: one row per review per order (a review_id can cover several orders)
with reviews as (
    select review_id, order_id, review_score
    from {{ ref('stg_olist__order_reviews') }}
    where review_comment_message is not null
),

orders as (
    select
        order_id,
        any_value(customer_key)   as customer_key,
        any_value(order_date_key) as order_date_key,
        any_value(order_status)   as order_status,
        any_value(is_late)        as is_late
    from {{ ref('fct_order_items') }}
    group by order_id
)

select
    {{ dbt_utils.generate_surrogate_key(['r.review_id', 'r.order_id']) }} as review_key,
    r.review_id,
    r.order_id,
    o.customer_key,
    o.order_date_key,
    o.order_status,
    o.is_late,
    r.review_score,
    case
        when r.review_score <= 2 then 'negative'
        when r.review_score = 3 then 'neutral'
        else 'positive'
    end                as star_sentiment,
    i.sentiment        as llm_sentiment,
    i.complaint_type,
    i.urgency,
    i.summary_en,
    i.language,
    i.model,
    i.prompt_version
from reviews r
join {{ ref('stg_llm__review_insights') }} i on r.review_id = i.review_id
left join orders o on r.order_id = o.order_id
