# Code-to-Image Agent 评测与免训练复现

**最新筛选**　聚焦代码与生图模型协作请看 [Code + 生图模型](CODE_PLUS_IMAGE.md)。本文是较宽范围的第二轮记录，包含独立渲染工具。

2026-12-27 核对。覆盖原清单 9 篇方法、6 篇评测，另拉取 [14 个项目](agents/)，含相邻方向和对照方法。全部仓库的 URL、提交号与稀疏目录在 [sources.tsv](sources.tsv)。首轮记录见 [README](README.md)。

**建议主线**　研究「写代码构图后，真实照片中的数量、位置和主体一致性是否改善」，优先做 GenClaw 的显式草图和 Code as Pixels 的采样中途纠错，保留 CEVR 的纯代码输出作为对照。先用 GenEval++ 检验最终照片，另用 GenEval 2 逐项定位错误。若加入参考图，换用 DreamOmni2Bench 和 SconeEval。仅有文字的组合题测不到指定主体是否被保留。

**本机可以直接看**　[两轮 Canvas](results/agents/cevr/turn2.png) · [SVG 对象构图](results/agents/sketch/scene.png) · [三维桌面](results/agents/3dcodeverse/table_t0.png) · [三维俯视](results/agents/3dcodeverse/above_t0.png) · [自动修复记录](results/agents/attribution/verification.json) · [文生图分支演示](results/agents/code-as-pixels/t2i.html) · [编辑分支演示](results/agents/code-as-pixels/ti2i.html)。两个 HTML 可直接用浏览器打开。

## 1　各篇到底测什么

### 生成、编辑和重建的 9 篇方法

