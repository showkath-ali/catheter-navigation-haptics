"""Step 3 - Simulation-based power analysis for the spiral-tracing study.
Usage: python step3_power.py trials_clean.csv outdir
Requires: numpy, pandas, scipy, statsmodels, matplotlib

Idea: the Step 2 mixed model describes how error is generated (fixed effects,
participant baseline SD, participant viscosity-effect SD, trace noise SD).
We simulate thousands of new experiments with the same 12-trace design and a
chosen number of participants, analyse each one, and count how often the
effect is detected (p < .05). That proportion is the power.

Fast analysis: because every participant does every cell, each effect can be
tested exactly with a one-sample t-test on per-participant contrasts (equivalent
to the mixed model with a random slope for that effect). This is checked against
full mixed-model fits (section 7).
"""
import sys, os, warnings, time
import numpy as np, pandas as pd
from scipy import stats
import statsmodels.formula.api as smf
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
warnings.filterwarnings("ignore")

src, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
R = []
def say(s=""): print(s); R.append(s)
pct = lambda b: 100 * (np.exp(b) - 1)
logf = lambda p: np.log(1 + p / 100)
rng = np.random.default_rng(2026)
NSIM = 2000
NS = np.array([8, 10, 12, 15, 18, 20, 23, 26, 30, 35, 40, 50, 60, 80, 100])

# ------------------------------------------------------------------ 1. generating model from the real data
d = pd.read_csv(src)
d["size"] = pd.Categorical(d["size"], ["Big", "Medium", "Small"])
d["out"] = (d.direction == "outward").astype(int); d["r2"] = (d["round"] == 2).astype(int)
gen = smf.mixedlm("log_error ~ visc * C(size) + visc * r2 + out", d, groups=d["subject"], re_formula="~visc").fit(reml=True, method="lbfgs")
fe = gen.fe_params
P = dict(b0=fe["Intercept"], visc=fe["visc"], med=fe["C(size)[T.Medium]"], small=fe["C(size)[T.Small]"],
         out=fe["out"], r2=fe["r2"], vxr2=fe["visc:r2"], vxmed=fe["visc:C(size)[T.Medium]"], vxsmall=fe["visc:C(size)[T.Small]"],
         sd0=np.sqrt(gen.cov_re.iloc[0, 0]), sd1=np.sqrt(gen.cov_re.iloc[1, 1]), sde=np.sqrt(gen.scale))
# average viscosity effect over the design (sizes, rounds), as reported in Step 2
P["visc_avg"] = P["visc"] + P["vxr2"] / 2 + (P["vxmed"] + P["vxsmall"]) / 3
say("1. GENERATING MODEL (fitted to the 23 participants, log error)")
say(f"   viscosity (average) {pct(P['visc_avg']):+.1f}% | viscosity x round: extra {pct(P['vxr2']):+.1f}% in Round 2 | "
    f"small vs big {pct(P['small'] + P['vxsmall']/2):+.1f}% | outward vs inward {pct(P['out']):+.1f}%")
say(f"   SD participant baseline {P['sd0']:.3f}, SD of viscosity effect between people {P['sd1']:.3f}, trace noise SD {P['sde']:.3f}")

# ------------------------------------------------------------------ 2. simulator (vectorised)
def design(k=1):
    """One participant's traces: 2 rounds x 3 sizes x 2 viscosity, k repeats per cell."""
    rows = [(r, s, v) for r in (1, 2) for s in (0, 1, 2) for v in (0, 1) for _ in range(k)]
    return np.array(rows)

