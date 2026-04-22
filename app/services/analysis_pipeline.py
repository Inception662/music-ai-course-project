from __future__ import annotations

from services.clap_service import match_audio_to_text_labels
from services.audio_preprocess import extract_audio_features, load_uploaded_audio


def run_analysis(file_name: str, file_bytes: bytes, analyze_mode: str) -> dict:
    audio = load_uploaded_audio(file_bytes)
    raw_features = extract_audio_features(audio)
    clap_result = match_audio_to_text_labels(file_bytes, file_name)

    dimensions = _infer_dimensions(raw_features)
    emotion = _infer_emotion(dimensions, raw_features)
    atmosphere = _infer_atmosphere(dimensions, raw_features, clap_result.top_id)
    style = _infer_style(raw_features)
    confidence = _estimate_confidence(dimensions, clap_result)

    return {
        "file_name": file_name,
        "mode": analyze_mode,
        "emotion": emotion,
        "atmosphere": atmosphere,
        "style": style,
        "confidence": confidence,
        "dimensions": dimensions,
        "features": _humanize_features(raw_features),
        "raw_features": raw_features,
        "clap_result": {
            "provider": clap_result.provider,
            "used_fallback": clap_result.used_fallback,
            "cache_hit": clap_result.cache_hit,
            "top_label": clap_result.top_label,
            "top_display": clap_result.top_display,
            "top_id": clap_result.top_id,
            "scores": clap_result.scores[:5],
            "error": clap_result.error,
        },
        "summary_lines": _build_summary_lines(emotion, atmosphere, style, clap_result, confidence),
        "explanation": _build_explanation(emotion, atmosphere, raw_features, clap_result.top_display),
    }


def _infer_dimensions(features: dict) -> dict:
    tempo_norm = min(features["tempo_bpm"] / 160.0, 1.0)
    energy_norm = min(features["rms_energy"] / 0.2, 1.0)
    brightness_norm = min(features["spectral_centroid"] / 4000.0, 1.0)
    tension_norm = min((features["dynamic_range"] * 8.0) + (brightness_norm * 0.35), 1.0)

    valence_base = 0.55 if features["mode"] == "major" else 0.32
    valence = max(0.0, min(1.0, valence_base + (brightness_norm - 0.5) * 0.18 + (tempo_norm - 0.5) * 0.12))
    arousal = max(0.0, min(1.0, 0.45 * tempo_norm + 0.45 * energy_norm + 0.10 * brightness_norm))
    warmth = max(0.0, min(1.0, 0.7 - brightness_norm * 0.35 + energy_norm * 0.15))
    depth = max(0.0, min(1.0, 0.58 if features["mode"] == "minor" else 0.42))

    return {
        "Valence": round(valence, 2),
        "Arousal": round(arousal, 2),
        "Warmth": round(warmth, 2),
        "Tension": round(tension_norm, 2),
        "Depth": round(depth, 2),
    }


def _infer_emotion(dimensions: dict, features: dict) -> str:
    valence = dimensions["Valence"]
    arousal = dimensions["Arousal"]
    tension = dimensions["Tension"]

    if valence < 0.4 and arousal < 0.45:
        return "克制的悲伤"
    if valence >= 0.58 and arousal >= 0.58:
        return "欢快激活"
    if arousal >= 0.62 and tension >= 0.58:
        return "紧张推进"
    if 0.4 <= valence <= 0.62 and arousal < 0.45:
        return "平静抒情"
    if features["mode"] == "minor":
        return "沉思抒情"
    return "温和明亮"


