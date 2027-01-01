import unittest
from unittest.mock import patch

from PIL import Image, ImageChops, ImageDraw

from qr.generator import build_qr, build_qr_svg, local_decode
from qr.validation import DESIGN_PRESETS


TEST_URL = "https://example.com/scan-check-2026"


def settings(**updates):
    foreground = updates.get("foreground", "#D6337A")
    background = updates.get("background", "#FFFFFF")
    value = {
        "foreground": foreground, "background": background,
        "finder_outer_color": foreground, "finder_ring_color": background, "finder_center_color": foreground,
        "finder_color_mode": "inherit", "module_shape": "soft", "module_roundness": 85,
        "alignment_style": "default", "finder_shape": "squircle", "finder_inner_shape": "squircle",
        "finder_center_shape": "squircle", "finder_radius": 30, "resolution": 512, "margin": 4,
        "error_level": "H", "transparent": False, "logo_enabled": False, "logo_size": 16,
        "logo_plate": True, "logo_plate_shape": "rounded",
        "gradient_enabled": False, "gradient_color_2": "#6D28D9", "gradient_angle": 135,
    }
    value.update(updates)
    return value


class QRGenerationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _decoded, state, _ = local_decode(Image.new("RGB", (32, 32), "white"))
        if state == "Not tested":
            raise unittest.SkipTest("zxing-cpp is required for independent decode tests")

    def assert_decodes_exactly(self, image, expected):
        decoded, state, message = local_decode(image)
        self.assertEqual(state, "Decoded", message)
        self.assertEqual(decoded, expected)

    def test_each_module_shape_at_small_and_export_resolutions(self):
        for shape in ("square", "rounded", "circle", "rounded-rect", "vertical-pill", "horizontal-pill", "soft"):
            for resolution in (512, 1200):
                with self.subTest(shape=shape, resolution=resolution):
                    image, status, decoded, message = build_qr(
                        TEST_URL, settings(foreground="#111111", module_shape=shape, module_roundness=75, resolution=resolution)
                    )
                    self.assertEqual(status, "Passed local decode test", message)
                    self.assertEqual(decoded, TEST_URL)
                    self.assertEqual(image.size, (resolution, resolution))

    def test_module_shapes_have_visible_pixel_differences(self):
        images = {
            shape: build_qr(TEST_URL, settings(foreground="#111111", module_shape=shape, module_roundness=80))[0]
            for shape in ("square", "rounded", "circle", "rounded-rect", "vertical-pill", "horizontal-pill", "soft")
        }
        shapes = list(images)
        for left_index, left in enumerate(shapes):
            for right in shapes[left_index + 1:]:
                with self.subTest(left=left, right=right):
                    diff = ImageChops.difference(images[left], images[right]).convert("L")
                    changed = sum(pixel > 8 for pixel in diff.getdata()) / (diff.width * diff.height)
                    self.assertGreater(changed, 0.008)

    def test_roundness_slider_affects_soft_rounded_and_classy(self):
        for shape in ("soft", "rounded", "rounded-rect"):
            with self.subTest(shape=shape):
                low = build_qr(TEST_URL, settings(foreground="#111111", module_shape=shape, module_roundness=0))[0]
                high = build_qr(TEST_URL, settings(foreground="#111111", module_shape=shape, module_roundness=100))[0]
                diff = ImageChops.difference(low, high).convert("L")
                changed = sum(pixel > 8 for pixel in diff.getdata()) / (diff.width * diff.height)
                self.assertGreater(changed, 0.01)

    def test_rounded_at_max_is_still_distinct_from_dots(self):
        rounded = build_qr(TEST_URL, settings(foreground="#111111", module_shape="rounded", module_roundness=100))[0]
        dots = build_qr(TEST_URL, settings(foreground="#111111", module_shape="circle", module_roundness=100))[0]
        self.assertIsNotNone(ImageChops.difference(rounded, dots).getbbox())

    def test_failed_style_keeps_the_requested_render(self):
        with patch("qr.generator.local_decode", return_value=(None, "Needs attention", "Local decode failed.")) as decode:
            image, status, decoded, message = build_qr(
                TEST_URL, settings(foreground="#FF0088", background="#FFFFFF", module_shape="circle")
            )
        self.assertEqual(decode.call_count, 1)
        self.assertEqual(status, "Needs attention")
        self.assertIsNone(decoded)
        self.assertIn((255, 0, 136), set(image.getdata()))
        self.assertIn("Local decode failed", message)

    def test_all_design_presets_decode(self):
        for name, preset in DESIGN_PRESETS.items():
            with self.subTest(preset=name):
                image, status, decoded, message = build_qr(TEST_URL, settings(**preset))
                self.assertEqual(status, "Passed local decode test", f"{name}: {message}")
                self.assertEqual(decoded, TEST_URL)
                self.assert_decodes_exactly(image, TEST_URL)

    def test_independent_finder_shapes_alignment_and_quiet_zones(self):
        combinations = (
            settings(foreground="#111111", finder_shape="circle", finder_inner_shape="circle", finder_center_shape="circle", alignment_style="rounded", margin=2),
            settings(foreground="#111111", finder_shape="custom", finder_inner_shape="circle", finder_center_shape="custom", finder_radius=48, alignment_style="dots", margin=8),
            settings(foreground="#111111", finder_shape="rounded", finder_inner_shape="square", finder_center_shape="circle", alignment_style="default", margin=4),
        )
        for index, config in enumerate(combinations):
            with self.subTest(combo=index):
                image, _status, _decoded, message = build_qr(TEST_URL, config)
                self.assert_decodes_exactly(image, TEST_URL)
                self.assertEqual(message, "")

    def test_gradient_qr_decodes_and_generates_svg(self):
        cfg = settings(foreground="#D6337A", gradient_enabled=True, gradient_color_2="#6D28D9", gradient_angle=135)
        image, status, decoded, message = build_qr(TEST_URL, cfg)
        self.assertEqual(status, "Passed local decode test", message)
        self.assertEqual(decoded, TEST_URL)
        self.assert_decodes_exactly(image, TEST_URL)
        svg = build_qr_svg(TEST_URL, cfg)
        self.assertIn("<linearGradient", svg)
        self.assertIn("#D6337A", svg)
        self.assertIn("#6D28D9", svg)

    def test_logo_mode_uses_high_correction_and_decodes(self):
        logo = Image.new("RGBA", (120, 120), "#D6337A")
        draw = ImageDraw.Draw(logo)
        draw.ellipse((24, 24, 96, 96), fill="white")
        image, status, decoded, message = build_qr(TEST_URL, settings(foreground="#111111", logo_enabled=True, logo_size=18), logo)
        self.assertEqual(status, "Passed local decode test", message)
        self.assertEqual(decoded, TEST_URL)
        self.assertEqual(image.size, (512, 512))

    def test_transparent_background_has_alpha_channel(self):
        image, _status, _decoded, _ = build_qr(TEST_URL, settings(foreground="#111111", transparent=True))
        self.assertEqual(image.mode, "RGBA")
        self.assertEqual(image.getchannel("A").getextrema(), (0, 255))

    def test_low_contrast_is_flagged_and_preserves_selected_colours(self):
        image, status, _decoded, message = build_qr(
            TEST_URL,
            settings(foreground="#111111", background="#121212", module_shape="square",
                     finder_shape="square", finder_inner_shape="square", finder_center_shape="square"),
        )
        self.assertEqual(status, "Needs attention")
        self.assertIn("Contrast is", message)
        self.assertEqual(image.getpixel((0, 0)), (18, 18, 18))

    def test_all_export_resolutions_are_square_and_decode(self):
        for resolution in (512, 800, 1200, 1600, 2000):
            with self.subTest(resolution=resolution):
                image, status, decoded, message = build_qr(
                    TEST_URL, settings(foreground="#111111", module_shape="square", finder_shape="square", resolution=resolution)
                )
                self.assertEqual(status, "Passed local decode test", message)
                self.assertEqual(decoded, TEST_URL)
                self.assertEqual(image.size, (resolution, resolution))


if __name__ == "__main__":
    unittest.main()
