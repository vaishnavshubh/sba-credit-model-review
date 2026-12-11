"""
05_scenarios.py
Downturn view (H3). Links SBA charge-off rates to unemployment, then projects 9 quarters of
losses under the Federal Reserve's 2026 baseline and severely adverse scenarios.

Steps
  1. Quarterly panel, 2003Q1-2026Q2: loans outstanding at the start of each quarter and loans
     charged off during it, by program and segment (count basis; dollars use approved amounts).
  2. For each segment, a binomial GLM: logit(quarterly charge-off rate) = a + b * unemployment
     lagged L quarters. L is chosen once per program by best fit. Fit on 2003-2019 only: the
     CARES Act paid 7(a) and 504 borrowers' payments in 2020-2021, so those quarters are not normal.
  3. Unemployment paths: FRED history up to 2025Q4, then the Fed 2026 scenario (Q1 2026 - Q1 2029).
  4. Loss per $1 billion of today's active book (EXEMPT loans as of 2026-09-30, by approved amount),
     over 9 quarters (the stress-test horizon), using each segment's historical loss severity.

Writes outputs/tables/chargeoff_panel.csv, scenario_rates.csv, scenario_losses.csv, macro_fit.csv,
bank_benchmark.csv, and adds a "scenario" block to outputs/results.json.
"""
import json

import duckdb
import numpy as np
import pandas as pd
import statsmodels.api as sm

from config import DB, OUT, RAW, TABLES

con = duckdb.connect(str(DB), read_only=True)
BOOK = 1e9
HORIZON = 9

# ---------- 1. quarterly panel ----------
panel = con.execute("""
with loans as (
    select l.program,
           case when l.program = '504' then '504' else l.method_group end as method_group,
           coalesce(s.sector, 'Unknown') as sector,
           case when l.gross_approval < 150000 then 'Under $150K'
                when l.gross_approval < 1000000 then '$150K-$1M'
                else '$1M and up' end as size_group,
           l.approval_date, l.gross_approval,
           l.chargeoff_date,
           coalesce(l.chargeoff_date, l.paid_in_full_date, date '2099-12-31') as end_date
    from stg_loans l left join naics_sector s on l.naics2 = s.naics2
    where l.loan_status in ('PIF', 'CHGOFF', 'EXEMPT') and l.gross_approval > 0
),
q as (select unnest(generate_series(date '2003-01-01', date '2026-04-01', interval 3 month)) as qstart)
select q.qstart, program, method_group, sector, size_group,
       count(*) as outstanding,
       sum(gross_approval) as outstanding_amt,
       count(*) filter (where chargeoff_date >= q.qstart and chargeoff_date < q.qstart + interval 3 month) as chargeoffs
from q join loans on loans.approval_date < q.qstart and loans.end_date >= q.qstart
group by all
""").df()
panel["qstart"] = pd.to_datetime(panel["qstart"])
panel.groupby(["qstart", "program"])[["outstanding", "chargeoffs"]].sum().reset_index() \
    .assign(annualized_rate=lambda x: 4 * x.chargeoffs / x.outstanding) \
    .to_csv(TABLES / "chargeoff_panel.csv", index=False)

# ---------- 3 (needed for fitting). unemployment by quarter ----------
ur = pd.read_csv(RAW / "fred_UNRATE.csv", parse_dates=["observation_date"])
ur["qstart"] = ur.observation_date.dt.to_period("Q").dt.start_time
ur_hist = ur.groupby("qstart").UNRATE.mean()
ur_hist = ur_hist[ur_hist.index < "2026-01-01"]


def scen_path(label):
    f = pd.read_csv(RAW / f"fed2026_{label}.csv")
    f["qstart"] = pd.PeriodIndex(f.Date.str.replace(r"Q(\d) (\d{4})", r"\2Q\1", regex=True), freq="Q").start_time
    return pd.concat([ur_hist, f.set_index("qstart").unemployment_rate])


paths = {"Baseline": scen_path("baseline"), "Severely adverse": scen_path("severely_adverse")}

# ---------- 2. fit ----------
SEGMENTS = {"7(a)": ["method_group", "sector", "size_group"], "504": ["sector", "size_group"]}


