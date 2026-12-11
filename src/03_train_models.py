"""
03_train_models.py
Plays the "model team": builds a champion and a challenger model for each program.

  Champion   logistic regression on banded, one-hot features (a scorecard a credit officer can read)
  Challenger LightGBM gradient boosting on the same inputs

Both are trained on development vintages only (FY2003-FY2011) and then score every loan in
model_loans. A third model tests whether the interest rate (reported only from FY2009) adds
enough to justify a shorter training window.

Writes
  data/processed/scored_loans.parquet       loan-level scores (gitignored)
  outputs/tables/champion_coefficients.csv  logistic coefficients per feature level
  outputs/tables/challenger_drivers.csv     mean |contribution| per feature (LightGBM pred_contrib)
  outputs/tables/rate_variant.csv           AUC with and without the interest rate
"""
import json

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from config import OUT, PROCESSED, RATE_DEV_FY, RATE_OOT_FY, SEED, TABLES

df = pd.read_parquet(PROCESSED / "model_loans.parquet").sort_values("loan_id").reset_index(drop=True)

# ---- features known at approval only ----
df["business_age_m"] = df["business_age"].replace({"Change of ownership": "Existing (2+ yrs)"})  # label added in FY2018
df["sector"] = df["sector"].fillna("Unknown")
df["region"] = df["region"].fillna("Unknown")
df["business_type"] = df["business_type"].fillna("Unknown")
df["fixed_or_variable"] = df["fixed_or_variable"].fillna("Unknown")
df["log_amount"] = np.log(df["gross_approval"])
df["log_jobs"] = np.log1p(df["jobs_supported"].fillna(0).clip(lower=0))
df["franchise"] = df["is_franchise"].astype(int)
df["revolver"] = df["is_revolver"].astype(int)
df["collateral"] = df["has_collateral"].astype(int)
df["guarantee_band"] = pd.cut(df["guarantee_share"], [-0.01, 0.5, 0.75, 0.85, 1.01],
                              labels=["50% or less", "50-75%", "75-85%", "Over 85%"]).astype(str)
df["third_party_band"] = pd.cut(df["third_party_ratio"], [-0.01, 1.0, 1.25, 1.5, 1e9],
                                labels=["Up to 1.0x", "1.0-1.25x", "1.25-1.5x", "Over 1.5x"]).astype(str)
df["jobs_band"] = pd.cut(df["jobs_supported"].fillna(0), [-1, 0, 2, 5, 15, 1e9],
                         labels=["0", "1-2", "3-5", "6-15", "16+"]).astype(str)

SPEC = {
    # 7(a) term is left out: SBA's TermInMonths is revised after approval on charged-off loans
    # (see outputs/tables/leakage_check.csv), so it would leak the outcome into the model.
    "7(a)": dict(
        cat=["method_group", "business_type", "business_age_m", "sector", "region", "size_band",
             "guarantee_band", "jobs_band"],
        flag=["franchise", "revolver", "collateral"],
        num=["log_amount", "guarantee_share", "log_jobs"],
    ),
    "504": dict(
        cat=["business_type", "business_age_m", "sector", "region", "size_band", "term_band",
             "third_party_band", "jobs_band"],
        flag=["franchise", "collateral"],
        num=["log_amount", "term_months", "third_party_ratio", "log_jobs"],
    ),
}
LGB_PARAMS = dict(objective="binary", learning_rate=0.1, num_leaves=63, min_child_samples=200,
                  subsample=0.8, subsample_freq=1, colsample_bytree=0.8, reg_lambda=1.0,
                  random_state=SEED, verbose=-1, n_jobs=4, deterministic=True, force_row_wise=True)


def champion(cat, flag):
    pre = ColumnTransformer([("cat", OneHotEncoder(handle_unknown="ignore", min_frequency=200), cat),
                             ("flag", "passthrough", flag)])
    return Pipeline([("pre", pre), ("lr", LogisticRegression(alpha=2.0, max_iter=2000))])


def lgb_frame(d, cat, flag, num):
    X = d[cat + flag + num].copy()
    for c in cat:
        X[c] = pd.Categorical(X[c], categories=sorted(df[c].dropna().unique()))
    return X


def fit_lgb(Xtr, ytr, Xva, yva):
    m = lgb.LGBMClassifier(n_estimators=1500, **LGB_PARAMS)
    m.fit(Xtr, ytr, eval_set=[(Xva, yva)], eval_metric="auc",
          callbacks=[lgb.early_stopping(50, verbose=False)])
    return m


# ---- leakage check: a field fixed at approval should look the same for good and bad loans ----
lk = df.assign(whole_year_term=(df.term_months % 12 == 0).astype(int),
               round_amount=(df.gross_approval % 1000 == 0).astype(int)) \
    .groupby(["program", "loan_status"])[["whole_year_term", "round_amount"]].mean().round(3).reset_index()
lk.to_csv(TABLES / "leakage_check.csv", index=False)
print(lk.to_string())

