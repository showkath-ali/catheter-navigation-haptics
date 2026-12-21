"""Machine-learning model: predict the viscosity condition (OFF vs HIGH) of a trace
from movement features only (no force values).
Usage: python viscosity_classifier.py summary.csv SpiralData_folder outdir
Validation: leave-one-participant-out (the model never sees the test person in training).
"""
import sys, os, glob, warnings
import numpy as np, pandas as pd
from scipy.signal import find_peaks
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.model_selection import LeaveOneGroupOut, cross_val_predict
from sklearn.metrics import roc_auc_score, accuracy_score, roc_curve, confusion_matrix
from sklearn.inspection import permutation_importance
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
warnings.filterwarnings("ignore")
summ, rawdir, out = sys.argv[1], sys.argv[2], sys.argv[3]; os.makedirs(out, exist_ok=True)
rng = np.random.default_rng(2026); R = []
def say(s=""): print(s); R.append(s)

# ---------------- traces used in the main analysis
d = pd.read_csv(summ).dropna(subset=["subject"]); d["subject"] = d.subject.astype(int)
keys = ["subject", "set", "spiral", "direction", "condition"]
r = d[d.set > 0].sort_values("attempt").groupby(keys).tail(1); r = r[r.completed == 1].copy()
paths = {os.path.basename(p): p for p in glob.glob(os.path.join(rawdir, "**", "*.csv"), recursive=True)}

# ---------------- movement features from each raw trace (no force columns)
def feats(p, c):
    t = pd.read_csv(p, comment="#")
    t = t[t.progress_frac.notna()]
    dt = np.median(np.diff(t.time_s)); xy = t[["x", "y"]].to_numpy() * c
    v = np.linalg.norm(np.gradient(xy, dt, axis=0), axis=1)                      # mm/s
    vs = pd.Series(v).rolling(5, center=True, min_periods=1).mean().to_numpy()
    jerk = np.gradient(np.gradient(np.gradient(xy, dt, axis=0), dt, axis=0), dt, axis=0)
    T = t.time_s.iloc[-1] - t.time_s.iloc[0]; L = np.sum(np.linalg.norm(np.diff(xy, axis=0), axis=1))
    vpk = max(vs.max(), 1e-6)
    ldlj = -np.log((T**3 / vpk**2) * np.sum(np.linalg.norm(jerk, axis=1)**2) * dt)   # log dimensionless jerk
    pk, _ = find_peaks(vs, prominence=0.1 * vpk)
    e = t.signed_err.to_numpy() * c
    return dict(speed_mean=vs.mean(), speed_cv=vs.std() / max(vs.mean(), 1e-6),
                ldlj=ldlj, submoves_per_s=len(pk) / T, pause_frac=np.mean(vs < 0.05 * vpk),
                err_signed_mean=e.mean(), err_sd=e.std(), z_sd=t.z.std() * c)
rows = []
for _, q in r.iterrows():
    p = paths.get(q.file)
    if p is None: continue
    f = feats(p, q.mm_per_unit)
    f.update(subject=q.subject, y=int(q.condition == "HIGH"),
             error_mm=q.error_score_mm, rms_mm=q.rmse * q.mm_per_unit, time_s=q.completion_time_s,
             path_eff=q.path_efficiency, off_path_s=q.time_off_path_s, off_events=q.off_path_events,
             reversals=q.reversals, small=int(q.spiral == "SpiralSmall"), medium=int(q.spiral == "SpiralMedium"),
             outward=int(q.direction == "outward"))
    rows.append(f)
X = pd.DataFrame(rows); g = X.subject.to_numpy(); y = X.y.to_numpy()
F = ["error_mm", "rms_mm", "time_s", "path_eff", "off_path_s", "off_events", "reversals",
     "speed_mean", "speed_cv", "ldlj", "submoves_per_s", "pause_frac", "err_signed_mean", "err_sd", "z_sd"]
CTX = ["small", "medium", "outward"]
say(f"DATA: {X.subject.nunique()} participants, {len(X)} traces ({y.sum()} HIGH, {len(y)-y.sum()} OFF); "
    f"{len(F)} movement features (force values excluded)")
# Within-participant centring: each feature minus that person's own mean over all their traces.
# Uses no labels; it removes the large person-to-person differences (a personal baseline).
Xc = X.copy(); Xc[F] = X[F] - X.groupby("subject")[F].transform("mean")

models = {
    "Logistic regression": make_pipeline(StandardScaler(), LogisticRegression(C=0.5, max_iter=2000)),
    "Random forest": RandomForestClassifier(n_estimators=500, min_samples_leaf=3, random_state=0),
    "Gradient boosting": GradientBoostingClassifier(n_estimators=200, max_depth=2, learning_rate=0.05, random_state=0),
}
logo = LeaveOneGroupOut()
def evaluate(data, label):
    say(f"\n{label}  (leave-one-participant-out, {len(np.unique(g))} folds)")
    res = {}
    for name, m in models.items():
        pr = cross_val_predict(m, data[F + CTX], y, groups=g, cv=logo, method="predict_proba")[:, 1]
        acc = accuracy_score(y, pr > 0.5); auc = roc_auc_score(y, pr)
        per = pd.Series((pr > 0.5) == y).groupby(g).mean()
        say(f"   {name:<20} accuracy = {acc:.3f}  AUC = {auc:.3f}  (per-participant accuracy median {per.median():.2f})")
        res[name] = (pr, acc, auc)
    return res
