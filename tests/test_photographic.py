import json
from pathlib import Path
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr
from io import StringIO
from dataclasses import replace

from PIL import Image
import spectrum_converter as converter
from processing.photo import PhotoOptions, prepare_photo
from processing.perceptual import rgb_to_lab, delta_e_2000, linear_channel, srgb_channel
from strategies.photographic import render_photographic, candidates, subcell_candidates, palette_pairs
from tests.synthetic import synthetic_image


class PhotographicTests(unittest.TestCase):
    def test_ciede2000_published_34_cases(self):
        rows = (Path(__file__).parent/'fixtures/ciede2000.txt').read_text().strip().splitlines()
        self.assertEqual(len(rows), 34)
        for row in rows:
            values = list(map(float, row.split()))
            with self.subTest(values=values):
                self.assertAlmostEqual(delta_e_2000(values[:3], values[3:6]), values[6], delta=.0001)
                self.assertAlmostEqual(delta_e_2000(values[3:6], values[:3]), values[6], delta=.0001)

    def test_srgb_lab_reference_and_roundtrip(self):
        for rgb, expected in [((0,0,0),(0,0,0)), ((255,255,255),(100,0,0)),
                               ((255,0,0),(53.2408,80.0925,67.2032))]:
            for actual, value in zip(rgb_to_lab(rgb), expected):
                self.assertAlmostEqual(actual, value, delta=.0002)
        for value in (0, .001, .04, .2, .5, 1):
            self.assertAlmostEqual(srgb_channel(linear_channel(value)), value, places=10)

    def test_settings_validation(self):
        for kwargs in ({'metric':'xyz'}, {'palette_algorithm':'unknown'}, {'detail':float('nan')}, {'detail':3},
                       {'focus_box':(10,10,2,2)}, {'focus_box':(-1,0,10,10)}):
            with self.assertRaises(ValueError):
                PhotoOptions(**kwargs)
        self.assertEqual(PhotoOptions(focus_box=[1,2,20,30]).focus_box, (1,2,20,30))
        self.assertEqual(PhotoOptions().palette_algorithm, 'existing')

    def test_subcell_matches_original_raster_experiment(self):
        colours = tuple((40+x*23, 25+y*70+x*8, 15+x*9) for y in range(2) for x in range(8))
        pool, mean = candidates(colours, 'lab', False, False)
        patches = [rgb_to_lab(tuple(round(sum(colours[i][k] for i in group)/4) for k in range(3)))
                   for group in ((0,1,8,9),(2,3,10,11),(4,5,12,13),(6,7,14,15))]
        expected = []
        for _, index in pool:
            mixes = palette_pairs(False)[index][4]
            cost = sum(min(delta_e_2000(lab,m[1])**2 for m in mixes) for lab in patches)/4
            expected.append((cost,index))
        self.assertEqual(subcell_candidates(colours,'lab',False,False), (tuple(sorted(expected)),mean))

    def test_preprocessing_is_reversible_and_masked(self):
        image = synthetic_image().resize((256,192))
        original = image.tobytes()
        unchanged = prepare_photo(image, PhotoOptions(denoise=False, detail=0))
        self.assertEqual(unchanged.tobytes(), original)
        mask = Image.new('L', image.size, 255)
        mask.paste(0, (0,0,256,8))
        prepared = prepare_photo(image, PhotoOptions(focus_box=(60,30,180,130)), mask)
        self.assertEqual(set(prepared.crop((0,0,256,8)).get_flattened_data()), {(0,0,0)})
        self.assertEqual(image.tobytes(), original)

    def test_options_and_geometry_produce_legal_deterministic_screens(self):
        source = synthetic_image()
        baseline = PhotoOptions()
        options = [baseline, replace(baseline, metric='rgb'), replace(baseline, edge_aware=False),
                   replace(baseline, denoise=False, detail=0), replace(baseline, neighbourhood=False),
                   replace(baseline, focus_box=(60,30,180,150)), replace(baseline, linear_light=True),
                   replace(baseline, palette_algorithm='subcell'),
                   replace(baseline, palette_algorithm='subcell', metric='rgb')]
        hashes = set()
        for display in ('standard', 'multicolour'):
            for settings in options:
                prepared = converter.prepare_portrait(source, preset='perceptual', display_mode=display,
                                                        photo_options=settings)
                data, preview = converter.convert_portrait(prepared, 'perceptual', display)
                self.assertEqual(len(data), 6912 if display=='standard' else 9088)
                top, height = (0,8) if display=='standard' else (8,2)
                for y in range(top,192):
                    for x in range(256):
                        attr = data[6144+((y-top)//height)*32+x//8]
                        self.assertLess(attr, 128)
                        bit = data[converter.spectrum_offset(x//8,y)] & (128 >> (x%8))
                        colour = (attr&7) if bit else ((attr>>3)&7)
                        self.assertEqual(preview.getpixel((x,y)), converter.PALETTE[colour+(8 if attr&64 else 0)])
                hashes.add(data)
                again = converter.convert_portrait(prepared, 'perceptual', display)
                self.assertEqual(data, again[0])
                self.assertEqual(preview.tobytes(), again[1].tobytes())
        self.assertGreater(len(hashes), 6)

    def test_preview_export_settings_and_pack_agree(self):
        settings = PhotoOptions(focus_box=(50,30,180,140), linear_light=True, palette_algorithm='subcell')
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            source = folder/'synthetic.png'
            synthetic_image().save(source)
            prepared = converter.prepare_portrait(synthetic_image(), preset='perceptual',
                display_mode='multicolour', photo_options=settings)
            data, preview = converter.convert_portrait(prepared,'perceptual','multicolour')
            files = converter.convert(source, folder/'exports', mode='portrait', portrait_preset='perceptual',
                                       display_mode='multicolour', machine='128k', photo_options=settings)
            self.assertTrue(all('_perceptual_subcell_' in path.name for path in files))
            with zipfile.ZipFile(next(p for p in files if p.suffix=='.zip')) as archive:
                manifest = json.loads(archive.read('manifest.json'))
                self.assertEqual(manifest['conversion']['photo_options']['focus_box'], list(settings.focus_box))
                self.assertTrue(manifest['conversion']['photo_options']['linear_light'])
                self.assertEqual(manifest['conversion']['photo_options']['palette_algorithm'], 'subcell')
                self.assertEqual(archive.read('bitmap.bin')+archive.read('attributes.bin'), data)
            with Image.open(next(p for p in files if p.name.endswith('_preview.png') and '_fallback_' not in p.name)) as exported:
                self.assertEqual(exported.resize((256,192),Image.Resampling.NEAREST).tobytes(), preview.tobytes())

    def test_unused_photo_cli_options_are_rejected(self):
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as failure:
            converter.main(['--photo-no-edge', 'unused.png'])
        self.assertEqual(failure.exception.code, 2)
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as failure:
            converter.main(['--photo-algorithm', 'subcell', 'unused.png'])
        self.assertEqual(failure.exception.code, 2)

    def test_cli_passes_selected_palette_algorithm(self):
        from unittest.mock import patch
        with patch.object(converter, 'convert', return_value=[]) as export:
            self.assertEqual(converter.main(['unused.png', '--mode', 'portrait',
                '--portrait-preset', 'perceptual', '--photo-algorithm', 'subcell']), 0)
        self.assertEqual(export.call_args.kwargs['photo_options'].palette_algorithm, 'subcell')
        self.assertFalse(export.call_args.kwargs['automatic'])
