# Power BI dashboard spec: model review for credit officers

**Audience:** credit officers and the credit committee, not modelers.
**Question it answers:** Does the model work, where does it fail, and what happens in a downturn?
**Source:** BigQuery dataset `sba_credit` (built by `cloudshell/run_bigquery.sh`). Connect with Power BI Desktop > Get data > Google BigQuery, Import mode.

## Tables to import

| BigQuery object | Grain | Used on |
| --- | --- | --- |
| `loan_scores` | One row per loan (1.17M) | Page 1 cards, slicers |
| `v_calibration_deciles` | Program x model x window x decile | Page 1 |
| `performance_by_window` | Program x model x window | Page 1 |
| `v_vintage` | Program x approval year | Page 2 |
| `v_segment_long` | Program x window x dimension x segment | Page 2 |
| `stability_psi` | Program x item x window | Page 2 |
| `tradeoff_curves` | Program x model x approval rate | Page 3 |
| `scenario_losses` | Program x dimension x segment | Page 4 |
| `v_scenario_quarterly` | Program x segment x scenario x quarter | Page 4 |
| `bank_benchmark` | Quarter | Page 4 |

Relationships are not needed: every visual reads one table. Use a shared **Program** slicer by syncing slicers across tables with the same values (7(a), 504), or a disconnected program table with `TREATAS` in the measures.

## Measures (DAX)

```DAX
Actual default rate = AVERAGE(loan_scores[default_5y])
Predicted (challenger) = AVERAGE(loan_scores[pd_challenger])
Predicted (champion) = AVERAGE(loan_scores[pd_champion])
Actual / predicted = DIVIDE([Actual default rate], [Predicted (challenger)])
Loss rate = DIVIDE(SUM(loan_scores[chargeoff_5y_amount]), SUM(loan_scores[gross_approval]))
Loans = COUNTROWS(loan_scores)
Approved $M = SUM(loan_scores[gross_approval]) / 1e6
Stress multiple = DIVIDE(SUM(scenario_losses[loss_per_1b_severely_adverse]), SUM(scenario_losses[loss_per_1b_baseline]))
Extra stress loss $M = SUM(scenario_losses[stress_increment]) / 1e6
```

Never average a column that is already a rate across rows of different size (for example `actual_default_rate` in `v_segment_long`); weight it by `loans`, or compute from `loan_scores`.

## Pages (story order)

1. **Does it work?** Cards: loans, actual default rate, Gini out-of-time (challenger, champion). Clustered columns: Gini by window and model (`performance_by_window`). Line: actual vs predicted by decile for the out-of-time window (`v_calibration_deciles`), with a toggle for recalibrated predictions.
2. **Where does it fail?** Line: actual vs predicted by approval year (`v_vintage`), with window shading. Bar: Gini or actual/predicted by segment, with a slicer on `dimension` (`v_segment_long`). Table: PSI by item, conditional formatting at 0.10 and 0.25 (`stability_psi`).
3. **What does it buy?** Line: default rate of approved loans vs approval rate, both models (`tradeoff_curves`). Card: charged-off dollars saved by the challenger at the chosen approval rate (what-if parameter for approval rate).
4. **What happens in a downturn?** Line: annualized charge-off rate by quarter, baseline vs severely adverse (`v_scenario_quarterly`), segment slicer. Bar: book share vs share of extra stress loss (`scenario_losses`). Line: SBA vs bank charge-off history (`bank_benchmark`).

## Filters

Program (all pages), sample window (pages 1-2), segment dimension (page 2), scenario (page 4). Put slicers in one row across the top.

## Publishing

Power BI's free tier cannot publish a public link. Save the report as `powerbi/sba-credit-model-review.pbix`, export each page to PNG into `outputs/figures/powerbi/`, and link those from the README and case study.
