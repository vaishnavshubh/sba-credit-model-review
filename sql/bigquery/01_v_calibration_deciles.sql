-- Calibration by score decile, computed in BigQuery from the loan-level scores.
-- One row per program x model x sample window x decile. Power BI: "Does it work?" page.
create or replace view `{project}.sba_credit.v_calibration_deciles` as
with long as (
  select program, sample_window, default_5y, chargeoff_5y_amount, gross_approval,
         'Champion (logistic)' as model, pd_champion as pd, pd_champion_recal as pd_recal
  from `{project}.sba_credit.loan_scores`
  union all
  select program, sample_window, default_5y, chargeoff_5y_amount, gross_approval,
         'Challenger (LightGBM)', pd_challenger, pd_challenger_recal
  from `{project}.sba_credit.loan_scores`
),
ranked as (
  select *, ntile(10) over (partition by program, model, sample_window order by pd) as decile
  from long
)
select program, model, sample_window, decile,
       count(*)                                   as loans,
       avg(default_5y)                            as actual_default_rate,
       avg(pd)                                    as predicted_default_rate,
       avg(pd_recal)                              as predicted_default_rate_recalibrated,
       safe_divide(sum(chargeoff_5y_amount), sum(gross_approval)) as loss_rate
from ranked
group by program, model, sample_window, decile;
