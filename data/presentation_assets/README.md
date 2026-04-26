# Presentation Assets

这个目录用于课程汇报时的展示模式素材。

你需要准备：

- `demo_bundle.json`
- 原始示例音频
- 改写后的轻改写版音频
- 改写后的强改写版音频

建议把音频文件也放在这个目录中，然后在 `demo_bundle.json` 里使用相对路径引用。

最简单的流程：

1. 复制 `demo_bundle.template.json` 为 `demo_bundle.json`
2. 把其中的文字结果改成你最终想展示的版本
3. 把 `audio_path` / `source_audio_path` / `variants.*.audio_path` 改成你自己的文件名
4. 把对应音频文件放进本目录
5. 提交并推送到 GitHub
6. Streamlit Cloud 会自动更新，页面里切到“展示模式”即可
