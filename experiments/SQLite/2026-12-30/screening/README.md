# SQLite V9.5｜在 Mate 60 Pro 上筛选 LLVM Pass

现有工程为 SQLiteBench94，包名 com.example.sqlitebench94。V9.5 使用同一签名、同一 SQLite 3.50.4 源码、同一 262,144 行数据库和相同的四条 SQL。包内含源码、预生成数据库、Python 脚本、ArkTS 页面与原生桥接层。只依赖 Python 3.10+ 标准库和已装的鸿蒙 SDK。保留原 V9.4 目录。

## 从已有工程开始

1. 解压到 D:\AI-Compiler，确保新目录内直接看到 build.py。停止 DevEco 中正在运行的应用，保存并关闭编辑中的工程文件，关闭打开了 Pass_Catalog.csv 的 Excel。不要把本包覆盖到旧脚本目录。用 PowerShell 执行下列命令。

```powershell
cd D:\AI-Compiler\SQLite_HarmonyOS_V95
python build.py --jobs 4
```

2. 构建自动探测 Pass、检查数据库哈希、编译四组对照和候选并去重。出现 INSTALL PASS 后，在 DevEco Studio 打开原 D:\AI-Compiler\SQLiteBench94，执行 Rebuild Project，再 Run entry 安装。核对手机页面显示 V9.5、构建号与电脑输出相同。页面只有四个对照按钮，候选由电脑下发，无需手动点击。保持 USB 授权、手机亮屏解锁，避免调试器和其它负载。

3. 先验证首批方案。pilot 包含四个对照和优先的八个候选，依次做未计分检查和两轮计时，最多启动 36 次。仅检查链路，样本不用于排序晋级。

```powershell
python run.py --stage pilot
```

4. 建议分三次运行，阶段之间让设备回到接近初始温度。无需再编译、签名或安装。若愿意连续跑，用最后一条 all 命令代替三条分阶段命令。

```powershell
python run.py --stage screen
python run.py --stage refine
python run.py --stage confirm
```

```powershell
python run.py --stage all --cooldown 120
```

5. 每个阶段成功后在 results 目录下更新 SQLite95_构建号_s42.zip。最终包包含三个阶段、首批试跑（如有）、构建与设备摘要、排程、逐条记录、复测对象和结果。请回传最后的 ZIP。它不包含签名或数据库，若存在异常，诊断文件可能带本机路径。

### 参数与中断

- 默认 SDK 为 D:\DevEco Studio\sdk\default\openharmony\native，默认项目为 D:\AI-Compiler\SQLiteBench94。非默认位置可分别给 build.py 加 --ndk 和 --project，给 run.py 加 --hdc 指向 hdc.exe。可用 --device 指定唯一一台真机。
- 构建会对现有模板文件做备份，更新 5 个桥接或页面文件、一个配置文件、数据库资源与 libsql95_*.so。旧 V9.4 库和原工程签名保留。builds 下保留每次构建、目标哈希和备份。需要回退最近一次部署时执行 `python install.py --restore`，然后在 DevEco 重新构建、运行。若已手工更改文件，回退工具会先停止。不要删除 builds 和 latest_build.txt。
- 只探测语法可执行 `python build.py --probe-only`。编译后用 `python run.py --list` 查看实际方案。内存紧张可改用 --jobs 2。最后一组只剩部分候选时，仍保留四组对照。目标相同的候选只留一份。对照保留并在 libraries.csv 标注完全相同的对照。
- 暂停可用 Ctrl+C。保持构建、手机、种子、参数不变，直接重复运行命令。结果以完整区组为断点，未配齐的样本单独留档，不进统计。每次恢复会重新检查当前待测方案。通信超时默认 60 秒，自动重试整个区组一次。可加 --timeout 90 --retries 2。设备锁屏、USB 中断时先恢复连接。遇到 SQL 结果不一致、装错库或构建号不符时立即停止，避免错误结果进入排名。
- 若某个方案触发可重复的失败，保留原错误，核实后可执行 `python run.py --stage screen --exclude P35 --seed 43`，后续阶段也带相同的排除清单和种子。此例中的编号仅示范用法。更换种子会创建独立结果，不能用来挑选有利的批次。
- 同一构建、种子的已结束阶段再次执行会直接读取现有结果。独立重测可换 --seed。只比较某些已编译方案可执行 `python run.py --stage manual --plans P04 P17 P26 P49 --rounds 32 --seed 101`。自动带上四个对照。不在列表的编号请替换。每组建议最多 8 个候选。手动测试不计入自动晋级。
- 跨数据复测时，先保存原来的结果 ZIP 和 confirm/schedule.json。再用 `python build.py --csv "D:\Data\2019-Nov.csv" --skip 0 --jobs 4` 生成另一套 262,144 行数据库，重新构建安装。将已冻结的候选编号带入 manual 命令进行独立验证，不重新筛选。

## 为什么这样选

