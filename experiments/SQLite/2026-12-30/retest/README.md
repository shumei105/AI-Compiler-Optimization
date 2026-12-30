# SQLite V9.6 鸿蒙真机复测

本包是 V9.5 构建 d9a89f8da80c 的采集补丁。沿用签名工程 SQLiteBench94、SQLite 3.50.4、2019 年 10 月的 262,144 行数据和六个已编译的 ARM64 库。安装时检查电脑工程内六个库和数据库的 SHA-256。运行时检查构建号、方案、启动令牌、相邻进程 PID 和四条 SQL 的返回行列及全部值。手机上的既有数据库缓存按文件名和长度复用，未重新计算手机缓存的哈希。

## 安装和预检

1. 关闭 DevEco 正运行的应用并保存编辑。把 ZIP 解压到 `D:\AI-Compiler`，检查下面的目录直接含有 install.py。保留 V9.5 和原工程。使用原有 Python 3.10+，无需安装 Python 包。

```powershell
cd D:\AI-Compiler\SQLite_HarmonyOS_V96
python install.py
```

默认工程为 `D:\AI-Compiler\SQLiteBench94`。路径不同时在 install.py 后加 `--project "完整工程路径"`。可先用 `python install.py --check-only`。如报 Different binary 或 Expected build，确认选择的是原 V9.5 工程。不要修改 locked.json 绕过校验。安装仅备份和更新 Index.ets、napi_init.cpp，原签名、EntryAbility、数据库和 SQLite 动态库保留。备份在本目录 backup 下，请保留。

2. 看到 INSTALL PASS 后，回到 DevEco Studio 打开原 SQLiteBench94，执行“构建 → 重新构建项目”，用绿色运行按钮将 entry 安装到原手机。确认屏幕含有 V9.6、d9a89f8da80c 和六个按钮。不要点按钮，不要附加调试器。保持手机亮屏解锁、USB 连接稳定、亮度和性能模式一致。关闭其他重负载，固定手机放置环境，避免测试中改变充电状态。

3. 回到 V96 目录，用六次新进程启动检查链路。预检结果单独打包，不计入正式轮次。

```powershell
python run.py --check
```

若找不到 hdc，可在每次运行时加 `--hdc "D:\DevEco Studio\sdk\default\openharmony\toolchains\hdc.exe"` 并按实际路径修改。多台手机用 `--device 设备标识`。出现 No SQL96_OK 时先检查手机版本与亮屏状态，再尝试 Run entry。此脚本会关闭并重启 com.example.sqlitebench94，其他应用不受脚本控制。

**看末尾 Coverage。** 数字是有数据的启动次数，预检各项满覆盖为 6，正式复测为 216。complete 仅表示测量轮次齐全。若核心或频率为 0，或必须有 CPU 温度而该项为 0，先保留 results 里的 check ZIP，用于判断可用接口和时间对齐。传感器缺失不会被填成零，也不会导致自动丢弃慢样本。

| 字段 | 含义 |
|---|---|
| worker_core | 至少一次执行期间的工作线程核心采样，不含首尾 |
| worker_freq | 至少一次该核心的频率读数，包含时间邻近匹配 |
| direct_worker_freq | 至少一次原生观察线程直接读取工作核心频率 |
| hdc_freq_in_window | 至少一次完整落在本次原生调用窗口内的任意核心频率快照 |
| battery_temp、thermal_level | 前后都有电池温度、前后都有系统热等级 |
| any_zone | 启动期间有可读热区，可能只含电池或其他传感器 |
| cpu_temp_in_window | 窗口内传感器名含 CPU 且原始值适合按毫摄氏度换算 |

## 正式复测

待手机回到接近预检前温度后，在同一个 V96 目录运行。

```powershell
python run.py
```

等价参数为 `python run.py --batches 6 --cooldown 120 --pause 2 --seed 96`。每个方案预热一次，随后 6 批 × 6 轮 × 6 方案，共 216 次计分，每个方案 36 次。批间静置 120 秒，批内轮间 2 秒。按批随机化 Williams 平衡顺序，每批每个方案在六个位置各一次，每个有序相邻方案对在轮内各一次。每次启动只运行一个方案。冷却是固定等待，不能保证温度恢复。