def fit(df, lag):
    x = df.set_index("qstart")
    u = ur_hist.shift(lag).reindex(x.index)
    ok = u.notna() & (x.index < "2020-01-01")
    y = np.column_stack([x.chargeoffs[ok], x.outstanding[ok] - x.chargeoffs[ok]])
    X = sm.add_constant(u[ok].to_numpy())
    return sm.GLM(y, X, family=sm.families.Binomial()).fit()


fits, best_lag = [], {}
for prog in SEGMENTS:
    tot = panel[panel.program == prog].groupby("qstart")[["outstanding", "chargeoffs"]].sum().reset_index()
    ll = {L: fit(tot, L).llf for L in range(0, 9)}
    best_lag[prog] = max(ll, key=ll.get)
    for L, v in ll.items():
        fits.append({"program": prog, "lag_quarters": L, "log_likelihood": round(v, 1),
                     "chosen": L == best_lag[prog]})
pd.DataFrame(fits).to_csv(TABLES / "macro_fit.csv", index=False)
print("chosen lags:", best_lag)

# ---------- 4. project ----------
active = con.execute("""
    select l.program,
           case when l.program = '504' then '504' else l.method_group end as method_group,
           coalesce(s.sector, 'Unknown') as sector,
           case when l.gross_approval < 150000 then 'Under $150K'
                when l.gross_approval < 1000000 then '$150K-$1M' else '$1M and up' end as size_group,
           sum(l.gross_approval) as amt
    from stg_loans l left join naics_sector s on l.naics2 = s.naics2
    where l.loan_status = 'EXEMPT' group by all""").df()
severity = con.execute("""
    select l.program,
           case when l.program = '504' then '504' else l.method_group end as method_group,
           coalesce(s.sector, 'Unknown') as sector,
           case when l.gross_approval < 150000 then 'Under $150K'
                when l.gross_approval < 1000000 then '$150K-$1M' else '$1M and up' end as size_group,
           sum(l.gross_chargeoff_amount) as co_amt, sum(l.gross_approval) as appr_amt
    from stg_loans l left join naics_sector s on l.naics2 = s.naics2
    where l.loan_status = 'CHGOFF' and l.approval_fy between 2003 and 2015 group by all""").df()

