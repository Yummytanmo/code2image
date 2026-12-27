# A800-8 单卡复现结果

2026-12-27。在 a800-8 的物理 7 号卡串行运行。设备为 NVIDIA A800 80GB PCIe LC。作业启动时有其他常驻进程，连续检测 3 次均为 55,706 MiB 可用、计算负载 0%。其他进程未停止。4 号卡计算繁忙，6 号卡不足 4 GiB，5 号卡作为备选，实际只用了 7 号卡。

**结论**　五个项目的本地试验均产出了图片，单进程最高采样为 36.35 GiB。按这里的分辨率、单样本和串行设置，建议预留 48 GiB 可用显存。各项目覆盖的阶段不同，不能把表格当作原版显存排名。原论文模型、服务和权限要求见[五项目总表](../README.md)。

## 怎样读数

[原始汇总表](peaks.csv)采用 GiB。PyTorch allocated 为活跃张量峰值，reserved 包含缓存。进程显存为 `nvidia-smi --query-compute-apps` 按本次 Python PID 匹配，每次查询完成后等待 0.35 秒，可能漏过瞬时峰值。下面只列自己的进程。40 GiB 是给 PyTorch 分配器设置的上限，CUDA 运行时和外部库占用还需留余量。采样值不是最低硬件门槛。

各段共享进程，执行前回收空闲张量并重设峰值，模型按需复用。第一段包含加载。后面的耗时不能当作冷启动耗时。FLUX 各段为 BF16、4 步、guidance 1，除论文图为 1024×576 外都是 1024×1024。视觉模型为本地 Qwen3-VL-8B-Instruct。所有 A800 路径都没有调用商业模型服务，也没有训练。下表含替换模型与局部流程的结果。

| 测量段 | PyTorch 分配峰值 | 保留峰值 | 进程峰值 | 段耗时 |
|---|---:|---:|---:|---:|
| [FLUX.2-klein-4B 双参考直接生成](five/autoref/direct/metrics.json) | 17.33 | 18.64 | **19.13** | 39.39 秒 |
| [AutoRef 三候选，含本地 VLM](five/autoref/gpu/metrics.json) | 33.66 | 35.24 | **35.74** | 118.74 秒 |
| [GenClaw 固定工具路线，含本地 VLM](five/genclaw/gpu/metrics.json) | 33.66 | 35.85 | **36.35** | 27.26 秒 |
| [AutoIllustrate 第 5 阶段，换用 FLUX](five/autoillustrate/gpu/metrics.json) | 16.45 | 17.54 | **18.04** | 2.45 秒 |
| [MUSES 的 RGB 渲染图交给 FLUX](five/muses/gpu/metrics.json) | 17.33 | 18.49 | **18.99** | 3.60 秒 |
| [Code as Pixels，LongCat 固定编辑](five/code_as_pixels/scripted/metrics.json) | 29.74 | 32.12 | **32.61** | 81.66 秒 |
| [Code as Pixels，LongCat 换入换出 + 本地 VLM 验收](five/code_as_pixels/gpu/metrics.json) | 29.07 | 29.25 | **29.75** | 79.66 秒 |
| [Code as Pixels，LongCat 换入换出 + 本地 VLM 两轮代码编辑](five/code_as_pixels/followup/metrics.json) | 30.59 | 32.90 | **33.40** | 177.56 秒 |

## Code as Pixels 的中间帧编辑与视觉判断

采用作者的 `run_t2i_single`、filmstrip 策略、LongCat-Image、BF16、1024×1024、50 步、seed 42。每次先看第 15、25、34、42 步的预览和最终图。固定编辑组让 LongCat 常驻显存。加载 Qwen3-VL 的组显式启用了上游 low_vram，将 LongCat 文本编码器和去噪模型分时放上显卡。因此两组峰值的差额不能解释为视觉模型单独的资源需求。

| 蓝杯原图 | 第 42 步预览上执行固定代码，回到第 31 步继续生成 |
|---|---|
| ![原图](five/code_as_pixels/scripted/plain.png) | ![固定编辑](five/code_as_pixels/scripted/final.png) |