断连默认整轮重试一次。Ctrl+C 后运行原命令，从完整轮次继续并重新预热。若在批边界恢复会先冷却。每轮写一个断点，批末、正常结束或可捕获的中断时更新 ZIP。预热和失败的残轮单独存档，均不进统计。遇到结果错误、构建不符或设备变化时停止。可加 `--timeout 90 --retries 2`。再次运行已完成的原命令只重新导出。需要独立实验可改 `--seed 97`。运行期间请勿用 Excel 占用结果文件。

默认正式结果为 `results\SQLite96_d9a89f8da80c_s96.zip`。上传这个文件即可，不需要上传工程、签名或数据库。结果包含设备标识的哈希、库哈希、逐轮原始记录和汇总。需要恢复 V9.5 时在 V96 目录运行 `python install.py --restore`，如有自定义工程路径请带同一 --project 参数，再重新构建并运行 entry。

## 比较口径

| 方案 | 变更模块 | 主要动作 |
|---|---|---|
| O2、O3 | 全库 | 原始直接编译对照 |
| P15 | vdbe | 调用点拆分、关联条件传播、死位消除 |
| P26 | vdbesort | 提前内联、跨过程常量传播、全局死代码消除 |
| P23 | vdbe | MemorySSA 早期冗余消除、无效存储和死位消除 |
| P21 | vdbesort | 公共表达式上提与下沉、无效存储消除 |

具体 Pass 顺序在 locked.json。主要比较为 P15 对 O3，其余候选用于探索，同时给出相对 O2 的结果。四个候选基于原 IR3 构建流程，本轮没有加入 IR3。比较反映最终二进制的差异，不能单独归因给某条 Pass。

- raw.csv 每次启动一行。total_ms 为首行查询（含打开数据库）、索引、分组排序和关联查询四段原始计时之和。dlopen、原生包围窗口 wrapper_ms 和工作线程 CPU 时间单列。传感器和线程可能带来额外扰动，优先比较本轮同批的结果。
- summary.csv 给出总耗时中位数、P95 和配对结果。每轮计算 100 × (1 − 方案耗时 / 同轮对照耗时)，再取中位数，正数代表省时。wins 统计严格更快的轮数。完成至少四整批后按批有放回抽样 4000 次，给出描述性 95% 区间，批数较少且未做多重校正。by_batch.csv 用于检查收益是否随批次变化。
- worker_cores.csv 包含首尾，以及每约 40 ms 一次、最多 48 次的中间采样。读工作线程自己的 stat 中最近运行 CPU 字段。核心编号是逻辑 CPU，不推断大小核。若只取得首尾，不能据此推断全程。核心计数和相邻样本变化次数不等于精确驻留时间或全部迁移次数。观察线程不绑定 CPU。
- frequencies.csv 记录 hdc 各核心快照，worker_cores.csv 内另存原生采样或邻近匹配结果。优先 cpuinfo_cur_freq，其次 scaling_cur_freq，单位 kHz。后者可能是调频请求值。native 表示按工作核心编号在应用内读取，near 表示同一逻辑核心在原生窗口内的最近 hdc 快照，以快照中点和采样点相差不超过 100 ms 为限。match_delta_ms 记录时间差。多个点可匹配同一快照。频率不能当作精确瞬时频率。
- temperatures.csv 记录可读取的热区名、原始读数和按毫摄氏度换算的参考值。优先读系统节点，并尝试 ThermalService 补充。只有名称含 cpu（忽略大小写）的传感器进入 CPU 标记列，传感器位置与单位仍需结合设备核实。SoC、机身、电池和系统热等级分别保留原含义。电池温度来自 batteryInfo，系统热等级来自 thermal.getLevel()，在原生任务前后各读取一次，写入 raw.csv。
- 频率和热区的时间用手机启动时钟对齐，in_wrapper=1 表示整次快照落在原生调用窗口内。窗口含校验等少量额外工作。无法对齐的快照只存原始值。系统拒绝读取时仍保留其他可用项。脚本只用现有应用和 hdc 权限，无需 root，不调整频率、绑核或修改系统温控。
