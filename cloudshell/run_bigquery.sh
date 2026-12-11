#!/usr/bin/env bash
# Rebuild the whole project in YOUR Google Cloud project and publish it to BigQuery for Power BI.
#
#   1. Open https://shell.cloud.google.com (free; nothing is installed on your computer)
#   2. git clone https://github.com/vaishnavshubh/sba-credit-model-review && cd sba-credit-model-review
#   3. export GCP_PROJECT_ID=<your-project-id>
#   4. bash cloudshell/run_bigquery.sh
#
# Cloud Shell signs in as you, so no key file is needed. Nothing here writes credentials or
# project settings into the repository. Everything stays inside BigQuery's free tier
# (about 0.2 GB stored; well under 1 TB of queries a month).
set -euo pipefail

: "${GCP_PROJECT_ID:?Set GCP_PROJECT_ID first: export GCP_PROJECT_ID=your-project-id}"
LOCATION=US
DATASET=sba_credit
cd "$(dirname "$0")/.."

echo "==> Project: $GCP_PROJECT_ID"
gcloud config set project "$GCP_PROJECT_ID" >/dev/null
gcloud services enable bigquery.googleapis.com >/dev/null

echo "==> Python environment"
python3 -m venv .venv
source .venv/bin/activate
pip install -q --upgrade pip
pip install -q -r requirements.txt

echo "==> Pipeline: download (~0.9 GB), build tables, train, review, scenarios, figures"
(cd src && python 01_download.py && python 02_build_tables.py && python 03_train_models.py \
        && python 04_review.py && python 05_scenarios.py && python 06_figures.py)

echo "==> BigQuery dataset $DATASET"
bq --location="$LOCATION" mk -f --dataset "$GCP_PROJECT_ID:$DATASET" >/dev/null 2>&1 || true

echo "==> Loan-level scores (1.17M rows) -> $DATASET.loan_scores"
bq --location="$LOCATION" load --replace --source_format=PARQUET \
   "$GCP_PROJECT_ID:$DATASET.loan_scores" data/processed/scored_loans.parquet

echo "==> Review tables -> $DATASET.<table>"
for f in outputs/tables/*.csv; do
  table=$(basename "$f" .csv)
  bq --location="$LOCATION" load --replace --autodetect --source_format=CSV --skip_leading_rows=1 \
     "$GCP_PROJECT_ID:$DATASET.$table" "$f" >/dev/null
  echo "    $DATASET.$table"
done

echo "==> Reporting views"
for f in sql/bigquery/*.sql; do
  sed "s/{project}/$GCP_PROJECT_ID/g" "$f" | bq --location="$LOCATION" query --use_legacy_sql=false >/dev/null
  echo "    $(basename "$f")"
done

echo
echo "Done. In Power BI Desktop: Get data > Google BigQuery > $GCP_PROJECT_ID > $DATASET"
