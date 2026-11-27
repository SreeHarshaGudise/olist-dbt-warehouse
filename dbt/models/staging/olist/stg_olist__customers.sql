select
    customer_id,
    customer_unique_id,
    lpad(cast(customer_zip_code_prefix as string), 5, '0') as customer_zip_code_prefix,
    initcap(customer_city)                                  as customer_city,
    upper(customer_state)                                   as customer_state,
    current_timestamp()                                     as _loaded_at
from {{ source('olist', 'customers') }}
