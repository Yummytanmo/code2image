# AutoRef 多参考图试跑

**A800-8 实测**　[双参考直接生成](../a800/five/autoref/direct/direct.png)进程峰值 19.13 GiB，换用 Qwen3-VL-8B 并运行作者的选择策略后为 35.74 GiB。[第 3 张候选](../a800/five/autoref/gpu/candidates/round_3.png)满足左右关系，[最终选图](../a800/five/autoref/gpu/final.png)却选反了。[过程分析和配置](../a800/README.md)。

[官方推理](../../hybrid/AutoRef/autoref/generate.py)使用已搜索好的 [AutoRefHarness](../../hybrid/AutoRef/harnesses/autoref_harness.py)。先生成候选 A 和 B，再检查缺失、多余物体和场景，必要时交换顺序做双向偏好评判，最后根据批评改写或再采样得到 C。三次出图串行复用同一个生成器。不会同时加载三个扩散模型。

**任务**　把[图 1 的橘猫](../../results/hybrid/genevalpp-41.png)和[图 2 的绿茶壶](../../results/hybrid/tea.png)放到同一张木桌上，猫左壶右，排除时钟和杯子。这是自建双参考样例，未做 MultiBanana 评分。没有运行训练或重新搜索策略。

**官方依赖**　[作者预备环境](https://github.com/KuOnoda/AutoRef/blob/8102a6f/README.md#L51-L71)为 Python 3.10+ 和 48 GB CUDA 卡。推理模型通过 [OpenAI Chat Completions](../../hybrid/AutoRef/autoref/harness.py)看图和写提示词，需要 `OPENAI_API_KEY`。快照名为 `gpt-5.5-2026-04-23`。可通过 `--mllm` 指定能看多图的兼容模型。图像在本地生成。默认是公开、蒸馏的 `FLUX.2-klein-4B`，1024²、4 步、guidance 1。9B 需访问授权和 `HF_TOKEN`。另一个选择 `Qwen-Image-Edit-2511` 为 40 步、CFG 4，作者估算约 58 GB，48 GB 可设 `AUTOREF_CPU_OFFLOAD=1`，或以 `AUTOREF_SHARD_GPUS=3` 分片。[版本和模型清单](../../hybrid/AutoRef/autoref/models.py)与[加载代码](../../hybrid/AutoRef/autoref/generators.py)可核对。有缓存时重复调用不一定实际出图，试跑关闭缓存。

**额外需求**　复测 MultiBanana 需要数据、评测脚本和本地 Qwen3-VL-8B-Instruct 评审器。重新搜索新策略才需要 Claude Code、Docker 和 GPU 支持。运行已有的策略无需启动搜索。

**本地实验**　[18 项测试通过，另 1 项跳过](tests.log)。GEMS 提示词校验依赖外部代码。单卡脚本对原版的 `get_generator` 指向[本机同权重目录](weights.json)，让原版 Context 的 Chat Completions 调用在进程内转发给本地 Qwen3-VL-8B-Instruct。视觉输入最长边限制为 672 像素，最多输出 1200 个 token，贪心解码。保留原版候选、判断和选择逻辑。另有单次直接生成，使用相同的两张图和原始指令。

已有官方环境及访问权限时，在 reproduction 目录用以下命令运行官方入口。该路径会调用外部推理服务，Key 从环境读取。

```bash
cd hybrid/AutoRef
python -m autoref.generate --generator flux-klein-4b --cache off \
  --refs ../../results/hybrid/genevalpp-41.png ../../results/hybrid/tea.png \
  --prompt 'Place the orange cat from image 1 on the left and the jade green teapot from image 2 on the right, side by side on one wooden table in a sunlit kitchen. Show just one cat and one teapot, no clocks or cups.' \
  --out ../../five/autoref/official/final.png
```

[作者仓库](https://github.com/KuOnoda/AutoRef) · [论文](https://arxiv.org/abs/2609.35530)

## 低内存 CPU 基线

用作者默认的 FLUX.2-klein-4B 检查点执行了一次真实双参考生成。[图片](cpu/direct.png)中猫在左、壶在右，未出现时钟或茶杯。该图未做身份一致性评分，且没有用视觉模型选图。

![橘猫和茶壶](cpu/direct.png)

[运行数据](cpu/result.json)与[分步日志](cpu/run.log)记录了实际配置。两张参考图各自最长边缩为 320 像素，输出 384×384，文本限制 128 token，4 个去噪步骤。本次实测约 692 秒，含初始化和磁盘读取。输入是本地此前生成的两张测试图。上一轮普通终端在第 3 步后收到 SIGTERM，未出图。随后加了预读和计算结果缓存，在独立会话中从头完成 4 步，最终结果以这次运行计。

[脚本](../cpu_klein.py)将权重以内存映射方式装入原版 diffusers 模型，并由 AutoRef 的 FluxKleinBackend 调用。[缓存](../low_ram.py)将文本向量和逐步噪声预测存到 .runtime/five/cpu-cache，重复运行时相同输入会命中缓存。本机环境下从 reproduction 目录使用 `bash five/run_cpu.sh autoref` 复跑。缓存仅供这一版本的 FLUX.2-klein-4B 使用，换检查点时请另选缓存路径。
