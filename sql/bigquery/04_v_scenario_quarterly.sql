-- Fed 2026 scenario paths per segment, with the quarter as a real date for Power BI's time axis.
create or replace view `{project}.sba_credit.v_scenario_quarterly` as
select program, dimension, segment, scenario, quarter,
       date(cast(substr(quarter, 1, 4) as int64), 3 * cast(substr(quarter, 7, 1) as int64) - 2, 1) as quarter_start,
       unemployment_lagged,
       quarterly_chargeoff_rate,
       quarterly_chargeoff_rate * 4 as annualized_chargeoff_rate
from `{project}.sba_credit.scenario_rates`;
