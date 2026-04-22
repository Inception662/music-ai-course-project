from __future__ import annotations

from pathlib import Path

from prompts.rewrite_prompts import build_rewrite_prompt
from services.analysis_pipeline import run_analysis
from services.basic_pitch_service import transcribe_audio
from services.musicgen_service import MusicGenService


def build_rewrite_plan(
    file_name: str,
    file_bytes: bytes | None,
    target_emotion: str,
    target_atmosphere: str,
    rewrite_strength: float,
    preserve_amount: float,
    prompt: str,
) -> dict:
    analysis_result = run_analysis(file_name, file_bytes, analyze_mode="完整分析") if file_bytes else None
    transcription = transcribe_audio(file_name, file_bytes)
    controls = {
        "target_emotion": target_emotion,
        "target_atmosphere": target_atmosphere,
        "rewrite_strength": rewrite_strength,
        "preserve_amount": preserve_amount,
        "tempo_shift": "-12%",
        "mode_shift": "toward minor",
        "brightness": "reduced",
        "reverb": "increased",
        "dynamic_range": "slightly compressed",
    }
    source_summary = _build_source_summary(analysis_result)
    transcription_summary = _build_transcription_summary(transcription)
    variants = _build_variants(
        file_name=file_name,
        file_bytes=file_bytes,
        source_summary=source_summary,
        transcription_summary=transcription_summary,
        target_emotion=target_emotion,
        target_atmosphere=target_atmosphere,
        preserve_amount=preserve_amount,
        rewrite_strength=rewrite_strength,
        user_prompt=prompt,
    )

    return {
        "file_name": file_name,
        "controls": controls,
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
            f"目标是把原曲重构为“{target_emotion} + {target_atmosphere}”。"
            "系统将优先保留旋律轮廓和结构线索，同时通过速度、"
            "调式色彩、亮度与空间感来完成情绪迁移。"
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
    source_summary: str,
    transcription_summary: str,
    target_emotion: str,
    target_atmosphere: str,
    preserve_amount: float,
    rewrite_strength: float,
    user_prompt: str,
) -> dict:
    light_prompt = build_rewrite_prompt(
        source_summary=source_summary,
        transcription_summary=transcription_summary,
        target_emotion=target_emotion,
        target_atmosphere=target_atmosphere,
        preserve_amount=max(preserve_amount, 0.72),
        rewrite_strength=min(rewrite_strength, 0.45),
        user_prompt=f"{user_prompt} Keep the original melodic identity relatively clear.",
    )
    strong_prompt = build_rewrite_prompt(
        source_summary=source_summary,
        transcription_summary=transcription_summary,
        target_emotion=target_emotion,
        target_atmosphere=target_atmosphere,
        preserve_amount=min(preserve_amount, 0.45),
        rewrite_strength=max(rewrite_strength, 0.78),
        user_prompt=f"{user_prompt} Make the emotional shift more obvious and stylized.",
    )

    service = MusicGenService()
    light_result = service.generate(
        generation_prompt=light_prompt,
        source_file_name=f"{Path(file_name).stem}_light.wav",
        source_file_bytes=file_bytes,
    )
    strong_result = service.generate(
        generation_prompt=strong_prompt,
        source_file_name=f"{Path(file_name).stem}_strong.wav",
        source_file_bytes=file_bytes,
    )

    return {
        "light": _serialize_generation_result("轻改写版", light_prompt, light_result),
        "strong": _serialize_generation_result("强改写版", strong_prompt, strong_result),
    }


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
    }
