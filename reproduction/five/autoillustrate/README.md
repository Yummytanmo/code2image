# AutoIllustrate 复现记录

**A800-8 替代试验**　固定输入后，单独第 5 阶段换用 FLUX.2-klein-4B 峰值 18.04 GiB。[对比不同后端](../a800/README.md)可见本地版本文字有变形。[Codex 版本](codex/enhanced.png)的字更清晰，布局变化也更大。

以 [SakanaAI 官方源码 v0.5.0](https://github.com/SakanaAI/AutoIllustrate/tree/af1c9a43b8cbcf430089882b8f2b0f05ba25b217) 为准。实测 Node 22.23.3、Python 3.12.15，TypeScript 构建成功，[官方测试通过 250/250](test-suite.log)。测试使用模拟 CLI 和本机回环服务，受限沙箱的第一次运行未完成，隔离环境重跑后通过。

[doctor](doctor.log) 检查通过 4/7，退出 1。隔离环境缺少 draw.io 桌面 CLI、Claude Code 和 `OPENAI_API_KEY`。[官方 TeX 示例](cli.log) 采用默认 medium，预检退出 2，未进入规划。此离线脚本未读取用户密钥，模型请求 0 次，无 GPU、模型下载或训练，未产出 AI 增强图。

在项目根目录运行。已有依赖直接用第一条，重新安装依赖及执行完整测试用第二条。后者需要 uv、Python 3.12、Node 22+、连接包仓库和本机回环权限。

```bash
bash reproduction/five/autoillustrate/run.sh
bash reproduction/five/autoillustrate/run.sh --install --tests
```

## 实际跑通的部分

[固定面板](fixture.py) 根据示例方法手写，代替前两阶段 Agent 输出。官方 `schema.py`、`compose.py` 和自动生成的 `generate_composite.py` 输出了[可编辑 draw.io](full_figure.drawio)，[验证](compose.log) 通过 3 个节点、2 条有向边及 2048×1152 画布坐标检查。[预览](fixture-preview.png) 由 Pillow 读取 XML 几何绘制，仅作接口测试。单独执行了[面板审核](inspect.log)、[全图增强](enhance.log)、[最终核验](verify.log)的 `--dry-run`。核验用同一预览图作参考和候选，读取 2 个手写问题，未打分。

## 真实生成所需服务

| 阶段 | 默认实现与鉴权 | 模型调用预算 |
| --- | --- | --- |
| 1 规划、2 面板编程 | headless 通过 Claude Code CLI 运行 `claude-opus-5-5`，使用独立登录或 `ANTHROPIC_API_KEY`。服务端点由 CLI 管理 | 规划、按面板分工，内部模型调用数不固定 |
| 3 可选检查与修复 | 同一 Agent，审核用 `gpt-6-astra` 和 `OPENAI_API_KEY`，请求 `https://api.openai.com/v1/chat/completions` | full 每面板最多 3 轮，每轮 3 项审核分别发起调用 |
| 4 合成与导出 | 本地 Python 与 draw.io CLI。无显示器时需虚拟显示环境 | 正常合成不调用模型，失败时可转交 Agent 修复 |
| 5 全图增强 | `gpt-image-2.5-sunburst`，high，`OPENAI_API_KEY`，向 `https://api.openai.com/v1/images/edits` 提交整张 JPEG 和提示词 | light、medium 各 1 张，full 含修复最多 3 张 |
| 6 可选核验与修复 | 同一 Agent，审核同阶段 3，默认 `openai-single` 批量检查 | full 最多 3 轮，每轮整体检查 1 次，有题目再批量调用 1 次 |

light、medium 跳过 3 和 6。按 full 默认配置、P 个面板计，常规上限为 9P + 6 次视觉审核和 3 次生图，另计 Agent 推理、格式纠错和 SDK 重试。云端推理无需本地模型显存，远端显存未知。默认模型名取自当前源码，在线可用性未测。

OpenAI SDK 接受 `OPENAI_BASE_URL`。可用 `--enhance-model gpt-image-2`，或用 `--enhance-model nanobanana` / `nanobanana-pro` 选择 `gemini-3.1-flash-image` / `gemini-3-pro-image`。Gemini 路径使用 `GEMINI_API_KEY` 与 `https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent`。full 全部审核转用 Gemini 时需同时设 `--audit-vlm gemini-3.1-pro --unit-test-vlm gemini-single`，审核模型映射到 `gemini-3.1-pro-preview`。Agent 单独鉴权。`--skip-enhance` 跳过后两阶段，仍需要 Agent 与 draw.io。

## 额外的本地模型接口

[local.py](local.py) 的 `run(render, out)` 使用官方 `enhance.py` 生成提示词和 JPEG，在内存中以回调替代 `_call_openai`。回调接收 6245 字符的提示词及仅含 1 张 RGB 2048×1152 图像的列表，返回 PIL 图像。out 可指定目录或 PNG 路径，旁边会保存提示词和输入 JPEG。[接口自检](local-test.log) 只使用原样返回的测试回调，无模型推理。换用本地生成模型属于单独实验，效果、费用与显存需独立记录。

## 官方 Codex 整图增强实测

独立于上文的隔离测试，使用项目的原版 `scripts/enhance.py --model codex`，由已登录的 Codex CLI 启动内置 imagegen。无独立 OpenAI API Key，没有本地推理模型。作者在[调用记录](codex/metrics/api_usage.jsonl)中将其标记为 GPT-Image-2，计入 ChatGPT 订阅。单次 72.851 秒，没有独立验证服务端模型版本。输入为固定面板经 Pillow 生成的预览，仍跳过上游编程 Agent 和真实 draw.io CLI 导出。

| [输入 2048×1152](codex/full_figure.png) | [输出 1672×941](codex/enhanced.png) |
|---|---|
| ![原始三框](codex/full_figure.png) | ![重绘的三框](codex/enhanced.png) |

[实际重绘提示词](codex/prompt.txt)要求紧凑布局，允许重排。三个标签完整，两条边仍从 AI Scientist 指向 Research paper 再指向 AI Reviewer。左右排列变成了从上到下排列。Codex 模式的输出尺寸是近似目标。

在 reproduction 目录复跑以下命令会使用订阅额度。

```bash
wk="$PWD/five/autoillustrate/codex"
.runtime/five/autoillustrate/venv/bin/python hybrid/AutoIllustrate/scripts/enhance.py \
  --workdir "$wk" --input "$wk/full_figure.png" --placement half-width \
  --model codex --out "$wk/repeat.png"
```
