"""Spiral-tracing study - line graphs, scatter plots and summary charts (matplotlib).
Usage: python plots_v2.py trials_clean.csv outdir
Requires: numpy, pandas, scipy, matplotlib
"""
import sys, os
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import stats

src, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
t = pd.read_csv(src)
t["trace_no"] = (t["round"] - 1) * 6 + t.trace_in_round          # 1..12 in session order

OFF, HIGH = "#2a78d6", "#eb6834"
COL = {"OFF": OFF, "HIGH": HIGH}
INK, INK2, MUTED, GRID = "#1a1a1a", "#555555", "#9a9a9a", "#e6e6e6"
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 11, "axes.titlesize": 13, "axes.titleweight": "bold",
    "axes.titlelocation": "left", "axes.titlepad": 12, "axes.labelsize": 11, "axes.labelcolor": INK2,
    "xtick.color": INK2, "ytick.color": INK2, "axes.edgecolor": "#bbbbbb",
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": .8, "axes.axisbelow": True,
    "legend.frameon": False, "legend.fontsize": 10, "lines.linewidth": 2.4,
    "figure.facecolor": "white", "savefig.facecolor": "white", "savefig.bbox": "tight", "savefig.pad_inches": .15,
})

def ci(x):
    x = np.asarray(x, float); x = x[~np.isnan(x)]
    m = x.mean(); h = stats.t.ppf(.975, len(x) - 1) * x.std(ddof=1) / np.sqrt(len(x)); return m, m - h, m + h

def save(fig, name):
    fig.savefig(f"{out}/{name}.png", dpi=300); fig.savefig(f"{out}/{name}.pdf"); plt.close(fig)

def line_by(ax, df, x, levels, y="error_score_mm", labels=None, band=True):
    """Participant-level means -> group mean line with 95% CI band, one line per condition."""
    p = df.groupby(["subject", x, "condition"])[y].mean().reset_index()
    p = p[p[x].isin(levels)]
    # Cousineau-Morey within-subject normalisation: remove each participant's overall level
    p[y] = p[y] - p.groupby("subject")[y].transform("mean") + p[y].mean()
    k = 2 * len(levels); corr = np.sqrt(k / (k - 1))
    xs = np.arange(len(levels))
    for cond in ("OFF", "HIGH"):
        st = [ci(p[(p[x] == lv) & (p.condition == cond)][y]) for lv in levels]
        m = np.array([s[0] for s in st]); h = np.array([s[2] - s[0] for s in st]) * corr
        lo, hi = m - h, m + h
        ax.plot(xs, m, "-o", color=COL[cond], ms=7, mec="white", mew=1.5, label=cond, zorder=3)
        if band: ax.fill_between(xs, lo, hi, color=COL[cond], alpha=.15, lw=0)
    ax.set_xticks(xs); ax.set_xticklabels(labels or levels)

def label_ends(ax, df_last):
    for cond, yv in df_last.items():
        ax.annotate(cond, (1.0, yv), xycoords=("axes fraction", "data"), xytext=(6, 0), textcoords="offset points",
                    color=COL[cond], weight="bold", va="center")

pm = t.pivot_table(index="subject", columns="condition", values="error_score_mm", aggfunc="mean")

# ------------------------------------------------------------- L1  learning across the session (6 blocks, each has OFF + HIGH)
t["block"] = t["round"].astype(str) + "-" + t["size"]
blocks = ["1-Big", "1-Medium", "1-Small", "2-Big", "2-Medium", "2-Small"]
fig, ax = plt.subplots(figsize=(8.5, 4.6))
line_by(ax, t, "block", blocks, labels=["Big", "Medium", "Small", "Big", "Medium", "Small"])
ax.axvline(2.5, color=MUTED, ls="--", lw=1)
yl = ax.get_ylim(); ax.set_ylim(yl[0], yl[1] + .03)
ax.text(1, yl[1] + .02, "Round 1", ha="center", va="top", color=INK2, weight="bold")
ax.text(4, yl[1] + .02, "Round 2", ha="center", va="top", color=INK2, weight="bold")
ax.set_xlabel("Block in session order"); ax.set_ylabel("Error score (mm)")
ax.set_title("Error across the session"); ax.legend(loc="lower left", ncol=2)
save(fig, "L1_learning_curve")

