from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from prompts.rewrite_prompts import build_rewrite_prompt
from services.analysis_pipeline import run_analysis
from services.audio_preprocess import GENERATED_REWRITE_SECONDS, MAX_DURATION_SECONDS, extract_representative_segment
from services.audio_rewrite_service import generate_audio_rewrite_variants
from services.basic_pitch_service import transcribe_audio
from services.musicgen_service import MusicGenService
from services.symbolic_rewrite_service import generate_symbolic_variants


def build_rewrite_plan(
    file_name: str,
    file_bytes: bytes | None,
    target_emotion: str,
    target_atmosphere: str,
    rewrite_strength: float,
    preserve_amount: float,
    prompt: str,
    generation_mode: str = "demo",
) -> dict:
    representative_segment = _safe_extract_segment(file_bytes)
    working_file_bytes = representative_segment["bytes"] if representative_segment else file_bytes
    working_file_name = f"{Path(file_name).stem}_segment.wav" if representative_segment else file_name

    analysis_result = _safe_run_analysis(working_file_name, working_file_bytes)
    transcription = _safe_transcribe_audio(working_file_name, working_file_bytes)
    controls = {
        "target_emotion": target_emotion,
        "target_atmosphere": target_atmosphere,
        "rewrite_strength": rewrite_strength,
        "preserve_amount": preserve_amount,
        "generation_mode": generation_mode,
        "rewrite_mode": "30 秒上传内的 15 秒代表片段改写",
        "max_input_seconds": MAX_DURATION_SECONDS,
        "rewrite_output_seconds": GENERATED_REWRITE_SECONDS,
        "tempo_shift": "-12%",
        "mode_shift": "toward minor",
        "brightness": "reduced",
        "reverb": "increased",
        "dynamic_range": "slightly compressed",
    }
    source_summary = _build_source_summary(analysis_result)
    transcription_summary = _build_transcription_summary(transcription)
    variants = _build_variants(
        file_name=working_file_name,
        file_bytes=working_file_bytes,
        transcription=transcription,
        source_summary=source_summary,
        transcription_summary=transcription_summary,
        target_emotion=target_emotion,
        target_atmosphere=target_atmosphere,
        preserve_amount=preserve_amount,
        rewrite_strength=rewrite_strength,
        user_prompt=prompt,
        generation_mode=generation_mode,
    )

    return {
        "file_name": file_name,
        "controls": controls,
        "segment": representative_segment,
        "source_summary": source_summary,
        "transcription_summary": transcription_summary,
        "transcription": {
            "provider": transcription.provider,
            "used_fallback": transcription.used_fallback,
            "cache_hit": transcription.cache_hit,
            "midi_path": transcription.midi_path,
            "note_count": transcription.note_count,
            "avg_pitch": transcription.avg_pitch,
            "pitch_min": transcription.pitch_min,
            "pitch_max": transcription.pitch_max,
            "avg_note_duration": transcription.avg_note_duration,
            "error": transcription.error,
        },
        "rewrite_summary": (
            f"目标是把原曲的代表性片段重构为“{target_emotion} + {target_atmosphere}”。"
            f"当前版本最多读取上传音频前 {MAX_DURATION_SECONDS} 秒，自动选取其中一个经典片段作为改写依据，"
            f"并输出轻改写版和强改写版两段各 {GENERATED_REWRITE_SECONDS:.0f} 秒的改写音频。"
            "如果使用 MusicGen 音频提示，系统会在保存结果前裁掉开头属于原片段提示的部分。"
        ),
        "variants": variants,
        "prompt": prompt,
    }


def _build_source_summary(analysis_result: dict | None) -> str:
    if not analysis_result:
        return "原曲摘要暂不可用，因此当前改写主要依据目标情绪和氛围描述生成。"

    return (
        f"原曲情感为 {analysis_result['emotion']}，氛围为 {analysis_result['atmosphere']}，"
        f"风格倾向为 {analysis_result['style']}。关键特征包括："
        f"{'，'.join(analysis_result['summary_lines'][:3])}。"
    )


def _build_transcription_summary(transcription: object) -> str:
    if getattr(transcription, "used_fallback", True) or not getattr(transcription, "note_count", None):
        return "旋律摘要不可用，当前改写主要依赖原曲音频片段和分析结果。"

    return (
        f"detected melody with {transcription.note_count} notes, "
        f"average pitch {transcription.avg_pitch}, "
        f"pitch range {transcription.pitch_min} to {transcription.pitch_max}, "
        f"average note duration {transcription.avg_note_duration} seconds"
    )


