"""
06_figures.py
Static figures for the README and case study, all read from outputs/tables/.
Two series at most per chart: Challenger (LightGBM) in blue, Champion (logistic) in orange.
"""
import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from config import FIGS, OUT, TABLES

INK, MUTED, GRID = "#1f2933", "#7b8794", "#e4e7eb"
CHALL, CHAMP, ACTUAL = "#2563eb", "#f47230", "#1f2933"
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": MUTED, "axes.labelcolor": INK, "xtick.color": INK,
                     "ytick.color": INK, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
                     "axes.axisbelow": True, "figure.dpi": 100, "savefig.dpi": 200,
                     "savefig.bbox": "tight", "legend.frameon": False, "text.parse_math": False})
C, X = "Champion (logistic)", "Challenger (LightGBM)"


def pct(ax, axis="y", d=0):
    fmt = matplotlib.ticker.PercentFormatter(1.0, decimals=d)
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(fmt)


# 1. vintage: actual vs predicted 5-year default rate, 7(a)
v = pd.read_csv(TABLES / "vintage_tracking.csv")
v7 = v[v.program == "7(a)"]
fig, ax = plt.subplots(figsize=(8, 4))
for lo, hi, lab in [(2003, 2011, "Development"), (2012, 2015, "Out-of-time"), (2016, 2021, "Recent (COVID relief)")]:
    if lab != "Development":
        ax.axvspan(lo - 0.5, hi + 0.5, color=GRID, alpha=0.5 if lab == "Out-of-time" else 0.25, lw=0)
    ax.text((lo + hi) / 2, 0.30, lab, ha="center", color=MUTED, fontsize=9)
ax.plot(v7.approval_fy, v7.actual_default_rate, color=ACTUAL, lw=2.4, marker="o", ms=4, label="Actual")
ax.plot(v7.approval_fy, v7.predicted_challenger, color=CHALL, lw=2, label=X)
ax.plot(v7.approval_fy, v7.predicted_champion, color=CHAMP, lw=2, ls="--", label=C)
pct(ax)
ax.set_ylim(0, 0.32)
ax.xaxis.set_major_locator(matplotlib.ticker.MultipleLocator(2))
ax.set_xlabel("Fiscal year approved")
ax.set_ylabel("Charged off within 5 years")
ax.set_title("7(a): both models keep predicting 2000s-level defaults on newer loans", loc="left", color=INK)
ax.legend(loc="upper right", bbox_to_anchor=(1, 0.9))
fig.savefig(FIGS / "vintage_calibration.png")
plt.close(fig)

# 2. Gini by window, both programs
p = pd.read_csv(TABLES / "performance_by_window.csv")
fig, axes = plt.subplots(1, 2, figsize=(9, 3.6), sharey=True)
wins = ["Development", "Out-of-time", "Recent"]
for ax, prog in zip(axes, ["7(a)", "504"]):
    for i, (m, col) in enumerate([(C, CHAMP), (X, CHALL)]):
        vals = [p[(p.program == prog) & (p.model == m) & (p.window == w)].gini.iloc[0] for w in wins]
        xs = np.arange(3) + (i - 0.5) * 0.36
        ax.bar(xs, vals, width=0.34, color=col, label=m.split(" ")[0])
        for xx, vv in zip(xs, vals):
            ax.text(xx, max(vv, 0) + 0.01, f"{vv:.2f}", ha="center", fontsize=8, color=INK)
    ax.axhline(0, color=MUTED, lw=0.8)
    ax.set_xticks(range(3), wins)
    ax.set_title(f"{prog} loans", loc="left", color=INK)
axes[0].set_ylabel("Gini (0 = random, 1 = perfect)")
axes[0].legend(loc="upper right")
fig.suptitle("Rank-ordering fades on newer loans; for 504 it disappears", x=0.06, y=1.04, ha="left", color=INK)
fig.savefig(FIGS / "gini_by_window.png")
plt.close(fig)

# 3. trade-off: loss rate vs approval rate, 7(a) out-of-time
t = pd.read_csv(TABLES / "tradeoff_curves.csv")
t7 = t[t.program == "7(a)"]
fig, ax = plt.subplots(figsize=(7, 4))
for m, col, ls in [(X, CHALL, "-"), (C, CHAMP, "--")]:
    x = t7[t7.model == m]
    ax.plot(x.approval_rate, x.default_rate, color=col, lw=2, ls=ls, marker="o", ms=4, label=m)
