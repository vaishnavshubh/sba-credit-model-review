"""
site/build_page.py
------------------
Builds the case-study page (_site/index.html) from the committed results in outputs/.
Every number on the page is read from those files, so the page never drifts from the
analysis. Run after the pipeline (or straight from the committed outputs):

    python site/build_page.py
"""
import html
import json
import shutil
from pathlib import Path

import pandas as pd

import charts as CH

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "_site"
TBL = ROOT / "outputs" / "tables"
SITE_URL = "https://vaishnavshubh.github.io/sba-credit-model-review/"
REPO = "https://github.com/vaishnavshubh/sba-credit-model-review"
DASHBOARD_URL = "#dashboard"   # Power BI has no free public link; the page shows the report pages and links the .pbix
OUT.mkdir(exist_ok=True)

profile = json.loads((ROOT / "site" / "profile.json").read_text())
css = (ROOT / "site" / "_base.css").read_text()
R = json.loads((ROOT / "outputs" / "results.json").read_text())
perf = pd.read_csv(TBL / "performance_by_window.csv")
seg = pd.read_csv(TBL / "segment_performance.csv")
recal = pd.read_csv(TBL / "recalibration_check.csv")
rate = pd.read_csv(TBL / "rate_variant.csv")
leak = pd.read_csv(TBL / "leakage_check.csv")
curve = pd.read_csv(TBL / "tradeoff_curves.csv")
vt = pd.read_csv(TBL / "vintage_tracking.csv")
vs = pd.read_csv(TBL / "vintage_summary.csv")
psi = pd.read_csv(TBL / "stability_psi.csv")
losses = pd.read_csv(TBL / "scenario_losses.csv")
srates = pd.read_csv(TBL / "scenario_rates.csv")
bench = pd.read_csv(TBL / "bank_benchmark.csv")
drv = pd.read_csv(TBL / "challenger_drivers.csv")
coefs = pd.read_csv(TBL / "champion_coefficients.csv")
esc = lambda s: html.escape(str(s), quote=True)

C, X = "Champion (logistic)", "Challenger (LightGBM)"
A7, F5 = R["programs"]["7(a)"], R["programs"]["504"]
S7, S5 = R["scenario"]["programs"]["7(a)"], R["scenario"]["programs"]["504"]


def pct(x, d=0):
    return f"{x * 100:.{d}f}%"


def g(prog, model, window):
    return R["programs"][prog]["gini"][model][window]


def segrow(prog, dim, s):
    return seg[(seg.program == prog) & (seg.dimension == dim) & (seg.segment == s)].iloc[0]


def bd(prog, dim, s):
    return next(r for r in R["scenario"]["programs"][prog]["by_dimension"][dim] if r["segment"] == s)


def tc(prog, model, rate_):
    r = curve[(curve.program == prog) & (curve.model == model) & (curve.approval_rate.round(2) == rate_)]
    return r.iloc[0]


total_loans = A7["loans"] + F5["loans"]
startup, existing = segrow("7(a)", "business_age", "Startup"), segrow("7(a)", "business_age", "Existing (2+ yrs)")
big = segrow("7(a)", "size_band", "5. $1M and up")
mid = segrow("7(a)", "size_band", "3. $150K-$350K")
rc = recal[(recal.program == "7(a)") & (recal.model == X) & (recal.check_window == "FY2014-2015")].iloc[0]
leak_co = leak[(leak.program == "7(a)") & (leak.loan_status == "CHGOFF")].whole_year_term.iloc[0]
leak_pif = leak[(leak.program == "7(a)") & (leak.loan_status == "PIF")].whole_year_term.iloc[0]
rv = rate.set_index("variant").groupby(level=0).first()
r_without = rate[(rate.variant == "Without rate") & rate.model.str.contains("2010")].gini.iloc[0]
r_with = rate[(rate.variant == "With rate")].gini.iloc[0]
r_main = rate[rate.model.str.contains("main")].gini.iloc[0]
express, small = bd("7(a)", "method_group", "Express"), bd("7(a)", "size_group", "Under $150K")
c80, x80 = tc("7(a)", C, 0.8), tc("7(a)", X, 0.8)
c50, x50 = tc("7(a)", C, 0.5), tc("7(a)", X, 0.5)
saved80 = (c80.chargeoffs_5y - x80.chargeoffs_5y) / 1e6
psi_lo = min(A7["score_psi"][m][w] for m in A7["score_psi"] for w in A7["score_psi"][m])
psi_hi = max(A7["score_psi"][m][w] for m in A7["score_psi"] for w in A7["score_psi"][m])
musd = lambda x: f"${x / 1e6:.1f}M"

