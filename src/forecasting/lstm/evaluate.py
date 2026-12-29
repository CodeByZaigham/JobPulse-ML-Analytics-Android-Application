"""Compare the frozen LSTM with saved forecasts on matching dates and segments."""
import json

import pandas as pd
import torch

from src.forecasting.data import KEYS, PREDICTIONS, load_examples
from src.forecasting.evaluate import paired_mae
from src.forecasting.lstm.model import OUTPUT, REPORT, encode, predict
from src.forecasting.lstm.predict import load_model
from src.forecasting.metrics import metrics, record


def align(frame, reference):
    """Guard against comparing predictions from different exports or splits."""
    index = [*KEYS, "vacancies"]
    output = frame[index].merge(reference, on=index, how="left", validate="one_to_one")
    if len(reference) != len(output) or output.isna().any().any():
        raise ValueError("Forecast rows do not match the reference keys and actuals")
    return output.drop(columns=index)


def run():
    torch.set_num_threads(2)
    model, meta = load_model()
    data = load_examples(include_test=True)
    test = data.loc[data.split == "test"].reset_index(drop=True)
    if (pd.Timestamp(meta["refit_through"]) >= test.date.min()
            or meta["refit_rows"] != len(data) - len(test)):
        raise ValueError("Check LSTM training and evaluation cutoffs")
    for split in ["validation", "test"]:
        frame = data.loc[data.split == split].reset_index(drop=True)
        reference = pd.read_parquet(PREDICTIONS / f"{split}.parquet")
        forecasts = align(frame, reference)
        if split == "validation":
            # Use predictions made before refitting on validation examples.
            prior = pd.read_parquet(OUTPUT / "selected_validation.parquet")
            forecasts["lstm"] = align(frame, prior)["lstm"]
        else:
            forecasts["lstm"] = predict(model, encode(frame, meta["segments"]))
        print(split)
        rows = record(frame, forecasts, OUTPUT, REPORT, split)

    intervals = [paired_mae(rows, name, challenger="lstm")
                 for name in ["random_forest", "weekday_median"]]
    (REPORT / "paired_mae.json").write_text(json.dumps(intervals, indent=2) + "\n")
    monthly = [{"month": month, "model": name, **metrics(group.vacancies, group[name])}
               for month, group in rows.groupby(rows.date.dt.strftime("%Y-%m"))
               for name in forecasts]
    pd.DataFrame(monthly).to_csv(REPORT / "test_by_month.csv", index=False, float_format="%.8f")
    print(intervals)


if __name__ == "__main__":
    run()