qs = pd.date_range("2026-01-01", periods=HORIZON, freq="QS")
rates, losses = [], []
for prog, dims in SEGMENTS.items():
    L = best_lag[prog]
    p_active = active[active.program == prog]
    p_sev = severity[severity.program == prog]
    for dim in dims:
        for seg, g in panel[panel.program == prog].groupby(dim):
            tot = g.groupby("qstart")[["outstanding", "chargeoffs"]].sum().reset_index()
            if tot.chargeoffs.sum() < 100:
                continue
            m = fit(tot, L)
            a = p_active[p_active[dim] == seg]
            sv = p_sev[p_sev[dim] == seg]          # loss severity = charged-off $ / approved $ of defaulted loans
            sev = float(sv.co_amt.sum() / sv.appr_amt.sum()) if len(sv) else np.nan
            share = a.amt.sum() / p_active.amt.sum()
            row = {"program": prog, "dimension": dim, "segment": seg, "book_share": share,
                   "severity": sev, "ur_coefficient": float(m.params[1]), "ur_pvalue": float(m.pvalues[1])}
            for scen, path in paths.items():
                u = path.shift(L).reindex(qs).to_numpy()
                q_rate = m.predict(sm.add_constant(u, has_constant="add"))
                for d_, r_ in zip(qs, q_rate):
                    rates.append({"program": prog, "dimension": dim, "segment": seg, "scenario": scen,
                                  "quarter": d_.strftime("%Y-Q") + str((d_.month - 1) // 3 + 1),
                                  "unemployment_lagged": float(path.shift(L).get(d_)),
                                  "quarterly_chargeoff_rate": float(r_)})
                cum = 1 - np.prod(1 - q_rate)
                key = scen.lower().replace(" ", "_")
                row[f"cum_chargeoff_rate_{key}"] = cum
                row[f"loss_per_1b_{key}"] = cum * sev * share * BOOK
            losses.append(row)

rates = pd.DataFrame(rates)
losses = pd.DataFrame(losses)
losses["stress_increment"] = losses["loss_per_1b_severely_adverse"] - losses["loss_per_1b_baseline"]
losses["stress_multiple"] = losses["cum_chargeoff_rate_severely_adverse"] / losses["cum_chargeoff_rate_baseline"]
rates.round(6).to_csv(TABLES / "scenario_rates.csv", index=False)
losses.round(6).to_csv(TABLES / "scenario_losses.csv", index=False)

# bank benchmark: SBA quarterly charge-off rate vs all-bank business-loan charge-off rate (FRED)
bk = pd.read_csv(RAW / "fred_CORBLACBS.csv", parse_dates=["observation_date"]).rename(
    columns={"observation_date": "qstart", "CORBLACBS": "bank_business_loan_chargeoff_pct"})
cp = pd.read_csv(TABLES / "chargeoff_panel.csv", parse_dates=["qstart"]).pivot(
    index="qstart", columns="program", values="annualized_rate").mul(100).rename(columns={"7(a)": "7a", "504": "504"}).add_prefix("sba_").add_suffix("_chargeoff_pct")
bench = cp.join(bk.set_index("qstart")).join(ur_hist.rename("unemployment_rate")).reset_index()
bench.round({c: 3 for c in bench.columns if c != "qstart"}).to_csv(TABLES / "bank_benchmark.csv", index=False)

# ---------- headline numbers ----------
R = json.loads((OUT / "results.json").read_text())
sc = {"lags": best_lag, "horizon_quarters": HORIZON, "programs": {}}
for prog, dims in SEGMENTS.items():
    lp = losses[losses.program == prog]
    by = lp[lp.dimension == dims[-1 if prog == "504" else 0]]   # totals: method_group for 7(a), size for 504
    base = float(by["loss_per_1b_baseline"].sum())
    sa = float(by["loss_per_1b_severely_adverse"].sum())
    sec = lp[lp.dimension == "sector"].sort_values("stress_increment", ascending=False)
    top3 = sec.head(3)
    sc["programs"][prog] = {
        "loss_per_1b_baseline": base, "loss_per_1b_severely_adverse": sa,
        "total_by_cut": {dim: {"baseline": float(lp.loc[lp.dimension == dim, "loss_per_1b_baseline"].sum()),
                               "severely_adverse": float(lp.loc[lp.dimension == dim, "loss_per_1b_severely_adverse"].sum())}
                         for dim in dims},
        "top3_sectors": top3.segment.tolist(),
        "top3_sector_share_of_increment": float(top3.stress_increment.sum() / sec.stress_increment.sum()),
        "top3_sector_share_of_book": float(top3.book_share.sum()),
        "by_dimension": {
            dim: lp[lp.dimension == dim].assign(
                increment_share=lambda x: x.stress_increment / x.stress_increment.sum())
            [["segment", "book_share", "increment_share", "stress_multiple"]].round(4).to_dict("records")
            for dim in dims},
        "peak_quarterly_rate_sa": float(rates[(rates.program == prog) & (rates.dimension == dims[0]) &
                                              (rates.scenario == "Severely adverse")]
                                        .groupby("quarter").quarterly_chargeoff_rate.mean().max()),
    }
# Mix check: the segment fits learn from 2003-2019 history, when Express was a much bigger part of 7(a)
mix = con.sql("""
    select case when loan_status = 'EXEMPT' then 'active_book' else 'fy2005_2008' end as grp,
           sum(case when method_group = 'Express' then gross_approval end) / sum(gross_approval) as express_dollar_share,
           avg(case when method_group = 'Express' then 1.0 else 0 end) as express_loan_share
    from stg_loans where program = '7(a)' and (approval_fy between 2005 and 2008 or loan_status = 'EXEMPT')
    group by 1""").df().set_index("grp").round(4).to_dict("index")
sc["express_mix_7a"] = mix
R["scenario"] = sc
(OUT / "results.json").write_text(json.dumps(R, indent=2))
pd.set_option("display.width", 220)
print(losses.sort_values(["program", "dimension", "stress_increment"], ascending=[True, True, False]).round(4).to_string())
print(json.dumps(sc, indent=2))
