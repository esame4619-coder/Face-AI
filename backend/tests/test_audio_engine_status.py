import asyncio

import audio_engines


def test_audio_status_marks_dynamic_voice_worker_online(monkeypatch):
    async def static_offline(*_args):
        return {"configured": False, "online": False}

    async def dynamic_health(capability):
        assert capability in {"voice", "songs"}
        return [{"name": f"{capability}-worker", "online": True}]

    monkeypatch.setattr(audio_engines, "_probe_audio_engine", static_offline)
    monkeypatch.setattr(audio_engines, "_probe_dynamic_workers", dynamic_health)

    result = asyncio.run(audio_engines.audio_engines_status())

    voice = result["voice_clone"]
    music = result["music_generation"]
    assert voice["configured"] is True
    assert voice["online"] is True
    assert voice["engine"] == "Chatterbox-Multilingual"
    assert voice["dynamic_workers_registered"] == 1
    assert voice["dynamic_workers_online"] == 1
    assert music["online"] is True


def test_audio_status_does_not_mark_unhealthy_dynamic_worker_online(monkeypatch):
    async def static_offline(*_args):
        return {"configured": False, "online": False}

    async def dynamic_health(_capability):
        return [{"name": "worker", "online": False}]

    monkeypatch.setattr(audio_engines, "_probe_audio_engine", static_offline)
    monkeypatch.setattr(audio_engines, "_probe_dynamic_workers", dynamic_health)

    result = asyncio.run(audio_engines.audio_engines_status())

    voice = result["voice_clone"]
    assert voice["configured"] is True
    assert voice["online"] is False
    assert voice["dynamic_workers_available"] is True
    assert voice["dynamic_workers_online"] == 0
