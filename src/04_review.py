"""
04_review.py
Plays the independent reviewer. Tests both models the way a credit officer and a model
risk reviewer would, using only the scored loans from 03_train_models.py.

  1. Rank-ordering by window   AUC, Gini, KS, Brier, predicted vs actual default rate
  2. Calibration by decile     out-of-time and recent windows
  3. Stability                 PSI of the score, and of each input (CSI), dev vs later windows
  4. Segments                  where the model ranks well and where it does not
  5. Vintage tracking          predicted vs actual default rate per approval year
  6. Trade-off curves          approval rate vs default rate and dollar loss rate
  7. Disagreements             loans the two models rank very differently

Writes CSVs to outputs/tables/ and a results.json used by the case study page.
"""
import json

import numpy as np
import pandas as pd
from sklearn.metrics import brier_score_loss, roc_auc_score

from config import OUT, PROCESSED, TABLES

s = pd.read_parquet(PROCESSED / "scored_loans.parquet").sort_values("loan_id").reset_index(drop=True)
MODELS = {"Champion (logistic)": "pd_champion", "Challenger (LightGBM)": "pd_challenger"}
WINDOWS = ["Development", "Out-of-time", "Recent"]


def ks(y, p):
    order = np.argsort(p)
    y = np.asarray(y)[order]
    cum_bad = np.cumsum(y) / max(y.sum(), 1)
    cum_good = np.cumsum(1 - y) / max((1 - y).sum(), 1)
    return float(np.max(np.abs(cum_bad - cum_good)))


def gini(y, p):
    return 2 * roc_auc_score(y, p) - 1 if 0 < np.mean(y) < 1 else np.nan


def psi(expected, actual, edges):
    e = np.histogram(expected, edges)[0] / len(expected)
    a = np.histogram(actual, edges)[0] / len(actual)
    e, a = np.clip(e, 1e-6, None), np.clip(a, 1e-6, None)
    return float(np.sum((a - e) * np.log(a / e)))


def cat_psi(expected, actual):
    e = expected.value_counts(normalize=True)
    a = actual.value_counts(normalize=True)
    idx = e.index.union(a.index)
    e, a = e.reindex(idx).fillna(0).clip(lower=1e-6), a.reindex(idx).fillna(0).clip(lower=1e-6)
    return float(np.sum((a - e) * np.log(a / e)))


R = {"programs": {}}
perf, calib, stab, seg, vint, curve, dis = [], [], [], [], [], [], []

