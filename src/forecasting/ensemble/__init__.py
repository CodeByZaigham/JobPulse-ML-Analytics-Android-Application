"""Evaluate fixed forecast combinations separately from the original checkpoints."""
from src.config import REPORTS_DIR, ROOT
from src.forecasting.data import PREDICTIONS

OUTPUT = PREDICTIONS / "ensemble"
REPORT = REPORTS_DIR / "ensemble"
MODELS = ROOT / "models" / "ensemble"
RF_PLUS = ROOT / "models" / "random_forest" / "rf_plus.joblib"


def lstm_plus_path(seed: int):
    return ROOT / "models" / "lstm" / f"lstm_plus_{int(seed)}.pt"
