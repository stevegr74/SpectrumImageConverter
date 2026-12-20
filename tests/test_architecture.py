"""Regression checks captured from main e488131 before the modular refactor."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tests.synthetic import synthetic_image
import spectrum_converter as converter


class ArchitectureTests(unittest.TestCase):
    def test_48_manual_frozen_conversion_cases(self):
        cases = json.loads((Path(__file__).parent/'fixtures/conversion_hashes.json').read_text())
        source = synthetic_image()
        for case in cases:
            with self.subTest(case=case):
                image = converter.prepare_source_image(source, case['mode'], case['fit'], 1,
                                                       None, case['look'], case['display'])
                screen, preview = converter.render_prepared(image, case['mode'], case['dither'],
                                                           case['strength'], case['look'], case['display'])
                self.assertEqual(hashlib.sha256(screen).hexdigest(), case['screen_sha256'])
                self.assertEqual(hashlib.sha256(preview.tobytes()).hexdigest(), case['preview_sha256'])

    def test_cli_import_does_not_need_tkinter(self):
        script = """import sys
sys.modules['tkinter'] = None
import spectrum_converter
assert 'PIL.ImageTk' not in sys.modules
assert 'presentation.gui' not in sys.modules
assert spectrum_converter.main(['--help']) is None
"""
        result = subprocess.run([sys.executable, '-c', script], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('--display', result.stdout)

    def test_export_provider_is_replaceable(self):
        from exporters.providers import EXPORTERS, ExportProvider
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            source = folder/'generated.png'
            synthetic_image().save(source)
            calls = []
            def fake(screen, preview, machine, context, fallback):
                calls.append((len(screen), context['mode'], fallback))
                return {'.example': b'fake export'}
            with patch.dict(EXPORTERS, standard=ExportProvider(fake)):
                result = converter.convert(source, folder/'output', mode='color', dither='None',display_mode='standard')
            self.assertEqual(calls, [(6912, 'color', None)])
            self.assertEqual(result[0].read_bytes(), b'fake export')

    def test_strategy_is_replaceable(self):
        from application.conversion import STRATEGIES, ConversionStrategy
        source = synthetic_image()
        with patch.dict(STRATEGIES, demo=ConversionStrategy(lambda *args: source,
                                                         lambda *args: (b'demo', source))):
            image = converter.prepare_source_image(source, 'demo', 'crop', 1, None, 'photo')
            self.assertEqual(converter.render_prepared(image, 'demo', 'None', 1), (b'demo', source))
