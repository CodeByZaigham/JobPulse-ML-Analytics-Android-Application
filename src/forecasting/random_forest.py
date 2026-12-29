"""Shared or per-view forests. Derive every predictor from a single known history."""
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder

from src.config import RANDOM_STATE
from src.features.prepare_demand import GROUP, HISTORY
from src.forecasting.baselines import SAME_WEEKDAY
from src.forecasting.calendar_features import calendar_features
from src.forecasting.data import INPUTS


def features(frame, variant="original"):
    x = frame[INPUTS].copy()
    if x.isna().any().any() or not np.isfinite(x[HISTORY]).all().all() or (x[HISTORY] < 0).any().any():
        raise ValueError("Invalid forecast inputs")
    if variant not in {"original", "calendar", "relative"}:
        raise ValueError(f"Unknown feature set {variant}")
    if variant != "original":
        x = pd.concat([x, calendar_features(x)], axis=1)
    if variant == "relative":
        # A single unusually large day affects only one of the four weeks.
        weekly = x[HISTORY[-28:]].to_numpy().reshape(len(x), 4, 7).mean(axis=2)
        x["local_scale"] = np.maximum(1., np.median(weekly, axis=1))
        x[HISTORY] = x[HISTORY].div(x.local_scale, axis=0)
    dates = x.pop("date").dt
    x["day_of_week"] = dates.day_of_week
    x["month"] = dates.month
    x["day_of_month"] = dates.day
    x["days_to_month_end"] = dates.days_in_month - dates.day
    for window in (7, 14):
        recent = x[HISTORY[-window:]]
        x[f"mean_{window}"] = recent.mean(axis=1)
        x[f"std_{window}"] = recent.std(axis=1)
    x["weekday_median"] = x[SAME_WEEKDAY].median(axis=1)
    x["weekday_mean"] = x[SAME_WEEKDAY].mean(axis=1)
    x["recent_change"] = np.log1p(x["mean_7"]) - np.log1p(x[HISTORY[-14:-7]].mean(axis=1))
    return x


def original_candidates():
    # Fixed search space. Compare the default forest against three capacity
    # settings, three target scales and two pooling choices on identical dates.
    yield dict(scope="shared", target="count", n_estimators=100, max_depth=None,
               min_samples_leaf=1, min_samples_split=2, max_features=1.0)
    for trees, depth, leaf, split, fraction in [
        (128, 12, 8, 20, .45), (192, 18, 4, 10, .75), (256, None, 2, 4, .55)
    ]:
        for scope in ("shared", "per_view"):
            for target in ("count", "log", "log_ratio"):
                yield dict(scope=scope, target=target, n_estimators=trees, max_depth=depth,
                           min_samples_leaf=leaf, min_samples_split=split, max_features=fraction)


def _groups(x, scope):
    if scope == "shared":
        yield "all", x
    elif scope == "per_view":
        yield from x.groupby("segment_type", observed=True)
    else:
        raise ValueError(f"Unknown scope {scope}")


def candidates():
    """Keep the original winner's capacity fixed. Vary only feature treatment."""
    previous = dict(scope="shared", target="log", n_estimators=128, max_depth=12,
                    min_samples_leaf=8, min_samples_split=20, max_features=.45)
    for variant in ("original", "calendar", "relative"):
        yield {**previous, "variant": variant}


def _with_extra(x, extra):
    if extra is None:
        return x
    if not extra.index.equals(x.index) or not np.isfinite(extra.to_numpy()).all():
        raise ValueError("Extra predictors must be finite and aligned")
    return pd.concat([x, extra], axis=1, verify_integrity=True)


def fit(frame, config, jobs=3, *, extra=None):
    params = config.copy()
    x = _with_extra(features(frame, params.pop("variant", "original")), extra)
    y = frame["vacancies"].astype(float)
    if "local_scale" in x:
        y = y / x.local_scale
    scope, target = params.pop("scope"), params.pop("target")
    if target == "log":
        y = np.log1p(y)
    elif target == "log_ratio":
        y = np.log1p(y) - np.log1p(x["weekday_median"])
    elif target != "count":
        raise ValueError(f"Unknown target {target}")
    estimators = {}
    for key, subset in _groups(x, scope):
        encoder = ColumnTransformer([("series", OneHotEncoder(sparse_output=False), GROUP)],
                                    remainder="passthrough", verbose_feature_names_out=False)
        forest = RandomForestRegressor(random_state=RANDOM_STATE, n_jobs=jobs, **params)
        estimators[key] = make_pipeline(encoder, forest).fit(subset, y.loc[subset.index])
    return {"config": config, "estimators": estimators}


def predict(model, frame, *, extra=None):
    config = model["config"]
    x = _with_extra(features(frame, config.get("variant", "original")), extra)
    result = pd.Series(index=x.index, dtype="float64")
    for key, subset in _groups(x, config["scope"]):
        result.loc[subset.index] = model["estimators"][key].predict(subset)
    if config["target"] == "log_ratio":
        result += np.log1p(x["weekday_median"])
    if config["target"] != "count":
        result = np.expm1(result)
    if "local_scale" in x:
        result *= x.local_scale
    if not np.isfinite(result).all():
        raise ValueError("Non-finite forecast")
    return result.clip(lower=0)


def importances(model):
    rows = []
    for key, pipeline in model["estimators"].items():
        rows.extend({"forest": key, "feature": name, "importance": value}
                    for name, value in zip(pipeline[0].get_feature_names_out(),
                                           pipeline[-1].feature_importances_, strict=True))
    return pd.DataFrame(rows).sort_values(["forest", "importance"], ascending=[True, False])
