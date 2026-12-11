"""Shared paths and settings for the pipeline."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"
OUT = ROOT / "outputs"
TABLES = OUT / "tables"
FIGS = OUT / "figures"
PBI = OUT / "powerbi"
DB = INTERIM / "sba.duckdb"

for p in (RAW, INTERIM, PROCESSED, TABLES, FIGS, PBI):
    p.mkdir(parents=True, exist_ok=True)

# SBA publishes the FOIA files quarterly; the as-of tag is part of each file name.
SBA_ASOF = "260930"              # files as of 2026-09-30
SBA_ASOF_DATE = "2026-09-30"
SBA_BASE = "https://data.sba.gov/sites/default/files/uploaded_resources/"
SBA_FILES = {
    "7a_1991_1999": f"FOIA_7a_FY1991_FY1999_asof_{SBA_ASOF}.csv",
    "7a_2000_2009": f"FOIA_7a_FY2000_FY2009_asof_{SBA_ASOF}.csv",
    "7a_2010_2019": f"FOIA_7a_FY2010_FY2019_asof_{SBA_ASOF}.csv",
    "7a_2020_now": f"FOIA_7a_FY2020_Present_asof_{SBA_ASOF}.csv",
    "504_1991_2009": f"FOIA_504_FY1991_FY2009_asof_{SBA_ASOF}.csv",
    "504_2010_now": f"FOIA_504_FY2010_Present_asof_{SBA_ASOF}.csv",
}
SBA_DICTIONARY = "7a_504_foia_data_dictionary.xlsx"

FRED_SERIES = {
    "UNRATE": "Unemployment rate, monthly, %",
    "CORBLACBS": "Charge-off rate on business loans, all commercial banks, quarterly, % annualized",
    "GDPC1": "Real GDP, quarterly, billions of chained 2017 dollars",
}
FED_SCENARIO_URL = "https://www.federalreserve.gov/publications/2026-stress-test-scenarios.htm"

# ---- modeling design (see docs/methodology.md) ----
DEFAULT_YEARS = 5                 # default = charged off within 5 years of approval
DEV_FY = (2003, 2011)             # development (training) vintages
OOT_FY = (2012, 2015)             # out-of-time test vintages
RECENT_FY = (2016, 2021)          # recent vintages: COVID relief period, monitoring view
RATE_DEV_FY = (2010, 2013)        # interest rate exists only from FY2009 on
RATE_OOT_FY = (2014, 2015)
SEED = 42
