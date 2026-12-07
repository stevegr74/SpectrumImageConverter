import hashlib
from io import BytesIO, StringIO
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr

from PIL import Image, ImageSequence
import spectrum_converter as converter
from gigascreen import export_files, viewer_assets
from gigascreen.conversion import convert_gigascreen, decode_screen, blend_frames
from gigascreen.options import GigascreenOptions
from gigascreen.player import make_snapshot
from tests.synthetic import synthetic_image


class GigascreenTests(unittest.TestCase):
    def test_joint_pair_produces_an_extra_colour_and_legal_frames(self):
        source = Image.new('RGB',(256,192),(230,230,230))
        screen,preview = convert_gigascreen(source,'None')
        self.assertEqual(len(screen),13824)
        self.assertEqual(set(preview.get_flattened_data()),{(230,230,230)})
        self.assertNotIn((230,230,230),converter.PALETTE)
        frames = [decode_screen(screen[i:i+6912]) for i in (0,6912)]
        self.assertEqual(blend_frames(*frames).tobytes(),preview.tobytes())
        self.assertNotEqual(screen[:6912],screen[6912:])
        for data,frame in zip((screen[:6912],screen[6912:]),frames):
            self.assertTrue(all(a<128 for a in data[6144:]))
            for y in range(192):
                for x in range(256):
                    attr = data[6144+y//8*32+x//8]
                    bit = data[converter.spectrum_offset(x//8,y)] & (128 >> (x%8))
                    colour = (attr&7) if bit else ((attr>>3)&7)
                    self.assertEqual(frame.getpixel((x,y)),converter.PALETTE[colour+(8 if attr&64 else 0)])

    def test_flicker_penalty_can_choose_identical_frames(self):
        source = Image.new('RGB',(256,192),(230,230,230))
        low,first = convert_gigascreen(source,'None',options=GigascreenOptions(0))
        high,second = convert_gigascreen(source,'None',options=GigascreenOptions(1))
        self.assertGreater(first.info['gigascreen_stats']['mean_luma_delta'],0)
        self.assertEqual(second.info['gigascreen_stats']['mean_luma_delta'],0)
        self.assertEqual(high[:6912],high[6912:])

    def test_128k_snapshot_physical_banks_and_asset_hashes(self):
        first,second = bytes(6144)+bytes([18])*768, bytes(6144)+bytes([45])*768
        viewer,symbols = viewer_assets()
        data = make_snapshot(first,second,viewer)
        self.assertEqual(len(data),131103)
        self.assertEqual(data[27:27+6912],first)
        self.assertEqual(data[27+16384:27+16384+len(viewer)],viewer)
        self.assertEqual(data[-16384:-16384+6912],second)
        self.assertEqual(data[49179:49183],b'\x00\x80\x10\x00')
        self.assertEqual(int.from_bytes(data[23:25],'little'),0xBDF0)
        self.assertEqual(symbols['interrupt_handler'],0x8100)
        root = Path(converter.__file__).parent/'gigascreen'
        assets = json.loads((root/'assets.json').read_text())
        self.assertEqual(hashlib.sha256((root/'viewer/viewer.asm').read_text().encode()).hexdigest(),assets['source_sha256'])

    def test_export_pack_gif_and_payloads_are_deterministic(self):
        source = Image.new('RGB',(256,192),(230,230,230))
        screen,preview = convert_gigascreen(source,'None')
        fallback = converter.convert_color(source,'None',1)
        files = export_files(screen,preview,'128k',{'test':'generated'},fallback)
        self.assertEqual(files,export_files(screen,preview,'128k',{'test':'generated'},fallback))
        self.assertEqual(len(files),12)
        with zipfile.ZipFile(BytesIO(files['_developer.zip'])) as archive:
            manifest = json.loads(archive.read('manifest.json'))
            for name,digest in manifest['sha256'].items():
                self.assertEqual(hashlib.sha256(archive.read(name)).hexdigest(),digest)
            self.assertEqual(archive.read('frames.bin'),screen)
            self.assertEqual(archive.read('picture.sna'),files['.sna'])
            self.assertTrue({'viewer.asm','example.asm','build.py','player.py','DEVELOPER.md','LICENSE.md'} <= set(archive.namelist()))
            with Image.open(BytesIO(archive.read('alternating.gif'))) as animation:
                frames = [frame.convert('RGB').copy() for frame in ImageSequence.Iterator(animation)]
                self.assertEqual(len(frames),2)
                self.assertEqual(animation.info['duration'],20)
                self.assertEqual(frames[0].tobytes(),decode_screen(screen[:6912]).tobytes())
                self.assertEqual(frames[1].tobytes(),decode_screen(screen[6912:]).tobytes())

    def test_automatic_caches_the_actual_output_and_flicker_setting(self):
        source = Image.new('RGB',(64,96),(170,140,110))
        prepared = []
        for penalty in (0,1):
            options = GigascreenOptions(penalty)
            image = converter.prepare_portrait(source,preset='auto',display_mode='gigascreen',gigascreen_options=options)
            result = converter.convert_portrait(image,'auto','gigascreen')
            self.assertEqual(len(result[0]),13824)
            self.assertEqual(result[1].info['gigascreen_stats']['flicker_penalty'],penalty)
            self.assertEqual(image.info['portrait_scores'][image.info['portrait_choice']],min(image.info['portrait_scores'].values()))
            prepared.append(image)
        with self.assertRaises(ValueError):
            converter.render_prepared(prepared[0],'portrait','None',1,'auto','gigascreen',GigascreenOptions(1))
        with self.assertRaises(ValueError):
            converter.convert_portrait(prepared[0],'auto','standard')

    def test_modes_framing_and_snapshot_export(self):
        source = synthetic_image()
        for mode in ('color','mono','portrait'):
            for fit in ('crop','contain','stretch'):
                prepared = converter.prepare_source_image(source,mode,fit,1,None,'photo','gigascreen')
                data,preview = converter.render_prepared(prepared,mode,'Bayer 4x4',.7,'photo','gigascreen')
                self.assertEqual(len(data),13824)
                if mode == 'mono':
                    self.assertTrue(all(r==g==b for r,g,b in preview.get_flattened_data()))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root/'generated.png'
            source.save(path)
            files = converter.convert(path,root/'exports',mode='both',display_mode='gigascreen')
            self.assertEqual(len(files),24)
            self.assertTrue(all(p.stat().st_size==131103 for p in files if p.suffix=='.sna'))

    def test_invalid_target_and_unavailable_controls(self):
        for penalty in (-1,2,float('nan')):
            with self.assertRaises(ValueError):
                GigascreenOptions(penalty)
        with self.assertRaises(ValueError):
            converter.convert('unused.png',display_mode='gigascreen',machine='48k')
        with self.assertRaises(ValueError):
            converter.prepare_portrait(synthetic_image(),preset='perceptual',display_mode='gigascreen')
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
            converter.main(['unused.png','--gigascreen-flicker','.1'])
        with self.assertRaises(ValueError):
            make_snapshot(bytes(6911),bytes(6912),b'viewer')
        with self.assertRaises(ValueError):
            make_snapshot(bytes(6912),bytes(6912),bytes(0x3CF1))
        with self.assertRaises(ValueError):
            export_files(bytes(13824),Image.new('RGB',(256,192)),'128k',{},
                         (bytes(6911),Image.new('RGB',(256,192))))
