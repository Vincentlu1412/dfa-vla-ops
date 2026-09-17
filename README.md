# dfa-vla-ops

内部文档。**不要公开，也不要并进 `dfa-vla`。**

代码仓库：https://github.com/Vincentlu1412/dfa-vla （私有）

| 文件 | 内容 |
|---|---|
| `EXPERIMENT_PROTOCOL.md` | 预注册协议：假设与证伪标准、Gate 0 闸门、E1–E8 规格、必删内容、投稿场地 |
| `METHOD_v2.md` | 方法重新设计的完整理由（含对 v1 方案问题的分析） |
| `RUNPOD_PLAN.md` | RunPod 执行方案：分级用卡、网络卷、spot 续跑、成本模型 |
| `scripts/runpod_setup.sh` | RunPod pod 引导（`/workspace` 布局、HF 缓存落盘、渲染自检） |
| `scripts/estimate_cost.py` | 填入实测单 run 时长 → 分项预算 + 三档方案 |

## 当前状态

**没有任何实验结果。** 手稿（`root.pdf` / v6 / v7）中的全部结果表均无 run 支撑，
在 Gate 0 通过之前不得引用。

## 下一步

1. 开 A100 80GB pod，挂网络卷，跑 `scripts/runpod_setup.sh`
2. Gate 0：复现 OpenVLA 的 LIBERO 结果（目标 84.7 / 88.4 / 79.2 / 53.7，±2 内通过）
3. 记录实测单 run 墙钟时间 → `estimate_cost.py` → 重排预算与优先级
