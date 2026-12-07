"""Windows GUI integration using generated pixels and temporary output only."""
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
import zipfile
import json

from PIL import Image
import spectrum_converter as converter


@unittest.skipUnless(os.name == 'nt', 'Requires Windows Tk desktop')
class MulticolourGuiTests(unittest.TestCase):
    def test_display_target_preview_and_export(self):
        import tkinter as tk
        from tkinter import filedialog, messagebox
        failures, finished, exports, dialogs = [], [], [], []
        real_loop, real_convert = tk.Tk.mainloop, converter.convert
        with tempfile.TemporaryDirectory(prefix='multicolour-gui-') as directory:
            base = Path(directory)
            source = base/'synthetic.png'
            image = Image.new('RGB', (256, 184), (180, 140, 100))
            image.paste((0, 0, 255), (0, 0, 128, 92))
            image.paste((0, 255, 0), (128, 92, 256, 184))
            image.save(source)
            output = base/'export'
            output.mkdir()

            def record_export(*args, **kwargs):
                exports.append((args, kwargs))
                return real_convert(*args, **kwargs)

            def tree(widget):
                return [widget]+[item for child in widget.winfo_children() for item in tree(child)]

            def exercise(root, *args, **kwargs):
                root.withdraw()
                widgets = tree(root)
                combos = [w for w in widgets if w.winfo_class() == 'TCombobox']
                display = next(w for w in combos if 'Raster Multicolour (8x2)' in w['values'])
                machine = next(w for w in combos if '128K PAL' in w['values'])
                look = next(w for w in combos if 'Natural / studio tones' in w['values'])
                self.assertNotIn('Automatic (most accurate)',look['values'])
                mode = next(w for w in combos if 'Portrait' in w['values'])
                dither = next(w for w in combos if 'Floyd-Steinberg' in w['values'])
                fit = next(w for w in combos if 'Crop to fill' in w['values'])
                preview_choice = next(w for w in combos if tuple(w['values']) == ('Colour', 'Monochrome'))
                scales = [w for w in widgets if w.winfo_class() == 'TScale' and w.master.master != look.master]
                # Output format and conversion style share the Conversion section.
                self.assertEqual(display.master.master, mode.master)
                self.assertTrue(any(w.winfo_class() == 'TLabel' and w['text'] == 'Output mode'
                                    for w in widgets))
                buttons = {w['text']: w for w in widgets if w.winfo_class() == 'TButton'}
                checks = {w['text']: w for w in widgets if w.winfo_class() == 'TCheckbutton'}
                export_button = buttons['Export .SNA + .SCR + PNG']
                started = time.monotonic()

                def close():
                    if root.winfo_exists():
                        root.tk.call(root.protocol('WM_DELETE_WINDOW'))

                def fail(kind, value, trace):
                    failures.append(value)
                    close()

                def texts():
                    return [str(root.getvar(w['textvariable'])) for w in widgets
                            if w.winfo_class() == 'TLabel' and w['textvariable']]

                def wait_for(condition, action):
                    def poll():
                        try:
                            if time.monotonic()-started > 90:
                                raise AssertionError('GUI preview/export timed out')
                            if condition():
                                action()
                            else:
                                root.after(50, poll)
                        except BaseException as exc:
                            failures.append(exc)
                            close()
                    root.after(50, poll)

                def native_ready():
                    self.assertEqual(machine.winfo_manager(), 'grid')
                    self.assertEqual(str(machine['state']), 'readonly')
                    self.assertEqual(str(dither['state']), 'disabled')
                    self.assertTrue(all(str(w['state']) == 'disabled' for w in scales))
                    self.assertEqual(str(preview_choice['state']), 'disabled')
                    self.assertEqual(str(buttons['Update preview']['state']), 'disabled')
                    machine.set('128K PAL')
                    self.assertIn('Preview up to date', texts())
                    checks['Manual crop'].invoke()
                    self.assertEqual(str(fit['state']), 'disabled')
                    buttons['Reset'].invoke()
                    checks['Auto update preview'].invoke()
                    self.assertEqual(str(buttons['Update preview']['state']), 'normal')
                    look.set('Natural / studio tones')
                    buttons['Update preview'].invoke()
                    wait_for(lambda: 'Preview up to date' in texts(), manual_ready)

                def manual_ready():
                    buttons['Export folder...'].invoke()
                    export_button.invoke()
                    self.assertEqual(str(export_button['state']), 'disabled')
                    wait_for(lambda: bool(dialogs), exported)

                def exported():
                    self.assertTrue(exports)
                    args, kwargs = exports[-1]
                    self.assertEqual(kwargs['display_mode'], 'multicolour')
                    self.assertEqual(kwargs['machine'], '128k')
                    self.assertEqual(kwargs['portrait_preset'], 'studio')
                    snapshot = next(output.glob('*.sna'))
                    self.assertEqual(snapshot.stat().st_size, 131103)
                    with zipfile.ZipFile(next(output.glob('*.zip'))) as archive:
                        self.assertEqual(json.loads(archive.read('manifest.json'))['target'], '128k')
                    # Validate the displayed preview against the exact exported PNG.
                    canvas = next(w for w in widgets if w.winfo_class() == 'Canvas'
                                  and len(w.find_all()) == 1 and w.type(w.find_all()[0]) == 'image')
                    photo = canvas.itemcget(canvas.find_all()[0], 'image')
                    size = (int(root.tk.call('image', 'width', photo)),
                            int(root.tk.call('image', 'height', photo)))
                    preview = Image.open(next(p for p in output.glob('*_preview.png')
                                              if '_fallback_' not in p.name)).convert('RGB')
                    preview = preview.resize((256, 192), Image.Resampling.NEAREST).resize(size, Image.Resampling.NEAREST)
                    for x, y in ((0, 0), (40, 30), (100, 80), (150, 130)):
                        self.assertEqual(tuple(root.tk.call(photo, 'get', x, y)), preview.getpixel((x, y)))
                    # Standard mode hides the machine setting and restores its export label.
                    display.set('Standard (8x8)')
                    self.assertEqual(machine.master.winfo_manager(), '')
                    self.assertEqual(str(machine['state']), 'disabled')
                    self.assertEqual(export_button['text'], 'Export .SNA + .SCR + PNG')
                    mode.set('Colour')
                    self.assertEqual(str(look['state']), 'disabled')
                    self.assertEqual(str(dither['state']), 'readonly')
                    self.assertTrue(all(str(w['state']) == 'normal' for w in scales))
                    dither.set('None')
                    self.assertEqual(str(scales[0]['state']), 'disabled')
                    dither.set('Floyd-Steinberg')
                    mode.set('Colour + monochrome')
                    self.assertEqual(str(preview_choice['state']), 'readonly')
                    mode.set('Monochrome')
                    self.assertEqual(str(preview_choice['state']), 'disabled')
                    root.deiconify()
                    root.geometry('1060x700')
                    root.update()
                    self.assertLess(export_button.winfo_rooty()+export_button.winfo_height(),
                                    root.winfo_rooty()+root.winfo_height())
                    controls_canvas = next(w for w in widgets if w.winfo_class() == 'Canvas'
                                           and any(w.type(i) == 'window' for i in w.find_all()))
                    sidebar = controls_canvas.winfo_children()[0]
                    self.assertGreater(sidebar.winfo_reqheight(), controls_canvas.winfo_height())
                    # Scrolling over a combo must scroll the panel, not change its value.
                    mode.event_generate('<MouseWheel>', delta=-120)
                    self.assertEqual(mode.get(), 'Monochrome')
                    controls_canvas.yview_moveto(1)
                    self.assertAlmostEqual(controls_canvas.yview()[1], 1)
                    mode.set('Portrait')
                    root.update_idletasks()
                    self.assertEqual(controls_canvas.yview()[0], 0)
                    look.set('Perceptual photo (experimental)')
                    self.assertEqual(str(next(w for w in combos if 'Weighted RGB' in w['values'])['state']), 'readonly')
                    checks['Mark detail region on preview'].invoke()
                    buttons['Update preview'].invoke()
                    wait_for(lambda: 'Preview up to date' in texts(), perceptual_ready)

                def perceptual_ready():
                    canvas = next(w for w in widgets if w.winfo_class() == 'Canvas'
                                  and len(w.find_all()) == 1 and w.type(w.find_all()[0]) == 'image')
                    canvas.event_generate('<ButtonPress-1>', x=int(canvas.winfo_width()*.3), y=int(canvas.winfo_height()*.3))
                    canvas.event_generate('<ButtonRelease-1>', x=int(canvas.winfo_width()*.7), y=int(canvas.winfo_height()*.7))
                    self.assertTrue(any(t.startswith('Detail region:') for t in texts()))
                    display.set('Raster Multicolour (8x2)')
                    buttons['Update preview'].invoke()
                    wait_for(lambda: 'Preview up to date' in texts(), export_perceptual)

                def export_perceptual():
                    export_button.invoke()
                    wait_for(lambda: len(dialogs) >= 2, perceptual_exported)

                def perceptual_exported():
                    self.assertIsNotNone(exports[-1][1]['photo_options'].focus_box)
                    archive = next(output.glob('*perceptual*developer.zip'))
                    with zipfile.ZipFile(archive) as pack:
                        settings = json.loads(pack.read('manifest.json'))['conversion']
                        self.assertEqual(settings['portrait_preset'], 'perceptual')
                        self.assertIsNotNone(settings['photo_options']['focus_box'])
                    mode.set('Colour')
                    metric = next(w for w in combos if 'Weighted RGB' in w['values'])
                    self.assertEqual(str(metric['state']), 'disabled')
                    display.set('Gigascreen (128K)')
                    self.assertEqual(str(machine['state']), 'disabled')
                    self.assertEqual(machine.winfo_manager(), '')
                    self.assertNotIn('Perceptual photo (experimental)', look['values'])
                    tradeoff = next(w for w in combos if 'Less flicker' in w['values'])
                    self.assertEqual(str(tradeoff['state']), 'readonly')
                    tradeoff.set('Less flicker')
                    buttons['Update preview'].invoke()
                    wait_for(lambda: 'Preview up to date' in texts(), gigascreen_ready)

                def gigascreen_ready():
                    export_button.invoke()
                    wait_for(lambda: len(dialogs) >= 3, gigascreen_exported)

                def gigascreen_exported():
                    self.assertEqual(exports[-1][1]['machine'], '128k')
                    self.assertEqual(exports[-1][1]['gigascreen_options'].flicker_penalty, .3)
                    archive = next(output.glob('*gigascreen*developer.zip'))
                    view = next(w for w in combos if 'Blended estimate' in w['values'])
                    canvas = next(w for w in widgets if w.winfo_class() == 'Canvas'
                                  and len(w.find_all()) == 1 and w.type(w.find_all()[0]) == 'image')
                    with zipfile.ZipFile(archive) as pack:
                        manifest = json.loads(pack.read('manifest.json'))
                        self.assertEqual(manifest['conversion']['gigascreen_options']['flicker_penalty'], .3)
                        self.assertEqual(len(pack.read('picture.sna')), 131103)
                        for label, name in (('Frame A','frame_a.png'),('Frame B','frame_b.png'),('Blended estimate','blended_estimate.png')):
                            view.set(label)
                            photo = canvas.itemcget(canvas.find_all()[0], 'image')
                            size = (int(root.tk.call('image','width',photo)),int(root.tk.call('image','height',photo)))
                            from io import BytesIO
                            with Image.open(BytesIO(pack.read(name))) as image:
                                expected = image.resize(size,Image.Resampling.NEAREST)
                                for x,y in ((0,0),(40,30),(100,80)):
                                    self.assertEqual(tuple(root.tk.call(photo,'get',x,y)),expected.getpixel((x,y)))
                    view.set('Alternating frames')
                    previous = canvas.itemcget(canvas.find_all()[0], 'image')
                    def animated():
                        try:
                            self.assertNotEqual(canvas.itemcget(canvas.find_all()[0], 'image'),previous)
                            display.set('Standard (8x8)')
                            self.assertEqual(str(view['state']), 'disabled')
                            self.assertEqual(str(next(w for w in combos if 'Less flicker' in w['values'])['state']), 'disabled')
                            self.assertIn('Perceptual photo (experimental)',look['values'])
                            finished.append(True)
                        except BaseException as exc:
                            failures.append(exc)
                        close()
                    root.after(70,animated)

                root.report_callback_exception = fail
                buttons['Open image...'].invoke()
                self.assertEqual(machine.master.winfo_manager(), '')
                self.assertEqual(str(machine['state']), 'disabled')
                wait_for(lambda: 'Preview up to date' in texts(),
                         lambda: (display.set('Raster Multicolour (8x2)'),
                                  wait_for(lambda: 'Preview up to date' in texts(), native_ready)))
                real_loop(root)

            with patch.object(tk.Tk, 'mainloop', exercise), \
                 patch.object(filedialog, 'askopenfilename', return_value=str(source)), \
                 patch.object(filedialog, 'askdirectory', return_value=str(output)), \
                 patch.object(converter, 'save_folder_locations'), \
                 patch.object(converter, 'convert', side_effect=record_export), \
                 patch.object(messagebox, 'showinfo', side_effect=lambda *a, **k: dialogs.append(a)), \
                 patch.object(messagebox, 'showerror', side_effect=lambda *a, **k: failures.append(a)):
                converter.gui()
        self.assertEqual(failures, [])
        self.assertTrue(finished)