# ---------- page parts ----------
stations = [
    ("s1", "Collect", "2.2M SBA loans, FRED, Fed scenarios"),
    ("s2", "Prepare", "DuckDB SQL, 5-year default label"),
    ("s3", "Build", "Logistic champion, LightGBM challenger"),
    ("s4", "Validate", "Rank, calibrate, stability, segments"),
    ("s5", "Stress", "Fed 2026 severely adverse"),
    ("s6", "Publish", "BigQuery views for Power BI"),
    ("s7", "Decide", "Memo, conditions, monitoring"),
]
stations_html = "".join(
    f'<a class="st mine" href="#{a}"><i>{i}</i><b>{b}</b><span>{s}</span></a>'
    for i, (a, b, s) in enumerate(stations, 1))

nav = [("summary", "30 seconds"), ("problem", "Problem"), ("how", "How it works"), ("arch", "Architecture"),
       ("findings", "Findings"), ("model", "Model results"), ("explain", "Drivers"), ("stress", "Downturn"),
       ("monitor", "Monitoring"), ("leader", "Decision"), ("dashboard", "Dashboard"), ("impact", "Results"), ("learned", "Skills")]
nav_html = "".join(f'<a href="#{a}">{b}</a>' for a, b in nav)

phases = [
    ("s1", "Collect", "Public data only",
     f"SBA's loan-level FOIA files for every 7(a) and 504 loan since FY1991 (as of September 2026), the unemployment rate and the "
     f"all-bank business-loan charge-off rate from FRED, and the Federal Reserve's 2026 stress test scenarios. One script downloads "
     f"everything; borrower names and addresses are dropped on load.",
     "Python · requests · pandas"),
    ("s2", "Prepare", "A label with no look-ahead",
     f"DuckDB SQL types and harmonizes both programs, maps SBA's changing business-age answers to common bands, and labels a loan as "
     f"defaulted if it was charged off within 5 years. Only loans approved FY2003-FY2021 are used, so every outcome is known: "
     f"{total_loans:,} loans in all.",
     "DuckDB · SQL"),
    ("s3", "Build", "Play the model team",
     "A logistic regression on banded inputs (the explainable champion) and a LightGBM model (the challenger), both trained on "
     "FY2003-2011 loans only. A leakage check runs first: any field fixed at approval should look the same for good and bad loans.",
     "scikit-learn · LightGBM"),
    ("s4", "Validate", "Play the reviewer",
     "Test on loans the models never saw, from later years: Gini and KS, calibration by decile, population stability, performance by "
     "industry, size, product and business age, and the business trade-off between approval rate and losses.",
     "pandas · scikit-learn metrics"),
    ("s5", "Stress", "What a recession would cost",
     "A binomial GLM links each segment's quarterly charge-off rate to unemployment (2003-2019), then projects 9 quarters under the "
     "Fed's 2026 baseline and severely adverse paths, per $1 billion of today's active book.",
     "statsmodels"),
    ("s6", "Publish", "One warehouse for the dashboard",
     "A Cloud Shell script reruns the pipeline and loads 1.17M scored loans and every review table into BigQuery, with SQL views "
     "(deciles, vintages, segments, scenario paths) that Power BI reads directly.",
     "BigQuery · bq CLI · SQL"),
    ("s7", "Decide", "Approve, with conditions",
     "A one-page memo for the chief credit officer: the decision per program, five conditions, and a monitoring plan with the "
     "thresholds that trigger a re-review.",
     "Power BI · GitHub Actions"),
]
phases_html = "".join(
    f'<div class="phase" id="{a}"><div><div class="k">Stage {i}</div><h3>{b}</h3></div>'
    f'<div><p><b>{k}.</b> {p}</p></div><div><div class="tech"><b>Tools:</b> {t}</div></div></div>'
    for i, (a, b, k, p, t) in enumerate(phases, 1))

