"""
site/charts.py
--------------
Charts and infographics for the case study, in the same visual language as the
construction-delay case study: chart cards (.chart), bar rows (.rows .r), stacked
decomposition bars (.decomp), KPI tiles (.kpis), a cost strip, an interactive slider,
monitoring cards with status badges.

Everything is drawn here as inline SVG/HTML from the committed outputs: no chart
library and no network calls. Every chart has a hover/focus tooltip, an aria-label
and (for plotted series) a "Show the data" table.

Series colors follow the validated reference palette: slot 1 blue (challenger),
slot 2 orange (champion); actual = page ink; neutrals = page gray.
"""
import html
import json

esc = lambda s: html.escape(str(s), quote=True)

CSS = """
:root{--s1:light-dark(#257de0,#338ced);--s2:light-dark(#f47230,#e76624);--bad:light-dark(#c62d2e,#ef6b6b);--good2:light-dark(#0a7a24,#3cc25a);--gry:light-dark(#9aa1ab,#6b7380)}
.chart{border:1px solid var(--rule);border-radius:8px;padding:16px;background:var(--bg);margin:0}
.chart h4{margin:0 0 4px;font:700 16px/1.3 Archivo,sans-serif}
.chart .sub{font-size:13.5px;color:var(--mute);margin-bottom:10px}
.chart svg{width:100%;height:auto;display:block;overflow:visible}
.chart svg text{font:12.5px Inter,sans-serif;fill:var(--mute)}
.chart svg text.lab{fill:var(--ink);font-weight:600}
.chart svg .gl{stroke:var(--rule)}
.chart svg .hit{fill:transparent;cursor:crosshair}
.chart svg .hit:focus{outline:none}
.chart svg .xh{stroke:var(--mute);stroke-dasharray:3 3;opacity:0;pointer-events:none}
.chart details{font-size:13px;margin-top:8px;color:var(--mute)}
.chart details table{font-size:13px;margin-top:6px}
.chart details td,.chart details th{padding:4px 8px}
.cgrid{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:20px;margin:16px 0}
.lg{display:flex;gap:16px;flex-wrap:wrap;font-size:13px;margin-bottom:6px;color:var(--mute)}
.lg i{display:inline-block;width:14px;height:4px;border-radius:2px;margin-right:6px;vertical-align:middle}
.lg i.sq{height:10px;width:10px;vertical-align:-1px}
.rows{display:grid;gap:6px}
.r{display:grid;grid-template-columns:minmax(0,8.5em) minmax(0,1fr) 4.2em;gap:10px;align-items:center;font-size:14px}
.r .t{height:20px;background:color-mix(in srgb,var(--rule) 45%,transparent);border-radius:0 4px 4px 0;position:relative}
.r .t i{display:block;height:100%;background:var(--s1);border-radius:0 4px 4px 0}
.r .t i.hi{background:var(--s2)}.r .t i.ink{background:var(--ink)}.r .t i.w{background:var(--s2)}.r .t i.x{background:var(--bad)}.r .t i.g{background:var(--gry)}
.r .t .mk{position:absolute;top:-3px;bottom:-3px;width:2px;background:var(--bad)}
.r .v{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap;font-weight:600}
.find{display:grid;grid-template-columns:auto minmax(0,1fr);gap:10px 14px;margin:6px 0}
.find b.n{font:800 22px Archivo,sans-serif;color:var(--s2);min-width:1.4em}
.find p{margin:0}
.kpis{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px}
.kpis div{border:1px solid var(--rule);border-radius:6px;padding:10px 12px;background:var(--bg)}
.kpis b{display:block;font:800 clamp(22px,2.6vw,30px)/1.15 Archivo,sans-serif;font-variant-numeric:tabular-nums}
.kpis span{font-size:13px;color:var(--mute)}
.coststrip{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:2px;margin:12px 0 22px}
.coststrip div{background:#0f1b2d;color:#fff;padding:14px}
.coststrip div:last-child{background:#c2410c}
.coststrip b{display:block;font:800 clamp(22px,2.6vw,30px)/1.1 Archivo,sans-serif}
.coststrip span{font-size:13.5px;color:#eef3fb}
.decomp{display:grid;gap:8px;margin:12px 0}
.drow{display:grid;grid-template-columns:minmax(0,9em) minmax(0,1fr);gap:10px;align-items:center;font-size:14px}
.dtrack{display:flex;height:30px;border-radius:4px;overflow:hidden;gap:2px}
.dtrack div{display:flex;align-items:center;justify-content:center;color:#fff;font-size:12.5px;font-weight:600;white-space:nowrap;overflow:hidden}
.keyl{display:flex;gap:18px;flex-wrap:wrap;font-size:13.5px;margin-top:6px;color:var(--mute)}
.keyl i{display:inline-block;width:14px;height:14px;border-radius:2px;vertical-align:-2px;margin-right:6px}
.pill{display:inline-block;padding:1px 8px;border-radius:10px;font-size:12px;font-weight:600;white-space:nowrap}
.pill.on{background:color-mix(in srgb,var(--bad) 18%,transparent);color:var(--bad)}
.pill.off{background:color-mix(in srgb,var(--rule) 60%,transparent);color:var(--mute)}
.pill.dep{background:color-mix(in srgb,var(--s1) 18%,transparent);color:var(--s1)}
.badge{display:inline-block;padding:3px 10px;border-radius:12px;font-size:13px;font-weight:600;margin-left:8px;vertical-align:2px}
.badge.ok{background:color-mix(in srgb,var(--good2) 18%,transparent);color:var(--good2)}
.badge.no{background:color-mix(in srgb,var(--bad) 18%,transparent);color:var(--bad)}
.mon{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:20px}
.waffles{display:grid;grid-template-columns:1fr 1fr;gap:18px}
.waffle{display:grid;grid-template-columns:repeat(10,1fr);gap:2px;max-width:170px}
.waffle span{aspect-ratio:1;border-radius:2px;background:color-mix(in srgb,var(--rule) 45%,transparent)}
.waffle span.on{background:var(--s2)}.waffle.b span.on{background:var(--s1)}
.waffles b{font:800 28px Archivo,sans-serif;display:block;margin-top:6px}
.waffles small{font-size:13px;color:var(--mute);display:block;max-width:24ch}
.verdict{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px;margin:6px 0 18px}
.verdict div{border:1px solid var(--rule);border-top:6px solid;border-radius:8px;padding:14px 16px;background:var(--bg)}
.verdict .ok{border-top-color:#0aac23}.verdict .no{border-top-color:#dc3c3d}
.verdict b{font:800 20px Archivo,sans-serif;display:flex;gap:8px;align-items:center}
.verdict .ic{display:inline-grid;place-items:center;width:26px;height:26px;border-radius:50%;color:#fff;font-size:14px;flex:none}
.verdict .ok .ic{background:#0aac23}.verdict .no .ic{background:#dc3c3d}
.verdict p{font-size:14px;margin:8px 0 0;color:var(--mute)}
.vtip{position:fixed;z-index:50;pointer-events:none;opacity:0;transition:opacity .08s;background:var(--bg);color:var(--ink);
  border:1px solid var(--rule);border-radius:6px;padding:7px 10px;font:13px/1.45 Inter,sans-serif;box-shadow:0 4px 14px rgba(0,0,0,.14);max-width:270px}
.vtip .sw{display:inline-block;width:9px;height:9px;border-radius:2px;margin-right:6px}
@media(max-width:860px){.cgrid,.mon,.verdict{grid-template-columns:minmax(0,1fr)}.kpis{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:600px){.chart{overflow-x:auto}.chart svg{min-width:540px}.chart svg text{font-size:15px}.chart svg text.lab{font-size:15px}.coststrip{grid-template-columns:minmax(0,1fr)}.r{grid-template-columns:minmax(0,7em) minmax(0,1fr) 3.6em;font-size:13px}.drow{grid-template-columns:minmax(0,1fr)}}
"""