raw_res = evaluate(X, "A. Raw features")
cen_res = evaluate(Xc, "B. Features centred within each participant")

best = "Logistic regression"   # simplest, interpretable; tree models scored similarly
pr, acc, auc = cen_res[best]
say(f"\nMain model: {best} on centred features (accuracy {acc:.3f}, AUC {auc:.3f})")
cm = confusion_matrix(y, pr > 0.5)
say(f"   confusion matrix [rows true OFF, HIGH]: {cm.tolist()}")
# sensitivity/specificity
say(f"   sensitivity (HIGH detected) = {cm[1,1]/cm[1].sum():.3f}, specificity (OFF detected) = {cm[0,0]/cm[0].sum():.3f}")

# permutation test: shuffle OFF/HIGH labels within each participant and refit
NP = int(os.environ.get("NPERM", 200)); null = []
for i in range(NP):
    yp = y.copy()
    for s in np.unique(g):
        idx = np.where(g == s)[0]; yp[idx] = rng.permutation(yp[idx])
    pp = cross_val_predict(models[best], Xc[F + CTX], yp, groups=g, cv=logo, method="predict_proba")[:, 1]
    null.append(roc_auc_score(yp, pp))
null = np.array(null); pperm = (np.sum(null >= auc) + 1) / (NP + 1)
say(f"   permutation test ({NP} label shuffles within participants): chance AUC = {null.mean():.3f} "
    f"(95th pct {np.percentile(null, 95):.3f}), p = {pperm:.4f}")
# bootstrap CI of AUC over participants
subs = np.unique(g); bs = []
for i in range(2000):
    pick = rng.choice(subs, len(subs)); idx = np.concatenate([np.where(g == s)[0] for s in pick])
    if len(np.unique(y[idx])) == 2: bs.append(roc_auc_score(y[idx], pr[idx]))
say(f"   AUC 95% CI (bootstrap over participants) = [{np.percentile(bs, 2.5):.3f}, {np.percentile(bs, 97.5):.3f}]")

# feature importance: permutation importance of a model fitted on all data
mfull = models[best].fit(Xc[F + CTX], y)
pi = permutation_importance(mfull, Xc[F + CTX], y, scoring="roc_auc", n_repeats=50, random_state=0)
imp = pd.Series(pi.importances_mean, index=F + CTX).sort_values(ascending=False)
say("\nFeature importance (drop in AUC when the feature is shuffled):")
for k, v in imp.head(10).items(): say(f"   {k:<16} {v:.3f}")
# direction of the top features
say("\nMean of centred feature, HIGH minus OFF (direction of effect):")
for k in imp.head(6).index:
    if k in F: say(f"   {k:<16} {Xc.loc[y==1, k].mean() - Xc.loc[y==0, k].mean():+.3f}")

# ---------------- figure
LBL = dict(error_mm="Error score", rms_mm="RMS error", time_s="Completion time", path_eff="Path efficiency",
           off_path_s="Time off path", off_events="Off-path events", reversals="Reversals", speed_mean="Mean speed",
           speed_cv="Speed variability (CV)", ldlj="Smoothness (LDLJ)", submoves_per_s="Sub-movements per s",
           pause_frac="Pause fraction", err_signed_mean="Signed error (bias)", err_sd="Error SD", z_sd="Depth (Z) SD",
           small="Small spiral", medium="Medium spiral", outward="Outward")
plt.rcParams.update({"font.size": 13, "text.color": "black", "axes.labelcolor": "black", "xtick.color": "black", "ytick.color": "black"})
fig, ax = plt.subplots(1, 2, figsize=(13, 5.2), gridspec_kw={"width_ratios": [1, 1.25]})
for (name, (p_, a_, u_)), col in zip(cen_res.items(), ["#2a78d6", "#1baa7b", "#eb6834"]):
    fpr, tpr, _ = roc_curve(y, p_); ax[0].plot(fpr, tpr, lw=2.4, color=col, label=f"{name} (AUC {u_:.2f})")
ax[0].plot([0, 1], [0, 1], ls="--", color="#898781", lw=1.2, label="Chance (AUC 0.50)")
ax[0].set(xlabel="False-positive rate", ylabel="True-positive rate", xlim=(0, 1), ylim=(0, 1.01))
ax[0].set_title("(a) Predicting viscosity OFF vs HIGH", fontweight="bold"); ax[0].legend(loc="lower right", fontsize=11, frameon=False)
top = imp.head(8)[::-1]
ax[1].barh([LBL[k] for k in top.index], top.values, color="#2a78d6")
ax[1].set_xlabel("Importance (drop in AUC when shuffled)")
ax[1].set_title("(b) Most informative features", fontweight="bold")
for a in ax: a.spines[["top", "right"]].set_visible(False); a.grid(alpha=.3)
plt.tight_layout(); plt.savefig(os.path.join(out, "fig11_ml_viscosity_classifier.png"), dpi=200)
X.to_csv(os.path.join(out, "ml_trace_features.csv"), index=False)
open(os.path.join(out, "ml_results.txt"), "w").write("\n".join(R) + "\n")
