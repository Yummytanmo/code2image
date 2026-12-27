# Code + 生图模型的 Agent 调研

2026-12-27。筛选条件是**中间程序能改变最终内容，生图或生成式编辑模型实际生成像素**。只用 VLM 看图打分、只让浏览器或 Blender 输出成品、只改写文字提示，都不算这条路线。某些框架有多种模式，以下仅讨论满足条件的运行分支。

如果只选三个起点，建议用 [GenClaw](repos/GenClaw/) 做文字转草图再出照片的基线，用 [MUSES](hybrid/MUSES/) 研究三维约束，用 [AutoRef](hybrid/AutoRef/) 研究多张参考图的身份保真。若能控制扩散采样内部过程，加上 [Code as Pixels](agents/code_as_pixels/) 检验中途纠错。**严格要求 Agent 逐题写出完整绘图程序时，GenClaw 最接近。** MUSES 的逐题输出主要是布局参数，AutoRef 的 Python 在搜索阶段写好，二者和逐题生成绘图源码有区别。

本轮在 [hybrid/](hybrid/) 固定 11 个作者仓库的快照，其中 10 个含实现，另一个 Code-as-Agent 只有论文资料。论文链接可核对实验协议，源码链接可核对程序实际调用哪一步。[完整提交号](sources.tsv)与前两轮共用。

## 1　从程序到照片，两次真实生图小试

两次均由当前编码 Agent 准备程序与输入、调用内置生图模型并查看成图，未接入各论文原版规划器。每例采样一次，模型端没有提供可固定的种子。图片保留原文件，无手工像素修补。下面的观察说明流程可以运转，尚不能推断优于纯文字或复现论文分数。

### A　SVG 作为整图条件

使用 [GenEval++ 第 41 题](results/genevalpp-28.jsonl) 的三只钟与一只猫。先用[独立对象源码](sketch_objects.py)和 [SketchDirector 合成接口](agents_demo.py)得到 PNG，再将 PNG 连同[完整提示](results/hybrid/genevalpp-41.prompt.txt)交给生图模型。提示加入了室内、光照、橘猫与搁板等信息，未在文字中列出三只钟的具体配色。这里借用了 GenClaw 的分阶段做法。

| [程序草图](results/agents/sketch/scene.svg) | [生图模型输出](results/hybrid/genevalpp-41.png) |
|---|---|
| ![左三钟右一猫的条件图](results/agents/sketch/scene.png) | ![生成的室内照片](results/hybrid/genevalpp-41.png) |

三只钟都在左侧，猫在右侧。钟框从上到下仍为绿、橙、蓝，猫的项圈和铃铛也保留下来。照片增加了植物、搁板和书等场景细节。按人工框估算，三个钟与草图对应框的 IoU 约为 0.90、0.89、0.80，猫约为 0.84。没有调用 GenEval++ 官方裁判。

### B　三维代码 → 渲染 → 边缘条件 → 照片

[Three.js 场景](results/agents/3dcodeverse/src/scene.js)用 3DCodeVerse 生成 [带材质的代理图](results/agents/3dcodeverse/table_t0.png)。[捕获脚本](capture_muses.py)只加载 MUSES 原始 [image_generation 函数](hybrid/MUSES/inference_code/sd3_controlnet.py)，执行其 OpenCV Canny 预处理，在进入 SD3 前取出控制图。模型收到的是这张黑白边缘图与[文字提示](results/hybrid/tea.prompt.txt)，颜色和材质由文字给出。**本次用普通参考图接口传递边缘图**，没有加载 MUSES 的 SD3 或 ControlNet 权重。[记录中的 0.7 和 20 步](results/hybrid/muses-input.json)是截获的原始调用参数，不适用于右图的生成器。

| [三维代理](results/agents/3dcodeverse/table_t0.png) | [MUSES 边缘输入](results/hybrid/tea-canny.png) | [生图模型输出](results/hybrid/tea.png) |
|---|---|---|
| ![三维渲染](results/agents/3dcodeverse/table_t0.png) | ![Canny 控制图](results/hybrid/tea-canny.png) | ![茶具照片](results/hybrid/tea.png) |