JS = """
<script>
(()=>{
const t=document.createElement('div');t.className='vtip';t.setAttribute('role','status');document.body.appendChild(t);
const place=e=>{const w=t.offsetWidth,h=t.offsetHeight;let x=e.clientX+14,y=e.clientY+14;
 if(x+w>innerWidth-8)x=e.clientX-w-14;if(y+h>innerHeight-8)y=e.clientY-h-14;t.style.left=x+'px';t.style.top=y+'px'};
const xh=(el,on)=>{const s=el.closest('svg'),l=s&&s.querySelector('.xh');if(!l)return;if(on&&el.dataset.x){l.setAttribute('x1',el.dataset.x);l.setAttribute('x2',el.dataset.x);l.style.opacity=1}else l.style.opacity=0};
const show=(el,e)=>{t.innerHTML=el.dataset.tip;t.style.opacity=1;xh(el,1);if(e)place(e);else{const r=el.getBoundingClientRect();place({clientX:r.left+r.width/2,clientY:r.top})}};
const hide=el=>{t.style.opacity=0;xh(el,0)};
const bind=root=>root.querySelectorAll('[data-tip]').forEach(el=>{if(el._b)return;el._b=1;
 el.addEventListener('pointerenter',e=>show(el,e));el.addEventListener('pointermove',place);el.addEventListener('pointerleave',()=>hide(el));
 el.addEventListener('focus',()=>show(el));el.addEventListener('blur',()=>hide(el))});
bind(document);
/* approval-rate slider */
const S=window.TRADE, ar=document.getElementById('ar');
if(S&&ar){const fmt=v=>(v*100).toFixed(2)+'%';
 const up=()=>{const r=S[ar.value];document.getElementById('arv').textContent=Math.round(r.rate*100)+'%';
  document.getElementById('ark').innerHTML=[[fmt(r.ch_dr),'default rate, challenger'],[fmt(r.cp_dr),'default rate, champion'],
   ['$'+Math.round(r.saved).toLocaleString('en-US')+'M','fewer charge-offs with the challenger'],['$'+r.bn.toFixed(0)+'B','approved, '+r.loans.toLocaleString('en-US')+' loans']]
   .map(([b,s])=>`<div><b>${b}</b><span>${s}</span></div>`).join('')};
 ar.addEventListener('input',up);up();}
})();
</script>
"""


def _p(x, d=1):
    return f"{x * 100:.{d}f}%"


def _sw(c):
    return f'<span class="sw" style="background:{c}"></span>'


def _path(pts):
    return "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)


def _table(head, rows):
    th = "".join(f"<th>{esc(h)}</th>" for h in head)
    tr = "".join("<tr>" + "".join(f"<td>{esc(c)}</td>" for c in r) + "</tr>" for r in rows)
    return (f'<details><summary>Show the data</summary><div class="scroll"><table><thead><tr>{th}</tr></thead>'
            f'<tbody>{tr}</tbody></table></div></details>')


def _lg(items):
    return '<div class="lg">' + "".join(
        f'<span><i class="{"sq" if sq else ""}" style="background:{c}"></i>{esc(l)}</span>' for l, c, sq in items) + "</div>"


def _card(title, sub, body, extra=""):
    return f'<figure class="chart"><h4>{title}</h4><div class="sub">{sub}</div>{body}{extra}</figure>'


