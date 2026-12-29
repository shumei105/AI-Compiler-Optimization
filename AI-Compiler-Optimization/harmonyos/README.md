# HarmonyOS 真机实验

| 实验 | 设备与环境 | 负载 | 结论 |
|---|---|---|---|
| [SQLite V9.4 · 2026-12-29](../experiments/sqlite/v9.4/harmonyos-mate60pro-20261229/README.md) | Mate 60 Pro，API 26，ARM64，LLVM 15.0.4 | 262,144 条事件，32 轮，128 次测量 | O3 在 29 轮快于 O2，两个自定义方案没有稳定胜过 O2 |

[实际 Pass 顺序](../pass_configs/sqlite_v94_harmonyos.csv) · [完整统计](../experiments/sqlite/v9.4/harmonyos-mate60pro-20261229/summary.csv) · [复核方法](../docs/REPRODUCE.md)

此处保留实验索引。测试结果按项目、版本与运行日期存放。仓库未包含设备签名、HAP、SO 和电商数据库。