def simulate(N, nsim, k=1, p=P, scale=None):
    """Return y of shape (nsim, N, T) and the design."""
    D = design(k); T = len(D)
    r2 = (D[:, 0] == 2).astype(float); s = D[:, 1]; v = D[:, 2].astype(float)
    med = (s == 1).astype(float); sm = (s == 2).astype(float)
    # direction: within each (round, size) block one trace inward, one outward, random which viscosity
    coin = rng.integers(0, 2, size=(nsim, N, T // (2 * k), 1))
    outd = np.repeat(np.concatenate([coin, 1 - coin], axis=3), k, axis=3).reshape(nsim, N, T)
    pv = dict(p)
    if scale: pv.update(scale)
    fixed = (pv["b0"] + pv["visc"] * v + pv["med"] * med + pv["small"] * sm + pv["r2"] * r2
             + pv["vxr2"] * v * r2 + pv["vxmed"] * v * med + pv["vxsmall"] * v * sm)
    u0 = rng.normal(0, pv["sd0"], (nsim, N, 1)); u1 = rng.normal(0, pv["sd1"], (nsim, N, 1))
    e = rng.normal(0, pv["sde"], (nsim, N, T))
    y = fixed + pv["out"] * outd + u0 + u1 * v + e
    return y, D, outd

def contrasts(y, D, outd):
    r2 = D[:, 0] == 2; s = D[:, 1]; v = D[:, 2] == 1
    m = lambda mask: y[..., mask].mean(-1)
    c = {}
    c["visc"] = m(v) - m(~v)
    c["vxr2"] = (m(v & r2) - m(~v & r2)) - (m(v & ~r2) - m(~v & ~r2))
    c["small"] = m(s == 2) - m(s == 0)
    c["vxsize"] = (m(v & (s == 1)) - m(~v & (s == 1))) - (m(v & (s == 0)) - m(~v & (s == 0)))   # medium vs big benefit
    o = outd.astype(bool)
    c["out"] = (y * o).sum(-1) / o.sum(-1) - (y * ~o).sum(-1) / (~o).sum(-1)
    return c

def ttest(x):           # x: (nsim, N) per-participant contrasts -> p, mean, se
    n = x.shape[1]; mu = x.mean(1); se = x.std(1, ddof=1) / np.sqrt(n)
    return 2 * stats.t.sf(np.abs(mu / se), n - 1), mu, se

EFF = {"visc": "Viscosity (main effect)", "vxr2": "Viscosity x round", "small": "Small vs big spiral",
       "out": "Outward vs inward", "vxsize": "Viscosity x size (medium vs big)"}

# ------------------------------------------------------------------ 3. power curves for each effect
say(f"\n2. POWER vs NUMBER OF PARTICIPANTS ({NSIM} simulated studies per point, alpha = .05)")
t0 = time.time(); POW = []; SIM23 = None
for N in NS:
    y, D, o = simulate(N, NSIM); c = contrasts(y, D, o)
    for k_ in EFF:
        p, mu, se = ttest(c[k_]); POW.append(dict(N=N, effect=k_, power=(p < .05).mean(), ci_halfwidth=1.96 * se.mean()))
    if N == 23: SIM23 = {k_: ttest(c[k_]) for k_ in EFF}
POW = pd.DataFrame(POW)
tab = POW.pivot(index="N", columns="effect", values="power")[list(EFF)]
say(tab.rename(columns=EFF).round(2).to_string())
say(f"   ({time.time() - t0:.0f} s)")

def n_for(effect, target, df=POW):
    s = df[df.effect == effect].sort_values("N")
    hit = s[s.power >= target]
    if hit.empty: return np.nan
    i = hit.index[0]; j = s.index.get_loc(i)
    if j == 0: return s.N.iloc[0]
    n0, n1 = s.N.iloc[j - 1], s.N.iloc[j]; p0, p1 = s.power.iloc[j - 1], s.power.iloc[j]
    return n0 + (target - p0) * (n1 - n0) / (p1 - p0)

say("\n   Participants needed:")
NEED = []
for k_, lab in EFF.items():
    n80, n90 = n_for(k_, .8), n_for(k_, .9); pw23 = tab.loc[23, k_]
    NEED.append(dict(effect=lab, key=k_, power_at_23=pw23, N_80=n80, N_90=n90))
    f = lambda x: f"{x:5.0f}" if np.isfinite(x) else " >100"
    say(f"   {lab:<34} power at N=23: {pw23:4.0%}   N for 80%: {f(n80)}   N for 90%: {f(n90)}")
NEED = pd.DataFrame(NEED)

# extend the slow ones beyond 100 analytically from the simulated SD of the contrast
say("\n   For effects that need more than 100 people (noncentral-t, using simulated contrast SD):")
EXT = {}
for k_ in EFF:
    y, D, o = simulate(200, 400); c = contrasts(y, D, o)[k_]
    dz = abs(c.mean()) / c.std(1, ddof=1).mean()
    ns = np.arange(5, 2001)
    pw = 1 - stats.nct.cdf(stats.t.ppf(.975, ns - 1), ns - 1, dz * np.sqrt(ns)) + stats.nct.cdf(-stats.t.ppf(.975, ns - 1), ns - 1, dz * np.sqrt(ns))
    EXT[k_] = dict(dz=dz, N80=ns[np.argmax(pw >= .8)] if (pw >= .8).any() else np.nan, N90=ns[np.argmax(pw >= .9)] if (pw >= .9).any() else np.nan)
    say(f"   {EFF[k_]:<34} standardized effect dz = {dz:.2f}  ->  N80 = {EXT[k_]['N80']}, N90 = {EXT[k_]['N90']}")
NEED["dz"] = [EXT[k]["dz"] for k in NEED.key]
NEED["N_80"] = [EXT[k]["N80"] for k in NEED.key]; NEED["N_90"] = [EXT[k]["N90"] for k in NEED.key]
NEED.round(3).to_csv(f"{out}/participants_needed.csv", index=False)

# ------------------------------------------------------------------ 4. sensitivity: power for a range of true viscosity effects
say("\n3. SENSITIVITY: power for different TRUE viscosity effects")
SIZES = [-5, -8.8, -10, -15, -20]
SENS = []
for es in SIZES:
    target = logf(es)
    shift = target - P["visc_avg"]
    for N in NS:
        y, D, o = simulate(N, 1000, scale={"visc": P["visc"] + shift}); p, _, _ = ttest(contrasts(y, D, o)["visc"])
        SENS.append(dict(effect_pct=es, N=N, power=(p < .05).mean()))
SENS = pd.DataFrame(SENS)
say(SENS.pivot(index="N", columns="effect_pct", values="power").round(2).to_string())

# minimum detectable effect (80%) vs N, for main effect and for the round interaction
say("\n4. MINIMUM DETECTABLE EFFECT (80% power) vs N")
sd_visc = SIM23 and np.nan
MDE = []
for N in NS:
    for k_ in ("visc", "vxr2"):
        y, D, o = simulate(N, 600); c = contrasts(y, D, o)[k_]
        sd = c.std(1, ddof=1).mean()
        dz_mde = TTP = None
        from statsmodels.stats.power import TTestPower
        dz_mde = TTestPower().solve_power(nobs=N, alpha=.05, power=.8)
        MDE.append(dict(N=N, effect=k_, mde_pct=abs(pct(-dz_mde * sd)), sd=sd))
MDE = pd.DataFrame(MDE)
for k_ in ("visc", "vxr2"):
    s = MDE[MDE.effect == k_].set_index("N").mde_pct
    say(f"   {EFF[k_]:<26} " + "  ".join(f"N={n}: {s[n]:.1f}%" for n in (12, 23, 40, 60)))

# ------------------------------------------------------------------ 5. precision of the main effect
say("\n5. PRECISION: expected 95% CI of the viscosity effect")
prec = POW[POW.effect == "visc"][["N", "ci_halfwidth"]].copy()
prec["lo"] = pct(P["visc_avg"] - prec.ci_halfwidth); prec["hi"] = pct(P["visc_avg"] + prec.ci_halfwidth)
for n in (12, 23, 40, 60):
    r_ = prec[prec.N == n].iloc[0]; say(f"   N = {n:>3}: {pct(P['visc_avg']):+.1f}% [{r_.lo:+.1f}, {r_.hi:+.1f}]  (width {r_.hi - r_.lo:.1f} points)")

# ------------------------------------------------------------------ 6. design trade-off: more people or more traces?
say("\n6. MORE PEOPLE OR MORE TRACES PER PERSON?  (power for viscosity x round)")
TR = []
for k in (1, 2, 3):
    for N in NS:
        y, D, o = simulate(N, 1000, k=k); p, _, _ = ttest(contrasts(y, D, o)["vxr2"])
        TR.append(dict(k=k, traces=12 * k, N=N, power=(p < .05).mean()))
TR = pd.DataFrame(TR)
for k in (1, 2, 3):
    s = TR[TR.k == k]; n80 = n_for("x", .8, s.assign(effect="x"))
    say(f"   {12*k:>2} traces per person: N for 80% = {n80:.0f}" if np.isfinite(n80) else f"   {12*k} traces: N80 > 100")

# ------------------------------------------------------------------ 7. validation: fast test vs full mixed model
say("\n7. VALIDATION: fast contrast test vs full mixed-model fit (N = 23, 200 simulated studies)")
VAL = []
y, D, o = simulate(23, 200)
for i in range(200):
    T = len(D)
    df = pd.DataFrame(dict(subject=np.repeat(np.arange(23), T), y=y[i].ravel(), visc=np.tile(D[:, 2], 23),
                           r2=np.tile((D[:, 0] == 2).astype(float) - .5, 23), size=np.tile(D[:, 1], 23), out=o[i].ravel()))
    try:
        m = smf.mixedlm("y ~ visc * r2 + C(size) + out", df, groups=df["subject"], re_formula="~visc").fit(reml=True, method="lbfgs")
        p_lmm_v, p_lmm_i = m.pvalues["visc"], m.pvalues["visc:r2"]
    except Exception:
        continue
    cc = contrasts(y[i:i + 1], D, o[i:i + 1])
    VAL.append(dict(p_fast_visc=ttest(cc["visc"])[0][0], p_lmm_visc=p_lmm_v, p_fast_int=ttest(cc["vxr2"])[0][0], p_lmm_int=p_lmm_i))
VAL = pd.DataFrame(VAL)
say(f"   power viscosity:  fast {np.mean(VAL.p_fast_visc < .05):.0%}  vs mixed model {np.mean(VAL.p_lmm_visc < .05):.0%}")
say(f"   power interaction: fast {np.mean(VAL.p_fast_int < .05):.0%}  vs mixed model {np.mean(VAL.p_lmm_int < .05):.0%}")
say(f"   agreement on significant / not (interaction): {np.mean((VAL.p_fast_int < .05) == (VAL.p_lmm_int < .05)):.0%}")


# participant resampling from the real data (no model assumptions)
say("\n   Resampling check: draw N real participants with replacement, test, repeat 2000x")
sub = d.groupby(["subject", "visc", "r2"]).log_error.mean().unstack(["visc", "r2"])
real = {"visc": ((sub[(1, 0)] + sub[(1, 1)]) - (sub[(0, 0)] + sub[(0, 1)])).values / 2,
        "vxr2": ((sub[(1, 1)] - sub[(0, 1)]) - (sub[(1, 0)] - sub[(0, 0)])).values}
BOOT = []
for N in NS:
    for k_, x in real.items():
        smp = x[rng.integers(0, len(x), (2000, N))]
        p, _, _ = ttest(smp); BOOT.append(dict(N=N, effect=k_, power=(p < .05).mean()))
BOOT = pd.DataFrame(BOOT)
for k_ in real:
    say(f"   {EFF[k_]:<26} resampling N for 80% = {n_for(k_, .8, BOOT):.0f}  (model-based {n_for(k_, .8):.0f})")

# ------------------------------------------------------------------ 8. exaggeration at small N (type M error)
say("\n8. SMALL STUDIES EXAGGERATE: average estimate among SIGNIFICANT results")
TM = []
for N in (8, 12, 23, 40):
    y, D, o = simulate(N, 3000); p, mu, se = ttest(contrasts(y, D, o)["vxr2"])
    TM.append(dict(N=N, mu=mu, p=p))
    sig = p < .05
    say(f"   viscosity x round, N = {N:>2}: power {sig.mean():.0%}, true {pct(P['vxr2']):+.1f}%, "
        f"mean significant estimate {pct(mu[sig]).mean():+.1f}% (exaggeration x{np.mean(mu[sig]) / P['vxr2']:.1f})")

POW.to_csv(f"{out}/power_by_N.csv", index=False); SENS.to_csv(f"{out}/power_sensitivity.csv", index=False)
MDE.to_csv(f"{out}/mde_by_N.csv", index=False); TR.to_csv(f"{out}/traces_tradeoff.csv", index=False)
VAL.to_csv(f"{out}/validation_lmm.csv", index=False); BOOT.to_csv(f"{out}/power_resampling.csv", index=False)

# ================================================================== FIGURES
OFF, HIGH = "#2a78d6", "#eb6834"
CAT = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300"]
INK, INK2, MUTED, GRID = "#1a1a1a", "#555555", "#9a9a9a", "#e6e6e6"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "axes.titlesize": 13, "axes.titleweight": "bold",
    "axes.titlelocation": "left", "axes.titlepad": 12, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.edgecolor": "#bbbbbb", "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
    "grid.color": GRID, "axes.axisbelow": True, "legend.frameon": False, "lines.linewidth": 2.4,
    "figure.facecolor": "white", "savefig.facecolor": "white", "savefig.bbox": "tight", "savefig.pad_inches": .15})