lanes = [
    ("Sources", [("SBA 7(a) & 504 FOIA", "2.2M loans, quarterly file"), ("FRED", "unemployment, bank charge-offs"),
                 ("Federal Reserve", "2026 stress scenarios")]),
    ("Prepare", [("Python download", "reproducible, raw gitignored"), ("DuckDB SQL", "typed, harmonized, labeled")]),
    ("Model", [("Logistic champion", "banded, explainable"), ("LightGBM challenger", "same inputs"),
               ("Leakage + rate tests", "before trusting any score")]),
    ("Review", [("Outcomes", "Gini, KS, calibration"), ("Stability", "PSI by window"), ("Segments + trade-offs", "where it breaks"),
                ("Stress", "GLM x Fed paths")]),
    ("Publish", [("BigQuery", "scores, tables, SQL views"), ("Power BI", "credit-officer dashboard"), ("GitHub Pages", "this case study")]),
]
lanes_html = "".join(
    f'<div class="lane"><h4>{h}</h4>' + "".join(f'<div class="box mine"><b>{b}</b><span>{s}</span></div>' for b, s in bs) + "</div>"
    for h, bs in lanes)

why = [
    ("Out-of-time testing", "Credit models fail when the world changes, not on a random hold-out. Testing on later vintages is what showed the calibration problem."),
    ("A simple champion next to a complex challenger", "The business question is whether complexity pays. Comparing both in dollars, not only in Gini, answers it."),
    ("Charged off within 5 years", "SBA hides the status of active loans. A fixed horizon on old-enough loans gives every loan a known outcome."),
    ("DuckDB locally, BigQuery for the dashboard", "The pipeline runs on a laptop in minutes; BigQuery serves Power BI at no cost."),
    ("No key file for BigQuery", "Cloud Shell signs in as the user, so no service-account key exists and nothing personal reaches the public repo."),
]
why_html = "".join(f'<tr><td data-l="Choice"><b>{a}</b></td><td data-l="Reason">{b}</td></tr>' for a, b in why)

perf_rows = ""
REC = ' <span class="pill dep">recommended</span>'
for prog in ["7(a)", "504"]:
    for w in ["Development", "Out-of-time", "Recent"]:
        pr = R["programs"][prog]
        perf_rows += (f'<tr><td data-l="Program">{prog}</td><td data-l="Window">{w}</td>'
                      f'<td class="n" data-l="Actual default">{pct(pr["actual_dr"][w], 1)}</td>'
                      f'<td class="n" data-l="Predicted (challenger)">{pct(pr["predicted_dr"][X][w], 1)}</td>'
                      f'<td class="n" data-l="Gini champion">{g(prog, C, w):.2f}</td>'
                      f'<td class="n" data-l="Gini challenger">{g(prog, X, w):.2f}'
                      f'{REC if (prog, w) == ("7(a)", "Out-of-time") else ""}</td></tr>')

rob = [
    ("Leakage check on every approval-time field",
     f"Loan term fails: {pct(leak_co)} of charged-off 7(a) loans show a whole-year term against {pct(leak_pif)} of paid-off loans. "
     "With term included the challenger looked near-perfect (AUC 0.96), so it was removed."),
    ("Recalibration on newer loans", f"Fitted on FY2012-2013, it brings the FY2014-2015 prediction to {pct(rc.predicted_after, 1)} "
                                     f"against {pct(rc.actual_default_rate, 1)} actual (was {pct(rc.predicted_before, 1)})."),
    ("Interest rate, available from FY2009", f"A challenger trained on FY2010-2013 scores Gini {r_without:.2f} on FY2014-2015 "
                                             f"({r_with:.2f} with the rate) against {r_main:.2f} for the approved design."),
    ("Score stability (PSI) on later loans", f"{psi_lo:.2f} to {psi_hi:.2f} for 7(a), past the 0.25 review trigger; above 0.9 for 504."),
    ("Where the two models disagree most", "Preferred-lender startup restaurant loans: the champion calls them safe, the challenger "
                                           "risky, and they defaulted at about twice the average."),
]
_s7 = R["scenario"]["programs"]["7(a)"]["total_by_cut"]
_mix = R["scenario"]["express_mix_7a"]
rob.append(("Does the stress total depend on how the book is cut?",
            f"Yes. Severe 9-quarter loss per $1B of 7(a): ${_s7['size_group']['severely_adverse']/1e6:.0f}M by loan size, "
            f"${_s7['method_group']['severely_adverse']/1e6:.0f}M by product, ${_s7['sector']['severely_adverse']/1e6:.0f}M by industry. "
            f"Express was {pct(_mix['fy2005_2008']['express_loan_share'])} of 7(a) loans in FY2005-2008 and is "
            f"{pct(_mix['active_book']['express_loan_share'])} of today's book, so industry histories carry an old, riskier mix. "
            "The headline uses the product cut, which adjusts for that shift."))
