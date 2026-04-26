from __future__ import annotations


def build_demo_analysis_result(analyze_mode: str = "完整分析") -> dict:
    """Return deterministic page data for clickable presentation mode."""
    return {
        "file_name": "presentation_demo.wav",
        "mode": analyze_mode,
        "emotion": "克制的悲伤",
        "atmosphere": "电影感 / 回忆感",
        "style": "钢琴抒情 / 电影配乐",
        "confidence": "较高",
        "dimensions": {
            "Valence": 0.28,
            "Arousal": 0.34,
            "Warmth": 0.52,
            "Tension": 0.47,
            "Depth": 0.64,
        },
        "features": {
            "时长": "30.0 秒",
            "速度": "72.4 BPM",
            "调式倾向": "偏小调",
            "能量": "较低",
            "动态起伏": "中等",
            "音色亮度": "偏暗",
            "频谱宽度": "中等",
            "噪声/颗粒感": "较低",
        },
        "raw_features": {},
        "clap_result": {
            "provider": "presentation",
            "used_fallback": False,
            "cache_hit": False,
            "top_label": "cinematic emotional ending",
            "top_display": "电影结尾 / 情绪叙事",
            "top_id": "cinematic_ending",
            "scores": [
                {"display": "电影结尾 / 情绪叙事", "score": 0.82},
                {"display": "雨夜孤独 / 回忆感", "score": 0.77},
                {"display": "悲伤钢琴 / 低唤醒抒情", "score": 0.73},
            ],
            "error": None,
        },
        "summary_lines": [
            "情感判断：克制的悲伤",
            "氛围判断：电影感 / 回忆感",
            "风格倾向：钢琴抒情 / 电影配乐",
            "CLAP 文本匹配：电影结尾 / 情绪叙事",
        ],
        "explanation": (
            "系统依据较慢速度、小调倾向、偏暗音色和中等动态起伏，"
            "判断这段音乐更接近克制的悲伤，并带有电影式回忆氛围。"
        ),
    }


def build_demo_qa_result(analysis_result: dict, question: str) -> dict:
    return {
        "answer": (
            f"针对“{question}”，系统会把情绪判断拆回速度、调式、音色亮度、动态起伏和空间感。"
            f"当前示例中，{analysis_result['emotion']}主要来自偏慢速度、偏小调色彩和较暗音色，"
            "这些因素共同形成了更接近电影结尾的叙事感。"
        ),
        "provider": "presentation",
        "used_fallback": False,
        "prompt": "Presentation mode uses deterministic demo text and does not run live inference.",
    }


def build_demo_rewrite_plan(
    target_emotion: str,
    target_atmosphere: str,
    rewrite_strength: float,
    preserve_amount: float,
    prompt: str,
    generation_mode: str,
) -> dict:
    controls = {
        "target_emotion": target_emotion,
        "target_atmosphere": target_atmosphere,
        "rewrite_strength": rewrite_strength,
        "preserve_amount": preserve_amount,
        "generation_mode": generation_mode,
        "demo_mode": "静态交互演示",
        "max_input_seconds": 30,
        "rewrite_output_seconds": 20,
        "tempo_shift": "-12%",
        "mode_shift": "toward minor",
        "brightness": "reduced",
        "reverb": "increased",
        "dynamic_range": "slightly compressed",
    }
    source_summary = "原曲示例被概括为旋律线条清晰、情绪较克制、适合进行氛围化改写的片段。"
    transcription_summary = "Basic Pitch 示例摘要：检测到主旋律轮廓、平均音高 64.1、音域 55-76。"
    rewrite_summary = (
        f"目标是把原曲代表片段重构为“{target_emotion} + {target_atmosphere}”。"
        "展示模式只保留交互流程和结构化结果；实时模式会输出轻改写版和强改写版各 20 秒。"
    )
    return {
        "file_name": "presentation_demo.wav",
        "controls": controls,
        "segment": {
            "start_seconds": 42.0,
            "end_seconds": 50.0,
            "duration_seconds": 8.0,
            "original_duration_seconds": 182.4,
        },
        "source_summary": source_summary,
        "transcription_summary": transcription_summary,
        "transcription": {
            "provider": "presentation",
            "used_fallback": False,
            "cache_hit": False,
            "midi_path": None,
            "note_count": 36,
            "avg_pitch": 64.1,
            "pitch_min": 55,
            "pitch_max": 76,
            "avg_note_duration": 0.38,
            "error": None,
        },
        "rewrite_summary": rewrite_summary,
        "variants": {
            "light": _build_demo_variant("轻改写版", prompt, target_emotion, target_atmosphere, strong=False),
            "strong": _build_demo_variant("强改写版", prompt, target_emotion, target_atmosphere, strong=True),
        },
        "prompt": prompt,
    }


def _build_demo_variant(label: str, prompt: str, target_emotion: str, target_atmosphere: str, strong: bool) -> dict:
    intensity = "更明显" if strong else "较轻"
    return {
        "label": label,
        "generation_prompt": (
            f"{prompt}\nTarget emotion: {target_emotion}; target atmosphere: {target_atmosphere}; "
            f"rewrite intensity: {intensity}."
        ),
        "task_id": "presentation",
        "provider": "presentation",
        "used_fallback": False,
        "status": "interactive-preview",
        "output_path": None,
        "summary": f"{label}会{intensity}地调整速度、调式、音色亮度和空间感，用于展示改写逻辑。",
        "device": "none",
        "duration_seconds_estimate": 20.0,
        "error": None,
        "cache_hit": False,
        "applied_changes": [
            "保留原曲旋律身份",
            "调整速度与调式色彩",
            "改变音色亮度和空间感",
            "输出轻改写版与强改写版对比",
        ],
    }
