from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional


@dataclass
class QwenAudioResponse:
    text: str
    provider: str
    used_fallback: bool


class QwenAudioService:
    """
    当前阶段先提供一个可接大模型的统一接口。

    设计目标：
    1. 页面和调用链路先稳定。
    2. 后续可直接替换为真实的 Qwen2-Audio 推理。
    3. 本地模型不可用时自动回退到启发式回答。
    """

    def __init__(self) -> None:
        self.model_name = os.getenv("QWEN_AUDIO_MODEL", "Qwen/Qwen2-Audio-7B-Instruct")
        self.provider = os.getenv("QWEN_AUDIO_PROVIDER", "fallback")

    def answer_question(
        self,
        prompt: str,
        analysis_result: dict,
        user_question: str,
        audio_bytes: Optional[bytes] = None,
    ) -> QwenAudioResponse:
        if self.provider == "fallback":
            return QwenAudioResponse(
                text=_build_fallback_answer(analysis_result, user_question),
                provider="fallback",
                used_fallback=True,
            )

        # 预留真实模型调用入口。
        # 后续可在这里接 transformers / 本地推理服务 / API 网关。
        return QwenAudioResponse(
            text=_build_fallback_answer(analysis_result, user_question),
            provider=self.provider,
            used_fallback=True,
        )


def _build_fallback_answer(analysis_result: dict, user_question: str) -> str:
    emotion = analysis_result.get("emotion", "未知情绪")
    atmosphere = analysis_result.get("atmosphere", "未知氛围")
    features = analysis_result.get("features", {})

    speed = features.get("速度", "未知")
    mode = features.get("调式倾向", "未知")
    brightness = features.get("音色亮度", "未知")
    dynamics = features.get("动态起伏", "未知")

    if "为什么" in user_question:
        return (
            f"这段音乐之所以呈现“{emotion}”并带有“{atmosphere}”，"
            f"主要因为速度 {speed}、调式 {mode}、音色亮度 {brightness}，"
            f"同时动态起伏 {dynamics}。这些因素共同塑造了它的情感张力和叙事氛围。"
        )

    if "改成" in user_question or "如何" in user_question:
        return (
            "如果要改变这段音乐的情绪，可以优先调整速度、调式色彩、音色亮度和空间感。"
            "在尽量保留旋律的前提下，这些维度最适合作为情绪迁移的控制入口。"
        )

    return (
        f"系统当前判断该音乐的核心表达是“{emotion}”和“{atmosphere}”。"
        "从分析结果看，速度、调式和音色是最关键的情感载体。"
    )
