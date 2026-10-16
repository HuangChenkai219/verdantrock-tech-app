# M2｜独立 Worker 离线验收

日期：2026-10-15。结论：**可运行的隔离Worker核心、持久化日调度、受控常设授权模型与M3应用入口已实现并运行验证；未启用正式联网调度。**

## 1. 实际独立进程闭环

最终代码证据：`data/diagnostics/m2_demo_750c0d62-78d1-45f8-8794-aa5ccf694662.json`；隔离库和各进程日志保留在对应 `data/test_tmp/m2_demo_.../`。此前开发中演示不替代最终范围修复后的结果。

| 验收项 | 实际结果 |
|---|---|
| 独立Worker启动 | Python -m子进程，不依赖员工桌面客户端 |
| 每日规则持久化 | 隔离SQLite worker0001；规则含UTC时区、当地时刻、起始日、skip及grace |
| 实际到期自动触发 | 2026-10-15T12:51:08Z，到期后独立Worker领取；没有通过人工trigger代替此项 |
| 本地业务执行 | 明确选择预拌混凝土与混凝土制品两个行业，复用M1 Router及LeadCollectionService只读观察现有7条真实ACRA候选 |
| 本地增量 | 同一输入再次获准观察为skip_unchanged，没有新增登记记录 |
| 实际中断/重启 | 合成任务在检查点1后终止真实进程PID 26292；租约到期后另一进程恢复到6 |
| 业务步幂等 | 最终唯一提交6，不因重启再次提交前1步 |
| 新企业/人工确认/正式授权 | 0 / 0 / 0 |
| 外部HTTP | 0；没有ACRA、OSM、Google或商业数据请求 |

子进程演示是真实本地进程及定时执行，崩溃任务内容是合成的；不当作真实企业采集。未进行24小时以上持续运行、实际DST跨越、macOS或正式服务安装验收。

## 2. 隔离测试覆盖

最终新增M2用例覆盖：每日到期与防重、并发手动触发及领取、fencing/租约过期、检查点恢复、授权缺失/到期/撤销/范围及权利变化、频率、跨计划共享授权预算原子性、费用、版本锁定、取消/暂停/waiting、协作优雅停止、超时、默认skip/显式coalesce、DST gap/fold、复制权威拒绝、真实Provider启用拒绝、请求不确定状态、请求回执与检查点原子确认、本地M1增量、行业过滤及累计处理量限制。

模拟请求通过原UsageLedger并共享授权检查事务；预留或失败也计入消耗。真实Provider禁用是额外硬门槛，测试不声称已验证真实来源长期无人值守。

针对性最终运行证据：`data/diagnostics/m2_delivery_core.xml`，**30 passed，20.75秒**。此前27/28/29项通过记录保留；最终代码完整回归见末尾追加核验。M1.1历史586项不是本轮默认通过依据。

## 3. 发现并修复的问题

- Windows缺IANA数据：离线补齐tzdata并声明依赖，未猜固定UTC偏移。
- UsageLedger连接tuple行与Worker命名列不匹配：在可选守卫内适配，不改变原Provider无守卫路径。
- 模拟请求预算夹具原设零费用：改为明确有界的模拟预算，保留真实Google配置不动。
- 按ADR将漏跑默认落实为skip；coalesce需计划明确选择。
- 增加跨步骤累计记录限制，红测证明旧实现会超限，修复后保留已提交一步并安全失败，不额外处理。
- 旧请求不确定时，红测发现换新触发键仍可运行；修复为同Scope Hash任何新时隙均阻断unsafe_resume，原消耗和待对账记录保留。
- 本地查询原先未使用计划行业筛选，红测确认可处理未选行业；已改为通过原M1逐行业查询、按稳定ID合并与限量，最终演示明确授权两个行业。
- 截断结果即使指纹与此前完整样本相同，也不能skip_unchanged；红测后修正为partial优先。

初始失败记录保留，不删除或改写为成功；新Worker的任何测试数据均在临时库，不进入三份正式库。

