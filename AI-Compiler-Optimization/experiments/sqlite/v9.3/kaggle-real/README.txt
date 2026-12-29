V9.3 | 先看 verdict.json、frozen.json 与 confirm/summary.csv。复测前锁定主要候选，其余候选仅用于探索。
screen、refine、confirm 依次使用不同记录。data.json 中 skip 从零开始。profile 使用开头的记录，热点来自独立进程的 O2 采样。
hot_functions.csv 记录 CPU 取样点所在的最终函数，含内联代码，不含调用者累计时间。outside_or_unresolved 无法定位到库内符号，不能记到 SQLite 函数。
ir_modules.csv 与 ir_functions.csv 使用 mem2reg 后的静态计数，calls、loads、stores 是 IR 指令数量，未按运行次数加权。
search_policy.json、objects.csv、plans.json 描述从特征到候选的映射。base 是 default<O2>。真实 Pass 串见 objects.csv。
每个随机块中最多十个候选和三基准各计时一次。total_ms 为四项之和，不含进程启动、库装载、建库、输出和关库。首项包括开库，数据库文件缓存已预热。
paired_X_pct 为逐块 100*(1-时间/X时间) 的中位数，正数更快。median_vs_X_pct 直接比较各组中位数。score_pct 用三基准时间的几何平均代替单个分母。
lo_X 和 hi_X 对配对降幅的中位数按轮重采样 3000 次，为探索性 95% 区间。P95 按最近秩。置信区间仅描述本次会话与输入。
POSITIVE_HOLDOUT 要求主候选三个配对区间下限及三个中位数降幅都为正，只对当前复测成立。INCONCLUSIVE 说明未满足条件。