| 方法 | 论文实际使用的 Bench | 一道题如何输入、交付和判分 | 免训练复现边界 |
|---|---|---|---|
| [GenClaw](https://arxiv.org/html/2605.30248v2#S4) | **GenEval++、LongText-Bench、Mind-Bench、ImgEdit** | 组合描述 → 照片，GPT-4.1 检验语义和照片感。中英文长文 → 含字图，OCR 匹配。隐式知识题可附图，按 [Mind-Bench](https://arxiv.org/html/2602.01756v1#S4) 检查清单判严格成功。原图和指令 → 编辑图，报 VLM 分及非编辑区 PSNR、SSIM。 | 方法免训练。[本地工具](repos/GenClaw/)可画草稿，完整生成需要规划和生图接口。当前仓库未核实完整的 SAM 3 分层编辑链。 |
| [Look Before You Code / VisCode](https://arxiv.org/html/2612.32791v1#S4) | **GenEval++** 280、GenEval 553、SpatialGenEval 1,230 | 用最终图答组合与空间题。[补充实验](https://arxiv.org/html/2612.32791v1#A3)还对齐 SVG 与成图，算 SSIM、实例框 IoU、Recall@0.5，另评真实感。SpatialGenEval 表中 SVG 方法用纯文字规划。 | 可另搭初图辅助规划对照。注意力 Query 注入需要采样内部接口，未核实完整官方代码。 |
| [CodeImageGen / Pictor](https://arxiv.org/html/2612.02434v1#S5) | **GenEval 2** 800、PRISM-Bench 700，另有 GenOlympiad、DPG-Bench、WISE | 提示 → 单个 JS 程序 → 离线浏览器 512² 成图。记录能否执行。前两项分别测原子问答、指令对齐与美感，后三项侧重严格约束、长描述和知识。 | [纯 JS 渲染](repos/codeimagegen/)已可运行。Pictor 可用发布权重免重训推理，论文 SFT/GRPO 训练需另配。 |
| [Code-As-Policy / CAP](https://arxiv.org/html/2612.06940v1#S3.SS1) | 生成用 **R2I-Bench、IGenBench**，编辑用 **UniREditBench、RISEBench** | 数值或因果推理 → 结果图。图表题 305 例、30 类，逐题准确率与整图全对率分开。[作者增补视觉题](https://arxiv.org/html/2612.06940v1#A2)。编辑看状态推理、外观保持和合理性。 | 路由和前后图思路可免训练验证。未核实官方实现。[本地前后草图](results/pair.png)只验证条件构造。 |
| [MAGPIE](https://arxiv.org/html/2611.32462v1#S4) | **DreamOmni2Bench、SconeEval** | 多张主体参考图和指令 → 单张合成或编辑图。前者分生成、编辑及具体、抽象要求算成功率。后者的 COM 联合考察指令和主体保真，DIS 考察选择正确主体，另报准确率与 F1。 | 代理场景本身可免训练验证。论文的条件生成器做过适配，未核实可直接加载的作者适配器。 |
| [CoCo](https://arxiv.org/html/2603.08652v2#S4) | **StructT2IBench、OneIG-Bench 的中英文文字子集、LongText-Bench** | 文本 → 模型写代码 → 执行预览 → 最终图片。结构图按细粒度问答，文字图按 OCR、编辑距离等各自协议。LongText 每题采样 1 张。 | 有[发布权重](https://huggingface.co/mickyhimself/CoCo)，[本地仓库](repos/CoCo/)主要是执行器，完整交错推理仍需接 BAGEL。 |
| [VIGA](https://arxiv.org/html/2601.11109v3#S4) | **BlenderBench、BlenderGym、SlideBench** | 目标图或交互观测 → 多轮写程序、渲染、检查。BlenderBench 分相机、固定编辑和探索等，报光度损失 PL↓、负 CLIP↓ 和 VLM↑。BlenderGym 另测单步任务，SlideBench 看幻灯片执行与质量。 | [Agent 免训练](repos/VIGA/)。完整运行要 Blender、模型与选用的工具。每轮候选数和迭代轮数应分别固定。 |
| [CAGE](https://arxiv.org/html/2604.09691v1#S2) | 自建 **400 条 K–12 教育图题** | 带标签要求的描述 → 教学图。标签逐项完全匹配 LEM、字符错误率 CER，另用 FID 和人工吸引力评分。EduDiagram-2K 是训练资源。 | 公开复现条件不足。可先比较代码图与精修图的标签保真。 |
| [Vec2Pix](https://arxiv.org/html/2602.14443v1#S4.SS3) | **AnyEdit** 抽取约 5,000 对图像 | 给源图和目标编辑对，验证简化向量表示的重建与区域替换，报 FID、LPIPS、SSIM、PSNR。部分实验用真值遮罩。 | [项目页](https://guolanqing.github.io/Vec2Pix/)未核实可直接运行的完整生成器。需要区分有真值遮罩的实验和开放指令编辑。 |

### 常见同名陷阱与真实题目

**GenEval、GenEval++、GenEval 2 要各开一张表。** [GenEval](https://github.com/djghosh13/geneval) 经典版用检测器核对组合条件。[GenEval++](https://github.com/yejy53/Echo-4o/blob/master/Eval.md) 组合要求更密集，这里使用的裁判还要求照片感。[GenEval 2](https://github.com/facebookresearch/GenEval2) 用分解问答与 Soft-TIFA，能分别查看计数、动作、属性、方位等。渲染器通过率、草图几何正确率、最终照片正确率需分列。

| 输入样例或任务形式 | 允许给生成模型的信息 | 评分端保留的信息和本地入口 |
|---|---|---|
| GenEval++ 原始第 41 题，左边三只钟，右边一只猫 | 只给 [prompt](results/genevalpp-28.jsonl) | [类别、数量与区域](results/genevalpp-28-meta.jsonl)。本地 28 题按七类各取四条，原始 280 条和 [裁判代码](eval/Echo-4o/test_scripts/)也已备好。 |
| GenEval 2 第 24 号题，`two blue cars` | [prompt 与复现种子](results/geneval2-60.jsonl) | [三项问答](results/geneval2-60-meta.jsonl)分别问有几辆车、是否为蓝色、是否有车。共享的 60 题均有计数，51 题含属性，38 题含方位，9 题含动作，标签可重叠。 |
| LongText-Bench，标牌或海报等场景嵌入指定文字 | [中英文描述](eval/X-Omni/textbench/)，各 160 条 | 按[原协议](https://arxiv.org/html/2507.22058v1#A1)每题四张，OCR 后英文按词、中文按字统计匹配。词序和排版需要补评。比较前统一采样次数。 |
| ImgEdit Basic 第 1082 题，把龟壳表面改光滑 | 读 [JSON](eval/ImgEdit/Benchmark/Basic/basic_edit.json) 指定的原图和指令 | 本机有 737 题、9 类模板和脚本。另取[原图包](https://huggingface.co/datasets/sysuyy/ImgEdit/blob/main/Benchmark.tar)及[非编辑区评分所需遮罩](https://huggingface.co/datasets/wyh6666/GEditBench_ImgEditBench_with_mask)。 |
| StructT2IBench，结构图或密集内容图 | 给 [caption](https://huggingface.co/datasets/hshjerry0315/StructT2IBench) | 1,714 例、37,941 个问答。已拉取[评分代码](eval/Structured-Visuals/)，未取全量数据。 |
| [DreamOmni2Bench](https://huggingface.co/datasets/xiabs/DreamOmni2Bench)，两位指定主体同框或交互 | 参考图按固定顺序输入，附主体关系与编辑要求 | 分开记录主体遗漏、身份交换、错选、位置、接触。后五项可作为附加人工诊断，论文成绩要遵循原裁判协议。 |

### 6 篇以评测为主的论文

| 论文与实际基准 | 任务规模与交付物 | 最值得借用的判据 |
|---|---|---|
| [VS-Code Bench](https://arxiv.org/html/2612.34255v1#S3) | 1,373 例中，图像生成 275、图像编辑 248，另有视频生成 200、视频编辑 300、像素视觉 350。交付图像、视频或数值结果。 | 先按各来源协议评分，再按来源等权平均。优先取 [523 道静态图任务](data/VS-Code-Bench/)，编辑原图需另配。 |
| [How Far… / AgentDrawBench](https://arxiv.org/html/2610.19025v1#S3.SS2) | 200 条文生图提示，7 类，来自 Arena-T2I-Hard、HPDv3、BizGenEval、GraphicWeaver。 | 结构用逐条检查通过率。感知质量另做换位配对，平局计半。很适合区分结构改善与观感退化。 |
| [Code-Native Visual Intelligence / CVI-Bench](https://arxiv.org/html/2612.14575v2#S4) | 420 例，含分割、深度、法线、光流，生成与编辑分别只有 50 例。用受限画布程序作答。 | 回放笔画核验像素。文生图报 VQAScore，编辑报 UGE，感知评分单列。[本机回放](results/cvi/)已验证 3,179 笔。 |
| [GenByCode / EaselBench](https://arxiv.org/html/2612.18142v1#S3) | 1,000 项。纯文生图 268、参考图创作 266、单次编辑 266、连续编辑链 200，每链 2–5 轮。DrawTrace 是执行框架。 | 单轮评指令、美感、连贯和伪影。多轮 G-score 在相关性或保留度首次低于 7 时，从当轮起记零。[仓库快照](repos/GenByCode/)仅有 README。 |
| [LedgerSVG](https://arxiv.org/pdf/2612.18432#page=4) | 测试集 120 个设计、600 任务、1,200 请求、2,840 原子目标。文字和图像转 SVG、单项与复合编辑、3–7 轮连续编辑。 | 先验证 SVG，再逐项检查新增、仍有效、已撤销的要求。分别报单步成功与整链成功。 |
| [VectorGym](https://arxiv.org/html/2603.29852v2#S3) | 300 个测试样本，另有 100 个验证样本。草图转 SVG、按指令改 SVG、文生 SVG、读 SVG 写描述。 | 按任务选 VLM、DINO、CLIP、像素和文本指标，归一化后等权平均。[数据](https://huggingface.co/datasets/ServiceNow/VectorGym)需作者平台授权。 |

## 2　新拉取的 14 个项目怎么选

「免训练」指无需更新基础模型参数即可运行该路线。使用者仍可能需要模型推理、商业接口、GPU 或额外软件。标为「组件」时只验证了表中所写环节。项目名链接到本地目录，论文和代码可在线核对。

### 通用构图、局部编辑和三维

| 优先顺序 | 论文、任务和评测 | 无需训练时能做到哪一步 |
|---|---|---|
| 1 · [Code as Pixels](agents/code_as_pixels/) | [论文](https://arxiv.org/html/2612.17346v1) · [代码](https://github.com/Hongyang-Du/code_as_pixels)。去噪中途查看预览，由视觉模型写 Python 修图，继续用冻结的扩散模型采样。生成用 GenEval、GenEval 2、DPG、GenAI、CVTG-2K、OneIG、WISE。单轮编辑用 GEditBench v2、RISEBench++、ImgEdit、GEdit-Bench v1。多轮用 LME、MSE、EdiVal，考察连续成功率与主体、背景 DINO。 | **完整推理免训练**。实测离线 Studio 和模拟测试。真实采样还需 VLM 和 GPU，作者估算 LongCat 或 FLUX.1-dev 约 32 GB，Qwen-Image 约 48 GB 起。遵循[项目特定许可](agents/code_as_pixels/LICENSE)。该项目和原清单中的 Code-As-Policy 是两篇论文。 |
| 2 · [CEVR](agents/CEVR/) | [论文](https://arxiv.org/abs/2612.27210) · [代码](https://github.com/Jiacheng8/CEVR)。同一照片描述，分别交给 Canvas、原生 Blender、带物理材质及审查的 Blender 和 Canvas，最多 6 轮。scene10 中 10 类各取 10 条，对照 12,790 张真图的分布，报 CMMD、KID、KD-DINOv2 等。 | **完整方法免训练**。Agent 只看描述和自己的渲染。已有[200 条描述](agents/CEVR/data/scene10/captions.jsonl)，实测两轮 Canvas 与 mock。三维后端还需 Blender 4.5、bwrap。真实绘制需模型，分布评分另需 ImageNet 参考图。 |
| 3 · [3DCodeVerse](agents/3dcodeverse/harness/) | [论文](https://arxiv.org/abs/2610.22341) · [代码](https://github.com/gaoypeng/3dcodeverse)。宿主 Agent 写 Three.js、Blender 等，可测几何、支撑、视角和运行结果。论文另含训练数据及微调实验，报告执行率、几何 F-score 等。 | **只用 harness 免训练**。本地只取 harness 与根文件，手写场景已跑官方 Node 组件，不需 GPU、外部接口或完整 Python 插件。适合在 MAGPIE 前检查投影与接触，无法单凭几何判断身份。 |
| 4 · [Render Attribution](agents/render-attribution/) | [Who Drew That Pixel?](https://arxiv.org/html/2612.00307v1) · [代码](https://github.com/render-attribution/render-attribution)。从目标图、当前代码与渲染误差找出负责的图元和代码，支持 SVG 修改。论文训练部分比较 VFIG-Bench、VFIG-OOD、SVG-Bench Emoji、DaTikZ-v3、Design2Code。 | **归因工具免训练，RA-GRPO 涉及训练**。本机用 CPU 和小型感知评估网络完成一次真值图驱动的程序修复。可接入 VIGA 式查看、修改、重渲染循环。 |
| 5 · [SketchDirector](agents/SketchDirector/) | [论文](https://arxiv.org/html/2610.41260v1) · [代码](https://github.com/GVCLab/SketchDirector)。拆分对象 SVG 后逐步排布和纠错。在 [MCSketch8K](https://huggingface.co/datasets/yiki77/MCSketch8K) 抽取场景，用四个 VLM 评价语义、构图、完整性、美感、尺度。 | **布局阶段免训练**。实测官方合成器。真实规划要模型，用 `--skip_refinement` 可省掉扩散引导的曲线优化。建议在干净配置中显式指定自己的服务。 |
| 6 · [Editable-Design](agents/Editable-Design/) | [论文](https://arxiv.org/abs/2609.04034) · [代码](https://github.com/yejy53/Editable-Design)。把图像、文字、HTML/CSS 图层组织成可继续编辑的海报和设计文件，论文以案例为主。 | 取了 `skills/` 和根文件。可用宿主编码 Agent 免训练做排版，图像素材需要另配。未安装这些 Skills，未调用模型。 |
| 7 · [Hint2Gen](agents/Hint2Gen/) | [项目页](https://yuanpengtu.github.io/hint2gen/) · [代码](https://github.com/yuanpengtu/Hint2Gen)。图像推理题 → 代码提示图 → 生成结果。[Reason2Gen](https://huggingface.co/datasets/Tuyuanpeng/Reason2Gen) 含 22 类、7 个推理维度，用任务准确率。 | 实测 SVG 解析及遮罩。提示工具可独立用，论文的适配生成器有训练环节。 |

### 科学图与可编辑版面

| 项目 | 输入、评测和用途 | 免训练条件与现状 |
|---|---|---|
| [Agent2Figure](agents/Agent2Figure/) | [论文](https://arxiv.org/html/2612.02439v1) · [代码](https://github.com/Enderfga/Agent2Figure)。论文证据 → 不带坐标的 FigureSpec → SVG。PaperBananaBench 292 个方法图任务，另算重叠、对齐和交叉。 | 给定规格即可本地编译和审计。已跑作者规格。自动提取、规划需模型或宿主 Agent。 |
| [FigArchitect](agents/FigArchitect/) | [论文](https://arxiv.org/html/2612.16979v1) · [代码](https://github.com/SGYSY/FigArchitect)。生成原生 SVG 和局部资源，检查后修订。CraftBench 仅用 59 条文字学术图题，另有 FigureBench 300 题。 | 实测零调用示例。完整流程免训练，`native_build_only` 可省去生图接口，仍需模型做规划、检查。 |
| [VISTA](agents/Vista/) | [论文](https://aclanthology.org/2026.emnlp-main.2403/) · [代码](https://github.com/nice-grp/Vista)。文字 → 结构 → 确定性布局与走线 → draw.io → 视觉反馈。自建 150 个提示，考察结构和可读性。 | 实测布局、走线和 XML 语义校验。完整流程免训练，自动抽取与检查需要语言和视觉模型，以及 PNG 导出环境。 |
| [NaturePanelForge](agents/NaturePanelForge/) | [SciFigure2Code](https://arxiv.org/html/2609.08155v1) · [代码](https://github.com/littlepeachs/NaturePanelForge)。论文图 → 可编辑 Python 图表代码，SciFigureBench 337 张、31 个图表子类。 | 可用编码 Agent 免训练反推。已回放气泡图程序和测试真实样本装载。没有从图还原原始作者实验数据。 |
| [FigTree](agents/FigTree/) | [论文](https://arxiv.org/abs/2609.01006) · [代码](https://github.com/yepengliu/FigTree)。从方法文字或 PDF 递归生成子图和连接，合成 SVG，评测使用 PaperBananaBench。 | 已取源码。作者入口依赖已登录的 Claude CLI，Gemini 图标可选。 |
| [Crafter](agents/Crafter/) | [论文](https://arxiv.org/html/2605.30611v1) · [代码](https://github.com/HaozheZhao/Crafter)。[CraftBench](https://huggingface.co/datasets/BleachNick/CraftBench) 全部 279 条，分纯文字、遮罩补全、关键元素组合、草图条件生成。 | 已取源码。免训练生成需模型服务。CraftEditor 矢量化另需 CUDA 上的 SAM 3 服务。 |
| [PaperBanana](agents/PaperBanana/) | [论文](https://arxiv.org/abs/2601.23265) · [作者维护仓库](https://github.com/dwzhu-pku/PaperBanana)。检索范例、规划风格、生成、自检。适合作为[方法图](https://huggingface.co/datasets/dwzhu/PaperBananaBench)的直接生图对照。 | 已取源码。需检索库和推理接口。该版本方法图主要依赖生图模型，统计图代码仍列在待办中。 |

## 3　本机实测，哪些结论可以直接相信

在 CPU 上试了上述 14 个项目中的 **10 个**。本轮没有调用付费接口、提交 GPU 任务或训练模型。手写的 JS、SVG、Three.js 和布局 JSON 固定了规划步骤。以下数值是本地样例的检查结果，不能替代开放提示下的模型成绩。

| 跑通的路径 | 可检查的结果 | 验证范围 |
|---|---|---|
| CEVR 两轮 Canvas | [第 1 轮](results/agents/cevr/turn1.png) · [第 2 轮](results/agents/cevr/turn2.png) · [JS](results/agents/cevr/program.js) · [数值](results/agents/cevr/verification.json) | 在 GenEval 2 第 24 题上，第一轮画上方蓝车，第二轮复用画布状态添加下方蓝车。上半幅变化 0 像素。蓝色像素按固定色差阈值统计，未运行官方 VQA。另用作者 [dry-run](results/agents/cevr-dry.log) 验证 100 条描述 × 3 种后端的计划，未运行这 300 个绘制任务。 |
| SketchDirector 与 Hint2Gen | [合成 SVG](results/agents/sketch/scene.svg) · [PNG](results/agents/sketch/scene.png) · [简化提示](results/agents/sketch/hint.svg) · [遮罩](results/agents/sketch/hint-mask.png) · [检查](results/agents/sketch/verification.json) | GenEval++ 第 41 题用独立对象 SVG 和固定坐标生成。合成图与简化遮罩均有左 3、右 1 个主要连通域，水平翻转后检测为左 1、右 3。几何检查不能证明物种识别或照片感。 |
| 3DCodeVerse Three.js | [场景代码](results/agents/3dcodeverse/src/scene.js) · [正视](results/agents/3dcodeverse/table_t0.png) · [俯视](results/agents/3dcodeverse/above_t0.png) · [几何验证](results/agents/3dcodeverse/checks.json) | Chromium 软件渲染，关闭自动落地。4 个对象支撑关系都正确，壶在杯左侧，两个视角的水平投影间距为 116 和 120 px。故意将杯子抬高 12 cm，检测器报告悬空 0.12 m。 |
| Render Attribution 自动修补 | [目标](results/agents/attribution/input.png) · [错位图](results/agents/attribution/render.png) · [作者工具给出的补丁](results/agents/attribution/findings.json) · [修复 SVG](results/agents/attribution/fixed.svg) · [修复图](results/agents/attribution/fixed.png) · [误差](results/agents/attribution/verification.json) | `who_draws(256,319)` 定位第 10 行，`fit` 拟合向上 48 px，脚本应用 `findings` 验证的几何补丁。整图归一化 RGB 平均绝对误差由 0.016941 降至 0.0000523。编辑范围外修改像素为 0，残差在其他图元边缘。该实验有目标图作为监督。 |
| Code as Pixels Studio | [T2I](results/agents/code-as-pixels/t2i.html) · [编辑](results/agents/code-as-pixels/ti2i.html) · [浏览器验证](results/agents/code-as-pixels/browser.json) | 官方合成示意数据，每页 4 个分支，离线浏览器分别加载 11、10 个缩略节点。未产生真实去噪轨迹。 |
| Agent2Figure | [官方规格](agents/Agent2Figure/examples/video-world-model.spec.json) · [成图](results/agents/agent2figure/figure.png) · [可编辑 SVG](results/agents/agent2figure/figure.svg) · [审计](results/agents/agent2figure/audit.json) | 9 个叶节点、6 条边，严格审计通过，节点重叠、悬空端点、连接线交叉均为 0。 |
| VISTA | [原题](agents/Vista/prompts/example_prompt_fsm.md) · [draw.io](results/agents/vista/fsm.drawio) · [验证](results/agents/vista/verification.json) | 按原题写结构和布局 JSON，由官方流程生成图。按原题独立校验 33 个状态、34 条带标签有向边，含 3 个自环，框重叠 0 对。未检查实际 PNG 中的自环形状与走线交叉。 |
| FigArchitect 与 NaturePanelForge | [FigArchitect](results/agents/figarchitect/final.svg) · [零模型调用日志](results/agents/figarchitect-smoke.log) · [气泡图](results/agents/nature/reproduce_panel.png) · [矢量 PDF](results/agents/nature/reproduce_panel.pdf) | 前者用作者固定场景，后者回放作者现成 Python。均验证了输出可用。 |

**上游测试**　[Agent2Figure](results/agents/agent2figure-vitest.log) 1,196 通过、89 跳过。[CEVR](results/agents/cevr-tests.log) 54 通过、7 个 Blender 用例跳过。[FigArchitect](results/agents/figarchitect-tests.log) 49、[NaturePanelForge](results/agents/nature-tests.log) 28、[Code as Pixels](results/agents/code-as-pixels-tests.log) 17、[VISTA 核心](results/agents/vista-tests.log) 7、[Render Attribution 冒烟测试](results/agents/render-attribution.log) 5 项通过。计数只说明各自选定测试范围内的软件可运行。NaturePanelForge 用[固定版本数据](https://huggingface.co/datasets/littlepeachs/SciPanelForge/tree/41db30b58a56d5a24e3abf178e773b16233b0c80)的 3 个真实样本在临时副本里恢复上游路径，未改作者测试。

## 4　直接运行

当前机器在项目根目录任选一条。默认只跑固定程序。浏览器和部分上游测试要允许本机回环连接。

```bash
bash reproduction/run_agents.sh
bash reproduction/run_3d.sh
bash reproduction/run_agents.sh --browser --tests
bash reproduction/run_agents.sh --vitest
```

只试某个组件更快。下方命令支持任意组合，顺序不影响结果。

```bash
cd reproduction
.runtime/agents/bin/python agents_demo.py cevr sketch
.runtime/agents/bin/python agents_demo.py attribution
.runtime/agents/bin/python agents_demo.py code-as-pixels
.runtime/agents/bin/python vista_demo.py
```

[复跑入口](run_agents.sh) · [组件适配](agents_demo.py) · [三维入口](run_3d.sh) · [测试数据适配](panel_tests.py)。部分演示读取首次复现实验的试题和 GenClaw 文件。保留 [VISTA 布局](results/agents/vista/grid_plan.json)、[VISTA 结构](results/agents/vista/structure.json)和 [3DCodeVerse 场景](results/agents/3dcodeverse/)中的源文件，它们也是复跑输入。

**新机器**　需 Python 3.12、uv、Git、Node 22、Cairo 和 Chromium 运行库。先按 [README 第六节](README.md#六怎么恢复和继续运行)恢复仓库、旧浏览器环境和输入，再在 `reproduction/` 执行下列命令。安装脚本会联网，在项目目录创建独立的 CPU 环境，安装 4 组锁定的 npm 依赖，下载小样本与约 761 MiB 的 AlexNet、VGG16 感知评估权重。该环境覆盖示例与测试，训练及真实推理应另按作者说明配环境。

```bash
bash prepare_agents.sh
bash run_agents.sh --browser --tests
```

若已有可用的推理服务，建议从下列最小入口逐一扩展。以下是作者用法，**会产生模型调用**，本轮未执行。分别在对应仓库与其推理环境运行。不要把密钥放进提交文件。

- [GenClaw](repos/GenClaw/README.md) 按模板设置规划器和生图后端，保存草图与最终图。完整 Agent 可自主选工具，要另做强制使用 SVG 的消融组。
- [SketchDirector](agents/SketchDirector/README.md) 用 `python -m sketchdirector --concept_file examples/prompts.txt --skip_refinement` 只跑资产和排布。
- [FigArchitect](agents/FigArchitect/README.md) 用 `figarchitect run --variant native_build_only --input examples/encoder.json --output runs/encoder`，输出目录需尚不存在。
- [Code as Pixels](agents/code_as_pixels/README.md) 在 GPU 上可用 `code-as-pixels t2i --prompt "two blue cars" --backbone longcat --strategy filmstrip --vlm-backend openai --out outputs/car` 试单题，另跑同一骨干的直接采样作为对照。

## 5　推荐的第一组正式实验

1. **先查生成阶段**。用 [28 题](results/genevalpp-28.jsonl)，同一最终模型做直接生成、文字规划、相同文字规划加 SVG 三组，每题各一张共 84 张。保存规划、草图、成图和所有失败。按题比较，确认流程后扩到 280 题。封闭后端和开放权重后端分开报告。
2. **区分规划错误和精修丢失**。草图独立检查数量、方位、颜色绑定，成图再做相同检查和官方评分。记录「草图正确、成图错误」的约束数除以草图正确的约束数，分母为零时留空。纯代码若只达到示意图质量，放在结构诊断栏。用 [GenEval 2 共享题](results/geneval2-60-meta.jsonl) 的原子问答补查出错类型。
3. **再查纠错时机**。对支持干预的同一扩散骨干，比直接采样与 Code as Pixels 中途纠错。逐题配对种子和分辨率，另报总步数、候选数、VLM 调用次数、耗时。比较 GenClaw 与 Code as Pixels 时，若后端不同，优先比较各自相对直接生成的增量。
4. **编辑和多参考分开**。ImgEdit 比较原图加指令、附目标草图、附前后草图，报告编辑成功及背景保持。多参考场景先用 3DCodeVerse 验证遮挡、支撑和投影，再用 DreamOmni2Bench 与 SconeEval 检查身份、位置与交互。若只能向普通生图模型附代理图，将其标为未经适配的条件输入对照。
