# Haptic Catheter Navigation

Research companion repository for *Quantifying Fine Motor Precision for Catheter Navigation Through Haptic-Based Assessment*. The project combines a Unity spiral-tracing task using a 3D Systems Touch haptic device with statistical analysis, machine-learning experiments, power analyses, figures, and manuscript materials.

The study materials describe a comparison of viscosity-off and high-viscosity conditions across 275 traces from 23 participants.

## Research overview

The study explores whether a calibrated force-feedback pen task can measure fine tip control relevant to catheter-navigation training. Participants traced three-turn Archimedean spirals in three sizes, inward and outward, with the simulated viscosity either switched off or resisting pen motion. The task measures path-tracing error in millimeters alongside completion time and movement characteristics.

The LaTeX manuscript snapshot reports that mean tracing error was lower with high viscosity (0.521 mm versus 0.441 mm, a 15% reduction), while completion took 17% longer. It reports an 8.8% lower error after adjusting for completion time and other task factors. An exploratory classifier distinguished the viscosity condition with 92.4% accuracy under leave-one-participant-out evaluation, and tracing error showed moderate within-session repeatability (ICC 0.72).

These are simulator findings from 23 healthy adults—not evidence of improved clinical performance or catheter-navigation skill. The manuscript PDF and LaTeX snapshot disagree on round-wise effect estimates; verify the intended values against the working manuscript before citing them. The task's value for assessing trainees or experienced operators remains to be established.

## Repository contents

| Path | Contents |
| --- | --- |
| [`catheter-navigation-journal/`](catheter-navigation-journal/) | Main project: Python analysis scripts, processed datasets, outputs, figures, manuscript, and Unity project |
| [`journal_figures_used/`](journal_figures_used/) | Additional figures supplied alongside the project |
| [`ITEM6_Reliability_Analysis.zip`](ITEM6_Reliability_Analysis.zip) | Supplementary reliability-analysis scripts, data, and results |
| `ridge_analysis.py` and `ridge_*.csv` | Additional Ridge analysis and its output tables |
| `importance_results.csv` | Additional feature-importance results |

For the detailed inventory and project-specific notes, see the [main project README](catheter-navigation-journal/README.md).

## Reproduce the analyses

The included Python workflows use the processed data in the repository. From the repository root:

```bash
cd catheter-navigation-journal
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt

python analysis/journal_statistics.py data/processed/trials_clean.csv --output reproduced_statistics.json
python analysis/plots_v2.py data/processed/trials_clean.csv reproduced_plots
python analysis/spiral_ml.py data/processed/ml_trace_features.csv --out reproduced_ml --classify
python analysis/task_b.py data/processed/trials_clean.csv
python analysis/step3_power.py data/processed/trials_clean.csv reproduced_power
```

The ML workflow supports `--skip-xgboost` if XGBoost is unavailable. Some optional feature-extraction workflows need the original sample-level trace data, which is not included in this archive. Generated outputs are ignored by the project's `.gitignore`.

## Unity experiment

Open `catheter-navigation-journal/unity/` with **Unity 6000.6.2f1** and load `Assets/CatheterSpiral/Scenes/SpiralTest.unity`. The experiment requires a compatible 3D Systems Touch device and drivers. Restore the authorized 3D Systems Haptics Direct assets and any prompted TextMesh Pro resources from the original project; vendor assets and raw recordings are not included here.

## Manuscript status

The archive preserves the manuscript PDF and the available LaTeX snapshot as supplied. The project notes flag differing round-wise reduction values in those versions; verify the intended estimates and interpretation against the working manuscript before submission. Rebuilding the LaTeX source also requires the Springer Nature class and bibliography style, `sn-bibliography.bib`, and additional figures that are not present in the archive. See [`catheter-navigation-journal/manuscript/README.md`](catheter-navigation-journal/manuscript/README.md).

## Contributors

Thanks to [@prat459](https://github.com/prat459) for her help with the project.

## Data, privacy, and use

The processed CSVs and some prediction tables contain coded participant-level research records. This repository is private by default. Keep it private unless the study team's data-sharing permissions and applicable ethics requirements allow publication. The archived results and models are research materials, not clinical or medical-device guidance.

No license was included in the supplied archive. Unless the project owners add one, the contents remain subject to their existing copyright and usage terms.