scored, coefs, drivers, meta = [], [], [], {}
rng = np.random.default_rng(SEED)
for prog, s in SPEC.items():
    d = df[df.program == prog].copy()
    dev = d[d.sample_window == "Development"]
    holdout = rng.random(len(dev)) < 0.2          # random 20% of dev vintages for early stopping
    tr, va = dev[~holdout], dev[holdout]

    champ = champion(s["cat"], s["flag"]).fit(tr[s["cat"] + s["flag"]], tr.default_5y)
    d["pd_champion"] = champ.predict_proba(d[s["cat"] + s["flag"]])[:, 1]

    chall = fit_lgb(lgb_frame(tr, **s), tr.default_5y, lgb_frame(va, **s), va.default_5y)
    Xall = lgb_frame(d, **s)
    d["pd_challenger"] = chall.predict_proba(Xall)[:, 1]
    meta[prog] = {"challenger_trees": int(chall.best_iteration_), "dev_rows": int(len(dev)),
                  "dev_holdout_auc_champion": float(roc_auc_score(va.default_5y, d.loc[va.index, "pd_champion"])),
                  "dev_holdout_auc_challenger": float(roc_auc_score(va.default_5y, d.loc[va.index, "pd_challenger"]))}

    # champion coefficients, readable
    names = champ.named_steps["pre"].get_feature_names_out()
    for n, c in zip(names, champ.named_steps["lr"].coef_[0]):
        grp, _, lvl = n.partition("__")[2].partition("_") if n.startswith("cat__") else ("flag", "", n.split("__")[1])
        coefs.append({"program": prog, "term": n.split("__", 1)[1], "coefficient": round(float(c), 4),
                      "odds_ratio": round(float(np.exp(c)), 3)})

    # challenger drivers: mean absolute SHAP-style contribution on the out-of-time window
    oot = d[d.sample_window == "Out-of-time"]
    contrib = chall.booster_.predict(lgb_frame(oot, **s), pred_contrib=True)[:, :-1]
    for f, v in zip(Xall.columns, np.abs(contrib).mean(axis=0)):
        drivers.append({"program": prog, "feature": f, "mean_abs_contribution": round(float(v), 5)})

    keep = ["loan_id", "program", "approval_fy", "approval_date", "sample_window", "method_group", "business_type",
            "business_age", "sector", "region", "project_state", "size_band", "term_band", "gross_approval",
            "term_months", "is_franchise", "has_collateral", "default_5y", "chargeoff_5y_amount",
            "pd_champion", "pd_challenger"]
    scored.append(d[keep])

    # ---- rate variant (7(a) only): same window, with vs without the interest rate ----
    if prog == "7(a)":
        rows = []
        rd = d[(d.approval_fy >= RATE_DEV_FY[0]) & (d.approval_fy <= RATE_DEV_FY[1])]
        rt = d[(d.approval_fy >= RATE_OOT_FY[0]) & (d.approval_fy <= RATE_OOT_FY[1])]
        hold = rng.random(len(rd)) < 0.2
        for label, extra_num, extra_cat in [("Without rate", [], []),
                                            ("With rate", ["initial_rate"], ["fixed_or_variable"])]:
            cat, num = s["cat"] + extra_cat, s["num"] + extra_num
            m = fit_lgb(lgb_frame(rd[~hold], cat, s["flag"], num), rd[~hold].default_5y,
                        lgb_frame(rd[hold], cat, s["flag"], num), rd[hold].default_5y)
            p = m.predict_proba(lgb_frame(rt, cat, s["flag"], num))[:, 1]
            auc = roc_auc_score(rt.default_5y, p)
            rows.append({"model": f"Challenger, FY{RATE_DEV_FY[0]}-{RATE_DEV_FY[1]} training", "variant": label,
                         "test_window": f"FY{RATE_OOT_FY[0]}-{RATE_OOT_FY[1]}", "test_loans": len(rt),
                         "auc": round(auc, 4), "gini": round(2 * auc - 1, 4)})
        # the main challenger (FY2003-2011, no rate) on the same test window, for comparison
        auc = roc_auc_score(rt.default_5y, d.loc[rt.index, "pd_challenger"])
        rows.append({"model": "Challenger, FY2003-2011 training (main)", "variant": "Without rate",
                     "test_window": f"FY{RATE_OOT_FY[0]}-{RATE_OOT_FY[1]}", "test_loans": len(rt),
                     "auc": round(auc, 4), "gini": round(2 * auc - 1, 4)})
        pd.DataFrame(rows).to_csv(TABLES / "rate_variant.csv", index=False)
        print(pd.DataFrame(rows).to_string())

pd.concat(scored).to_parquet(PROCESSED / "scored_loans.parquet", index=False)
pd.DataFrame(coefs).to_csv(TABLES / "champion_coefficients.csv", index=False)
pd.DataFrame(drivers).sort_values(["program", "mean_abs_contribution"], ascending=[True, False]) \
    .to_csv(TABLES / "challenger_drivers.csv", index=False)
(OUT / "model_meta.json").write_text(json.dumps(meta, indent=2))
print(json.dumps(meta, indent=2))
