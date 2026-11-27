select
    {{ dbt_utils.generate_surrogate_key(['p.product_id']) }} as product_key,
    p.product_id,
    coalesce(
        t.product_category_name_english,
        p.product_category_name,
        'unknown'
    ) as product_category,
    p.product_photos_qty,
    p.product_weight_g
from {{ ref('stg_olist__products') }} p
left join {{ ref('stg_olist__category_translation') }} t
    on p.product_category_name = t.product_category_name
