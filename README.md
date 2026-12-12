# Should the Bank Approve This Small-Business Default Model?

**📄 Case study: https://vaishnavshubh.github.io/sba-credit-model-review/** · **📊 [Power BI dashboard](#power-bi-dashboard)** · **📝 [Model review memo](docs/model-review-memo.md)**

An independent, business-lens review of two credit models that predict which small-business loans will default. I built a simple model and a complex one the way a model team would, then reviewed them the way a credit officer and a model validator would: does it rank risk, are its numbers right, where does it break, and what happens in a recession? The answer is a one-page **approve / approve with conditions / reject** memo with a monitoring plan.

Built entirely on **real public data**: 1.17 million SBA 7(a) and 504 loans approved FY2003 to FY2021 (SBA file as of September 2026), FRED, and the Federal Reserve's 2026 stress test scenarios.

**Shubh Vaishnav** · [LinkedIn](https://www.linkedin.com/in/shubh-vaishnav/) · [Portfolio](https://vaishnavshubh.github.io/) · shubh.vaishnav.sv@gmail.com

---

## Results at a glance

| | Result |
|---|---|
| **Decision** | **7(a): approve the complex model with five conditions. 504: do not approve.** |
| **Simple vs complex** | Overall the gap is small (Gini **0.27 vs 0.24** on newer loans), but above $150K the simple model stops ranking risk entirely (Gini about **0**), and that is where most of the dollars are |
| **Are the numbers right?** | No. Both models predict **10-11%** default on FY2012-2015 loans that actually defaulted at **3.5%**. A recalibration brings it to **3.2% vs 3.7%** actual |
| **A trap the review caught** | SBA revises the loan term after a loan is charged off. Left in, it made the complex model look near-perfect (AUC **0.96**). It was removed |
| **In a downturn** | Under the Fed's severely adverse scenario, 9-quarter losses per $1B of 7(a) loans rise from **$24.6M to $39.0M**. Express loans are **6%** of the book but **39%** of the extra loss |

## The problem in one paragraph

A model team hands the credit committee a prototype that rates small-business loans by their chance of default. Before anyone relies on it for approvals, pricing or reserves, someone has to answer the questions a business leader would ask: does it separate good loans from bad ones, are its default rates believable, does it work for every kind of loan we make, what will credit officers push back on, and how bad do losses get if the economy turns? I answered those questions on 1.17 million real SBA-guaranteed loans, testing each model on loans it never saw, from later years.

## Who this README is for

- **Business and non-technical readers:** the [case study](https://vaishnavshubh.github.io/sba-credit-model-review/) tells the story in two minutes, and the [memo](docs/model-review-memo.md) is what I would hand a chief credit officer.
- **Technical reviewers:** start with the [methodology](docs/methodology.md), then the [code guide](#code-guide) below.

## Tech stack

| Layer | Tools |
|---|---|
| Data sources | SBA 7(a) & 504 FOIA loan files, FRED, Federal Reserve 2026 stress test scenarios |
| Ingestion and SQL | **Python** (requests, pandas) and **DuckDB SQL**: scripted downloads, typed and harmonized loan tables, data-quality checks |
| Models | **scikit-learn** logistic regression (champion), **LightGBM** gradient boosting (challenger) |
| Review | Gini, KS, calibration by decile, PSI, segment analysis, approval-rate trade-off curves, recalibration |
| Scenarios | **statsmodels** binomial GLM linking charge-offs to unemployment, Fed 2026 baseline and severely adverse paths |
| Warehouse | **Google BigQuery** (free tier): loan-level scores, review tables and SQL reporting views |
| Dashboard | **Power BI** on BigQuery |
| Automation | One-command cloud build in Google Cloud Shell; GitHub Actions publishes the case study |

## Approach

1. **Frame the question:** should the business approve the model, and under what conditions? Three hypotheses: a simple model is nearly as good (H1), performance breaks in segments that matter (H2), downturn losses concentrate in a few segments (H3)
2. **Check the data:** 2.2 million loans since 1991; status codes, missing fields (the interest rate starts only in FY2009) and label changes over time
3. **Define default without bias:** charged off within 5 years of approval, using only loans old enough for that to be known
4. **Build two models:** an explainable logistic scorecard and a LightGBM challenger, trained on FY2003-2011 loans only
5. **Review them:** test on FY2012-2015 and FY2016-2021 loans for rank-ordering, calibration, stability, segment performance and the business trade-off between approvals and losses
6. **Stress them:** link charge-off rates to unemployment and project 9 quarters under the Fed's 2026 scenarios
7. **Decide:** a memo with the recommendation, five conditions and a monitoring plan with triggers

<p align="center">
  <img src="outputs/figures/vintage_calibration.png" width="48%" alt="Actual vs predicted default rate by approval year">
  <img src="outputs/figures/segment_gini.png" width="48%" alt="Gini by loan size and processing method">
</p>
<p align="center">
  <img src="outputs/figures/tradeoff_curve.png" width="48%" alt="Default rate of approved loans vs approval rate">
  <img src="outputs/figures/stress_concentration.png" width="48%" alt="Book share vs share of extra stress loss">
</p>

## Key findings

- **H1, partly true.** Across all loans the complex model adds only 3-6 Gini points, and at an 80% approval rate both approve books with nearly the same loss rate (0.97% vs 0.99%). It earns its keep at strict cut-offs (approving half: 2.1% vs 2.4% default) and inside the larger loan sizes, where the simple model can't rank at all.
- **H2, true.** Both models think startups are no riskier than established firms, yet startups defaulted at 4.6% against 2.95%. For 504 loans the models stop working on recent vintages.
- **The model is already drifting.** The score's stability index is 0.26 to 0.43, past the 0.25 review trigger, because the mix of loan programs changed and SBA changed its business-age form in 2018. A model retrained on post-2010 loans does better (Gini 0.36 vs 0.27), and adding the interest rate lifts it to 0.40.
- **H3, true by product and size, not industry.** Express and sub-$150K loans carry about 40% of the extra stress loss each while holding 6% and 4% of the book. The hardest-hit industries lose roughly in proportion to their size.

## Power BI dashboard

A four-page Power BI report on the BigQuery views, one business question per page. Power BI has no free public link, so the pages are shown below; the report itself is [`powerbi/sba-credit-model-review.pbix`](powerbi/sba-credit-model-review.pbix) (opens in Power BI Desktop, which asks for a BigQuery sign-in to refresh).

**1. Does it work?** The model ranks risk, but predicts about 3x too many defaults.
![Power BI page 1: Does it work?](outputs/figures/powerbi/page1-does-it-work.png)

**2. Where does it fail?** After 2011, in every segment, on a loan mix that has drifted.
![Power BI page 2: Where does it fail?](outputs/figures/powerbi/page2-where-does-it-fail.png)

**3. What does the better model buy?** About $19M fewer charge-offs at an 80% approval rate, more at stricter cut-offs.
![Power BI page 3: What does the better model buy?](outputs/figures/powerbi/page3-what-does-the-better-model-buy.png)

**4. What happens in a downturn?** Losses per $1B of 7(a) rise from $24.6M to $39.0M; Express is 6% of the book but 39% of the extra loss.
![Power BI page 4: What happens in a downturn?](outputs/figures/powerbi/page4-what-happens-in-a-downturn.png)

## Caveats

- SBA-guaranteed loans are a slice of small-business lending that lenders choose to send to SBA, so this shows the method, not a bank's portfolio.
- No borrower financials or credit scores are public, which is why both models are far weaker than a bank's would be.
- Default is measured as charge-off, which lags the first missed payment; gross charge-offs ignore recoveries; approved amounts stand in for balances.
- The scenario model uses one driver (unemployment) and is a sizing tool, not a regulatory stress test. Its total depends on how the book is cut ($28M by size, $39M by product, $75M by industry, severe, per $1B of 7(a)); the product cut is used because Express loans were far more common before 2009 than in today's book.

---

## Code guide

The pipeline runs top to bottom. Each file has a header explaining what it does and why.

### Python and SQL pipeline: [`src/`](src/), [`sql/duckdb/`](sql/duckdb/)
| File | What it does |
|---|---|
| [`config.py`](src/config.py) | Paths, file names and the modeling design (windows, default horizon); no secrets |
| [`01_download.py`](src/01_download.py) | Downloads the SBA files, FRED series and Fed 2026 scenarios; writes a manifest |
| [`02_build_tables.py`](src/02_build_tables.py) | Runs the DuckDB SQL below, checks the results and writes the modeling table |
| [`01_stg_loans.sql`](sql/duckdb/01_stg_loans.sql) | One typed row per loan for both programs; harmonizes business age and processing method; drops names and addresses |
| [`02_model_loans.sql`](sql/duckdb/02_model_loans.sql) | Loans in scope, bands, sample windows and the 5-year default label |
| [`03_train_models.py`](src/03_train_models.py) | Leakage check, champion and challenger for each program, interest-rate variant |
| [`04_review.py`](src/04_review.py) | Every review test, recalibration check and `outputs/results.json` |
| [`05_scenarios.py`](src/05_scenarios.py) | Quarterly charge-off panel, unemployment link, Fed scenario losses, bank benchmark |
| [`06_figures.py`](src/06_figures.py) | Figures for this README and the case study |

### Cloud build, outputs and site
| File | What it does |
|---|---|
| [`cloudshell/run_bigquery.sh`](cloudshell/run_bigquery.sh) | One-command build in Google Cloud Shell: runs the pipeline and loads BigQuery |
| [`sql/bigquery/`](sql/bigquery/) | Reporting views for Power BI: calibration deciles, vintages, segments, scenario paths |
| [`outputs/`](outputs/) | Results JSON, review tables, figures and the [BigQuery data dictionary](outputs/powerbi/data_dictionary.md) |
| [`docs/`](docs/) | [Memo](docs/model-review-memo.md), [methodology](docs/methodology.md), [dashboard spec](docs/dashboard-spec.md) |
| [`data/SOURCES.md`](data/SOURCES.md) | Source URLs and download dates (raw data is downloaded, never committed) |
| [`.github/workflows/pages.yml`](.github/workflows/pages.yml) · [`site/build_page.py`](site/build_page.py) | Builds the case study from `outputs/` and publishes it to GitHub Pages |

## Run it

**On a laptop (DuckDB, about 1 GB of downloads, ~5 minutes):**
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cd src && python 01_download.py && python 02_build_tables.py && python 03_train_models.py
python 04_review.py && python 05_scenarios.py && python 06_figures.py
```

**On BigQuery (Google Cloud Shell, no key file needed):**
```bash
git clone https://github.com/vaishnavshubh/sba-credit-model-review && cd sba-credit-model-review
export GCP_PROJECT_ID=<your-project-id>
bash cloudshell/run_bigquery.sh
```
The whole build stays inside BigQuery's free tier.
