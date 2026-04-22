from __future__ import annotations

import json
import os
import subprocess
import tempfile
import uuid
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from config import DEMO_OUTPUT_DIR


@dataclass
class MusicGenerationResult:
    task_id: str
    provider: str
    used_fallback: bool
    status: str
    output_path: str | None
    generation_prompt: str
    summary: str
    device: str | None = None
    duration_seconds_estimate: float | None = None
    error: str | None = None
    cache_hit: bool = False


class MusicGenService:
    """
    统一的音乐生成服务接口。

    当前阶段：
    - 默认输出结构化任务结果
    - 使用 fallback provider
    - 预留真实 MusicGen / AudioCraft 接入点
    """

    def __init__(self) -> None:
        self.provider = os.getenv("MUSICGEN_PROVIDER", "musicgen-small")
        self.model_name = os.getenv("MUSICGEN_MODEL", "facebook/musicgen-small")
        self.python_bin = os.getenv(
            "MUSIC_AI_PYTHON",
            "/home/shaomy/.pyenv/versions/music_ai_course/bin/python",
        )
        self.timeout_seconds = int(os.getenv("MUSICGEN_TIMEOUT_SECONDS", "900"))

    def generate(
        self,
        generation_prompt: str,
        source_file_name: str,
        source_file_bytes: bytes | None = None,
    ) -> MusicGenerationResult:
        task_id = uuid.uuid4().hex[:8]
        output_path = self._prepare_output_path(source_file_name, task_id)
        cache_key = self._build_cache_key(generation_prompt, source_file_bytes)
        cached_output = self._cached_output_path(cache_key)
        if cached_output.exists():
            return MusicGenerationResult(
                task_id=task_id,
                provider=self.provider,
                used_fallback=False,
                status="generated",
                output_path=str(cached_output),
                generation_prompt=generation_prompt,
                summary="命中已缓存的 MusicGen 音频结果。",
                cache_hit=True,
            )

        if self.provider == "fallback":
            placeholder = output_path.with_suffix(".txt")
            placeholder.write_text(
                "This is a placeholder artifact for a future MusicGen output.\n",
                encoding="utf-8",
            )
            return MusicGenerationResult(
                task_id=task_id,
                provider="fallback",
                used_fallback=True,
                status="planned",
                output_path=str(placeholder),
                generation_prompt=generation_prompt,
                summary=(
                    "当前为生成接口占位模式，系统已生成 MusicGen 风格控制提示。"
                    "后续接入真实模型后，这里将输出实际改写音频。"
                ),
            )

        audio_prompt_path = None
        try:
            if source_file_bytes:
                audio_prompt_path = self._write_audio_prompt_tempfile(source_file_name, source_file_bytes)
            payload = self._run_musicgen_subprocess(generation_prompt, output_path, audio_prompt_path)
            self._promote_to_cache(output_path, cached_output)
            return MusicGenerationResult(
                task_id=task_id,
                provider=self.provider,
                used_fallback=False,
                status="generated",
                output_path=str(cached_output),
                generation_prompt=generation_prompt,
                summary=(
                    "已使用真实 MusicGen 模型生成音频输出。"
                    "当前版本采用 audio-prompted generation，会结合原曲片段与目标描述生成更像改写的结果。"
                ),
                device=payload.get("device"),
                duration_seconds_estimate=payload.get("duration_seconds_estimate"),
                cache_hit=False,
            )
        except Exception as exc:
            placeholder = output_path.with_suffix(".txt")
            placeholder.write_text(
                f"MusicGen generation failed: {exc}\n",
                encoding="utf-8",
            )
            return MusicGenerationResult(
                task_id=task_id,
                provider="fallback",
                used_fallback=True,
                status="failed",
                output_path=str(placeholder),
                generation_prompt=generation_prompt,
                summary="真实 MusicGen 生成失败，已回退到错误产物记录。",
                error=str(exc),
            )
        finally:
            if audio_prompt_path:
                try:
                    os.remove(audio_prompt_path)
                except OSError:
                    pass

    def _prepare_output_path(self, source_file_name: str, task_id: str) -> Path:
        DEMO_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        stem = Path(source_file_name).stem
        return DEMO_OUTPUT_DIR / f"{stem}_rewrite_{task_id}.wav"

    def _run_musicgen_subprocess(self, generation_prompt: str, output_path: Path, audio_prompt_path: str | None) -> dict:
        script_path = Path(__file__).resolve().parent / "musicgen_subprocess.py"
        command = [
            self.python_bin,
            str(script_path),
            "--prompt",
            generation_prompt,
            "--output",
            str(output_path),
            "--model-name",
            self.model_name,
        ]
        if audio_prompt_path:
            command.extend(["--audio-prompt", audio_prompt_path])
        completed = subprocess.run(
            command,
            cwd=str(Path(__file__).resolve().parents[2]),
            capture_output=True,
            text=True,
            check=True,
            timeout=self.timeout_seconds,
        )
        return json.loads(completed.stdout)

    def _write_audio_prompt_tempfile(self, source_file_name: str, source_file_bytes: bytes) -> str:
        suffix = Path(source_file_name).suffix or ".wav"
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as handle:
            handle.write(source_file_bytes)
            return handle.name

    def _build_cache_key(self, generation_prompt: str, source_file_bytes: bytes | None) -> str:
        digest = sha256()
        digest.update(generation_prompt.encode("utf-8"))
        if source_file_bytes:
            digest.update(source_file_bytes)
        digest.update(self.model_name.encode("utf-8"))
        return digest.hexdigest()[:24]

    def _cached_output_path(self, cache_key: str) -> Path:
        DEMO_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        return DEMO_OUTPUT_DIR / f"musicgen_cache_{cache_key}.wav"

    def _promote_to_cache(self, source_path: Path, cached_path: Path) -> None:
        if source_path != cached_path:
            cached_path.write_bytes(source_path.read_bytes())
            try:
                source_path.unlink()
            except OSError:
                pass
