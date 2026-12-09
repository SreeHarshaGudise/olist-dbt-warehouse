"""Enrich Olist review comments with an LLM. Incremental, cached, resumable."""
import argparse
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

from google.cloud import bigquery

from llm_client import GeminiClient, QuotaExhausted
from schemas import ReviewLabel

PROJECT = os.environ["GCP_PROJECT"]
LOCATION = os.environ.get("BQ_LOCATION", "US")
TABLE = f"{PROJECT}.raw_llm.review_insights"
PROMPT_VERSION = "review_v1"
PROMPT = (Path(__file__).parent / "prompts" / f"{PROMPT_VERSION}.md").read_text()
PRICE_IN, PRICE_OUT = 0.25, 1.50  # USD per 1M tokens, gemini-3.1-flash-lite

SCHEMA = [
    bigquery.SchemaField("review_id", "STRING"),
    bigquery.SchemaField("language", "STRING"),
    bigquery.SchemaField("sentiment", "STRING"),
    bigquery.SchemaField("summary_en", "STRING"),
    bigquery.SchemaField("complaint_type", "STRING"),
    bigquery.SchemaField("urgency", "STRING"),
    bigquery.SchemaField("model", "STRING"),
    bigquery.SchemaField("prompt_version", "STRING"),
    bigquery.SchemaField("enriched_at", "TIMESTAMP"),
]


def fetch_pending(bq: bigquery.Client, limit: int) -> list[dict]:
    """Reviews with text that have no result yet for this prompt version."""
    sql = f"""
    with r as (
      select review_id,
             any_value(review_comment_title)   as title,
             any_value(review_comment_message) as message
      from `{PROJECT}.dbt_dev_staging.stg_olist__order_reviews`
      where review_comment_message is not null
      group by review_id
    )
    select r.*
    from r
    left join `{TABLE}` done
      on done.review_id = r.review_id and done.prompt_version = @pv
    where done.review_id is null
    order by farm_fingerprint(r.review_id)
    limit @lim
    """
    cfg = bigquery.QueryJobConfig(
        query_parameters=[
            bigquery.ScalarQueryParameter("pv", "STRING", PROMPT_VERSION),
            bigquery.ScalarQueryParameter("lim", "INT64", limit),
        ],
        maximum_bytes_billed=10**9,
    )
    return [dict(row) for row in bq.query(sql, job_config=cfg, location=LOCATION).result()]


def to_prompt(batch: list[dict]) -> str:
    items = [{"i": n, "title": r["title"], "text": r["message"]} for n, r in enumerate(batch)]
    return "Reviews (JSON list):\n" + json.dumps(items, ensure_ascii=False)


def flush(bq: bigquery.Client, rows: list[dict]) -> None:
    if not rows:
        return
    cfg = bigquery.LoadJobConfig(schema=SCHEMA, write_disposition="WRITE_APPEND")
    bq.load_table_from_json(rows, TABLE, job_config=cfg, location=LOCATION).result()
    print(f"  saved {len(rows)} rows to {TABLE}")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--limit", type=int, default=50, help="max reviews this run")
    p.add_argument("--batch-size", type=int, default=25)
    p.add_argument("--sleep", type=float, default=1.0, help="seconds between requests")
    p.add_argument("--flush-every", type=int, default=10, help="batches per BigQuery load")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()

    bq = bigquery.Client(project=PROJECT)
    bq.create_table(bigquery.Table(TABLE, schema=SCHEMA), exists_ok=True)

    pending = fetch_pending(bq, args.limit)
    print(f"{len(pending)} reviews to enrich (prompt {PROMPT_VERSION})")
    if args.dry_run:
        print(PROMPT)
        print(to_prompt(pending[:3]))
        return

    llm = GeminiClient()
    buffer: list[dict] = []
    saved = missing = 0

    for start in range(0, len(pending), args.batch_size):
        batch = pending[start : start + args.batch_size]
        try:
            results = llm.generate_json(PROMPT, to_prompt(batch), list[ReviewLabel]) or []
        except QuotaExhausted as e:
            print(f"Stopping: {e}. Progress is saved; run again to continue.")
            break

        now = datetime.now(timezone.utc).isoformat()
        seen: set[int] = set()
        for res in results:
            if not 0 <= res.i < len(batch) or res.i in seen:
                continue  # ignore invented or duplicated indexes
            seen.add(res.i)
            row = res.model_dump(mode="json")
            row.pop("i")
            row.update(review_id=batch[res.i]["review_id"], model=llm.model,
                       prompt_version=PROMPT_VERSION, enriched_at=now)
            buffer.append(row)
        missing += len(batch) - len(seen)  # retried automatically next run

        print(f"batch {start // args.batch_size + 1}: {len(buffer)} buffered, {missing} missing")
        if len(buffer) >= args.batch_size * args.flush_every:
            flush(bq, buffer)
            saved += len(buffer)
            buffer = []
        time.sleep(args.sleep)

    flush(bq, buffer)
    saved += len(buffer)
    cost = llm.tokens_in / 1e6 * PRICE_IN + llm.tokens_out / 1e6 * PRICE_OUT
    print(f"Done: {saved} saved, {missing} incomplete (retried next run)")
    print(f"Tokens: {llm.tokens_in:,} in / {llm.tokens_out:,} out  ->  about ${cost:.3f}")


if __name__ == "__main__":
    main()
