"""Run as python task_b.py path/to/trials_clean.csv."""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import LeaveOneGroupOut

out = Path(__file__).resolve().parent
data = pd.read_csv(sys.argv[1])
assert len(data) == 275 and data.subject.nunique() == 23
assert data.subject.notna().all() and data.file.is_unique
assert set(data.direction) == {"inward", "outward"}
assert set(data.condition) == {"OFF", "HIGH"}
assert set(data["size"]) == {"Big", "Medium", "Small"}
zones = data[[f"zone{i}_error_mm" for i in (1, 2, 3)]].to_numpy()
assert np.isfinite(zones).all() and (zones >= 0).all()
inward = data.direction.eq("inward")
first = np.where(inward, zones[:, 2], zones[:, 0])
target = (zones[:, 1] + np.where(inward, zones[:, 0], zones[:, 2])) / 2
design = pd.get_dummies(data[["size", "direction", "condition"]], drop_first=True, dtype=float)
features = [design, design.assign(first_turn_mm=first)]
names = ["Training mean", "Design only", "Design + first-turn error"]
pred = np.full((len(data), len(names)), np.nan)
fold_count = np.zeros(len(data), dtype=int)
for train, test in LeaveOneGroupOut().split(design, target, data.subject):
    fold_count[test] += 1
    pred[test, 0] = target[train].mean()
    for i, x in enumerate(features, start=1):
        pred[test, i] = LinearRegression().fit(x.iloc[train], target[train]).predict(x.iloc[test])
assert (fold_count == 1).all() and np.isfinite(pred).all()

residual = pred - target[:, None]
absolute = np.abs(residual)
mae = absolute.mean(axis=0)
rows = pd.DataFrame({"model": names, "mae_mm": mae,
                     "rmse_mm": np.sqrt(np.mean(residual**2, axis=0)),
                     "r_squared": 1 - (residual**2).sum(axis=0) / ((target-target.mean())**2).sum()})
groups = list(data.groupby("subject").indices.values())
rng = np.random.default_rng(42)
draws = np.array([absolute[np.concatenate([groups[i] for i in
                  rng.integers(len(groups), size=len(groups))])].mean(axis=0)
                  for _ in range(10000)])
rows["mae_ci_low"], rows["mae_ci_high"] = np.percentile(draws, [2.5, 97.5], axis=0)
change = draws[:, 2] - draws[:, 1]
ci = np.percentile(change, [2.5, 97.5])
comparison = pd.DataFrame([{"mae_change_mm": mae[2] - mae[1],
                            "ci_low": ci[0], "ci_high": ci[1],
                            "mae_reduction_percent": 100 * (1-mae[2]/mae[1])}])
rows.to_csv(out / "task_b_metrics.csv", index=False)
comparison.to_csv(out / "task_b_paired_change.csv", index=False)
data[["subject", "file", "direction", "size", "condition"]].assign(
    first_turn_error_mm=first, subsequent_error_mm=target,
    training_mean_mm=pred[:,0], design_only_mm=pred[:,1],
    design_plus_first_turn_mm=pred[:,2]).to_csv(out / "task_b_predictions.csv", index=False)

fig, axes = plt.subplots(1, 2, figsize=(7.3, 3.8), layout="constrained", sharex=True, sharey=True)
lo = min(0, pred[:,1:].min())
hi = max(target.max(), pred[:,1:].max()) * 1.04
for i, ax in enumerate(axes, start=1):
    ax.scatter(target, pred[:,i], alpha=.55, s=13, color="#276582", edgecolors="none")
    ax.plot([lo,hi], [lo,hi], "--", color=".45", lw=1)
    ax.set(xlim=(lo,hi), ylim=(lo,hi), aspect="equal",
           title=f"({'AB'[i-1]}) {names[i]}\nMAE = {mae[i]:.3f} mm")
fig.supxlabel("Observed mean error in subsequent turns (mm)")
fig.supylabel("Held-out predicted error (mm)")
fig.savefig(out / "task_b_first_turn.pdf")
print(rows.to_string(index=False))
print(comparison.to_string(index=False))
