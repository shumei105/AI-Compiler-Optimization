# AI-Compiler-Optimization

AI 辅助 LLVM 编译优化实验记录 | AI-Guided LLVM Pass Optimization

本仓库用于跟踪 LLVM Pass 组合搜索、程序正确性、执行性能、代码体积与泛化验证。研究从轻量级 Benchmark 逐步扩展至 ColdBench、鸿蒙真机和真实 SQLite 数据库项目。当前归档重点为 SQLite V9。

## 研究流程

1. 建立 O2、O3 和 IR_O2 三类对照（IR_O2 用于区分前端/IR 编译路径影响）。
2. 基于 LLVM Pass 清单、静态 IR 特征与运行时函数热点提出候选组合。
3. 编译与去重，验证 SQL 查询结果的一致性。
4. 初筛、精测、冻结主候选、独立留出记录复测。
5. 分析中位时延、P95、配对时延降幅及探索性置信区间，保留失败与不确定结论。

V9.3 的候选生成是基于热点和 IR 特征的启发式规则搜索，**不是已训练的机器学习模型或实测 LLM 自主选 Pass**。它为后续 AI 搜索提供数据与基准。200 项清单是候选资源，不表示 V9.3 的所有组合均使用全部 200 项。

## SQLite V9.4 · HarmonyOS 真机

在 Mate 60 Pro 上对相同的 262,144 条事件执行 32 轮配对测试，四种方案全部通过正确性校验。**O3 的总耗时中位数为 395.209 ms**，比 O2 的 408.305 ms 降低 3.21%，动态库增大 5.60%。虚拟机与排序优化（C045）和五模块联合优化（C048，split16）分别为 409.816 ms 和 407.823 ms。两组相对 O2 的配对降幅参考区间都跨零，未观察到稳定提速。

[真机报告与逐模块 Pass](experiments/sqlite/v9.4/harmonyos-mate60pro-20261229/README.md) · [32 轮原始计时](experiments/sqlite/v9.4/harmonyos-mate60pro-20261229/raw.csv) · [实际执行的 Pass 参数](pass_configs/sqlite_v94_harmonyos.csv)

## SQLite V9.2 与 V9.3 · x86-64

SQLite 3.50.4 / LLVM 19.1.7 / x86-64；V9.3 按 65,536 → 131,072 → 262,144 行进行三阶段测试。V9.2 与 V9.3 的数据切片、机器和编译方案不同，不能直接用绝对耗时比较版本收益。

| 实验 | O2 中位耗时 (ms) | 主候选 (ms) | 主候选相对 O2 中位降幅 | 复测结论 |
| --- | ---: | ---: | ---: | --- |
| V9.2 Kaggle（21轮） | 767.093 | 779.671 | -1.640% | INCONCLUSIVE |
| V9.3 本地试跑（21轮） | 367.406 | 369.299 | -0.515% | INCONCLUSIVE |
| V9.3 Kaggle（31轮） | 418.588 | 417.383 | +0.288% | INCONCLUSIVE |

V9.3 Kaggle 有两个探索候选中位耗时分别为 408.751 ms 和 410.180 ms（相对 O2 降幅 2.350%、2.009%），但均不是预冻结的主候选，且不能证明同时稳定超越三个对照。主候选相对 IR_O2 的中位耗时反而增加 1.422%。不要将探索结果写成已证实的泛化加速。

总耗时为开库至首条记录、索引查询、分组排序、多表联接四阶段之和；文件缓存已预热，进程创建、库装载、建库、输出与关库不计时。这不是完整 App 冷启动时延。

## 仓库导航

- [V9.3 Notebook](notebooks/sqlite/SQLite_V9_3_Hotspot_Search.ipynb)
- [SQLite 复测汇总 CSV](experiments/sqlite/confirmation_summary.csv)
- [V9.2 Kaggle 原始实验](experiments/sqlite/v9.2/kaggle-real/)
- [V9.3 Kaggle 原始实验](experiments/sqlite/v9.3/kaggle-real/)
- [V9.3 本地开发试跑](experiments/sqlite/v9.3/local-pilot/)
- [200 Pass 清单](pass_configs/ColdBench_200_Passes.csv)
- [复测候选完整 Pass pipeline](pass_configs/sqlite_confirmed_pipelines.csv)
- [实验归档与结果解释](docs/EXPERIMENTS.md)
- [复现与环境说明](docs/REPRODUCE.md)
- [来源与 SHA-256](docs/source_manifest.csv)

[HarmonyOS 实验索引](harmonyos/README.md) 已收录 SQLite V9.4 真机结果。历史 ColdBench 测试仍待单独归档。

## 数据与代码管理

仅归档获准存放的脚本、配置、统计、正确性记录与少量必要文本。第三方数据、SQLite 原始数据/缓存、LLVM 工具链、bitcode 和编译产物另存，不纳入普通 Git。复现需要用户有权使用的 V9.1 环境包及电商 CSV。仓库不声明统一开源许可；第三方组件遵循各自许可，未经授权不对外公开。

结果与代码按实验版本和运行标识保存；不要覆盖旧结果。每次提交注明实验条件、结论和改动。探索候选的 ID 仅在单次运行内有效，跨运行必须用模块和完整 pipeline 比对。
