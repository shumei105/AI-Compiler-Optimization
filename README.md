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
## 2026-12-30：SQLite 模块级 Pass 搜索与鸿蒙真机复测

### 实验规模

- 候选编译优化方案：56 种
- 有效初测方案：55 种
- 初测有效性能测量：732 次
- 真机复测：36 轮，共216次有效性能测量
- 累计有效性能测量：948 次

### 主要实验成果

| 优化方案 | 相比 O2 耗时下降 | 相比 O3 耗时下降 |
|---|---:|---:|
| 解释器调用点拆分 | 3.54% | 1.42% |
| 排序公共运算上提与下沉 | 3.35% | 1.46% |
| 排序器先行内联 | 3.27% | 0.89% |
| 解释器内存冗余与死位消除 | 2.84% | 0.72% |

解释器调用点拆分方案综合表现最佳，在全部6个复测批次中均取得正向收益，P95耗时下降3.16%，动态库体积缩减0.075%。

### 实验资料

- [完整实验报告](experiments/SQLite/2026-12-30/report.md)
- [V9.5 初测代码](experiments/SQLite/2026-12-30/screening/scripts/)
- [V9.5 初测结果](experiments/SQLite/2026-12-30/screening/results/)
- [V9.6 复测代码](experiments/SQLite/2026-12-30/retest/scripts/)
- [V9.6 复测结果](experiments/SQLite/2026-12-30/retest/results/)

下一阶段将开展模块级优势 Pass 组合融合、IR3 消融实验及跨数据集泛化验证。