"""Verified bundled engine and viewer assets."""
import hashlib
import json
from pathlib import Path
from functools import lru_cache

BASE = Path(__file__).resolve().parent

@lru_cache(maxsize=2)
def viewer_assets(target='48k'):
    if target not in ('48k', '128k'):
        raise ValueError('Supported multicolour targets are 48k PAL and 128k PAL')
    assets = json.loads((BASE/'assets.json').read_text())
    engine = bytes.fromhex(assets['engine']['hex'])
    viewer = bytes.fromhex(assets['viewers'][target]['hex'])
    for data, record in ((engine, assets['engine']), (viewer, assets['viewers'][target])):
        if hashlib.sha256(data).hexdigest() != record['sha256']:
            raise ValueError('Bundled multicolour viewer checksum mismatch; rebuild assets.json')
    return engine, viewer, assets['viewers'][target]['symbols']
