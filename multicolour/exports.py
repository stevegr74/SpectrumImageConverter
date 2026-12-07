"""Multicolour payload files, independent of conversion and filesystem writes."""
from .assets import viewer_assets
from .developer_pack import png_bytes, developer_pack
from .player import ATTRIBUTE_SIZE, make_snapshot

def export_files(screen, preview, fallback, fallback_preview, target='48k', settings=None):
    if len(screen) != 6144+ATTRIBUTE_SIZE or len(fallback) != 6912:
        raise ValueError('Invalid multicolour or fallback screen size')
    if preview.size != (256, 192) or fallback_preview.size != (256, 192):
        raise ValueError('Expected 256x192 native and fallback previews')
    bitmap, attributes = screen[:6144], screen[6144:]
    engine, viewer, _ = viewer_assets(target)
    return {
        '.sna': make_snapshot(bitmap, attributes, engine, viewer, target),
        '.ifl': bitmap+bytes(128)+attributes,
        '_preview.png': png_bytes(preview.resize((768, 576), resample=0)),
        '_fallback.scr': fallback,
        '_fallback_preview.png': png_bytes(fallback_preview.resize((768, 576), resample=0)),
        '_developer.zip': developer_pack(bitmap, attributes, fallback, preview, target, settings),
    }
