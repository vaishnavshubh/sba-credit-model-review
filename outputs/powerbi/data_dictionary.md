# Data dictionary: BigQuery dataset `sba_credit`

Built by `cloudshell/run_bigquery.sh`. Rates are decimals (0.035 = 3.5%). Dollars are US dollars unless the column says `musd` (millions).

## `loan_scores` (one row per loan, 1,171,027 rows)

| Column | Meaning |
|---|---|
| loan_id | Row id assigned by this project (not an SBA id) |
| program | 7(a) or 504 |
| approval_fy / approval_date | Federal fiscal year (Oct-Sep) and date approved |
| sample_window | Development (FY2003-2011), Out-of-time (FY2012-2015), Recent (FY2016-2021) |
| method_group | Express, Preferred lender, Standard, Small loan / mission, Other 7(a), or 504 |
| business_type / business_age | Corporation, individual, partnership / harmonized business age |
| sector / region / project_state | NAICS sector, Census region, project state |
| size_band / term_band | Approved-amount band / term band (7(a) term is unreliable on charged-off loans; do not use it) |
| gross_approval | Approved loan amount |
| is_franchise / has_collateral | Flags from the SBA file |
| default_5y | 1 if charged off within 5 years of approval |
| chargeoff_5y_amount | Gross charge-off amount if default_5y = 1, else 0 |
| pd_champion / pd_challenger | Predicted 5-year default probability, as built (trained FY2003-2011) |
| pd_champion_recal / pd_challenger_recal | Same, recalibrated on FY2012-2013 loans |

## Reporting views

| View | Grain | Key columns |
|---|---|---|
| v_calibration_deciles | program, model, sample_window, decile | loans, actual_default_rate, predicted_default_rate, predicted_default_rate_recalibrated, loss_rate |
| v_vintage | program, approval_fy | loans, approved_musd, actual_default_rate, predicted_* (as built and recalibrated), loss_rate |
| v_segment_long | program, sample_window, dimension, segment | loans, approved_musd, actual_default_rate, predicted_champion, predicted_challenger, loss_rate |
| v_scenario_quarterly | program, dimension, segment, scenario, quarter | quarter_start (date), unemployment_lagged, quarterly_chargeoff_rate, annualized_chargeoff_rate |

## Review tables (loaded from `outputs/tables/`)

| Table | Grain | Notes |
|---|---|---|
| performance_by_window | program, model, window | auc, gini, ks, brier, actual and predicted default rate |
| calibration_deciles | program, model, window, decile | Python version of the decile view |
| stability_psi | program, item, window | psi for the score and each input, vs development |
| segment_performance | program, dimension, segment (out-of-time) | gini_champion, gini_challenger, predicted vs actual |
| vintage_tracking | program, approval_fy | gini per vintage |
| tradeoff_curves | program, model, approval_rate | default_rate and loss_rate of the approved loans |
| recalibration_check | program, model, check_window | predicted before and after recalibration |
| rate_variant | model variant | auc and gini with and without the interest rate |
| leakage_check | program, loan_status | share of whole-year terms and round amounts |
| model_disagreements | program, case | profile of loans the two models rank very differently |
| champion_coefficients / challenger_drivers | feature | logistic coefficients and odds ratios; mean absolute contribution |
| scenario_losses | program, dimension, segment | book_share, severity, cumulative charge-off and loss per $1B under baseline and severely adverse, stress_increment, stress_multiple |
| scenario_rates | program, dimension, segment, scenario, quarter | quarterly_chargeoff_rate |
| macro_fit | program, lag_quarters | log-likelihood used to pick the unemployment lag |
| chargeoff_panel / bank_benchmark | quarter | SBA charge-off rates vs all-bank business-loan rate (FRED) |
| vintage_summary | program, approval_fy | loans, defaults, loss rate, field completeness |
