from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
BASIC_PITCH_CACHE_DIR = PROJECT_ROOT / "data" / "cache" / "basic_pitch"
PYENV_PYTHON = os.getenv("MUSIC_AI_PYTHON", sys.executable)
BASIC_PITCH_TIMEOUT_SECONDS = int(os.getenv("BASIC_PITCH_TIMEOUT_SECONDS", "300"))


@dataclass
class BasicPitchResult:
    provider: str
    used_fallback: bool
    cache_hit: bool
    midi_path: str | None
    note_count: int | None
    avg_pitch: float | None
    pitch_min: int | None
    pitch_max: int | None
    avg_note_duration: float | None
    error: str | None = None


def transcribe_audio(file_name: str, file_bytes: bytes | None) -> BasicPitchResult:
    if not file_bytes:
        return _fallback("missing audio bytes")

    cache_key = _build_cache_key(file_bytes)
    cached = _load_cached(cache_key)
    if cached:
        return cached

    suffix = Path(file_name).suffix or ".wav"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as audio_file:
        audio_file.write(file_bytes)
        audio_path = audio_file.name

    midi_path = BASIC_PITCH_CACHE_DIR / f"{cache_key}.mid"
    try:
        payload = _run_subprocess(audio_path, midi_path)
        result = BasicPitchResult(
            provider="basic_pitch",
            used_fallback=False,
            cache_hit=False,
            midi_path=payload["midi_path"],
            note_count=payload["note_count"],
            avg_pitch=payload["avg_pitch"],
            pitch_min=payload["pitch_min"],
            pitch_max=payload["pitch_max"],
            avg_note_duration=payload["avg_note_duration"],
        )
        _write_cached(cache_key, result)
        return result
    except Exception as exc:
        return _fallback(str(exc))
    finally:
        try:
            os.remove(audio_path)
        except OSError:
            pass


def _run_subprocess(audio_path: str, midi_path: Path) -> dict:
    BASIC_PITCH_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    script_path = PROJECT_ROOT / "app" / "services" / "basic_pitch_subprocess.py"
    completed = subprocess.run(
        [
            PYENV_PYTHON,
            str(script_path),
            "--audio",
            audio_path,
            "--midi-out",
            str(midi_path),
        ],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        check=True,
        timeout=BASIC_PITCH_TIMEOUT_SECONDS,
    )
    try:
        return json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Basic Pitch returned invalid JSON: {completed.stderr or completed.stdout}") from exc


def _build_cache_key(file_bytes: bytes) -> str:
    return sha256(file_bytes).hexdigest()[:24]


def _cache_meta_path(cache_key: str) -> Path:
    BASIC_PITCH_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    return BASIC_PITCH_CACHE_DIR / f"{cache_key}.json"


def _load_cached(cache_key: str) -> BasicPitchResult | None:
    path = _cache_meta_path(cache_key)
    if not path.exists():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return BasicPitchResult(
        provider=payload["provider"],
        used_fallback=payload["used_fallback"],
        cache_hit=True,
        midi_path=payload["midi_path"],
        note_count=payload["note_count"],
        avg_pitch=payload["avg_pitch"],
        pitch_min=payload["pitch_min"],
        pitch_max=payload["pitch_max"],
        avg_note_duration=payload["avg_note_duration"],
        error=payload.get("error"),
    )


def _write_cached(cache_key: str, result: BasicPitchResult) -> None:
    _cache_meta_path(cache_key).write_text(
        json.dumps(
            {
                "provider": result.provider,
                "used_fallback": result.used_fallback,
                "midi_path": result.midi_path,
                "note_count": result.note_count,
                "avg_pitch": result.avg_pitch,
                "pitch_min": result.pitch_min,
                "pitch_max": result.pitch_max,
                "avg_note_duration": result.avg_note_duration,
                "error": result.error,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


def _fallback(error: str) -> BasicPitchResult:
    return BasicPitchResult(
        provider="fallback",
        used_fallback=True,
        cache_hit=False,
        midi_path=None,
        note_count=None,
        avg_pitch=None,
        pitch_min=None,
        pitch_max=None,
        avg_note_duration=None,
        error=error,
    )