[固定代码](five/code_as_pixels/scripted/round1_edit_image.py)在预览上画了一个金色圆点。官方沙箱执行成功，掩码回退后的 19 步使去噪网络总调用数由 50 变为 69。最终图保留圆点，仍带有平涂感。此组的两次决策是预设返回值，真实视觉模型调用为零。[分步记录](five/code_as_pixels/scripted/trace.json) · [中间帧对照](five/code_as_pixels/scripted/contact_sheet.png)。

自主判断组要求左侧 4 个红苹果、右侧 2 个蓝杯。[可见结果](five/code_as_pixels/gpu/final.png)只有 3 个清楚可辨的苹果，杯子数量和左右关系正确。[Qwen3-VL 的回答](five/code_as_pixels/gpu/round1_decision.json)断言有 4 个苹果并直接验收。因而该组调用视觉模型一次，执行代码编辑零次，去噪网络调用 50 次。[中间帧](five/code_as_pixels/gpu/contact_sheet.png) · [记录](five/code_as_pixels/gpu/trace.json)。

![苹果与杯子预览](five/code_as_pixels/gpu/film_r1_step50.png)

### 补充实验　让视觉模型自己写代码

固定蓝杯组和补充组使用同一条初始提示与 seed，原图 PNG 的 SHA-256 相同。补充组在生成初稿之后才把[新增要求](five/code_as_pixels/followup/target.json)交给视觉模型，要求杯子正面有一枚居中的金色圆形贴纸，直径约为杯身宽度的三分之一。没有指定编辑坐标和回退步数。这个设置用于验证模型能否写出并执行编辑程序，不能用于报告原论文的单提示文生图准确率。

首次尝试在解析 JSON 时中断。[原始模型回答](first_attempt/followup/vlm.json)的代码字段含有非法反斜杠转义，第二次回复又超长截断。见[失败记录](first_attempt/followup/metrics.json)。重跑时仅在本地适配器的追加试验中，针对解析失败的返回值清理换行符前多余的反斜杠和空格，然后重新执行严格 JSON 解析。保留作者代码审查、沙箱和扩散执行逻辑。

| [第一轮代码](five/code_as_pixels/followup/round1_edit_image.py)，第 34 步编辑并继续 | [第二轮代码](five/code_as_pixels/followup/round2_edit_image.py)，第 42 步编辑，回到第 34 步 |
|---|---|
| ![第一轮](five/code_as_pixels/followup/round1_final.png) | ![最终结果](five/code_as_pixels/followup/final.png) |

两轮 Python 均执行成功，去噪网络共调用 82 次。第一轮把整张图的宽度当作杯身宽度，圆形过大。第二轮误判贴纸缺失，又在杯底加了一枚，最终未满足数量与居中要求。这里有两个可分别评测的问题，第一是代码对目标物体尺寸的估计，第二是复核阶段能否识别已经完成的编辑。[视觉模型原始回答](five/code_as_pixels/followup/vlm.json) · [编辑轨迹](five/code_as_pixels/followup/trace.json) · [成功日志](capretry.log)。

## AutoRef 的空间关系错误发生在哪一步

目标是把[第一张图的橘猫](../../results/hybrid/genevalpp-41.png)放在左边，[第二张图的茶壶](../../results/hybrid/tea.png)放在右边，不出现时钟和杯子。使用官方现成的 AutoRefHarness，保留原程序的候选生成、检查、成对比较和选择逻辑。远端 GPT 替换成了本地视觉模型，完成 10 次视觉推理、3 次生成。查看[调用记录](five/autoref/gpu/trace.json)和[完整视觉回答](five/autoref/gpu/vlm.json)。

| 直接生成，位置正确 | 第 1 张，最终被选中，左右相反 |
|---|---|
| ![直接生成](five/autoref/direct/direct.png) | ![候选1](five/autoref/gpu/final.png) |
| 第 2 张，带入了两个时钟和一只杯子 | 第 3 张，具备要求的相对位置，未被选中 |
| ![候选2](five/autoref/gpu/candidates/round_2.png) | ![候选3](five/autoref/gpu/candidates/round_3.png) |

