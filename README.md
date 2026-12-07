# Arizona Water Conservation Platform

**Arizona Groundwater Outlook | FSE 570 graduate capstone | Team Adventurer**

Afshiya Roohi Shaik · Paul Lonsdorf · Harshith Dharbi · Sneha Sai Kummara

## Overview

This project integrates historical Arizona groundwater measurements with geographic basin boundaries to forecast annual changes in depth to water. An interactive Streamlit dashboard presents historical observations, next-year forecasts, monitoring coverage, empirical prediction ranges and model performance. It is an exploratory decision-support prototype, not an operational water-supply or aquifer-storage forecast.

The target is the median of individual well depth-to-water changes among wells measured in both consecutive calendar years within a basin. Positive values indicate deepening; negative values indicate shallowing. Pairing wells reduces artifacts caused by changing monitoring sites, but cannot eliminate sampling bias.

## Repository structure

```text
Arizona-Water-Conservation/
├── notebooks/
│   ├── 01_data_pipeline.ipynb
│   ├── 02_modeling.ipynb
│   └── 03_evaluation.ipynb
├── app/app.py
├── data/
│   ├── raw/                  # source files, supplied separately
│   └── processed/            # generated tables, geometry and model
├── reports/                  # generated figures and executed notebooks
├── run_pipeline.py
├── requirements.txt
└── README.md
```

## Installation and execution

The app is available at https://fse570capstoneprojectfall2026-pewkc87cvhx56hsmjuqqhw.streamlit.app/

Alternatively, follow the instructions below to host locally:

Use Python 3.11 or 3.12. From the repository root:

```bash
python -m venv .venv
```

Activate the environment on Windows PowerShell with `.\.venv\Scripts\Activate.ps1`, or on macOS/Linux with `source .venv/bin/activate`.

```bash
python -m pip install -r requirements.txt
python -m ipykernel install --user --name az-groundwater --display-name "Arizona Groundwater"
```

Place the five required input files in `data/raw/` as described below. Run the complete pipeline:

```bash
python run_pipeline.py --kernel az-groundwater
python -m streamlit run app/app.py
```

