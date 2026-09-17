# DFA-VLA — 实验协议 / 预注册 (Pre-registration)

**状态：本项目当前没有任何实验结果。** 手稿 `root.pdf` / `Revised_DFA-VLA_Final_Draft_v7.docx`
中的全部结果表（Table 1/2/3/3b/3c/4/5、附录 7.7/7.8/7.9、Figure 3 的 31.4%/87.2% 注意力质量）
**均无 run 支撑**，在本文档所列实验完成之前，一律视为未测量。

本文档的作用是：在跑任何实验之前，把「要跑什么、怎么判定、什么算失败」先写死，
避免结果再次在文档之间漂移。

---

## 0. 三条必须先执行的处置

### 0.1 冻结旧稿
`root.pdf`、`root_safe.tex`、v6、v7 中的所有结果表标记为 `UNSOURCED`，不得再以
"verified (root_safe.tex)" 的形式引用。**"与旧稿一致" 不是验证**，只是文档间一致。
本协议产出的 run log / checkpoint / rollout 记录，是唯一可引用的来源。

### 0.2 不投 ICLR 2027
两个理由，任一单独成立：
1. **时间**：本协议的关键路径约 3–5 个月（见 §5），ICLR 2027 截稿按惯例在 2026 年 9 月下旬。
2. **版本历史**：OpenReview 上第一个受评版本记录的是 LIBERO-Long **DFA-VLA 53.7 vs OpenVLA 56.5**
   （Reviewer 6nUu 逐字引用），现稿为 **55.5 vs 53.7**——胜负方向被调转，且无新实验。
   OpenReview 版本历史公开、审稿人复用。在拿不到 run log 之前，这一栏无法解释。

**建议目标**：IROS 2027（按惯例约 2027-03 截稿）或 CoRL 2027（约 2027-04/05）。
原稿本来就是 IEEE 双栏，气质也更贴机器人会议。若 §4 的 clutter 结果很强，再考虑 ICML/NeurIPS 2027。

### 0.3 砍掉真机章节（第一次重投）
**理由不是"做不完"，是 Table 7.7 里有一列不可能存在。**

- **RT-2-X 权重从未公开**（Google DeepMind 闭源）。外部团队无法在自己的 CR5 / LB-10 上运行它。
- RT-1-X / Octo / RT-2-X / OpenVLA 这个基线组合 + 五类泛化能力分类法，是 OpenVLA 原论文
  **BridgeData V2 真机评测**的原样结构，而那套评测用的是 **WidowX**，不是 CR5 / LB-10。
- 现稿声称 22 任务 × 5 策略 × 10 trials = 1100 次真机 rollout，全部 zero-shot 从 LIBERO 迁移。
  LIBERO→真机 zero-shot 达到 71%，如果为真本身就是一篇独立论文；审稿人不会相信。

**处置**：本轮重投删除全部真机内容。若日后要做真机，只保留 **DFA-VLA vs OpenVLA** 两列
（这是你唯一能真跑的对比），并且必须采集真机演示数据微调、删除所有 "zero-shot" 表述。

---

## 1. 预注册：判定标准（先写死，跑完不许改）

### H1（主假设，clutter 鲁棒性）
> 在受控干扰物数量下，DFA-VLA 的成功率衰减显著小于 OpenVLA。

- **判定量**：`Δ(n) = SR(0 distractors) − SR(n distractors)`，n ∈ {0, 3, 5, 8}。
- **成立**：在 n=5 和 n=8 上，`Δ_OpenVLA − Δ_DFA ≥ 5` 个百分点，且 3 seed 的 95% CI 不跨 0。
- **不成立**：差距 < 5 点或 CI 跨 0 → **H1 被证伪，据实写入论文**，主张降级为"无显著差异"。

### H2（次假设，LIBERO 平均成功率）
> DFA-VLA 在 LIBERO 四套件平均上不劣于 OpenVLA。

