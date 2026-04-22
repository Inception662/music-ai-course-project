# NeuroMusic Mirror

音乐人工智能课程项目骨架，目标是构建一个结合音乐理解、音频问答和音乐重构的展示型系统。

## 当前状态

当前版本已经提供：

- `Streamlit` 多页面骨架
- 分析页、重构页、技术说明页
- mock 分析、问答、重构流程
- 适合课程汇报的页面结构

后续需要逐步接入：

- `MERT`
- `CLAP`
- `Qwen2-Audio`
- `MusicGen`

## 项目结构

```text
music/
├── app/
│   ├── streamlit_app.py
│   ├── config.py
│   ├── pages/
│   ├── services/
│   ├── prompts/
│   └── utils/
├── data/
├── docs/
├── README.md
└── requirements.txt
```

## 启动方式

当前推荐使用 `pyenv` 环境 `music_ai_course`。

先切换到项目环境：

```bash
pyenv local music_ai_course
```

如果还需要补装页面依赖：

```bash
/home/shaomy/.pyenv/versions/music_ai_course/bin/python -m pip install streamlit plotly
```

然后启动页面：

```bash
/home/shaomy/.pyenv/versions/music_ai_course/bin/streamlit run app/streamlit_app.py
```

说明：

- `CLAP` 真实模型入口已经接入项目，但首次推理会下载权重，CPU 模式下会比较慢。
- 当前机器上的 CUDA 驱动较旧，实际推理大概率会走 CPU。

## 建议开发顺序

1. 先确认页面骨架和演示流程。
2. 接入真实分析服务，替换 `analysis_pipeline.py` 的 mock 输出。
3. 接入 `Qwen2-Audio` 做解释和问答。
4. 接入 `MusicGen` 完成重构页。
5. 固定示例音频，准备课程汇报 demo。
