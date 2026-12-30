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

    def test_rejects_audio_exceeding_max_bytes(self):
        import shorts_engine
        large_audio = b"x" * (shorts_engine.MAX_AUDIO_BYTES + 1)
        with self.assertRaises(ValueError):
            render_slideshow([png_bytes()], audio=large_audio)

    def test_rejects_subtitles_exceeding_max_bytes(self):
        import shorts_engine
        large_sub = b"x" * (shorts_engine.MAX_SUBTITLE_BYTES + 1)
        with self.assertRaises(ValueError):
            render_slideshow([png_bytes()], subtitles=large_sub)

    def test_rejects_total_duration_exceeding_max_seconds(self):
        import shorts_engine
        # max 90 seconds. 31 images * 3.0s = 93s (if max images wasn't checked first, or using max_total_seconds limit directly)
        # Let's test with mock or 10 images at 10.0s = 100s > 90s
        with self.assertRaises(ValueError):
            render_slideshow([png_bytes()] * 10, seconds_per_image=10.0)

    def test_accepts_valid_aspect_ratios(self):
        import shorts_engine
        # Test validation passes for valid aspects (without calling ffmpeg if not installed, or test validation logic)
        for aspect in ["9:16", "16:9", "1:1"]:
            if not shorts_engine.shutil_which("ffmpeg"):
                # If ffmpeg is missing, render_slideshow raises RuntimeError("FFmpeg غير مثبت..."), which proves validation passed!
                try:
                    render_slideshow([png_bytes()], aspect=aspect, seconds_per_image=1.0)
                except RuntimeError as exc:
                    self.assertIn("FFmpeg", str(exc))
                except ValueError as exc:
                    self.fail(f"Aspect {aspect} raised unexpected ValueError: {exc}")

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
