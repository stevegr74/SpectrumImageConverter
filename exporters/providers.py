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


def gigascreen_files(screen, preview, machine, context, fallback=None):
    from gigascreen import export_files
    return export_files(screen, preview, machine, context, fallback)


@dataclass(frozen=True)
class ExportProvider:
    files: Callable
    needs_fallback: bool = False

    targets: tuple = ('48k',)
    name: str = ''

    def validate(self, machine):
        if machine not in self.targets:
            raise ValueError((self.name or 'standard')+' supports '+', '.join(self.targets)+' PAL only')

    def suffix(self, machine):
        return '_'+self.name+'_'+machine if self.name else ''


EXPORTERS = {
    'standard': ExportProvider(standard_files),
    'gigascreen': ExportProvider(gigascreen_files, needs_fallback=True, targets=('128k',), name='gigascreen'),
    'multicolour': ExportProvider(multicolour_files, needs_fallback=True, targets=('48k','128k'), name='multicolour'),
}
