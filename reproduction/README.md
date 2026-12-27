# 代码辅助图像生成与编辑复现笔记

**GenEval++ 小样本对照**　[GenClaw 与 Code as Pixels 实测结论](five/paired/README.md) · [切换 8 道题和 6 种比较](five/paired/compare.html) · [配对结果 CSV](five/paired/comparison.csv)

**五个项目实跑**　[原版模型、API 与复跑命令](five/README.md) · [A800-8 单卡实测与成图对照](five/a800/README.md) · [显存和耗时 CSV](five/a800/peaks.csv)。覆盖 GenClaw、Code as Pixels、MUSES、AutoRef 和 AutoIllustrate。

**当前方向**　[Code + 生图模型的 Agent 专项调研](CODE_PLUS_IMAGE.md)只推荐生图模型参与成图的流程。新增[作者仓库](hybrid/)、[两个真实生图样例](results/hybrid/)和[离线验证入口](run_hybrid.sh)。下文保留早期纯渲染对照。

**第二轮调研**　[各论文用什么 Bench、任务形式和免训练复现结果](BENCHMARKS.md)汇总了首轮 15 篇论文和新增的 [14 个仓库](agents/)。已有环境可从项目根目录运行 `bash reproduction/run_agents.sh`，加 `--browser` 可复跑三维茶具场景和交互演示。

2026-12-27 首轮核对，按论文去重共 **15 篇**。建议先做 **GenClaw 的构图对照实验**，接着做 **CAP 的前后草图编辑实验**。CodeImageGen 提供可直接运行的纯代码基线。若重点转向三维可编辑性，优先使用 VIGA 的迭代框架。

| 想回答的问题 | 最小实验 | 现在能用的材料 | 还需要什么 |
|---|---|---|---|
| 显式构图能提高照片里物体数量、颜色绑定和位置的准确性吗？ | 同一生图后端，比较直接生成、文字规划、SVG 引导 | [GenClaw](repos/GenClaw/README.md)、[GenEval++ 28 题](results/genevalpp-28.jsonl) | 规划和生图接口，独立评分 |
| 精修阶段改坏了哪些结构？ | 对同一份程序，保存渲染图和精修图，逐项对照 | [CodeImageGen](repos/codeimagegen/README.md)、[GenEval 2 共享 60 题](results/geneval2-60.jsonl) | 写代码的模型、图生图后端和结构裁判 |
| 编辑时怎样保住未改动的部分？ | 原图固定，比较无草图、目标草图、前后草图 | [前后草图样例](results/pair.png)、[ImgEdit](eval/ImgEdit/Benchmark/Basic/) | 编辑原图、掩码、支持多图输入的编辑模型 |
| 三维重建得更像时，场景程序是否更容易编辑？ | 第 1、2、4 轮冻结程序，执行相同的未见编辑 | [VIGA](repos/VIGA/README.md) 及递归依赖 | Blender、CUDA、视觉模型接口、目标照片 |

## 一、本机实际通过了什么

在项目根目录执行下列命令。普通运行会重建清单、回放样例并核验结果。加 `--tests` 会再跑上游浏览器测试。当前目录已备好所需环境。

```bash
bash reproduction/run.sh --tests
```