- **预期就是持平**。现稿宣称的 +1.3 点在 ±0.6 的误差棒内，本来就不构成主张。
- **论文写法**：写成 parity，不写成 improvement。不要为了 +1 点去调参凑数。

### H3（效率）
> DFA-VLA 的端到端策略延迟 ≤ OpenVLA，在同一张卡、同一 batch、同一精度下。

- **这一条我判断很可能不成立**，必须先测再决定论文框架：
  - 省的是 prompt 从 ~230 token 砍到 ~35 token 的 prefill，7B 模型前向主要开销在权重不在这点序列长度上；
  - 加的是 SAM proposal + k 个 crop 过一遍 300M DINOv2。
- **若 H3 不成立**：删掉 v7 引入的全部效率主张（摘要、贡献点 2、Table 1 的 latency 列、
  Table 3b），论文回到纯 clutter 鲁棒性叙事。**不要保留一个测不出来的效率故事。**

### H4（K 的敏感性）
> 保留 K=5 个视觉 token 不会显著损失精度。

- 现稿的 K∈{2,5,10} → {85.2, 85.5, 85.3} 是一条几乎水平的曲线。若真如此，
  则与 MVSM 的动机（细粒度视觉信息重要）自相矛盾，审稿人必点。
- **必须报完整曲线** K ∈ {2, 5, 16, 32, 64, 196+k(all)}。接受"K 大更准但更慢"这个真实结论，
  它比一条平线可信得多，而且正好能撑起 accuracy–efficiency trade-off 的图。

---

## 2. Gate 0：基线复现（在此之前不要碰 DFA-VLA）

**这是闸门。** 基线复现不出来，后面每个数字都没有意义。

| 项 | 内容 |
|---|---|
| 做什么 | 用官方 OpenVLA 仓库，在 LIBERO-Spatial/Object/Goal/Long 上 LoRA 微调 + 评测 |
| 目标 | 复现到 84.7 / 88.4 / 79.2 / 53.7（±2 点以内即算通过） |
| 规模 | 4 suites × 1 seed = **4 runs** |
| 产出 | `runs/gate0/<suite>/` 下的 checkpoint、train log、500 条 rollout 的逐条 success 记录 |

**通过标准**：四个套件都落在发表值 ±2 点内。
**不通过**：先修复环境/协议（动作归一化、episode 长度上限、success 判定），不要往下走。

> 从这一刻起，你第一次拥有属于自己的 run log。之后论文里出现的每个数字，都必须能回指到
> `runs/` 下某个具体目录。

---

## 3. 实验清单

约定：所有训练 3 seeds（0/1/2）；所有 LIBERO 评测 500 rollouts/suite；
所有表格单元格必须附 `runs/<id>` 路径。

### E1 — 消融阶梯（只在 LIBERO-Spatial 上做）

**关键修正：现稿的 Model 1（ViT-Base + 3 层 CNN，78.5M）是稻草人基线，必须废弃。**
真正的对照基线是 OpenVLA 本体，换上你的连续动作头。否则任何 delta 都被三件事混淆：
动作头从离散 token 换成 L1 连续回归、丢掉 SigLIP 只留 DINOv2、LoRA 配置差异。

| ID | 配置 | 作用 |
|---|---|---|
| M0 | OpenVLA (DINOv2+SigLIP, 离散动作 token) | Gate 0 复用 |
| M1 | OpenVLA + 连续动作头 | **隔离动作头的混淆** |
| M2 | M1，视觉编码器只留 DINOv2 | **隔离丢掉 SigLIP 的代价** |
| M3 | M2 + MVSM | MVSM 的净贡献 |
| M4 | M3 + DFAF（K=5，gate 固定 α=1） | Top-K 过滤的净代价/贡献 |
| M5 | M3 + DFAF（K=5，learnable α） | gating 的净贡献 |

- M1、M2 是现稿完全没有的两行，**它们是本次消融最重要的两行**。
  很可能 M0→M2 就掉了几个点，那么 M3/M4/M5 的"提升"有一部分只是在把自己挖的坑填回来。据实报。
