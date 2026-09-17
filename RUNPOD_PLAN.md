# RunPod 执行方案

配套 [`EXPERIMENT_PROTOCOL.md`](EXPERIMENT_PROTOCOL.md)。协议规定跑什么，本文档规定在 RunPod 上怎么跑得便宜。

---

## 1. 核心结论：不需要 8×A100

手稿写的是 "50,000 steps, batch 128, FSDP on 8 NVIDIA A100 GPUs"。实际上：

- **OpenVLA 的 LoRA 微调在单张 A100 80GB 上可跑**（官方仓库支持 LoRA 微调路径）。
  bf16 + LoRA(r=32) + gradient checkpointing，7B 权重约 14GB，剩余显存足够 activation。
- 8 卡 FSDP 是**全参数微调**才需要的配置。你做的是 PEFT，用不上。

**这条把预算降了接近一个数量级。** 同时也意味着：论文的实验设置章节必须按你真实跑的写
（单卡 / 什么卡 / 多少步 / 什么 batch），不能沿用手稿里那句从未发生过的 8×A100。

## 2. 分级用卡：训练和评测要拆开

这是 RunPod 上省钱的最大单一杠杆。

| 阶段 | 瓶颈 | 建议卡型 | 理由 |
|---|---|---|---|
| 训练（Gate 0 / E1 / E2 / E4 / E6 / E8） | GPU 显存 + 算力 | **A100 80GB** 或 H100 | 7B LoRA 需要 ≥48GB 才舒服；80GB 最稳 |
| LIBERO 评测（所有 rollout） | **MuJoCo 仿真 + 渲染，CPU 为主** | **RTX 4090 / A40 / L40S** | 策略推理只占一部分，拿 A100 跑 rollout 是浪费 |
| E5 LIBERO-Clutter | 纯评测，**零训练** | RTX 4090 | 协议里最有价值、也最便宜的一项 |
| E3 延迟基准 | 必须固定单卡 | **A100 80GB，Secure Cloud** | 见 §5 |

> 评测和训练拆成两种 pod，是这份方案和"一张 A100 从头包到尾"之间最大的成本差。
> 跑 500 rollouts × 4 suites × 多个配置，这部分的机时可能比训练还多。

**48GB 卡（A40 / L40S / RTX 6000 Ada）能不能训练？** 可能可以，但需要更激进的
gradient checkpointing 和更小 micro-batch，且有 OOM 风险。**先用 A100 把 Gate 0 跑通，
再回头试能不能降到 A40**——如果能降，后面 30 多个 run 的成本直接减半。这个尝试值得花半天。

## 3. 存储：Network Volume 是必须的

RunPod 的 pod 是临时的，容器盘随 pod 销毁。**必须挂 Network Volume 并把所有东西放在 `/workspace`。**

```
/workspace/
├── hf_cache/          # HF_HOME 指到这里，否则每次开 pod 重下 14GB 权重
├── datasets/
│   ├── libero/        # LIBERO 演示数据
│   └── bridge/        # 若要做 BridgeData V2 预训练
├── repos/
│   ├── openvla/
│   ├── LIBERO/
│   └── dfa-vla/       # 本仓库
└── runs/              # 所有 checkpoint / 日志 / rollout 记录
```

**容量**：OpenVLA checkpoint bf16 ≈ 14GB，LIBERO 数据集几十 GB，
37+ 个 run 的 LoRA adapter 各几百 MB（LoRA 很小，这点好）。
**建议 300–500GB 起步。** Network Volume 绑定数据中心区域——选定一个区，之后所有 pod 都开在同一个区，
否则挂不上。

**成本**：网络卷按 GB/月计费，量级远小于 GPU 机时，但它是**不关机也在烧**的那部分。
项目结束记得删。

## 4. Spot / Interruptible：必须配 checkpoint-resume

RunPod 的 interruptible 实例明显便宜，但会被抢占。长训练任务不做断点续跑等于烧钱。

