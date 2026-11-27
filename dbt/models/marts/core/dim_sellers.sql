with original as (
    -- version 1 of every seller: valid from the beginning of time
    select
        seller_id, seller_city, seller_state, seller_zip_code_prefix,
        timestamp('1900-01-01') as valid_from
    from {{ ref('stg_olist__sellers') }}
),

changes as (
    -- later versions from the change log
    select
        seller_id,
        initcap(seller_city)                                  as seller_city,
        upper(seller_state)                                   as seller_state,
        lpad(cast(seller_zip_code_prefix as string), 5, '0')  as seller_zip_code_prefix,
        timestamp(changed_at)                                 as valid_from
    from {{ ref('seller_changes') }}
),

versions as (
    select * from original
    union all
    select * from changes
),

windowed as (
    select
        *,
        lead(valid_from) over (partition by seller_id order by valid_from) as next_valid_from
    from versions
)

select
    {{ dbt_utils.generate_surrogate_key(['seller_id', 'valid_from']) }} as seller_key,
    seller_id,
    seller_city,
    seller_state,
    seller_zip_code_prefix,
    valid_from,
    coalesce(next_valid_from, timestamp('9999-12-31')) as valid_to,
    next_valid_from is null                            as is_current
from windowed
