# Model review memo: small-business loan default models

**To:** Chief Credit Officer, Small Business Lending
**From:** Credit Risk Analytics (independent review)
**Re:** Approval request for the prototype 5-year default models (7(a) and 504)
**Data:** SBA 7(a) and 504 loan-level files as of Sep 30, 2026; 1,171,027 loans approved FY2003 to FY2021

## Decision

| Program | Recommendation | In one line |
| --- | --- | --- |
| 7(a) | **Approve the challenger with conditions** | It ranks risk in the loan sizes that carry the dollars, but its default rates are about 3x too high and must be recalibrated before any use. |
| 504 | **Do not approve** | On recent loans it no longer ranks risk (Gini 0.12 for the challenger, -0.09 for the champion), and too few loans default to rebuild it reliably. |

## What we tested and what we found

**1. A simple model ranks almost as well overall, but not where the dollars are (H1: partly supported).**
On FY2012-2015 loans the challenger's Gini is 0.27 against 0.24 for the logistic champion. At an 80% approval rate the two approve books with nearly the same loss rate (0.97% vs 0.99% of approved dollars, about $19M on $64B). But inside the loan-size bands above $150K, which hold most of the dollars, the champion's Gini falls to about zero (-0.02 for $1M and up, -0.01 for $150K-$350K) while the challenger still ranks (0.17 and 0.23). Source: `outputs/tables/segment_performance.csv`, `tradeoff_curves.csv`.

**2. Both models are badly calibrated on newer loans.**
They learned from FY2003-2011 loans, when 14.9% of 7(a) loans defaulted within 5 years. Loans approved FY2012-2015 defaulted at 3.5%, yet the models predict 10-11%. A two-parameter recalibration fitted on FY2012-2013 loans brings the FY2014-2015 prediction to 3.2% against an actual 3.7%. Source: `performance_by_window.csv`, `recalibration_check.csv`.

**3. Performance degrades in segments that matter (H2: supported).**
- Above $150K the champion stops ranking risk (see finding 1).
- Both models rate startups as no riskier than established businesses (challenger: 9.6% vs 10.0% predicted), but startups actually defaulted at 4.6% against 2.95%. Credit officers will rightly push back here.
- For 504 loans rank-ordering collapses on recent vintages, and the score distribution has shifted far from development (PSI above 0.9).

**4. The development window is stale, and it shows in stability.**
The 7(a) score PSI is 0.26-0.27 out-of-time and 0.34-0.43 on recent loans, above the usual 0.25 review trigger. The input that moved most is the processing-method mix (PSI 0.42): Express lending shrank and Preferred Lender grew. SBA also changed the business-age answers in FY2018 (PSI 1.0 on recent loans). A challenger retrained on FY2010-2013 loans scores Gini 0.36 on FY2014-2015, against 0.27 for the approved design; adding the interest rate (reported only from FY2009) lifts it to 0.40. Source: `stability_psi.csv`, `rate_variant.csv`.

**5. A data field leaked the outcome, and the review caught it.**
SBA's `TermInMonths` is revised after approval on charged-off 7(a) loans: only 9% of them show a whole-year term, against 85% of paid-off loans. With term in the model, the challenger looked near-perfect (AUC 0.96). Term was removed from both 7(a) models. Source: `leakage_check.csv`.

**6. In a downturn, losses concentrate by product and loan size, not by industry (H3: supported, with a twist).**
Under the Fed's 2026 severely adverse scenario (unemployment peaks at 10%), 9-quarter losses per $1B of today's 7(a) book rise from $24.6M to $39.0M. Express loans are 5.8% of the book but 39% of the extra loss; loans under $150K are 3.7% of the book but 41.5% of it. The three hardest-hit industries (retail, construction, accommodation and food) carry 42% of the extra loss on 40.5% of the book, so industry alone is not where the risk concentrates. For 504, losses rise from $8.2M to $23.2M per $1B. Source: `scenario_losses.csv`.

## Conditions for the 7(a) approval

1. **Recalibrate before use.** Refit the calibration on the newest fully seasoned vintages and refresh it every year. Until then, use the score for ranking and referral only, not for pricing or reserves.
2. **Retrain on post-2010 loans within 12 months**, with the interest rate and fixed/variable flag as inputs.
3. **Startup overlay.** Route startups to manual review, or add a startup adjustment, until the model's startup ranking is fixed.
4. **Keep `TermInMonths` out** of any model built on SBA FOIA data, and add a leakage test to the build checklist.
5. **Downturn limits.** Set concentration limits for Express and sub-$150K loans and tighten their cut-offs when unemployment rises.

## Monitoring plan

| Metric | Check | Trigger for re-review |
| --- | --- | --- |
| Score PSI vs last validation | Quarterly | Above 0.25 |
| Gini on loans seasoned 2+ years | Quarterly | Down more than 5 points from validation |
| Actual / predicted default rate | Quarterly, by vintage | Outside 0.8-1.25 for two quarters in a row |
| Same ratio for Express, sub-$150K, startups | Quarterly | Outside 0.8-1.25 for two quarters |
| Input mix (method, business age, size) | Quarterly | Any input PSI above 0.25, or a form/label change |
| Unemployment rate | Monthly | Up 1 point in 12 months: run the stress view and review cut-offs |

## Limits of this review

SBA-guaranteed loans are a slice of small-business lending that lenders choose to send to SBA, so these results show the method, not a bank's own portfolio. The public file has no borrower financials or credit scores, which is why both models are much weaker than a bank's would be. Charge-off is used as the default event; it lags the first missed payment by a year or more, and gross charge-off amounts ignore recoveries. The scenario model is a simple link between charge-off rates and unemployment, fitted on 2003-2019 and applied to approved amounts as a stand-in for balances. Its total depends on how the book is cut: $28M (by size), $39M (by product) or $75M (by industry) per $1B under the severe path. Industry histories include the Express loans that dominated 7(a) before 2009 (73% of loans then, 30% of today's book), so the product cut is used for the headline and the industry figure is read only for shares.
