# 复核和复跑

在开发机的 `reproduction` 目录执行以下命令。将整个目录（含结果）保留即可离线复核，无需模型权限。仅浏览可直接打开 [compare.html](compare.html)。

## 离线复核

```bash
py=.runtime/agents/bin/python
"$py" five/paired/eval_pairs.py score
"$py" five/paired/eval_pairs.py score --methods formatted --out five/paired/extra
"$py" five/paired/summarize.py
"$py" five/paired/report.py
```

评分脚本会重新散列全部图片，核对评分与图片的对应关系，同一题像素相同的图片需要同分。汇总脚本检查 8 道题与两种后端的种子、提示词、图像输入、分辨率和编辑记录。两次打乱顺序的图片分别放在 [blind](blind/) 和 [extra](extra/) 中。主评记录在各目录的 `ratings.json`，第二份独立判断保留在 `second.json`。详见[盲评规则](eval_notes.md)。盲评字母只表示该题的随机顺序，与汇总文件的 A 至 F 条件编号无关。

## 上游快照

- [GenEval++ 题库](https://github.com/yejy53/Echo-4o/blob/28f36d76558e/test_scripts/Geneval++.jsonl) · Echo-4o `28f36d76558e`
- [GenClaw](https://github.com/yejy53/GenClaw/tree/beaf18ad6d9e) · `beaf18ad6d9e`
- [Code as Pixels](https://github.com/Hongyang-Du/code_as_pixels/tree/b6ba06eb1b5c) · `b6ba06eb1b5c`
- [A800 环境](../a800/README.md) · 远端工作目录 `/data/$USER/code2image-five-1227`，已有 BF16 权重、Python 环境和模型入口

## 重新调用模型

本次在开发机用 `REVERIX_API_KEY` 调用 Responses API，使用环境变量 `REVERIX_BASE_URL` 指定包含 `/v1` 的网关地址，经 SSH 转发访问 5、7 号卡。密钥只在开发机读取，传给远端的 `token` 是另行随机生成、仅用于本次隧道的验证串。代码中的服务只绑定回环地址，需使用与部署时相同的 SSH 别名、Python 环境和仓库路径。新实验可先复制一份独立的试验目录结构，在新副本中从空的 `five/paired/results` 开始运行，并保留原来的证据目录。已成功的任务会从缓存恢复，直接在原目录执行不会全部重算。两端对任务 ID 和输入有缓存检查。提示词或模型变动请使用新的实验目录。

下面示例复用本次部署路径。先确认端口空闲、上次服务已退出，再从开发机创建独立令牌和回环转发。服务启动时会检查 GPU 连续 3 次利用率和空余显存，分配上限为 40 GiB，75 分钟后超时退出。

```bash
umask 077
mkdir -p .runtime/five/paired
py=.runtime/agents/bin/python
"$py" -c 'import secrets; print(secrets.token_hex(32))' > .runtime/five/paired/token
export PAIR_REMOTE_ROOT="/data/$USER/code2image-five-1227"
remote=$PAIR_REMOTE_ROOT
sock=$PWD/.runtime/five/paired/control2
ssh -fNT -M -S "$sock" -o ExitOnForwardFailure=yes -o ServerAliveInterval=20 \
  -L 127.0.0.1:28975:127.0.0.1:28975 -L 127.0.0.1:28977:127.0.0.1:28977 \
  -R 127.0.0.1:28976:127.0.0.1:28976 a800-8
tar -czf - .runtime/five/paired/token five/paired/{cap_server.py,flux_server.py,serve.sh} | \
  ssh -S "$sock" a800-8 "umask 077; cd $remote && tar xzf -"
```

在两个独立终端从远端工作目录运行服务。用 `bash five/paired/serve.sh flux` 启动 5 号卡，`bash five/paired/serve.sh cap` 启动 7 号卡。开发机单独开一个终端运行 `.runtime/agents/bin/python -u five/paired/pair_api.py`，在端口 28976 接收远端回传的预览和决策请求。端口 28975 和 28977 的 `/health` 返回就绪后，可并行运行以下两组命令。模型调用会消耗 REVERIX 额度。

```bash
# 5 号卡。genclaw 一次执行草图和原提示词配对，另可分为 draft 与 render 两个进程。
.runtime/agents/bin/python -u five/paired/run.py genclaw
.runtime/agents/bin/python -u five/paired/run.py color
.runtime/agents/bin/python -u five/paired/formatted.py

# 7 号卡。也可在 cap 末尾加题号，仅跑指定样例。
.runtime/agents/bin/python -u five/paired/run.py cap
bash five/paired/sync_results.sh c01 c02 c03 c04 s01 s02 s03 s04
```

在各自终端退出本次两项远端服务及本地回调，开发机执行 `ssh -S "$sock" -O exit a800-8` 关闭隧道。REVERIX 规划和视觉复核存在随机性，固定生图种子不能保证多次模型响应相同。可用 [GenClaw 草图](results/genclaw/)、[Color 完整提示词](results/color/)和[Code as Pixels 模型决策](results/decisions/)核对这次输入。

## 新图片重新打分

以下命令用于新的结果副本。两份题卡均按照[判定规则](eval_notes.md)记录评分，不要查看答案映射。使用新的评分目录可保留已有标注。

```bash
.runtime/agents/bin/python five/paired/eval_pairs.py blind --full --out five/paired/new_blind
.runtime/agents/bin/python five/paired/eval_pairs.py blind --methods formatted --full --out five/paired/new_extra
```
