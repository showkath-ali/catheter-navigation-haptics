# Catheter Navigation · Haptic Spiral Tracing

Companion materials for *Quantifying Fine Motor Precision For Catheter Navigation Through Haptic Based Assessment*. The study used a 3D Systems Touch haptic pen and a Unity spiral-tracing task to compare performance with viscosity OFF and HIGH across 275 traces from 23 participants.

| Path | Contents |
| --- | --- |
| `manuscript/` | Journal PDF, latest located LaTeX snapshot for this study, and recovered original figure files |
| `analysis/` | Statistics, plotting, machine learning, first-turn prediction, and simulation-based power analysis scripts |
| `data/processed/` | Coded trial summaries and trace-level feature table |
| `results/` | Existing statistical output, ML metrics and predictions, and power-analysis tables |
| `figures/` | Descriptive plots, ML plots, and power-analysis plots |
| `unity/` | Unity experiment source, scenes, package configuration, and project settings |

## Manuscript status

The PDF and LaTeX snapshot are preserved as found. Their abstracts report different round-wise reductions (14.5% and 2.8% in the PDF versus 23% and 8% in the LaTeX snapshot). Confirm the intended round estimates and interpretation in the working manuscript before submission. The source requires the Springer Nature class and bibliography style, the project's `sn-bibliography.bib`, and the remaining figures listed in [manuscript/README.md](manuscript/README.md).

## Run analysis

From the extracted repository root, install the Python dependencies in a virtual environment and run:

```sh
python -m pip install -r requirements.txt
python analysis/journal_statistics.py data/processed/trials_clean.csv --output reproduced_statistics.json
python analysis/plots_v2.py data/processed/trials_clean.csv reproduced_plots
python analysis/spiral_ml.py data/processed/ml_trace_features.csv --out reproduced_ml --classify
python analysis/task_b.py data/processed/trials_clean.csv
python analysis/step3_power.py data/processed/trials_clean.csv reproduced_power
```

The first-turn script writes beside the script. Use `--skip-xgboost` for the ML workflow if XGBoost is unavailable. Re-extracting the movement features with `viscosity_classifier.py` requires the original sample-level trace directory. The optional `spiral_ml.py --samples` workflow also requires sample-level traces. The processed inputs support the commands above.

## Unity experiment

Open `unity/` with Unity 6000.6.2f1 and use `Assets/CatheterSpiral/Scenes/SpiralTest.unity`. Restore the 3D Systems Haptics Direct assets from your team's authorized package, retaining their original Unity metadata and paths. Restore the required TextMesh Pro resources from the original project if prompted. The haptic experiment requires the Touch device and its drivers. Raw recordings and Unity caches are excluded from this archive.

## Contributors

Thanks to [@prat459](https://github.com/prat459) for her help with the project.

## GitHub

Extract the ZIP and use this folder as the repository root. The processed CSVs and some prediction tables contain coded participant-level records. Confirm your team's data-sharing permission before making the repository public.
