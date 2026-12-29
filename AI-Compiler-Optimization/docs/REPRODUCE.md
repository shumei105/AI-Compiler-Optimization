# 复现说明

## SQLite V9.4 真机结果复核

在仓库根目录用 Python 3.10 或更新版本执行以下命令。

```shell
python AI-Compiler-Optimization/experiments/sqlite/v9.4/harmonyos-mate60pro-20261229/verify.py
```

[复核脚本](../experiments/sqlite/v9.4/harmonyos-mate60pro-20261229/verify.py) 使用已归档的 CSV 和 JSON 核对 32 轮顺序、128 条计时、配对区间与目标文件差异。详见[真机测量条件](../experiments/sqlite/v9.4/harmonyos-mate60pro-20261229/README.md)。跨版本汇总表保留原字段名，带有 `V93_only` 的列仅记录 V9.3。V9.4 的配对降幅和胜出轮数见[本次汇总](../experiments/sqlite/v9.4/harmonyos-mate60pro-20261229/summary.csv)。

## SQLite V9.3

1. 在 Kaggle 创建 CPU Notebook 并导入 notebooks/sqlite/SQLite_V9_3_Hotspot_Search.ipynb。
2. 挂载原有 SQLite LLVM V9.1 环境包（含 101 份 bitcode、Clang/opt/llc 19.1.7）和授权电商数据集（Notebook 中有数据来源链接，默认 2019-Oct.csv）。
3. 检查首个配置单元的 MODE、DATASET、CSV_PATH、HOLDOUT_CSV 和各阶段轮数。正式实验使用 real；smoke 只验证流程。
4. 按单元顺序执行，检查各候选编译和正确性。使用独立输出目录，保留日志。
5. 下载结果包，解压到新 run-id 目录，避免覆盖历史结果。

原始环境包、数据库、原始 CSV、SQLite 源码和工具链不在当前仓库。Notebook 依赖这套外部输入，不是单独 clone 就可复现的完整项目；V9.2 对应 Notebook 本批暂未归档。本地 pilot 使用开发版本，不能假定与最终 Notebook 完全一致。

## Windows 工作方式

在 Windows 通过 Git/PowerShell 管理文件，Kaggle 或已配置的 Linux x86-64 环境负责运行 SQLite V9.3；HarmonyOS 真机部署是另一条实验链路。无需为单纯上传 GitHub 而安装 WSL。

## 新实验提交前核对

- 确认只提交允许归档的内容；检查文件中的凭据、数据权限和路径。
- 使用同轮/块配对，而非把不同机器的时间直接混合。
- 保留原始计时，并记录程序正确性、失败原因和数据摘要。
- 在 README 汇报主要结论，在运行目录保留完整证据。
