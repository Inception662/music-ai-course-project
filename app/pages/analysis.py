import sys
from pathlib import Path

import streamlit as st

APP_DIR = Path(__file__).resolve().parents[1]
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from config import SUPPORTED_AUDIO_TYPES
from services.analysis_pipeline import run_analysis
from services.explanation_pipeline import answer_music_question
from services.presentation_demo import build_demo_analysis_result, build_demo_qa_result
from utils.charts import render_emotion_radar
from utils.ui import apply_base_style, render_card, render_pills

apply_base_style()

st.title("Analysis")
st.caption("音乐情感、氛围与风格解析")

mode = st.radio(
    "页面模式",
    ["presentation", "live"],
    format_func=lambda value: "展示模式" if value == "presentation" else "实时模式",
    horizontal=True,
    index=0,
)

uploaded_file = None
if mode == "live":
    uploaded_file = st.file_uploader("上传音乐文件", type=SUPPORTED_AUDIO_TYPES)
else:
    st.info("当前为展示模式：按钮和交互流程可直接点击，不读取展示素材，也不执行现场模型推理。")

if "analysis_result" not in st.session_state:
    st.session_state.analysis_result = None
if "analysis_file_name" not in st.session_state:
    st.session_state.analysis_file_name = None
if "qa_result" not in st.session_state:
    st.session_state.qa_result = None

left, right = st.columns([1.1, 0.9])

with left:
    st.subheader("分析设置")
    analyze_mode = st.radio("分析粒度", ["完整分析", "偏情感", "偏氛围"], horizontal=True)
    run_button = st.button("开始分析", type="primary", use_container_width=True)

with right:
    render_card(
        "理论对应",
        "速度、调式、力度与和声张力会影响情感判断；音色、空间感与织体密度会塑造氛围感；因此情感分析不应只是单标签分类，而应是多维表达理解。",
    )

if uploaded_file is not None:
    st.audio(uploaded_file)

if run_button:
    if mode == "presentation":
        st.session_state.analysis_result = build_demo_analysis_result(analyze_mode)
        st.session_state.analysis_file_name = "presentation_demo.wav"
        st.session_state.qa_result = None
    elif uploaded_file is None:
        st.error("请先上传音频。")
    else:
        try:
            with st.spinner("正在分析音乐特征并执行 CLAP 文本匹配..."):
                result = run_analysis(uploaded_file.name, uploaded_file.getvalue(), analyze_mode)
            st.session_state.analysis_result = result
            st.session_state.analysis_file_name = uploaded_file.name
            st.session_state.qa_result = None
        except Exception as exc:
            st.session_state.analysis_result = None
            st.session_state.qa_result = None
            st.error(f"分析链路暂时不可用：{exc}")

result = st.session_state.analysis_result
live_result_ready = uploaded_file is not None and st.session_state.analysis_file_name == uploaded_file.name
if result and (mode == "presentation" or live_result_ready):
        col1, col2, col3 = st.columns(3)
        col1.metric("情感标签", result["emotion"])
        col2.metric("氛围标签", result["atmosphere"])
        col3.metric("风格标签", result["style"])
        st.caption(f"综合判断置信度：{result['confidence']}")

        render_pills(result["summary_lines"])

        chart_col, text_col = st.columns([1, 1])
        with chart_col:
            st.subheader("情感维度")
            render_emotion_radar(result["dimensions"])

        with text_col:
            render_card("特征解释", result["explanation"])

        feature_col, clap_col = st.columns([1, 1])
        with feature_col:
            st.subheader("关键特征")
            st.json(result["features"])

        with clap_col:
            st.subheader("CLAP 匹配")
            clap_result = result["clap_result"]
            st.metric("Top Match", clap_result["top_display"])
            st.caption(
                f"provider={clap_result['provider']} | cache_hit={clap_result['cache_hit']} | fallback={clap_result['used_fallback']}"
            )
            st.dataframe(clap_result["scores"], use_container_width=True, hide_index=True)
            if clap_result["error"]:
                st.warning(clap_result["error"])

        st.divider()
        st.subheader("音乐问答")
        user_question = st.text_input(
            "向系统提问",
            value="为什么这段音乐听起来更像电影结尾？",
        )
        if st.button("生成回答", use_container_width=True):
            if mode == "presentation":
                st.session_state.qa_result = build_demo_qa_result(result, user_question)
            else:
                try:
                    with st.spinner("正在组织分析上下文并生成回答..."):
                        st.session_state.qa_result = answer_music_question(result, user_question, uploaded_file.getvalue())
                except Exception as exc:
                    st.session_state.qa_result = {
                        "answer": f"问答链路暂时不可用：{exc}",
                        "provider": "error",
                        "used_fallback": True,
                        "prompt": "",
                    }
        if st.session_state.qa_result:
            qa_result = st.session_state.qa_result
            st.markdown(qa_result["answer"])
            with st.expander("问答调用信息"):
                st.write(f"provider: {qa_result['provider']}")
                st.write(f"used_fallback: {qa_result['used_fallback']}")
                st.code(qa_result["prompt"], language="text")
