"""Run with: python spiral_ml.py ml_trace_features.csv --out results

Dependencies: numpy, pandas, scikit-learn, matplotlib, xgboost.
Optional Task B input: --samples samples.csv with trace_id, subject, time_s,
speed_mm_s, point_error_mm (nonnegative spatial error), small, medium,
outward, and y (0=OFF, 1=HIGH). Supply already calibrated, ordered samples
from the same analyzed cohort. The late target is mean pointwise error.
"""
import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.metrics import (balanced_accuracy_score, confusion_matrix,
                             f1_score, roc_auc_score)
from sklearn.model_selection import GridSearchCV, GroupKFold, LeaveOneGroupOut
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

SEED = 42
GEOMETRY = ["small", "medium", "outward"]
RESISTANCE = ["y"]
DYNAMICS = ["speed_mean", "speed_cv", "ldlj", "submoves_per_s",
            "pause_frac", "z_sd", "time_s"]
FEATURE_SETS = {
    "Geometry": GEOMETRY,
    "Geometry + resistance": GEOMETRY + RESISTANCE,
    "Geometry + dynamics": GEOMETRY + DYNAMICS,
    "All eligible features": GEOMETRY + RESISTANCE + DYNAMICS,
}
TARGET = "error_mm"


def validate(data, features):
    required = ["subject", TARGET, *features]
    missing = set(required) - set(data)
    if missing:
        raise ValueError(f"Missing columns: {sorted(missing)}")
    if data.subject.isna().any() or data.subject.nunique() < 5:
        raise ValueError("At least five participants with valid IDs are required.")
    if not np.isfinite(data[[TARGET, *features]].to_numpy(dtype=float)).all():
        raise ValueError("Targets and features must be finite numeric values.")
    if (data[TARGET] < 0).any() or not data.y.isin([0, 1]).all():
        raise ValueError("Tracking error must be nonnegative and y must be 0 or 1.")


def model_specs(skip_xgboost):
    models = {
        "Training mean": (DummyRegressor(strategy="mean"), {}),
        "Linear regression": (make_pipeline(StandardScaler(), LinearRegression()), {}),
        "Random forest": (
            RandomForestRegressor(n_estimators=100, random_state=SEED, n_jobs=1),
            {"max_depth": [3, 6, None], "min_samples_leaf": [2, 5]},
        ),
    }
    if not skip_xgboost:
        from xgboost import XGBRegressor
        models["XGBoost"] = (
            XGBRegressor(objective="reg:squarederror", random_state=SEED, n_jobs=1),
            {"max_depth": [2, 4], "n_estimators": [80, 160], "learning_rate": [0.05, 0.1]},
        )
    return models


def predict(data, features, model, grid, folds, explain=False):
    x, y, groups = data[features], data[TARGET], data.subject
    predictions = np.empty(len(data))
    shap_rows, permutation_rows = [], []
    rng = np.random.default_rng(SEED)
    for train, test in folds:
        fit = model
        if grid:
            fit = GridSearchCV(model, grid, cv=GroupKFold(4),
                               scoring="neg_mean_absolute_error", n_jobs=1)
            fit.fit(x.iloc[train], y.iloc[train], groups=groups.iloc[train])
        else:
            fit.fit(x.iloc[train], y.iloc[train])
        held_out = x.iloc[test]
        predictions[test] = fit.predict(held_out)
        if explain:
            # Interventional linear SHAP relative to each fold's training mean.
            scaler, linear = fit.steps[0][1], fit.steps[1][1]
            weights = linear.coef_ / scaler.scale_
            contributions = (held_out - x.iloc[train].mean()) * weights
            shap_rows.append(contributions.assign(subject=groups.iloc[test].to_numpy(),
                                                   row_id=test))
            baseline = np.abs(y.iloc[test].to_numpy() - predictions[test]).mean()
            # Shuffle size indicators jointly to preserve valid size combinations.
            for label, columns in {"Spiral size": ["small", "medium"],
                                   "Direction": ["outward"]}.items():
                losses = []
                for _ in range(30):
                    shuffled = held_out.copy()
                    order = rng.permutation(len(test))
                    shuffled[columns] = held_out[columns].to_numpy()[order]
                    losses.append(np.abs(y.iloc[test].to_numpy() - fit.predict(shuffled)).mean())
                permutation_rows.append({"subject": groups.iloc[test[0]], "feature": label,
                                         "delta_mae_mm": np.mean(losses) - baseline})
    return predictions, shap_rows, permutation_rows


def scores(observed, predicted):
    residual = observed - predicted
    total = np.square(observed - observed.mean()).sum()
    return np.array([np.abs(residual).mean(), np.sqrt(np.square(residual).mean()),
                     1 - np.square(residual).sum() / total if total else np.nan])


