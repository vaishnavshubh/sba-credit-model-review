# Data sources

All sources are public and free. Downloaded 11 December 2026 by `src/01_download.py`, which also writes `data/raw/manifest.json` (URL and size of every file).

| Source | URL | What we use | Terms |
|---|---|---|---|
| SBA 7(a) & 504 FOIA loan-level data (6 CSVs, as of 30 Sep 2026) | https://data.sba.gov/dataset/7a-504-foia | Every 7(a) and 504 loan approved FY1991 to FY2026 (2,207,426 rows): amount, guarantee, approval date, processing method, rate (7(a) from FY2009), term, NAICS, state, business type and age, franchise, collateral, jobs, status, paid-in-full date, charge-off date and gross charge-off amount. Borrower names and street addresses are dropped at load. | US government public data, released under FOIA |
| SBA 7(a) & 504 FOIA data dictionary | https://data.sba.gov/sites/default/files/uploaded_resources/7a_504_foia_data_dictionary.xlsx | Field definitions and loan status codes | US government public data |
| FRED: UNRATE | https://fred.stlouisfed.org/series/UNRATE | Monthly unemployment rate, averaged to quarters | Public (BLS via FRED) |
| FRED: CORBLACBS | https://fred.stlouisfed.org/series/CORBLACBS | Charge-off rate on business loans, all commercial banks (benchmark) | Public (Federal Reserve via FRED) |
| FRED: GDPC1 | https://fred.stlouisfed.org/series/GDPC1 | Real GDP (context) | Public (BEA via FRED) |
| Federal Reserve 2026 supervisory stress test scenarios | https://www.federalreserve.gov/publications/2026-stress-test-scenarios.htm | Baseline and severely adverse paths, Q1 2026 to Q1 2029 (unemployment rate used); final scenarios released 4 Feb 2026 | US government public data |

Reference tables in `data/reference/` (state to Census region, NAICS 2-digit to sector) were written by hand from the Census Bureau's region definitions and the NAICS 2022 sector list.

Context (not loaded as data): interagency Revised Guidance on Model Risk Management (Federal Reserve SR 26-2, OCC Bulletin 2026-13, April 2026), which replaced SR 11-7 and frames the review around conceptual soundness, outcomes analysis and ongoing monitoring.