- 规模：5 配置（M1–M5）× 3 seeds = **15 runs**

### E2 — 主表（四套件）

- 只跑最终配置 M5，4 suites × 3 seeds，Spatial 复用 E1 → **9 runs**
- OpenVLA 一列用 Gate 0 自己跑的结果，**不要引用发表值再声称是自己跑的 3 seed**。
- `±` 的含义在表注里写清楚：是 3 个 seed 的 std，还是 rollout 的 standard error。
  （OpenVLA 原文报的是 rollout SE，审稿人会问。）

### E3 — 端到端延迟头对头（决定 H3，**零训练成本，优先做**）

用 `scripts/bench_latency.py`。同一张卡、同 batch、同精度、同分辨率，测：

| 配置 | 必须分项报告 |
|---|---|
| OpenVLA | 视觉编码 / LLM prefill / 动作解码 / 总计 |
| DFA-VLA (SAM ViT-H) | SAM proposal / DINOv2 global / DINOv2 crops(k) / DFAF / LLM prefill / 动作头 / 总计 |
| DFA-VLA (MobileSAM) | 同上 |

- 必须用 `torch.cuda.Event` + 充分 warmup + `torch.cuda.synchronize()`，不要用 `time.time()` 裸测。
- 异步 proposal 的说法必须给出**实测的 keyframe 刷新率**和**mask 陈旧度对成功率的影响**，
  否则 "15 Hz 控制环不阻塞在分割上" 只是一句设计意图，不是结果。
- **现稿全部 `[EST-LIT]` 的 Table 3b 在此被完全替换。** 引自文献的数字一律删除或明确标注为
  他人硬件上的参考值，不得混入自己的延迟表。

### E4 — 分割 backbone 替换

- SAM ViT-H / MobileSAM / FastSAM，各测 proposal 延迟 + LIBERO-Spatial 成功率。
- 训练 1 次 MobileSAM 配置（3 seeds）→ **3 runs**；其余用 E3 的推理测量。

### E5 — LIBERO-Clutter（**本项目最有价值的一项**）

**这是唯一有可能撑起一篇好论文的结果。如果只有精力做一件事，做这件。**

- 用 `scripts/make_libero_clutter.py` 程序化注入干扰物，n ∈ {0, 3, 5, 8}。
- **纯评测，不需要重新训练**：直接用 E1/E2 的 checkpoint 评测 → 成本极低。
- 规模：2 策略（OpenVLA, DFA-VLA）× 4 个 n × 3 seeds × 500 rollouts。
- **必须开源** 生成代码 + 任务定义 + 随机种子，否则这个 benchmark 不可复现，价值减半。
- 干扰物资产池、放置采样、碰撞检测规则，全部写进论文。

### E6 — Top-K 曲线（对应 H4）

- K ∈ {2, 5, 16, 32, 64, all}，LIBERO-Spatial，3 seeds → **18 runs**（可降到 1 seed 先探路）
- 产出 accuracy–latency 帕累托图。这张图如果好看，比 Table 3c 那堆平数字有说服力得多。

### E7 — 注意力质量指标（对应 Figure 3）

- 定义：落在 ground-truth target mask 内的视觉注意力质量占比。
- 必须说明在**哪一层、哪些 head、怎么聚合**，并在 N ≥ 100 个 clutter episode 上取平均、报方差。
- 现稿的 31.4% / 87.2% 作废。

### E8 — MVSM 设计消融（v7 第 2 条）

- crop 重编码 vs. 在全局特征图上做 RoIAlign。这是 §3.1 那段论证的唯一支撑，必须有。

---

## 4. 算力预算

执行细节见 [`RUNPOD_PLAN.md`](RUNPOD_PLAN.md)。要点：

**本机（RTX 3070 Ti Laptop, 8GB）无法完成任何一项训练**，7B VLA 连 LoRA 微调都放不下。
在 RunPod 上跑，训练用 A100 80GB，**评测用便宜卡（4090/A40）**——评测是 MuJoCo 仿真瓶颈，
不是 GPU 瓶颈，拆开是省钱的最大杠杆。