def save(fig, n): fig.savefig(f"{out}/{n}.png", dpi=300); fig.savefig(f"{out}/{n}.pdf"); plt.close(fig)
def ref_lines(ax, show23=True):
    ax.axhline(.8, color=INK2, ls="--", lw=1); ax.text(ax.get_xlim()[1], .8, " 80%", va="center", color=INK2, fontsize=9.5)
    if show23: ax.axvline(23, color=MUTED, ls=":", lw=1.4); ax.text(23, 1.03, "your study\nN = 23", ha="center", va="bottom", fontsize=9, color=INK2)
    ax.set_ylim(0, 1.0); ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0%}"))

# P1 power curves per effect
fig, ax = plt.subplots(figsize=(9, 5.2))
order_eff = ["visc", "small", "vxr2", "out", "vxsize"]
for c, k_ in zip(CAT, order_eff):
    s = POW[POW.effect == k_]
    ax.plot(s.N, s.power, "-o", color=c, ms=5, mec="white", mew=1, label=EFF[k_])
ax.set_xlim(5, 102); ref_lines(ax)
ax.set_xlabel("Number of participants"); ax.set_ylabel("Power (chance of p < .05)")
ax.set_title("Power for each effect as the study grows", pad=34)
ax.legend(loc="center right", bbox_to_anchor=(1, .38), fontsize=10)
save(fig, "P1_power_curves_by_effect")