V9.4 在 Mate 60 Pro 上，O3 总耗时中位数 395.209 ms，32 轮中 29 轮快于 O2，动态库增大 5.60%。O3 每轮的关联聚合加分组排序占总时间的比例，中位数约 97.23%。优先挑战 O3，同时寻找接近 O3 且更小的构建。V9.3 Kaggle 的函数采样用于提出模块假设，手机上只测过 SQL 阶段，尚未采集逐函数热点。

四个对照为 O2 和 O3 全库直接编译，以及 IR2 和 IR3。后两组对 10 个热点使用独立 IR 流程，分别执行 default<O2> 或 default<O3>，其余 91 个模块直接按对应级别编译。10 个模块为 btree、vdbe、vdbesort、pcache1、vdbeaux、util、vdbemem、func、pager 和 pcache。

阅读 Pass_Catalog.csv 的每一行时，先按“基底”设置各模块，再仅替换“覆盖模块及执行顺序”列中的模块。函数、循环和 CGSCC 的括号表示对应的 LLVM Pass 管理器。多个模块之间使用竖线分隔，逗号顺序即执行顺序。plans.json 含机器可读配置，catalog.py 是生成来源。显式 Pass 名计数去掉管理器、default 管线及参数变体。

| 候选范围 | 目的 | 重点机制 |
|---|---|---|
| P01–08 | 定位 O3 收益和体积成本 | 对关键模块混合使用 O2、O3、Os |
| P09–16 | 解释器和 B 树分支 | 范围传播、约束消除、跳转穿透、冷热路径分离 |
| P17–24 | 访存冗余 | MemorySSA、加载与存储移动、值编号、死存储消除 |
| P25–32 | 函数之间的调用开销 | 参数提升、不同内联时机、常量传播、函数特化 |
| P33–40 | 排序和解码循环 | 循环旋转、外提、展开、预取、向量化 |
| P41–48 | 整数运算和代码大小 | 位运算、地址分解、强度削减、常量提升、函数合并 |
| P49–56 | 多模块配合 | 将单模块假设组合到互不重叠的模块 |

优先试跑三热点 O3、十热点 O3、解释器范围传播、B 树 MemorySSA、排序器先行内联、排序循环旋转、关联访存组合、排序比较与整数解码组合。被去重或不兼容时由其他可用候选补足。该优先级是基于历史数据制定的实验假设，收益取决于新一轮真机结果。

### 计时与筛选规则

| 阶段 | 候选 | 每个候选正式轮数 | 满额时正式启动次数 |
|---|---:|---:|---:|
| screen | 56 | 4 | 336 |
| refine | 8 | 12 | 144 |
| confirm | 4 | 32 | 256 |

每个区组最多 8 个候选加 4 个对照，按轮打乱区组并轮换组内位置。每次新进程只加载一份库，查询后检查列数、行数与全部整数值。未中断且候选均可用时，三阶段共 736 次计时和 80 次未计分检查，不含 pilot。每次总耗时包括开库与首行、索引、分组排序及关联聚合，不包含进程启动、库加载、结果核对或 hdc 通信。异常慢样本保留。每次重连后可从 sessions 下的记录追溯区组和尝试次数。

- 每个阶段先与同一区组的 O3 配对，以 100 × (1 − 候选时间 / O3 时间) 的中位数从高到低排序。正值更快。相同时先比较胜出轮数，再选更小的库。进前八或前四不代表优于 O3。
- confirm 把 refine 的第一名预先指定为主候选，另外三个作为探索。主候选以独立 32 轮相对 O3 的配对区间为主，另看 IR3、O2、P95、库大小和代码段。若只有 IR3 比较有利，不能声称快于直接 O3。自定义 IR 方案与 IR3 的比较更能反映额外 Pass 的贡献。
- summary.csv 中 paired_vs_O3_pct 为同区组配对降幅，median_vs_O3_pct 是双方各取中位数后计算，wins_vs_O3 为胜出次数。筛选阶段总体对照涵盖多个区组，候选仅与同组对照配对。lo95_O3 和 hi95_O3 是按区组重采样 5,000 次的参考区间，至少 12 个样本才给出。P95 使用最近秩。少轮初筛中 P95 可能就是最大值。筛选和复测使用同一数据窗口，无法据此推断跨数据集收益。

## 包内验证

在 Linux x86-64、Clang/LLVM 15.0.6 上，42 条 IR 管线通过解析，60 组目标文件组合互异。四组对照与 56 组候选均在随包数据库上通过四条查询的逐值校验。另做 ARM64 OHOS 目标的无系统头语法探测，使用本地原生库和模拟 hdc 进行试跑，并用模拟计时验证三阶段、断点恢复和回退。主机测试速度不能作为 Mate 60 Pro 的结果。当前环境未执行华为 SDK 签名部署或新方案真机测速。鸿蒙 LLVM 15.0.4 的实际可用集合见构建输出。

SQLite 源码保留原有声明。随包数据库由 Michael Kechinov 的 eCommerce Events History in Cosmetics Shop 公开数据（REES46）重建，2019-Oct.csv 跳过 720,896 行后的 262,144 条。与 V9.4 的数据库 SHA-256 一致。数据来源见 https://www.kaggle.com/datasets/mkechinov/ecommerce-events-history-in-cosmetics-shop 。
