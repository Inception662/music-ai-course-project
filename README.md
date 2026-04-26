# NeuroMusic Mirror

一个结合音乐理解、语义解释与情感改写的 Web 应用。用户可以上传音乐，查看情绪、氛围和风格分析，并生成目标情绪下的改写版本。

## 项目简介

这个项目关注三个核心问题：

- AI 能否理解音乐中的情感与氛围
- AI 能否解释音乐为什么呈现这种表达
- AI 能否在保留原曲部分特征的前提下，对音乐进行情绪化改写

当前系统包含：

- `CLAP`
- `Basic Pitch`
- `MusicGen`
- `Streamlit` 多页面交互界面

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
- 回退路径包含稳定音频级改写与 `MusicGen` 条件生成接口
- 提供 `轻改写版` 和 `强改写版` 两种结果

### 4. 离线高质量改写

- 使用 `tools/offline_rewrite.py` 离线生成 15 秒代表片段改写
- 主旋律音高顺序和上下行轮廓保持不变
- 默认保留原曲真实演奏作为主体，通过轻微变速、音色、混响、低频和柔和 pad 做情绪化重混音
- 输出可直接放入 PPT 或页面素材的 wav 文件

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

### 离线生成模块

- `Basic Pitch` / `librosa.pyin` 旋律提取
- `pretty_midi` MIDI 保存
- 内置合成与混音器输出 15 秒轻改写版和强改写版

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

## 离线高质量改写

离线脚本适合在本地电脑或 Google Colab 中运行。它不会依赖 Streamlit 页面，运行后会在 `offline_outputs/` 中生成音频结果。

本地运行：

```bash
python tools/offline_rewrite.py \
  --input your_song.wav \
  --emotion 悲伤 \
  --atmosphere 回忆感 \
  --output-dir offline_outputs
```

如果在 GPU 环境中准备好了 MusicGen 权重，可以尝试可选增强路径：

```bash
python tools/offline_rewrite.py \
  --input your_song.wav \
  --emotion 悲伤 \
  --atmosphere 回忆感 \
  --engine musicgen-melody
```

该路径会尝试生成伴奏/氛围底层，再把锁定主旋律混在最前面；如果 MusicGen 不可用，会自动回到稳定版。

输出文件：

```text
offline_outputs/
├── source_15s.wav
├── melody.mid
├── analysis_report.json
├── rewrite_light_15s.wav
├── rewrite_strong_15s.wav
└── rewrite_report.json
```

只运行离线分析，不生成改写音频：

```bash
python tools/offline_analyze.py \
  --input your_song.wav \
  --output-dir offline_outputs
```

分析结果在：

```text
offline_outputs/analysis_report.json
```

如果本地环境不方便配置，推荐打开：

```text
notebooks/offline_rewrite_colab.ipynb
```

在 Google Colab 中上传音乐并运行全部单元即可下载生成结果。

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

这几个文件已经为云端准备好了。官方文档还说明：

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
- 改写模块当前聚焦 15 秒代表片段，而不是长时整曲改编
- Streamlit Community Cloud 是免费方案，但资源有限，重模型路径可能会自动回退到轻量逻辑

## 当前版本说明

当前仓库只保留项目运行和展示所需内容：

- 应用代码
- 配置文件
- 启动说明
- 依赖清单

缓存文件和模型输出文件不建议提交到仓库中。
