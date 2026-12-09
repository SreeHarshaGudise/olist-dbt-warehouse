-- Latest LLM result per review for the active prompt version
select *
from {{ source('llm', 'review_insights') }}
where prompt_version = '{{ var("review_prompt_version") }}'
qualify row_number() over (partition by review_id order by enriched_at desc) = 1
