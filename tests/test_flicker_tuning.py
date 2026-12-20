import unittest
from PIL import Image
from tools.tune_gigascreen_flicker import temporal_metrics, temporal_cost, choose_balance
from tools.benchmark_photos import metrics


class FlickerTuningTests(unittest.TestCase):
    def test_relative_compromise_prefers_knee_and_rejects_dominated_candidate(self):
        baseline=dict(preset='photo',gigascreen_flicker=.06,fidelity_score=1,temporal_cost=10)
        compromise=dict(preset='photo',gigascreen_flicker=.2,fidelity_score=2,temporal_cost=5)
        dominated=dict(preset='studio',gigascreen_flicker=.2,fidelity_score=2.1,temporal_cost=6)
        static=dict(preset='photo',gigascreen_flicker=.3,fidelity_score=3,temporal_cost=0)
        self.assertIs(choose_balance([baseline,compromise,dominated,static]),compromise)

    def test_letterboxing_does_not_dilute_temporal_measurement(self):
        first = Image.new('RGB',(256,192))
        second = first.copy()
        second.paste('white',(100,0,156,192))
        values = temporal_metrics(first,second,(100,0,156,192))
        self.assertAlmostEqual(values['mean_luma_delta'],255)
        self.assertEqual(values['fraction_luma_over_40'],1)
        self.assertEqual(values['fraction_changed'],1)

    def test_chromatic_changes_are_counted_even_at_near_equal_luminance(self):
        first = Image.new('RGB',(8,8),(255,0,0))
        second = Image.new('RGB',(8,8),(0,130,0))
        values = temporal_metrics(first,second,(0,0,8,8))
        self.assertLess(values['mean_luma_delta'],.1)
        self.assertGreater(temporal_cost(values),3)

    def test_identical_frames_have_zero_temporal_cost(self):
        image=Image.new('RGB',(8,8),(112,64,255))
        self.assertEqual(temporal_cost(temporal_metrics(image,image,(0,0,8,8))),0)

    def test_quality_region_excludes_surrounding_black_bars(self):
        first=Image.new('RGB',(256,192))
        second=Image.new('RGB',(256,192),'white')
        second.paste('black',(100,0,156,192))
        values=metrics(first,second,region=(100,0,156,192))
        self.assertEqual(values['delta_e_2000'],0)
        self.assertEqual(values['local_ssim'],1)
        self.assertEqual(values['edge_mae'],0)
