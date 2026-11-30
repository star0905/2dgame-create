"""Load editable game content stored beside the Python modules."""
import json
from pathlib import Path


DATA_DIR = Path(__file__).resolve().parent / 'data'


def load_json(filename):
    path = DATA_DIR / filename
    value = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(value, dict):
        raise ValueError(f'{path} must contain a JSON object')
    return value