# P2 sensitivity
fig, ax = plt.subplots(figsize=(9, 5.2))
blues = ["#cde2fb", "#86b6ef", "#3987e5", "#1c5cab", "#0d366b"]
pal = {-5: "#86b6ef", -10: "#3987e5", -15: "#1c5cab", -20: "#0d366b", -8.8: HIGH}
for es in SIZES:
    c = pal[es]
    s = SENS[SENS.effect_pct == es]
    lw = 3.4 if es == -8.8 else 2.2
    ax.plot(s.N, s.power, "-", color=c if es != -8.8 else HIGH, lw=lw,
            label=f"{es:+.1f}% (speed-adjusted estimate)" if es == -8.8 else f"{es:+.0f}%")
ax.set_xlim(5, 102); ref_lines(ax)
ax.set_xlabel("Number of participants"); ax.set_ylabel("Power for the viscosity effect")
ax.set_title("If the true viscosity effect were smaller, how many people would we need?", pad=34)
ax.legend(title="True effect on error", loc="lower right", fontsize=10, title_fontsize=10)
save(fig, "P2_power_sensitivity_effect_size")

# P3 MDE vs N
fig, ax = plt.subplots(figsize=(8.5, 5))
for c, k_ in ((OFF, "visc"), (HIGH, "vxr2")):
    s = MDE[MDE.effect == k_]; ax.plot(s.N, s.mde_pct, "-o", color=c, ms=5, mec="white", label=EFF[k_])
