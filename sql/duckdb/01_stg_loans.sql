-- 01_stg_loans.sql
-- One row per SBA 7(a) or 504 loan, typed and harmonized. Borrower names and street
-- addresses are dropped here and never stored downstream.
-- {raw} is replaced by the raw-data folder at run time.
create or replace table stg_loans as
with a7 as (
    select
        '7(a)'                                   as program,
        trim(ProcessingMethod)                   as processing_method,
        try_cast(GrossApproval as double)        as gross_approval,
        try_cast(SBAGuaranteedApproval as double) as sba_guaranteed,
        cast(null as double)                     as third_party_dollars,
        try_cast(ApprovalDate as date)           as approval_date,
        try_cast(ApprovalFY as integer)          as approval_fy,
        try_cast(InitialInterestRate as double)  as initial_rate,
        nullif(trim(FixedorVariableInterestInd), '') as fixed_or_variable,
        try_cast(TermInMonths as integer)        as term_months,
        nullif(trim(NaicsCode), '')              as naics_code,
        FranchiseCode is not null and trim(FranchiseCode) <> '' as is_franchise,
        nullif(trim(ProjectState), '')           as project_state,
        nullif(trim(BusinessType), '')           as business_type,
        nullif(trim(BusinessAge), '')            as business_age_raw,
        upper(trim(RevolverStatus)) = 'Y'        as is_revolver,
        upper(trim(CollateralInd)) = 'Y'         as has_collateral,
        try_cast(JobsSupported as double)        as jobs_supported,
        replace(trim(LoanStatus), ' ', '')       as loan_status,
        try_cast(ChargeOffDate as date)          as chargeoff_date,
        try_cast(PaidInFullDate as date)         as paid_in_full_date,
        try_cast(GrossChargeOffAmount as double) as gross_chargeoff_amount,
        try_cast(AsOfDate as date)               as as_of_date
    from read_csv('{raw}/FOIA_7a_FY*.csv', all_varchar = true, union_by_name = true)
),
b504 as (
    select
        '504', trim(ProcessingMethod),
        try_cast(GrossApproval as double), cast(null as double), try_cast(ThirdPartyDollars as double),
        try_cast(ApprovalDate as date), try_cast(ApprovalFY as integer),
        cast(null as double), cast(null as varchar),
        try_cast(TermInMonths as integer), nullif(trim(NaicsCode), ''),
        FranchiseCode is not null and trim(FranchiseCode) <> '',
        nullif(trim(ProjectState), ''), nullif(trim(BusinessType), ''), nullif(trim(BusinessAge), ''),
        false, upper(trim(CollateralInd)) = 'Y', try_cast(JobsSupported as double),
        replace(trim(LoanStatus), ' ', ''), try_cast(ChargeOffDate as date), try_cast(PaidInFullDate as date),
        try_cast(GrossChargeOffAmount as double), try_cast(AsOfDate as date)
    from read_csv('{raw}/FOIA_504_FY*.csv', all_varchar = true, union_by_name = true)
)
select
    row_number() over (order by program, approval_date, gross_approval, project_state, naics_code,
                             loan_status, chargeoff_date, paid_in_full_date, term_months, jobs_supported,
                             processing_method, business_type, business_age_raw, sba_guaranteed,
                             third_party_dollars, initial_rate, gross_chargeoff_amount, project_state,
                             is_franchise, is_revolver, has_collateral, fixed_or_variable) as loan_id,
    *,
    -- harmonized business age: SBA changed the answer labels over time
    case
        when business_age_raw like 'Startup%'                    then 'Startup'
        when business_age_raw like 'New%'                        then 'New (under 2 yrs)'
        when business_age_raw = 'Change of Ownership'            then 'Change of ownership'
        when business_age_raw like 'Existing%'
          or business_age_raw like 'Less than%'                  then 'Existing (2+ yrs)'
        else 'Unknown'
    end as business_age,
    -- processing method grouped into families that behave alike
    case
        when program = '504'                                     then '504'
        when processing_method like '%Express%'                  then 'Express'
        when processing_method = 'Preferred Lenders Program'     then 'Preferred lender'
        when processing_method in ('7a General', 'Certified Lenders Program',
                                   'Low Documentation Program')  then 'Standard'
        when processing_method in ('Small Loan Advantage Initiative',
                                   'Community Advantage Initiative',
                                   'Rural Loan Initiative')      then 'Small loan / mission'
        else 'Other 7(a)'
    end as method_group,
    case when program = '7(a)' and gross_approval > 0 then sba_guaranteed / gross_approval end as guarantee_share,
    case when program = '504' and gross_approval > 0 then third_party_dollars / gross_approval end as third_party_ratio,
    left(naics_code, 2) as naics2
from (select * from a7 union all select * from b504);