壶左杯右、壶在隔热垫上、杯在碟上均保留。投影框与成图人工框 IoU 约为壶 0.89、杯 0.78。**保留大轮廓不代表保留局部形状**，壶身出现了原模型没有的椭圆凸饰，位置接近原渲染高光。单例不能确定成因。可固定相机和物体，用材质渲染的边缘、纯几何轮廓与深度条件做对照，统计新增零件和轮廓偏移。

[人工框与计算结果](results/hybrid/checks.json) · [计算程序](hybrid_checks.py)。草图框由连通域提取，三维框由顶点投影得到，成图框由本次人工目视估计。分别按图片宽高缩放到同一坐标系再计算 IoU。这里仅供检查示例，正式实验应使用一致的检测、匹配与缺失实例计分协议。

## 2　最相关的近期工作

### 直接控制整张图或扩散过程

| 论文与源码 | Agent 写什么，模型接收什么 | Bench 与免训练条件 |
|---|---|---|
| [GenClaw，2026.05](https://arxiv.org/html/2605.30248v2) · [官方仓库](https://github.com/yejy53/GenClaw) | Agent 逐题写 SVG、HTML 等草稿，渲染后把图和提示传给 [I2I 接口](repos/GenClaw/src/cc_genclaw/tools/_image_gen/core.py)。要从日志核实确实传入了草图。 | GenEval++、LongText-Bench、Mind-Bench、ImgEdit。免训练，要规划和生图接口。 |
| [Code as Pixels，2026.12](https://arxiv.org/abs/2612.17346) · [官方仓库](https://github.com/Hongyang-Du/code_as_pixels) | 观察中间去噪预览，VLM 写 Python 修改视觉状态，冻结的扩散骨干继续生成。适合比较同一约束在采样前加入和中途修复的差异。 | 生成含 GenEval、GenEval 2、DPG、WISE 等，单轮编辑含 ImgEdit、RISEBench++ 等，多轮 LME、MSE、EdiVal。需可控采样接口、GPU 及 VLM。注意[许可](agents/code_as_pixels/LICENSE)。 |
| **[AutoIllustrate，2026.10](https://arxiv.org/html/2610.18933v1#S7)** · [官方仓库](https://github.com/SakanaAI/AutoIllustrate) | 论文方法 → Python 算坐标、Matplotlib 和 draw.io 合成 → [Phase 5 整图重绘](hybrid/AutoIllustrate/scripts/enhance.py) → 视觉审查再修。适合测箭头方向、标签、数值是否被重绘改变。 | PaperBananaBench。推理免训练。[论文附录](https://arxiv.org/html/2610.18933v1#A5.SS1)用 GPT-Image-2，当前 v0.5.0 默认 gpt-image-2.5-sunburst，需 API，完整流程需 draw.io。 |
| **[MUSES，AAAI 2025](https://arxiv.org/abs/2408.10605)** · [官方仓库](https://github.com/DINGYANB/MUSES) | Llama 生成布局参数，程序调资产和朝向，[Blender](hybrid/MUSES/inference_code/render_image.py) 输出条件图，Canny → SD3 ControlNet → 照片。骨干不需要理解完整的渲染风格。 | T2I-CompBench 用 5 个结果选优，[T2I-3DisBench](hybrid/MUSES/dataset/T2I-3DisBench.txt) 50 题测数量、朝向、3D 关系和相机。可复用作者提供的朝向 CLIP 等权重，另需 SD3、资产与 CUDA。 |
| **[SpatialGuard，2026.09](https://arxiv.org/html/2609.01582v1#S3)** | GPT-5 规划可执行三维布局，渲染实例掩码并对齐文本，FLUX.1-dev 出图，视觉评审再改布局，最多 4 轮。非常适合研究空间约束如何从代理图传到照片。 | 作者固定题集，评存在、位置、关系、深度、尺度、支撑和构图。权重冻结，论文用 H200。未核实官方可执行仓库或题单。 |
| **[3D Space as a Scratchpad，CVPR 2026](https://arxiv.org/html/2601.14602v1#S3)** · [项目页](https://oindrilasaha.github.io/3DScratchpad/) | FLUX 生成主体身份图，Hunyuan3D 建模，Agent 规划可移动物体和相机，PyTorch3D 提取深度，SIGMA-Gen 用深度、身份图和提示共同生成。主体图可以由模型构造，需与用户给定身份的任务分开。 | GenAI-Bench 高级子集 870 题、CompoundPrompts 540 题，VQAScore 与 Q-Align。可组合现有模型，未核实完整官方仓库。 |

### 程序选择参考、控制生成工具或编辑采样图

| 论文与源码 | 可执行表示和实际生图路径 | 适合复现什么 |
|---|---|---|
| **[AutoRef，2026.09](https://arxiv.org/html/2609.35530v1)** · [官方仓库](https://github.com/KuOnoda/AutoRef) | 编码 Agent 在搜索时优化 Python 程序。部署时[同一个程序](hybrid/AutoRef/harnesses/autoref_harness.py#L306)先按原顺序和背景优先顺序分别生成 A/B，检查缺失、错配，换位对比，再根据批评生成 C。无合适锚点时回退到重新采样。 | 复用现成程序不需要跑搜索。FLUX.2 klein 4B/9B、Qwen-Image-Edit-2511 可选，另需推理模型。[MultiBanana](https://huggingface.co/datasets/kohsei/MultiBanana-Benchmark) 四参考留出 133 题，三、五参考各 96。重点看身份漏失与参考顺序效应。 |
| **[Code-as-Agent，2026.12](https://arxiv.org/html/2612.03558v1)** · [官方仓库](https://github.com/PolyU-VCLab/CodeasAgent) | 元 Agent 直接改写 Python 的 T2IAgent，组合生成、验证、编辑等模型调用。论文分别对 Qwen-Image-2.1、Gemini 3.1 Flash Image 演化程序。 | GenAI-Bench、TIFA、T2I-CompBench、GenEval++、Qwen-Image-Bench。**[本地快照](hybrid/CodeasAgent/)只有说明、引用和配图**，不能复跑论文程序。 |
| **[ComfyClaw，2026.07](https://arxiv.org/html/2607.01709v1)** · [官方仓库](https://github.com/Moms-Organic-Agent-Lab/comfyclaw) | Agent 改写可执行的 ComfyUI 节点图，LongCat-Image 或 Z-Image-Turbo 采样，区域级 VLM 检查触发重连与修复。[节点图代码](hybrid/comfyclaw/comfyclaw/workflow.py)和[反馈循环](hybrid/comfyclaw/comfyclaw/harness.py)可拆开测试。 | GenEval 2、DPG-Bench、OneIG 中英文。免训练，需要 ComfyUI、权重和推理服务。若想直接对比生成一次与执行多轮纠错，优先试这个。 |
| [ComfyAgent / ComfyBench](https://arxiv.org/abs/2409.01392) · [官方仓库](https://github.com/xxyQwQ/ComfyBench) | 多 Agent 写 Python 风格的工作流程序，经[解析器](hybrid/ComfyBench/utils/parser.py#L185)还原节点图，交给 ComfyUI 生成。 | 200 题含静态图 122 题。Pass rate 测工作流执行成功，resolve rate 测结果能否解决任务。免训练，节点和权重需要安装。 |
| [VisProg](https://arxiv.org/html/2211.11559v1) · [官方仓库](https://github.com/allenai/visprog) | 只选 [REPLACE 分支](hybrid/visprog/engine/step_interpreters.py#L1252)。语言模型写 SEG → SELECT → REPLACE 程序，分割、选择后交给 Stable Diffusion Inpainting 补画。 | 论文编辑集 65 图片、107 条指令，包含不调用生图的其他分支。免训练，早期 GPT-3 和依赖接口需适配。 |

**一个可比较的论文结果**　[AutoRef](https://arxiv.org/html/2609.35530v1) 在 MultiBanana 留出的四参考任务上，把 FLUX.2 klein 4B 从 5.72 提高至 7.37（满分 10）。这是论文报告。它要生成三个候选，公平对照还应加入同一骨干的三次独立采样加相同裁判选优，才能分离「多花两次采样」和「参考重排、定向修正」的收益。

### 补充方向，单独看待

- **按元素调用生图模型**。[MaLiang-Harness](https://github.com/gulucaptain/MaLiang-Harness) 的 [code_directed 模式](hybrid/MaLiang-Harness/docs/USAGE.md)先规划组件，Qwen-Image 生成局部主体或纹理，经裁切、预览和放置进入 JS 场景。[本地配置](hybrid/MaLiang-Harness/harness.json)默认最多生成 1 个组件。必须检查 trace 中生成的素材是否实际进入最终画面，不能把 [MaLiang-IBench](https://arxiv.org/abs/2609.34309) 整体成绩当成该分支成绩。[Any2Poster](https://arxiv.org/html/2606.02915v1) 的[面板生图入口](hybrid/Any2Poster/any2poster/stages/generate_stage.py#L250)调用 Gemini 图像模型生成插图，HTML/CSS 组织海报。[官方仓库](https://github.com/Any2Poster/Any2Poster)与 [Any2Poster Bench](https://huggingface.co/datasets/Any2Poster/any2poster-bench)适合研究局部生图后如何保住文字排版。这两种流程均可调用现成模型。
- **用结构化布局对照整段绘图代码**。[LayoutGPT](https://github.com/UCSB-AI/LayoutGPT) 的 [2D 脚本](hybrid/LayoutGPT/run_layoutgpt_2d.py)生成 CSS 风格布局，解析成目标框后由 [GLIGEN](hybrid/LayoutGPT/gligen/gligen_layout_spatial.py) 生成图像。[NSR-1K](hybrid/LayoutGPT/dataset/NSR-1K/) 本地验证集含计数 762 条、位置 283 条。[VPGen](https://vp-t2i.github.io/) 同样向 [GLIGEN](hybrid/VPGen/inference_images.py#L152) 提供物体短语及框，采用经过微调的 Vicuna，可用[发布权重](https://github.com/j-min/VPGen)做推理。两者适合测「只给框是否已经够用」，都不是自主反复编程纠错的系统。
- **只做布局反馈的近邻方法**。[coDrawAgents](https://arxiv.org/html/2603.12829v1) 在无布局时用 FLUX、有布局时用 3DIS，Interpreter、Planner、Checker、Painter 结合当前图像交流。测 GenEval、DPG-Bench。[作者仓库](https://github.com/ChunhanLiii/coDrawAgents)在核查时仍标记待发布，未计入已拉的实现。

## 3　可以直接复查哪些内容

| 本次运行 | 结果与边界 |
|---|---|
| [AutoRef 测试](results/hybrid/autoref-search.log) | 16 项通过。覆盖参考重排、候选选择、搜索记录、数据划分，模型调用使用模拟上下文。没有生成 MultiBanana 预测。 |
| [ComfyClaw 测试](results/hybrid/comfyclaw.log) | 36 项工作流测试通过。校验图结构和操作，不涉及 ComfyUI 实际采样。 |
| [ComfyBench 静态图清单](results/hybrid/comfy-image-tasks.json) | 从 [200 条原任务](hybrid/ComfyBench/dataset/benchmark/instruction/complete.json)筛出 44 条 t2i 和 78 条 i2i。含放大等任务，若只测生成式模型，要再按实际采样节点筛选。样例有线稿变红花、照片中物体替换等。 |
| [茶具工作流程序](examples/tea.comfy) 与 [ComfyUI API JSON](results/hybrid/tea-comfy-api.json) | 先将 ComfyBench 官方 015 号涂鸦示范工作流转成程序再还原，12 个节点类型保持。另编写 10 节点茶具示例，调用官方解析器编译，ComfyClaw 连线校验通过，故意删除控制网络节点后能检测错误。这个示例使用 SD1.5 系列节点，需配套权重，未实际采样，和上面的茶具成图使用不同后端。 |
| [AutoIllustrate 预演](results/hybrid/autoillustrate-dry.log) | 用上轮 Agent2Figure 的 PNG 测了第 5 阶段的输入、分辨率和重绘提示词。没有配套 draw.io 源文件，跳过嵌入图表保护。dry-run 未调用生图接口。 |
| [MUSES](results/hybrid/muses-input.json) | 核实 50 条 T2I-3DisBench 和实际边缘输入。完整实验需多个模型、Blender 与资产。原脚本先切到 inference_code 再读提示文件，建议传绝对路径。 |

**已有环境**　在项目根目录运行下列命令会重建控制图、编译工作流、检查已保存的两张模型输出、执行上述单元测试和预演。不会重新请求生图，两个照片的再生成需要使用相应参考图和保存的完整提示调用生图模型。

```bash
bash reproduction/run_hybrid.sh
```

**新环境**　先按 [README](README.md) 和 [第二轮环境说明](BENCHMARKS.md)准备旧的固定样例和 CPU 环境，保留 results 中的两张生图输出和对应条件。然后在 reproduction 下执行以下命令。脚本不会把第三方仓库内的 Agent 技能安装进宿主环境。

```bash
bash fetch.sh
uv pip install --python .runtime/agents/bin/python --target .runtime/hybrid markdown_to_json==2.1.2
bash run_hybrid.sh
```

**真正复现作者模型的入口**　以下命令分别在仓库自己的推理环境中运行，涉及外部接口或 GPU，当前尚未执行。

- [MUSES 依赖表](hybrid/MUSES/README.md)列出 Llama 3、CLIP、SD3、ControlNet 和朝向校准权重。进入 hybrid/MUSES 后可运行 `bash multi_runs.sh "$PWD/test_prompt.txt" pilot`。若只关心第一题，可从 [T2I-3DisBench](hybrid/MUSES/dataset/T2I-3DisBench.txt) 单独取一条，替换输入路径。不要把一次采样与论文的五选优混报。
- [AutoRef](hybrid/AutoRef/README.md) 复用现成 Python 即可，不必先跑程序搜索。按作者说明取参考图和评测数据后，在 hybrid/AutoRef 内运行 `python -m autoref.multibanana --split test --generator flux-klein-4b`。单条自选参考图的参数见 [generate.py](hybrid/AutoRef/autoref/generate.py)。
- [ComfyClaw](hybrid/comfyclaw/README.md) 配置 ComfyUI、模型和节点后，使用 `uv run comfyclaw run --prompt "two blue cars" --iterations 3`。测试同一工作流多轮修复时保存每轮 JSON 和候选图。若单独试 [茶具 JSON](results/hybrid/tea-comfy-api.json)，把 [tea-canny.png](results/hybrid/tea-canny.png) 放入 ComfyUI input 目录，将检查点与 Canny ControlNet 文件名改为实际的兼容权重名。该文件是 API 节点图，不包含 UI 画布坐标。

## 4　下一步优先做的对照

1. **空间和数量**。对 [GenEval++ 的 28 道试跑题](results/genevalpp-28.jsonl) 固定同一个支持图像条件的后端，比较原提示、同一文字计划、文字计划加框图、文字计划加 SVG。保持颜色和位置等文字信息一致。先评中间布局，再评生成照片。四组各一次共 112 张，正式对比扩到 280 题。
2. **三维代理是否带来额外信息**。在 T2I-3DisBench 先选同一场景不同视角。比较纯文字、二维框、三维 RGB 代理图、三维轮廓图。所有组复用同一个生图模型和相机描述。单列物体朝向、遮挡、支撑与多余零件，禁止只看整体相似度。
3. **主体一致性**。四参考任务上比较原顺序直接生成、三次采样选优、AutoRef、AutoRef 加指定的三维条件图。最后一组是新实验，需要支持额外输入图的后端。记录身份互换、主体缺失、背景错选，并单列每题的图像调用数与成本。