## 4. 数据、授权与架构保护

原三库不初始化、不迁移、不写入：正式企业5、OSM27、Google标识38、ACRA候选7、复核46、字段证据33；原21项核实计划及人工判断保留。原ACRA jobs/version_batches/calls、旧授权、scope hash、claimed与Google US$1预算不修改。

本轮新增独立worker0001仅应用到隔离库。计划/授权/使用账本处于同一隔离权威，不是正式主数据旁新增可重复消费旧额度的系统。复制authority文件拒绝作为第二可写权威使用；不恢复旧备份重获额度。

Architecture Baseline v1.0与ADR正文/状态不改。M2是ADR-0003已批准方向的具体隔离实现；没有变更企业数据所有权、来源许可、公司后台权威或固定物理部署。唯一旧业务源码修改为UsageLedger的兼容可选守卫与clock，另增加tzdata依赖。

旧M1.1准备包原字节保留；它若重新Verify发现本次已获准的UsageLedger代码指纹变化，应正常报告差异，不能重写旧hash来伪装无变化。未来真实试点必须重新计划、重新授权，不能消费历史剩余额度。

## 5. 验收范围与尚需条件

**通过**：独立Worker、持久化计划/队列、实际日规则到期触发、状态/历史、并发保护、本地检查点崩溃恢复、防重、授权/预算/权利/版本失败关闭，以及M3可调用服务。

**未执行/未批准**：正式Standing Authorization、实际企业API定时采集、真实ACRA执行器桥接到Worker统一预算、OSM准入、真实长周期运行、Windows服务/macOS进程托管、部署、M3 HTTP、桌面开发。

真实来源执行需另行完成：源准入、正式授权治理、唯一权威账本与原ACRA预留的集成验证、受信Provider接线及有界真实试运行。当前真实Provider始终禁用；没有通过这次隔离验收暗中放开配置。

## 6. 重新运行

```powershell
.\.venv\Scripts\python.exe scripts/m2_offline_demo.py
.\.venv\Scripts\python.exe scripts/m1_offline_tests.py tests/test_m2_worker.py -q --basetemp=data/test_tmp/m2_manual_check
```

完整命令、服务接口及M3边界见M2_M3_INTEGRATION_GUIDE.md和M2_CONTRACT_SPEC.md。完成后停止，不启动正式采集或M3/M4/D1。

## 7. 最终核验（最终代码）

```powershell
.\.venv\Scripts\python.exe scripts/m1_offline_tests.py -q --basetemp=data/test_tmp/m2_release_gate --junitxml=data/diagnostics/m2_release_gate.xml
```

**616 passed，0 failures，0 errors，0 skipped；247.21秒。** 原586项保留，新增30项M2测试。所有测试通过网络阻断入口执行，写操作使用隔离库；未用模拟响应冒充真实采集。此前612/613/614项完整运行是开发阶段快照，保留原文件，不作为最后修订后的最终证据。

三份正式库最终integrity均ok、foreign_key_errors均0，文件字节与执行前一致；revision仍0007 / osm0001 / acra_batch0002。正式5、OSM27、Google38、ACRA候选7、复核46、字段证据33及21项旧核实计划保持。

保护基线 `data/diagnostics/m2_before.json` 覆盖459个既有文件；唯一获准改变的旧业务源码为multi_source/usage.py，pyproject仅新增tzdata依赖。另对前阶段557文件历史快照复核，除了这项已批准的源码变化，没有历史授权、数据、来源配置或验收文件变化。M1.1准备包本体及Accepted ADR全部保留。

完整性证据：`data/diagnostics/m2_integrity.json`，最终复核与代码/测试指纹：`data/diagnostics/m2_final_verification.json`。最终独立进程演示使用750c0d62-78d1-45f8-8794-aa5ccf694662；所有本轮演示子进程已结束，未留下正式每日联网服务。

最终结论：**M2隔离核心验收通过；正式联网调度未准入、未启用。** 下一阶段可由用户另行批准M3应用API接入；本轮不自动开始。