第 1 次改写漏掉了左右约束。第 2 张因为存在多余物体而被排除。修改后的第 3 条提示恢复左右关系和排除项，成图也满足了这两个要求。最后的两次换序比较却都偏向第 1 张，回答中还把对应位置看反。该例说明评测应将“候选中至少有一张合格”和“最终选中一张合格图”分开统计。一次试验不能用来推断总体准确率。

## GenClaw 的程序画对了，图像模型多画了一个

| [Qwen3-VL 生成的 SVG](five/genclaw/gpu/draft.svg)经 Chromium 渲染 | [FLUX 处理结果](five/genclaw/gpu/final.png) |
|---|---|
| ![气球草稿](five/genclaw/gpu/draft.png) | ![FLUX 气球](five/genclaw/gpu/final.png) |

使用官方 `CodeSceneDraftTool` 和 `I2ITool`，工具顺序固定，写 SVG 采用短提示。视觉检查判定 PASS，[记录](five/genclaw/gpu/local_result.json)证实使用了真实模型生成的 SVG，未回退。草图为 5 红 3 蓝，精修后右上角多出 1 个蓝气球。作为参照，[Codex 生图的另一张](../genclaw/codex/final.png)保留了 5 红 3 蓝。两次草图的间距、输出宽高比和后端不同，不能归因到某个单独变量。

## MUSES 与 AutoIllustrate 的局部替换测试

| [MUSES 手工布局，作者 Blender 代码](../muses/results/frame000.png) | 将 RGB 渲染图作为 FLUX 的条件 |
|---|---|
| ![三维模型](../muses/results/frame000.png) | ![真实模型重绘](five/muses/gpu/final.png) |
| [AutoIllustrate 实际输入 JPEG](five/autoillustrate/gpu/full_figure_enhanced.input.jpg) | 将原版第 5 阶段的后端替换为 FLUX |
| ![论文图输入](five/autoillustrate/gpu/full_figure_enhanced.input.jpg) | ![论文图重绘](five/autoillustrate/gpu/full_figure_enhanced.png) |

MUSES 样例保留了两只猫，原渲染中相向站立的姿势变为朝前坐着。[重绘提示](five/muses/gpu/metrics.json)延续了原题的“两只猫并排”，还指定了坐在地毯上，未要求保留相向的朝向。这张图只能用来检验数量和并排关系。原 SD3 ControlNet 应使用 [Canny](../muses/results/canny.png)，此处的 RGB 重绘无法代表其控制效果或显存。

AutoIllustrate 保留三框两箭头和横排布局，文字有变形。[原始提示](five/autoillustrate/gpu/full_figure_enhanced.prompt.txt)加上模板后为 1,302 个 token，超出 FLUX 默认的 512 上限，后段指令会截断。原版 Codex 增强结果在[这里](../autoillustrate/codex/enhanced.png)。

## 复跑配置

工作目录为 a800-8 的 `/data/$USER/code2image-five-1227`。只复用用户环境中的 CUDA 包与 Qwen3-VL 权重，额外 Python 依赖和两个生图模型放在本次独立目录。PyTorch 2.14.0 + CUDA 13.0、diffusers 0.42.0、transformers 5.22.2。详情见各阶段 metrics.json 中的版本记录。远端的 `models` 与开发机的 `/data/cache/code2image-five` 各保留了约 45.3 GB 文件，均可复用。

从该远端工作目录运行下列命令。脚本检查空余显存和利用率，串行运行，写入各自的 five 子目录。重新执行会覆盖同名结果，先保留需要对比的样本。

```bash
bash five/run_a800.sh 7 flux_only autoref genclaw autoillustrate muses
bash five/run_a800.sh 7 cap_static cap
bash five/run_a800.sh 7 cap_followup
```

[执行入口](../run_a800.sh) · [共享卡显存监控](../a800_pilot.py) · [模型与调用方式](../gpu_pilot.py) · [FLUX 日志](flux.log) · [LongCat 日志](cap.log) · [模型下载记录](download.log)

本地核验时从 `reproduction` 目录执行 `.runtime/agents/bin/python five/a800/collect.py --check`。已通过 8 组记录检查，包括图片解码、显存采样、模型调用次数、AutoRef 选择索引、GenClaw 草图来源、Code as Pixels 沙箱结果和实际去噪步数。画面中的数量和方位为人工查看结果。
