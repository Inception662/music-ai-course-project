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
CACHE_DIR = PROJECT_ROOT / "data" / "cache" / "clap"
PYENV_PYTHON = os.getenv("MUSIC_AI_PYTHON", sys.executable)
CLAP_TIMEOUT_SECONDS = int(os.getenv("CLAP_TIMEOUT_SECONDS", "90"))

LABEL_LIBRARY = [
    {"id": "sad_piano", "text": "sad piano music", "display": "悲伤钢琴 / 低唤醒抒情"},
    {"id": "happy_upbeat", "text": "happy upbeat music", "display": "欢快明亮 / 高激活"},
    {"id": "calm_ambient", "text": "calm ambient music", "display": "平静氛围 / 低密度"},
    {"id": "tense_suspense", "text": "tense suspense soundtrack", "display": "紧张悬疑 / 张力推进"},
    {"id": "dreamy_atmospheric", "text": "dreamy atmospheric music", "display": "梦幻漂浮 / 氛围感"},
    {"id": "cinematic_ending", "text": "cinematic emotional ending", "display": "电影结尾 / 情绪叙事"},
    {"id": "lonely_rainy", "text": "lonely rainy night music", "display": "雨夜孤独 / 回忆感"},
    {"id": "healing_warm", "text": "healing warm instrumental music", "display": "治愈温暖 / 柔和器乐"},
]

DEFAULT_LABELS = [item["text"] for item in LABEL_LIBRARY]
DISPLAY_BY_TEXT = {item["text"]: item["display"] for item in LABEL_LIBRARY}
ID_BY_TEXT = {item["text"]: item["id"] for item in LABEL_LIBRARY}


@dataclass
class ClapMatchResult:
    top_label: str
    top_display: str
    top_id: str
    scores: list[dict]
    provider: str
    used_fallback: bool
    cache_hit: bool
    error: str | None = None


def match_audio_to_text_labels(
    file_bytes: bytes,
    file_name: str,
    labels: list[str] | None = None,
) -> ClapMatchResult:
    labels = labels or DEFAULT_LABELS

    if not Path(PYENV_PYTHON).exists():
        return ClapMatchResult(
            top_label="fallback",
            top_display="启发式回退",
            top_id="fallback",
            scores=[],
            provider="fallback",
            used_fallback=True,
            cache_hit=False,
            error=f"python not found: {PYENV_PYTHON}",
        )

    cache_key = _build_cache_key(file_bytes, labels)
    cached = _load_cached_result(cache_key)
    if cached is not None:
        return cached

    suffix = Path(file_name).suffix or ".wav"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as audio_file:
        audio_file.write(file_bytes)
        audio_path = audio_file.name

    try:
        payload = _run_clap_subprocess(audio_path, labels)
        result = ClapMatchResult(
            top_label=payload["top_label"],
            top_display=DISPLAY_BY_TEXT.get(payload["top_label"], payload["top_label"]),
            top_id=ID_BY_TEXT.get(payload["top_label"], "custom"),
            scores=_format_scores(payload["scores"]),
            provider="clap",
            used_fallback=False,
            cache_hit=False,
            error=None,
        )
        _write_cached_result(cache_key, result)
        return result
    except Exception as exc:
        return ClapMatchResult(
            top_label="fallback",
            top_display="启发式回退",
            top_id="fallback",
            scores=[],
            provider="fallback",
            used_fallback=True,
            cache_hit=False,
            error=str(exc),
        )
    finally:
        try:
            os.remove(audio_path)
        except OSError:
            pass


def _run_clap_subprocess(audio_path: str, labels: list[str]) -> dict:
    script_path = PROJECT_ROOT / "app" / "services" / "clap_subprocess.py"
    command = [
        PYENV_PYTHON,
        str(script_path),
        "--audio",
        audio_path,
        "--labels-json",
        json.dumps(labels, ensure_ascii=False),
    ]
    completed = subprocess.run(
        command,
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        check=True,
        timeout=CLAP_TIMEOUT_SECONDS,
    )
    try:
        return json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"CLAP returned invalid JSON: {completed.stderr or completed.stdout}") from exc


def _build_cache_key(file_bytes: bytes, labels: list[str]) -> str:
    digest = sha256()
    digest.update(file_bytes)
    digest.update(json.dumps(labels, ensure_ascii=False, sort_keys=True).encode("utf-8"))
    return digest.hexdigest()


def _cache_path(cache_key: str) -> Path:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    return CACHE_DIR / f"{cache_key}.json"


def _load_cached_result(cache_key: str) -> ClapMatchResult | None:
    path = _cache_path(cache_key)
    if not path.exists():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return ClapMatchResult(
        top_label=payload["top_label"],
        top_display=payload["top_display"],
        top_id=payload["top_id"],
        scores=payload["scores"],
        provider=payload["provider"],
        used_fallback=payload["used_fallback"],
        cache_hit=True,
        error=payload.get("error"),
    )


def _write_cached_result(cache_key: str, result: ClapMatchResult) -> None:
    path = _cache_path(cache_key)
    path.write_text(
        json.dumps(
            {
                "top_label": result.top_label,
                "top_display": result.top_display,
                "top_id": result.top_id,
                "scores": result.scores,
                "provider": result.provider,
                "used_fallback": result.used_fallback,
                "error": result.error,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


def _format_scores(scores: list[dict]) -> list[dict]:
    return [
        {
            "label": item["label"],
            "display": DISPLAY_BY_TEXT.get(item["label"], item["label"]),
            "id": ID_BY_TEXT.get(item["label"], "custom"),
            "score": item["score"],
        }
        for item in scores
    ]