# ------------------------------------------------------------- L2  spiral size
fig, ax = plt.subplots(figsize=(6.5, 4.6))
line_by(ax, t, "size", ["Big", "Medium", "Small"])
ax.set_xlabel("Spiral size"); ax.set_ylabel("Error score (mm)"); ax.set_title("Error by spiral size")
ax.legend(loc="upper right"); ax.set_xlim(-.3, 2.3)
save(fig, "L2_error_by_size")

# ------------------------------------------------------------- L3  zones along the spiral
z = t.melt(id_vars=["subject", "condition"], value_vars=["zone1_error_mm", "zone2_error_mm", "zone3_error_mm"],
           var_name="zone", value_name="err")
fig, ax = plt.subplots(figsize=(6.5, 4.6))
line_by(ax, z, "zone", ["zone1_error_mm", "zone2_error_mm", "zone3_error_mm"], y="err",
        labels=["Zone 1\n(inner turn)", "Zone 2\n(middle turn)", "Zone 3\n(outer turn)"])
ax.set_ylabel("Zone error (mm)"); ax.set_title("Error in each turn of the spiral"); ax.legend(loc="upper right")
ax.set_xlim(-.3, 2.3)
save(fig, "L3_error_by_zone")

# ------------------------------------------------------------- L4  round x condition
fig, ax = plt.subplots(figsize=(5.5, 4.6))
line_by(ax, t, "round", [1, 2], labels=["Round 1", "Round 2"])
ax.set_ylabel("Error score (mm)"); ax.set_title("Error by round"); ax.legend(loc="lower left"); ax.set_xlim(-.3, 1.3)
save(fig, "L4_error_by_round")

# ------------------------------------------------------------- L5  four metrics small multiples
mets = [("error_score_mm", "Error score (mm)"), ("completion_time_s", "Completion time (s)"),
        ("speed_mm_s", "Speed (mm/s)"), ("pct_off_path", "Time off path (%)"),
        ("path_efficiency", "Path efficiency"), ("turn_skips", "Turn skips per trace")]
fig, axs = plt.subplots(2, 3, figsize=(13, 7.5))
for ax, (v, lab) in zip(axs.flat, mets):
    line_by(ax, t, "size", ["Big", "Medium", "Small"], y=v)
    ax.set_title(lab, fontsize=12); ax.set_xlim(-.3, 2.3)
axs[0, 0].legend(loc="best")
fig.suptitle("Every outcome by spiral size and viscosity (mean ± 95% CI)", x=.01, ha="left", fontsize=14, weight="bold")
fig.tight_layout()
save(fig, "L5_all_metrics_by_size")

# ------------------------------------------------------------- S1  OFF vs HIGH per participant
fig, ax = plt.subplots(figsize=(5.8, 5.6))
lim = [0.1, 1.15]
ax.plot(lim, lim, color=MUTED, ls="--", lw=1.2)
ax.fill_between(lim, [lim[0]] * 2, lim, color=HIGH, alpha=.06, lw=0)
better = pm.HIGH < pm.OFF
ax.scatter(pm.OFF[better], pm.HIGH[better], s=60, color=HIGH, edgecolor="white", lw=1.5, zorder=3, label=f"Better on HIGH ({better.sum()})")
ax.scatter(pm.OFF[~better], pm.HIGH[~better], s=60, color=MUTED, edgecolor="white", lw=1.5, zorder=3, label=f"Worse on HIGH ({(~better).sum()})")
ax.text(.95, .2, "HIGH lower", color=INK2, rotation=45, ha="center", fontsize=10)
ax.set_xlim(lim); ax.set_ylim(lim); ax.set_aspect("equal")
ax.set_xlabel("Mean error, OFF (mm)"); ax.set_ylabel("Mean error, HIGH (mm)")
ax.set_title("OFF vs HIGH, one dot per participant"); ax.legend(loc="upper left")
save(fig, "S1_off_vs_high")

