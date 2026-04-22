import streamlit as st


def apply_base_style() -> None:
    st.markdown(
        """
        <style>
        .stApp {
            background:
                radial-gradient(circle at top left, rgba(222, 236, 255, 0.55), transparent 28%),
                linear-gradient(180deg, #f6f8fb 0%, #eef2f7 100%);
        }
        .block-container {
            padding-top: 2rem;
            padding-bottom: 2rem;
            max-width: 1180px;
        }
        h1, h2, h3 {
            letter-spacing: -0.02em;
        }
        [data-testid="stMetric"] {
            background: rgba(255, 255, 255, 0.78);
            border: 1px solid rgba(15, 23, 42, 0.08);
            padding: 0.8rem 1rem;
            border-radius: 16px;
            box-shadow: 0 10px 30px rgba(15, 23, 42, 0.05);
        }
        .nm-card {
            background: rgba(255, 255, 255, 0.82);
            border: 1px solid rgba(15, 23, 42, 0.08);
            border-radius: 18px;
            padding: 1rem 1.1rem;
            box-shadow: 0 10px 30px rgba(15, 23, 42, 0.05);
            margin-bottom: 1rem;
        }
        .nm-muted {
            color: #516074;
            font-size: 0.95rem;
            line-height: 1.6;
        }
        .nm-pill {
            display: inline-block;
            padding: 0.28rem 0.7rem;
            border-radius: 999px;
            background: #e9f1fb;
            color: #25496b;
            font-size: 0.86rem;
            margin: 0 0.35rem 0.35rem 0;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_card(title: str, body: str) -> None:
    st.markdown(
        f"""
        <div class="nm-card">
            <div style="font-weight:600; margin-bottom:0.35rem;">{title}</div>
            <div class="nm-muted">{body}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_pills(values: list[str]) -> None:
    html = "".join(f'<span class="nm-pill">{value}</span>' for value in values)
    st.markdown(html, unsafe_allow_html=True)
