import os
from pathlib import Path
import pytest
from PIL import Image
from io import BytesIO

import enhance_engine


def make_png(width=100, height=100) -> bytes:
    buf = BytesIO()
    Image.new("RGB", (width, height), color="red").save(buf, format="PNG")
    return buf.getvalue()


def test_enhance_engine_unavailable_when_model_missing(monkeypatch, tmp_path):
    missing_path = tmp_path / "nonexistent_edsr.pb"
    monkeypatch.setenv("AI_ENHANCE_MODEL_PATH", str(missing_path))
    monkeypatch.setattr(enhance_engine, "_MODEL", None)

    assert enhance_engine.is_available() is False

    with pytest.raises(RuntimeError, match="EDSR x2 model is not installed"):
        enhance_engine.enhance(make_png())


def test_enhance_engine_unavailable_when_model_too_small(monkeypatch, tmp_path):
    small_model = tmp_path / "small_edsr.pb"
    small_model.write_bytes(b"small")  # < 1MB
    monkeypatch.setenv("AI_ENHANCE_MODEL_PATH", str(small_model))
    monkeypatch.setattr(enhance_engine, "_MODEL", None)

    assert enhance_engine.is_available() is False


def test_enhance_engine_success_with_mocked_cv2(monkeypatch, tmp_path):
    model_file = tmp_path / "EDSR_x2.pb"
    model_file.write_bytes(b"x" * 2_000_000)  # >= 1MB
    monkeypatch.setenv("AI_ENHANCE_MODEL_PATH", str(model_file))
    monkeypatch.setattr(enhance_engine, "_MODEL", None)

    class MockSuperRes:
        def readModel(self, path):
            pass
        def setModel(self, name, scale):
            pass
        def upsample(self, img):
            import numpy as np
            h, w = img.shape[:2]
            return np.zeros((h * 2, w * 2, 3), dtype=np.uint8)

    class MockCv2:
        COLOR_RGB2BGR = 4
        COLOR_BGR2RGB = 3
        class dnn_superres:
            @staticmethod
            def DnnSuperResImpl_create():
                return MockSuperRes()
        @staticmethod
        def cvtColor(arr, code):
            return arr

    import sys
    monkeypatch.setitem(sys.modules, "cv2", MockCv2)

    assert enhance_engine.is_available() is True

    result_bytes = enhance_engine.enhance(make_png(50, 50))
    assert isinstance(result_bytes, bytes)
    assert len(result_bytes) > 0


def test_enhance_engine_large_image_downscale(monkeypatch, tmp_path):
    model_file = tmp_path / "EDSR_x2.pb"
    model_file.write_bytes(b"x" * 2_000_000)
    monkeypatch.setenv("AI_ENHANCE_MODEL_PATH", str(model_file))
    monkeypatch.setattr(enhance_engine, "_MODEL", None)

    class MockSuperRes:
        def readModel(self, path):
            pass
        def setModel(self, name, scale):
            pass
        def upsample(self, img):
            import numpy as np
            h, w = img.shape[:2]
            return np.zeros((h * 2, w * 2, 3), dtype=np.uint8)

    class MockCv2:
        COLOR_RGB2BGR = 4
        COLOR_BGR2RGB = 3
        class dnn_superres:
            @staticmethod
            def DnnSuperResImpl_create():
                return MockSuperRes()
        @staticmethod
        def cvtColor(arr, code):
            return arr

    import sys
    monkeypatch.setitem(sys.modules, "cv2", MockCv2)

    # Large image exceeding 4M pixels / 2048 max dimension
    large_png = make_png(3000, 3000)
    result_bytes = enhance_engine.enhance(large_png)
    assert isinstance(result_bytes, bytes)
    assert len(result_bytes) > 0


def test_enhance_engine_invalid_image_data(monkeypatch, tmp_path):
    model_file = tmp_path / "EDSR_x2.pb"
    model_file.write_bytes(b"x" * 2_000_000)
    monkeypatch.setenv("AI_ENHANCE_MODEL_PATH", str(model_file))
    monkeypatch.setattr(enhance_engine, "_MODEL", None)

    class MockSuperRes:
        def readModel(self, path):
            pass
        def setModel(self, name, scale):
            pass
        def upsample(self, img):
            return img

    class MockCv2:
        COLOR_RGB2BGR = 4
        COLOR_BGR2RGB = 3
        class dnn_superres:
            @staticmethod
            def DnnSuperResImpl_create():
                return MockSuperRes()
        @staticmethod
        def cvtColor(arr, code):
            return arr

    import sys
    monkeypatch.setitem(sys.modules, "cv2", MockCv2)

    with pytest.raises(Exception):
        enhance_engine.enhance(b"not-an-image")

