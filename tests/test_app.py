import base64
from io import BytesIO
import unittest
from unittest.mock import patch

import zxingcpp
from PIL import Image, ImageDraw

from app import app


TEST_URL = "https://example.com/http-check-2026"


def form(data=TEST_URL, **extra):
    value = {
        "data": data, "input_mode": "url", "foreground": "#D6337A", "background": "#FFFFFF",
        "finder_color_mode": "inherit", "module_shape": "soft", "module_roundness": "85",
        "alignment_style": "default", "finder_shape": "squircle", "finder_inner_shape": "squircle",
        "finder_center_shape": "squircle", "finder_radius": "30", "error_level": "H",
        "resolution": "512", "margin": "4", "logo_size": "16", "logo_plate_shape": "rounded",
        "logo_plate": "1",
    }
    value.update(extra)
    return value


class FlaskAppTests(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"] = True
        self.client = app.test_client()

    def test_home_page_exposes_studio_controls(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        for control in (
            b'class="studio-grid"',
            b'data-preset="Studio Rose"',
            b'data-tab="corners"',
            b'id="sync-corners"',
            b'data-control="module_shape"',
            b'data-target="finder_shape"',
            b'foreground-rgb',
            b'background-rgb',
            b'gradient-toggle',
            b'logo-enabled-toggle',
            b'id="download"',
            b'id="download-svg"',
            b'id="copy-png"',
        ):
            self.assertIn(control, response.data)
        # Ensure no duplicate hidden inputs exist for finder shapes
        self.assertEqual(response.data.count(b'name="finder_inner_shape"'), 1)
        self.assertEqual(response.data.count(b'name="finder_center_shape"'), 1)

    def test_preview_png_and_svg_download_match_and_decode(self):
        preview = self.client.post("/api/generate", data=form())
        self.assertEqual(preview.status_code, 200)
        preview_bytes = base64.b64decode(preview.json["image"].split(",", 1)[1])
        self.assertEqual(preview.json["status"], "Passed local decode test")
        self.assertTrue(preview.json["can_download"])
        self.assertGreaterEqual(preview.json["meta"]["contrast_ratio"], 4.5)
        self.assertEqual(zxingcpp.read_barcode(Image.open(BytesIO(preview_bytes))).text, TEST_URL)

        download = self.client.post("/api/generate", data=form(download="1"))
        self.assertEqual(download.status_code, 200)
        self.assertIn("qr-code.png", download.headers["Content-Disposition"])
        self.assertEqual(download.data, preview_bytes)

        svg = self.client.post("/api/generate", data=form(download="svg", gradient_enabled="1", gradient_color_2="#6D28D9"))
        self.assertEqual(svg.status_code, 200)
        self.assertEqual(svg.mimetype, "image/svg+xml")
        self.assertIn("qr-code.svg", svg.headers["Content-Disposition"])
        self.assertIn(b"<svg", svg.data)
        self.assertIn(b"linearGradient", svg.data)

    def test_undecodable_style_stays_visible_and_cannot_be_downloaded(self):
        image = Image.new("RGB", (512, 512), "#FFFFFF")
        ImageDraw.Draw(image).rectangle((100, 100, 300, 300), fill="#FF0088")
        failed_build = (image, "Needs attention", None, "Local decode failed for this style.", {"contrast_ratio": 3.0, "version": 3, "modules": 29}, None)
        with patch("app.build_qr_meta", return_value=failed_build):
            preview = self.client.post("/api/generate", data=form())
            self.assertEqual(preview.status_code, 200)
            self.assertFalse(preview.json["can_download"])
            rendered = Image.open(BytesIO(base64.b64decode(preview.json["image"].split(",", 1)[1])))
            self.assertEqual(rendered.getpixel((150, 150)), (255, 0, 136))

            download = self.client.post("/api/generate", data=form(download="1"))
            self.assertEqual(download.status_code, 422)
            self.assertIn("did not pass the local scan check", download.json["error"])

    def test_invalid_url_and_text_mode(self):
        bad = self.client.post("/api/generate", data=form(data="https://"))
        self.assertEqual(bad.status_code, 400)
        self.assertIn("complete http or https URL", bad.json["error"])

        text = "text QR preview"
        response = self.client.post("/api/generate", data=form(data=text, input_mode="text"))
        image_bytes = base64.b64decode(response.json["image"].split(",", 1)[1])
        self.assertEqual(zxingcpp.read_barcode(Image.open(BytesIO(image_bytes))).text, text)

    def test_logo_upload_and_svg_embed_are_scannable(self):
        logo = Image.new("RGBA", (120, 120), (0, 0, 0, 0))
        d = ImageDraw.Draw(logo)
        d.rounded_rectangle((0, 0, 120, 120), radius=30, fill="#D6337A")
        d.ellipse((30, 30, 90, 90), fill="white")
        buffer = BytesIO()
        logo.save(buffer, format="PNG")
        logo_bytes = buffer.getvalue()
        response = self.client.post(
            "/api/generate",
            data={**form(logo_enabled="1", logo_size="18"), "logo": (BytesIO(logo_bytes), "test-logo.png")},
            content_type="multipart/form-data",
        )
        self.assertEqual(response.status_code, 200, response.json)
        image_bytes = base64.b64decode(response.json["image"].split(",", 1)[1])
        self.assertEqual(zxingcpp.read_barcode(Image.open(BytesIO(image_bytes))).text, TEST_URL)

        svg_res = self.client.post(
            "/api/generate",
            data={**form(logo_enabled="1", logo_size="18", download="svg"), "logo": (BytesIO(logo_bytes), "test-logo.png")},
            content_type="multipart/form-data",
        )
        self.assertEqual(svg_res.status_code, 200)
        self.assertIn(b"data:image/png;base64,", svg_res.data)


if __name__ == "__main__":
    unittest.main()
