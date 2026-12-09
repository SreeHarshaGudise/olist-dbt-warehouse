-- One row of metrics measuring LLM labels against real order outcomes.
with by_review as (
    select
        review_id,
        any_value(star_sentiment) as star_sentiment,
        any_value(llm_sentiment)  as llm_sentiment,
        any_value(complaint_type) as complaint_type,
        logical_or(is_late)       as is_late,
        any_value(order_status)   as order_status
    from {{ ref('fct_review_insights') }}
    group by review_id
)

select
    count(*) as reviews_evaluated,

    round(avg(cast(llm_sentiment = star_sentiment as int64)), 3)
        as sentiment_agreement,

    -- 3-star reviews are genuinely ambiguous, so also measure without them
    round(avg(case when star_sentiment != 'neutral'
                   then cast(llm_sentiment = star_sentiment as int64) end), 3)
        as polar_sentiment_agreement,

    round(safe_divide(
        countif(complaint_type = 'late_delivery' and is_late),
        countif(complaint_type = 'late_delivery' and is_late is not null)), 3)
        as late_complaint_precision,

    round(safe_divide(
        countif(complaint_type in ('late_delivery', 'not_delivered') and is_late),
        countif(is_late)), 3)
        as late_complaint_recall,

    round(safe_divide(
        countif(complaint_type = 'not_delivered' and order_status = 'delivered'),
        countif(complaint_type = 'not_delivered')), 3)
        as not_delivered_but_marked_delivered,

    current_timestamp() as evaluated_at
from by_review
