# NeuroMusic Mirror 当前实现方案

## 1. 项目定位

NeuroMusic Mirror 是一个音乐智能分析与情绪改写系统。它的目标不是训练一个全新的大模型，而是把音频处理、音频-文本语义匹配、旋律转写和音乐改写组织成一条可运行的工作流。

系统解决三个问题：

1. 一段音乐整体更接近什么情绪、氛围和风格？
2. 这些判断来自哪些可计算的音乐特征？
3. 如果用户指定新的情绪和氛围，系统如何生成改写版本？

当前版本采用 Streamlit 做网页，部署后用户可以直接上传音乐、查看分析结果、提问，并生成轻改写版和强改写版。

## 2. 页面结构

项目保留四个页面：

1. `Home`
   - 项目介绍
   - 使用流程
   - 核心模块说明

2. `Analysis`
   - 上传音频
   - 执行情感、氛围、风格分析
   - 展示音频特征、CLAP 匹配结果和情感雷达图
   - 根据分析结果进行音乐问答

3. `Rewrite`
   - 上传待改写音频
   - 选择目标情绪、目标氛围、改写强度和保留程度
   - 生成轻改写版和强改写版
   - 展示代表片段、旋律摘要、改写结果和改动说明

4. `Tech`
   - 展示系统模块
   - 说明模型和服务分工
   - 说明失败回退机制

展示模式已经删除。页面只保留真实上传和真实处理链路。高质量改写结果推荐通过离线脚本生成，再放入 PPT 或页面素材中展示。

## 3. 整体流程

完整工作流如下：

```text
用户上传音频
-> 音频预处理
-> 音乐特征提取
-> CLAP 音频-文本匹配
-> 情感/氛围/风格推断
-> 自然语言解释与问答
-> 15 秒代表片段选择
-> Basic Pitch 旋律转写
-> 符号级或音频级改写
-> 输出轻改写版和强改写版
```

分析页只走前半段，改写页会复用分析能力并继续走生成链路。

## 4. 音频预处理原理

对应文件：`app/services/audio_preprocess.py`

上传音频之后，系统先做统一处理：

1. 使用 `soundfile` 读取音频字节。
2. 如果是双声道或多声道，转成单声道。
3. 将采样率统一到 `32000 Hz`。
4. 最多只处理前 `30 秒`，避免网页部署环境运行过慢。
5. 对空音频、异常数值、过短音频做容错。

这样做的原因是：用户上传的音频格式可能不同，如果不统一采样率、声道和时长，后面的特征提取、CLAP 匹配和改写都容易失败。

## 5. 音乐分析原理

对应文件：

- `app/services/analysis_pipeline.py`
- `app/services/audio_preprocess.py`
- `app/services/clap_service.py`
- `app/services/clap_subprocess.py`

分析模块由两部分组成。

第一部分是传统音频特征：

- `tempo_bpm`：速度。通常速度越快，唤醒度越高。
- `rms_energy`：平均能量。能量越强，听感越激烈。
- `dynamic_range`：动态起伏。起伏越大，戏剧性越强。
- `spectral_centroid`：频谱中心，可近似理解为音色亮度。
- `spectral_bandwidth`：频谱宽度，反映声音频率分布范围。
- `zero_crossing_rate`：过零率，可近似反映颗粒感或噪声感。
- `chroma`：十二平均律音级能量，用来估计大调/小调倾向。

第二部分是 CLAP 语义匹配：

系统预先准备一组文本标签，例如：

- sad piano music
- happy upbeat music
- calm ambient music
- tense suspense soundtrack
- dreamy atmospheric music
- cinematic emotional ending
- lonely rainy night music
- healing warm instrumental music

CLAP 会把音频和这些文本放到同一个向量空间里，计算相似度。相似度最高的标签会影响最终氛围判断。

最终输出包括：

- 情感标签
- 氛围标签
- 风格标签
- 置信度
- 多维情感分数
- 可读的特征解释
- CLAP 匹配结果

## 6. 情感维度推断逻辑

对应文件：`app/services/analysis_pipeline.py`

系统不是直接使用一个黑箱分类器，而是把基础特征映射到几个情感维度：

- `Valence`：积极/消极程度
- `Arousal`：激烈/平静程度
- `Warmth`：温暖感
- `Tension`：张力
- `Depth`：深沉感

例如：

- 小调倾向会降低 `Valence`。
- 速度和能量较高会提高 `Arousal`。
- 音色过亮会降低部分温暖感。
- 动态起伏和亮度会提高 `Tension`。