**手稿写的 "8 NVIDIA A100 + FSDP" 是全参数微调才需要的配置。** 你做的是 LoRA PEFT，
单张 A100 80GB 即可。论文的实验设置必须按真实跑的写。

| 阶段 | 训练 runs | 备注 |
|---|---|---|
| Gate 0 | 4 | |
| E1 | 15 | Spatial only |
| E2 | 9 | Spatial 复用 |
| E4 | 3 | |
| E6 | 6–18 | 可先 1 seed 探路 |
| E3 / E5 / E7 / E8 | 0–2 | 纯推理或复用 checkpoint |
| **合计** | **≈ 37–51 runs** | |

单 run 成本需要你们自己先用 Gate 0 的第一个 run 实测标定（我给的任何估计都不如你们跑一次准）。
**Gate 0 的第一个 run 跑完后，把实测墙钟时间填进下面这条命令，它会算出分项预算和三档方案：**

```bash
python scripts/estimate_cost.py --train-hours <实测> --eval-hours <实测> \
       --train-rate <A100 $/hr> --eval-rate <4090 $/hr>
```

若总预算不够，**砍掉的顺序**是：E6 的 seed 数 → E4 → E2 的 Object/Goal 两个套件 → E1 的 M4。
**Gate 0、E1 的 M1/M2、E3、E5 不可砍**，它们分别对应可信度、混淆隔离、H3、H1。

---

## 5. 时间线（以获得算力之日为 T0）

| 时间 | 内容 |
|---|---|
| T0 + 1–2 周 | 环境搭建 + Gate 0 基线复现（闸门） |
| T0 + 3–4 周 | E3 延迟头对头 → **决定论文是不是效率论文** |
| T0 + 4–8 周 | E1 消融阶梯 + E8 |
| T0 + 6–10 周 | E5 LIBERO-Clutter → **决定主假设是否成立** |
| T0 + 8–12 周 | E2 主表 + E6 + E7 |
| T0 + 12–16 周 | 按真实结果重写论文、重画图、投稿 |

---

## 6. 无论结果如何都必须从论文中移除的内容

1. 全部真机章节与 Table 7.7（RT-2-X 不可得，见 §0.3）。
2. 一切 "zero-shot sim-to-real" 表述。
3. Table 3b 中所有 `[EST-LIT]` 数字。
4. Figure 3 的 31.4% / 87.2%。
5. Table 3 中的 Model 1（ViT-Base + 3 层 CNN 稻草人）。
6. Table 3 的 Params 列现值（78.5M–151.2M）——与 Llama-2-7B + DINOv2-L(300M) + SAM ViT-H(636M)
   差两个数量级。改为明确区分 **trainable params** 与 **total params** 两列。
7. "DFAF 替换 Llama 前三层的 cross-attention"（v7 已改，确认 LaTeX 里也改掉）。
8. v6 遗留的无源数字（Spatial 87.2 / Object 90.4 / 30-trial / 660 rollouts / 75.2% /
   分项 78.4-72.1-74.5-76.0-75.2）。

## 7. 必须补上的引用

现稿的核心机制是"文本引导的视觉 token 剪枝 + 门控"，这条线已有大量工作，现稿零引用零对比：

- **Token 剪枝/合并**：FastV、LLaVA-PruMerge、SparseVLM、ToMe、Perceiver Resampler
- **近期 VLA**：π0、OpenVLA-OFT、RDT-1B、SpatialVLA、TraceVLA、CogACT、GR00T N1

Related Work 现在引的 FPN / PANet / Swin 在 VLA 语境下已不构成相关工作，建议整段重写。

---

## 8. 给合作者的一句话

发给涛哥和 v7 作者时，核心信息是一句：

> 稿子里的结果表没有 run 支撑，所以本轮不投 ICLR，先按本协议把实验从 Gate 0 跑起来；
> 在 `runs/` 里能回指到具体目录的数字，才允许进表。
