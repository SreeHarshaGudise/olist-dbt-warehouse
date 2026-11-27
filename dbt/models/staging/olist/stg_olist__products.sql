select
    product_id,
    product_category_name,
    product_name_lenght    as product_name_length,
    product_photos_qty,
    product_weight_g,
    current_timestamp()    as _loaded_at
from {{ source('olist', 'products') }}