def bootstrap(data, predictions, repetitions):
    observed = data[TARGET].to_numpy()
    groups = list(data.groupby("subject", sort=False).indices.values())
    rng = np.random.default_rng(SEED)
    draws = [np.concatenate([groups[j] for j in rng.integers(len(groups), size=len(groups))])
             for _ in range(repetitions)]
    rows, mae_draws = [], {}
    for label, pred in predictions.items():
        estimates = np.array([scores(observed[idx], pred[idx]) for idx in draws])
        mae_draws[label] = estimates[:, 0]
        for j, (metric, value) in enumerate(zip(("MAE", "RMSE", "R²"), scores(observed, pred))):
            low, high = np.nanpercentile(estimates[:, j], [2.5, 97.5])
            rows.append((label, metric, value, low, high))
    return pd.DataFrame(rows, columns=["analysis", "metric", "estimate", "ci_low", "ci_high"]), mae_draws


def save_plot(fig, path):
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def interval_plot(table, path, xlabel):
    fig, ax = plt.subplots(figsize=(7, 3.5))
    positions = np.arange(len(table))
    ax.hlines(positions, table.ci_low, table.ci_high, color="#276582", lw=2)
    ax.scatter(table.estimate, positions, color="#143446", zorder=3)
    ax.set(yticks=positions, yticklabels=table.analysis, xlabel=xlabel)
    ax.invert_yaxis()
    save_plot(fig, path)


def observed_plot(observed, predicted, title, path):
    fig, ax = plt.subplots(figsize=(4.6, 4.4))
    bounds = [min(observed.min(), predicted.min()), max(observed.max(), predicted.max())]
    ax.scatter(observed, predicted, s=14, alpha=0.6, color="#276582")
    ax.plot(bounds, bounds, "--", color="0.5")
    ax.set(xlabel="Observed error (mm)", ylabel="Predicted error (mm)", title=title,
           xlim=bounds, ylim=bounds, aspect="equal")
    save_plot(fig, path)


def optional_classification(data, folds, out):
    features = FEATURE_SETS["All eligible features"]
    rows = []
    for train, test in folds:
        threshold = data[TARGET].iloc[train].median()
        train_labels = data[TARGET].iloc[train] > threshold
        fit = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000))
        fit.fit(data[features].iloc[train], train_labels)
        prob = fit.predict_proba(data[features].iloc[test])[:, 1]
        for index, value in zip(test, prob):
            rows.append((index, data.subject.iloc[index], threshold,
                         data[TARGET].iloc[index] > threshold, value))
    result = pd.DataFrame(rows, columns=["row_id", "subject", "threshold_mm", "high_error", "probability"])
    result.to_csv(out / "task_d_predictions.csv", index=False)
    actual, predicted = result.high_error, result.probability >= 0.5
    pd.DataFrame([{"balanced_accuracy": balanced_accuracy_score(actual, predicted),
                   "f1": f1_score(actual, predicted),
                   "auroc": roc_auc_score(actual, result.probability)}]).to_csv(
        out / "task_d_metrics.csv", index=False)
    matrix = confusion_matrix(actual, predicted, labels=[False, True])
    fig, ax = plt.subplots(figsize=(4.4, 4))
    ax.imshow(matrix, cmap="Blues")
    for (i, j), value in np.ndenumerate(matrix):
        ax.text(j, i, value, ha="center", va="center",
                color="white" if value > matrix.max() / 2 else "black")
    ax.set(xticks=[0, 1], yticks=[0, 1], xticklabels=["Low", "High"],
           yticklabels=["Low", "High"], xlabel="Predicted", ylabel="Observed")
    save_plot(fig, out / "task_d_confusion.pdf")


