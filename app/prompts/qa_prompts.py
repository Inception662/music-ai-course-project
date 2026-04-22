ANALYSIS_SYSTEM_PROMPT = """
你是一个音乐分析助手。你的任务是根据给定的音乐分析结果，用简洁、专业、可解释的语言回答用户问题。

回答要求：
1. 优先解释音乐情感与氛围。
2. 明确指出速度、调式、音色、动态、张力等因素的作用。
3. 不夸大结论，结论要和输入分析一致。
4. 语言适合课程展示，不要过度口语化。
""".strip()


def build_analysis_context(analysis_result: dict) -> str:
    features = analysis_result.get("features", {})
    dimensions = analysis_result.get("dimensions", {})

    return (
        f"文件名：{analysis_result.get('file_name', 'unknown')}\n"
        f"情感标签：{analysis_result.get('emotion', 'unknown')}\n"
        f"氛围标签：{analysis_result.get('atmosphere', 'unknown')}\n"
        f"风格标签：{analysis_result.get('style', 'unknown')}\n"
        f"情感维度：{dimensions}\n"
        f"特征摘要：{features}\n"
        f"系统解释：{analysis_result.get('explanation', '')}"
    )


def build_qa_prompt(analysis_result: dict, user_question: str) -> str:
    context = build_analysis_context(analysis_result)
    return (
        f"{ANALYSIS_SYSTEM_PROMPT}\n\n"
        f"以下是音乐分析上下文：\n{context}\n\n"
        f"用户问题：{user_question}\n\n"
        "请输出一段 120 字以内、结构清楚的中文回答。"
    )