def _infer_atmosphere(dimensions: dict, features: dict, clap_label_id: str) -> str:
    if clap_label_id and clap_label_id != "fallback":
        if clap_label_id == "cinematic_ending":
            return "电影感 / 情绪叙事感"
        if clap_label_id == "lonely_rainy":
            return "雨夜感 / 孤独感"
        if clap_label_id == "dreamy_atmospheric":
            return "梦幻感 / 氛围感"
        if clap_label_id == "tense_suspense":
            return "悬疑感 / 推进感"
        if clap_label_id == "healing_warm":
            return "治愈感 / 温暖感"
        if clap_label_id == "calm_ambient":
            return "平静感 / 空间氛围"

    if features["mode"] == "minor" and features["tempo_bpm"] < 95:
        return "电影感 / 回忆感"
    if dimensions["Arousal"] > 0.65 and dimensions["Tension"] > 0.60:
        return "悬疑感 / 推进感"
    if dimensions["Warmth"] > 0.55 and dimensions["Arousal"] < 0.45:
        return "治愈感 / 清晨感"
    if features["spectral_centroid"] > 2500 and features["tempo_bpm"] > 110:
        return "明亮感 / 流动感"
    return "梦幻感 / 氛围感"


def _infer_style(features: dict) -> str:
    if features["tempo_bpm"] < 90 and features["mode"] == "minor":
        return "钢琴抒情 / 电影配乐"
    if features["tempo_bpm"] > 115 and features["spectral_centroid"] > 2200:
        return "流行 / 电子氛围"
    return "现代器乐 / 氛围音乐"


def _humanize_features(features: dict) -> dict:
    return {
        "时长": f'{features["duration_seconds"]} 秒',
        "速度": f'{features["tempo_bpm"]} BPM',
        "调式倾向": "偏大调" if features["mode"] == "major" else "偏小调",
        "能量": _bucket(features["rms_energy"], low=0.04, high=0.09, labels=("较低", "中等", "较高")),
        "动态起伏": _bucket(features["dynamic_range"], low=0.03, high=0.09, labels=("较弱", "中等", "明显")),
        "音色亮度": _bucket(features["spectral_centroid"], low=1500, high=2600, labels=("偏暗", "中等", "偏亮")),
        "频谱宽度": _bucket(features["spectral_bandwidth"], low=1400, high=2600, labels=("较窄", "中等", "较宽")),
        "噪声/颗粒感": _bucket(features["zero_crossing_rate"], low=0.04, high=0.09, labels=("较低", "中等", "较强")),
    }


def _bucket(value: float, low: float, high: float, labels: tuple[str, str, str]) -> str:
    if value < low:
        return labels[0]
    if value < high:
        return labels[1]
    return labels[2]


def _build_explanation(emotion: str, atmosphere: str, features: dict, clap_label: str) -> str:
    mode_text = "大调" if features["mode"] == "major" else "小调"
    brightness = "偏亮" if features["spectral_centroid"] >= 2200 else "偏暗"
    clap_text = ""
    if clap_label and clap_label != "fallback":
        clap_text = f"同时，CLAP 文本匹配最接近“{clap_label}”，进一步强化了氛围判断。"
    return (
        f"系统判断这段音乐更接近“{emotion}”，并带有“{atmosphere}”的整体氛围。"
        f"主要依据包括：速度约为 {features['tempo_bpm']} BPM，调式倾向为 {mode_text}，"
        f"音色亮度 {brightness}，能量均值为 {features['rms_energy']}，"
        f"这些因素共同影响了音乐的情感表达和叙事感。{clap_text}"
    )


def _estimate_confidence(dimensions: dict, clap_result: object) -> str:
    top_score = 0.0
    if getattr(clap_result, "scores", None):
        top_score = float(clap_result.scores[0]["score"])
    tension_gap = abs(dimensions["Valence"] - 0.5) + abs(dimensions["Arousal"] - 0.5)
    if top_score >= 0.27 or tension_gap >= 0.42:
        return "较高"
    if top_score >= 0.18 or tension_gap >= 0.26:
        return "中等"
    return "初步判断"


def _build_summary_lines(
    emotion: str,
    atmosphere: str,
    style: str,
    clap_result: object,
    confidence: str,
) -> list[str]:
    lines = [
        f"情感判断：{emotion}",
        f"氛围判断：{atmosphere}",
        f"风格倾向：{style}",
        f"判断置信度：{confidence}",
    ]
    if getattr(clap_result, "top_display", "") and clap_result.top_display != "启发式回退":
        lines.append(f"CLAP 文本匹配：{clap_result.top_display}")
    return lines
