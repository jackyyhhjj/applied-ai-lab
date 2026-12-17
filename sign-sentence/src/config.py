from pathlib import Path

import yaml


def load_config(path="config.yaml"):
    path = Path(path)
    if not path.is_absolute() and not path.exists():
        alt = Path(__file__).resolve().parents[1] / path
        if alt.exists():
            path = alt
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)