# ------------------------------------------------------------- S2  speed-accuracy
fig, ax = plt.subplots(figsize=(7, 4.8))
for cond in ("OFF", "HIGH"):
    s = t[t.condition == cond]
    sl, ic, r, pval, _ = stats.linregress(s.speed_mm_s, s.error_score_mm)
    ax.scatter(s.speed_mm_s, s.error_score_mm, s=22, color=COL[cond], alpha=.55, lw=0, label=f"{cond}  (r = {r:.2f})")
    xs = np.linspace(s.speed_mm_s.min(), s.speed_mm_s.quantile(.98), 50)
    ax.plot(xs, ic + sl * xs, color=COL[cond], lw=2.6)
ax.set_xlabel("Tracing speed (mm/s)"); ax.set_ylabel("Error score (mm)"); ax.set_ylim(0, 1.3)
ax.set_title("Faster tracing, larger error"); ax.legend(loc="upper left")
save(fig, "S2_speed_vs_error")

# ------------------------------------------------------------- S3  who benefits most
ben = (pm.OFF - pm.HIGH)
fig, ax = plt.subplots(figsize=(6.5, 4.8))
ax.axhline(0, color=MUTED, lw=1)
ax.scatter(pm.OFF, ben, s=60, color=HIGH, edgecolor="white", lw=1.5, zorder=3)
sl, ic, r, pval, _ = stats.linregress(pm.OFF, ben)
xs = np.linspace(pm.OFF.min(), pm.OFF.max(), 50); ax.plot(xs, ic + sl * xs, color=INK, lw=2)
ax.text(.98, .04, f"r = {r:.2f}, p = {pval:.3f}", transform=ax.transAxes, ha="right", color=INK2)
ax.set_xlabel("Baseline error on OFF (mm)"); ax.set_ylabel("Benefit of HIGH (OFF − HIGH, mm)")
ax.set_title("Does viscosity help weaker tracers more?")
save(fig, "S3_benefit_vs_baseline")

# ------------------------------------------------------------- S4  error vs time-off-path
fig, ax = plt.subplots(figsize=(7, 4.8))
for cond in ("OFF", "HIGH"):
    s = t[t.condition == cond]
    sl, ic, r, pval, _ = stats.linregress(s.pct_off_path, s.error_score_mm)
    ax.scatter(s.pct_off_path, s.error_score_mm, s=22, color=COL[cond], alpha=.55, lw=0, label=f"{cond}  (r = {r:.2f})")
    xs = np.linspace(0, s.pct_off_path.quantile(.98), 50); ax.plot(xs, ic + sl * xs, color=COL[cond], lw=2.6)
ax.set_xlabel("Time outside the lane (%)"); ax.set_ylabel("Error score (mm)"); ax.set_ylim(0, 1.3)
ax.set_title("Time outside the lane tracks error"); ax.legend(loc="upper left")
save(fig, "S4_offpath_vs_error")

# ------------------------------------------------------------- B1  percent change in every metric
rows = [("error_score_mm", "Error score"), ("rmse_mm", "RMS error"), ("max_err_mm", "Max error"),
        ("pct_off_path", "Time off path"), ("turn_skips", "Turn skips"), ("speed_mm_s", "Speed"),
        ("completion_time_s", "Completion time"), ("path_efficiency", "Path efficiency")]
res = []
for v, lab in rows:
    q = t.pivot_table(index="subject", columns="condition", values=v, aggfunc="mean")
    pc = 100 * (q.HIGH - q.OFF) / q.OFF.mean()
    m, lo, hi = ci(pc); pval = stats.wilcoxon(q.HIGH, q.OFF).pvalue
    res.append((lab, m, lo, hi, pval))
