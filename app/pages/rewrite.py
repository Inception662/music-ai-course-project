import sys
from pathlib import Path

import streamlit as st

APP_DIR = Path(__file__).resolve().parents[1]
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from config import ATMOSPHERE_OPTIONS, EMOTION_OPTIONS, SUPPORTED_AUDIO_TYPES
from services.rewrite_pipeline import build_rewrite_plan
from utils.ui import apply_base_style, render_card

apply_base_style()

st.title("Rewrite")
st.caption("文本驱动的音乐情感与氛围重构")

uploaded_file = st.file_uploader("上传待改写音乐", type=SUPPORTED_AUDIO_TYPES)

if "rewrite_plan" not in st.session_state:
    st.session_state.rewrite_plan = None
if "rewrite_file_name" not in st.session_state:
    st.session_state.rewrite_file_name = None
if "rewrite_variant_key" not in st.session_state:
    st.session_state.rewrite_variant_key = "light"

left, right = st.columns([1.1, 0.9])

with left:
    target_emotion = st.selectbox("目标情绪", EMOTION_OPTIONS, index=0)
    target_atmosphere = st.selectbox("目标氛围", ATMOSPHERE_OPTIONS, index=2)
    rewrite_strength = st.slider("改写强度", 0.0, 1.0, 0.6, 0.05)
    preserve_amount = st.slider("保留原曲程度", 0.0, 1.0, 0.7, 0.05)
    prompt = st.text_area(
        "补充描述",
        value="保留旋律线条，但让它更像雨夜回忆中的电影配乐。",
        height=120,
    )
    run_button = st.button("生成改写方案", type="primary", use_container_width=True)

with right:
    render_card(
        "理论对应",
        "重构模块并不是完全重新作曲，而是在保留原曲身份的前提下，对承载情绪的表达因素进行重组织，例如降低速度、调整调式色彩、降低音色亮度、增加空间感与改变和声稳定性。",
    )

if uploaded_file is not None:
    st.audio(uploaded_file)

if run_button:
    if uploaded_file is None:
        st.error("请先上传音频。")
    else:
        with st.spinner("正在分析原曲并调用真实 MusicGen 生成音频，这一步可能较慢..."):
            plan = build_rewrite_plan(
                file_name=uploaded_file.name,
                file_bytes=uploaded_file.getvalue(),
                target_emotion=target_emotion,
                target_atmosphere=target_atmosphere,
                rewrite_strength=rewrite_strength,
                preserve_amount=preserve_amount,
                prompt=prompt,
            )
        st.session_state.rewrite_plan = plan
        st.session_state.rewrite_file_name = uploaded_file.name
        st.session_state.rewrite_variant_key = "light"

plan = st.session_state.rewrite_plan
if plan and uploaded_file is not None and st.session_state.rewrite_file_name == uploaded_file.name:
        st.subheader("结构化改写计划")
        st.json(plan["controls"])

        left_col, right_col = st.columns(2)
        with left_col:
            st.subheader("原曲摘要")
            st.markdown(plan["source_summary"])
        with right_col:
            st.subheader("改写说明")
            st.markdown(plan["rewrite_summary"])

        st.subheader("旋律提取摘要")
        st.markdown(plan["transcription_summary"])
        with st.expander("Basic Pitch 结果"):
            st.json(plan["transcription"])

        st.subheader("输出版本")
        variant_labels = {"light": "轻改写版", "strong": "强改写版"}
        selected_variant = st.radio(
            "选择展示版本",
            ["light", "strong"],
            format_func=lambda key: variant_labels[key],
            horizontal=True,
            key="rewrite_variant_key",
        )
        gen_result = plan["variants"][selected_variant]

        st.subheader("生成结果状态")
        render_card("生成状态", gen_result["summary"])
        st.caption(
            f"task_id={gen_result['task_id']} | provider={gen_result['provider']} | fallback={gen_result['used_fallback']} | status={gen_result['status']}"
        )
        st.caption(f"cache_hit={gen_result['cache_hit']}")
        st.code(gen_result["output_path"], language="text")
        if gen_result["device"] or gen_result["duration_seconds_estimate"]:
            st.caption(
                f"device={gen_result['device'] or 'unknown'} | duration≈{gen_result['duration_seconds_estimate'] or 'unknown'}s"
            )
        if gen_result["error"]:
            st.warning(gen_result["error"])
        if gen_result["output_path"] and gen_result["output_path"].endswith(".wav"):
            st.audio(gen_result["output_path"])

        with st.expander("MusicGen 控制提示"):
            st.code(gen_result["generation_prompt"], language="text")
