-- Fails if any seller has zero or more than one current SCD2 version
select seller_id, countif(is_current) as current_versions
from {{ ref('dim_sellers') }}
group by seller_id
having countif(is_current) != 1
