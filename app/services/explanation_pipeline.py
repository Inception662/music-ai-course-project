from __future__ import annotations

from prompts.qa_prompts import build_qa_prompt
from services.qwen_audio_service import QwenAudioService


def answer_music_question(analysis_result: dict, user_question: str, audio_bytes: bytes | None = None) -> dict:
    prompt = build_qa_prompt(analysis_result, user_question)
    service = QwenAudioService()
    response = service.answer_question(
        prompt=prompt,
        analysis_result=analysis_result,
        user_question=user_question,
        audio_bytes=audio_bytes,
    )
    return {
        "answer": response.text,
        "provider": response.provider,
        "used_fallback": response.used_fallback,
        "prompt": prompt,
    }