def _bar_rows(items, top, cols=None):
    """items: (label, value, value_text, css_class, tooltip)"""
    out = []
    for lab, v, vt, cl, tip in items:
        st = f' style="grid-template-columns:{cols}"' if cols else ""
        out.append(f'<div class="r" tabindex="0" data-tip="{esc(tip)}"{st}><span>{esc(lab)}</span>'
                   f'<div class="t"><i class="{cl}" style="width:{max(v, 0) / top * 100:.1f}%"></i></div><span class="v">{vt}</span></div>')
    return '<div class="rows">' + "".join(out) + "</div>"


# ------------------------------------------------------------------ problem section
def cost_strip(a7_loans, dev_dr, oot_dr, pred_oot):
    return ('<div class="coststrip">'
            f'<div><b>{a7_loans:,}</b><span>7(a) loans scored, approved FY2003-2021</span></div>'
            f'<div><b>{_p(dev_dr)} → {_p(oot_dr)}</b><span>5-year default rate, FY2003-11 loans vs FY2012-15 loans</span></div>'
            f'<div><b>{_p(pred_oot, 0)} predicted</b><span>what both models still say for FY2012-15 loans</span></div></div>')


def window_split(vs):
    d = vs.groupby(["sample_window"]).agg(loans=("loans", "sum"), k=("defaults_5y", "sum"))
    total = int(d.loans.sum())
    spec = [("Development", "FY2003-11", "the models learn here", "#5a6472"),
            ("Out-of-time", "FY2012-15", "the test that matters", "var(--s1)"),
            ("Recent", "FY2016-21", "COVID-relief years", "var(--s2)")]
    segs, key = [], []
    for w, yrs, what, c in spec:
        n, k = int(d.loc[w, "loans"]), int(d.loc[w, "k"])
        tip = f"<b>{w}</b> ({yrs})<br>{n:,} loans · {k:,} defaults ({_p(k / n)})<br>{what}"
        segs.append(f'<div tabindex="0" data-tip="{esc(tip)}" style="flex:{n};background:{c}">{n / 1000:,.0f}K</div>')
        key.append(f'<span><i style="background:{c}"></i>{w}, {yrs}: {what} ({_p(k / n)} defaulted)</span>')
    return _card(f"{total:,} loans, split by time, not at random",
                 "Every 7(a) and 504 loan approved FY2003-2021, so each has had 5 years to show its outcome. Hover a block.",
                 f'<div class="decomp"><div class="drow"><span>All model loans</span><div class="dtrack" role="img" '
                 f'aria-label="Loans by sample window">{"".join(segs)}</div></div></div><div class="keyl">{"".join(key)}</div>')


# ------------------------------------------------------------------ findings
def vintage_chart(vt, prog="7(a)"):
    d = vt[vt.program == prog].sort_values("approval_fy")
    W, H, L, R, T, B = 640, 400, 44, 112, 28, 30
    x0, x1, ymax = d.approval_fy.min(), d.approval_fy.max(), 0.30
    sx = lambda v: L + (v - x0) / (x1 - x0) * (W - L - R)
    sy = lambda v: T + (1 - v / ymax) * (H - T - B)
    o = []
    for name, a, b in [("Development", 2003, 2011), ("Out-of-time", 2012, 2015), ("Recent", 2016, 2021)]:
        xa, xb = sx(max(a - .5, x0)), sx(min(b + .5, x1))
        if name != "Development":
            o.append(f'<rect x="{xa:.1f}" y="{T}" width="{xb - xa:.1f}" height="{H - T - B}" fill="var(--panel)"/>')
        o.append(f'<text x="{(xa + xb) / 2:.1f}" y="{T - 9}" text-anchor="middle">{name}</text>')
    for v in [0, .1, .2, .3]:
        o.append(f'<line class="gl" x1="{L}" x2="{W - R}" y1="{sy(v):.1f}" y2="{sy(v):.1f}"/>'
                 f'<text x="{L - 6}" y="{sy(v) + 4:.1f}" text-anchor="end">{v * 100:.0f}%</text>')
    for v in range(2004, x1 + 1, 3):
        o.append(f'<text x="{sx(v):.1f}" y="{H - B + 18}" text-anchor="middle">{v}</text>')
    ser = [("Actual", "actual_default_rate", "var(--ink)"), ("Champion", "predicted_champion", "var(--s2)"),
           ("Challenger", "predicted_challenger", "var(--s1)")]
    ends = []
    for name, col, c in ser:
        pts = [(sx(a), sy(b)) for a, b in zip(d.approval_fy, d[col])]
        o.append(f'<path d="{_path(pts)}" fill="none" stroke="{c}" stroke-width="2.2" stroke-linejoin="round"/>')
        ends.append([pts[-1][1], name, c, d[col].iloc[-1]])
    ends.sort()
    for i in range(1, len(ends)):
        ends[i][0] = max(ends[i][0], ends[i - 1][0] + 15)
    for y, name, c, v in ends:
        o.append(f'<text class="lab" x="{W - R + 8}" y="{y + 4:.1f}" style="fill:{c}">{name} {_p(v)}</text>')
    o.append(f'<line class="xh" x1="0" x2="0" y1="{T}" y2="{H - B}"/>')
    step = (W - L - R) / (x1 - x0)
    for _, r in d.iterrows():
        cx = sx(r.approval_fy)
        tip = (f"<b>FY{r.approval_fy}</b> · {r.window} · {int(r.loans):,} loans<br>{_sw('var(--ink)')}Actual {_p(r.actual_default_rate)}"
               f"<br>{_sw('var(--s1)')}Challenger {_p(r.predicted_challenger)}<br>{_sw('var(--s2)')}Champion {_p(r.predicted_champion)}")
        o.append(f'<rect class="hit" x="{cx - step / 2:.1f}" y="{T}" width="{step:.1f}" height="{H - T - B}" data-x="{cx:.1f}" data-tip="{esc(tip)}"/>')
    svg = (f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="5-year default rate by approval year for {prog} loans: actual defaults '
           f'fall to about 3 to 4 percent after 2011 while both models keep predicting about 10 percent.">{"".join(o)}</svg>')
    return _card("After 2011 the models keep predicting a recession that never came",
                 f"{prog}: share of loans charged off within 5 years, by approval year. Hover any year.",
                 _lg([("Actual", "var(--ink)", 0), ("Champion (logistic)", "var(--s2)", 0), ("Challenger (LightGBM)", "var(--s1)", 0)]) + svg,
                 _table(["Year", "Window", "Loans", "Actual", "Champion", "Challenger"],
                        [[r.approval_fy, r.window, f"{int(r.loans):,}", _p(r.actual_default_rate), _p(r.predicted_champion),
                          _p(r.predicted_challenger)] for _, r in d.iterrows()]))


