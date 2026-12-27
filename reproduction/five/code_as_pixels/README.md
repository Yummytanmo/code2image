# Code as Pixels 复现记录

**A800-8 实测**　[固定编辑和模型自主判断对照](../a800/README.md)包括 LongCat 去噪、Python 编辑、掩码和中间帧。可按 [trace.json](../a800/five/code_as_pixels/scripted/trace.json) 的 `code_ok`、`applied_edit_step` 和 `applied_reentry_step` 核验实际执行的代码与回退步数。

[官方仓库](https://github.com/Hongyang-Du/code_as_pixels)的 [Filmstrip 路径](../../agents/code_as_pixels/src/code_as_pixels/t2i/strategies.py)先生成完整样本。默认 50 步时保存第 15、25、34、42 步的预测图，连同最终图交给视觉模型。若输出 EDIT，程序执行 `edit_image`，计算差异掩码，把结果编码回潜空间，回到指定噪声档继续去噪，最多两轮。只有 ACCEPT 时不会执行改图。需要能读写去噪轨迹的本地模型。

## 依赖

[官方显存表](https://github.com/Hongyang-Du/code_as_pixels/blob/b6ba06e/README.md#L109-L120)以视觉决策交给外部服务为前提。数值是作者标称，不能用来代表本地同时加载 8B 视觉模型的峰值。

| 生成骨干 | 生图 / 编辑默认步数 | 作者显存标称 | 权重与注意点 |
|---|---|---|---|
| LongCat-Image | 50 / 40 | 约 32 GB | 公开。小于 36 GiB 自动在文本编码器与生成器之间切换 |
| FLUX.1-dev | 50 / 28 | 约 32 GB | 需授权和 `HF_TOKEN`，T5 卸载到 CPU |
| Qwen-Image | 50 / 40 | 48 GB 或 80 GB | 公开。小于 65 GiB 自动切换 |
| MiniMax-H3-Image | README 标注 6 步 | 1×80 GB 换入换出或 2×80 GB | [T2I 默认参数表](../../agents/code_as_pixels/src/code_as_pixels/t2i/engine.py)缺少 h3，作者提示需开发版 diffusers，本轮未测 |

[推理接口](../../agents/code_as_pixels/src/code_as_pixels/vlm/client.py)支持 OpenAI Responses API，变量为 `OPENAI_API_KEY`、可选 `OPENAI_BASE_URL` 与 `CAP_VLM_MODEL`。当前 CLI 默认模型字符串是 `gpt-6.2-sol`，需以实际账户可用模型为准。另有已登录的 Codex CLI 路线，`--vlm-backend codex`。代码还包含 Anthropic 客户端，使用前需核对[项目许可 MITNC-1.0](../../agents/code_as_pixels/LICENSE)，本次未用该客户端。模型的图像生成部分无需付费 API。

## 验证设计

- [官方测试](tests.log) 17 项通过。两条警告来自上游测试读取本地 latent 的 `torch.load`。原 CPU 小环境没有 diffusers，[初次检查](doctor.log) 报错。换用独立推理环境后，[CLI check、分词器与隔离编辑子进程](../preflight.log)通过。Transformers 在加载 Qwen 时有视频处理器参数文档提示，图片输入实际可用。
- [固定动作](../gpu_pilot.py)用 LongCat 生蓝杯，明确指定第 42 步给中心画金色圆点，第 31 步继续去噪。这组用于确认代码能影响最终像素，并测不加载视觉决策模型时的占用。
- [本地视觉判断](../gpu_pilot.py)在同一张卡运行 LongCat 和 Qwen3-VL-8B-Instruct，观察四个红苹果与两个蓝杯的计数和相对位置。仅替换 `engine.call_vlm`，视觉模型最长边 672，输出最多 1200 token。遇到非法 JSON 最多重问一次。看 trace 的 edits 和 code_ok 确定实际分支。固定动作和视觉判断用不同题目，不比较两者画质。
- [独立 Codex 接口试验](vlm_probe.py)用 GenClaw 的第一张气球草图测试一次看图和写代码。此项不含扩散采样。

要改用官方 OpenAI 路径，在 reproduction 目录、可用 CUDA 及已配好凭据的环境里执行。会调用外部视觉模型。

```bash
PYTHONPATH=agents/code_as_pixels/src .runtime/five/gpu/bin/python -m code_as_pixels.cli t2i \
  --prompt 'A studio photo of exactly four red apples on the left of two blue ceramic mugs on a light oak table. The mugs are side by side, with no other objects.' \
  --backbone longcat --model-path /data/cache/code2image-five/LongCat-Image \
  --strategy filmstrip --vlm-backend openai --out five/code_as_pixels/official
```

## 真实视觉模型与代码沙箱

以登录的 Codex CLI 为后端，显式选用 `gpt-6.3-astra`。[视觉判断与模型生成的 Python](codex_decision.json)用时 12.73 秒。输入只有一张合成草图。[测试指令](codex_prompt.txt)指定目标、可用检查点和回退参数，模型需判断是否编辑并自行定位和写出代码。[复跑脚本](replay.py)对人工看过的代码做哈希检查，调用原版 `run_pixel_code` 在 CPU 子进程执行。按两个中心扫描行统计连续颜色区域，[结果](codex_check.json)从 5 红 2 蓝变为 5 红 3 蓝，改动 5,649 个像素。该项单独验证了决策和执行，不包括 LongCat 去噪回退。

| [输入](../genclaw/draft_initial.png) | [执行代码后](codex_edit.png) |
|---|---|
| ![五红两蓝](../genclaw/draft_initial.png) | ![五红三蓝](codex_edit.png) |

在 reproduction 目录执行 `.runtime/agents/bin/python five/code_as_pixels/replay.py` 可重放已保存的代码，无需外部 API。
