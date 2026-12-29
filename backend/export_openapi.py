"""Export the API contract without loading the dataset or running the HTTP server."""
import json
from pathlib import Path

from backend.app.main import app

SCHEMA = Path(__file__).with_name("openapi.json")


if __name__ == "__main__":
    SCHEMA.write_text(json.dumps(app.openapi(), ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
