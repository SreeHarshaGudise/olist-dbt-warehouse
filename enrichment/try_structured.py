"""Learning step: structured output on 3 real reviews."""
import json
import os

from google import genai
from google.cloud import bigquery
from google.genai import types

from schemas import ReviewInsight

bq = bigquery.Client(project=os.environ["GCP_PROJECT"])
rows = [dict(r) for r in bq.query("""
    select review_id, review_score, review_comment_message as text
    from dbt_dev_staging.stg_olist__order_reviews
    where review_comment_message is not null
    order by farm_fingerprint(review_id)
    limit 3""").result()]

prompt = "Classify each review. Return one object per review_id.\n" + json.dumps(
    [{"review_id": r["review_id"], "text": r["text"]} for r in rows], ensure_ascii=False)

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
resp = client.models.generate_content(
    model=os.environ["GEMINI_MODEL"],
    contents=prompt,
    config=types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=list[ReviewInsight],
        temperature=0,
    ),
)

for r, insight in zip(rows, resp.parsed):
    print(f"\n{r['review_score']}★  {r['text'][:90]}")
    print("   ->", insight.model_dump(mode="json"))
print("\nTokens:", resp.usage_metadata.prompt_token_count, "in /",
      resp.usage_metadata.candidates_token_count, "out")
