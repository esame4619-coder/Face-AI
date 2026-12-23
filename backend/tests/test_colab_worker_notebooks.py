import json
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]


def _notebook_source(relative_path):
    notebook = json.loads((REPOSITORY_ROOT / relative_path).read_text(encoding="utf-8"))
    return "\\n".join(
        line
        for cell in notebook.get("cells", [])
        for line in cell.get("source", [])
    )


def test_chatterbox_arabic_notebook_pins_compatible_cuda_torch_stack():
    source = _notebook_source("deploy/Chatterbox-Arabic-Colab-Worker.ipynb")
    assert "torch=={TORCH_VERSION}+{CUDA_TAG}" in source
    assert "torchvision=={TORCHVISION_VERSION}+{CUDA_TAG}" in source
    assert "TORCH_VERSION = '2.7.1'" in source
    assert "TORCHVISION_VERSION = '0.22.1'" in source
    assert "torchaudio=={TORCH_VERSION}+{CUDA_TAG}" in source
    assert "actual != expected" in source


def test_chatterbox_dynamic_worker_notebook_pins_compatible_cuda_torch_stack():
    source = _notebook_source("deploy/Chatterbox-Voice-Worker-Colab.ipynb")
    assert "torch=={TORCH}+{CUDA}" in source
    assert "torchvision=={TORCHVISION}+{CUDA}" in source
    assert "torchaudio=={TORCH}+{CUDA}" in source
    assert "TORCHVISION = '0.22.1'" in source



def test_all_dynamic_audio_and_media_notebooks_use_stable_manager_discovery():
    chatterbox = _notebook_source("deploy/Chatterbox-Arabic-Colab-Worker.ipynb")
    music = _notebook_source("deploy/ACE-Step-Music-Colab-Worker.ipynb")
    media = _notebook_source("deploy/General-AI-FFmpeg-Media-Worker.ipynb")
    facefusion = _notebook_source("deploy/Face-AI-Colab-Temporary-Server.ipynb")

    discovery = "feature/shorts-studio-research/backend-discovery.json"
    assert discovery in chatterbox
    assert discovery in music
    assert discovery in media
    assert discovery in facefusion
    assert "capabilities': ['faceswap-image','faceswap-video','video-detect','enhance']" in facefusion
    assert "registration_token = getpass(" in facefusion
    assert "AI-Studio-Manager-Colab" not in facefusion
    assert "capabilities': ['voice']" in chatterbox
    assert "capabilities': ['songs']" in music
    assert "capabilities':['voice-effects','shorts']" in media
    assert "time.sleep(45)" in chatterbox
    assert "time.sleep(45)" in music
    assert "time.sleep(45)" in media
    assert "ipywidgets" not in chatterbox
    assert "ipywidgets" not in music
    assert "registration_token = getpass(" in music
    assert "API_KEY = secrets.token_urlsafe(32)" in music
    assert "ACESTEP_URL" not in music
    assert "registration_token = getpass(" in chatterbox
    assert "WORKER_KEY = secrets.token_urlsafe(32)" in chatterbox
    assert "CHATTERBOX_URL" not in chatterbox
    assert "ipywidgets" not in media
    assert "from IPython.display" not in media
    assert "أدوات واجهة إضافية" in media
    assert "registration_token=getpass(" in media
    assert "WORKER_API_KEY = secrets.token_urlsafe(32)" in media
