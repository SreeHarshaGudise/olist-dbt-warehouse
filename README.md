# Olist E-commerce Data Warehouse (BigQuery + dbt)

[![dbt CI](https://github.com/SreeHarshaGudise/olist-dbt-warehouse/actions/workflows/dbt-ci.yml/badge.svg)](https://github.com/SreeHarshaGudise/olist-dbt-warehouse/actions/workflows/dbt-ci.yml)
📖 **[dbt docs & lineage](https://sreeharshagudise.github.io/olist-dbt-warehouse/)**

An analytics-ready **star schema** built from ~100k real e-commerce orders (Olist, Brazil 2016–2018).
Raw CSVs → **BigQuery** → **dbt** (staging → marts) → **Metabase**, tested automatically in CI.

## Key findings
- **Late deliveries hurt satisfaction:** late orders average **2.57 ★** vs **4.29 ★** for on-time orders.
- **8.1%** of delivered orders arrived after the promised date.
- Revenue grew steadily through 2017, with a **Black Friday spike in November 2017**.
- São Paulo (SP) is by far the largest customer state by revenue.

![Dashboard](docs/images/dashboard.png)

## Architecture
```text
Kaggle CSVs ──bq load──▶ BigQuery raw ──▶ dbt staging (views) ──▶ dbt marts (tables) ──▶ Metabase
                                              │                        ▲
                                    seed: seller_changes ──SCD2────────┘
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
```

| Table | Type | Grain |
|---|---|---|
| `fct_order_items` | Fact | one row per order item (112,650 rows) |
| `dim_customers` | SCD Type 1 | one row per real customer (96,096) |
| `dim_products` | Dimension | one row per product (32,951) |
| `dim_sellers` | **SCD Type 2** | one row per seller version (3,100) |
| `dim_date` | Generated | one row per day, 2016–2018 |

Full ERD: [`docs/erd.png`](docs/erd.png), ![dbt lineage](docs/images/lineage.png)

## Design decisions
- **Atomic grain (order item):** product and seller live at item level, so order-level metrics are a roll-up and nothing is lost.
- **`customer_unique_id`, not `customer_id`:** Olist issues a new `customer_id` per order. Keying on the real person collapsed 99,441 IDs into 96,096 customers.
- **SCD Type 2 on sellers:** built in SQL from a change-log seed using `LEAD()` windows. The fact joins on the seller version valid **at purchase time**, so history is never rewritten.
- **Surrogate keys** via `dbt_utils.generate_surrogate_key` (deterministic hashes, stable across rebuilds).
- **Degenerate dimension:** `order_id` and `order_status` stay on the fact.
- **`review_score` is order-level:** averaged per order, never summed.

![SCD2 seller history](docs/images/scd2_sellers.png)

## Data quality
- **15.8 dbt tests:** `unique`, `not_null`, `relationships`, `accepted_values`, `accepted_range`
- **Reconciliation test:** fact revenue must equal source revenue (no rows lost or duplicated by joins)
- **SCD2 integrity test:** exactly one current version per seller
- **CI:** `dbt build` runs on every push and pull request

**Issues found while profiling the source:**
- `review_id` is not unique (same review attached to multiple orders), so no uniqueness test on it
- Zip code prefixes lost leading zeros on load; restored with `lpad(..., 5, '0')`
- The category translation CSV is all text, so schema auto-detect failed; it's loaded with an explicit schema
- Raw column typo `product_name_lenght` renamed in staging

## Tech stack
BigQuery · dbt Core 1.12 · dbt_utils · Metabase (Docker) · GitHub Actions · GitHub Pages

## How to run
```bash
# 1. Prerequisites: GCP project, service account (BigQuery Data Editor + Job User), Python 3.13, gcloud CLI
export GCP_PROJECT=<your-project-id>
export GCP_KEYFILE=<path-to-key.json>
export DBT_PROFILES_DIR=$PWD/dbt

# 2. Install
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 3. Load raw data (download the Olist dataset from Kaggle into data/ first)
./scripts/load_raw.sh

# 4. Build and test everything
cd dbt && dbt deps && dbt build

# 5. Dashboard
docker run -d -p 3000:3000 --name metabase metabase/metabase
```

## What I'd do next
- Make `fct_order_items` incremental for larger volumes
- Add `fct_payments` from the payments table (loaded, not yet modelled)
- Orchestrate loads and builds with Airflow
- Add source freshness checks and upgrade to dbt v2