def _build_variants(
    file_name: str,
    file_bytes: bytes | None,
    transcription: object,
    source_summary: str,
    transcription_summary: str,
    target_emotion: str,
    target_atmosphere: str,
    preserve_amount: float,
    rewrite_strength: float,
    user_prompt: str,
    generation_mode: str,
) -> dict:
    light_prompt = build_rewrite_prompt(
        source_summary=source_summary,
        transcription_summary=transcription_summary,
        target_emotion=target_emotion,
        target_atmosphere=target_atmosphere,
        preserve_amount=max(preserve_amount, 0.72),
        rewrite_strength=min(rewrite_strength, 0.45),
        user_prompt=(
            f"{user_prompt} Keep the original melodic identity relatively clear, "
            "but do not include the raw source audio prompt at the beginning of the final output."
        ),
    )
    strong_prompt = build_rewrite_prompt(
        source_summary=source_summary,
        transcription_summary=transcription_summary,
        target_emotion=target_emotion,
        target_atmosphere=target_atmosphere,
        preserve_amount=min(preserve_amount, 0.45),
        rewrite_strength=max(rewrite_strength, 0.78),
        user_prompt=(
            f"{user_prompt} Make the emotional shift more obvious and stylized. "
            "Do not include the raw source audio prompt at the beginning of the final output."
        ),
    )

    if getattr(transcription, "midi_path", None) and not getattr(transcription, "used_fallback", True):
        try:
            variants = generate_symbolic_variants(
                midi_path=transcription.midi_path,
                target_emotion=target_emotion,
                target_atmosphere=target_atmosphere,
                preserve_amount=preserve_amount,
                rewrite_strength=rewrite_strength,
                source_stem=Path(file_name).stem,
            )
            return {
                "light": _serialize_symbolic_result("轻改写版", light_prompt, variants["light"]),
                "strong": _serialize_symbolic_result("强改写版", strong_prompt, variants["strong"]),
            }
        except Exception as exc:
            source_summary = f"{source_summary}\n\n符号级改写暂不可用，已回退到稳定音频改写链路：{exc}"

    if file_bytes:
        try:
            variants = generate_audio_rewrite_variants(
                source_file_bytes=file_bytes,
                target_emotion=target_emotion,
                target_atmosphere=target_atmosphere,
                source_stem=Path(file_name).stem,
            )
            return {
                "light": _serialize_audio_rewrite_result("轻改写版", light_prompt, variants["light"]),
                "strong": _serialize_audio_rewrite_result("强改写版", strong_prompt, variants["strong"]),
            }
        except Exception as exc:
            source_summary = f"{source_summary}\n\n稳定音频改写暂不可用，已回退到 MusicGen 链路：{exc}"

    service = MusicGenService()
    if generation_mode == "fast":
        light_audio_prompt_seconds = 6.0
        strong_audio_prompt_seconds = 6.0
        light_max_new_tokens = 1300
        strong_max_new_tokens = 1300
    else:
        light_audio_prompt_seconds = 8.0
        strong_audio_prompt_seconds = 8.0
        light_max_new_tokens = 1500
        strong_max_new_tokens = 1500

    light_result = service.generate(
        generation_prompt=light_prompt,
        source_file_name=f"{Path(file_name).stem}_light.wav",
        source_file_bytes=file_bytes,
        audio_prompt_seconds=light_audio_prompt_seconds,
        max_new_tokens=light_max_new_tokens,
        output_duration_seconds=GENERATED_REWRITE_SECONDS,
    )
    strong_result = service.generate(
        generation_prompt=strong_prompt,
        source_file_name=f"{Path(file_name).stem}_strong.wav",
        source_file_bytes=file_bytes,
        audio_prompt_seconds=strong_audio_prompt_seconds,
        max_new_tokens=strong_max_new_tokens,
        output_duration_seconds=GENERATED_REWRITE_SECONDS,
    )

    return {
        "light": _serialize_generation_result("轻改写版", light_prompt, light_result),
        "strong": _serialize_generation_result("强改写版", strong_prompt, strong_result),
    }


def _safe_extract_segment(file_bytes: bytes | None) -> dict | None:
    if not file_bytes:
        return None
    try:
        return extract_representative_segment(file_bytes)
    except Exception:
        return None


def _safe_run_analysis(file_name: str, file_bytes: bytes | None) -> dict | None:
    if not file_bytes:
        return None
    try:
        return run_analysis(file_name, file_bytes, analyze_mode="完整分析")
    except Exception:
        return None


def _safe_transcribe_audio(file_name: str, file_bytes: bytes | None) -> object:
    try:
        return transcribe_audio(file_name, file_bytes)
    except Exception as exc:
        return SimpleNamespace(
            provider="fallback",
            used_fallback=True,
            cache_hit=False,
            midi_path=None,
            note_count=None,
            avg_pitch=None,
            pitch_min=None,
            pitch_max=None,
            avg_note_duration=None,
            error=str(exc),
        )


def _serialize_generation_result(label: str, prompt: str, result: object) -> dict:
    return {
        "label": label,
        "generation_prompt": prompt,
        "task_id": result.task_id,
        "provider": result.provider,
        "used_fallback": result.used_fallback,
        "status": result.status,
        "output_path": result.output_path,
        "summary": result.summary,
        "device": result.device,
        "duration_seconds_estimate": result.duration_seconds_estimate,
        "error": result.error,
        "cache_hit": result.cache_hit,
        "applied_changes": [],
    }


def _serialize_symbolic_result(label: str, prompt: str, result: object) -> dict:
    return {
        "label": label,
        "generation_prompt": prompt,
        "task_id": "symbolic-" + Path(result.output_path).stem[-8:],
        "provider": result.provider,
        "used_fallback": False,
        "status": result.status,
        "output_path": result.output_path,
        "summary": result.summary,
        "device": "cpu",
        "duration_seconds_estimate": result.duration_seconds_estimate,
        "error": result.error,
        "cache_hit": result.cache_hit,
        "applied_changes": result.applied_changes,
    }


def _serialize_audio_rewrite_result(label: str, prompt: str, result: object) -> dict:
    return {
        "label": label,
        "generation_prompt": prompt,
        "task_id": "audio-" + Path(result.output_path).stem[-8:],
        "provider": result.provider,
        "used_fallback": False,
        "status": result.status,
        "output_path": result.output_path,
        "summary": result.summary,
        "device": "cpu",
        "duration_seconds_estimate": result.duration_seconds_estimate,
        "error": result.error,
        "cache_hit": result.cache_hit,
        "applied_changes": result.applied_changes,
    }
