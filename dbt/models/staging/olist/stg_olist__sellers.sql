select
    seller_id,
    lpad(cast(seller_zip_code_prefix as string), 5, '0') as seller_zip_code_prefix,
    initcap(seller_city)                                  as seller_city,
    upper(seller_state)                                   as seller_state,
    current_timestamp()                                   as _loaded_at
from {{ source('olist', 'sellers') }}
