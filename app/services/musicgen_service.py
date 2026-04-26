from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import uuid
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

import numpy as np
import soundfile as sf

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
        self.python_bin = os.getenv("MUSIC_AI_PYTHON", sys.executable)
        self.timeout_seconds = int(os.getenv("MUSICGEN_TIMEOUT_SECONDS", "900"))

    def generate(
        self,
        generation_prompt: str,
        source_file_name: str,
        source_file_bytes: bytes | None = None,
        audio_prompt_seconds: float = 8.0,
        max_new_tokens: int = 1500,
        output_duration_seconds: float = 20.0,
    ) -> MusicGenerationResult:
        task_id = uuid.uuid4().hex[:8]
        output_path = self._prepare_output_path(source_file_name, task_id)
        cache_key = self._build_cache_key(
            generation_prompt,
            source_file_bytes,
            audio_prompt_seconds,
            max_new_tokens,
            output_duration_seconds,
        )
        cached_output = self._cached_output_path(cache_key)
        if cached_output.exists():
            return MusicGenerationResult(
                task_id=task_id,
                provider=self.provider,
                used_fallback=False,
                status="generated",
                output_path=str(cached_output),
                generation_prompt=generation_prompt,
                summary="命中已缓存的 MusicGen 改写音频结果，已裁掉原始提示片段。",
                duration_seconds_estimate=output_duration_seconds,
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
                    "后续接入真实模型后，这里将输出裁掉原始提示片段后的 20 秒改写音频。"
                ),
                duration_seconds_estimate=output_duration_seconds,
            )

        audio_prompt_path = None
        try:
            if source_file_bytes:
                audio_prompt_path = self._write_audio_prompt_tempfile(source_file_name, source_file_bytes)
            payload = self._run_musicgen_subprocess(
                generation_prompt,
                output_path,
                audio_prompt_path,
                audio_prompt_seconds,
                max_new_tokens,
            )
            self._trim_prompt_and_fit_duration(
                output_path,
                trim_seconds=audio_prompt_seconds if audio_prompt_path else 0.0,
                target_duration_seconds=output_duration_seconds,
            )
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
                    "当前版本采用 audio-prompted generation，并在输出前裁掉原始提示片段，只保留 20 秒改写内容。"
                ),
                device=payload.get("device"),
                duration_seconds_estimate=output_duration_seconds,
                cache_hit=False,
            )
        except Exception as exc:
            placeholder = self._write_failure_artifact(output_path, exc)
            return MusicGenerationResult(
                task_id=task_id,
                provider="fallback",
                used_fallback=True,
                status="planned",
                output_path=str(placeholder),
                generation_prompt=generation_prompt,
                summary="真实 MusicGen 生成不可用，已保留结构化改写提示并继续返回结果。",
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

    def _run_musicgen_subprocess(
        self,
        generation_prompt: str,
        output_path: Path,
        audio_prompt_path: str | None,
        audio_prompt_seconds: float,
        max_new_tokens: int,
    ) -> dict:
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
            "--max-new-tokens",
            str(max_new_tokens),
            "--audio-prompt-seconds",
            str(audio_prompt_seconds),
        ]
        if audio_prompt_path:
            command.extend(["--audio-prompt", audio_prompt_path])
        try:
            completed = subprocess.run(
                command,
                cwd=str(Path(__file__).resolve().parents[2]),
                capture_output=True,
                text=True,
                check=True,
                timeout=self.timeout_seconds,
            )
        except subprocess.CalledProcessError as exc:
            detail = exc.stderr or exc.stdout or str(exc)
            raise RuntimeError(f"MusicGen subprocess failed: {detail}") from exc
        try:
            return json.loads(completed.stdout)
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"MusicGen returned invalid JSON: {completed.stderr or completed.stdout}") from exc

    def _write_audio_prompt_tempfile(self, source_file_name: str, source_file_bytes: bytes) -> str:
        suffix = Path(source_file_name).suffix or ".wav"
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as handle:
            handle.write(source_file_bytes)
            return handle.name

    def _build_cache_key(
        self,
        generation_prompt: str,
        source_file_bytes: bytes | None,
        audio_prompt_seconds: float,
        max_new_tokens: int,
        output_duration_seconds: float,
    ) -> str:
        digest = sha256()
        digest.update(generation_prompt.encode("utf-8"))
        if source_file_bytes:
            digest.update(source_file_bytes)
        digest.update(self.model_name.encode("utf-8"))
        digest.update(str(audio_prompt_seconds).encode("utf-8"))
        digest.update(str(max_new_tokens).encode("utf-8"))
        digest.update(str(output_duration_seconds).encode("utf-8"))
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

    def _trim_prompt_and_fit_duration(
        self,
        output_path: Path,
        trim_seconds: float,
        target_duration_seconds: float,
    ) -> None:
        samples, sample_rate = sf.read(output_path, always_2d=False)
        if getattr(samples, "ndim", 1) > 1:
            samples = samples.mean(axis=1)
        samples = np.asarray(samples, dtype=np.float32)

        trim_samples = int(max(0.0, trim_seconds) * sample_rate)
        if trim_samples < len(samples):
            samples = samples[trim_samples:]
        else:
            samples = np.zeros(int(target_duration_seconds * sample_rate), dtype=np.float32)

        target_samples = int(target_duration_seconds * sample_rate)
        if len(samples) == 0:
            samples = np.zeros(target_samples, dtype=np.float32)
        elif len(samples) < target_samples:
            repeats = int(np.ceil(target_samples / len(samples)))
            samples = np.tile(samples, repeats)
        samples = samples[:target_samples]

        fade_samples = min(int(0.08 * sample_rate), len(samples) // 2)
        if fade_samples > 0:
            fade_in = np.linspace(0.0, 1.0, fade_samples, dtype=np.float32)
            fade_out = np.linspace(1.0, 0.0, fade_samples, dtype=np.float32)
            samples[:fade_samples] *= fade_in
            samples[-fade_samples:] *= fade_out

        peak = float(np.max(np.abs(samples))) if len(samples) else 0.0
        if peak > 0:
            samples = samples / peak * 0.9
        sf.write(output_path, samples.astype(np.float32), sample_rate)

    def _write_failure_artifact(self, output_path: Path, error: Exception) -> Path:
        placeholder = output_path.with_suffix(".txt")
        placeholder.write_text(
            f"MusicGen generation was unavailable.\nError: {error}\n",
            encoding="utf-8",
        )
        return placeholder
