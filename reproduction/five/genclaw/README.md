# GenClaw 本机复跑记录

**A800-8 实测**　固定使用草图和精修工具，Qwen3-VL-8B + FLUX.2-klein-4B 峰值 36.35 GiB。[SVG 渲染](../a800/five/genclaw/gpu/draft.png)是 5 红 3 蓝，[精修图](../a800/five/genclaw/gpu/final.png)是 5 红 4 蓝。[过程分析和配置](../a800/README.md)。

**本节核验使用模拟响应。下方另列真实生图测试。** 使用 [GenClaw 官方 Python 入口](https://github.com/yejy53/GenClaw/tree/beaf18ad6d9e01fbba91183bec2612e7da75e66f) 的气球示例。脚本以本机 HTTP 服务模拟全部模型回复，实际执行感知解析、工具调度、SVG 渲染、反馈纠错、图生图请求、存图和完成检查。仓库源码未改动。

从项目根目录执行 `bash reproduction/five/genclaw/run.sh`。需要允许 127.0.0.1 监听和无头 Chromium 启动。专用环境位于 `reproduction/.runtime/five/genclaw/`，首次安装用 uv、Python 3.12 及 [锁定依赖](requirements.txt)，跳过 Chainlit UI。复用 Playwright 1.57 的 Chromium headless shell 1200 和已有的 `reproduction/.runtime/lib`，缺浏览器时下载到专用目录。测试进程清空继承的密钥和代理，禁用 dotenv 和 GPU。原始会话记录在该环境的 `runs/*/trace.jsonl`。

## 本机证据

[9 次请求及校验结果](result.json) 中的模型名是服务路由标签。脚本故意在第一次响应少给一个蓝气球，随后模拟 FAIL 和修订代码。两张 640 × 400 草图由官方工具实际渲染，按两条固定水平线的色块计数验证。修订图与图生图接口收到的 PNG 按字节一致，接口原样回传该图。该测试未衡量模型自主纠错能力、照片质量或论文分数。

| [首轮草图](draft_initial.png) | [修订草图](draft_revised.png) |
| --- | --- |
| ![5 红 2 蓝](draft_initial.png) | ![5 红 3 蓝](draft_revised.png) |

## 真机模型和资源

[论文 §4.1](https://arxiv.org/html/2605.30248v1#S4.SS1) 将 Agent 写作 `Claude-ops-4.6`，默认生图使用 Gemini 3.1 Flash Image。[仓库样例配置](../../repos/GenClaw/config.example.yaml) 如下。

| 职责 | 模型与接口要求 |
| --- | --- |
| 感知、规划、SVG/HTML 编码、草图自检 | 共用 `OPENAI_MODEL_NAME=gpt-5.5`。需要兼容 OpenAI Chat Completions 的网关地址和密钥，支持工具调用及图片输入。代码模型可用 `CODE_LLM_ENABLED` 和 `CODE_LLM_*` 单独设置。 |
| 图生图、文生图 | 本次草图精修路线必须提供图生图能力。默认 `GEMINI_I2I_MODEL_NAME=gemini-3.1-flash-image-preview`，可共用上述网关，或配置 `GEMINI_BASE_URL` 与 `GEMINI_API_KEY`。[默认实现](../../repos/GenClaw/src/cc_genclaw/tools/_image_gen/core.py) 将草图作为 image_url 数据 URI 传入，要求在返回的 message.content 文本中找到 base64 图像。 |
| 可选工具 | 推理、格式化和最终图像复核可用主模型。复核模型可用 `VLM_REVIEW_MODEL` 覆盖。联网检索才需 `TAVILY_API_KEY`。 |

官方网关模式无需训练或本地模型显存，远端服务显存未披露。本节模拟测试未使用真实密钥、计费服务或 GPU。[默认工具集](../../repos/GenClaw/src/cc_genclaw/tools/__init__.py) 没有单独注册论文的 SAM 3 分层编辑工具。本次验证范围限于 SVG 场景路线。

## 追加实测，真实代码修复接真实图生图

这里使用替代服务。以[第一次少一个蓝气球的合成草图](draft_initial.png)为输入，先用 Code as Pixels 官方 Codex 视觉客户端获取[判断和编辑程序](../code_as_pixels/codex_decision.json)，交给原版代码沙箱补上气球，再由 GenClaw 官方 `I2ITool` 读取[修订图](../code_as_pixels/codex_edit.png)。[适配器](codex_i2i.py)将其图片传输层接到 AutoIllustrate 的 Codex 调用函数，由内置 imagegen 生成照片。外部生图走订阅，未调用 Gemini，未运行扩散模型中间回退。这里固定了工具顺序，初始错误由测试预置。

| [编辑代码执行后](../code_as_pixels/codex_edit.png) | [真实生成结果](codex/final.png) |
|---|---|
| ![修订图](../code_as_pixels/codex_edit.png) | ![生成的八只气球](codex/final.png) |

[实际精修提示词](codex/prompt.txt)明确提供数量，模型同样获得了草图，不能仅由这张图归因结构控制的收益。[生图用时](codex/metrics/api_usage.jsonl) 55.71 秒，原始输出 1586×992。目视检查及[HSV 连通区域检查](check_balloons.py)均为上排 5 红、下排 3 蓝。按颜色和从左到右的顺序配对，中心坐标在两张图各自除以宽高后计算欧氏距离，[平均 0.006、最大 0.008](codex/centers.json)。这是单张样例的颜色阈值检查。

在 reproduction 目录运行 `.runtime/agents/bin/python five/genclaw/check_balloons.py` 可复核已存照片。用 `.runtime/five/genclaw/venv/bin/python five/genclaw/codex_i2i.py` 会消耗订阅额度、重新出图。更换图片后需重新检查。