ax.axhline(abs(pct(P["visc_avg"])), color=OFF, ls="--", lw=1)
ax.text(100, abs(pct(P["visc_avg"])), f"observed viscosity effect {abs(pct(P['visc_avg'])):.0f}%", ha="right", va="bottom", fontsize=9, color=INK2)
ax.axhline(abs(pct(P["vxr2"])), color=HIGH, ls="--", lw=1)
ax.text(100, abs(pct(P["vxr2"])), f"observed round difference {abs(pct(P['vxr2'])):.0f}%", ha="right", va="bottom", fontsize=9, color=INK2)
ax.axvline(23, color=MUTED, ls=":", lw=1.4)
ax.set_xlim(5, 102); ax.set_ylim(0, None)
ax.set_xlabel("Number of participants"); ax.set_ylabel("Smallest effect detectable with 80% power (%)")
ax.set_title("Smallest detectable effect shrinks with more participants"); ax.legend(loc="upper right")
save(fig, "P3_minimum_detectable_effect")

# P4 participants needed (dot plot, log axis)
fig, ax = plt.subplots(figsize=(8.5, 4.2))
nd = NEED.sort_values("N_80")
y = np.arange(len(nd))[::-1]
for yi, (_, r) in zip(y, nd.iterrows()):
    ax.plot([r.N_80, r.N_90], [yi, yi], color=MUTED, lw=2)
    ax.scatter(r.N_80, yi, s=70, color=OFF, zorder=3, edgecolor="white", lw=1.5)
    ax.scatter(r.N_90, yi, s=70, color=HIGH, zorder=3, edgecolor="white", lw=1.5)
    ax.text(r.N_90 * 1.12, yi, f"{r.N_80:.0f} / {r.N_90:.0f}", va="center", fontsize=10, color=INK)
