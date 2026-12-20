import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from PIL import Image,ImageDraw,ImageOps
import spectrum_converter as converter
from application.automatic import select_automatic,image_fingerprint,_cache
from processing.subject import subject_crop


def fixture():
    image=Image.new('RGB',(240,300),(230,230,230))
    ImageDraw.Draw(image).ellipse((80,70,160,230),fill=(90,70,40))
    return image


class AutomaticTests(unittest.TestCase):
    def setUp(self):
        _cache.clear()

    def test_subject_crop_preserves_subject_and_group(self):
        image=Image.new('RGB',(500,400),'white')
        image.paste('red',(50,70,100,170))
        image.paste('blue',(180,60,230,180))
        box,reason=subject_crop(image)
        self.assertLessEqual(box[0],50)
        self.assertLessEqual(box[1],60)
        self.assertGreaterEqual(box[2],230)
        self.assertGreaterEqual(box[3],180)
        self.assertLess((box[2]-box[0])*(box[3]-box[1]),500*400)
        self.assertEqual(reason,'background-separated subject')

    def test_portrait_crop_leaves_hair_and_shoulders_and_ignores_small_faces(self):
        image=Image.new('RGB',(1280,1600),'grey')
        with patch('processing.subject._detect_faces',return_value=[(400,500,400,400)]):
            box,reason=subject_crop(image)
        self.assertLessEqual(box[1],280)
        self.assertGreaterEqual(box[3],1100)
        self.assertLessEqual(box[0],200)
        self.assertGreaterEqual(box[2],1000)
        self.assertIn('portrait',reason)
        with patch('processing.subject._detect_faces',return_value=[(400,100,70,70)]):
            self.assertEqual(subject_crop(image)[0],(0,0,1280,1600))

    def test_group_faces_do_not_become_a_single_headshot(self):
        image=Image.new('RGB',(800,800),'grey')
        with patch('processing.subject._detect_faces',return_value=[(100,100,200,200),(500,100,200,200)]):
            self.assertEqual(subject_crop(image)[0],(0,0,800,800))

    def test_context_keeps_low_contrast_extremity_missed_by_colour_mask(self):
        image=Image.new('RGB',(400,500),(250,250,250))
        image.paste((30,40,50),(120,100,280,300))
        image.paste((245,245,245),(210,295,250,360))
        with patch('processing.subject._detect_faces',return_value=[]):
            box,_=subject_crop(image)
        self.assertGreaterEqual(box[3],360)

    def test_profile_free_export_never_loads_profile_registry(self):
        image=Image.new('RGB',(40,50),(180,100,60))
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);source=root/'subject.png';image.save(source)
            with patch('application.automatic.load_profiles',side_effect=AssertionError('Profile registry was read')):
                # Both the direct selector and normal export must ignore a
                # registry even when the caller supplies no bypass flag.
                direct=select_automatic(image)
                files=converter.convert(source,root/'output')
            self.assertEqual(direct.selection['settings_origin'],'render comparison')
            self.assertEqual(len(direct.selection['candidates']),6)
            metadata=json.loads(next(p for p in files if p.suffix=='.json').read_text())
            self.assertFalse(metadata['automatic_profiles_enabled'])
            self.assertEqual(metadata['automatic']['settings_origin'],'render comparison')
            self.assertEqual(len(metadata['automatic']['candidates']),6)

    def test_uncertain_or_flat_scene_keeps_whole_image(self):
        image=Image.new('RGB',(123,237),'grey')
        self.assertEqual(subject_crop(image)[0],(0,0,123,237))

    def test_progress_previews_do_not_change_final_pixels_or_cached_selection(self):
        image=Image.new('RGB',(40,50),(180,100,60))
        events=[]
        def progress(update):
            events.append((update['stage'],update['completed'],update['total']))
            if update.get('preview') is not None:
                self.assertEqual(update['preview'].size,(256,192))
                update['preview'].paste('magenta',(0,0,256,192))
        result=select_automatic(image,progress=progress)
        self.assertEqual([done for stage,done,total in events if stage=='render'],list(range(7)))
        self.assertNotEqual(result.preview.getpixel((0,0)),(255,0,255))
        repeated=select_automatic(image)
        self.assertEqual(repeated.screen,result.screen)
        self.assertEqual(repeated.preview.tobytes(),result.preview.tobytes())

    def test_narrow_content_is_scored_without_including_black_bars(self):
        image=Image.new('RGB',(1,100),(180,100,60))
        result=select_automatic(image,profiles={})
        l,t,r,b=result.selection['content_box']
        self.assertLessEqual(r-l,3)
        self.assertGreater(result.selection['metrics']['local_ssim'],0)

    def test_reviewed_profile_follows_pixels_and_exif_not_filename(self):
        image=Image.new('RGB',(30,40),(150,110,80))
        image.getexif()[274]=6
        oriented=ImageOps.exif_transpose(image)
        self.assertEqual(image_fingerprint(image),image_fingerprint(oriented))
        profile={image_fingerprint(image):{'crop_box':[5,2,35,28],
                    'settings':{'multicolour':{'preset':'photo'}}}}
        result=select_automatic(image,profiles=profile)
        self.assertEqual(result.selection['crop_box'],(5,2,35,28))
        self.assertEqual(result.selection['settings_origin'],'reviewed')
        self.assertEqual(image.size,(30,40))
        self.assertEqual(image.getexif()[274],6)
        override=select_automatic(image,crop_box=(0,0,40,30),profiles=profile)
        self.assertEqual(override.selection['crop_box'],(0,0,40,30))
        self.assertEqual(override.selection['framing'],'manual override')
        self.assertEqual(len(override.selection['candidates']),6)

    def test_unseen_image_compares_settings_preserves_shape_and_caches(self):
        image=fixture()
        original=image.tobytes()
        first=select_automatic(image,profiles={})
        self.assertEqual(len(first.selection['candidates']),6)
        self.assertEqual(first.selection['quality_score'],min(r['quality_score'] for r in first.selection['candidates']))
        self.assertEqual(image.tobytes(),original)
        l,t,r,b=first.selection['crop_box']
        x,y,xx,yy=first.selection['content_box']
        self.assertAlmostEqual((r-l)/(b-t),(xx-x)/(yy-y),delta=.02)
        self.assertEqual(first.preview.size,(256,192))
        self.assertEqual(set(first.preview.crop((0,0,256,8)).get_flattened_data()),{(0,0,0)})
        expected=first.preview.tobytes()
        first.preview.paste('magenta',(0,0,256,192))
        with patch('application.automatic.render_prepared',side_effect=AssertionError('Cache was bypassed')):
            second=select_automatic(image,profiles={})
        self.assertEqual(second.preview.tobytes(),expected)

    def test_default_export_is_automatic_128k_raster_with_matching_preview(self):
        image=fixture()
        with patch('application.automatic.load_profiles',side_effect=AssertionError('Default analysis loaded saved profiles')):
            expected=select_automatic(image)
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);source=root/'renamed.png';image.save(source)
            with patch('application.automatic.load_profiles',side_effect=AssertionError('Default export loaded saved profiles')), \
                 patch('application.service.load_folder_locations',return_value={'output_dir':root/'remembered'}):
                files=converter.convert(source)
            self.assertTrue(all(p.parent==root/'remembered' for p in files))
            snapshot=next(p for p in files if p.suffix=='.sna')
            self.assertEqual(snapshot.stat().st_size,131103)
            self.assertIn('_automatic_multicolour_128k',snapshot.stem)
            metadata=json.loads(next(p for p in files if p.suffix=='.json').read_text())
            self.assertEqual(metadata['automatic']['crop_box'],list(expected.selection['crop_box']))
            self.assertEqual(metadata['automatic']['settings_origin'],'render comparison')
            self.assertFalse(metadata['automatic_profiles_enabled'])
            self.assertEqual(metadata['portrait_preset'],expected.selection['preset'])
            preview=Image.open(next(p for p in files if p.name.endswith('_preview.png') and 'fallback' not in p.name))
            self.assertEqual(preview.resize((256,192),Image.Resampling.NEAREST).tobytes(),expected.preview.tobytes())
            data=next(p for p in files if p.suffix=='.ifl').read_bytes()
            self.assertEqual(data[:6144]+data[6272:],expected.screen)

    def test_automatic_standard_and_gigascreen_honour_target_and_reviewed_options(self):
        image=Image.new('RGB',(40,50),(230,230,230))
        profile={image_fingerprint(image):{'crop_box':[0,0,40,50],
            'settings':{'standard':{'preset':'perceptual','photo_options':{'detail':0}},
                        'gigascreen':{'preset':'photo','gigascreen_flicker':.22}}}}
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);source=root/'subject.png';image.save(source)
            with patch('application.automatic.load_profiles',return_value=profile):
                for display,size in (('standard',49179),('gigascreen',131103)):
                    with self.subTest(display=display):
                        files=converter.convert(source,root/display,display_mode=display,use_profiles=True)
                        self.assertEqual(next(p for p in files if p.suffix=='.sna').stat().st_size,size)
                        metadata=json.loads(next(p for p in files if p.suffix=='.json').read_text())
                        self.assertEqual(metadata['automatic']['settings_origin'],'reviewed')
                        if display=='gigascreen':
                            self.assertEqual(metadata['gigascreen_options']['flicker_penalty'],.22)

    def test_invalid_manual_crop_and_ambiguous_overrides_are_rejected(self):
        with self.assertRaises(ValueError):
            select_automatic(fixture(),crop_box=(-1,0,20,30),profiles={})
        with self.assertRaises(ValueError):
            converter.convert('unused.png',automatic=True,portrait_preset='studio')

    def test_cli_defaults_and_manual_override(self):
        with patch.object(converter,'convert',return_value=[]) as convert:
            converter.main(['example.png'])
            self.assertTrue(convert.call_args.kwargs['automatic'])
            self.assertFalse(convert.call_args.kwargs['use_profiles'])
            converter.main(['example.png','--no-profiles'])
            self.assertTrue(convert.call_args.kwargs['automatic'])
            self.assertFalse(convert.call_args.kwargs['use_profiles'])
            self.assertEqual(convert.call_args.args[9],'multicolour')
            converter.main(['example.png','--portrait-preset','studio'])
            self.assertFalse(convert.call_args.kwargs['automatic'])
            self.assertEqual(convert.call_args.args[8],'studio')
            converter.main(['example.png','--crop-box','0','0','100','120'])
            self.assertTrue(convert.call_args.kwargs['automatic'])
