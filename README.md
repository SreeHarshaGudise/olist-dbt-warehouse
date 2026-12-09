# Olist Customer 360 Warehouse with LLM Insights (BigQuery + dbt + Gemini)

[![dbt CI](https://github.com/SreeHarshaGudise/olist-dbt-warehouse/actions/workflows/dbt-ci.yml/badge.svg)](https://github.com/SreeHarshaGudise/olist-dbt-warehouse/actions/workflows/dbt-ci.yml)
📖 **[dbt docs & lineage](https://sreeharshagudise.github.io/olist-dbt-warehouse/)**

An analytics-ready **star schema** built from ~100k real e-commerce orders (Olist, Brazil 2016–2018),
extended with an **LLM that reads Portuguese customer reviews**, and an evaluation that measures
the LLM's labels **against real order data** before anyone trusts them.

Raw CSVs → **BigQuery** → **dbt** (staging → marts → gold) → **Gemini enrichment** → **Great Expectations gate** → **Metabase**, tested automatically in CI.

## Key findings

**From the warehouse**
- **Late deliveries hurt satisfaction:** late orders average **2.57 ★** vs **4.29 ★** for on-time orders.
- **8.1%** of delivered orders arrived after the promised date.
- Revenue grew steadily through 2017, with a **Black Friday spike in November 2017**.
- São Paulo (SP) is by far the largest customer state by revenue.

**From the LLM-enriched reviews**
- **Olist's delivery estimates are padded.** Customers complain about 9–32-day deliveries that still arrived 1–23 days *before* the estimate, so "on time" by the data doesn't mean a satisfied customer.
- **Reviews are requested too early.** 57% of "never received" complaints were written before the parcel arrived.
- **The worst-rated sellers have an order-accuracy problem, not a delivery problem.** For 8 of the 10 sellers with the most negative reviews, the top complaint is wrong or missing items, while their late rates are average.

![Dashboard](docs/images/dashboard.png)

## Architecture
```text
Kaggle CSVs ──bq load──▶ BigQuery raw ──▶ dbt staging (views) ──▶ dbt marts (star schema, SCD2)
                                              │                        │
                                    seed: seller_changes ──SCD2────────┤
                                                                       ▼
review comments ──▶ Gemini 3.1 Flash-Lite (batched, cached, incremental) ──▶ BigQuery raw_llm
                                                                       │
                              dbt LLM models (labels joined to real order outcomes)
                                                                       │
                              Great Expectations quality gate (labels + evaluation metrics)
                                                                       │
                              Gold: seller_360 ──▶ Metabase dashboards

GitHub Actions: dbt build + tests on every push · dbt docs on GitHub Pages
```

## Data model
**Grain:** one row per order item (`order_id` + `order_item_id`).

```mermaid
erDiagram
    FCT_ORDER_ITEMS }o--|| DIM_CUSTOMERS : customer_key
    FCT_ORDER_ITEMS }o--|| DIM_PRODUCTS  : product_key
    FCT_ORDER_ITEMS }o--|| DIM_SELLERS   : seller_key
    FCT_ORDER_ITEMS }o--|| DIM_DATE      : order_date_key
    FCT_REVIEW_INSIGHTS }o--|| DIM_CUSTOMERS : customer_key
    FCT_REVIEW_INSIGHTS }o--|| DIM_DATE      : order_date_key
```

| Table | Layer | Grain |
|---|---|---|
| `fct_order_items` | Fact | one row per order item (112,650 rows) |
| `dim_customers` | SCD Type 1 | one row per real customer (96,096) |
| `dim_products` | Dimension | one row per product (32,951) |
| `dim_sellers` | **SCD Type 2** | one row per seller version (3,100) |
| `dim_date` | Generated | one row per day, 2016–2018 |
| `fct_review_insights` | LLM fact | one row per review per order (5,083 rows, 5,050 reviews) |
| `llm_eval_summary` | LLM evaluation | one row of quality metrics |
| `llm_sentiment_confusion` | LLM evaluation | star sentiment × LLM sentiment |
| `seller_360` | **Gold** | one row per seller (3.1k): sales, delivery, ratings, LLM complaint signals |

Full ERD: [`docs/erd.png`](docs/erd.png)

![dbt lineage](docs/images/lineage.png)

## Design decisions
- **Atomic grain (order item):** product and seller live at item level, so order-level metrics are a roll-up and nothing is lost.
- **`customer_unique_id`, not `customer_id`:** Olist issues a new `customer_id` per order. Keying on the real person collapsed 99,441 IDs into 96,096 customers.
- **SCD Type 2 on sellers:** built in SQL from a change-log seed using `LEAD()` windows. The fact joins on the seller version valid **at purchase time**, so history is never rewritten.
- **Surrogate keys** via `dbt_utils.generate_surrogate_key` (deterministic hashes, stable across rebuilds).
- **Degenerate dimension:** `order_id` and `order_status` stay on the fact.
- **`review_score` is order-level:** averaged per order, never summed.
- **LLM output is treated as a source:** it lands in a raw table, then dbt stages it, picks the active prompt version from one variable, and joins it to real order facts.
- **Seller 360 uses the current seller location** from the SCD2 dimension while counting the seller's full order history.

![SCD2 seller history](docs/images/scd2_sellers.png)

## LLM enrichment, measured against ground truth

An LLM (**Gemini 3.1 Flash-Lite**) labels Portuguese review comments with sentiment, an English
summary, complaint type and urgency. A stable random sample of **5,050 reviews was enriched for $0.50**.

**How the pipeline works**
- **Structured output:** responses must match a Pydantic schema with fixed enums, so every answer is a valid row
- **Batched:** 25 reviews per request; the model returns short indexes instead of IDs (about 20% fewer output tokens)
- **Cached and incremental:** results land in `raw_llm.review_insights`; reruns only send reviews without a result
- **Prompt-versioned:** prompts are files (`review_v1.md`, `review_v2.md`); the active version is one dbt variable
- **Pinned model as config:** the model name lives in `.env` and is stored with every row
- **Cost-capped:** prepaid API credits with no auto-reload, plus BigQuery's daily query quota
- **Measured before scaling:** a 50-review pilot gave the per-review token cost, so the 5,000-review run cost exactly what was projected

**Prompt iteration:** a manual check of v1 found 4 error patterns (late vs not-delivered,
packaging vs product damage, multi-problem reviews, vague text). Prompt v2 with sharper rules
and few-shot examples fixed 5 of the 8 disagreements on the same sample and caused 2 regressions,
which are documented below. I stopped there to avoid overfitting the prompt to the sample.

### Evaluation against real data

| Check | Ground truth | Result |
|---|---|---|
| Sentiment agreement | Star rating | **83.3%** (89.3% excluding ambiguous 3★ reviews) |
| Negative-review detection | 1–2★ reviews | **94%** labelled negative |
| "Late delivery" precision | Delivered after Olist's estimate | 49%, see finding 1 |
| "Late delivery" recall | Late orders whose review mentions a delivery problem | 63% |
| "Never received" complaints confirmed | Delivery and review timestamps | **78%**, see finding 2 |

**Finding 1: Olist's delivery estimates are padded.** In a sample of "late delivery" complaints on
orders that beat the estimate, every one was a genuine complaint about a 9–32-day delivery that still
arrived 1–23 days *before* the estimate. The model was right; "after the estimate" is the wrong
definition of late.

**Finding 2: Reviews are requested too early.** Of 476 "never received" complaints, 57% were written
before the parcel arrived and 22% were on orders with no delivery date. About 100 orders are marked
delivered although the customer says they never got them, a list for operations to check.

**Finding 3: The worst-rated sellers have a fulfilment-accuracy problem, not a delivery problem.**
Among the 10 sellers with the highest share of negative reviews (minimum 10 enriched reviews), 8 have
`wrong_item` (wrong or missing units) as their top complaint, while their late rates (5–14%) are close
to the marketplace average. The largest of them has 982 orders. Samples per seller are small
(10–58 reviews), so the ranking is indicative.

Also noted: 164 reviews give 4–5★ but contain a complaint, so stars and text measure different things.

### Quality gate
Great Expectations checks every label (allowed values, non-empty summaries, language) and the
evaluation metrics, with thresholds a few points below the measured baseline (sentiment agreement
≥ 0.80, clear-cut agreement ≥ 0.85). It exits non-zero on failure, so a prompt or model change that
lowers quality stops the pipeline before the gold tables. Evidence: [`docs/evidence/`](docs/evidence/).

![Gate failing on purpose](docs/images/gx_gate_fail.png)

### Known limitations
- Packaging complaints are sometimes labelled `product_quality`, and meaningless text as `other`
- The LLM columns cover the 5,050-review sample, not all ~40k reviews with text
- ~1% of reviews belong to orders with no items (canceled or unavailable), so they have no customer or delivery data

![Review Insights](docs/images/review_insights.png)

## Data quality
- **42 dbt tests:** `unique`, `not_null`, `relationships`, `accepted_values`, `accepted_range`, including tests on the LLM's labels
- **Reconciliation test:** fact revenue must equal source revenue (no rows lost or duplicated by joins)
- **SCD2 integrity test:** exactly one current version per seller
- **LLM quality gate:** Great Expectations on labels and evaluation metrics (see above)
- **CI:** `dbt build` runs on every push and pull request

**Issues found while profiling the source:**
- `review_id` is not unique (same review attached to multiple orders), so no uniqueness test on it
- Zip code prefixes lost leading zeros on load; restored with `lpad(..., 5, '0')`
- The category translation CSV is all text, so schema auto-detect failed; it's loaded with an explicit schema
- Raw column typo `product_name_lenght` renamed in staging
- Blank review comments are converted to NULL in staging, so the LLM is never sent empty text

## Tech stack
BigQuery · dbt Core 1.12 · dbt_utils · Python · Gemini API (structured output) · Great Expectations ·
Metabase (Docker) · GitHub Actions · GitHub Pages

## Repository layout
```text
dbt/                 dbt project (staging, marts, llm, gold, tests, seeds)
enrichment/          LLM pipeline: schemas, prompts (versioned), client with retries, enrichment job
quality/             Great Expectations gate for LLM output
scripts/             repeatable raw-data load into BigQuery
docker/ai/           Docker image for orchestration (Airflow, roadmap)
docs/                ERD, images, evaluation evidence, dbt docs site
```

## How to run
```bash
# 1. Prerequisites: GCP project, service account (BigQuery Data Editor + Job User),
#    Python 3.12+, gcloud CLI, a Gemini API key with prepaid credits
cp .env.example .env            # fill in project, key file path, Gemini key and model
set -a; source .env; set +a
export GCP_KEYFILE=<path-to-key.json>
export GOOGLE_APPLICATION_CREDENTIALS=$GCP_KEYFILE
export DBT_PROFILES_DIR=$PWD/dbt

# 2. Install
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt -r requirements-ai.txt

# 3. Load raw data (download the Olist dataset from Kaggle into data/ first)
./scripts/load_raw.sh

# 4. Build and test the warehouse
cd dbt && dbt deps && dbt build && cd ..

# 5. Enrich reviews with the LLM (start small, then scale)
python enrichment/enrich_reviews.py --limit 50 --dry-run
python enrichment/enrich_reviews.py --limit 5000

# 6. Build the LLM and gold models, then run the quality gate
cd dbt && dbt build --select tag:llm tag:gold && cd ..
python quality/validate_llm.py

# 7. Dashboard
docker run -d -p 3000:3000 --name metabase metabase/metabase
```

## Roadmap
- Text-to-SQL over the marts, with sqlglot guardrails and an evaluation set
- Customer 360 and LLM-written seller health summaries
- PySpark cleaning of the geolocation data
- Airflow orchestration, running each step in the Docker image in `docker/ai/`
- Make `fct_order_items` incremental for larger volumes
- Add `fct_payments` from the payments table (loaded, not yet modelled)
- Enrich the remaining ~35k reviews and compare a newer model against the current baseline
- Add source freshness checks and upgrade to dbt v2
