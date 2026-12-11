-- One row per program x window x segment dimension x segment, so one Power BI visual can
-- switch dimensions with a slicer. Predicted rates are averages of loan-level scores.
create or replace view `{project}.sba_credit.v_segment_long` as
with base as (
  select program, sample_window, default_5y, gross_approval, chargeoff_5y_amount,
         pd_champion, pd_challenger,
         [struct('Processing method' as dimension, method_group as segment),
          struct('Industry', coalesce(sector, 'Unknown')),
          struct('Loan size', size_band),
          struct('Region', coalesce(region, 'Unknown')),
          struct('Business age', business_age),
          struct('Business type', coalesce(business_type, 'Unknown'))] as dims
  from `{project}.sba_credit.loan_scores`
)
select program, sample_window, d.dimension, d.segment,
       count(*)                  as loans,
       sum(gross_approval) / 1e6 as approved_musd,
       avg(default_5y)           as actual_default_rate,
       avg(pd_champion)          as predicted_champion,
       avg(pd_challenger)        as predicted_challenger,
       safe_divide(sum(chargeoff_5y_amount), sum(gross_approval)) as loss_rate
from base, unnest(dims) as d
group by program, sample_window, d.dimension, d.segment;