ax.axvline(23, color=INK2, ls=":", lw=1.4); ax.text(23 * 1.04, len(nd) - 1.5, "your N = 23", fontsize=9, color=INK2, va="center")
ax.set_xscale("log"); ax.set_xticks([5, 10, 20, 50, 100, 200, 500, 1000, 2000]); ax.set_xticklabels([5, 10, 20, 50, 100, 200, 500, "1k", "2k"])
ax.set_xlim(4, 3500); ax.minorticks_off()
ax.set_yticks(y); ax.set_yticklabels(nd.effect); ax.grid(axis="y", visible=False)
ax.scatter([], [], color=OFF, label="80% power"); ax.scatter([], [], color=HIGH, label="90% power")
ax.legend(loc="lower right"); ax.set_xlabel("Participants needed (log scale)")
ax.set_title("Participants needed to detect each effect")
save(fig, "P4_participants_needed")

# P5 precision
fig, ax = plt.subplots(figsize=(8.5, 4.8))
ax.fill_between(prec.N, prec.lo, prec.hi, color=HIGH, alpha=.18, lw=0, label="expected 95% CI")
ax.plot(prec.N, [pct(P["visc_avg"])] * len(prec), color=HIGH, lw=2.4, label="true effect")
ax.axhline(0, color=INK, lw=1); ax.axvline(23, color=MUTED, ls=":", lw=1.4)
for n in (12, 23, 60):
    r_ = prec[prec.N == n].iloc[0]
    ax.annotate(f"N={n}: ±{(r_.hi - r_.lo)/2:.1f}", (n, r_.hi), xytext=(4, 6), textcoords="offset points", fontsize=9, color=INK2)
ax.set_xlim(5, 102); ax.set_xlabel("Number of participants"); ax.set_ylabel("Viscosity effect on error (%)")
ax.set_title("How precisely the viscosity effect is pinned down"); ax.legend(loc="lower right")
save(fig, "P5_precision_vs_N")

# P6 trade-off
fig, ax = plt.subplots(figsize=(9, 5.2))
for c, k in zip((OFF, HIGH, "#1baf7a"), (1, 2, 3)):
    s = TR[TR.k == k]; ax.plot(s.N, s.power, "-o", color=c, ms=5, mec="white", label=f"{12*k} traces per person" + ("  (current design)" if k == 1 else f"  (each trace done {k}x)"))