然后系统根据这些维度输出“克制的悲伤”“欢快激活”“紧张推进”“平静抒情”等结论。

## 7. 问答解释原理

对应文件：

- `app/services/explanation_pipeline.py`
- `app/services/qwen_audio_service.py`
- `app/prompts/qa_prompts.py`

问答模块不会重新分析音频，而是复用已经得到的分析结果。

流程是：

1. 把文件名、情感标签、氛围标签、风格标签、情感维度、关键特征和系统解释拼成上下文。
2. 把用户问题加入 prompt。
3. 调用统一的问答服务接口。

当前默认 provider 是 `fallback`，也就是用规则生成解释回答。这样做是为了保证部署后稳定可用。后续如果接入真实的 Qwen2-Audio 或其他音频语言模型，只需要替换 `QwenAudioService` 内部实现，页面层不需要重写。

## 8. 改写模块总体逻辑

对应文件：

- `app/pages/rewrite.py`
- `app/services/rewrite_pipeline.py`
- `app/services/basic_pitch_service.py`
- `app/services/symbolic_rewrite_service.py`
- `app/services/audio_rewrite_service.py`
- `app/services/musicgen_service.py`

改写页不是直接把整首歌扔给生成模型。它先把问题拆成几个步骤：

1. 从上传音频前 30 秒中自动找一个约 15 秒的代表片段。
2. 对代表片段做一次分析，得到原曲情绪、氛围、风格摘要。
3. 使用 Basic Pitch 尝试把片段转成 MIDI。
4. 如果 MIDI 可用，优先走符号级改写。
5. 如果符号级改写失败，走稳定音频级改写。
6. 如果还需要生成式模型路径，再走 MusicGen 服务。
7. 输出轻改写版和强改写版。

这样设计的原因是：真实生成模型在普通部署环境里很慢，也可能因为模型权重或内存限制失败。规则化和音频级路径虽然没有大模型那么自由，但更稳定，适合作为在线系统的基础版本。

## 9. 代表片段选择原理

对应文件：`app/services/audio_preprocess.py`

系统最多读取上传音频前 30 秒，然后在其中选择约 15 秒片段。

选择方法：

1. 按帧计算 RMS 能量。
2. 计算 onset strength，也就是声音事件变化强度。
3. 对每个候选窗口计算综合分数。
4. 选择能量和变化都比较明显的窗口。

这可以避免拿到完全安静或信息量很低的片段。

## 10. Basic Pitch 旋律转写原理

对应文件：

- `app/services/basic_pitch_service.py`
- `app/services/basic_pitch_subprocess.py`

Basic Pitch 用来从音频中提取旋律和 MIDI 信息。

系统会得到：

- MIDI 文件路径
- 音符数量
- 平均音高
- 最低音和最高音
- 平均音符时长

这些信息有两个用途：

1. 给页面展示，让用户知道系统抓到了怎样的旋律轮廓。
2. 给符号级改写使用，让改写结果尽量保留原曲旋律身份。

Basic Pitch 运行较重，所以系统做了缓存。相同音频再次处理时，会直接读取缓存结果。

## 11. 符号级改写原理

对应文件：`app/services/symbolic_rewrite_service.py`

如果 Basic Pitch 成功输出 MIDI，系统会优先使用符号级改写。

核心做法：

1. 读取 MIDI 中的音符。
2. 估计原曲的根音倾向。
3. 根据目标情绪选择音阶、速度、音高偏移、亮度、混响、低频持续音等参数。
4. 将原始音符映射到新的目标音阶。
5. 按轻改写版和强改写版分别设置不同强度。
6. 用简单合成器生成 15 秒 wav。

例如目标是“悲伤 + 回忆感”时，系统通常会：

- 放慢速度
- 转向小调色彩
- 降低音色亮度
- 增加混响
- 增强低频持续音和 pad

这条路径的优点是保留原始旋律线条比较明显，缺点是音色相对简单。

## 12. 音频级改写原理

对应文件：`app/services/audio_rewrite_service.py`

如果 MIDI 转写失败，系统会直接处理音频波形。

核心变化包括：

- `time_stretch`：改变速度
- `pitch_shift`：改变整体音高
- 频谱滤波：改变亮度和低频厚度
- 简单延迟叠加：制造混响和空间感
- 裁剪或补静音到固定 15 秒，不循环补齐
- 加淡入淡出并归一化音量

这条路径的优点是稳定、不依赖重模型，部署环境也更容易跑通。缺点是它更像“音频效果处理”，不是完整重新编曲。