def early_segments(samples):
    rows = []
    metadata = ["subject", *GEOMETRY, *RESISTANCE]
    for trace_id, trace in samples.groupby("trace_id", sort=False):
        trace = trace.sort_values("time_s")
        if trace[metadata].nunique(dropna=False).ne(1).any():
            raise ValueError(f"Inconsistent metadata for trace {trace_id}.")
        signals = trace[["time_s", "speed_mm_s", "point_error_mm"]]
        if (not np.isfinite(signals).all().all() or signals.time_s.duplicated().any()
                or (signals[["speed_mm_s", "point_error_mm"]] < 0).any().any()):
            raise ValueError(f"Invalid samples for trace {trace_id}.")
        elapsed = trace.time_s - trace.time_s.iloc[0]
        early = elapsed <= 0.25 * elapsed.iloc[-1]
        if early.sum() < 2 or (~early).sum() < 2:
            raise ValueError(f"Too few samples in a segment for trace {trace_id}.")
        speed = trace.loc[early, "speed_mm_s"]
        rows.append({"trace_id": trace_id, **trace[metadata].iloc[0].to_dict(),
                     "early_speed_mean": speed.mean(), "early_speed_sd": speed.std(ddof=0),
                     TARGET: trace.loc[~early, "point_error_mm"].mean()})
    return pd.DataFrame(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--out", type=Path, default=Path("results"))
    parser.add_argument("--samples", type=Path)
    parser.add_argument("--classify", action="store_true")
    parser.add_argument("--skip-xgboost", action="store_true")
    parser.add_argument("--bootstrap", type=int, default=2000)
    args = parser.parse_args()
    if args.bootstrap < 1:
        parser.error("--bootstrap must be positive")
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    data = pd.read_csv(args.csv)
    all_features = FEATURE_SETS["All eligible features"]
    validate(data, all_features)
    models = model_specs(args.skip_xgboost)
    folds = list(LeaveOneGroupOut().split(data, groups=data.subject))

    predictions = {}
    for name, (model, grid) in models.items():
        pred, _, _ = predict(data, all_features, model, grid, folds)
        predictions[name] = pred
    comparison, _ = bootstrap(data, predictions, args.bootstrap)
    comparison.to_csv(out / "model_metrics.csv", index=False)
    interval_plot(comparison.query("metric == 'MAE'"), out / "model_comparison.pdf", "Held-out MAE (mm)")
    for name in ("Linear regression", "XGBoost"):
        if name in predictions:
            observed_plot(data[TARGET], predictions[name], name, out / f"{name.lower().replace(' ', '_')}.pdf")

    ablations = {}
    for name, features in FEATURE_SETS.items():
        model, grid = models["Linear regression"]
        pred, shap, permutations = predict(data, features, model, grid, folds, explain=name == "Geometry")
        ablations[name] = pred
        if shap:
            shap_table = pd.concat(shap, ignore_index=True)
            permutation_table = pd.DataFrame(permutations)
            shap_table.to_csv(out / "geometry_linear_shap.csv", index=False)
            permutation_table.to_csv(out / "geometry_permutation.csv", index=False)
            fig, axes = plt.subplots(1, 2, figsize=(8, 3))
            shap_table[GEOMETRY].abs().mean().sort_values().plot.barh(ax=axes[0], color="#276582")
            axes[0].set_xlabel("Mean absolute SHAP (mm)")
            permutation_table.groupby("feature").delta_mae_mm.mean().sort_values().plot.barh(
                ax=axes[1], color="#276582")
            axes[1].set_xlabel("Mean increase in MAE (mm)")
            save_plot(fig, out / "geometry_importance.pdf")

    ablation, draws = bootstrap(data, ablations, args.bootstrap)
    ablation.to_csv(out / "ablation_metrics.csv", index=False)
    mae = ablation.query("metric == 'MAE'").set_index("analysis")
    interval_plot(mae.reset_index(), out / "ablation.pdf", "Held-out MAE (mm)")
    changes = []
    for label, baseline, expanded in [
        ("Resistance added to geometry", "Geometry", "Geometry + resistance"),
        ("Dynamics added to geometry", "Geometry", "Geometry + dynamics"),
        ("Resistance added to geometry + dynamics", "Geometry + dynamics", "All eligible features"),
    ]:
        low, high = np.percentile(draws[expanded] - draws[baseline], [2.5, 97.5])
        changes.append((label, mae.loc[expanded, "estimate"] - mae.loc[baseline, "estimate"], low, high))
    changes = pd.DataFrame(changes, columns=["analysis", "estimate", "ci_low", "ci_high"])
    changes.to_csv(out / "ablation_paired_changes.csv", index=False)
    interval_plot(changes, out / "ablation_paired_changes.pdf", "Change in held-out MAE (mm)")
    pd.DataFrame({"row_id": data.index, "subject": data.subject, TARGET: data[TARGET],
                  **predictions, **{f"Linear / {k}": v for k, v in ablations.items()}}).to_csv(
        out / "held_out_predictions.csv", index=False)

    if args.classify:
        optional_classification(data, folds, out)
    if args.samples:
        early = early_segments(pd.read_csv(args.samples))
        features = GEOMETRY + RESISTANCE + ["early_speed_mean", "early_speed_sd"]
        validate(early, features)
        if set(early.subject) != set(data.subject):
            raise ValueError("Task B samples and trace CSV must use the same participant cohort.")
        early_folds = list(LeaveOneGroupOut().split(early, groups=early.subject))
        early_predictions = {}
        for name in ("Training mean", "Random forest"):
            model, grid = models[name]
            early_predictions[name], _, _ = predict(early, features, model, grid, early_folds)
        metrics, _ = bootstrap(early, early_predictions, args.bootstrap)
        metrics.to_csv(out / "task_b_metrics.csv", index=False)
        early.assign(**early_predictions).to_csv(out / "task_b_predictions.csv", index=False)
        observed_plot(early[TARGET], early_predictions["Random forest"],
                      "Early segment prediction", out / "task_b_prediction.pdf")
    else:
        print("Task B skipped. Provide calibrated sample-level data with --samples.")
    print(f"Saved outputs for {len(data)} traces and {data.subject.nunique()} participants to {out}.")


if __name__ == "__main__":
    main()
