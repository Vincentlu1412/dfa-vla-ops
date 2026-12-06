# 科研资产审计（第一阶段，2026-11-19）
当前核实到私有仓库 Vincentlu1412/dfa-vla，默认分支 main。审计尚未覆盖所有历史提交与外部资源，不能称为完整恢复。
本地主要证据位于 artifacts/release_20261112：EXPERIMENT-CATALOG-20261118.csv、EXPERIMENT_LEDGER_20261114.md、submission-receipt-20261116.json，以及 next-experiment-preparation 下的输入完整性、动作与图像校验记录。
原始备份为 full/complete.zip 与 full/unpacked/evidence/dfa-rebuttal-complete-evidence.tgz；保持不变。真实机器人逐试验记录未恢复，用户已说明数据丢失；视频不能替代完整轨迹、控制参数和评分记录。
RunPod 恢复任务 n927sfndcw6s79 本次回查已删除，正在取回导出的结果；删除本身不能证明实验完成。


## 已恢复的轨迹隔离开发数据
本地重新核验发现训练及留出子集各64帧，均有完整NPZ，且文件哈希与manifest一致。固定数据版本为6ce6aaaaabdbe590b1eef5cd29c0d33f14a08551；训练轨迹索引11/17/20/22，留出12/18/25/26，索引和图像哈希无交集。留出manifest明确绑定训练manifest的SHA256。
证据：artifacts/release_20261112/next-experiment-preparation/recovered-subset-split-audit.json。该身份核查依赖固定数据版本及确定的TFDS顺序；不能单靠共享HDF5文件路径判断轨迹相同。
两份子集可以复用于预算匹配机制开发，不必为初步验证重新下载全部数据。它们已经用于历史调试，不能作为全新最终测试集；两个子集均涉及相同四个任务，不能据此声称跨任务泛化或基础预训练无泄漏。


## GitHub只读核查补充
仓库Vincentlu1412/dfa-vla为私有，当前分支列表只有main，主分支HEAD为49145913d95e81973116a4116d6732fda602efbc。最新提交日期为2026-11-12；读取该分支得到8条提交。backup-20261112 Release当前有47个附件，其中0个未返回digest字段。
11月19日恢复实验、11月28日选择敏感性和真实训练短测的结果附件均在Release中，不能把主分支较早的提交时间误认为后续实验未发生。此次仅完成提交及附件元数据清单，不等于逐个下载验证全部附件、全部引用或所有外部仓库已审计。详见 artifacts/release_20261112/next-experiment-preparation/github-repository-read-audit.json。