def calibration_rows(pred, actual, recal, recal_actual):
    top = max(pred, actual, recal) * 1.04
    items = [("Model predicts", pred, _p(pred), "", "Challenger's average prediction, FY2012-2015 7(a) loans"),
             ("Actually defaulted", actual, _p(actual), "ink", "Share charged off within 5 years"),
             ("After recalibration", recal, _p(recal), "g", f"FY2014-15 prediction after a 2-parameter fix fitted on FY2012-13; actual {_p(recal_actual)}")]
    return _card(f"Ranking works; the default rate is about {pred / actual:.0f}x too high",
                 "7(a) out-of-time loans. Approvals need the ranking; pricing and reserves need the level.",
                 _bar_rows(items, top, "minmax(0,10em) minmax(0,1fr) 4.2em"))


def business_age_rows(seg, prog="7(a)"):
    s = seg[(seg.program == prog) & (seg.dimension == "business_age") & (seg.segment != "Unknown")].set_index("segment")
    order = ["Startup", "New (under 2 yrs)", "Existing (2+ yrs)"]
    top = max(s.actual_default_rate.max(), s.predicted_challenger.max(), s.predicted_champion.max()) * 1.04
    blocks = []
    for a in order:
        r = s.loc[a]
        items = [("Actual", r.actual_default_rate, _p(r.actual_default_rate), "ink", f"<b>{a}</b><br>Actual default {_p(r.actual_default_rate)}"),
                 ("Challenger", r.predicted_challenger, _p(r.predicted_challenger), "", f"<b>{a}</b><br>Challenger predicts {_p(r.predicted_challenger)}"),
                 ("Champion", r.predicted_champion, _p(r.predicted_champion), "hi", f"<b>{a}</b><br>Champion predicts {_p(r.predicted_champion)}")]
        blocks.append(f'<div style="margin:8px 0 4px;font-weight:600;font-size:14px">{a} <span class="note">· {int(r.loans):,} loans</span></div>'
                      + _bar_rows(items, top, "minmax(0,6.5em) minmax(0,1fr) 3.8em"))
    st, ex = s.loc["Startup"], s.loc["Existing (2+ yrs)"]
    return _card("What credit officers will push back on: startups",
                 f"FY2012-2015 7(a). Startups default {st.actual_default_rate / ex.actual_default_rate:.1f}x as often as established firms, "
                 "but both models rate them no riskier.", "".join(blocks))


def leakage_waffles(co, pif):
    def waffle(share, cls):
        n = round(share * 100)
        return f'<div class="waffle {cls}" aria-hidden="true">' + "".join(f'<span class="{"on" if i < n else ""}"></span>' for i in range(100)) + "</div>"
    return _card("The trap: a field that changes after a loan goes bad",
                 "Share of 7(a) loans whose term is a whole number of years. A field set at approval should look the same in both groups.",
                 f'<div class="waffles" role="img" aria-label="{_p(co, 0)} of charged-off loans vs {_p(pif, 0)} of paid-off loans have a whole-year term">'
                 f'<div>{waffle(co, "")}<b style="color:var(--s2)">{_p(co, 0)}</b><small>of charged-off loans</small></div>'
                 f'<div>{waffle(pif, "b")}<b style="color:var(--s1)">{_p(pif, 0)}</b><small>of paid-off loans</small></div></div>'
                 '<p class="note" style="margin:10px 0 0">With term in the model the challenger scored AUC 0.96. SBA revises term after a charge-off, so it was removed.</p>')


