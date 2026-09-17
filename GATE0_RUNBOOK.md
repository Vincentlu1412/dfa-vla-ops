# Gate 0 操作手册

目标：**用官方 OpenVLA 在四个 LIBERO 套件上复现 84.7 / 88.4 / 79.2 / 53.7。**

这一步跑通之前不要碰 DFA-VLA。它不是为了拿 OpenVLA 的分数，是为了证明你的实验台子是准的。

---

## 阶段 1 — 开 pod 之前（本机，约 30 分钟）

1. **RunPod 上先选定一个数据中心区**，之后所有 pod 都开在这个区。
   Network Volume 绑定区域，换区就挂不上。
2. **创建 Network Volume，300–500 GB。**
   估算：OpenVLA checkpoint bf16 ≈ 14 GB，LIBERO RLDS 数据集几十 GB，
   4 个 LoRA adapter 各几百 MB（LoRA 很小），rollout 视频按需。
3. **申请 HuggingFace token**（要下 `openvla/openvla-7b`），存好。
4. 读一遍 `RUNPOD_PLAN.md` §2 的分级用卡表。

## 阶段 2 — 起 pod、装环境（约半天）

**卡型：A100 80GB。** 先用 On-Demand（不要 Spot），Gate 0 是标定跑，
被抢占会让你误判单 run 时长。

```bash
# pod 里
cd /workspace && mkdir -p repos && cd repos
git clone https://github.com/Vincentlu1412/dfa-vla-ops.git
bash dfa-vla-ops/scripts/runpod_setup.sh
```

脚本跑完会在 `/workspace/runs/pod_meta.json` 留下 GPU 型号、driver、
各仓库 commit hash。**这个文件要留着**，是 run log 的一部分。

**必须确认的两件事**（脚本末尾会打印）：
- `nvidia-smi` 认到 A100 80GB
- 渲染自检通过。不通过就先解决，别往下走——否则每一次 rollout 都会因为
  GL context 报错而失败，而报错长得很像策略的 bug。

## 阶段 3 — 数据（最容易出错的一步）

> **这是复现失败的头号原因。**
>
> OpenVLA 的 LIBERO 结果**不是**在原版 LIBERO 数据上训的。他们对数据做了处理
> （剔除失败演示、重新渲染），并单独发布了 RLDS 格式的数据集。
> **用原版 LIBERO 数据训，永远到不了 84.7。**

1. 去 OpenVLA 仓库的 LIBERO 章节，找到他们发布的 RLDS 数据集
   （HuggingFace 上的 `modified_libero_rlds` 一类），下到 `/workspace/datasets/`。
2. 确认四个套件的数据集名。注意命名：
   **LIBERO-Long 在代码里叫 `libero_10`**，不叫 `libero_long`。

   | 论文里的名字 | 代码里的名字 |
   |---|---|
   | LIBERO-Spatial | `libero_spatial` |
   | LIBERO-Object | `libero_object` |
   | LIBERO-Goal | `libero_goal` |
   | **LIBERO-Long** | **`libero_10`** |

3. 校验下载完整性（文件数、总大小对得上）。

## 阶段 4 — 训练（先只跑 libero_spatial）

**只跑一个套件。** 目的是标定单 run 时长和验证流程，不是一次跑完四个。

```bash
tmux new -s gate0_spatial
cd /workspace/repos/openvla
```

命令的形状大致如下，**但每个 flag 的准确拼写以仓库 README 的 LIBERO 微调章节为准**
（不要照抄我这里的参数名，先对一遍）：

```bash
torchrun --standalone --nnodes 1 --nproc-per-node 1 vla-scripts/finetune.py \
  --vla_path openvla/openvla-7b \
  --data_root_dir /workspace/datasets/modified_libero_rlds \
  --dataset_name libero_spatial_no_noops \
  --run_root_dir /workspace/runs/gate0/libero_spatial \
  --lora_rank 32 \
  --batch_size <按 80GB 调> \
  --grad_accumulation_steps <配合 batch 凑到官方的有效 batch> \
  --learning_rate 5e-4 \
  --image_aug True \
  --save_steps 5000
```

