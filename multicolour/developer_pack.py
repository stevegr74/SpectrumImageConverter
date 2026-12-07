"""Deterministic developer ZIP assembly and its format manifest."""
import hashlib
from io import BytesIO
import json
import zipfile
from .assets import BASE, viewer_assets
from .player import (ENGINE_ORIGIN, ENGINE_SIZE, VIEWER_ORIGIN, ATTRIBUTES_ORIGIN,
                     ATTRIBUTE_SIZE, STACK, initial_attributes, make_snapshot)

def png_bytes(image):
    buffer = BytesIO()
    image.save(buffer, format='PNG')
    return buffer.getvalue()

def developer_pack(bitmap, attributes, fallback, preview, target, settings=None):
    engine, viewer, api = viewer_assets(target)
    snapshot = make_snapshot(bitmap, attributes, engine, viewer, target)
    files = {
        'bitmap.bin': bitmap, 'attributes.bin': attributes,
        'initial_attributes.bin': initial_attributes(attributes),
        'image.ifl': bitmap+bytes(128)+attributes, 'fallback.scr': fallback,
        'preview.png': png_bytes(preview), 'picture.sna': snapshot,
        'engine.bin': engine, 'viewer.bin': viewer,
    }
    for name in ('nirvana_engine.asm', 'viewer.asm', 'example.asm', 'engine_symbols.inc'):
        files[name] = (BASE/'viewer'/name).read_text(encoding='utf-8').encode('utf-8')
    for name in ('build.py', 'player.py', 'DEVELOPER.md', 'LICENSE.md'):
        files[name] = (BASE/name).read_text(encoding='utf-8').encode('utf-8')
    files['NIRVANA_UPSTREAM_README.txt'] = (BASE/'vendor'/'upstream_readme.txt').read_text(encoding='utf-8').encode('utf-8')
    files['target.inc'] = ('TARGET_128 EQU '+str(int(target == '128k'))+'\n').encode()
    manifest = {
        'format': 'spectrum-image-converter/multicolour-8x2', 'version': 1,
        'target': target, 'timing': 'PAL', 'engine': 'NIRVANA+ by Einar Saukas',
        'canvas': [256, 192], 'active_area': [0, 8, 256, 184],
        'attribute_cell': [8, 2], 'attribute_order': '92 rows x 32 columns, row-major',
        'memory': {'bitmap': 0x4000, 'startup_attributes': 0x5800,
                   'viewer': VIEWER_ORIGIN, 'attributes': ATTRIBUTES_ORIGIN,
                   'dummy_tile': 48000, 'stack_top': STACK,
                   'engine': ENGINE_ORIGIN, 'engine_size': ENGINE_SIZE},
        'api': {key: value for key, value in api.items()
                if key in ('entry', 'idle', 'viewer_start', 'viewer_load_attributes',
                           'viewer_enable', 'viewer_stop')},
        'conversion': settings or {},
        'sha256': {name: hashlib.sha256(data).hexdigest() for name, data in files.items()},
    }
    files['manifest.json'] = (json.dumps(manifest, indent=2, sort_keys=True)+'\n').encode()
    output = BytesIO()
    with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, data in sorted(files.items()):
            record = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            record.compress_type = zipfile.ZIP_DEFLATED
            record.create_system = 3
            record.external_attr = 0o100644 << 16
            archive.writestr(record, data)
    return output.getvalue()