- **CVI** 回放[作者归档的程序](repos/cvi-base-harness/examples/generation_030.py)，共 3,179 笔。1024 × 1024 的 [RGB 输出](results/cvi/prediction.png)通过作者的像素哈希校验。[笔画序列](results/cvi/strokes.json)也已保存。
- **CodeImageGen** 的 [30 项渲染测试](results/codeimagegen-tests.txt)全部通过，包含画布尺寸、透明度、异常和超时。另用上游加载器校验 1,500 条评测输入，并逐条核对其中 800 条 GenEval 2 的原始问题、答案、标签与原子数。
- **VS-Code Bench** 已按作者指定的[数据版本](https://huggingface.co/datasets/galaxyKr/VS-Code-Bench/tree/369956743783793bec0ba8afdc31c9228c03ed83)核验 1,373 题，并用作者发布的分项成绩[重算宏平均](results/vs-code-bench.txt)。未重新生成模型预测。
- **跨渲染器检查** 用同一份 CVI 多边形坐标，分别调用了三个项目的真实渲染入口。转换程序和以下指标由本项目的 [smoke.py](smoke.py) 提供。只验证渲染与几何，结论不涉及模型推理能力。

| 本地入口 | 输入和输出 | 三角形 / 方块 | 前景 IoU | 框中心单轴最大偏差 |
|---|---|---:|---:|---:|
| [CodeImageGen · Puppeteer](repos/codeimagegen/renderer/render_one.mjs) | [JS](results/scene.js) → [PNG](results/codeimagegen.png) | 10 / 5 | 0.972232 | 0.5 px |
| [GenClaw · Playwright](repos/GenClaw/src/cc_genclaw/tools/_code_scene_draft/render.py) | [SVG](results/genclaw.svg) → [PNG](results/genclaw.png) | 10 / 5 | 0.972232 | 0.5 px |
| [CoCo · Matplotlib](repos/CoCo/sandbox.py) | [绘图代码](results/scene_mpl.py) → [PNG](results/exec_coco/preview.png) | 10 / 5 | 0.972053 | 0.5 px |

[测量结果](results/geometry.json)以 CVI 原图按 2 × 2 像素取均值降至 512 × 512 为参考。黑底上 RGB 最大通道大于 100 的像素算前景，用连通区域和填充率判定本例中的形状。这是单个固定样例，阈值不适用于自然照片。

**编辑样例**用同一 SVG 渲染函数先后生成两张草图，中央方块下移 48 像素，原位置和新位置以外的像素变化数为 0。两图分别渲染后拼接，避免浏览器在平移矢量图元时改变边缘抗锯齿。此处只做了 CAP 的条件图构造，尚未执行照片编辑。

![左为编辑前，右为编辑后，中央绿色方块下移 48 像素](results/pair.png)

## 二、9 篇方法论文怎么选

优先级综合考虑研究问题、作者放出的实现和实验成本。下文“未核实”表示本次核对作者仓库、论文与项目页时未找到可确认的对应资源，不能据此断定从未发布。

| 优先级 | 论文与来源 | 已取得的内容和复现边界 |
|---|---|---|
| 先做 | [GenClaw](https://arxiv.org/html/2605.30248v2) · [作者仓库](https://github.com/yejy53/GenClaw) | 有可运行的 Agent、SVG、文字排版、文生图和图生图工具。已测草图渲染。[默认工具](repos/GenClaw/src/cc_genclaw/tools/__init__.py)中未见完整 SAM 3 分层、遮挡补全和层序编辑流程。论文用 Claude Opus 4.6 和 Gemini 3.1 Flash Image，[配置模板](repos/GenClaw/config.example.yaml)的规划器是 GPT-5.5，复现时要记下模型版本。 |
| 先做 | [Code-based Image Generation](https://arxiv.org/abs/2612.02434) · [作者仓库](https://github.com/codeimagegen/codeimagegen) | 有生成、浏览器渲染、SFT、GRPO 和评测。先跑纯 JS，再比较同一渲染结果精修前后。[9B](https://huggingface.co/CodeImageGen/Pictor-9B)约 18.4 GB，[27B](https://huggingface.co/CodeImageGen/Pictor-27B)约 54.7 GB。作者给 27B 单卡推理的配置为 80 GB 显存。完整训练需多卡和大量裁判调用，建议先用现成权重。 |
| 先做小实验 | [Code-As-Policy / CAP](https://arxiv.org/html/2612.06940v1) | 未核实作者实现。前后状态共用一个渲染函数，拼图作为附加条件，原图独立输入。可先研究局部位置变化，再扩展到文字、2D、3D 路由。当前[样例](results/pair.png)是自建验证。 |
| 三维优先 | [VIGA](https://arxiv.org/abs/2601.11109) · [作者仓库](https://github.com/Fugtemypt123/VIGA) | 代码和 4 个直接、9 个嵌套子模块已按固定版本检出。单视图任务可从[静态场景入口](repos/VIGA/runners/static_scene.py)开始。未部署 Blender、SAM 或模型接口。可用性取决于实际启用的工具。 |
| 第二批 | [CoCo](https://arxiv.org/html/2603.08652v2) · [作者仓库](https://github.com/micky-li-hd/CoCo) | 仓库只有绘图执行器、说明和插图。[权重](https://huggingface.co/mickyhimself/CoCo/tree/main)约 29.2 GB，[CoCo-10K](https://huggingface.co/datasets/mickyhimself/CoCo-10K/tree/main)约 2.75 GB，41 个分片。已核对公开清单。复现统一模型还要补 BAGEL 加载、交错推理与训练流程。 |
| 第二批 | [Look Before You Code / VisCode](https://arxiv.org/html/2612.32791v1) | 未核实作者实现。先固定最终生图后端，对照纯文本生成 SVG 和参考初图后生成 SVG，检查接触、支撑与相对尺度。完整方法还要在扩散模型内部注入注意力 query，仅用普通图生图无法验证这一步。 |
| 第二批 | [CAGE](https://arxiv.org/html/2604.09691v1) | 未核实作者代码和 EduDiagram-2K 下载。可在教育图上比较代码渲染、边缘条件精修、文字重绘三步，检查标签逐字正确率和连线端点。适合图表与科学图方向。 |
| 暂缓完整训练 | [MAGPIE](https://arxiv.org/html/2611.32462v1) | 未核实作者代码、MAGPIE-Instruct-3K 或适配器。建议先验证 Blender 代理图投影、遮挡、接触与身份对应。多参考任务可用 [DreamOmni2Bench](https://huggingface.co/datasets/xiabs/DreamOmni2Bench)，[DreamOmni2 仓库](https://github.com/JIA-Lab-research/DreamOmni2)提供模型推理，未核实独立评分程序。 |
| 暂缓完整训练 | [Controlling Your Image via Simplified Vector Graphics / Vec2Pix](https://arxiv.org/html/2602.14443v1) | [项目页](https://guolanqing.github.io/Vec2Pix/)标注代码待发布。论文使用约 500 万训练三元组和 4 张 A100 80 GB。先把简化 SVG 作为条件输入的对照组，不能据此报告 Vec2Pix 模型成绩。 |

**为什么暂缓 MAGPIE**　[论文表 3](https://arxiv.org/html/2611.32462v1#S4.T3)显示，在 DreamOmni2Bench 上给 Qwen-Image-Edit-2511 只加代理图，整体成绩从 42.01 降到 29.47，完成代理条件训练后为 64.26。FLUX.2-klein-base-9B 对应为 38.87、46.08 和 67.08。这些都是论文数据。两种骨干对未经适配的代理图反应相反，值得把“几何构造”和“模型能否利用几何”分开验证。

## 三、6 篇评测论文与可用实现

| 论文 | 可用性与建议 |
|---|---|
| [VS-Code Bench](https://arxiv.org/abs/2612.34255) | [官方代码](https://github.com/Zed-deZ/VS-Code-Bench)和[中文说明](repos/VS-Code-Bench/README.zh-CN.md)已拉取。275 道图像生成、248 道图像编辑。可先用纯文本生成题，编辑原图另取。公开表格的重算不需要模型。 |
| [Code-Native Visual Intelligence](https://arxiv.org/abs/2612.14575) | [官方仓库](https://github.com/River-Zhang/cvi-base-harness)已拉取。适合验证程序能否精确画出对象，用[本地回放](repos/cvi-base-harness/replay_example.py)起步。全量 [CVI-Bench](https://huggingface.co/datasets/RiverZ/CVI-Bench) 还需补齐部分上游数据并接入模型。 |
| [VectorGym](https://arxiv.org/abs/2603.29852) | [项目页](https://haorandai.com/vectorgym/)提供 [SVG 数据集](https://huggingface.co/datasets/ServiceNow/VectorGym)。下载前需登录并同意共享账号信息，未代为接受。适合测 SVG 修改是否保留既有结构。未核实独立评测代码。 |
| [GenByCode](https://arxiv.org/abs/2612.18142) | [官方仓库](https://github.com/goupup-ai/GenByCode)已拉取，指定提交仅有[标题 README](repos/GenByCode/README.md)。保留作跟踪，不计入有实现的项目。 |
| [How Far Can Coding Agents Go in Visual Generation?](https://arxiv.org/abs/2610.19025) | [项目页](https://banyuanhao.github.io/How-Far-Can-Coding-Agents-Go-in-Visual-Generation/)有图例，[论文](https://arxiv.org/pdf/2610.19025#page=4)提及 AgentDrawBench，未核实可下载的完整评测包。可借鉴按视觉任务类型拆分结果。 |
| [LedgerSVG](https://arxiv.org/abs/2612.18432) | [论文发布说明](https://arxiv.org/pdf/2612.18432#page=12)描述了后续发布计划。未核实官方评测程序。可借鉴逐轮记录新增、保留、撤销要求的方法，测多轮编辑遗忘。 |

## 四、实验用的评测代码与输入

以下五套工具是额外拉取的配套评测，和上面的六篇评测论文分开计数。`-meta.jsonl` 保留评分信息，生成时只把 `prompt` 交给模型。两套 GenEval 的题目、裁判和分数口径不同。

| 评测 | 本机文件 | 使用要点 |
|---|---|---|
| [GenEval++](https://github.com/yejy53/Echo-4o/blob/master/Eval.md) | [官方 280 题及裁判](eval/Echo-4o/test_scripts/) · [试跑 28 题](results/genevalpp-28.jsonl) · [对应评分清单](results/genevalpp-28-meta.jsonl) | 已校验 TXT 与 JSONL 顺序。按 7 个标签各取 4 条，抽样种子 42。试跑时使用配套的 28 行评分清单，图片按 `image` 字段从 `1.jpg` 到 `28.jpg`，`original_id` 对应原始行号。完整报告须另跑 280 题。 |
| [GenEval 2](https://github.com/facebookresearch/GenEval2) | [官方 800 题及 Soft-TIFA](repos/codeimagegen/third_party/GenEval2/) · [共享 60 题](results/geneval2-60.jsonl) · [评分与对应 ID](results/geneval2-60-meta.jsonl) | 按提示全文做一对一匹配，保留 CodeImageGen 原始 case_id、seed 和 VS-Code Bench UID。60 题均有计数，51 题含属性、38 题含位置、9 题含动作，标签可重叠。未下载裁判权重。 |
| [LongText-Bench](https://github.com/X-Omni-Team/X-Omni) | [中文、英文各 160 题及 OCR 代码](eval/X-Omni/textbench/) | 已验 ID 和文本字段。作者每题采样 4 次，图片名 `{prompt_id}_{repeat_id}.png`。`eval.sh` 默认 8 进程，合并文件叫 `results.jsonl`，最后一行却读取 `results.json`。应在副本中把末行改为 `python3 summary_scores.py "$OUTPUT_DIR/results.jsonl" --mode "$MODE"`，并为两种语言分设输出目录。 |
| [ImgEdit Basic](https://github.com/PKU-YuanGroup/ImgEdit/tree/main/Benchmark/Basic) | [737 条任务、9 类模板、评分脚本](eval/ImgEdit/Benchmark/Basic/) | 已核对编辑类别和模板。另需[原图](https://huggingface.co/datasets/sysuyy/ImgEdit/blob/main/Benchmark.tar)及 GPT-4o 裁判。按 `{key}.png` 命名结果。`basic_bench.py` 接收 `--edit_json`，在副本里从环境变量读取密钥并配置端点。非编辑区域可另用 [CoCoEdit 掩码和评分包](https://huggingface.co/datasets/wyh6666/GEditBench_ImgEditBench_with_mask)。 |
| [StructT2IBench](https://github.com/zhuole1025/Structured-Visuals) | [GPT 评分](eval/Structured-Visuals/gpt_scoring.py) · [Qwen 评分](eval/Structured-Visuals/qwen_scoring.py) | [数据集](https://huggingface.co/datasets/hshjerry0315/StructT2IBench)另取。作者列出 1,714 条样例、37,941 个问答。用 `caption` 生成候选图，添加 `output_image_<模型名>` 图像列后再评分。 |

## 五、建议的第一轮对照

**生成实验**　先在 28 题上排查流程，再用 280 题做 GenClaw 同口径对比。每题每组采样一次，三组试跑共 84 张最终图，另计规划、草图检查、重试和评分调用。60 题的 GenEval 2 用于独立的分项诊断，不能与前者合成总分。

| 组别 | 同一题的模型输入 | 要验证的假设 |
|---|---|---|
| A 直接生成 | 原提示 | 基线表现 |
| B 文字规划 | 原提示和结构化文字计划 | 额外推理本身的贡献 |
| C SVG 引导 | 与 B 完全相同的文本，再加入由该计划渲染的 SVG 草图 | 相同规划下，额外视觉条件的贡献 |

固定最终模型版本、画幅、输出分辨率、重试上限和样本数。能设种子时逐题配对，不能设时记录请求 ID 和重复次数。使用 GenClaw 的[草图函数](repos/GenClaw/src/cc_genclaw/tools/_code_scene_draft/core.py)与[生图函数](repos/GenClaw/src/cc_genclaw/tools/_image_gen/core.py)可显式控制输入。完整 Agent 会自主选工具，单独作为第四组更容易解释。若 C 额外使用了视觉自检，须单列这项消融和调用成本。

**怎么定位错误**　分别为草图与成图标记每个数量、颜色、方位要求是否满足，记录「草图正确 → 成图错误」的比例，分母为草图正确的约束数。按题配对比较 A、B、C 的最终合格率，单独报告照片感、缺图率和生成成本。[GenEval++ 裁判](eval/Echo-4o/test_scripts/Eval-gpt-4.1-geneval++.py)要求自然照片并把缺图判零，因此只给最终成图打官方分。草图按几何或独立人工清单核验，避免混入照片感因素。

**编辑实验**　将原图和相同的文字编辑指令提供给所有组，分别不给草图、附目标草图、附左右拼接的前后草图。三组保持相同的背景保护提示。记录目标区域编辑成功率、未编辑区域 PSNR / SSIM 和草图风格泄漏。另加“只有目标草图也成功”的样例分析，检查新增条件是否真的降低误改。

**三维实验**　选取含多个主体和接触面的场景，逐轮归档代码、相机、渲染图。对每个快照做相同的单物体平移、颜色替换、尺寸修改，分别报告原视角相似度、编辑成功率、未指定对象变化和悬空或穿插次数。这样能检验重建质量和可编辑性是否同步提高。

## 六、怎么恢复和继续运行

- [版本清单](sources.tsv)每行依次为路径、来源、完整提交号和可选的稀疏目录。`repos/` 内有 6 个含实现的论文仓库和 1 个占位仓库。`eval/` 有 4 个配套评测仓库，Echo-4o 与 ImgEdit 只检出评测所需目录和上层文件。第 5 个配套仓库 GenEval 2 由 [CodeImageGen 的脚本](repos/codeimagegen/bench/fetch.sh)固定到 `a6e82d2` 并核对评分器哈希。VIGA 的 Git 子模块版本由父仓库锁定。
- [fetch.sh](fetch.sh)用于新机器恢复代码和 VS-Code Bench 清单。它会检查已有仓库版本，不会主动切换已有主仓库的提交。[cases.py](cases.py)只用 Python 标准库即可重建两份试跑清单和分数汇总。运行 `python3 reproduction/cases.py` 无需启动浏览器。
- 本机测试环境为 Ubuntu 22.04 x86_64、Python 3.12.15、Node 22.23.3、Playwright 1.57.0 和 Chromium 143.0.7499.4。项目内的 `.runtime/` 放独立虚拟环境和缺少的浏览器动态库。受限沙箱曾阻止 Chromium 进程通信，最终在允许启动浏览器的环境运行成功。离线样例仅运行固定程序。上游含动态代码执行及关闭浏览器沙箱的启动选项，运行外部生成程序时应使用隔离的工作环境。
- 本次没有调用付费模型，没有下载大模型权重、完整训练集和大型媒体包，没有提交 GPU 训练或执行 VIGA 重建。VS-Code Bench 只重算了已发布成绩的宏平均。保留各上游许可，尤其注意 [GenEval 2 的 CC BY-NC 4.0](repos/codeimagegen/third_party/GenEval2/LICENSE) 和 [VS-Code Bench 各数据源条款](repos/VS-Code-Bench/media/THIRD_PARTY.md)。

**新机器准备离线样例**　需要 Git、uv、Node 22 和 Chromium 所需系统库。下面的安装会联网，后续验证只读取本机材料。这里的轻量依赖只覆盖上述离线测试。

```bash
cd reproduction
bash fetch.sh
uv venv --python 3.12 .runtime/venv
uv pip install --python .runtime/venv/bin/python -r requirements-smoke.txt
.runtime/venv/bin/playwright install chromium --only-shell
npm ci --prefix repos/codeimagegen --ignore-scripts --no-audit --no-fund
bash run.sh --tests
```

**整套模型实验入口**　以下均需另配环境和资源，未在本机执行。

1. GenClaw 在 [repos/GenClaw](repos/GenClaw/) 单独建环境后执行 `python -m pip install -e .` 和 `playwright install chromium`。复制配置模板为 `config.yaml`，设置网关、密钥和模型名。用 `chainlit run src/cc_genclaw/ui/chainlit_app.py -w` 启动，或按 [Python 示例](repos/GenClaw/README.md)保存 `trace.jsonl` 和中间稿。
2. CodeImageGen 按[训练与推理指南](repos/codeimagegen/docs/RUNNING.md)准备 CUDA 和 vLLM。先用 `venvs/train/bin/python -m grpo.t2i.eval.generate_one --model CodeImageGen/Pictor-9B --prompt "two metal toys" --seed 132000 --out toys.png` 测试第一道共享题。渲染手头已有程序时，入口为 `node renderer/render_one.mjs program.js out.png`。
3. VIGA 按[环境说明](repos/VIGA/requirements/README.md)分别配置 Agent、Blender 和需要的分割工具，再按[主说明](repos/VIGA/README.md)配置密钥与环境路径。在 `repos/VIGA` 下放入 `data/static_scene/demo/target.png` 后，可用 `python runners/static_scene.py --task demo --model gpt-4o --max-rounds 4 --max-workers 1` 开始单场景实验。配置好默认资产工具所需的 Meshy 接口，或显式去掉该工具。
