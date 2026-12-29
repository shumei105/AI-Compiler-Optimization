SQLite V9.2 | 总耗时单位 ms。total_ms = first_ms + index_ms + group_sort_ms + join_ms。
first_ms 包含开库到首条记录。每轮启动新进程，文件缓存已预热，进程创建、动态库加载、关库与输出不计时。
summary 中阶段值为各自中位数，总耗时为逐轮相加后的中位数。P95 取最近秩，短测尾部易波动。
vs_X_pct = 100 * (1 - 方案总耗时中位数 / X总耗时中位数)，正数代表更快。wins_X 为同轮严格胜出次数。
lo_X 和 hi_X 为同轮配对重采样 1500 次的探索性 95% 区间。短测和单环境数据不能证明跨设备泛化。
IR_O2 用于隔离编译流程的影响。screen 用于筛选，confirm 只复测选定的一个候选。没有复测时不推断收益。
POSITIVE_ON_HOLDOUT 要求留出集相对三个对照的降幅区间下限均为正。INCONCLUSIVE 表示没有同时满足该标准。
builds.csv 中 DUPLICATE 不重复计时。FAILED 排除在排名之外，若中途失败，raw.csv 会保留已完成轮次。
plans.json 与 objects.csv 记录组合、展开后的 Pass、目标文件哈希和编译异常。未启用机器学习搜索。
