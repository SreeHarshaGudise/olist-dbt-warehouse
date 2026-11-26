#!/usr/bin/env bash
set -euo pipefail
LOCATION=US

bq show --dataset "$GCP_PROJECT:raw" >/dev/null 2>&1 || \
  bq --location=$LOCATION mk --dataset "$GCP_PROJECT:raw"

load () {  # $1 = table, $2 = csv file, $3 = optional explicit schema
  echo "Loading $1 ..."
  if [ -n "${3:-}" ]; then
    bq --location=$LOCATION load --replace \
       --source_format=CSV --skip_leading_rows=1 --allow_quoted_newlines \
       "$GCP_PROJECT:raw.$1" "data/$2" "$3"
  else
    bq --location=$LOCATION load --replace --autodetect \
       --source_format=CSV --skip_leading_rows=1 --allow_quoted_newlines \
       "$GCP_PROJECT:raw.$1" "data/$2"
  fi
}

load customers             olist_customers_dataset.csv
load orders                olist_orders_dataset.csv
load order_items           olist_order_items_dataset.csv
load order_payments        olist_order_payments_dataset.csv
load order_reviews         olist_order_reviews_dataset.csv
load products              olist_products_dataset.csv
load sellers               olist_sellers_dataset.csv
# all-text file: autodetect can't find the header, so give the schema explicitly
load category_translation  product_category_name_translation.csv \
     product_category_name:STRING,product_category_name_english:STRING
echo "Raw load complete"
