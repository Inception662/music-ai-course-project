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
    2. MERT 提取音乐语义表示
    3. CLAP 将音频与情绪/氛围文本对齐
    4. Qwen2-Audio 生成解释并解析用户意图
    5. MusicGen 根据控制条件重构音乐
    6. 页面展示分析结果与前后对比
    """
)

st.subheader("模型职责")
cols = st.columns(4)
cards = [
    ("MERT", "负责音乐高层表征，支持情感、风格和结构相关分析。"),
    ("CLAP", "负责音频与文字语义对齐，支持开放词汇氛围理解。"),
    ("Qwen2-Audio", "负责解释、问答、指令理解，提供大模型交互能力。"),
    ("MusicGen", "负责条件音乐生成，实现情绪与氛围重构。"),
]
for col, (title, desc) in zip(cols, cards):
    with col:
        render_card(title, desc)

st.divider()

st.subheader("当前实现策略")
st.markdown(
    """
    - 第一阶段：完成页面与流程骨架
    - 第二阶段：先接真实特征分析与 Qwen 风格问答接口，再接生成
    - 第三阶段：固定演示素材，优化汇报流程
    """
)

st.info("当前问答模块已具备统一服务接口与提示词构造逻辑，可直接替换为真实 Qwen2-Audio 推理。")
st.info("当前重构模块已具备统一 MusicGen 服务接口与控制提示构造逻辑，可直接替换为真实 AudioCraft/MusicGen 后端。")
