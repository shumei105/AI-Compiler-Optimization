# 实验记录

## SQLite V9.4 真机复测（2026-12-29）

用 V9.3 Kaggle 确认阶段的同一数据库和四条 SQL，在 Mate 60 Pro 上复测两个探索候选。32 轮中 O3 取得 24 次第一。相对 O2，O3 的配对降幅中位数为 +3.210%，虚拟机与排序优化为 −0.631%，五模块联合优化为 −0.377%。本轮未单测 IR_O2。五模块方案在 LLVM 15 上将虚拟机辅助模块的优化拆成两次 opt 调用。

[真机报告](../experiments/sqlite/v9.4/harmonyos-mate60pro-20261229/README.md) · [统计与区间](../experiments/sqlite/v9.4/harmonyos-mate60pro-20261229/summary.csv) · [逐模块 Pass](../pass_configs/sqlite_v94_harmonyos.csv)

## V9.2 与 V9.3 真实运行及开发试跑

| 目录 | 来源 | 测试环境 | 定位 |
| --- | --- | --- | --- |
| [v9.2/kaggle-real](../experiments/sqlite/v9.2/kaggle-real/) | CB92_real_ajcoz_qq.zip | Intel Xeon 2.20 GHz | 10 个组合初筛、1 个主候选留出复测 |
| [v9.3/kaggle-real](../experiments/sqlite/v9.3/kaggle-real/) | CB93_54wucl4n_real.zip | AMD EPYC 7B12 | 100→10→3；31 轮复测 |
| [v9.3/local-pilot](../experiments/sqlite/v9.3/local-pilot/) | SQLite_V9_3_Local_Pilot.zip | AMD EPYC 9V74 | 开发试跑；100→10→3；21 轮复测，不是 Kaggle 结果 |

每个目录保留原包全部文本、CSV、JSON 和 C 测试代码，原 ZIP 不重复归档。具体字段定义见各运行 README.txt；源文件哈希见 source_manifest.csv。已经从各 confirm/raw.csv 重新计算并核对 confirm/summary.csv 全部方案的总耗时中位数和 P95。

## V9.3 Kaggle 复测（262,144 行，31 轮）

| 方案 | 角色 | 中位耗时 ms | P95 ms | 相对 O2 中位降幅 | 相对 O2 配对降幅 95% 探索性区间 |
| --- | --- | ---: | ---: | ---: | --- |
| O2 | 基线 | 418.588 | 449.797 | 0 | — |
| O3 | 基线 | 423.588 | 462.667 | -1.195% | -2.9262% ~ 0.7324% |
| IR_O2 | 基线 | 411.530 | 436.783 | +1.686% | 0.1665% ~ 2.7307% |
| btree 标量预处理 + vdbe 冗余/死代码消除 + vdbeaux 跳转简化 (C058) | 冻结主候选 | 417.383 | 440.861 | +0.288% | -0.5912% ~ 2.6098% |
| 五模块混合策略 (C048) | 探索 | 408.751 | 455.405 | +2.350% | -1.6138% ~ 3.0435% |
| vdbe sink + vdbesort 标量预处理 (C045) | 探索 | 410.180 | 438.285 | +2.009% | 0.2129% ~ 3.5528% |

以上全部复测方案 PASS_confirm；总判定 INCONCLUSIVE。主候选相对 O2 配对降幅中位数 +0.5159%，相对 O3 +1.2539%，相对 IR_O2 -1.3075%。三个区间未全部为正。两个探索候选相对 IR_O2 的区间仍跨零。方案编号不能跨运行复用（本地 C048 和 Kaggle C048 是不同组合）。完整 Pass 见 ../pass_configs/sqlite_confirmed_pipelines.csv。

热点采样 3,437 次，其中 2,445 次归因到库内符号；筛选模块为 vdbesort、btree、vdbe、pcache1、vdbeaux。局部试跑和 Kaggle 复测数据库摘要不同，不能混合样本。

## 固定归档规范

每次新实验新增 experiments/benchmark/version/run-id/，保存：
- environment.json：工具链、CPU、数据来源、数据切片、随机种子。
- plans.json、objects.csv：逻辑模块映射、实际 Pass pipeline、哈希、异常。
- builds.csv：编译、去重和正确性结果。
- screen/refine/confirm：原始计时、汇总、查询、随机排程、数据摘要。
- frozen.json、verdict.json：冻结策略和最终结论。
- README.txt：测量范围、统计定义、限制。

后续先在独立数据与机器上复测方向稳定的候选，再推进 AI 候选生成。不可因某个探索候选表现最好就把它改成同一次留出实验的主候选。
