import sys
from pathlib import Path

import streamlit as st

APP_DIR = Path(__file__).resolve().parents[1]
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from config import ATMOSPHERE_OPTIONS, EMOTION_OPTIONS, SUPPORTED_AUDIO_TYPES
from services.rewrite_pipeline import build_rewrite_plan
from utils.ui import apply_base_style, render_card, render_pills

apply_base_style()

st.title("Rewrite")
st.caption("文本驱动的音乐情感与氛围重构")
st.caption("最多读取上传音乐前 30 秒，自动选择约 15 秒代表片段，并输出 15 秒轻改写版和强改写版。")

uploaded_file = st.file_uploader("上传待改写音乐", type=SUPPORTED_AUDIO_TYPES)

if "rewrite_plan" not in st.session_state:
    st.session_state.rewrite_plan = None
if "rewrite_file_name" not in st.session_state:
    st.session_state.rewrite_file_name = None
if "rewrite_variant_key" not in st.session_state:
    st.session_state.rewrite_variant_key = "light"


def _is_compatible_rewrite_plan(plan: object) -> bool:
    return isinstance(plan, dict) and "variants" in plan and "segment" in plan and "transcription" in plan

target_emotion = st.selectbox("目标情绪", EMOTION_OPTIONS, index=0)
target_atmosphere = st.selectbox("目标氛围", ATMOSPHERE_OPTIONS, index=2)
generation_mode = st.radio(
    "生成速度",
    ["fast", "demo"],
    format_func=lambda mode: "快速" if mode == "fast" else "质量优先",
    horizontal=True,
)
rewrite_strength = st.slider("改写强度", 0.0, 1.0, 0.6, 0.05)
preserve_amount = st.slider("保留原曲程度", 0.0, 1.0, 0.7, 0.05)
prompt = st.text_area(
    "补充描述",
    value="保留旋律线条，但让它更像雨夜回忆中的电影配乐。",
    height=100,
)
run_button = st.button("生成改写", type="primary", use_container_width=True)

if uploaded_file is not None:
    st.audio(uploaded_file)

if run_button:
    if uploaded_file is None:
        st.error("请先上传音频。")
    else:
        try:
            with st.spinner("正在分析原曲并进行整段改写生成，这一步可能较慢..."):
                plan = build_rewrite_plan(
                    file_name=uploaded_file.name,
                    file_bytes=uploaded_file.getvalue(),
                    target_emotion=target_emotion,
                    target_atmosphere=target_atmosphere,
                    rewrite_strength=rewrite_strength,
                    preserve_amount=preserve_amount,
                    prompt=prompt,
                    generation_mode=generation_mode,
                )
            st.session_state.rewrite_plan = plan
            st.session_state.rewrite_file_name = uploaded_file.name
            st.session_state.rewrite_variant_key = "light"
        except Exception as exc:
            st.session_state.rewrite_plan = None
            st.error(f"改写链路暂时不可用：{exc}")

plan = st.session_state.rewrite_plan
if plan and not _is_compatible_rewrite_plan(plan):
    st.session_state.rewrite_plan = None
    st.session_state.rewrite_variant_key = "light"
    plan = None
    st.warning("检测到旧版本改写结果缓存，已自动清空，请重新点击“生成改写方案”。")

plan_ready = uploaded_file is not None and st.session_state.rewrite_file_name == uploaded_file.name
if plan and plan_ready:
    st.subheader("结构化改写计划")
    st.json(plan["controls"])

    segment = plan.get("segment")
    if segment:
        st.subheader("代表片段")
        st.caption(
            f"本次改写依据原曲 {segment['start_seconds']}s - {segment['end_seconds']}s 的经典片段；原曲按前 30s 参与处理，检测到的处理时长为 {segment['original_duration_seconds']}s。"
        )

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
        st.json(plan.get("transcription", {}))

    st.subheader("输出版本")
    variant_labels = {"light": "轻改写版", "strong": "强改写版"}
    selected_variant = st.radio(
        "选择展示版本",
        ["light", "strong"],
        format_func=lambda key: variant_labels[key],
        horizontal=True,
        key="rewrite_variant_key",
    )
    gen_result = plan.get("variants", {}).get(selected_variant)
    if not gen_result:
        st.error("当前改写结果结构不完整，请重新生成。")
        st.stop()

    st.subheader("生成结果状态")
    render_card("生成状态", gen_result["summary"])
    st.caption(
        f"task_id={gen_result['task_id']} | provider={gen_result['provider']} | fallback={gen_result['used_fallback']} | status={gen_result['status']}"
    )
    st.caption(f"cache_hit={gen_result['cache_hit']}")
    if gen_result["output_path"]:
        st.code(gen_result["output_path"], language="text")
    else:
        st.caption("当前没有生成本地音频文件。")
    if gen_result["device"] or gen_result["duration_seconds_estimate"]:
        st.caption(
            f"device={gen_result['device'] or 'unknown'} | duration≈{gen_result['duration_seconds_estimate'] or 'unknown'}s"
        )
    if gen_result["error"]:
        st.warning(gen_result["error"])
    if gen_result["output_path"] and gen_result["output_path"].endswith(".wav"):
        st.audio(gen_result["output_path"])

    changes = gen_result.get("applied_changes") or []
    if changes:
        st.subheader("本版改了什么")
        render_pills(changes)

    expander_title = "规则化改写说明" if gen_result["provider"] == "symbolic_rewrite" else "MusicGen 控制提示"
    with st.expander(expander_title):
        st.code(gen_result["generation_prompt"], language="text")
