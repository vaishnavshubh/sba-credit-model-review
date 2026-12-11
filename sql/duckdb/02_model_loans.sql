-- 02_model_loans.sql
-- Modeling table: disbursed loans approved FY2003-FY2021, with the 5-year default label.
-- Every loan here is at least 5 years past approval at the file date (2026-09-30), so
-- "no charge-off within 5 years" is always observed, even for loans SBA shows as EXEMPT.
create or replace table model_loans as
select
    l.*,
    r.region,
    s.sector,
    case
        when gross_approval <    50000 then '1. Under $50K'
        when gross_approval <   150000 then '2. $50K-$150K'
        when gross_approval <   350000 then '3. $150K-$350K'
        when gross_approval <  1000000 then '4. $350K-$1M'
        else                                '5. $1M and up'
    end as size_band,
    case
        when term_months <=  60 then '1. Up to 5 yrs'
        when term_months <= 120 then '2. 5-10 yrs'
        when term_months <= 240 then '3. 10-20 yrs'
        else                         '4. Over 20 yrs'
    end as term_band,
    case
        when approval_fy between {dev_lo} and {dev_hi} then 'Development'
        when approval_fy between {oot_lo} and {oot_hi} then 'Out-of-time'
        else 'Recent'
    end as sample_window,
    coalesce(loan_status = 'CHGOFF'
       and chargeoff_date <= approval_date + interval {years} year, false)::int as default_5y,
    case when coalesce(loan_status = 'CHGOFF' and chargeoff_date <= approval_date + interval {years} year, false)
         then gross_chargeoff_amount else 0 end as chargeoff_5y_amount
from stg_loans l
left join state_region r on l.project_state = r.state
left join naics_sector s on l.naics2 = s.naics2
where approval_fy between {dev_lo} and {recent_hi}
  and loan_status in ('PIF', 'CHGOFF', 'EXEMPT')      -- disbursed loans only
  and gross_approval > 0
  and term_months > 0;
