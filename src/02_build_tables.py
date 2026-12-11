"""
02_build_tables.py
Loads the raw SBA files into a local DuckDB database and builds:
  stg_loans    every 7(a) and 504 loan since FY1991, typed and harmonized (no names or street addresses)
  model_loans  disbursed loans approved FY2003-FY2021 with the 5-year default label
Also writes data/processed/model_loans.parquet (gitignored if large) for the modeling step,
and a data-quality table to outputs/tables/data_quality.csv.
"""
import duckdb

from config import (DB, DEFAULT_YEARS, DEV_FY, OOT_FY, PROCESSED, RAW, RECENT_FY, ROOT, TABLES)

con = duckdb.connect(str(DB))
ref = ROOT / "data" / "reference"
con.execute(f"create or replace table state_region as select * from read_csv('{ref}/state_region.csv', all_varchar=true)")
con.execute(f"create or replace table naics_sector as select * from read_csv('{ref}/naics_sector.csv', all_varchar=true)")

params = dict(raw=RAW.as_posix(), years=DEFAULT_YEARS, dev_lo=DEV_FY[0], dev_hi=DEV_FY[1],
              oot_lo=OOT_FY[0], oot_hi=OOT_FY[1], recent_hi=RECENT_FY[1])
for name in ("01_stg_loans.sql", "02_model_loans.sql"):
    sql = (ROOT / "sql" / "duckdb" / name).read_text()
    for k, v in params.items():
        sql = sql.replace("{" + k + "}", str(v))
    con.execute(sql)
    print("built", name)

# ---- checks: fail loudly if the data changes shape ----
n_stg = con.execute("select count(*) from stg_loans").fetchone()[0]
n_mod = con.execute("select count(*) from model_loans").fetchone()[0]
dup = con.execute("select count(*) - count(distinct loan_id) from stg_loans").fetchone()[0]
bad = con.execute("select count(*) from model_loans where default_5y = 1 and chargeoff_date is null").fetchone()[0]
assert dup == 0 and bad == 0, (dup, bad)
print(f"stg_loans {n_stg:,} rows; model_loans {n_mod:,} rows")

con.execute(f"""
copy (
  select program, sample_window, approval_fy,
         count(*) as loans,
         sum(default_5y) as defaults_5y,
         round(avg(default_5y), 4) as default_rate_5y,
         round(sum(gross_approval) / 1e6, 1) as approved_musd,
         round(sum(chargeoff_5y_amount) / 1e6, 1) as chargeoff_5y_musd,
         round(sum(chargeoff_5y_amount) / sum(gross_approval), 4) as loss_rate_5y,
         round(avg((naics_code is null)::int), 4) as share_missing_naics,
         round(avg((business_age = 'Unknown')::int), 4) as share_unknown_age,
         round(avg((initial_rate is null)::int), 4) as share_missing_rate
  from model_loans group by all order by program, approval_fy
) to '{TABLES}/vintage_summary.csv' (header)""")

con.execute(f"copy (select * from model_loans order by loan_id) to '{PROCESSED}/model_loans.parquet' (format parquet)")
print("wrote vintage_summary.csv and model_loans.parquet")