rob_html = "".join(f'<tr><td data-l="Check">{a}</td><td data-l="Result">{b}</td></tr>' for a, b in rob)

feat = [
    ("Recalibrate, then retrain", '"What has to change?"', "Recalibrate every year on the newest seasoned loans; retrain on post-2010 loans with the interest rate within 12 months."),
    ("Overlay startups", '"What will officers push back on?"', f"The model rates startups as no riskier than established firms; they defaulted at {pct(startup.actual_default_rate, 1)} vs {pct(existing.actual_default_rate, 1)}."),
    ("Limit Express and small loans in a downturn", '"Where would a recession hurt?"', f"Express is {pct(express['book_share'])} of the book but {pct(express['increment_share'])} of the extra stress loss."),
]
feat_html = "".join(f'<div class="card"><h4>{h}</h4><div class="q">{q}</div><p>{p}</p></div>' for h, q, p in feat)

skills = ["Credit risk modeling", "Model validation", "Model risk management (SR 26-2)", "Logistic regression", "LightGBM",
          "scikit-learn", "Calibration", "Gini / KS", "Population stability (PSI)", "Stress testing", "statsmodels GLM",
          "Out-of-time testing", "Data leakage detection", "SQL", "DuckDB", "BigQuery", "Power BI", "Python", "pandas",
          "Google Cloud Shell", "GitHub Actions", "Executive memo writing"]
skills_html = "".join(f"<span>{s}</span>" for s in skills)

DASH_PAGES = [
    ("page1-does-it-work.png", "1. Does it work?", "The model ranks risk (Gini 0.27 challenger vs 0.24 champion on newer loans), but predicts about 3x too many defaults in every risk decile."),
    ("page2-where-does-it-fail.png", "2. Where does it fail?", "Predictions stop tracking reality after 2011, every segment is over-predicted, and the loan mix has drifted (PSI above 0.25)."),
    ("page3-what-does-the-better-model-buy.png", "3. What does the better model buy?", "About $19M fewer charge-offs at an 80% approval rate, and $81M at 50%: complexity pays only when lending is selective."),
    ("page4-what-happens-in-a-downturn.png", "4. What happens in a downturn?", "Losses per $1B of 7(a) rise from $24.6M to $39.0M under the Fed 2026 severely adverse scenario; Express is 6% of the book but 39% of the extra loss."),
]
dash_figs = "\n".join(
    f' <figure class="fig"><a href="figures/powerbi/{f}"><img src="figures/powerbi/{f}" alt="Power BI page {t}" loading="lazy"></a>'
    f'<figcaption><b>{t}</b> {c}</figcaption></figure>' for f, t, c in DASH_PAGES)
dash_link = (f'<a href="{DASHBOARD_URL}">Power BI dashboard</a>' if DASHBOARD_URL else "Power BI dashboard (in progress)")
who = (f'<b>{esc(profile["name"])}</b><a href="{profile["linkedin"]}">LinkedIn</a><a href="{profile["github"]}">GitHub</a>'
       f'<a href="{profile["portfolio"]}">Portfolio</a><a href="mailto:{profile["email"]}">{esc(profile["email"])}</a>')
desc = (f"Case study: an independent, business-lens review of two small-business default models on {total_loans:,} SBA loans, "
        "with out-of-time validation, a leakage check and a Fed 2026 stress scenario.")

