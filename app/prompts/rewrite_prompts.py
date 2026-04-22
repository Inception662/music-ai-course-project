def build_rewrite_prompt(
    source_summary: str,
    transcription_summary: str,
    target_emotion: str,
    target_atmosphere: str,
    preserve_amount: float,
    rewrite_strength: float,
    user_prompt: str,
) -> str:
    emotion_map = {
        "悲伤": "sad, restrained, reflective",
        "欢快": "joyful, bright, energetic",
        "平静": "calm, soft, intimate",
        "紧张": "tense, suspenseful, driving",
        "梦幻": "dreamy, floating, airy",
        "治愈": "warm, healing, gentle",
        "史诗": "epic, cinematic, powerful",
    }
    atmosphere_map = {
        "雨夜感": "rainy night atmosphere",
        "回忆感": "nostalgic memory-like atmosphere",
        "电影感": "cinematic soundtrack atmosphere",
        "清晨感": "fresh early morning atmosphere",
        "孤独感": "lonely introspective atmosphere",
        "悬疑感": "mysterious suspense atmosphere",
    }
    preserve_hint = "preserve part of the original identity" if preserve_amount >= 0.55 else "allow a stronger stylistic shift"
    intensity_hint = "subtle transformation" if rewrite_strength < 0.45 else "clear emotional transformation"

    emotion_text = emotion_map.get(target_emotion, target_emotion)
    atmosphere_text = atmosphere_map.get(target_atmosphere, target_atmosphere)

    return (
        f"Instrumental music cue, {emotion_text}, {atmosphere_text}, "
        f"{preserve_hint}, {intensity_hint}, "
        "expressive melody, coherent structure, no vocals. "
        f"Source inspiration: {source_summary}. "
        f"Melodic guide: {transcription_summary}. "
        f"Extra style guidance: {user_prompt}"
    )