## 13. MusicGen 路径

对应文件：

- `app/services/musicgen_service.py`
- `app/services/musicgen_subprocess.py`
- `app/prompts/rewrite_prompts.py`

MusicGen 路径用于生成式音乐改写。

系统会构造英文 prompt，包含：

- 目标情绪
- 目标氛围
- 保留原曲程度
- 改写强度
- 原曲分析摘要
- Basic Pitch 旋律摘要
- 用户补充描述

如果提供原曲片段，MusicGen 会把它作为 audio prompt。生成完成后，系统会裁掉开头属于原始提示片段的部分，只保留改写音频。

当前实现中，MusicGen 默认受部署环境影响较大。为了保证网页稳定，系统保留 MusicGen 接口，但优先使用更稳定的符号级和音频级改写。

## 14. 缓存与回退机制

系统包含多处缓存和回退：

- CLAP 结果缓存到 `data/cache/clap/`
- Basic Pitch 结果缓存到 `data/cache/basic_pitch/`
- MusicGen 结果缓存到 `data/demo_outputs/`
- CLAP 失败时返回启发式 fallback
- Basic Pitch 失败时返回空旋律摘要
- 符号级改写失败时回退到音频级改写
- MusicGen 失败时返回结构化错误信息

这个机制的目标是：某个模型失败时，页面尽量不要崩溃，而是继续给用户一个可解释的结果。

## 15. 离线高质量改写版本

对应文件：

- `tools/offline_rewrite.py`
- `tools/offline_analyze.py`
- `notebooks/offline_rewrite_colab.ipynb`

网页部署环境不适合现场运行大型音乐生成模型，因此项目增加了一个离线生成版本。它的目标是拿到更稳定、更适合 PPT 展示的 15 秒音频。

离线脚本运行后输出：

```text
offline_outputs/
├── source_15s.wav
├── melody.mid
├── analysis_report.json
├── rewrite_light_15s.wav
├── rewrite_strong_15s.wav
└── rewrite_report.json
```

离线版本的关键原则是“旋律锁定”：

- 不改变主旋律音符顺序。
- 不改变主旋律上下行轮廓。
- 不通过循环补齐时长。
- 默认保留原曲真实演奏作为主体，通过轻微变速、音色、混响、低频和柔和 pad 做情绪化重混音，避免手写 MIDI 合成器带来的廉价噪音感。

如果 Basic Pitch 可用，脚本使用 Basic Pitch 提取 MIDI；如果 Basic Pitch 失败，脚本使用 `librosa.pyin` 做单旋律兜底。这样即使没有重模型，也能生成一个完整的可听版本。

推荐使用方式：

```bash
python tools/offline_rewrite.py --input your_song.wav --emotion 悲伤 --atmosphere 回忆感
```

如果本地环境不会配置，推荐使用 Colab 笔记本。Colab 的优势是用户只需要上传音频、运行单元、下载 zip，不需要理解 Python 环境细节。

脚本默认使用稳定可控引擎。如果在 GPU 环境中准备好了 MusicGen Melody 权重，可以加 `--engine musicgen-melody`。该模式只把 MusicGen 当作伴奏和氛围底层，主旋律仍由 MIDI 锁定层单独渲染并混在最前面；如果 MusicGen 不可用，脚本会自动回退到稳定可控引擎。

## 16. 当前技术边界

当前版本已经能完成：

- 上传音频
- 音乐特征分析
- CLAP 语义匹配
- 情绪、氛围、风格推断
- 基于分析结果的问答
- 自动片段选择
- Basic Pitch 旋律转写
- 轻改写版和强改写版生成
- 离线 15 秒旋律锁定改写

当前限制：

- 最多处理上传音频前 30 秒。
- 改写结果固定为 15 秒片段。
- 真实 MusicGen 对部署资源要求高，可能不可用。
- 问答模块默认不是完整音频语言大模型，而是可替换的规则接口。
- 符号级合成音色比较基础，适合展示逻辑，不等于专业编曲成品。

## 17. 后续改进方向

可以继续升级的方向：

1. 接入更稳定的云端音乐生成服务，减少本地模型部署压力。
2. 增加情绪时间线，展示音乐在不同时间段的情绪变化。
3. 增加原曲与改写版的特征对比图。
4. 改进符号级合成器音色，使输出更像真实乐器。
5. 使用更强的旋律保留策略，例如 motif 检测和主题片段复用。
6. 引入真实音频语言模型，让问答直接结合音频和分析结果。
