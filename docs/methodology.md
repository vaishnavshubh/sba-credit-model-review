# Methodology

How every number in the memo and case study is produced. Scripts run in order from `src/`; each writes to `outputs/tables/`, and `outputs/results.json` holds the headline figures.

## 1. Data

| Source | Use | Script |
| --- | --- | --- |
| SBA 7(a) and 504 FOIA files, as of 2026-09-30 (6 CSVs, ~0.9 GB, 2.2M loans) | Loans, outcomes, segments | `01_download.py` |
| SBA data dictionary | Field meanings and status codes | `01_download.py` |
| FRED: UNRATE, CORBLACBS, GDPC1 | Unemployment history, bank charge-off benchmark | `01_download.py` |
| Federal Reserve 2026 stress test scenarios (baseline, severely adverse) | Unemployment paths, Q1 2026 to Q1 2029 | `01_download.py` |

Borrower names and street addresses are dropped when the files are loaded and never stored.

## 2. Modeling table (`02_build_tables.py`, `sql/duckdb/`)

- **Loans in scope:** disbursed 7(a) and 504 loans (status PIF, CHGOFF or EXEMPT) approved FY2003-FY2021. Cancelled and undisbursed loans are excluded.
- **Default:** charged off within 5 years of approval (`ChargeOffDate <= ApprovalDate + 5 years`). Every loan in scope is at least 5 years old at the file date, so a loan SBA shows as EXEMPT (active, status withheld under FOIA Exemption 4) is known to have survived 5 years.
- **Windows:** development FY2003-2011, out-of-time FY2012-2015, recent FY2016-2021. The recent window overlaps the CARES Act, which paid 7(a) and 504 borrowers' loan payments for several months in 2020-2021.
- **Harmonized fields:** SBA changed the business-age answers over time; they are mapped to Startup, New (under 2 years), Existing (2+ years), Change of ownership (added FY2018, treated as Existing in the models) and Unknown. Processing methods are grouped into Express, Preferred lender, Standard, Small loan / mission and Other.
- **Known gaps:** `InitialInterestRate` is blank for every 7(a) loan before FY2009; 504 has no rate field.

## 3. Models (`03_train_models.py`)

| | Champion | Challenger |
| --- | --- | --- |
| Algorithm | Logistic regression (L2), one-hot banded inputs | LightGBM gradient boosting, early stopping on a random 20% of development loans |
| 7(a) inputs | Processing method, business type, business age, industry, region, size band, guarantee band, jobs band, franchise, revolver, collateral | Same, plus continuous amount, guarantee share and jobs |
| 504 inputs | Business type, business age, industry, region, size band, term band, third-party ratio band, jobs band, franchise, collateral | Same, plus continuous amount, term, third-party ratio and jobs |

**Leakage test.** A field fixed at approval should look alike for good and bad loans. `TermInMonths` fails for 7(a): 9.1% of charged-off loans show a whole-year term against 84.5% of paid-off loans, so SBA revises it after approval. Term is excluded from both 7(a) models (`leakage_check.csv`). 504 terms are whole years for every status and are kept.

**Interest-rate test.** Because the rate exists only from FY2009, a separate challenger is trained on FY2010-2013 loans with and without the rate and tested on FY2014-2015 (`rate_variant.csv`).

## 4. Review tests (`04_review.py`)

| Test | Measure | Output |
| --- | --- | --- |
| Rank-ordering | AUC, Gini (2 x AUC - 1), KS, Brier score per window | `performance_by_window.csv` |
| Calibration | Actual vs predicted default rate by score decile | `calibration_deciles.csv` |
| Stability | PSI of the score on development deciles; PSI of each categorical input | `stability_psi.csv` |
| Segments | Default rate, predicted rate and Gini by segment, out-of-time window (segments with 500+ loans and 20+ defaults) | `segment_performance.csv` |
| Vintages | Actual vs predicted per approval year | `vintage_tracking.csv` |
| Business trade-off | Approve the safest X% of out-of-time loans; default rate and charged-off dollars / approved dollars | `tradeoff_curves.csv` |
| Disagreements | Loans in one model's safest 30% and the other's riskiest 10% | `model_disagreements.csv` |
| Recalibration (condition test) | Logistic recalibration on the logit of the score, fitted on FY2012-2013, checked on FY2014-2015 and FY2016-2021 | `recalibration_check.csv` |

PSI = sum over bins of (actual share - expected share) x ln(actual share / expected share). Common reading: under 0.10 stable, 0.10-0.25 watch, over 0.25 review.

## 5. Downturn scenarios (`05_scenarios.py`)

1. Quarterly panel 2003Q1-2026Q2 from all loans since FY1991: loans outstanding at the start of each quarter and loans charged off during it, by program and segment.
2. Per segment, a binomial GLM: logit(quarterly charge-off rate) = a + b x unemployment rate lagged L quarters. L is chosen per program by log-likelihood (0 for 7(a), 4 for 504; `macro_fit.csv`). Fit on 2003-2019 to keep the CARES Act quarters out.
3. Unemployment path: FRED quarterly averages to 2025Q4, then the Fed scenario.
4. Nine-quarter cumulative charge-off rate x segment loss severity (gross charge-off / approved amount on FY2003-2015 charged-off loans) x segment share of today's active book (EXEMPT loans, by approved amount), per $1B of book.
5. **Which cut sets the total.** Each cut (product, industry, size) is a separate set of fits, so the totals differ: severe 9-quarter loss per $1B of 7(a) is $28M by size, $39M by product and $75M by industry. Express was 73% of 7(a) loans approved FY2005-2008 but is 30% of today's active book (24% vs 6% of dollars). A segment's history carries the mix it had then, so each industry's 2009 charge-offs include many Express loans the book no longer holds. The product cut adjusts for the biggest mix shift, so it sets the headline; the size cut is the low end. Recorded in `results.json` (`scenario.programs.*.total_by_cut`, `scenario.express_mix_7a`).

## 6. Limits

- SBA-guaranteed loans are selected by lenders; results demonstrate the method, not a bank's portfolio.
- No borrower financials, credit scores or collateral values are public.
- Charge-off lags default; gross charge-off ignores recoveries; approved amount stands in for outstanding balance.
- The scenario model uses one macro driver and no seasoning or vintage terms, and its total depends on the segment cut ($28M-$75M severe per $1B of 7(a); see 5.5).

## Reproduce

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cd src
python 01_download.py && python 02_build_tables.py && python 03_train_models.py
python 04_review.py && python 05_scenarios.py && python 06_figures.py
```

Run time is about 5 minutes on a 4-core machine. `cloudshell/run_bigquery.sh` runs the same steps in Google Cloud Shell and publishes the results to BigQuery.