def segment_dumbbell(seg, prog="7(a)"):
    s = seg[(seg.program == prog) & (seg.dimension.isin(["size_band", "method_group"]))].copy()
    s["grp"] = s.dimension.map({"size_band": "Loan size", "method_group": "Processing method"})
    s["name"] = s.segment.str.replace(r"^\d\. ", "", regex=True)
    s = s.sort_values(["grp", "segment"])
    W, L, R, T, row = 640, 150, 24, 30, 26
    H = T + row * (len(s) + 2) + 30
    lo, hi = -0.1, 0.45
    sx = lambda v: L + (v - lo) / (hi - lo) * (W - L - R)
    o, y = [], T
    for v in [-0.1, 0, 0.1, 0.2, 0.3, 0.4]:
        o.append(f'<line class="gl" x1="{sx(v):.1f}" x2="{sx(v):.1f}" y1="{T - 4}" y2="{H - 28}" style="{"stroke:var(--mute)" if v == 0 else ""}"/>'
                 f'<text x="{sx(v):.1f}" y="{H - 10}" text-anchor="middle">{v:.1f}</text>')
    o.append(f'<text x="{sx(0) + 5:.1f}" y="{T - 10}">0 = no better than a coin flip</text>')
    for grp, gdf in s.groupby("grp", sort=False):
        y += row
        o.append(f'<text class="lab" x="0" y="{y - 6}">{grp}</text>')
        for _, r in gdf.iterrows():
            yy = y + row / 2 - 4
            a, b = r.gini_champion, r.gini_challenger
            o.append(f'<text x="0" y="{yy + 4:.1f}" style="{"fill:var(--ink);font-weight:600" if a < 0.06 else ""}">{esc(r["name"])}</text>'
                     f'<line x1="{sx(a):.1f}" x2="{sx(b):.1f}" y1="{yy:.1f}" y2="{yy:.1f}" stroke="var(--rule)" stroke-width="3"/>'
                     f'<circle cx="{sx(a):.1f}" cy="{yy:.1f}" r="6" fill="var(--s2)" stroke="var(--bg)" stroke-width="2"/>'
                     f'<circle cx="{sx(b):.1f}" cy="{yy:.1f}" r="6" fill="var(--s1)" stroke="var(--bg)" stroke-width="2"/>')
            tip = (f"<b>{esc(r['name'])}</b> · {int(r.loans):,} loans<br>{_sw('var(--s1)')}Challenger Gini {b:.2f}<br>"
                   f"{_sw('var(--s2)')}Champion Gini {a:.2f}<br>Actual default {_p(r.actual_default_rate)}")
            o.append(f'<rect class="hit" tabindex="0" x="0" y="{yy - row / 2:.1f}" width="{W}" height="{row}" data-tip="{esc(tip)}"/>')
            y += row
    svg = (f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Gini within each loan-size band and processing method, FY2012-2015. '
           f'Above 150 thousand dollars the champion is near zero while the challenger stays near 0.2.">{"".join(o)}</svg>')
    return _card("Above $150K, the simple model stops ranking risk",
                 "Gini inside each segment, FY2012-2015 7(a) loans. Higher is better. Hover a row.",
                 _lg([("Champion (logistic)", "var(--s2)", 1), ("Challenger (LightGBM)", "var(--s1)", 1)]) + svg,
                 _table(["Group", "Segment", "Loans", "Champion Gini", "Challenger Gini"],
                        [[r.grp, r["name"], f"{int(r.loans):,}", f"{r.gini_champion:.2f}", f"{r.gini_challenger:.2f}"] for _, r in s.iterrows()]))


# ------------------------------------------------------------------ model results
def _trade_rows(curve, prog="7(a)"):
    c = curve[curve.program == prog]
    out = []
    for v in sorted(c.approval_rate.round(2).unique()):
        a = c[(c.approval_rate.round(2) == v) & (c.model.str.startswith("Champion"))].iloc[0]
        b = c[(c.approval_rate.round(2) == v) & (c.model.str.startswith("Challenger"))].iloc[0]
        out.append({"rate": float(v), "ch_dr": float(b.default_rate), "cp_dr": float(a.default_rate),
                    "saved": float((a.chargeoffs_5y - b.chargeoffs_5y) / 1e6), "bn": float(b.dollars_approved / 1e9),
                    "loans": int(b.loans_approved)})
    return out


