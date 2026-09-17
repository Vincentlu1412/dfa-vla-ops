#!/usr/bin/env python
"""RunPod 成本估算 —— 内置 EXPERIMENT_PROTOCOL.md 的 run 矩阵。

用法（跑完 Gate 0 第一个 run 之后，用实测值）：

    python scripts/estimate_cost.py --train-hours 14 --eval-hours 3 \\
           --train-rate 1.89 --eval-rate 0.44

费率填 RunPod 控制台当前价格。不要用任何二手价格——GPU 定价变动频繁。
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass


@dataclass(frozen=True)
class Stage:
    key: str
    name: str
    train_runs: int          # 需要训练的 run 数
    eval_passes: int         # 评测轮数（1 轮 = 1 个配置 × 1 套件 × 500 rollouts）
    cuttable: int            # 0 = 不可砍；数字越大越先砍
    note: str


# 与 EXPERIMENT_PROTOCOL.md §3 保持一致。改协议时同步改这里。
STAGES: list[Stage] = [
    Stage("gate0", "Gate 0 基线复现",        4,  4, 0, "4 suites × 1 seed；闸门"),
    Stage("e3",    "E3 端到端延迟",           0,  0, 0, "纯推理，机时可忽略；先做"),
    Stage("e1",    "E1 消融阶梯 M1–M5",      15, 15, 4, "Spatial only；M1/M2 不可砍"),
    Stage("e8",    "E8 crop vs RoIAlign",     3,  3, 3, "§3.1 论证的唯一支撑"),
    Stage("e5",    "E5 LIBERO-Clutter",       0, 24, 0, "纯评测：2 策略 × 4 个 n × 3 seeds"),
    Stage("e2",    "E2 主表四套件",            9, 12, 2, "Spatial 复用 E1"),
    Stage("e6",    "E6 Top-K 曲线",           6,  6, 1, "先 1 seed 探路"),
    Stage("e4",    "E4 分割 backbone",         3,  3, 3, "MobileSAM 训练 3 seeds"),
    Stage("e7",    "E7 注意力质量",            0,  2, 2, "≥100 个 clutter episode"),
]


def cost(stages: list[Stage], th: float, eh: float,
         tr: float, er: float) -> tuple[float, float, float]:
    t = sum(s.train_runs for s in stages) * th * tr
    e = sum(s.eval_passes for s in stages) * eh * er
    return t, e, t + e


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--train-hours", type=float, required=True,
                    help="单次训练 run 的实测墙钟小时数（Gate 0 测得）")
    ap.add_argument("--eval-hours", type=float, required=True,
                    help="单轮 500-rollout 评测的实测墙钟小时数")
    ap.add_argument("--train-rate", type=float, required=True,
                    help="训练卡 $/hr（如 A100 80GB）")
    ap.add_argument("--eval-rate", type=float, required=True,
                    help="评测卡 $/hr（如 RTX 4090）")
    ap.add_argument("--volume-gb", type=float, default=400.0)
    ap.add_argument("--volume-rate", type=float, default=0.07,
                    help="$/GB/月，按控制台实际填")
    ap.add_argument("--months", type=float, default=4.0)
    args = ap.parse_args()

    th, eh = args.train_hours, args.eval_hours
    tr, er = args.train_rate, args.eval_rate

    print(f"\n单 run 训练 {th:.1f} h @ ${tr:.2f}/hr   |   "
          f"单轮评测 {eh:.1f} h @ ${er:.2f}/hr\n")
    print(f"{'阶段':<24} {'训练':>5} {'评测':>5} {'训练$':>9} {'评测$':>9} {'小计$':>9}")
    print("-" * 68)

    for s in STAGES:
        t = s.train_runs * th * tr
        e = s.eval_passes * eh * er
        print(f"{s.name:<24} {s.train_runs:>5} {s.eval_passes:>5} "
              f"{t:>9.0f} {e:>9.0f} {t + e:>9.0f}")

    t_all, e_all, total = cost(STAGES, th, eh, tr, er)
    vol = args.volume_gb * args.volume_rate * args.months

    print("-" * 68)
    print(f"{'GPU 合计':<24} {sum(s.train_runs for s in STAGES):>5} "
          f"{sum(s.eval_passes for s in STAGES):>5} "
          f"{t_all:>9.0f} {e_all:>9.0f} {total:>9.0f}")
    print(f"{'网络卷 (' + f'{args.volume_gb:.0f}GB × {args.months:.0f}mo' + ')':<24} "
          f"{'':>5} {'':>5} {'':>9} {'':>9} {vol:>9.0f}")
    print(f"{'总计':<24} {'':>5} {'':>5} {'':>9} {'':>9} {total + vol:>9.0f}")

    # ---- 三档方案 ---------------------------------------------------------
    print("\n按可砍顺序的三档方案：\n")
    for label, maxcut in (("完整", 99), ("中档（砍 cuttable≥3）", 2), ("最小可辩护", 0)):
        keep = [s for s in STAGES if s.cuttable <= maxcut]
        _, _, sub = cost(keep, th, eh, tr, er)
        names = ", ".join(s.key for s in keep)
        print(f"  {label:<22} ${sub + vol:>8.0f}   [{names}]")

    print("\n最小可辩护档保留的是 gate0 / e3 / e5 —— 分别对应可信度、H3、H1。")
    print("再往下砍就没有能写进论文的核心结果了。\n")
    print("提醒：评测轮数按『1 配置 × 1 套件 × 500 rollouts』计。若你的评测脚本")
    print("能并行多个 env，实测 --eval-hours 会明显下降，值得先优化再批量跑。")


if __name__ == "__main__":
    main()
