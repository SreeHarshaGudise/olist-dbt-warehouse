-- Confusion matrix: star-based sentiment vs LLM sentiment
select
    star_sentiment,
    llm_sentiment,
    count(distinct review_id) as reviews
from {{ ref('fct_review_insights') }}
group by 1, 2