def tradeoff_chart(curve, prog="7(a)"):
    rows = _trade_rows(curve, prog)
    W, H, L, R, T, B = 640, 280, 50, 20, 14, 40
    ylo, yhi = 0.02, 0.036
    sx = lambda v: L + (v - 0.5) / 0.5 * (W - L - R)
    sy = lambda v: T + (1 - (v - ylo) / (yhi - ylo)) * (H - T - B)
    o = []
    for v in [0.020, 0.024, 0.028, 0.032, 0.036]:
        o.append(f'<line class="gl" x1="{L}" x2="{W - R}" y1="{sy(v):.1f}" y2="{sy(v):.1f}"/>'
                 f'<text x="{L - 6}" y="{sy(v) + 4:.1f}" text-anchor="end">{v * 100:.1f}%</text>')
    for r in rows[::2]:
        o.append(f'<text x="{sx(r["rate"]):.1f}" y="{H - B + 18}" text-anchor="middle">{r["rate"] * 100:.0f}%</text>')
    o.append(f'<text x="{(L + W - R) / 2:.0f}" y="{H - 4}" text-anchor="middle">share of applicants approved (safest first)</text>')
    for key, name, c, dy in [("cp_dr", "Champion", "var(--s2)", -9), ("ch_dr", "Challenger", "var(--s1)", 18)]:
        pts = [(sx(r["rate"]), sy(r[key])) for r in rows]
        o.append(f'<path d="{_path(pts)}" fill="none" stroke="{c}" stroke-width="2.2"/>')
        o += [f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="{c}"/>' for x, y in pts]
        o.append(f'<text class="lab" x="{pts[0][0] + 4:.1f}" y="{pts[0][1] + dy:.1f}" style="fill:{c}">{name}</text>')
    o.append(f'<line class="xh" x1="0" x2="0" y1="{T}" y2="{H - B}"/>')
    step = sx(0.55) - sx(0.5)
    for r in rows:
        tip = (f"<b>Approve {r['rate'] * 100:.0f}%</b><br>{_sw('var(--s1)')}Challenger {_p(r['ch_dr'], 2)} default<br>"
               f"{_sw('var(--s2)')}Champion {_p(r['cp_dr'], 2)} default<br>${r['saved']:,.0f}M fewer charge-offs on ${r['bn']:.0f}B")
        o.append(f'<rect class="hit" x="{sx(r["rate"]) - step / 2:.1f}" y="{T}" width="{step:.1f}" height="{H - T - B}" '
                 f'data-x="{sx(r["rate"]):.1f}" data-tip="{esc(tip)}"/>')
    svg = (f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Default rate of approved FY2012-2015 7(a) loans against the share approved: '
           f'the challenger is clearly better at strict cut-offs and about equal above 75 percent.">{"".join(o)}</svg>')
    return _card("The complex model pays off at strict cut-offs",
                 "Default rate of the loans each model would approve, FY2012-2015 7(a). Hover for the dollars.",
                 _lg([("Champion (logistic)", "var(--s2)", 0), ("Challenger (LightGBM)", "var(--s1)", 0)]) + svg,
                 _table(["Approved", "Champion default", "Challenger default", "Charge-offs saved"],
                        [[f"{r['rate'] * 100:.0f}%", _p(r["cp_dr"], 2), _p(r["ch_dr"], 2), f"${r['saved']:,.0f}M"] for r in rows]))


def approval_slider(curve, prog="7(a)"):
    rows = _trade_rows(curve, prog)
    i80 = next(i for i, r in enumerate(rows) if abs(r["rate"] - 0.8) < 1e-6)
    data = json.dumps([{k: (round(v, 6) if isinstance(v, float) else v) for k, v in r.items()} for r in rows])
    return (f'<script>window.TRADE={data};</script>'
            + _card("Choosing the cut-off with the credit committee",
                    "Drag to set how many applicants the bank approves. The numbers are FY2012-2015 7(a) loans, followed for 5 years.",
                    f'<div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-bottom:8px">'
                    f'<label for="ar" style="font-weight:600;font-size:14px">Approve the safest</label>'
                    f'<input type="range" id="ar" min="0" max="{len(rows) - 1}" step="1" value="{i80}" '
                    f'style="accent-color:var(--s2);width:min(260px,100%);height:44px" aria-describedby="arv"><b id="arv">80%</b></div>'
                    f'<div class="kpis" id="ark" aria-live="polite"></div>'))


def drivers(drv, coefs, prog="7(a)"):
    names = {"log_amount": "Loan amount", "method_group": "Processing method", "sector": "Industry", "region": "Region",
             "size_band": "Loan-size band", "business_age_m": "Business age", "log_jobs": "Jobs supported", "collateral": "Collateral",
             "guarantee_band": "Guarantee band", "jobs_band": "Jobs band", "guarantee_share": "SBA guarantee share",
             "revolver": "Revolving line", "business_type": "Business type", "franchise": "Franchise",
             "third_party_ratio": "Third-party share", "third_party_band": "Third-party band", "term_band": "Term band"}
    d = drv[(drv.program == prog)].sort_values("mean_abs_contribution", ascending=False).head(8)
    top = d.mean_abs_contribution.max()
    left = _card("What moves the challenger's score",
                 "Average size of each input's push on a loan's risk (log-odds), FY2012-2015 7(a) loans.",
                 _bar_rows([(names.get(r.feature, r.feature), r.mean_abs_contribution, f"{r.mean_abs_contribution:.2f}",
                             "", f"<b>{names.get(r.feature, r.feature)}</b><br>mean |contribution| {r.mean_abs_contribution:.3f}")
                            for i, (_, r) in enumerate(d.iterrows())], top, "minmax(0,11em) minmax(0,1fr) 3.4em"))
    c = coefs[(coefs.program == prog) & ~coefs.term.str.contains("infrequent")].copy()
    c["label"] = (c.term.str.replace("method_group_", "Method: ").str.replace("sector_", "Industry: ")
                  .str.replace("business_age_m_", "Age: ").str.replace("business_type_", "Type: ").str.replace("size_band_", "Size: ")
                  .str.replace("region_", "Region: ").str.replace(r": \d\. ", ": ", regex=True))
    c = c[~c.label.str.contains("_")]
    pick = c.sort_values("odds_ratio").head(3).to_dict("records") + c.sort_values("odds_ratio").tail(3).to_dict("records")
    items = []
    for r in pick:
        up = r["odds_ratio"] > 1
        items.append((r["label"], abs(r["odds_ratio"] - 1), f"{r['odds_ratio']:.2f}x", "hi" if up else "",
                      f"<b>{esc(r['label'])}</b><br>odds ratio {r['odds_ratio']:.2f}: {'raises' if up else 'lowers'} the odds of default"))
    right = _card("Reading the champion: odds ratios",
                  "The three inputs that raise default odds most (orange) and lower them most (blue). Bar = distance from 1.0.",
                  _bar_rows(items, max(x[1] for x in items), "minmax(0,13em) minmax(0,1fr) 3.4em"))
    return f'<div class="cgrid">{left}{right}</div>'


# ------------------------------------------------------------------ downturn
def unemployment_path(rates):
    r = rates[(rates.program == "7(a)") & (rates.dimension == "method_group") & (rates.segment == "Express")]
    W, H, L, R, T, B = 640, 230, 34, 124, 14, 30
    qs = r[r.scenario == "Baseline"].quarter.tolist()
    b = r[r.scenario == "Baseline"].unemployment_lagged.tolist()
    s = r[r.scenario == "Severely adverse"].unemployment_lagged.tolist()
    sx = lambda i: L + i / (len(qs) - 1) * (W - L - R)
    sy = lambda v: T + (1 - v / 11) * (H - T - B)
    o = []
    for v in [0, 2, 4, 6, 8, 10]:
        o.append(f'<line class="gl" x1="{L}" x2="{W - R}" y1="{sy(v):.1f}" y2="{sy(v):.1f}"/><text x="{L - 6}" y="{sy(v) + 4:.1f}" text-anchor="end">{v}%</text>')
    for i, q in enumerate(qs):
        if i % 2 == 0:
            o.append(f'<text x="{sx(i):.1f}" y="{H - B + 18}" text-anchor="middle">{q.replace("-", " ")}</text>')
    for vals, name, c in [(b, "Baseline", "var(--gry)"), (s, "Severely adverse", "var(--s2)")]:
        pts = [(sx(i), sy(v)) for i, v in enumerate(vals)]
        o.append(f'<path d="{_path(pts)}" fill="none" stroke="{c}" stroke-width="2.2"/>')
        o.append(f'<text class="lab" x="{W - R + 8}" y="{pts[-1][1] + 4:.1f}" style="fill:{c}">{name}</text>')
    o.append(f'<line class="xh" x1="0" x2="0" y1="{T}" y2="{H - B}"/>')
    step = sx(1) - sx(0)
    for i, q in enumerate(qs):
        tip = f"<b>{q}</b><br>{_sw('var(--s2)')}Severely adverse {s[i]:.1f}%<br>{_sw('var(--gry)')}Baseline {b[i]:.1f}%"
        o.append(f'<rect class="hit" x="{sx(i) - step / 2:.1f}" y="{T}" width="{step:.1f}" height="{H - T - B}" data-x="{sx(i):.1f}" data-tip="{esc(tip)}"/>')
    svg = (f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Fed 2026 scenarios: baseline unemployment stays near {b[0]:.1f} percent; '
           f'severely adverse rises to {max(s):.1f} percent.">{"".join(o)}</svg>')
    return _card("The shock: unemployment more than doubles",
                 "Federal Reserve 2026 stress-test paths, the scenario model's only driver. Hover a quarter.", svg,
                 _table(["Quarter", "Baseline", "Severely adverse"], [[q, f"{b[i]:.1f}%", f"{s[i]:.1f}%"] for i, q in enumerate(qs)]))


def stress_decomp(losses, prog="7(a)"):
    l = losses[losses.program == prog]
    blocks, keys = [], []
    grays = ["#7d8796", "#a3abb6", "#5a6472", "#c3c9d1"]
    for dim, title, hot in [("method_group", "By product", "Express"), ("size_group", "By loan size", "Under $150K")]:
        d = l[l.dimension == dim].copy()
        d["inc_share"] = d.stress_increment.clip(lower=0) / d.stress_increment.clip(lower=0).sum()
        order = [hot] + [x for x in d.sort_values("book_share", ascending=False).segment if x != hot]
        d = d.set_index("segment").loc[order]
        col = {x: ("var(--s2)" if x == hot else grays[i % len(grays)]) for i, x in enumerate(order)}
        rows = []
        for lab, k in [("Today's book", "book_share"), ("Extra loss", "inc_share")]:
            segs = []
            for x, r in d.iterrows():
                if r[k] <= 0.002:
                    continue
                tip = (f"<b>{esc(x)}</b><br>{_p(r.book_share)} of today's book<br>{_p(r.inc_share)} of the extra stress loss<br>"
                       f"Losses {r.stress_multiple:.1f}x baseline")
                segs.append(f'<div tabindex="0" data-tip="{esc(tip)}" style="flex:{r[k]:.4f};background:{col[x]}">{_p(r[k], 0) if r[k] > 0.045 else ""}</div>')
            rows.append(f'<div class="drow"><span>{lab}</span><div class="dtrack">{"".join(segs)}</div></div>')
        hr = d.loc[hot]
        blocks.append(f'<div style="margin-top:6px"><b style="font-size:14px">{title}:</b> <span class="note"><span style="color:var(--s2);font-weight:700">{esc(hot)}</span> '
                      f'is {_p(hr.book_share, 0)} of the book and {_p(hr.inc_share, 0)} of the extra loss</span>'
                      f'<div class="decomp" role="img" aria-label="{esc(f"{hot}: {_p(hr.book_share, 0)} of book, {_p(hr.inc_share, 0)} of extra loss")}">{"".join(rows)}</div></div>')
        keys += [[title.replace("By ", ""), x, _p(r.book_share), _p(r.inc_share), f"{r.stress_multiple:.1f}x"] for x, r in d.iterrows()]
    return _card("Small slices of the book carry the recession",
                 "Each bar is 100%. Fed 2026 severely adverse vs baseline, 9 quarters. Hover a slice; gray = the rest of the book.",
                 "".join(blocks), _table(["Cut", "Segment", "Book share", "Share of extra loss", "Stress multiple"], keys))


def chargeoff_history(bench):
    d = bench.copy()
    d["q"] = d.qstart.astype(str).str[:10]
    W, H, L, R, T, B = 640, 260, 34, 150, 12, 28
    n = len(d)
    sx = lambda i: L + i / (n - 1) * (W - L - R)
    sy = lambda v: T + (1 - v / 12) * (H - T - B)
    o = []
    for v in [0, 4, 8, 12]:
        o.append(f'<line class="gl" x1="{L}" x2="{W - R}" y1="{sy(v):.1f}" y2="{sy(v):.1f}"/><text x="{L - 6}" y="{sy(v) + 4:.1f}" text-anchor="end">{v}%</text>')
    for i, q in enumerate(d.q):
        if q.endswith("01-01") and int(q[:4]) % 4 == 0:
            o.append(f'<text x="{sx(i):.1f}" y="{H - B + 18}" text-anchor="middle">{q[:4]}</text>')
    ser = [("sba_7a_chargeoff_pct", "SBA 7(a)", "var(--s1)"), ("sba_504_chargeoff_pct", "SBA 504", "var(--s2)"),
           ("bank_business_loan_chargeoff_pct", "All banks, business", "var(--gry)")]
    ends = []
    for col, name, c in ser:
        pts = [(sx(i), sy(v)) for i, v in enumerate(d[col]) if v == v]
        dash = ' stroke-dasharray="5 3"' if "bank" in col else ""
        o.append(f'<path d="{_path(pts)}" fill="none" stroke="{c}" stroke-width="2"{dash}/>')
        ends.append([pts[-1][1], name, c])
    ends.sort()
    for i in range(1, len(ends)):
        ends[i][0] = max(ends[i][0], ends[i - 1][0] + 15)
    for y, name, c in ends:
        o.append(f'<text class="lab" x="{W - R + 8}" y="{y + 4:.1f}" style="fill:{c}">{name}</text>')
    o.append(f'<line class="xh" x1="0" x2="0" y1="{T}" y2="{H - B}"/>')
    step = sx(1) - sx(0)
    for i, r in d.iterrows():
        tip = (f"<b>{r.q[:4]} Q{(int(r.q[5:7]) - 1) // 3 + 1}</b><br>{_sw('var(--s1)')}SBA 7(a) {r.sba_7a_chargeoff_pct:.2f}%<br>"
               f"{_sw('var(--s2)')}SBA 504 {r.sba_504_chargeoff_pct:.2f}%<br>{_sw('var(--gry)')}All banks {r.bank_business_loan_chargeoff_pct:.2f}%"
               f"<br>Unemployment {r.unemployment_rate:.1f}%")
        o.append(f'<rect class="hit" x="{sx(i) - step / 2:.1f}" y="{T}" width="{step:.2f}" height="{H - T - B}" data-x="{sx(i):.1f}" data-tip="{esc(tip)}"/>')
    pk = d.loc[d.sba_7a_chargeoff_pct.idxmax()]
    svg = (f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Annualized quarterly charge-off rates since 2003: SBA 7(a) peaks near '
           f'{pk.sba_7a_chargeoff_pct:.0f} percent in {pk.q[:4]}, far above the all-bank business-loan rate.">{"".join(o)}</svg>')
    return _card("SBA loans charge off at several times the bank average",
                 "Annualized quarterly charge-off rate. The scenario model is fit on these histories (2003-2019). Hover any quarter.",
                 svg, _table(["Quarter", "SBA 7(a)", "SBA 504", "All banks"],
                             [[r.q, f"{r.sba_7a_chargeoff_pct:.2f}%", f"{r.sba_504_chargeoff_pct:.2f}%", f"{r.bank_business_loan_chargeoff_pct:.2f}%"]
                              for _, r in d.iterrows()]))


# ------------------------------------------------------------------ monitoring
def monitoring(psi, R, recal):
    A7 = R["programs"]["7(a)"]
    X = "Challenger (LightGBM)"
    cards = []
    for w, label in [("Out-of-time", "FY2012-2015 loans"), ("Recent", "FY2016-2021 loans")]:
        q = psi[(psi.program == "7(a)") & (psi.window == w) & (~psi["item"].str.contains("term"))].sort_values("psi", ascending=False).head(5)
        a, pr = A7["actual_dr"][w], A7["predicted_dr"][X][w]
        flag = q.psi.max() > 0.25 or not (0.8 <= a / pr <= 1.25)
        nm = {"method_group": "Processing-method mix", "business_age": "Business-age answers", "size_band": "Loan-size mix",
              "business_type": "Business type", "sector": "Industry mix", "region": "Region mix",
              "Score: Challenger (LightGBM)": "Challenger score", "Score: Champion (logistic)": "Champion score"}
        rows = _bar_rows([(nm.get(r["item"], r["item"]), min(r.psi, 1.0), f"{r.psi:.2f}",
                           "x" if r.psi > 0.25 else "w" if r.psi > 0.1 else "", f"<b>{esc(r['item'])}</b><br>PSI {r.psi:.2f} vs FY2003-11")
                          for _, r in q.iterrows()], 1.0, "minmax(0,12em) minmax(0,1fr) 3.4em")
        cards.append(f'<div class="chart"><h4>Check on {label} <span class="badge {"no" if flag else "ok"}">{"Review triggered" if flag else "Healthy"}</span></h4>'
                     f'<div class="sub">Actual / predicted default {a / pr:.2f} (trigger: outside 0.80-1.25). Gini {A7["gini"][X][w]:.2f}. '
                     f'Largest drift scores (PSI; over 0.25 = review):</div>{rows}</div>')
    return f'<div class="mon">{"".join(cards)}</div>'


def verdict(g7, g5):
    return ('<div class="verdict">'
            f'<div class="ok"><b><span class="ic" aria-hidden="true">✓</span>7(a): approve, with conditions</b>'
            f'<p>Use the challenger to rank and refer (Gini {g7:.2f} on newer loans). Recalibrate before using its default rates, '
            f'overlay startups, retrain within 12 months.</p></div>'
            f'<div class="no"><b><span class="ic" aria-hidden="true">✕</span>504: do not approve</b>'
            f'<p>On recent loans the best model barely ranks risk (Gini {g5:.2f}), and too few loans default to rebuild it.</p></div></div>')


def findings_list(items):
    return "".join(f'<div class="find"><b class="n">{i}</b><p>{t}</p></div>' for i, t in enumerate(items, 1))
