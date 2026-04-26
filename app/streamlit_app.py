import sys
from pathlib import Path

import streamlit as st

APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from config import APP_SUBTITLE, APP_TITLE
from utils.ui import apply_base_style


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
    这个系统面向音乐人工智能课程展示，核心流程包括：

    1. 上传音乐
    2. 分析情感、氛围与风格
    3. 使用音频语言模型生成解释
    4. 根据用户目标执行音乐重构
    5. 对比原曲与改写结果

    请从左侧页面进入 `Home`、`Analysis`、`Rewrite` 和 `Tech`。
    """
)

st.info("当前版本已支持真实分析、问答接口结构，以及片段级整段改写 demo，可直接用于课程展示。")
