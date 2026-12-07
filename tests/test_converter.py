import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image
import spectrum_converter as converter


class ConverterTests(unittest.TestCase):
    def test_snapshot_stack_and_screen(self):
        screen = bytes(6912)
        snapshot = converter.make_sna(screen)
        self.assertEqual(len(snapshot), 49179)
        self.assertEqual(snapshot[27:6939], screen)
        self.assertEqual(int.from_bytes(snapshot[23:25], 'little'), 0xFF00)
        self.assertEqual(snapshot[27+0xFF00-0x4000:27+0xFF02-0x4000], b'\x00\x80')

    def test_studio_preview_matches_screen(self):
        image = Image.new('RGB', (256, 192), (180, 145, 115))
        screen, preview = converter.convert_portrait(
            converter.prepare_portrait(image, preset='studio'), 'studio')
        self.assertEqual(len(screen), 6912)
        self.assertTrue(all(attribute < 128 for attribute in screen[6144:]))
        for y in range(192):
            for x in range(256):
                attribute = screen[6144+(y//8)*32+x//8]
                bit = screen[converter.spectrum_offset(x//8, y)] & (128 >> (x%8))
                colour = (attribute & 7) if bit else ((attribute >> 3) & 7)
                colour += 8 if attribute & 64 else 0
                self.assertEqual(preview.getpixel((x, y)), converter.PALETTE[colour])

    def test_manual_selection_rejects_removed_automatic_mode(self):
        image = Image.new('RGB',(256,192),(170,150,120))
        self.assertNotIn('auto',converter.PORTRAIT_PRESETS)
        with self.assertRaises(ValueError):
            converter.prepare_portrait(image,preset='auto')
        prepared = converter.prepare_portrait(image,preset='photo')
        self.assertNotIn('_automatic_render',prepared.info)
        first = converter.convert_portrait(prepared,'photo')[0]
        self.assertEqual(first,converter.convert_portrait(prepared,'photo')[0])

    def test_folder_settings_are_portable(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            (base/'Input').mkdir()
            (base/'Output').mkdir()
            converter.save_folder_locations(base/'Input', base/'Output', base)
            saved = json.loads((base/'converter_settings.json').read_text())
            self.assertEqual(saved, {'input_dir': 'Input', 'output_dir': 'Output'})
            self.assertEqual(converter.load_folder_locations(base),
                             {'input_dir': base/'Input', 'output_dir': base/'Output'})

    def test_exact_comparison_has_zero_error(self):
        image = Image.new('RGB', (256, 192), (125, 135, 145))
        self.assertEqual(converter.portrait_accuracy_score(image, image), 0)


if __name__ == '__main__':
    unittest.main()