ax.set_xlim(5, 102); ref_lines(ax)
ax.set_xlabel("Number of participants"); ax.set_ylabel("Power for viscosity x round")
ax.set_title("More traces per person can replace extra participants", pad=34); ax.legend(loc="lower right")
save(fig, "P6_people_vs_traces")

# S1 validation scatter
fig, ax = plt.subplots(1, 2, figsize=(11, 4.8))
for a, (f_, l_, lab) in zip(ax, (("p_fast_visc", "p_lmm_visc", "Viscosity"), ("p_fast_int", "p_lmm_int", "Viscosity x round"))):
    x = np.clip(VAL[f_], 1e-12, 1); yv = np.clip(VAL[l_], 1e-12, 1)
    a.scatter(x, yv, s=18, color=OFF, alpha=.6, lw=0)
    a.plot([1e-12, 1], [1e-12, 1], color=MUTED, ls="--", lw=1)
    a.axvline(.05, color=HIGH, lw=1); a.axhline(.05, color=HIGH, lw=1)
    a.set_xscale("log"); a.set_yscale("log"); a.set_xlabel("p, fast contrast test"); a.set_ylabel("p, full mixed model")
    a.set_title(lab, fontsize=12); a.minorticks_off()
fig.suptitle("Check: the fast test gives the same answers as the full mixed model (200 simulated studies, N = 23)",
             x=.01, ha="left", fontsize=13, weight="bold"); fig.tight_layout()
save(fig, "S1_validation_fast_vs_lmm")

# S2 exaggeration scatter
fig, ax = plt.subplots(figsize=(9, 5.2))
for tm in TM:
    c = OFF
    sig = tm["p"] < .05
    xs = np.full(len(tm["mu"]), tm["N"], float) + rng.uniform(-1.2, 1.2, len(tm["mu"]))
    ax.scatter(xs[~sig], pct(tm["mu"][~sig]), s=4, color=GRID, lw=0)
    ax.scatter(xs[sig], pct(tm["mu"][sig]), s=4, color=c, lw=0, alpha=.7)
    ax.scatter(tm["N"], pct(tm["mu"][sig]).mean(), s=120, marker="D", color=HIGH, edgecolor="white", lw=1.5, zorder=4)
ax.axhline(pct(P["vxr2"]), color=INK, lw=1.4); ax.axhline(0, color=INK2, lw=.8)
ax.text(42, pct(P["vxr2"]), f" true {pct(P['vxr2']):+.1f}%", va="bottom", fontsize=9.5)
ax.set_xticks([8, 12, 23, 40]); ax.set_xlabel("Participants per study"); ax.set_ylabel("Estimated round difference in viscosity effect (%)")
ax.set_title("Small studies that reach p < .05 overestimate the effect")
ax.scatter([], [], color=OFF, s=20, label="significant study"); ax.scatter([], [], color=GRID, s=20, label="not significant")
ax.scatter([], [], marker="D", color=HIGH, s=60, label="average of significant studies"); ax.legend(loc="lower right")
save(fig, "S2_exaggeration_small_studies")

# P7 model vs resampling
fig, ax = plt.subplots(figsize=(9, 5.2))
for c, k_ in ((OFF, "visc"), (HIGH, "vxr2")):
    s = POW[POW.effect == k_]; b = BOOT[BOOT.effect == k_]
    ax.plot(s.N, s.power, "-", color=c, label=f"{EFF[k_]}: model simulation")
    ax.plot(b.N, b.power, "--o", color=c, ms=4, label=f"{EFF[k_]}: resampling real participants")
ax.set_xlim(5, 102); ref_lines(ax)
ax.set_xlabel("Number of participants"); ax.set_ylabel("Power")
ax.set_title("Two independent ways to estimate power agree", pad=34); ax.legend(loc="lower right", fontsize=9.5)
save(fig, "P7_model_vs_resampling")

open(f"{out}/step3_results.txt", "w").write("\n".join(R) + "\n")
print("\nsaved to", out)
