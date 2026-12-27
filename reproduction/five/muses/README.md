# MUSES 复现记录

**A800-8 替代试验**　手工指定布局，Blender 渲染出的 RGB 图交给 FLUX.2-klein-4B。[重绘结果](../a800/five/muses/gpu/final.png)保留了两只猫，朝向和姿势变化明显。单独重绘峰值 18.99 GiB，原版 SD3 + ControlNet 待测。[过程分析和配置](../a800/README.md)。

上游 [DINGYANB/MUSES](https://github.com/DINGYANB/MUSES/tree/9d3283065dbffbb00026a48d7cebe864ddf6bb03) 的 [multi_runs.sh](../../hybrid/MUSES/multi_runs.sh) 依次规划布局、选取并校准 OBJ、让 Blender 渲染、调用 SD3 ControlNet。Agent 主要预测布局和姿态，渲染用的是预先写好的 Blender 程序。[论文实验设置](https://arxiv.org/html/2408.10605v1)为 Ubuntu 20.04、8 张 RTX 3090。当前入口逐阶段串行，布局只启动一个进程。

## 实际执行范围

已通过 **Blender 渲染与 Canny 条件图检查**。实测 [两只猫的渲染图](results/frame000.png) 和 [深度图](results/depth.png) 均为 1024×1024 RGBA 16 位 PNG。[Canny 条件图](results/canny.png) 左右半边分别检测到 3,834 和 3,827 个边缘像素。原 OBJ 引用的材质文件未随仓库提供，故使用 Blender 默认灰色材质。运行证据见 [Blender 日志](logs/blender.log)、[CPU 检查日志](logs/probe.log) 和 [输入记录](results/check.json)。

- [官方入口日志](logs/entrypoint.log)记录了用 `bash -ex` 在干净工作目录试启动的结果。独立 CPU 环境缺少 `torchrun`，在布局阶段退出 127。上游 `model/` 只有占位文件。[阶段四预检](logs/stage4-preflight.log)列出缺少的 SD3 和 ControlNet 文件。
- CPU 检查使用仓库自带的 [0_cat.obj](../../hybrid/MUSES/3d_model_shop/exist_models/0_cat.obj) 两次，手工指定两猫左右相向的位置和初始旋转，跳过 Llama 规划及 CLIP 朝向评分。脚本用原版 [render_image.py](../../hybrid/MUSES/inference_code/render_image.py) 执行 OBJ 导入、变换、灯光、相机和 Cycles 渲染。为节省 CPU 时间每像素 8 个样本、4 个线程，分辨率仍为 1024×1024。
- [probe.py](probe.py) 单独提取原版 [image_generation](../../hybrid/MUSES/inference_code/sd3_controlnet.py#L16) 函数，避免模块顶层加载 CUDA 权重。它在真实 `pipe(...)` 调用处捕获条件图并停止，核验左右两侧均有边缘、RGB 三通道相同、像素取值只有 0 和 255。默认 SD3 路线从 RGB 做 Canny（50、150、孔径 5），不使用额外保存的深度图。未执行 GPU 推理、未调用外部生成服务，未得到最终生图或论文分数。

从项目根目录运行。环境放在 `reproduction/.runtime/five/muses/env`，使用 Python 3.10 和 [Blender 官方归档](https://download.blender.org/pypi/bpy/) 的 Linux x86-64 版 bpy 4.0.0。当前 PyPI 默认源无法解析该版本。本机通过分段下载并校验归档后完成[安装](logs/wheel.log)。脚本会复用本地 wheel，缺失时从归档下载并核对本次记录的 SHA-256。若系统缺少 `libxkbcommon.so.0`，脚本会复用项目已有的动态库副本。

```bash
bash reproduction/five/muses/run.sh
bash reproduction/five/muses/run.sh --compare
```

`--compare` 在临时目录再跑一次，对比转为 8 位 RGB 后的像素。[本次复测](logs/repeat.log)中 Canny 和深度图逐像素一致，Canny IoU 为 1.0。原始渲染图有 9 个像素相差 1 个灰度级，不保证跨次运行完全相同。

## 模型和资源

| 阶段 | 必须准备的文件及可选项 |
|---|---|
| [布局](../../hybrid/MUSES/inference_code/layout_plan.py#L291) | [CLIP ViT-L/14](https://huggingface.co/openai/clip-vit-large-patch14/tree/main) 的一套权重约 1.71 GB，配套配置和 tokenizer 放在 `model/CLIP/`。[作者文件](https://huggingface.co/yanboding/MUSES/tree/main)中的 `examples_features.npy` 约 125 MB 放在 `dataset/`。仓库已有 4 个 NSR-1K-Expand JSON，共 40,720 条示例。 |
| [Llama 加载器](../../hybrid/MUSES/inference_code/llama/generation.py#L84) | [Meta-Llama-3-8B 原生目录](https://huggingface.co/meta-llama/Meta-Llama-3-8B/tree/main/original)的 `consolidated.00.pth`（16.1 GB）、`params.json`、`tokenizer.model` 直接放入 `model/Llama3/`。需拥有受限仓库访问权。HF 根目录分片无法按此加载器直接读取。 |
| [模型选择和朝向](../../hybrid/MUSES/inference_code/model_engineer.py#L369) | [OpenAI CLIP ViT-B/32](https://github.com/openai/CLIP/blob/main/clip/clip.py) 会加载两次，第二份再加载 [作者校准权重](https://huggingface.co/yanboding/MUSES/tree/main) `model/CLIP/finetuned_clip_epoch_20.pth`（354 MB）。即使已经命中本地 OBJ，默认代码仍预先加载两个 CLIP 实例。检查 `import clip` 是否提供 `load` 和 `tokenize`。 |
| [资产检索](../../hybrid/MUSES/inference_code/model_engineer.py#L463) | 优先本地 `3d_model_shop/exist_models/`，Git 仅带一只猫和 6 张视图。[作者资源库](https://huggingface.co/yanboding/MUSES/tree/main)另有模型与图片。缺失时脚本先尝试 CGTrader（Cookie 仅为占位），再尝试 [Shap-E](../../hybrid/MUSES/inference_code/shap_e/models/download.py) 的 transmitter、text300M 和 diffusion 配置。准备完整本地 OBJ 可避开这两条下载路径。 |
| [最终生成](../../hybrid/MUSES/inference_code/sd3_controlnet.py#L36) | 使用 [SD3 Medium Diffusers](https://huggingface.co/stabilityai/stable-diffusion-3-medium-diffusers/tree/main)，需拥有受限仓库访问权。将含 `model_index.json` 及各组件的目录放在 `model/SD3-Base/`。上游 README 链到的 [单文件版](https://huggingface.co/stabilityai/stable-diffusion-3-medium/tree/main)无法直接满足 `from_pretrained`。另备 [InstantX Canny](https://huggingface.co/InstantX/SD3-Controlnet-Canny/tree/main) 到 `model/SD3-ControlNet-Canny/`。Tile、SDXL、Depth 分支可选。 |
| [评测](../../hybrid/MUSES/inference_code/internvl_vqa.py#L109) | [Mini-InternVL-Chat-2B-V1-5](https://huggingface.co/OpenGVLab/Mini-InternVL-Chat-2B-V1-5/tree/main) 约 4.41 GB，仅自动评测需要。仓内 [T2I-3DisBench](../../hybrid/MUSES/dataset/T2I-3DisBench.txt) 共 50 条，数目、朝向、空间关系、相机视角分别打分。T2I-CompBench 另走其官方评测。 |

复用上述权重无须自行训练。原路径不依赖付费推理 API。模型首次下载、许可访问及可选在线检索另计。未接受任何模型许可，未下载大权重。

## 显存估计与运行注意

- 布局阶段常驻模型约 16.6 GiB，另有[预分配的 K/V 缓存](../../hybrid/MUSES/inference_code/llama/model.py#L129)，32 层 × 2 × 3 × 8192 × 8 个 KV 头 × 128 × 2 字节 = 3 GiB。两者约 19.6 GiB，未计特征、注意力矩阵和 CUDA 开销。长提示下峰值会增大。
- 生图阶段按一个版本的 [Transformer](https://huggingface.co/stabilityai/stable-diffusion-3-medium-diffusers/tree/main/transformer)、[VAE](https://huggingface.co/stabilityai/stable-diffusion-3-medium-diffusers/tree/main/vae)、[文本编码器一](https://huggingface.co/stabilityai/stable-diffusion-3-medium-diffusers/tree/main/text_encoder)、[二](https://huggingface.co/stabilityai/stable-diffusion-3-medium-diffusers/tree/main/text_encoder_2)、[三](https://huggingface.co/stabilityai/stable-diffusion-3-medium-diffusers/tree/main/text_encoder_3)及 Canny 权重计算，约 4.17 + 0.168 + 0.247 + 1.39 + 9.52 + 1.19 = 16.685 GB（15.54 GiB）。FP16 模型全驻 GPU，五个控制强度顺序调用。两阶段显存不相加，建议先按单卡 32 GiB 规划短提示试跑。这是容量估算，尚无实测峰值。
- [官方脚本](../../hybrid/MUSES/multi_runs.sh)会切换到 `inference_code/`，提示文件要给绝对路径。提前创建 `output/`。前三阶段写 `output/obj_output_<id>/`，第四阶段读 `output/<id>/`，缺文件时静默跳过。全流程可在**干净副本**中建立 `ln -s obj_output_test output/test`，再执行 `bash -e multi_runs.sh "$PWD/test_prompt.txt" test`。检查 `error_line_test.txt` 及每个样本文件，不能只看退出码。
- 论文实现段写 20 步、控制强度 0.5，仓库默认扫 0.5 到 0.9 五档。自动评测脚本要把每档结果单独整理为 `<img_dir>_0.5/` 等目录，文件以从 0 起的提示索引和下划线开头。代码逐维取五图最高分。单次评测需单独注明。
- [stage4.sh](stage4.sh) 可在另备的完整 CUDA 环境和本地权重下，从 CPU 结果调用原版第四阶段。它会检查权重目录结构，在新的独立目录下写图并检查五份输出，保留脚本日志。只对该入口做了缺权重检查，未执行采样。

```bash
bash reproduction/five/muses/stage4.sh /absolute/path/to/model
```