**硬性要求**（写进训练脚本）：
- 每 N 步保存一次 LoRA adapter + optimizer state + step 计数到 `/workspace/runs/<id>/ckpt/`
- 启动时自动检测并从最新 checkpoint 恢复
- 用 `tmux` 或 `nohup` 跑，别让 SSH 断线杀掉进程

做到这三点，interruptible 就能安全用于训练；**E3 延迟基准除外**（见下）。

## 5. E3 延迟基准的特殊要求

这是唯一对"机器本身"敏感的实验，规则更严：

1. **用 Secure Cloud，不要用 Community Cloud。** Community 是第三方主机，
   CPU 型号、虚拟化层、邻居负载都不可控，延迟测量会有系统性噪声。
2. **三个配置（OpenVLA / DFA-SAM / DFA-MobileSAM）必须在同一个 pod、同一次会话里连续测完。**
   跨 pod 比较延迟没有意义。
3. **论文里写明具体卡型**（"NVIDIA A100 80GB SXM4, RunPod Secure Cloud"），
   不要只写 "A100"。
4. `batch=1`。控制环是 batch 1，用 batch 8 测出来的吞吐当策略延迟报是常见且站不住的灌水。
5. `scripts/bench_latency.py` 已经用 `cuda.Event` + warmup + `synchronize`，
   并报 median 和 p95。**不要改成 `time.time()`。**

## 6. 成本模型

单 run 时长现在是未知数——**不要用我的估计，用 Gate 0 第一个 run 的实测值**。
跑完第一个 run 后：

```bash
python scripts/estimate_cost.py --train-hours <实测> --eval-hours <实测> \
       --train-rate 1.89 --eval-rate 0.44
```

脚本里已经编好了协议的 run 矩阵（Gate 0 / E1 / E2 / E4 / E6 / E8 = 训练，
E3 / E5 / E7 = 纯评测），会给出分项和总额，并按"可砍顺序"给出三档预算方案。

**费率**填你在 RunPod 控制台看到的当前价格。GPU 价格变动频繁，
Community 比 Secure 便宜，interruptible 比 on-demand 便宜——以页面为准，不要用任何二手数字。

**省钱的四条**，按效果排序：
1. 评测用便宜卡（§2）——影响最大
2. E6 的 Top-K 曲线先跑 1 seed 探路，形状确定了再补 seed
3. 试试能不能降到 A40 48GB（§2）
4. 训练用 interruptible + checkpoint-resume（§4）

**不要为了省钱砍的**：Gate 0、E1 的 M1/M2 两行、E3、E5。
它们分别对应可信度、混淆隔离、H3、H1——砍掉任何一个，论文就没有可辩护的核心。

## 7. 开机流程

```bash
# 在新 pod 上，一次性
bash /workspace/repos/dfa-vla/scripts/runpod_setup.sh
```

脚本处理了 RunPod 上最容易踩的几个坑：
- `HF_HOME` 指向网络卷（否则每次开 pod 重下权重）
- `MUJOCO_GL=egl` + 相关 EGL 库 —— **LIBERO/robosuite 在无头容器里渲染必须设这个**，
  不设会直接报 GLFW/GL context 错误，这是新手在 RunPod 上跑 LIBERO 第一个卡住的地方
- 记录 GPU 型号、driver、各仓库 commit hash 到 `runs/<id>/meta.json`

## 8. 记账

论文里每个数字都要能回指到 `/workspace/runs/<id>/`，目录内含
`config.yaml` / `git_sha` / `meta.json`（含 GPU 型号）/ `train.log` /
`rollouts.jsonl` / `metrics.json`。

**网络卷会被销毁——定期把 `runs/` 同步到 RunPod 之外**（S3 / Google Drive / 本地）。
LoRA adapter 很小，同步成本低。丢了 run log 等于回到现在这个状态。
