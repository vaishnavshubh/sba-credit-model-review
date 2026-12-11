"""
01_download.py
Downloads every public source into data/raw/ and records what was fetched and when
in data/raw/manifest.json. Raw files are gitignored; rerun this script to rebuild them.

Sources
- SBA 7(a) and 504 FOIA loan-level files (data.sba.gov), as of 2026-09-30
- FRED: unemployment, bank business-loan charge-off rate, real GDP
- Federal Reserve 2026 supervisory stress test scenarios (baseline, severely adverse)
"""
import io
import json
import time
from datetime import date

import pandas as pd
import requests

from config import FED_SCENARIO_URL, FRED_SERIES, RAW, SBA_BASE, SBA_DICTIONARY, SBA_FILES

HEADERS = {}  # default client headers
manifest = {"downloaded": str(date.today()), "files": {}}


def fetch(url, dest, stream=False):
    if dest.exists() and dest.stat().st_size > 0:
        print(f"  have {dest.name}")
    else:
        print(f"  get  {url}")
        for attempt in range(5):
            try:
                with requests.get(url, headers=HEADERS, stream=True, timeout=600) as r:
                    r.raise_for_status()
                    with open(dest, "wb") as fh:
                        for chunk in r.iter_content(1 << 20):
                            fh.write(chunk)
                break
            except requests.RequestException as e:
                if attempt == 4:
                    raise
                print(f"    retry after {e.__class__.__name__}")
                time.sleep(5 * (attempt + 1))
    manifest["files"][dest.name] = {"url": url, "bytes": dest.stat().st_size}


print("SBA FOIA files")
for name in list(SBA_FILES.values()) + [SBA_DICTIONARY]:
    fetch(SBA_BASE + name, RAW / name)

print("FRED series")
for sid in FRED_SERIES:
    fetch(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}", RAW / f"fred_{sid}.csv")

print("Fed 2026 stress test scenarios")
html = requests.get(FED_SCENARIO_URL, headers=HEADERS, timeout=120).text
tables = pd.read_html(io.StringIO(html))
# Domestic tables have 17 columns and 13 quarters (Q1 2026 - Q1 2029): first = baseline, second = severely adverse
dom = [t for t in tables if t.shape == (13, 17)]
assert len(dom) >= 2, "Fed page layout changed; check the scenario tables"
names = ["Date", "real_gdp_growth", "nominal_gdp_growth", "real_dpi_growth", "nominal_dpi_growth",
         "unemployment_rate", "cpi_inflation", "tsy_3m", "tsy_5y", "tsy_10y", "bbb_yield",
         "mortgage_rate", "prime_rate", "dow_index", "house_price_index", "cre_price_index", "vix"]
for label, t in zip(["baseline", "severely_adverse"], dom[:2]):
    t = t.copy()
    t.columns = names
    t.to_csv(RAW / f"fed2026_{label}.csv", index=False)
    manifest["files"][f"fed2026_{label}.csv"] = {"url": FED_SCENARIO_URL, "rows": len(t)}

(RAW / "manifest.json").write_text(json.dumps(manifest, indent=2))
print("done")
