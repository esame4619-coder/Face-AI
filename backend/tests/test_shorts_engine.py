import io
import unittest

from PIL import Image

from shorts_engine import render_slideshow


def png_bytes():
    image = Image.new("RGB", (64, 64), "white")
    output = io.BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


class ShortsEngineValidationTests(unittest.TestCase):
    def test_rejects_empty_image_list(self):
        with self.assertRaises(ValueError):
            render_slideshow([])

    def test_rejects_unsupported_aspect(self):
        with self.assertRaises(ValueError):
            render_slideshow([png_bytes()], aspect="4:3")

    def test_rejects_duration_out_of_range(self):
        with self.assertRaises(ValueError):
            render_slideshow([png_bytes()], seconds_per_image=0.5)

    def test_rejects_invalid_image_bytes(self):
        with self.assertRaises(ValueError):
            render_slideshow([b"not an image"])

    def test_rejects_more_than_thirty_images(self):
        with self.assertRaises(ValueError):
            render_slideshow([png_bytes()] * 31)


    def test_rejects_images_with_excessive_pixel_dimensions(self):
        import shorts_engine
        original_limit = shorts_engine.MAX_IMAGE_PIXELS
        try:
            shorts_engine.MAX_IMAGE_PIXELS = 1000
            with self.assertRaises(ValueError):
                render_slideshow([png_bytes()])
        finally:
            shorts_engine.MAX_IMAGE_PIXELS = original_limit


    def test_renders_a_real_mp4_when_ffmpeg_is_available(self):
        import shutil
        import tempfile
        from pathlib import Path

        if shutil.which("ffmpeg") is None:
            self.skipTest("FFmpeg is not installed in this test environment")
        output = render_slideshow(
            [png_bytes()],
            aspect="1:1",
            seconds_per_image=1.0,
        )
        self.assertGreater(len(output), 1000)
        self.assertEqual(output[4:8], b"ftyp")


if __name__ == "__main__":
    unittest.main()
