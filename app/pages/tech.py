import streamlit as st
import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parents[1]
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from utils.ui import apply_base_style, render_card

apply_base_style()


st.title("Tech")
st.caption("模型分工与实现原理")

st.subheader("系统工作流")
st.markdown(
    """
    1. 用户上传音乐
    2. 预处理模块统一采样率、声道和时长
    3. 分析模块提取速度、能量、调式、亮度等特征
    4. CLAP 将音频与情绪/氛围文本对齐
    5. 问答模块基于分析结果生成解释
    6. 改写模块输出轻改写版和强改写版
    """
)

st.subheader("模型职责")
cols = st.columns(4)
cards = [
    ("Librosa", "负责基础音频特征提取，包括速度、能量、频谱和调式倾向。"),
    ("CLAP", "负责音频与文字语义对齐，支持开放词汇氛围理解。"),
    ("Basic Pitch", "负责旋律转写，生成 MIDI 和旋律统计摘要。"),
    ("Rewrite", "使用符号级、音频级和 MusicGen 路径完成情绪改写。"),
]
for col, (title, desc) in zip(cols, cards):
    with col:
        render_card(title, desc)

st.divider()

st.subheader("当前实现策略")
st.markdown(
    """
    - 分析链路优先保证真实音频输入可以稳定处理。
    - 问答链路保留统一接口，默认使用可解释的规则回答。
    - 改写链路优先使用 Basic Pitch + 规则化符号改写；失败时回退到音频级改写；最后再尝试 MusicGen。
    """
)

st.info("系统默认走稳定路径，重模型不可用时会自动回退，避免页面直接中断。")
