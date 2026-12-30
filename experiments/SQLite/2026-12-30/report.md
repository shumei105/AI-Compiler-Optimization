# SQLite 模块级 LLVM Pass 优化实验报告

实验日期：2026-12-30

## 1. 实验目标

利用 AI 辅助设计与筛选 LLVM Pass 组合，针对 SQLite 核心源码模块进行编译优化，在保证程序正确性的前提下，降低运行耗时，并兼顾代码体积。

## 2. 实验环境

- 测试设备：Huawei Mate60 Pro
- 操作系统：HarmonyOS 6.0
- CPU 架构：aarch64
- 系统 API：26
- 编译工具链：OpenHarmony LLVM Clang 15.0.4
- 测试项目：SQLite 3.50.4
- 数据规模：262,144 条真实业务记录
- 对照方案：LLVM 默认 O2、O3

## 3. 实验规模

- 初测候选方案：56 种
- 有效初测方案：55 种
- 初测有效性能测量：732 次
- 优势自定义方案：4 种
- 复测轮数：36 轮
- 复测有效性能测量：216 次
- 累计有效性能测量：948 次

## 4. 实验结果

正值表示运行耗时下降。

| 优化方案 | 初测相比 O3 | 复测相比 O3 | 复测相比 O2 |
|---|---:|---:|---:|
| 解释器调用点拆分 | 1.26% | 1.42% | 3.54% |
| 排序公共运算上提与下沉 | 0.64% | 1.46% | 3.35% |
| 排序器先行内联 | 0.68% | 0.89% | 3.27% |
| 解释器内存冗余与死位消除 | 0.66% | 0.72% | 2.84% |

解释器调用点拆分方案综合表现最佳，在全部6个复测批次中均取得正向收益，相比 O3 的95%分块置信区间为[0.92%, 1.62%]，P95耗时下降3.16%，动态库体积缩减0.075%。

## 5. 优势 Pass 组合

### 解释器调用点拆分

优化模块：vdbe.c

Pass Pipeline：

`function(sroa,callsite-splitting,correlated-propagation),default<O3>,function(bdce)`

### 排序公共运算上提与下沉

优化模块：vdbesort.c

Pass Pipeline：

`function(mem2reg,gvn-hoist,gvn-sink),default<O3>,function(dse)`

### 排序器先行内联

优化模块：vdbesort.c

Pass Pipeline：

`function(mem2reg),cgscc(inline),ipsccp,default<O3>,globaldce`

### 解释器内存冗余与死位消除

优化模块：vdbe.c

Pass Pipeline：

`function(sroa,early-cse<memssa>,dse,bdce),default<O3>,function(gvn-sink)`

## 6. 实验结论

本次实验通过大规模 Pass 组合探索、优势方案筛选和鸿蒙真机复测，初步验证了模块级自定义 LLVM Pass 组合超越默认 O3 优化策略的可行性。

复测正确性验证全部通过，三个自定义优化方案相对于 O3 的95%分块置信区间均高于零。

## 7. 实验局限

- 缺少独立 IR3 对照组。
- 尚未完成跨数据集泛化验证。
- CPU 实际核心温度采集不完整。
- 尚未验证不同模块优势 Pass 组合的融合收益。

## 8. 下一步计划

开展解释器与排序器的模块级混合 Pass 优化、独立对照及消融实验，并使用不同规模和分布的真实业务数据验证优化方案的泛化能力。