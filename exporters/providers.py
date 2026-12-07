"""Export providers create payloads; application code alone writes files."""
from dataclasses import dataclass
from typing import Callable
from spectrum.encoding import make_sna
from multicolour import png_bytes


def standard_files(screen, preview, machine, context, fallback=None):
    return {'.scr': screen, '.sna': make_sna(screen),
            '_preview.png': png_bytes(preview.resize((768, 576), resample=0))}


def multicolour_files(screen, preview, machine, context, fallback=None):
    from multicolour import export_files
    if fallback is None:
        raise ValueError('Raster export needs a separately rendered standard fallback')
    return export_files(screen, preview, *fallback, machine, context)


@dataclass(frozen=True)
class ExportProvider:
    files: Callable
    needs_fallback: bool = False

    def validate(self, machine):
        if machine not in ('48k', '128k') or (not self.needs_fallback and machine != '48k'):
            raise ValueError('Standard snapshots use 48k; multicolour supports 48k or 128k PAL')

    def suffix(self, machine):
        return '_multicolour_' + machine if self.needs_fallback else ''


EXPORTERS = {
    'standard': ExportProvider(standard_files),
    'multicolour': ExportProvider(multicolour_files, needs_fallback=True),
}
