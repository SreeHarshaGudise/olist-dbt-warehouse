select
    review_id,
    order_id,
    cast(review_score as int64)                 as review_score,
    nullif(trim(review_comment_title), '')      as review_comment_title,
    nullif(trim(review_comment_message), '')    as review_comment_message,
    cast(review_creation_date as timestamp)     as review_created_at,
    current_timestamp()                         as _loaded_at
from {{ source('olist', 'order_reviews') }}
