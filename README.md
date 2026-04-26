# NeuroMusic Mirror

面向音乐人工智能课程展示的交互系统，目标是构建一个结合音乐理解、语义解释与情感改写的 Web Demo。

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
- 优先使用符号级整段重编配改写
- 回退时使用 `MusicGen` 做条件生成
- 提供 `轻改写版` 和 `强改写版` 两种结果

## 技术结构

### 前端

- `Streamlit`

### 分析模块

- 传统音频特征提取
- `CLAP` 语义匹配

### 改写模块

- `Basic Pitch` 旋律转写
- 规则化整段重编配
- `MusicGen` 条件生成回退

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

本机访问地址：

- `http://localhost:8501`

## 云端部署

推荐部署到 `Streamlit Community Cloud`。官方文档说明，创建应用时选择你的 GitHub 仓库、分支和入口文件即可；入口文件可以放在子目录中。部署入口可填：

- Repository: `Inception662/music-ai-course-project`
- Branch: `main`
- Main file path: `app/streamlit_app.py`

项目网页地址：

- `https://music-ai-course-project.streamlit.app/`

部署入口：

- `https://share.streamlit.io/`

首次部署时建议在 `Advanced settings` 中保持默认公开模式，并直接使用仓库里的：

- `requirements.txt`
- `packages.txt`
- `.streamlit/config.toml`

这几个文件已经为云端准备好了。展示模式已经内置静态交互预览，不依赖 `data/presentation_assets` 中的音频或 JSON 素材；汇报中的真实音频和结果可以直接放到 PPT 中展示。官方文档还说明：

- Community Cloud 支持从 GitHub 一键部署
- 资源有上限，约为 `0.078-2 CPU`、`690MB-2.7GB RAM`
- `.streamlit/config.toml` 可用于提高上传上限

来源：

- Streamlit Community Cloud 概览：https://docs.streamlit.io/deploy/streamlit-community-cloud
- 部署步骤：https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy
- 资源限制：https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app
- 上传大小配置：https://docs.streamlit.io/knowledge-base/deploy/increase-file-uploader-limit-streamlit-cloud

## 运行说明

- `CLAP` 和 `MusicGen` 首次运行时会下载模型权重
- 在没有合适 GPU 的情况下，推理和生成会走 CPU，因此速度会偏慢
- 改写模块当前更适合做片段级演示，而不是长时整曲改编
- Streamlit Community Cloud 是免费方案，但资源有限，重模型路径可能会自动回退到轻量逻辑
- 展示模式只用于稳定打开页面和演示交互按钮；实时模式才会调用上传、分析、问答和改写链路

## 当前版本说明

当前仓库只保留项目运行和展示所需内容：

- 应用代码
- 配置文件
- 启动说明
- 依赖清单

演讲稿、过程文档、缓存文件、模型输出文件不包含在仓库中。