for prog, d in s.groupby("program"):
    R["programs"][prog] = {"loans": int(len(d)), "defaults": int(d.default_5y.sum())}
    dev = d[d.sample_window == "Development"]

    for mname, col in MODELS.items():
        # 1. performance by window
        for w in WINDOWS:
            x = d[d.sample_window == w]
            perf.append({"program": prog, "model": mname, "window": w, "loans": len(x),
                         "actual_default_rate": x.default_5y.mean(), "predicted_default_rate": x[col].mean(),
                         "auc": roc_auc_score(x.default_5y, x[col]), "gini": gini(x.default_5y, x[col]),
                         "ks": ks(x.default_5y, x[col]), "brier": brier_score_loss(x.default_5y, x[col])})

        # 2. calibration by decile (deciles cut on each window's own scores)
        for w in ["Out-of-time", "Recent"]:
            x = d[d.sample_window == w].copy()
            x["decile"] = pd.qcut(x[col].rank(method="first"), 10, labels=range(1, 11)).astype(int)
            g = x.groupby("decile").agg(loans=("default_5y", "size"), actual=("default_5y", "mean"),
                                        predicted=(col, "mean")).reset_index()
            g.insert(0, "window", w)
            g.insert(0, "model", mname)
            g.insert(0, "program", prog)
            calib.append(g)

        # 3. score stability (PSI on development deciles)
        edges = np.unique(np.quantile(dev[col], np.linspace(0, 1, 11)))
        edges[0], edges[-1] = -np.inf, np.inf
        for w in ["Out-of-time", "Recent"]:
            stab.append({"program": prog, "item": f"Score: {mname}", "kind": "score", "window": w,
                         "psi": psi(dev[col], d.loc[d.sample_window == w, col], edges)})

        # 6. trade-off curves on the out-of-time window: approve the safest X% of loans
        x = d[d.sample_window == "Out-of-time"].sort_values(col)
        n = len(x)
        for share in np.arange(0.50, 1.0001, 0.05):
            k = int(round(share * n))
            a = x.iloc[:k]
            curve.append({"program": prog, "model": mname, "approval_rate": round(share, 2),
                          "default_rate": a.default_5y.mean(),
                          "loss_rate": a.chargeoff_5y_amount.sum() / a.gross_approval.sum(),
                          "loans_approved": k, "dollars_approved": a.gross_approval.sum(),
                          "chargeoffs_5y": a.chargeoff_5y_amount.sum()})

    # 3b. input stability (characteristic PSI)
    for feat in ["method_group", "business_age", "business_type", "sector", "region", "size_band", "term_band"]:
        if prog == "504" and feat == "method_group":
            continue
        for w in ["Out-of-time", "Recent"]:
            stab.append({"program": prog, "item": feat, "kind": "input", "window": w,
                         "psi": cat_psi(dev[feat].fillna("Unknown"),
                                        d.loc[d.sample_window == w, feat].fillna("Unknown"))})

    # 4. segments, out-of-time window, champion and challenger side by side
    oot = d[d.sample_window == "Out-of-time"]
    seg_dims = ["method_group", "sector", "size_band", "region", "business_age", "business_type", "term_band"]
    for dim in seg_dims:
        if prog == "504" and dim == "method_group":
            continue
        if prog == "7(a)" and dim == "term_band":
            continue   # 7(a) term is revised after approval on charged-off loans; not a usable segment
        for lvl, x in oot.groupby(dim):
            if len(x) < 500 or x.default_5y.sum() < 20:
                continue
            row = {"program": prog, "dimension": dim, "segment": lvl, "loans": len(x),
                   "dollars_musd": x.gross_approval.sum() / 1e6, "defaults": int(x.default_5y.sum()),
                   "actual_default_rate": x.default_5y.mean()}
            for mname, col in MODELS.items():
                key = "champion" if "Champion" in mname else "challenger"
                row[f"predicted_{key}"] = x[col].mean()
                row[f"gini_{key}"] = gini(x.default_5y, x[col])
            seg.append(row)

    # 5. vintage tracking
    for fy, x in d.groupby("approval_fy"):
        vint.append({"program": prog, "approval_fy": fy, "window": x.sample_window.iloc[0], "loans": len(x),
                     "actual_default_rate": x.default_5y.mean(),
                     "predicted_champion": x.pd_champion.mean(), "predicted_challenger": x.pd_challenger.mean(),
                     "gini_champion": gini(x.default_5y, x.pd_champion),
                     "gini_challenger": gini(x.default_5y, x.pd_challenger)})

    # 7. disagreements: out-of-time loans in the champion's safest 30% but challenger's riskiest 10%, and the reverse
    o = oot.copy()
    o["rank_champ"] = o.pd_champion.rank(pct=True)
    o["rank_chall"] = o.pd_challenger.rank(pct=True)
    for label, mask in [("Champion says safe, challenger says risky", (o.rank_champ < 0.3) & (o.rank_chall > 0.9)),
                        ("Champion says risky, challenger says safe", (o.rank_champ > 0.9) & (o.rank_chall < 0.3))]:
        x = o[mask]
        if len(x) == 0:
            continue
        prof = {"program": prog, "case": label, "loans": len(x), "actual_default_rate": x.default_5y.mean(),
                "oot_default_rate": o.default_5y.mean()}
        for dim in ["method_group", "sector", "size_band", "business_age"]:
            if dim in x and x[dim].notna().any():
                top = x[dim].value_counts(normalize=True).head(1)
                prof[f"top_{dim}"] = f"{top.index[0]} ({top.iloc[0]:.0%})"
        dis.append(prof)

