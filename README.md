# NeuroMusic Mirror

面向音乐人工智能课程展示的项目原型，目标是构建一个结合音乐理解、语义解释与情感改写的交互系统。

## 项目简介

这个项目关注三个核心问题：

- AI 能否理解音乐中的情感与氛围
- AI 能否解释音乐为什么呈现这种表达
- AI 能否在保留原曲部分特征的前提下，对音乐进行情绪化改写

当前系统已经实现：

- `CLAP`
- `Basic Pitch`
- `MusicGen`
- `Streamlit` 多页面交互展示

## 当前功能

### 1. 音乐分析

- 提取真实音频特征
- 输出情感、氛围和风格判断
- 使用 `CLAP` 做音频-文本语义匹配

### 2. 音乐问答

- 根据分析结果回答用户问题
- 生成自然语言解释

### 3. 音乐改写

- 使用 `Basic Pitch` 提取旋律摘要
- 使用 `MusicGen` 生成真实音频输出
- 提供 `轻改写版` 和 `强改写版` 两种结果

## 技术结构

### 前端

- `Streamlit`

### 分析模块

- 传统音频特征提取
- `CLAP` 语义匹配

### 改写模块

- `Basic Pitch` 旋律转写
- `MusicGen` 条件生成

## 项目结构

```text
app/
├── streamlit_app.py
├── config.py
├── pages/
├── prompts/
├── services/
└── utils/
README.md
requirements.txt
```

## 启动方式

推荐使用单独的 Python 环境运行。

如果你使用 `pyenv`，可以在项目目录中切换到对应环境：

```bash
pyenv local music_ai_course
```

安装依赖：

```bash
python -m pip install -r requirements.txt
```

启动应用：

```bash
streamlit run app/streamlit_app.py
```

## 运行说明

- `CLAP` 和 `MusicGen` 首次运行时会下载模型权重
- 在没有合适 GPU 的情况下，推理和生成会走 CPU，因此速度会偏慢
- 改写模块当前更适合做片段级演示，而不是长时整曲改编

## 当前版本说明

当前仓库只保留项目运行和展示所需内容：

- 应用代码
- 配置文件
- 启动说明
- 依赖清单

演讲稿、过程文档、缓存文件、模型输出文件不包含在仓库中。
