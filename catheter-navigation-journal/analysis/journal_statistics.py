"""Reproduce the catheter-navigation journal statistics from cleaned trial data.

Install dependencies: python -m pip install numpy pandas scipy statsmodels
Run: python journal_statistics.py trials_clean.csv --output journal_statistics.json
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.api as sm
import statsmodels.formula.api as smf


RESAMPLES = 20_000
ERROR = "error_score_mm"


def condition_means(data, column):
    return (
        data.groupby(["subject", "condition"])[column]
        .mean()
        .unstack()
        .reindex(columns=["OFF", "HIGH"])
        .dropna()
    )


def paired_summary(means):
    difference = (means.HIGH - means.OFF).to_numpy()
    test = stats.ttest_1samp(difference, 0)
    n = len(difference)
    sd = difference.std(ddof=1)
    average = difference.mean()
    half_width = stats.t.ppf(0.975, n - 1) * sd / np.sqrt(n)
    return {
        "n": n,
        "off_mean": means.OFF.mean(),
        "off_sd": means.OFF.std(),
        "high_mean": means.HIGH.mean(),
        "high_sd": means.HIGH.std(),
        "high_minus_off": average,
        "high_vs_off_percent": 100 * average / means.OFF.mean(),
        "lower_with_high": int((difference < 0).sum()),
        "t": test.statistic,
        "df": n - 1,
        "p": test.pvalue,
        "difference_ci95": [average - half_width, average + half_width],
        "cohen_dz": average / sd if sd else None,
    }


def primary_analysis(means, rng):
    difference = (means.HIGH - means.OFF).to_numpy()
    resamples = rng.choice(difference, (RESAMPLES, len(difference)), replace=True)
    signs = rng.choice([-1, 1], (RESAMPLES, len(difference)))
    null_means = np.abs((signs * difference).mean(axis=1))
    extreme = (null_means >= abs(difference.mean()) - 1e-14).sum()
    return {
        **paired_summary(means),
        "shapiro_p": stats.shapiro(difference).pvalue,
        "wilcoxon_p": stats.wilcoxon(difference).pvalue,
        "sign_flip_p": (extreme + 1) / (RESAMPLES + 1),
        "bootstrap_ci95": np.quantile(resamples.mean(axis=1), [0.025, 0.975]).tolist(),
    }


def model_contrast(fit, *terms):
    weights = np.asarray([term in terms for term in fit.fe_params.index], dtype=float)
    result = fit.t_test(weights[None, :])
    effect = result.effect.item()
    return {
        "high_vs_off_percent": 100 * np.expm1(effect),
        "percent_ci95": (100 * np.expm1(result.conf_int()[0])).tolist(),
        "p": result.pvalue.item(),
    }


def mixed_models(data):
    frame = data.assign(
        high=data.condition.eq("HIGH").astype(int),
        log_error=np.log(data[ERROR]),
        log_time=np.log(data.completion_time_s),
    )
    frame["centered_log_time"] = (
        frame.log_time - frame.groupby("subject").log_time.transform("mean")
    )
    base = "log_error ~ high + C(size) + C(direction) + C(round)"
    adjusted_formula = base + " + centered_log_time"
    formulas = {
        "without_time": base,
        "with_time": adjusted_formula,
        "with_round_interaction": adjusted_formula + " + high:C(round)",
    }
    fits = {}
    for name, formula in formulas.items():
        fits[name] = smf.mixedlm(
            formula, frame, groups=frame.subject, re_formula="~high"
        ).fit(reml=False, method=["lbfgs", "bfgs", "cg"])
        if not fits[name].converged:
            raise RuntimeError(f"Mixed model did not converge: {name}")

    adjusted = fits["with_time"]
    interaction = fits["with_round_interaction"]
    likelihood_ratio = max(0, 2 * (interaction.llf - adjusted.llf))
    return {
        "without_time": model_contrast(fits["without_time"], "high"),
        "with_time": model_contrast(adjusted, "high"),
        "round_interaction_lrt_p": stats.chi2.sf(likelihood_ratio, 1),
        "round_1_adjusted": model_contrast(interaction, "high"),
        "round_2_adjusted": model_contrast(interaction, "high", "high:C(round)[T.2]"),
    }


def icc_consistency(values):
    n, k = values.shape[-2:]
    person_means = values.mean(axis=-1, keepdims=True)
    round_means = values.mean(axis=-2, keepdims=True)
    grand_mean = values.mean(axis=(-2, -1), keepdims=True)
    between = k * ((person_means - grand_mean) ** 2).sum(axis=(-2, -1)) / (n - 1)
    residual = values - person_means - round_means + grand_mean
    mse = (residual ** 2).sum(axis=(-2, -1)) / ((n - 1) * (k - 1))
    return (between - mse) / (between + (k - 1) * mse), mse


def repeatability(data, rng):
    round_means = data.groupby(["subject", "round"])[ERROR].mean().unstack()
    values = round_means[[1, 2]].dropna().to_numpy()
    icc, mse = icc_consistency(values)
    indices = rng.integers(len(values), size=(RESAMPLES, len(values)))
    boot_icc, _ = icc_consistency(values[indices])
    differences = values[:, 1] - values[:, 0]
    bias = differences.mean()
    margin = 1.96 * differences.std(ddof=1)
    sem = np.sqrt(mse)
    return {
        "n": len(values),
        "icc_3_1": icc,
        "icc_ci95": np.quantile(boot_icc[np.isfinite(boot_icc)], [0.025, 0.975]).tolist(),
        "round_2_minus_round_1_mm": bias,
        "limits_of_agreement_mm": [bias - margin, bias + margin],
        "sem_mm": sem,
        "mdc95_mm": 1.96 * np.sqrt(2) * sem,
    }


def turn_summaries(data):
    return {
        turn: paired_summary(condition_means(data, f"zone{zone}_error_mm"))
        for zone, turn in enumerate(("inner", "middle", "outer"), start=1)
    }


def analyze(data, seed):
    rng = np.random.default_rng(seed)
    primary = condition_means(data, ERROR)
    time = condition_means(data, "completion_time_s")
    groups = primary.mean(axis=1).to_frame("error").join(time.mean(axis=1).rename("time"))
    correlation = stats.spearmanr(groups.time, groups.error)
    by_size = data.groupby(["subject", "size"])[ERROR].mean().unstack().dropna()
    friedman = stats.friedmanchisquare(*(by_size[column] for column in by_size))
    secondary_columns = (
        "rmse_mm", "max_err_mm", "speed_mm_s", "pct_off_path",
        "off_path_events", "path_efficiency", "reversals", "turn_skips",
    )

    skip_model = smf.gee(
        "turn_skips ~ C(condition, Treatment('OFF')) * C(size)",
        "subject",
        data,
        family=sm.families.Poisson(),
    ).fit()
    interaction_names = [name for name in skip_model.params.index if ":" in name]
    skip_interaction = skip_model.wald_test(
        np.eye(len(skip_model.params))[
            [skip_model.params.index.get_loc(name) for name in interaction_names]
        ],
        scalar=True,
    )
    return {
        "traces": len(data),
        "participants": data.subject.nunique(),
        "resamples": RESAMPLES,
        "seed": seed,
        "primary": primary_analysis(primary, rng),
        "completion_time": paired_summary(time),
        "participant_time_error_spearman": {"rho": correlation.statistic, "p": correlation.pvalue},
        "mixed_effects": mixed_models(data),
        "by_round_descriptive": {
            str(round_number): paired_summary(condition_means(group, ERROR))
            for round_number, group in data.groupby("round")
        },
        "spiral_size_friedman": {"n": len(by_size), "statistic": friedman.statistic, "p": friedman.pvalue},
        "by_turn": turn_summaries(data),
        "by_size_and_turn": {size: turn_summaries(group) for size, group in data.groupby("size")},
        "secondary": {
            column: paired_summary(condition_means(data, column))
            for column in secondary_columns
        },
        "turn_skips_condition_by_size_wald_p": float(skip_interaction.pvalue),
        "repeatability": repeatability(data, rng),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trials", type=Path, help="Cleaned trial CSV from the journal package")
    parser.add_argument("--output", type=Path, help="JSON output path. Defaults to stdout.")
    parser.add_argument("--seed", type=int, default=42, help="Resampling seed")
    args = parser.parse_args()
    data = pd.read_csv(args.trials)
    if set(data.condition) != {"OFF", "HIGH"} or set(data["round"]) != {1, 2}:
        parser.error("Expected OFF and HIGH conditions and rounds 1 and 2")
    numeric = data[[ERROR, "completion_time_s"]].to_numpy()
    if not np.isfinite(numeric).all() or (numeric <= 0).any():
        parser.error("Error scores and completion times must be finite and positive")
    output = json.dumps(analyze(data, args.seed), indent=2, allow_nan=False) + "\n"
    if args.output:
        args.output.write_text(output, encoding="utf-8")
    else:
        print(output, end="")


if __name__ == "__main__":
    main()