# ---- condition test: recalibrate on the newest fully seasoned vintages, check on later ones ----
# Fit a two-parameter logistic recalibration (intercept + slope on the logit of the score) on
# FY2012-2013 loans, then compare predicted vs actual default rates on FY2014-2015 and FY2016-2021.
from sklearn.linear_model import LogisticRegression

recal = []
for prog, d in s.groupby("program"):
    for mname, col in MODELS.items():
        z = np.log(d[col].clip(1e-6, 1 - 1e-6) / (1 - d[col].clip(1e-6, 1 - 1e-6))).to_frame("z")
        fit_mask = d.approval_fy.between(2012, 2013)
        lr = LogisticRegression(alpha=1e-6).fit(z[fit_mask], d.default_5y[fit_mask])
        d_pd = lr.predict_proba(z)[:, 1]
        s.loc[d.index, col + "_recal"] = d_pd
        for label, m in [("FY2014-2015", d.approval_fy.between(2014, 2015)),
                         ("FY2016-2021", d.approval_fy.between(2016, 2021))]:
            recal.append({"program": prog, "model": mname, "check_window": label, "loans": int(m.sum()),
                          "actual_default_rate": d.default_5y[m].mean(),
                          "predicted_before": d[col][m].mean(), "predicted_after": d_pd[m].mean()})
recal = pd.DataFrame(recal).round(4)
recal.to_csv(TABLES / "recalibration_check.csv", index=False)
s.to_parquet(PROCESSED / "scored_loans.parquet", index=False)
print(recal.to_string())

perf = pd.DataFrame(perf).round(4)
calib = pd.concat(calib).round(4)
stab = pd.DataFrame(stab).round(4)
seg = pd.DataFrame(seg).round(4)
vint = pd.DataFrame(vint).round(4)
curve = pd.DataFrame(curve).round(4)
dis = pd.DataFrame(dis).round(4)
for name, t in [("performance_by_window", perf), ("calibration_deciles", calib), ("stability_psi", stab),
                ("segment_performance", seg), ("vintage_tracking", vint), ("tradeoff_curves", curve),
                ("model_disagreements", dis)]:
    t.to_csv(TABLES / f"{name}.csv", index=False)

# ---- headline numbers for the write-up (every figure on the page comes from here) ----
def p(prog, model, window, k):
    r = perf[(perf.program == prog) & (perf.model == model) & (perf.window == window)]
    return float(r[k].iloc[0])


C, X = "Champion (logistic)", "Challenger (LightGBM)"
for prog in R["programs"]:
    R["programs"][prog].update({
        "gini": {m: {w: p(prog, m, w, "gini") for w in WINDOWS} for m in MODELS},
        "ks": {m: {w: p(prog, m, w, "ks") for w in WINDOWS} for m in MODELS},
        "actual_dr": {w: p(prog, C, w, "actual_default_rate") for w in WINDOWS},
        "predicted_dr": {m: {w: p(prog, m, w, "predicted_default_rate") for w in WINDOWS} for m in MODELS},
        "score_psi": {m: {w: float(stab[(stab.program == prog) & (stab.item == f"Score: {m}") & (stab.window == w)].psi.iloc[0])
                          for w in ["Out-of-time", "Recent"]} for m in MODELS},
    })
    c = curve[(curve.program == prog) & (curve.approval_rate == 0.8)]
    R["programs"][prog]["at_80pct_approval"] = {
        m: {"default_rate": float(c[c.model == m].default_rate.iloc[0]), "loss_rate": float(c[c.model == m].loss_rate.iloc[0])}
        for m in MODELS}
    allc = curve[(curve.program == prog) & (curve.approval_rate == 1.0)].iloc[0]
    R["programs"][prog]["approve_all"] = {"default_rate": float(allc.default_rate), "loss_rate": float(allc.loss_rate)}

(OUT / "results.json").write_text(json.dumps(R, indent=2))
pd.set_option("display.width", 220)
print(perf.to_string())
print(stab.to_string())
print(seg.sort_values(["program", "gini_challenger"]).to_string())
print(dis.to_string())
print(curve[curve.approval_rate.isin([0.7, 0.8, 0.9, 1.0])].to_string())
