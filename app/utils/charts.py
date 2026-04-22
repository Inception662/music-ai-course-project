import plotly.graph_objects as go
import streamlit as st


def render_emotion_radar(dimensions: dict) -> None:
    labels = list(dimensions.keys())
    values = list(dimensions.values())
    labels_closed = labels + [labels[0]]
    values_closed = values + [values[0]]

    fig = go.Figure(
        data=[
            go.Scatterpolar(
                r=values_closed,
                theta=labels_closed,
                fill="toself",
                name="Emotion Profile",
            )
        ]
    )
    fig.update_layout(
        polar=dict(radialaxis=dict(visible=True, range=[0, 1])),
        showlegend=False,
        margin=dict(l=20, r=20, t=20, b=20),
        height=360,
    )
    st.plotly_chart(fig, use_container_width=True)
