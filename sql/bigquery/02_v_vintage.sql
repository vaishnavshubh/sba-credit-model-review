-- Actual vs predicted 5-year default rate by approval year. Power BI: "Where does it fail?" page.
create or replace view `{project}.sba_credit.v_vintage` as
select program, approval_fy, sample_window,
       count(*)                     as loans,
       sum(gross_approval) / 1e6    as approved_musd,
       avg(default_5y)              as actual_default_rate,
       avg(pd_champion)             as predicted_champion,
       avg(pd_challenger)           as predicted_challenger,
       avg(pd_champion_recal)       as predicted_champion_recalibrated,
       avg(pd_challenger_recal)     as predicted_challenger_recalibrated,
       safe_divide(sum(chargeoff_5y_amount), sum(gross_approval)) as loss_rate
from `{project}.sba_credit.loan_scores`
group by program, approval_fy, sample_window;
