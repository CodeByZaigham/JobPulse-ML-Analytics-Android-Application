import numpy as np
import pandas as pd
import pytest

torch = pytest.importorskip("torch", reason="LSTM uses the optional CPU environment")

from src.features.prepare_demand import HISTORY
from src.forecasting.data import KEYS, windows
from src.forecasting.evaluate import paired_mae
from src.forecasting.lstm.evaluate import align
from src.forecasting.lstm.model import VacancyLSTM, encode, predict, vocabulary
from src.forecasting.lstm.predict import next_day
from src.forecasting.lstm.train import Fit, configure, folds


@pytest.fixture
def panel():
    return pd.concat([pd.DataFrame({"date": pd.date_range("2025-06-01", periods=65),
                                   "segment_type": kind, "segment": segment,
                                   "vacancies": np.arange(65) + offset})
                      for kind, segment, offset in [("province", "Ontario", 0),
                                                   ("occupation", "Health", 100)]],
                     ignore_index=True).sample(frac=1, random_state=1)


def test_sequence_order_calendar_and_scale(panel):
    rows = windows(panel)
    batch = encode(rows, vocabulary(rows))
    assert batch.sequence.shape == (70, 30, 6)
    i = rows.index[(rows.segment == "Ontario") & (rows.date == "2025-07-01")][0]
    np.testing.assert_allclose(torch.expm1(batch.sequence[i, :, 0]) * batch.scale[i],
                               np.arange(30), atol=1e-5)
    assert batch.scale[i].item() == 15.5
    assert batch.context[i, 7].item() == 1.  # Canada Day
    np.testing.assert_array_equal(np.flatnonzero(batch.sequence[i, :, 4]), [2, 9, 16, 23])
    assert torch.expm1(batch.context[i, -1]).item() == pytest.approx(12.5 / 15.5)
    assert batch.sequence[i+1, -1, -1].item() == 1.  # Yesterday was Canada Day.


def test_no_target_or_cross_window_leakage(panel):
    rows = windows(panel)
    segments = vocabulary(rows)
    batch = encode(rows, segments)
    changed = rows.assign(vacancies=1e6, postings=1e6, vacancies_mean_7=1e6)
    replay = encode(changed.iloc[[3]], segments)
    for a, b in zip(batch, replay):
        torch.testing.assert_close(a[3], b[0])
    changed.loc[3, HISTORY[-1]] = -1
    with pytest.raises(ValueError, match="non-negative"):
        encode(changed, segments)
    with pytest.raises(ValueError, match="Unknown segment"):
        encode(rows, segments[:1])


@pytest.mark.parametrize("residual", [False, True])
def test_trained_lstm_batch_and_next_day_replay(panel, residual):
    configure()
    frame = windows(panel)
    segments = vocabulary(frame)
    encoded = encode(frame, segments)
    y = torch.tensor(frame.vacancies.to_numpy(), dtype=torch.float32)
    train = np.flatnonzero(frame.date < frame.date.max())
    fit = Fit(encoded.subset(train), y[train], segments, dict(residual=residual))
    initial = fit.model.memory.weight_ih_l0.detach().clone()
    assert np.isfinite(fit.epoch(1))
    assert not torch.equal(initial, fit.model.memory.weight_ih_l0)
    forecast = predict(fit.model, encoded)
    assert np.isfinite(forecast).all() and (forecast >= 0).all()
    meta = {"segments": segments, "refit_through": str(frame.date.iloc[train].max().date())}
    last = next_day(panel.loc[panel.date < panel.date.max()], fit.model, meta)
    np.testing.assert_allclose(last.lstm, forecast[frame.date == frame.date.max()], atol=1e-4)
    with pytest.raises(ValueError, match="predates"):
        next_day(panel, fit.model, {**meta, "refit_through": "2026-01-01"})


def test_sparse_series_stable(panel):
    frame = windows(panel)
    frame[HISTORY] = 0.
    frame.loc[0, HISTORY[-1]] = 20000.
    inputs = encode(frame, vocabulary(frame))
    assert (inputs.scale == 1).all()
    assert torch.isfinite(inputs.sequence).all()


def test_folds_never_touch_test():
    daily = pd.DataFrame({"date": pd.date_range("2024-01-01", "2026-06-30")})
    splits = list(folds(daily))
    assert len(splits) == 3
    for train, valid in splits:
        assert daily.date.iloc[train].max() < daily.date.iloc[valid].min()
    assert splits[-1][1][-1] == len(daily) - 1
    daily.loc[len(daily)] = [pd.Timestamp("2026-07-01")]
    with pytest.raises(ValueError, match="forbidden"):
        list(folds(daily))


def test_alignment_and_metric_direction(panel):
    ref = panel.assign(lstm=panel.vacancies + 1, random_forest=panel.vacancies + 3)
    aligned = align(panel, ref.sort_values(KEYS))
    np.testing.assert_array_equal(aligned.lstm, panel.vacancies + 1)
    with pytest.raises(ValueError):
        align(panel, ref.iloc[:-1])
    assert paired_mae(ref, "random_forest", challenger="lstm", draws=25)["mae_reduction"] == 2


def test_displayed_gates_reconstruct_actual_pytorch_memory(panel):
    from src.forecasting.lstm.explain import trace

    configure()
    rows = windows(panel)
    inputs = encode(rows, vocabulary(rows))
    network = VacancyLSTM(2).eval()
    signals = trace(network, inputs)
    assert signals.shape == (len(rows), 30, 24, 6)
    forget, update, candidate, output, memory, hidden = np.moveaxis(signals, -1, 0)
    previous = np.zeros_like(memory)
    previous[:, 1:] = memory[:, :-1]
    np.testing.assert_allclose(memory, previous * forget + update * candidate, atol=1e-6)
    np.testing.assert_allclose(hidden, output * np.tanh(memory), atol=1e-6)
    with torch.inference_mode():
        expected = network.memory(inputs.sequence)[0].numpy()
    np.testing.assert_allclose(expected, hidden, atol=1e-5)
