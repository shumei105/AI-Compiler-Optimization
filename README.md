# AI 辅助编译优化

[项目总览](AI-Compiler-Optimization/README.md) · [实验记录](AI-Compiler-Optimization/docs/EXPERIMENTS.md) · [复核方法](AI-Compiler-Optimization/docs/REPRODUCE.md)

## SQLite 在 HarmonyOS 上的表现

2026-12-29 在 Mate 60 Pro 上完成 32 轮配对测试，四个版本均通过查询结果校验。O3 在 29 轮快于 O2，总耗时中位数降低 3.21%，动态库增大 5.60%。两个从 Kaggle 选出的自定义方案均未显示出相对 O2 的稳定提速。

| 方案 | 耗时中位数 ms | P95 ms | 动态库 B |
|---|---:|---:|---:|
| O2 | 408.305 | 437.237 | 811,456 |
| O3 | **395.209** | **409.062** | 856,928 |
| 虚拟机与排序优化（C045） | 409.816 | 421.806 | 811,736 |
| 五模块联合优化（C048，split16） | 407.823 | 436.680 | 811,848 |

[查看完整报告与 Pass 组合](AI-Compiler-Optimization/experiments/sqlite/v9.4/harmonyos-mate60pro-20261229/README.md) · [逐轮计时](AI-Compiler-Optimization/experiments/sqlite/v9.4/harmonyos-mate60pro-20261229/raw.csv) · [各模块实际执行的 Pass](AI-Compiler-Optimization/pass_configs/sqlite_v94_harmonyos.csv)