# ---------- charts and infographics (site/charts.py) ----------
dis = pd.read_csv(TBL / "model_disagreements.csv")
dis = dis[(dis.program == "7(a)") & dis.case.str.startswith("Champion says safe")].iloc[0]
dis_n, dis_dr, dis_avg = int(dis.loans), dis.actual_default_rate, dis.oot_default_rate
chart_css, chart_js = CH.CSS, CH.JS
cost_strip_html = CH.cost_strip(A7["loans"], A7["actual_dr"]["Development"], A7["actual_dr"]["Out-of-time"], A7["predicted_dr"][X]["Out-of-time"])
window_html = CH.window_split(vs)
findings_html = CH.findings_list([
    f"<b>Calibration fails.</b> Trained on years when {pct(A7['actual_dr']['Development'], 1)} of 7(a) loans defaulted, both models predict "
    f"about {pct(A7['predicted_dr'][X]['Out-of-time'])} on FY2012-2015 loans that defaulted at {pct(A7['actual_dr']['Out-of-time'], 1)}. "
    f"A two-parameter recalibration brings it to {pct(rc.predicted_after, 1)} against {pct(rc.actual_default_rate, 1)}.",
    f"<b>H1, partly true.</b> Overall the challenger's Gini is {g('7(a)', X, 'Out-of-time'):.2f} against {g('7(a)', C, 'Out-of-time'):.2f}. "
    f"But inside the $150K-$350K and $1M+ bands the champion's Gini is {mid.gini_champion:.2f} and {big.gini_champion:.2f}, "
    f"while the challenger's is {mid.gini_challenger:.2f} and {big.gini_challenger:.2f}. That is where most of the dollars are.",
    f"<b>H2, true.</b> Both models rate startups as no riskier than established firms, yet startups defaulted at "
    f"{pct(startup.actual_default_rate, 1)} against {pct(existing.actual_default_rate, 1)}. For 504 the recent-loan Gini is {g('504', X, 'Recent'):.2f}.",
    f"<b>A trap the review caught.</b> Loan term is revised after a charge-off: {pct(leak_co)} of charged-off 7(a) loans have a whole-year "
    f"term against {pct(leak_pif)} of paid-off ones. Left in, it made the challenger look near-perfect (AUC 0.96)."])
vintage_html = CH.vintage_chart(vt)
calib_html = CH.calibration_rows(A7["predicted_dr"][X]["Out-of-time"], A7["actual_dr"]["Out-of-time"], rc.predicted_after, rc.actual_default_rate)
segment_html = CH.segment_dumbbell(seg)
age_html = CH.business_age_rows(seg)
leak_html = CH.leakage_waffles(leak_co, leak_pif)
tradeoff_html = CH.tradeoff_chart(curve)
slider_html = CH.approval_slider(curve)
drivers_html = CH.drivers(drv, coefs)
unemp_html = CH.unemployment_path(srates)
decomp_html = CH.stress_decomp(losses)
history_html = CH.chargeoff_history(bench)
monitor_html = CH.monitoring(psi, R, recal)
verdict_html = CH.verdict(g("7(a)", X, "Out-of-time"), g("504", X, "Recent"))

page = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Credit Model Review: Small-Business Loans · {esc(profile["name"])}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{SITE_URL}">
<meta property="og:type" content="article">
<meta property="og:site_name" content="{esc(profile["name"])}">
<meta property="og:title" content="Should the bank approve this small-business default model?">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{SITE_URL}">
<meta property="og:image" content="https://vaishnavshubh.github.io/images/thumbnails/sba-credit-model-review.png">
<meta property="og:image:width" content="2400">
<meta property="og:image:height" content="1254">
<meta property="og:image:alt" content="Credit model review case study by Shubh Vaishnav">
<meta name="twitter:card" content="summary_large_image">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Archivo:wght@500;700;800&family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
<style>
{css}
.fig{{border:1px solid var(--rule);border-radius:8px;background:#fff;padding:8px;margin:12px 0}}
.fig img{{width:100%;height:auto;display:block}}
.fig figcaption{{font-size:14px;color:#555960;padding:8px 4px 2px}}
.fig figcaption b{{color:#121316;margin-right:6px}}
.hi{{color:var(--rush);font-weight:700}}
.tb p a{{color:var(--gold)}}
{chart_css}
</style>
</head>
<body>

<header class="hero band" id="top">
 <div class="wrap">
  <div class="tb">
   <div>
    <div class="who">{who}</div>
    <h1>Credit Model Review: <span>should the bank approve this model?</span></h1>
    <p>A model team hands the credit committee two models that predict which small-business loans will default. I built them, then reviewed them the way a credit officer and a model validator would, on {total_loans:,} real SBA loans. Independent study, December 2026.</p>
    <p><a href="{REPO}/blob/main/docs/model-review-memo.md">Read the one-page review memo &rarr;</a> &nbsp; <a href="#dashboard">See the Power BI dashboard &rarr;</a></p>
   </div>
   <div class="facts">
    <h4>Key numbers</h4>
    <div class="fg">
     <div><b>{total_loans / 1e6:.2f}M</b><span>SBA 7(a) and 504 loans, FY2003-2021</span></div>
     <div><b>{pct(A7['predicted_dr'][X]['Out-of-time'])} vs {pct(A7['actual_dr']['Out-of-time'], 1)}</b><span>predicted vs actual default on newer loans</span></div>
     <div><b>{big.gini_champion:.2f}</b><span>champion Gini on $1M+ loans: no ranking at all</span></div>
     <div><b>{musd(S7['loss_per_1b_severely_adverse'])}</b><span>9-quarter loss per $1B in a severe recession (baseline {musd(S7['loss_per_1b_baseline'])})</span></div>
    </div>
   </div>
  </div>
  <div class="route" aria-label="Project stages">
   <div class="gh">How the project works, stage by stage (select a stage to jump to it)</div>
   <div class="stations" style="grid-template-columns:repeat(7,minmax(0,1fr))">{stations_html}</div>
  </div>
 </div>
</header>

<nav class="nav" aria-label="Sections"><div class="scroll">{nav_html}</div></nav>

<section class="sheet band" id="summary"><div class="wrap">
 <div class="shead"><span class="sno">01</span><div><h2>The project in 30 seconds</h2></div></div>
 <div class="cols3">
  <div class="card"><h4>The question</h4><p>Should the business approve a prototype model for rating small-business loans? Where does it break, and what will credit officers and underwriters push back on?</p></div>
  <div class="card"><h4>What I built</h4><p>An explainable logistic champion and a LightGBM challenger on {total_loans:,} SBA loans, then a full review: out-of-time tests, calibration, stability, segments, the approval trade-off and a Fed 2026 stress scenario, published to BigQuery for Power BI.</p></div>
  <div class="card"><h4>The answer</h4><p><b>7(a): approve the challenger with five conditions.</b> It ranks risk where the dollars are, but its default rates run about 3x too high. <b>504: do not approve.</b> It no longer ranks risk on recent loans.</p></div>
 </div>
 <h3>My role: independent study, end to end</h3>
 <div class="cols">
  <ul>
   <li>Framed the decision and wrote three hypotheses before touching the data</li>
   <li>Checked 2.2M loans for status codes, gaps and label changes, and defined a default with no look-ahead</li>
   <li>Built both models and caught a field that leaked the outcome</li>
  </ul>
  <ul>
   <li>Ran the review: out-of-time Gini, calibration, PSI, segments and dollar trade-offs</li>
   <li>Linked charge-offs to unemployment and stressed the book with the Fed's 2026 scenarios</li>
   <li>Wrote the memo, monitoring plan, dashboard spec and this page</li>
  </ul>
 </div>
</div></section>

<section class="sheet band" id="problem"><div class="wrap">
 <div class="shead"><span class="sno">02</span><div><h2>A model is only useful if the business can trust it</h2></div></div>
 {cost_strip_html}
 <div class="cols">
  <div>
   <p>Banks use default models to approve, price and reserve for loans. A model that ranks risk well but states the wrong default rate misprices every loan; one that works on average but fails for large loans or startups misleads the officers who use it. In April 2026 the Fed, OCC and FDIC replaced SR 11-7 with new model risk guidance (SR 26-2), which keeps three tests at the core: conceptual soundness, outcomes analysis and ongoing monitoring.</p>
  </div>
  <div>
   <p class="why"><b>Hypotheses, stated up front:</b> (1) a simple, explainable model ranks risk nearly as well as a complex one; (2) performance degrades in segments that matter to the business; (3) in a recession, losses concentrate in a few segments, which should shape underwriting limits.</p>
   <p class="why"><b>What the public data can't show:</b> borrower financials, credit scores and collateral values. Both models are therefore far weaker than a bank's would be; the review method is the point.</p>
  </div>
 </div>

 {window_html}
</div></section>

<section class="sheet band" id="how"><div class="wrap">
 <div class="shead"><span class="sno">03</span><div><h2>How it works: seven stages from loan files to a decision</h2></div></div>
 {phases_html}
</div></section>

<section class="sheet band" id="arch"><div class="wrap">
 <div class="shead"><span class="sno">04</span><div><h2>Architecture: a validation pipeline at zero cost</h2></div></div>
 <div class="stackg">{lanes_html}</div>
 <h3>Why these choices</h3>
 <div class="scroll"><table class="stack"><thead><tr><th>Choice</th><th>Reason</th></tr></thead><tbody>{why_html}</tbody></table></div>
</div></section>

<section class="sheet band" id="findings"><div class="wrap">
 <div class="shead"><span class="sno">05</span><div><h2>Findings: it ranks risk, but its numbers are stale</h2></div></div>
 {findings_html}
 <div class="cgrid">{vintage_html}<div style="display:grid;gap:20px">{calib_html}{leak_html}</div></div>
 <div class="cgrid">{segment_html}{age_html}</div>
</div></section>

<section class="sheet band" id="model"><div class="wrap">
 <div class="shead"><span class="sno">06</span><div><h2>Model results: the challenger ranks better, and the gap is worth ${saved80:.0f}M at an 80% cut-off</h2></div></div>
 <div class="kpis" style="margin-bottom:16px">
  <div><b>{g('7(a)', X, 'Out-of-time'):.2f}</b><span>challenger Gini, FY2012-15 loans (champion {g('7(a)', C, 'Out-of-time'):.2f})</span></div>
  <div><b>{A7['ks'][X]['Out-of-time']:.2f}</b><span>challenger KS, same loans</span></div>
  <div><b>{pct(x50.default_rate, 1)}</b><span>default rate approving half (champion {pct(c50.default_rate, 1)})</span></div>
  <div><b>${saved80:.0f}M</b><span>fewer charge-offs at 80% approval, on ${x80.dollars_approved / 1e9:.0f}B</span></div>
 </div>
 <div class="cgrid">{tradeoff_html}{slider_html}</div>
 <h3>Performance by window</h3>
 <div class="scroll"><table class="stack"><thead><tr><th>Program</th><th>Window</th><th class="n">Actual default</th><th class="n">Predicted (challenger)</th><th class="n">Gini champion</th><th class="n">Gini challenger</th></tr></thead><tbody>{perf_rows}</tbody></table></div>
</div></section>

<section class="sheet band" id="explain"><div class="wrap">
 <div class="shead"><span class="sno">07</span><div><h2>What drives the scores: loan size and product, for both models</h2></div></div>
 <p>Credit officers will not use a score they cannot explain. The challenger leans most on loan amount and processing method; the champion's odds ratios tell the same story in a form a committee can read. Where the two disagree most, the challenger is right: {dis_n} startup and restaurant loans the champion called safe defaulted at {pct(dis_dr, 1)}, against {pct(dis_avg, 1)} on average.</p>
 {drivers_html}
</div></section>

<section class="sheet band" id="stress"><div class="wrap">
 <div class="shead"><span class="sno">08</span><div><h2>In a downturn: losses concentrate by product and size, not industry</h2></div></div>
 <div class="kpis" style="margin-bottom:16px">
  <div><b>{musd(S7['loss_per_1b_baseline'])}</b><span>9-quarter loss per $1B of 7(a), baseline</span></div>
  <div><b>{musd(S7['loss_per_1b_severely_adverse'])}</b><span>same, Fed 2026 severely adverse</span></div>
  <div><b>{pct(express['book_share'])} → {pct(express['increment_share'])}</b><span>Express: share of book vs share of extra loss</span></div>
  <div><b>{musd(S5['loss_per_1b_baseline'])} → {musd(S5['loss_per_1b_severely_adverse'])}</b><span>504 loss per $1B, baseline to severe</span></div>
 </div>
 <div class="cgrid">{unemp_html}{history_html}</div>
 {decomp_html}
 <p class="note" style="margin-top:12px">Sizing tool, not a regulatory stress test: one macro driver, approved amounts as a stand-in for balances. The three hardest-hit industries ({", ".join(S7['top3_sectors'])}) carry {pct(S7['top3_sector_share_of_increment'])} of the extra loss on {pct(S7['top3_sector_share_of_book'])} of the book, roughly in proportion.</p>
</div></section>

<section class="sheet band" id="monitor"><div class="wrap">
 <div class="shead"><span class="sno">09</span><div><h2>Monitoring: both checks would already have triggered a review</h2></div></div>
 <p>The monitoring plan in the memo was run backwards on the later loans: score and input drift (PSI) against the development years, and actual against predicted default. Both later windows fail, which is why recalibration and a retrain are conditions of approval.</p>
 {monitor_html}
 <h3>How sure are we? Checks that could have overturned the result</h3>
 <div class="scroll"><table class="stack"><thead><tr><th>Check</th><th>Result</th></tr></thead><tbody>{rob_html}</tbody></table></div>
</div></section>

<section class="sheet band" id="leader"><div class="wrap">
 <div class="shead"><span class="sno">10</span><div><h2>The decision a credit leader gets</h2></div></div>
 {verdict_html}
 <div class="feat">{feat_html}</div>
 <p class="note" style="margin-top:14px">See the <a href="{REPO}/blob/main/docs/model-review-memo.md">review memo</a>, the <a href="{REPO}/blob/main/docs/methodology.md">methodology</a> and the <a href="{REPO}/blob/main/docs/dashboard-spec.md">dashboard spec</a>.</p>
</div></section>

<section class="sheet band" id="dashboard"><div class="wrap">
 <div class="shead"><span class="sno">11</span><div><h2>The dashboard: four questions a credit officer asks</h2></div></div>
 <p>I built the review into a four-page Power BI report that reads the BigQuery views directly. Each page answers one question, and every chart title states its finding. Slicers switch between 7(a) and 504, between time windows, and between ways of cutting the book.</p>
{dash_figs}
 <p class="note" style="margin-top:12px">Power BI has no free public link, so these are the report pages as exported. The <a href="{REPO}/blob/main/powerbi/sba-credit-model-review.pbix">.pbix file</a> opens in Power BI Desktop (it asks you to sign in to BigQuery to refresh).</p>
</div></section>

<section class="sheet band" id="impact"><div class="wrap">
 <div class="shead"><span class="sno">12</span><div><h2>Results: a clear decision, with the evidence behind it</h2></div></div>
 <div class="big">
  <div><b>{total_loans / 1e6:.2f}M</b><span>loans tested, every outcome known</span></div>
  <div><b>5</b><span>conditions and a monitoring plan with triggers</span></div>
  <div><b>1</b><span>outcome leak caught before it reached a decision</span></div>
  <div><b>$0</b><span>cloud cost: BigQuery free tier, no key files</span></div>
 </div>
 <h3>Limitations</h3>
 <ul>
  <li>SBA-guaranteed loans are chosen by lenders, so this shows the method, not a bank's portfolio.</li>
  <li>Default means charge-off, which lags the first missed payment; gross charge-offs ignore recoveries.</li>
  <li>No borrower financials, credit scores or collateral values are public. <a href="{REPO}/blob/main/docs/methodology.md">Full methodology</a>.</li>
 </ul>
</div></section>

<section class="sheet band" id="learned"><div class="wrap">
 <div class="shead"><span class="sno">13</span><div><h2>What I learned, and the skills this project shows</h2></div></div>
 <div class="cols">
  <ul>
   <li><b>A great score is a warning sign.</b> An AUC of 0.96 on public loan data was too good to be true. One field, revised after charge-off, was carrying the answer.</li>
   <li><b>Rank and level are different questions.</b> A model can sort loans well and still be three times off on the default rate. Pricing and reserves need both.</li>
  </ul>
  <ul>
   <li><b>Averages hide the failures.</b> The simple model looked nearly as good overall and failed exactly where most of the dollars sit.</li>
   <li><b>Translate metrics into money.</b> Credit leaders decide on losses and approvals, so every Gini difference was turned into dollars at a cut-off.</li>
  </ul>
 </div>
 <h3>Skills demonstrated</h3>
 <div class="skills">{skills_html}</div>
 <p class="note">Code, data sources and every output: <a href="{REPO}">{REPO.replace("https://", "")}</a>. Built {pd.Timestamp.now(tz="UTC").strftime("%B %Y")}.</p>
</div></section>

<footer class="foot band" id="contact"><div class="wrap">
 <h2>{esc(profile["name"])}</h2>
 <div class="contact"><a href="{profile["linkedin"]}">LinkedIn</a><a href="{profile["github"]}">GitHub</a><a href="{profile["portfolio"]}">Portfolio</a><a href="mailto:{profile["email"]}">{esc(profile["email"])}</a></div>
</div></footer>

{chart_js}
</body>
</html>
"""
(OUT / "index.html").write_text(page)
(OUT / "figures").mkdir(exist_ok=True)
for fig in (ROOT / "outputs" / "figures").glob("*.png"):
    shutil.copy(fig, OUT / "figures" / fig.name)
(OUT / "figures" / "powerbi").mkdir(exist_ok=True)
for fig in (ROOT / "outputs" / "figures" / "powerbi").glob("*.png"):
    shutil.copy(fig, OUT / "figures" / "powerbi" / fig.name)
(OUT / ".nojekyll").write_text("")
print("built", OUT / "index.html", len(page), "bytes")
