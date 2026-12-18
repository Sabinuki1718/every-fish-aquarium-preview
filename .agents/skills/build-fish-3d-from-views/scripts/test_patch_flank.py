import unittest
import numpy as np
from PIL import Image

from patch_flank import patch_flank


class FlankPatchTests(unittest.TestCase):
    def setUp(self):
        self.side = Image.new('RGBA', (12, 9), (20, 40, 60, 255))
        self.clean = Image.new('RGBA', self.side.size, (220, 140, 100, 255))
        self.blend = Image.new('L', self.side.size)
        self.blend.putpixel((4, 4), 255)
        self.blend.putpixel((5, 4), 128)
        self.body = Image.new('L', self.clean.size, 255)

    def test_local_and_feathered(self):
        out = patch_flank(self.side, self.clean, self.blend, self.body)
        self.assertEqual(out.getpixel((4, 4)), (220, 140, 100, 255))
        self.assertEqual(out.getpixel((5, 4)), (120, 90, 80, 255))
        unchanged = np.array(self.blend) == 0
        np.testing.assert_array_equal(np.array(out)[unchanged], np.array(self.side)[unchanged])
        self.assertEqual(self.side.getpixel((4, 4)), (20, 40, 60, 255))

    def test_anchor_translation(self):
        self.clean.putpixel((6, 5), (17, 18, 19, 255))
        out = patch_flank(self.side, self.clean, self.blend, self.body,
                          [[1, 1, 3, 2], [7, 1, 9, 2], [1, 6, 3, 7]])
        self.assertEqual(out.getpixel((4, 4)), (17, 18, 19, 255))

    def test_masked_background_refused(self):
        self.body.putpixel((4, 4), 0)
        with self.assertRaisesRegex(ValueError, 'background'):
            patch_flank(self.side, self.clean, self.blend, self.body)

    def test_source_edge_refused(self):
        self.side.putpixel((4, 4), (20, 40, 60, 0))
        with self.assertRaisesRegex(ValueError, 'alpha edge'):
            patch_flank(self.side, self.clean, self.blend, self.body)

    def test_mirrored_registration_refused(self):
        with self.assertRaisesRegex(ValueError, 'mirrored'):
            patch_flank(self.side, self.clean, self.blend, self.body,
                        [[1, 1, 7, 1], [7, 1, 1, 1], [1, 6, 7, 6]])

    def test_disagreeing_landmarks_refused(self):
        with self.assertRaisesRegex(ValueError, 'residual'):
            patch_flank(self.side, self.clean, self.blend, self.body,
                        [[1, 1, 1, 1], [9, 1, 9, 1], [1, 7, 1, 7], [9, 7, 10, 7]],
                        max_error=0.1)

    def test_fractional_sample_checks_all_contributors(self):
        self.body.putpixel((5, 5), 0)
        with self.assertRaisesRegex(ValueError, 'background'):
            patch_flank(self.side, self.clean, self.blend, self.body,
                        [[1, 1, 1.5, 1.5], [8, 1, 8.5, 1.5], [1, 6, 1.5, 6.5]])


if __name__ == '__main__':
    unittest.main()
