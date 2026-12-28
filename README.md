# Code2Image · GenEval++ 代码引导生图评测

[交互看板](https://yummytanmo.github.io/code2image/) · [Code as Pixels 编辑过程](https://yummytanmo.github.io/code2image/?pair=EF&case=s01#process) · [部署记录](https://github.com/Yummytanmo/code2image/actions/workflows/pages.yml) · [实验报告](reproduction/five/paired/README.md) · [逐图盲评](reproduction/five/paired/review_comparison.csv) · [配对统计](reproduction/five/paired/comparison.csv)

在 8 道 GenEval++ 题上，用相同的题目和种子分别测试两个生图后端。看板展示 6 种输入条件、48 个输出位，可切换对照组，查看程序草图、编辑轨迹、生成原图和逐题评分。

| 方法与生图后端 | 数量命中 | 位置命中 | 结构合格 | 结构与照片感均合格 |
| --- | --- | --- | --- | --- |
| GenClaw · FLUX.2-klein-4B | 5/8 → 8/8 | 4/4 → 4/4 | 5/8 → 8/8 | 1/8 → 6/8 |
| Code as Pixels · LongCat-Image | 6/8 → 8/8 | 1/4 → 3/4 | 4/8 → 7/8 | 3/8 → 5/8 |

每行左侧为原题直出，右侧为对应流程。GenClaw 同时加入 SVG 与精修提示词。固定精修词后再加 SVG，数量从 7/8 变为 8/8。Code as Pixels 对 4 题执行编辑，另外 4 题直接接受初稿，去噪网络总调用次数从 400 增至 513。

本次只选 4 道纯计数和 4 道数量加位置题，每题一个种子。使用替代模型配置与两份独立的 AI 助手盲评，未使用官方评分器。位置按目标中心所在半区判定。样本量不足以推断全量成绩或给两个方法排名。详见[实验协议](reproduction/five/paired/METHOD.md)和[评分规则](reproduction/five/paired/eval_notes.md)。

## 看板预览

### GenClaw · 6 个花瓶

FLUX 原题直出只有 5 个花瓶。加入 SVG 和精修提示词后得到 6 个。此题只用精修提示词也能得到 6 个，可在看板中切换到 C → D 核对。

[![GenClaw 的花瓶样例与数量、位置、结构、照片感数据](docs/genclaw.png)](https://yummytanmo.github.io/code2image/?pair=AD&case=c03)

### Code as Pixels · 左侧 3 只钟，右侧 1 只猫

代码把 3 只钟移到左半区。修改后位置合格，右上角的矩形色块使照片感判定未通过。

[![Code as Pixels 的钟和猫样例与编辑前后数据](docs/code-as-pixels.png)](https://yummytanmo.github.io/code2image/?pair=EF&case=s01)

### 逐步查看 Code as Pixels 的编辑过程

打开[钟与猫的采样轨迹](https://yummytanmo.github.io/code2image/?pair=EF&case=s01#process)，用右上角的选题菜单切换 8 道题。每个样例展示模型看到的预测图、VLM 判断的中文摘要和英文原文。点击图片可逐帧放大。4 道执行了 Python 的题还可以查看实际代码、编辑前后图片、二值掩码和重新去噪的参数，用滑块对比两轮中相同步数的画面。

| 样例 | 初次采样选中的预测图 | 重新进入去噪的步数 | 编辑后的记录 |
| --- | --- | --- | --- |
| [5 头牛](https://yummytanmo.github.io/code2image/?pair=EF&case=c02#process) | 42 | 31 | 覆盖左边缘的小块草地，两次盲评计数都为 5 |
| [6 个花瓶](https://yummytanmo.github.io/code2image/?pair=EF&case=c03#process) | 25 | 18 | 首版代码经修复，左后方新增一个紫色花瓶 |
| [钟与猫](https://yummytanmo.github.io/code2image/?pair=EF&case=s01#process) | 25 | 20 | 三只钟移到左侧，墙面留下色块 |
| [熊与电脑](https://yummytanmo.github.io/code2image/?pair=EF&case=s03#process) | 25 | 18 | 修补熊背后的屏幕，重排右侧两台电脑 |

其余 4 题直接接受初稿，只有首轮记录。VLM 的决定和最终盲评独立展示。例如[箱与甜甜圈](https://yummytanmo.github.io/code2image/?pair=EF&case=s04#process)的相对位置被模型接受，但棕色箱子的中心落在下半区，未通过位置评分。

[![初次采样、模型判断、Python 编辑、掩码与重新去噪](docs/code-as-pixels-process.png)](https://yummytanmo.github.io/code2image/?pair=EF&case=s01#process)

## 构建与查看

从仓库根目录运行。构建只读取已保存的生成结果，无需 GPU、API 凭据或第三方模型仓库。

```bash
python3 -m venv .venv
.venv/bin/python -m pip install Pillow==11.3.0
.venv/bin/python scripts/build_dashboard.py
.venv/bin/python -m http.server --bind 127.0.0.1 --directory _site 8080
```

浏览器访问 [localhost:8080](http://127.0.0.1:8080/)，或直接打开 `_site/index.html`。构建会校验 48 个输出位的 RGB 哈希，从逐题记录重算各组统计，并核对 55 张采样快照对应的时间步、12 轮判断、4 张掩码的覆盖率和实际执行的 Python。PNG 原图可下载，预览使用 WebP，生成的代码只作为文本展示。

可选的浏览器回归测试使用 Playwright 和 Chromium。

```bash
.venv/bin/python -m pip install playwright
.venv/bin/python -m playwright install chromium
.venv/bin/python scripts/test_dashboard.py
```

## GitHub Pages

首次使用时在 [Pages 设置](https://github.com/Yummytanmo/code2image/settings/pages) 的 **Build and deployment → Source** 选择 **GitHub Actions**。[发布工作流](.github/workflows/pages.yml) 在推送到 `main` 时自动运行，也可在 Actions 中手动运行。只有 `_site/` 作为 Pages 制品发布。

## 复现实验和上游项目

- [复核和复跑](reproduction/five/paired/RERUN.md) · [A800 试验记录](reproduction/five/a800/README.md) · [代码与生图模型调研](reproduction/CODE_PLUS_IMAGE.md) · [评测集调研](reproduction/BENCHMARKS.md)
- 上游项目包括 [GenClaw](https://github.com/yejy53/GenClaw)、[Code as Pixels](https://github.com/Hongyang-Du/code_as_pixels) 和提供 GenEval++ 题库的 [Echo-4o](https://github.com/yejy53/Echo-4o)。各项目的[许可文件](third_party_licenses/)随仓库保留。
- 完整上游检出、虚拟环境、权重、凭据、集群作业文件和日志保留在本机。历史笔记中的部分相对路径需要按[上游清单](reproduction/sources.tsv)还原相应环境。盲评的重复 PNG 可从原图与映射表复核。
