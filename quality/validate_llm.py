"""Quality gate for LLM enrichment output. Exits 1 if any check fails."""
import os
import sys

import great_expectations as gx
from google.cloud import bigquery

PROJECT = os.environ["GCP_PROJECT"]
MARTS = f"{PROJECT}.dbt_dev_marts"

# Thresholds set a few points below the measured baseline (see README)
MIN_SENTIMENT_AGREEMENT = float(os.environ.get("MIN_SENTIMENT_AGREEMENT", "0.80"))
MIN_POLAR_AGREEMENT = float(os.environ.get("MIN_POLAR_AGREEMENT", "0.85"))
MIN_LATE_PRECISION = float(os.environ.get("MIN_LATE_PRECISION", "0.40"))
MIN_REVIEWS = int(os.environ.get("MIN_REVIEWS", "1000"))

SENTIMENTS = ["positive", "neutral", "negative"]
COMPLAINTS = ["late_delivery", "not_delivered", "damaged_item", "wrong_item",
              "product_quality", "seller_communication", "other", "none"]


def load(sql: str):
    bq = bigquery.Client(project=PROJECT)
    cfg = bigquery.QueryJobConfig(maximum_bytes_billed=10**9)
    return bq.query(sql, job_config=cfg).to_dataframe()


def run_suite(context, source, name, df, expectations) -> bool:
    asset = source.add_dataframe_asset(name=name)
    batch_def = asset.add_batch_definition_whole_dataframe(f"{name}_all")
    suite = context.suites.add(gx.ExpectationSuite(name=f"{name}_suite"))
    for e in expectations:
        suite.add_expectation(e)
    validation = context.validation_definitions.add(
        gx.ValidationDefinition(name=f"{name}_validation", data=batch_def, suite=suite)
    )
    result = validation.run(batch_parameters={"dataframe": df})
    print(f"\n== {name}: {'PASS' if result.success else 'FAIL'}")
    for r in result.results:
        cfg = r.expectation_config
        kind = getattr(cfg, "type", None) or getattr(cfg, "expectation_type", "")
        print(f"  {'ok  ' if r.success else 'FAIL'} {kind} {cfg.kwargs.get('column', '')}")
    return result.success


def main() -> None:
    insights = load(f"select * from `{MARTS}.fct_review_insights`")
    summary = load(f"select * from `{MARTS}.llm_eval_summary`")

    context = gx.get_context(mode="ephemeral")
    source = context.data_sources.add_pandas("bigquery_frames")

    rows_ok = run_suite(context, source, "review_insights", insights, [
        gx.expectations.ExpectColumnValuesToNotBeNull(column="summary_en"),
        gx.expectations.ExpectColumnValuesToBeInSet(column="llm_sentiment", value_set=SENTIMENTS),
        gx.expectations.ExpectColumnValuesToBeInSet(column="complaint_type", value_set=COMPLAINTS),
        gx.expectations.ExpectColumnValueLengthsToBeBetween(column="summary_en", min_value=3, max_value=250),
        gx.expectations.ExpectColumnValuesToBeInSet(column="language", value_set=["pt", "en", "es"], mostly=0.98),
    ])

    metrics_ok = run_suite(context, source, "llm_eval_summary", summary, [
        gx.expectations.ExpectColumnValuesToBeBetween(column="reviews_evaluated", min_value=MIN_REVIEWS),
        gx.expectations.ExpectColumnValuesToBeBetween(column="sentiment_agreement", min_value=MIN_SENTIMENT_AGREEMENT),
        gx.expectations.ExpectColumnValuesToBeBetween(column="polar_sentiment_agreement", min_value=MIN_POLAR_AGREEMENT),
        gx.expectations.ExpectColumnValuesToBeBetween(column="late_complaint_precision", min_value=MIN_LATE_PRECISION),
    ])

    print("\nMetrics:", summary.drop(columns=["evaluated_at"]).to_dict(orient="records")[0])
    sys.exit(0 if rows_ok and metrics_ok else 1)


if __name__ == "__main__":
    main()