**要记录下来的**（这些决定你能不能复现，也决定论文怎么写）：
- 官方配方的**有效 batch size**（batch × grad_accum × GPU 数）和总步数。
  你用 1 张卡，就要靠 grad_accum 把有效 batch 凑到和官方一致，否则不可比。
- `--image_aug` 的取值。**这个值必须和评测时的 crop 设置配套**，见阶段 5。
- 开始时间、结束时间（这是你要报给我的单 run 墙钟时长）。

跑起来之后先看前 200 步的 loss 有没有正常下降，正常了再 `Ctrl+B D` 挂起去做别的。

## 阶段 5 — 评测

```bash
cd /workspace/repos/openvla
python experiments/robot/libero/run_libero_eval.py \
  --pretrained_checkpoint /workspace/runs/gate0/libero_spatial/<ckpt> \
  --task_suite_name libero_spatial \
  --num_trials_per_task 50 \
  --center_crop True
```

**`--center_crop` 必须和训练时的 `--image_aug` 配套。**
训练开了 aug 而评测不开 center crop（或反过来），成功率会掉十几个点，
而且看起来像"方法不行"。这是 OpenVLA 复现最常见的第二个坑。

- 10 tasks × 50 episodes = **500 rollouts**，和论文协议一致。
- 评测建议换到便宜卡的 pod 上跑（4090/A40），它是仿真瓶颈不是 GPU 瓶颈。
  但 Gate 0 这一次可以就在 A100 上跑完，省得来回搬 checkpoint。

## 阶段 6 — 判定

| 结果 | 动作 |
|---|---|
| **82.7 – 86.7%**（84.7 ±2） | **通过**。去阶段 7 |
| 明显偏低 | **停下来排查**，不要往下走。排查顺序见下 |
| 明显偏高 | 也要停。多半是 success 判定或 episode 上限设错了 |

**排查顺序**（按概率从高到低）：

1. **数据集用错了**——用了原版 LIBERO 而不是 OpenVLA 处理过的版本。最常见。
2. **`image_aug` / `center_crop` 不配套**。第二常见。
3. **有效 batch size 和官方不一致**（单卡忘了用 grad_accum 补）。
4. **训练步数不足**。先确认官方配方跑多少步。
5. **`libero_10` 和 `libero_long` 名字混淆**，训了 A 评了 B。
6. 动作反归一化、episode 步数上限、success 判定阈值。

## 阶段 7 — 标定预算，然后跑完剩下三个套件

```bash
# 在本机 dfa-vla-ops 目录
python scripts/estimate_cost.py \
  --train-hours <阶段4实测> --eval-hours <阶段5实测> \
  --train-rate <A100 $/hr> --eval-rate <4090 $/hr>
```

拿到真实预算后，再决定四个套件是全跑还是先跑两个。
然后把 `libero_object` / `libero_goal` / `libero_10` 补齐。

## 每个 run 必须留下的东西

```
/workspace/runs/gate0/<suite>/
├── meta.json         # GPU 型号、driver、各仓库 commit、命令行原文
├── config.yaml       # 完整超参
├── train.log
├── rollouts.jsonl    # 500 条逐条记录：task_id, episode, success, steps
└── metrics.json      # 汇总成功率
```

**`rollouts.jsonl` 是关键。** 只存一个汇总成功率，将来算置信区间、
做 clutter 对比、查失败模式都得重跑。逐条记下来，一次跑完终身受用。

**定期把 `/workspace/runs` 同步到 RunPod 之外。** 网络卷销毁 = 回到原点。

---

## 跑完报给我这五个数

1. `libero_spatial` 的成功率（以及是否落在 84.7 ±2）
2. 单 run 训练墙钟时长
3. 500 rollouts 评测墙钟时长
4. 实际用的有效 batch size 和总步数
5. `pod_meta.json` 的内容

有了这五个，我就能把预算、时间线和 E1 的消融阶梯按真数重排。
