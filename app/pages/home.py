import sys
from pathlib import Path

import streamlit as st

APP_DIR = Path(__file__).resolve().parents[1]
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from config import APP_SUBTITLE, APP_TITLE
from utils.ui import apply_base_style, render_card

apply_base_style()

st.title(APP_TITLE)
st.caption(APP_SUBTITLE)

col1, col2 = st.columns([1.2, 1])

with col1:
    render_card(
        "项目目标",
        "构建一个由多个开源音乐与音频基础模型协同完成的系统，实现音乐情感与氛围分析、面向音乐的自然语言问答，以及文本驱动的音乐情绪重构。",
    )
    render_card(
        "系统主线",
        "音乐并不是直接表达情感标签，而是通过速度、调式、和声张力、音色亮度、动态起伏与空间感等因素承载情感和氛围。本项目将这些理论映射为可计算、可解释、可重构的音乐 AI 工作流。",
    )

with col2:
    render_card(
        "模型组合",
        "`MERT` 负责音乐理解，`CLAP` 负责音频-文本语义对齐，`Qwen2-Audio` 负责解释与问答，`MusicGen` 负责音乐重构。",
    )

st.divider()

st.subheader("汇报中的推荐展示顺序")
steps = [
    "展示项目目标与整体架构",
    "上传一段音乐并展示分析结果",
    "提问：为什么它听起来像悲伤/电影感",
    "输入目标氛围并生成改写版本",
    "对比原曲与新版本，说明模型分工",
]
for idx, step in enumerate(steps, start=1):
    st.markdown(f"{idx}. {step}")

st.divider()

st.subheader("当前开发状态")
st.success("分析页已接入真实音频特征提取与 CLAP 文本匹配。")
st.warning("重构页当前仍以 MusicGen 接口占位为主，适合展示控制逻辑与后续扩展方向。")
