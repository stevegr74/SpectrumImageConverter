from pathlib import Path
import struct
import tempfile
import unittest
import zipfile
import json

from PIL import Image, ImageChops, ImageStat
import spectrum_converter as converter
from multicolour import export_files, viewer_assets
from multicolour.player import make_snapshot


def test_picture():
    """Original synthetic test card: four different pairs within an 8x8 cell."""
    image = Image.new('RGB', (256, 184))
    pixels = image.load()
    for y in range(184):
        for x in range(256):
            row, column = y//2, x//8
            bright = (row+column) % 2
            ink = (row+column) % 8
            paper = (row//3+column*3+1) % 8
            colour = ink if (x+y) % 2 else paper
            pixels[x, y] = converter.PALETTE[colour+8*bright]
    return image


class MulticolourTests(unittest.TestCase):
    def test_bundled_sources_match_compiled_asset_manifest(self):
        import hashlib
        folder = Path(converter.__file__).parent/'multicolour'
        assets = json.loads((folder/'assets.json').read_text())
        for name, digest in assets['source_sha256'].items():
            self.assertEqual(hashlib.sha256((folder/'viewer'/name).read_text().encode()).hexdigest(), digest)

    def test_native_conversion_reproduces_8x2_card(self):
        source = test_picture()
        prepared = converter.prepare_source_image(source, 'color', 'stretch', 1, None,
                                                   'photo', 'multicolour')
        screen, preview = converter.render_prepared(prepared, 'color', 'None', 1,
                                                    display_mode='multicolour')
        self.assertEqual(len(screen), 9088)
        self.assertEqual(preview.crop((0, 8, 256, 192)).tobytes(), source.tobytes())
        self.assertEqual(set(preview.crop((0, 0, 256, 8)).get_flattened_data()), {(0, 0, 0)})
        self.assertTrue(all(attribute < 128 for attribute in screen[6144:]))
        for y in range(8, 192):
            for x in range(256):
                attribute = screen[6144+((y-8)//2)*32+x//8]
                bit = screen[converter.spectrum_offset(x//8, y)] & (128 >> (x % 8))
                colour = (attribute & 7) if bit else (attribute >> 3) & 7
                self.assertEqual(preview.getpixel((x, y)),
                                 converter.PALETTE[colour+(8 if attribute & 64 else 0)])
        _, fallback = converter.convert_color(prepared, 'None', 1)
        self.assertGreater(sum(ImageStat.Stat(ImageChops.difference(fallback, preview)).mean), 0)

    def test_raster_portrait_dither_quality_and_legal_pixels(self):
        # Synthetic tone/colour ramps expose short-cell diffusion bias.
        source = Image.new('RGB', (256, 192))
        pixels = source.load()
        for y in range(8, 192):
            for x in range(256):
                pixels[x, y] = (40+x*180//255, 35+x*150//255, 30+x*110//255)
        candidates = []
        for method in ('Floyd-Steinberg', 'Bayer 4x4'):
            candidate = converter.convert_color(source, method, 1, mixture=1,
                                               chroma_penalty=.04, serpentine=True,
                                               cell_height=2, y_start=8)
            candidates.append((converter.portrait_accuracy_score(source, candidate[1]), method, candidate))
        score, method, (expected, expected_preview) = min(candidates, key=lambda row: row[0])
        screen, preview = converter.convert_multicolour_portrait(source)
        self.assertEqual(screen, expected)
        self.assertEqual(preview.tobytes(), expected_preview.tobytes())
        self.assertEqual(preview.info['multicolour_dither'], method)
        self.assertLess(score, 12)
        for _, _, (data, rendered) in candidates:
            for y in range(8, 192):
                for x in range(256):
                    attr = data[6144+((y-8)//2)*32+x//8]
                    bit = data[converter.spectrum_offset(x//8, y)] & (128 >> (x % 8))
                    colour = (attr & 7) if bit else ((attr >> 3) & 7)
                    self.assertEqual(rendered.getpixel((x, y)), converter.PALETTE[colour+(8 if attr & 64 else 0)])

    def test_snapshot_machine_layouts(self):
        bitmap, attributes = bytes(6144), bytes([0x47])*2944
        for target, size in (('48k', 49179), ('128k', 131103)):
            engine, viewer, symbols = viewer_assets(target)
            snapshot = make_snapshot(bitmap, attributes, engine, viewer, target)
            self.assertEqual(len(snapshot), size)
            ram = snapshot[27:49179]
            self.assertEqual(ram[0x6000:0x6B80], attributes)
            self.assertEqual(ram[56323-16384:56323-16384+9055], engine)
            self.assertEqual(ram[0x4000:0x4000+len(viewer)], viewer)
            self.assertEqual(symbols['entry'], 0x8000)
            if target == '48k':
                self.assertEqual(struct.unpack('<H', snapshot[23:25])[0], 0xBFFE)
                self.assertEqual(ram[0x7FFE:0x8000], b'\x00\x80')
            else:
                self.assertEqual(snapshot[49179:49183], b'\x00\x80\x10\x00')
            self.assertTrue(all(value == 0 for value in ram[0x7B80:0x7BB0]))

    def test_export_pack_determinism_and_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root/'generated.png'
            test_picture().save(source)
            for target in ('48k', '128k'):
                paths = converter.convert(source, root/target, 'color', 'stretch',
                                          dither='None', display_mode='multicolour', machine=target)
                first = {path.name: path.read_bytes() for path in paths}
                self.assertEqual(len(first), 6)
                second = converter.convert(source, root/target, 'color', 'stretch',
                                           dither='None', display_mode='multicolour', machine=target)
                self.assertEqual(first, {path.name: path.read_bytes() for path in second})
                archive = next(path for path in paths if path.suffix == '.zip')
                with zipfile.ZipFile(archive) as pack:
                    manifest = json.loads(pack.read('manifest.json'))
                    self.assertEqual(manifest['target'], target)
                    self.assertEqual(manifest['active_area'], [0, 8, 256, 184])
                    self.assertEqual(len(pack.read('image.ifl')), 9216)
                    self.assertEqual(len(pack.read('attributes.bin')), 2944)
                    self.assertEqual(pack.read('picture.sna'), next(p for p in paths if p.suffix == '.sna').read_bytes())
                    import hashlib
                    for name, digest in manifest['sha256'].items():
                        self.assertEqual(hashlib.sha256(pack.read(name)).hexdigest(), digest, name)
                    self.assertTrue({'viewer.asm', 'nirvana_engine.asm', 'build.py', 'player.py',
                                     'example.asm', 'DEVELOPER.md', 'LICENSE.md'} <= set(pack.namelist()))
                    self.assertTrue(all(info.date_time == (1980, 1, 1, 0, 0, 0) for info in pack.infolist()))

    def test_portrait_looks_and_automatic_use_multicolour(self):
        source = Image.new('RGB', (64, 96), (180, 150, 120))
        for look in converter.PORTRAIT_PRESETS:
            prepared = converter.prepare_portrait(source, preset=look, display_mode='multicolour')
            screen, preview = converter.convert_portrait(prepared, look, 'multicolour')
            self.assertEqual(len(screen), 9088, look)
            self.assertEqual(preview.size, (256, 192))
            self.assertEqual(set(preview.crop((0, 0, 256, 8)).get_flattened_data()), {(0, 0, 0)})
            if look == 'auto':
                scores = prepared.info['portrait_scores']
                self.assertEqual(scores[prepared.info['portrait_choice']], min(scores.values()))
        self.assertGreaterEqual(converter.automatic_portrait_cached.cache_info().currsize, 1)

    def test_automatic_cache_is_display_specific(self):
        source = Image.new('RGB', (40, 60), (170, 140, 110))
        standard = converter.prepare_portrait(source, preset='auto')
        native = converter.prepare_portrait(source, preset='auto', display_mode='multicolour')
        self.assertEqual(len(converter.convert_portrait(standard, 'auto')[0]), 6912)
        self.assertEqual(len(converter.convert_portrait(native, 'auto', 'multicolour')[0]), 9088)
        with self.assertRaises(ValueError):
            converter.convert_portrait(standard, 'auto', 'multicolour')

    def test_framing_and_monochrome(self):
        source = Image.new('RGB', (80, 120), (200, 150, 100))
        for fit in ('crop', 'contain', 'stretch'):
            for mode in ('color', 'mono', 'portrait'):
                image = converter.prepare_source_image(source, mode, fit, 1, None, 'photo', 'multicolour')
                screen, preview = converter.render_prepared(image, mode, 'Atkinson', 1, 'photo', 'multicolour')
                self.assertEqual(len(screen), 9088)
                if fit == 'contain':
                    self.assertEqual(preview.getpixel((0, 40)), (0, 0, 0))

    def test_invalid_asset_contracts(self):
        engine, viewer, _ = viewer_assets()
        with self.assertRaises(ValueError):
            make_snapshot(bytes(6144), bytes([128])*2944, engine, viewer)
        with self.assertRaises(ValueError):
            make_snapshot(bytes([255])*6144, bytes(2944), engine, viewer)
        with self.assertRaises(ValueError):
            viewer_assets('pentagon')
        with self.assertRaises(ValueError):
            converter.display_size('not-a-display')
        with self.assertRaises(ValueError):
            converter.convert_color(Image.new('RGB', (256, 192)), cell_height=3)


if __name__ == '__main__':
    unittest.main()
