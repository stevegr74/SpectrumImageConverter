"""Portable folder preferences."""
import json
from pathlib import Path


def load_folder_locations(app_dir=None):
    base = Path(app_dir) if app_dir is not None else Path(__file__).resolve().parents[1]
    defaults = {'input_dir': base/'Input', 'output_dir': base/'Output'}
    try:
        data = json.loads((base/'converter_settings.json').read_text(encoding='utf-8'))
        if not isinstance(data, dict):
            data = {}
    except (OSError, ValueError):
        data = {}
    locations = {}
    for key, fallback in defaults.items():
        value = data.get(key)
        candidate = Path(value) if isinstance(value, str) and value.strip() else fallback
        if not candidate.is_absolute():
            candidate = base/candidate
        locations[key] = candidate if candidate.is_dir() else fallback if fallback.is_dir() else base
    return locations


def save_folder_locations(input_dir, output_dir, app_dir=None):
    base = (Path(app_dir) if app_dir is not None else Path(__file__).resolve().parents[1]).resolve()
    data = {}
    for key, value in (('input_dir', input_dir), ('output_dir', output_dir)):
        location = Path(value).resolve()
        try:
            data[key] = str(location.relative_to(base))
        except ValueError:
            data[key] = str(location)
    target = base/'converter_settings.json'
    temporary = base/'converter_settings.json.tmp'
    temporary.write_text(json.dumps(data, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')
    temporary.replace(target)
