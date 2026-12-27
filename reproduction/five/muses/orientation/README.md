# MUSES 多视角朝向检查

从 [model_engineer.py](../../../hybrid/MUSES/inference_code/model_engineer.py#L323) 中提取模型导入、居中、着色、布光、地面和 12 组旋转的原始代码。在 CPU Blender 4.0.0 中用每像素 8 个样本分别渲染 [0_cat.obj](../../../hybrid/MUSES/3d_model_shop/exist_models/0_cat.obj)，每张 512×512。独立输出在本目录，未触及已有条件图。

**渲染一致性已验证。** 将仓内 6 张 [参考图](../../../hybrid/MUSES/3d_model_shop/exist_images/0_cat/) 与每个视角按 8 位 RGB 平均绝对误差比对。5 张数字命名的参考图最近邻均与编号一致。正例 `cat_yes.png` 最接近[第 0 号视角](views/cat_0.png)，旋转为 (0°, 0°, 0°)，误差 0.147，第二名为 2.006，像素范围 0–255。[日志](logs/run.log)和[逐视角结果](views/manifest.json)可供复核。这个测试能够验证几何、材质、相机及程序执行的一致性，无法衡量模型泛化能力。

**微调 CLIP 未运行。** [作者文件](https://huggingface.co/yanboding/MUSES/tree/f21bb5b703294524b796b72001feb4d3a2520b79)公开，已从模型清单核对[版本、大小与 SHA-256](author-model.json)。自动审批拒绝了 353,554,678 字节的模型下载，理由是此次任务限制下载大权重。[本地检查](logs/weights-check.log)确认上游目录没有这份文件。未将像素比较当作模型打分。

从项目根目录执行以下命令即可重复 CPU 渲染与对照，使用上一级已准备的 Blender 环境。

```bash
bash reproduction/five/muses/orientation/run.sh
```

[score_local.py](score_local.py) 是未实测的本地模型入口。仅适用于已有获准权重的情况，需近期带安全补丁的 PyTorch（至少 2.6）、[OpenAI CLIP](https://github.com/openai/CLIP)、Pillow 和 packaging。先核对文件大小和 SHA-256，再以 `weights_only=True` 在 CPU 读取并严格校验模型参数，无下载逻辑。以原代码的短语 `a cat faces camera` 计算归一化图文相似度乘 100，记录最高分视角。参数为本地权重文件路径。
