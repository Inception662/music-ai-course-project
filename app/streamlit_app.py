import sys
from pathlib import Path

import streamlit as st

APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from config import APP_SUBTITLE, APP_TITLE
from utils.ui import apply_base_style, render_card


st.set_page_config(
    page_title=APP_TITLE,
    page_icon="🎵",
    layout="wide",
    initial_sidebar_state="expanded",
)

apply_base_style()

st.title(APP_TITLE)
st.caption(APP_SUBTITLE)

st.markdown(
    """
    NeuroMusic Mirror 是一个音乐智能分析与改写系统。它接收一段音乐，
    分析其中的情感、氛围和风格，并尝试根据用户设定的目标情绪生成改写版本。
    """
)

col1, col2, col3 = st.columns(3)
with col1:
    render_card(
        "音乐分析",
        "提取速度、能量、调式、音色亮度等音频特征，并结合 CLAP 做音频-文本语义匹配。",
    )
with col2:
    render_card(
        "可解释问答",
        "把分析结果整理成自然语言上下文，回答用户关于音乐情绪和氛围的问题。",
    )
with col3:
    render_card(
        "情绪改写",
        "自动选择代表片段，提取旋律摘要，并输出轻改写版和强改写版音频。",
    )

st.divider()

st.subheader("工作流程")
steps = [
    "在 Analysis 页面上传音乐，查看情感、氛围、风格和关键特征。",
    "在 Analysis 页面输入问题，生成基于分析结果的解释。",
    "在 Rewrite 页面选择目标情绪和目标氛围，生成两个改写版本。",
    "在 Tech 页面查看各模块的实现方式和模型分工。",
]
for index, step in enumerate(steps, start=1):
    st.markdown(f"{index}. {step}")

st.subheader("实现方式")
st.markdown(
    """
    - `librosa` 和 `soundfile` 负责音频读取、重采样和基础特征提取。
    - `CLAP` 负责把音频和自然语言标签放到同一个语义空间中比较。
    - `Basic Pitch` 负责从音频中提取 MIDI 旋律线索。
    - 规则化符号改写、音频级改写和 `MusicGen` 共同组成改写链路。
    """
)
