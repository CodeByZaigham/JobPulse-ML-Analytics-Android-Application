"""Evaluate fixed forecast combinations separately from the original checkpoints."""
from src.config import REPORTS_DIR, ROOT
from src.forecasting.data import PREDICTIONS

OUTPUT = PREDICTIONS / "ensemble"
REPORT = REPORTS_DIR / "ensemble"
MODELS = ROOT / "models" / "ensemble"
