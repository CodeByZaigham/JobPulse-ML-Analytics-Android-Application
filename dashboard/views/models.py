"""How the forecasting models were built and chosen."""
import hashlib

import pandas as pd
import streamlit as st

from jobpulse_ui import ROOT, charts, data, layout

FOLDS = {"2025-03-01": "Mar to Jul 2025", "2025-08-01": "Aug 2025 to Jan 2026",
         "2026-02-01": "Feb to Jun 2026"}
ensemble_meta = data.read_json("models/ensemble/metadata.json")

layout.header("Model development", "Every choice here was made on data before July 2026. "
                                   "The later months were kept for testing.")

baseline, forest, lstm, chosen, files = st.tabs(
    ["Baselines", "Random Forest", "LSTM", "Selection", "Published files"])

with baseline:
    st.write("Four rules with no training set the bar. Validation runs February to June 2026.")
    table = data.read_csv("forecasting/validation_metrics.csv")
    table = table[(table.segment_type == "all")].sort_values("mae")
    charts.bars(table.model.map(data.MODEL_LABELS), table.mae, fmt=".2f",
                highlight="Random Forest", x_title="Validation MAE (lower is better)",
                height=260)
    layout.table_view(table.drop(columns=["segment_type", "segment"]),
                      "validation_metrics.csv")

with forest:
    st.markdown("**Three feature sets, three expanding training windows**")
    rolling = data.read_csv("forecasting/rolling_validation.csv")
    variants = {"original": "Original", "calendar": "With calendar",
                "relative": "Calendar and relative volume"}
    wide = rolling.pivot(index="fold_start", columns="variant", values="mae")
    charts.columns([FOLDS.get(str(d), str(d)) for d in wide.index],
                   [(label, wide[key], None) for key, label in variants.items()],
                   y_title="MAE", fmt=".2f")
    layout.table_view(rolling, "rolling_validation.csv")
    st.markdown("**Initial search over 19 configurations**")
    trials = data.read_csv("forecasting/validation_trials.csv").sort_values("mae")
    layout.table(trials, "validation_trials.csv")
    st.markdown("**Feature importance of the Random Forest without posting history**")
    importance = data.read_csv("forecasting/feature_importance.csv")
    top = importance.nlargest(st.slider("Features shown", 5, 30, 15), "importance")
    charts.bars(top.feature, top.importance, fmt=".3f", x_title="Share of split improvement")
    st.caption("Importance is descriptive. Correlated lags share credit.")

with lstm:
    curves = data.read_csv("lstm/learning_curves.csv")
    design = st.segmented_control("Design", sorted(curves.design.unique()), default="direct",
                                  required=True, format_func=str.title,
                                  help="Direct predicts demand. Correction adjusts the "
                                       "median of the last four matching weekdays.")
    picked = curves[curves.design == design]
    for column, label in (("mae", "Validation MAE"), ("train_loss", "Training loss")):
        st.markdown(f"**{label} by epoch**")
        wide = picked.pivot(index="epoch", columns="first", values=column)
        charts.lines([{"x": wide.index, "y": wide[fold], "name": FOLDS.get(str(fold), str(fold))}
                      for fold in wide.columns], y_title=label, height=300)
    layout.table_view(data.read_csv("lstm/validation_folds.csv"), "validation_folds.csv")
    st.markdown("**Epoch choice for the updated LSTM pair** (pooled over the three windows)")
    pair = data.read_csv("ensemble/learning_curve.csv")
    charts.lines([{"x": pair.epoch, "y": pair.mae, "name": "MAE"},
                  {"x": pair.epoch, "y": pair.rmse, "name": "RMSE"}],
                 y_title="Vacancies", height=300)
    st.caption(f"Pooled RMSE was lowest at epoch {ensemble_meta['lstm_plus']['epochs']}, "
               "which was used for the final fit.")

with chosen:
    validation = data.read_csv("ensemble/validation.csv")
    pooled = validation[validation.period == "pooled"].drop(columns="period")
    names = {**data.MODELS, "original_mean": "Average of the two original models",
             "enriched_mean": "Average of the two updated models",
             "four_model_mean": "Average of all four"}
    ranked = pooled.sort_values("rmse")
    winner = names[ensemble_meta["selected"]]
    st.success(f"Selected on validation: **{winner}**")
    charts.bars(ranked.model.map(names), ranked.rmse, fmt=".2f", highlight=winner,
                x_title="Pooled validation RMSE", height=300)
    st.markdown("""
The rule was fixed before scoring the test months. A replacement had to:

1. lower pooled RMSE compared with the better original model,
2. beat that model's RMSE in at least two of the three windows, and
3. match or improve the best original pooled MAE.

The qualifying candidate with the lowest pooled RMSE won.
""")
    layout.table(ranked.assign(model=ranked.model.map(names)), "ensemble_validation.csv")

with files:
    st.write("The combined forecast is 50% Random Forest and 25% each of two LSTM fits. "
             "Each file is checked against the checksum recorded at training time.")

    def digest(path):
        return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None

    rows = []
    for name, weight in (("models/random_forest/rf_plus.joblib", "50%"),
                         ("models/lstm/lstm_plus_42.pt", "25%"),
                         ("models/lstm/lstm_plus_43.pt", "25%")):
        path = ROOT / name
        matches = digest(path) == ensemble_meta["sha256"].get(name)
        rows.append({"File": name, "Weight": weight,
                     "Size (MB)": round(path.stat().st_size / 1e6, 2) if path.is_file() else None,
                     "Checksum": "matches" if matches else "MISMATCH or missing"})
    st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
    left, right = st.columns(2)
    left.markdown("**Updated Random Forest settings**")
    left.json(ensemble_meta["rf_plus"])
    right.markdown("**Updated LSTM settings**")
    right.json(ensemble_meta["lstm_plus"])
    st.caption(f"Refitted on {ensemble_meta['refit_rows']:,} examples through "
               f"{ensemble_meta['refit_through']}. PyTorch {ensemble_meta['torch']}, "
               f"scikit-learn {ensemble_meta['sklearn']}.")