Open the local URL printed by Streamlit (normally http://localhost:8501). If all processed files from a consistent run already exist, the dashboard can be launched without rerunning the notebooks.

To rerun just modeling and evaluation after Phase 1 has completed:

```bash
python run_pipeline.py 02 03 --kernel az-groundwater
```

Alternatively, open each notebook with the same environment and select Restart Kernel and Run All in numerical order. Notebooks locate the repository root from the current working directory or its ancestors. The runner saves executed copies under `reports/executed_notebooks/` without overwriting source notebooks. It stops on execution errors.

## Data sources and acquisition

Required files (case-sensitive filenames):

| File | Source |
|---|---|
| `awo_groundwater_basins.geojson` | Arizona Water Observatory (AWO), ASU groundwater basins with GRACE attributes |
| `awo_ama_boundaries.geojson` | AWO Active Management Areas 2025 |
| `awo_adwr_wells_raw.geojson` | AWO ArizonaWaterWells registry, original first 5,000 records |
| `GWSI_SITES.csv` | Arizona Department of Water Resources (ADWR), Groundwater Site Inventory site records |
| `GWSI_WW_LEVELS.csv` | ADWR GWSI historical water-level readings |

The original AWO extraction used the following collection endpoints:

- [Groundwater basins](https://arizonawaterobservatory-api.rtd.asu.edu/collections/ASU_Groundwater_Basins_Aggregated_Grace/items?f=json&limit=500)
- [Active Management Areas](https://arizonawaterobservatory-api.rtd.asu.edu/collections/Active_Management_Areas_2025/items?f=json&limit=100)
- [Well registry, first page](https://arizonawaterobservatory-api.rtd.asu.edu/collections/ArizonaWaterWells/items?f=json&limit=1000&offset=0): repeat with offsets 1000, 2000, 3000 and 4000, concatenate and export to GeoJSON using GeoPandas. Preserve the nested `properties` attribute expected by notebook 01.

Obtain the GWSI export from [ADWR](https://www.azwater.gov/) under groundwater data/Groundwater Site Inventory, extract the two CSV tables, and retain their original column names. The exact historical archive URL was not recorded in the supplied files. For reproducibility, use the original project snapshot where possible; record retrieval dates and archive versions for replacements. Live endpoint availability and schemas have not been verified in this revision.

The raw registry contains owner names and mailing addresses. Do not publish it. Review derived files for disclosure risks before sharing; raw and generated data are excluded from Git by default. The 5,000-record registry subset supports descriptive analysis, not the forecasting model, which uses historical GWSI measurements.

## Methodology

**Phase 1 — Data pipeline.** Clean and join GWSI sites and readings, assign sites to groundwater basins using projected spatial joins, and flag questionable observations. The analysis excludes missing dates/depths, unassigned sites, selected remark codes P/R/S/J and observations after 2025. Negative and extreme depths are flagged rather than automatically discarded. Remark-code meanings require confirmation against official ADWR documentation. Construct annual well medians, paired-well changes and calendar-aligned basin features.

**Phase 2 — Modeling.** Compare ridge regression, Random Forest and histogram gradient boosting with no-change, repeat-last-change and historical basin-average baselines. Use expanding-window validation for feature/model selection and tuning, followed by chronological held-out testing. Assess MAE, RMSE and skill relative to no change. Estimate nominal 80% ranges from grouped out-of-time absolute residuals; these are empirical ranges rather than guaranteed coverage intervals. Refit on eligible labeled history for the final forecast.

**Phase 3 — Evaluation.** Assess performance by monitoring coverage, basin and era; estimate uncertainty in skill using a basin-clustered bootstrap; assess rankings and interval coverage; compare historical well trends with GRACE storage trends for context. Prepare dashboard summaries.

### Pipeline outputs

All tables and model files below are generated in `data/processed/`.

| Stage | Key outputs |
|---|---|
| 01 | `panel.csv`, `basin_attributes.csv`, `basins_dashboard.geojson`, `qc_summary.csv`, `site_basin_lookup.csv`, `phase1_merged_wells_basins.csv` |
| 02 | `test_predictions.csv`, `forecast.csv`, `model_comparison.csv`, `cv_results.csv`, `cv_predictions_all_folds.csv`, `model_info.json`, `models/best_model.joblib` |
| 03 | `basin_summary.csv`, `basin_history.csv`, `eval_by_wells.csv`, `basin_eval.csv`, `evaluation_summary.json` |

`YEAR` in the modeling panel and test predictions is the forecast origin; `TARGET_YEAR` is `YEAR + 1`. Historical changes in `basin_history.csv` end in the displayed year. `FORECAST_YEAR` labels the future target year.

## Results from the original project run

The supplied project README reported the following held-out results for forecast origins 2004–2024 (target years 2005–2025). These are historical results from the supplied run, not newly reproduced results from this revision.

| Metric vs. no-change baseline | Targets with at least 5 paired wells | All test rows |
|---|---:|---:|
| MAE reduction | 22% (95% basin-bootstrap interval: 10–32%) | 9% |
| RMSE reduction | 18% | approximately 0% |

The model improved MAE in 21 of 31 individually evaluated basins. Nominal 80% ranges contained 83% of held-out outcomes overall. Average annual rank correlation was 0.45 versus 0.38 for ranking by last year's change. GRACE and well-based trends showed little basin-level correspondence (Spearman rho 0.03). These results depend on the original data snapshot and settings; consult the regenerated evaluation files for the current run. The well-count grouping used for forecast-time reliability is based on prior-year paired wells, whereas the headline well-measured subset is defined by target-year paired wells.

## Dashboard

- **Map and forecast:** spatial patterns of predicted change, recent trends, latest levels, GRACE context and coverage filters.
- **Basin detail:** historical depth, paired annual changes, forecast ranges and basin-specific skill.
- **How good is the model?:** baseline comparisons, bootstrap uncertainty, coverage and basin-level errors.
- **Data and method:** data provenance, quality screening and downloadable basin summaries.

## Limitations and future work

Monitored wells are not a random sample of aquifers; basin averages can obscure local variation. Sparse monitoring and possible reporting lag in 2025 limit reliability. Five paired wells is a project screening threshold, not a hydrogeological confidence guarantee. Forecast depth change does not establish groundwater storage, water availability, depletion risk or recovery. The model does not include rainfall, pumping or land-use drivers. GRACE has a different spatial scale and measures a different quantity, and is not used as a model feature. Future work could incorporate these drivers, improve spatial sampling, test generalization across basins and obtain stakeholder feedback.

## Reproducibility and status

The dependency file specifies compatible version ranges, not a verified lockfile. Once the pipeline has run successfully in your environment, record the exact versions (`python -m pip freeze > requirements-lock.txt`) and data snapshot. Re-run all downstream stages after changing upstream data or methodology. The revised source package does not include raw inputs or generated outputs; a complete numerical reproduction requires those inputs.
