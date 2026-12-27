# 五个 Code + 生图项目的复现与资源清单

**GenEval++ 配对试验**　[8 道数量与空间题的结果](paired/README.md) · [原图、代码草图和编辑结果对照](paired/compare.html)。新增试验在 a800-8 的 5、7 号卡运行，两个项目均通过 REVERIX 调用 GPT-6.2-Sol。

2026-12-27 · [上游快照](../sources.tsv) · [论文和评测任务](../CODE_PLUS_IMAGE.md) · [下载记录](weights.log) · [模型张量体积](tensor_sizes.json)

**A800-8 实测**　[查看 7 号卡各环节显存、耗时与成图](a800/README.md) · [进程峰值 CSV](a800/peaks.csv)。A800 上的试验全部在本地推理，使用了替换模型或固定输入。下面的原版资源需求与实测配置需要分开看。

这轮选了五条免训练推理路径，重点是从代码或程序状态到生成模型成图这一段。均为单题工程试验，没有跑完整榜单。下表中的显存针对作者原版配置。远端模型显存由服务商承担，工作站只负责浏览器、绘图和网络请求。

| 项目及此次任务 | 推理时需要的模型 | API 和模型权限 | 原版单机显存依据 |
|---|---|---|---|
| [GenClaw](genclaw/README.md) · 5 红 3 蓝气球 | 论文为 Claude Opus 4.6 + Gemini 3.1 Flash Image。当前样例以 GPT-5.5 规划、写 SVG 并复核，Gemini 按草图精修 | 兼容 OpenAI Chat Completions 的网关和 `OPENAI_API_KEY`。独立图片网关再用 `GEMINI_BASE_URL`、`GEMINI_API_KEY`。要支持多模态、工具调用和图像字节回传 | 全走 API 时本地模型 **0 GB** |
| [Code as Pixels](code_as_pixels/README.md) · 检查中间帧并回退去噪 | 视觉模型判断并写 Python。本地扩散骨干在 LongCat-Image、FLUX.1-dev、Qwen-Image 等中选一 | OpenAI Responses API 或已登录的 Codex CLI。LongCat 和 Qwen 公开，FLUX.1-dev 需权限 | [作者表](https://github.com/Hongyang-Du/code_as_pixels)给出 LongCat 或 FLUX.1-dev 约 **32 GB**，Qwen **48 GB** 换入换出或 **80 GB** 常驻，H3 另见分项说明 |
| [MUSES](muses/README.md) · 两只猫的 3D 位置与朝向 | Llama 3 8B、CLIP ViT-L/14、ViT-B/32 与作者的朝向权重、Blender、SD3 Medium、InstantX SD3 Canny ControlNet | 默认推理不需付费 API。需 [Llama 原始文件](https://huggingface.co/meta-llama/Meta-Llama-3-8B/tree/main/original)与 [SD3 Diffusers](https://huggingface.co/stabilityai/stable-diffusion-3-medium-diffusers) 的访问权，另备 OBJ 资产 | 逐段运行。布局静态约 19.6 GiB，生成约 15.54 GiB。建议先用 **32–48 GB** 单卡，工程估计。论文实验机 8×3090 并非单例最低要求 |
| [AutoRef](autoref/README.md) · 橘猫 + 绿茶壶 | GPT-5.5 负责改写和选图，本地默认 FLUX.2-klein-4B。每题串行生成 3 张 | 原版推理用 `OPENAI_API_KEY`。4B 公开，9B 需授权。评测用 Qwen3-VL-8B，重新搜索才需 Claude Code 和 Docker | [作者环境](https://github.com/KuOnoda/AutoRef)为 **48 GB**。Qwen-Image-Edit-2511 约 **58 GB**，48 GB 可 CPU 卸载 |
| [AutoIllustrate](autoillustrate/README.md) · 论文三框流程图 | v0.5.0 默认 Claude Code 规划、Python 和 draw.io 构图、GPT-Image-2.5-Sunburst 重绘。full 模式另用 GPT-6-Astra 审核 | 默认 Claude 登录和 `OPENAI_API_KEY`，可选 Gemini。也可使用 [官方 Codex 选项](../hybrid/AutoIllustrate/docs/cli.md) | 全走远程模型时本地模型 **0 GB**，需要本地浏览器或绘图环境 |

## 已经能看到的成图

| 输入 | 真实生图结果 |
|---|---|
| ![按代码补齐 8 个气球](code_as_pixels/codex_edit.png) | ![8 个气球的照片](genclaw/codex/final.png) |
| ![三节点草图](autoillustrate/codex/full_figure.png) | ![三节点重绘](autoillustrate/codex/enhanced.png) |

**气球试验**从 GenClaw 的缺球测试稿出发，用 Code as Pixels 的 Codex 视觉客户端写 Python，执行后调用 GenClaw 的 I2ITool。生图传输层接 AutoIllustrate 已有的 Codex 内置 imagegen 调用函数。三个工具的顺序固定。照片保留 5 红 3 蓝，[归一化中心点](genclaw/codex/centers.json)平均偏移 0.006。视觉判断 12.73 秒，生图 55.71 秒。[精修提示词](genclaw/codex/prompt.txt)也给出了准确数量，本例不能证明只靠空间草图带来收益。

## CPU、浏览器与远程服务验证

- **GenClaw** 的 [9 次本机请求](genclaw/result.json)覆盖预置错误、Chromium 渲染、检查失败、修订、图生图传参和保存。模拟服务回显草图，用于验证流程。未测试论文中的 SAM 3 分层编辑。
- **Code as Pixels** [17 项官方测试](code_as_pixels/tests.log)通过。已登录的 Codex 经原版客户端识别少了一个蓝气球，[生成代码](code_as_pixels/codex_decision.json)在项目沙箱里执行。扫描两行颜色区段，[5 红 2 蓝](genclaw/draft_initial.png)变为 [5 红 3 蓝](code_as_pixels/codex_edit.png)。
- **MUSES** 用作者猫网格，手工固定位置和朝向。Blender 4.0 实际生成 [RGB](muses/results/frame000.png)、[深度](muses/results/depth.png)及原 SD3 入口的 [Canny 输入](muses/results/canny.png)。[另渲染 12 个朝向](muses/orientation/README.md)，按像素差匹配仓库内的 6 张参考图。自动审批以先前对并行任务限制大权重下载为由拒绝了约 354 MB 的校准权重下载，未实测微调 CLIP。未执行原版 Llama 规划与 SD3-ControlNet 生图。
- **AutoRef** [18 项测试](autoref/tests.log)通过，跳过依赖 GEMS 外部仓库的 1 项。默认生成器的 4 份权重与 [作者固定版本](autoref/weights.json)的 SHA-256 一致。
- **AutoIllustrate** [250 项测试](autoillustrate/test-suite.log)通过。默认 TeX 示例在预检停下，缺少 draw.io、Claude CLI 和 OpenAI Key。改用固定面板合成[可编辑 draw.io 文件](autoillustrate/full_figure.drawio)及 Pillow 预览。接着用官方第 5 阶段的 `--model codex` 通过内置 imagegen 生成[最终 PNG](autoillustrate/codex/enhanced.png)。[计入订阅的调用](autoillustrate/codex/metrics/api_usage.jsonl)耗时 72.851 秒。3 个标签和 2 条有向边均保留，布局由横排改为竖排。[提示词](autoillustrate/codex/prompt.txt)明确允许这种重排。

## 本地模型准备

已有 [Qwen3-VL-8B-Instruct](https://huggingface.co/Qwen/Qwen3-VL-8B-Instruct)。新增两份公开模型缓存，目录为 `/data/cache/code2image-five`，共 45.30 GB，约 42.2 GiB。仅下载 diffusers 路径，避免重复的单文件权重。两组 safetensors 与 Hugging Face 的 [FLUX.2 校验值](autoref/weights.json)和 [LongCat 校验值](code_as_pixels/weights.json)逐一对齐。未向公共服务发送本地权重。没有更改 /data 下已有训练环境。

| 仅读取权重文件张量 | 生图模型合计 | 同时常驻 Qwen3-VL 后 |
|---|---:|---:|
| FLUX.2-klein-4B 含 Qwen3 文本编码器、VAE | 14.87 GiB | 31.20 GiB |
| LongCat-Image 含 Qwen2.5-VL 文本编码器、VAE | 27.28 GiB | 43.61 GiB |

张量体积仅用于估算固定开销，推理还要给特征、中间帧、KV 缓存和 CUDA 运行时留显存。外部视觉 API 只省去额外的决策模型。生成骨干自身使用的文本编码器仍需保留或按需换入。

## H 集群的独立单卡任务

单卡任务的预检按平台 GPU 档位显示 20 CPU、220 GiB 主机内存。这些数值不能用于估计显存。集群提交配置、任务状态与日志保留在本机。

[只读跟踪脚本](track_job.py)只检查该任务，排队时约每 150 秒查询，运行时约每 30 秒查询。在终态核对 CUDA 测试日志和七段结果，写入 `job.json` 和 `terminal.log` 后退出。持续 15 次查询失败会记录失败并退出。脚本不取消或重提任务，依赖开发机保持运行。H 集群与 A800-8 各有自己的结果目录。H 集群的 Code as Pixels 默认不启用显存换入换出。

任务执行后，`five/peaks.csv` 会汇总每段的峰值 GiB。只看状态为 ok 的结果。PyTorch allocated 是活跃张量的分配峰值，reserved 包含分配器缓存，nvidia-smi 为 200 ms 间隔的整卡采样，可能漏过瞬时高点。不要把这三列相加。各阶段固定 seed 42，减去视觉决策模型时对照实验仍有任务、图像数量和输入长度差异，因此不能将两组峰值之差视为唯一的模型开销。

| 记录项 | 测量内容 |
|---|---|
| flux_only | AutoRef 默认 FLUX.2-klein-4B，原提示，双参考，1024² 单次 |
| autoref | 同一双参考，用 Qwen3-VL-8B 替代远端 GPT，作者代码串行三次生成 |
| genclaw | 固定官方工具路线，以 Qwen3-VL 写 SVG 和复核，FLUX.2-klein 精修。检查 local_result.json 中是否回退到预置草图 |
| autoillustrate | 官方第 5 阶段的输入，改用 FLUX.2-klein 重绘 1024×576。原提示较长，FLUX 默认上限 512 token |
| muses | 用 Blender RGB 图引导 FLUX.2-klein。该值只属于替代模型，原 SD3 ControlNet 另测 |
| cap_static | LongCat-Image、1024²、50 步，固定中途编辑和回退动作 |
| cap | LongCat-Image 与本地 Qwen3-VL。同时看 trace 的 edits 和 history，允许模型直接接受原图 |

## 复跑

以下命令从工作区根目录执行。已安装的环境和数据可直接使用。复跑同名阶段会重写该阶段输出。

```bash
cd reproduction
# CPU 单测、浏览器和 Blender 检查。需要允许本机回环服务
bash five/tests.sh
# 校验本地模型及环境
.runtime/agents/bin/python five/weights.py
HF_HUB_OFFLINE=1 .runtime/five/gpu/bin/python five/preflight.py
# 仅在已有 CUDA 单卡的计算节点运行
bash five/run_gpu.sh
# 或任选单项运行
bash five/run_gpu.sh flux_only autoref
bash five/run_gpu.sh cap_static cap
bash five/run_gpu.sh genclaw autoillustrate muses
# 汇总 PyTorch 与 200 ms 间隔的 nvidia-smi 采样
.runtime/agents/bin/python five/collect.py
```

单卡任务申请 1 GPU、8 CPU、96,000 MiB 主机内存，执行阶段限时 20 分钟。内存申请值与显存不同。[运行脚本](gpu_pilot.py)逐项执行，固定 seed 42，禁用外部模型下载和推理 API。

换机器时需要先取回 [上游仓库](../sources.tsv)与本例的 [两张参考图](../results/hybrid/)。[推理环境准备脚本](prepare_gpu.sh)面向当前机器的 Python 3.12、CUDA 12.6、PyTorch 2.13 环境，复用已有 CUDA 包、浏览器和 CPU 虚拟环境，另装 diffusers 0.40.0 与 torchvision 0.28.0。若缺权重，[下载脚本](fetch_public.py)接收目标缓存目录和可选 `msflux`、`longcat` 参数。可通过 `FIVE_MODELS`、`FIVE_QWEN` 修改模型目录。当前环境的 预检包括分词、多模态输入和代码子进程。
