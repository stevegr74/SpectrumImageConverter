import unittest
from PIL import Image
from tools.tune_photos import prepare_subject


class PhotoTuningTests(unittest.TestCase):
    def test_crop_uses_oriented_pixels_and_preserves_source(self):
        source = Image.new('RGB', (20, 40), 'red')
        source.getexif()[274] = 6
        cropped = prepare_subject(source, {'crop_box': [20, 0, 40, 10]})
        self.assertEqual(cropped.size, (20, 10))
        self.assertEqual(source.size, (20, 40))
        self.assertEqual(source.getexif()[274], 6)

    def test_invalid_crops_are_rejected_instead_of_black_padding(self):
        source = Image.new('RGB', (20, 40))
        for box in ([-1,0,10,10], [0,0,21,10], [10,0,0,10], [0,0,2], [0,0,2.5,10]):
            with self.subTest(box=box), self.assertRaises(ValueError):
                prepare_subject(source, {'crop_box': box})