res = pd.DataFrame(res, columns=["metric", "m", "lo", "hi", "p"]).sort_values("m")
fig, ax = plt.subplots(figsize=(7.5, 4.8))
y = np.arange(len(res))
cols = [HIGH if v < 0 else MUTED for v in res.m]
ax.barh(y, res.m, color=cols, height=.6, alpha=.9)
ax.errorbar(res.m, y, xerr=[res.m - res.lo, res.hi - res.m], fmt="none", color=INK, lw=1.4, capsize=3)
ax.axvline(0, color=INK, lw=1)
for yi, (m, hi, lo, pv) in enumerate(zip(res.m, res.hi, res.lo, res.p)):
    star = "***" if pv < .001 else "**" if pv < .01 else "*" if pv < .05 else "ns"
    ax.text((hi if m >= 0 else lo) + (1.5 if m >= 0 else -1.5), yi, f"{m:+.0f}% {star}", va="center",
            ha="left" if m >= 0 else "right", fontsize=10, color=INK)
ax.set_yticks(y); ax.set_yticklabels(res.metric); ax.grid(axis="y", visible=False)
ax.set_xlabel("Change on HIGH vs OFF (% of OFF mean, 95% CI)")
lo_, hi_ = res.lo.min(), res.hi.max(); ax.set_xlim(lo_ - 14, hi_ + 14)
ax.set_title("What changes with HIGH viscosity")
ax.text(0, -.17, "Wilcoxon signed-rank on participant means: *** p<.001, ** p<.01, * p<.05, ns not significant", transform=ax.transAxes, fontsize=8.5, color=INK2)
save(fig, "B1_percent_change_all_metrics")

# ------------------------------------------------------------- B2  correlation heatmap (feature view for ML)
feat = [("error_score_mm", "Error"), ("rmse_mm", "RMS error"), ("max_err_mm", "Max error"),
        ("zone1_error_mm", "Zone 1"), ("zone2_error_mm", "Zone 2"), ("zone3_error_mm", "Zone 3"),
        ("completion_time_s", "Time"), ("speed_mm_s", "Speed"), ("pct_off_path", "% off path"),
        ("off_path_events", "Off-path events"), ("path_efficiency", "Path eff."), ("turn_skips", "Turn skips"),
        ("reversals", "Reversals")]
C = t[[f for f, _ in feat]].corr(method="spearman").values
fig, ax = plt.subplots(figsize=(8.2, 7))
im = ax.imshow(C, cmap="RdBu_r", vmin=-1, vmax=1)
ax.set_xticks(range(len(feat))); ax.set_yticks(range(len(feat)))
ax.set_xticklabels([l for _, l in feat], rotation=45, ha="right"); ax.set_yticklabels([l for _, l in feat])
ax.grid(False)
for i in range(len(feat)):
    for j in range(len(feat)):
        ax.text(j, i, f"{C[i, j]:.1f}", ha="center", va="center", fontsize=8, color="white" if abs(C[i, j]) > .6 else INK)
cb = fig.colorbar(im, ax=ax, fraction=.046, pad=.03); cb.set_label("Spearman correlation")
ax.set_title("How the trace metrics relate to each other")
save(fig, "B2_metric_correlations")

# ------------------------------------------------------------- B3  violin + points
fig, ax = plt.subplots(figsize=(5.5, 4.8))
rng = np.random.default_rng(3)
for k, cond in enumerate(("OFF", "HIGH")):
    v = t[t.condition == cond].error_score_mm.values
    vp = ax.violinplot(v, positions=[k], widths=.75, showextrema=False)
    for b in vp["bodies"]: b.set_facecolor(COL[cond]); b.set_alpha(.25); b.set_edgecolor(COL[cond])
    ax.scatter(k + rng.uniform(-.12, .12, len(v)), v, s=10, color=COL[cond], alpha=.5, lw=0)
    q1, med, q3 = np.percentile(v, [25, 50, 75])
    ax.plot([k, k], [q1, q3], color=INK, lw=4, solid_capstyle="round"); ax.scatter(k, med, color="white", edgecolor=INK, s=40, zorder=4, lw=1.5)
ax.set_xticks([0, 1]); ax.set_xticklabels(["OFF", "HIGH"]); ax.set_ylabel("Error score (mm)")
ax.set_title("All 275 traces"); ax.grid(axis="x", visible=False)
save(fig, "B3_violin_error")
print("saved", out)