pct(ax, "y", 1)
pct(ax, "x")
ax.set_xlabel("Share of applicants approved (safest first)")
ax.set_ylabel("5-year default rate of approved loans")
ax.set_title("7(a), FY2012-2015 loans: the challenger only pays off at strict cut-offs", loc="left", color=INK)
ax.legend()
fig.savefig(FIGS / "tradeoff_curve.png")
plt.close(fig)

# 4. segment Gini, 7(a), size bands and processing method
s = pd.read_csv(TABLES / "segment_performance.csv")
s7 = s[(s.program == "7(a)") & (s.dimension.isin(["size_band", "method_group"]))].copy()
s7["label"] = s7.apply(lambda r: ("Size: " if r.dimension == "size_band" else "Method: ") + str(r.segment), axis=1)
s7 = s7.sort_values(["dimension", "segment"], ascending=[False, True])
fig, ax = plt.subplots(figsize=(8, 4.6))
y = np.arange(len(s7))
ax.barh(y + 0.18, s7.gini_challenger, height=0.34, color=CHALL, label="Challenger")
ax.barh(y - 0.18, s7.gini_champion, height=0.34, color=CHAMP, label="Champion")
ax.axvline(0, color=MUTED, lw=0.8)
ax.set_yticks(y, s7.label)
ax.invert_yaxis()
ax.set_xlabel("Gini within the segment, FY2012-2015 loans")
ax.set_title("Above $150K, the champion stops ranking risk within a size band", loc="left", color=INK)
ax.legend(loc="lower right")
fig.savefig(FIGS / "segment_gini.png")
plt.close(fig)

# 5. stress: book share vs share of extra stress loss, 7(a)
R = json.loads((OUT / "results.json").read_text())
bd = R["scenario"]["programs"]["7(a)"]["by_dimension"]
rows = [("Method: " + r["segment"], r["book_share"], r["increment_share"]) for r in bd["method_group"]] + \
       [("Size: " + r["segment"], r["book_share"], r["increment_share"]) for r in bd["size_group"]]
rows = [r for r in rows if r[1] > 0.01]
fig, ax = plt.subplots(figsize=(8, 4))
y = np.arange(len(rows))
ax.barh(y - 0.18, [r[1] for r in rows], height=0.34, color=MUTED, label="Share of today's active book")
ax.barh(y + 0.18, [max(r[2], 0) for r in rows], height=0.34, color=CHALL,
        label="Share of extra loss, severely adverse vs baseline")
ax.set_yticks(y, [r[0] for r in rows])
ax.invert_yaxis()
pct(ax, "x")
ax.set_title("7(a) stress: Express and sub-$150K loans are small slices but carry ~40% of the extra loss",
             loc="left", color=INK, fontsize=10, pad=34)
ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, fontsize=9)
fig.savefig(FIGS / "stress_concentration.png")
plt.close(fig)

# 6. charge-off history vs bank benchmark
b = pd.read_csv(TABLES / "bank_benchmark.csv", parse_dates=["qstart"])
b = b[b.qstart >= "2003-01-01"]
fig, ax = plt.subplots(figsize=(8, 3.8))
ax.plot(b.qstart, b["sba_7a_chargeoff_pct"] / 100, color=CHALL, lw=2, label="SBA 7(a) (loan count)")
ax.plot(b.qstart, b["sba_504_chargeoff_pct"] / 100, color=CHAMP, lw=2, label="SBA 504 (loan count)")
ax.plot(b.qstart, b["bank_business_loan_chargeoff_pct"] / 100, color=MUTED, lw=1.6, ls="--",
        label="All banks, business loans (FRED)")
pct(ax, "y", 0)
ax.set_ylabel("Annualized charge-off rate")
ax.set_title("SBA loans charge off at several times the bank average, and peak with the 2009-10 recession",
             loc="left", color=INK, fontsize=10)
ax.legend()
fig.savefig(FIGS / "chargeoff_history.png")
plt.close(fig)
print("figures written:", sorted(p.name for p in FIGS.glob("*.png")))
