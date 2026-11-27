# GLOBAL-LEADS-ACCELERATION-07｜真实工作区补充验收

2026-11-24（北京时间）。**补充验收 CONDITIONAL。** DEV_LOCAL 和 D22 的实际路径、身份及历史数据已完成只读核验。两个工作区均未发现活动后台。常规 DEV_LOCAL 启动在当前状态下会从无后台启动 API 与 Worker，涉及既有未对账记录及运行准备写入，故暂停实际 GUI 验收。GLOBAL-07 历史报告及机器证据保留。[机器核验](evidence/global_leads_acceleration_07/GLOBAL-LEADS-ACCELERATION-07_CLOSEOUT_VERIFICATION.json) · [GLOBAL-07 原报告](GLOBAL-LEADS-ACCELERATION-07_ACCEPTANCE_REPORT.md)

## `test_tmp` 和实际工作区

根目录为 `D:\Thoma\Codex files\verdantrock-tech-app`，以下路径均在其下。两个目录的 `settings.json`、 manifest、SQLite Management `bound_path` 和 Worker `authority_path` 均指回各自原路径，与 GLOBAL-07 核验路径一致。

| 工作区 | 规范目录及数据库 | 寻址依据 |
| --- | --- | --- |
| DEV_LOCAL | `data\test_tmp\d1_3_66709c82-9db4-4896-903c-546aa261a430`，该目录的 `management.sqlite3`、`worker.sqlite3`、`leads.sqlite3` | 日常 CMD → `config/windows_dev.json` 与 `windows_dev.py` → `data/test_tmp/windows-dev-local.json` → 目录 `windows-dev-profile.json`。固定桌面 EXE 的 SHA256 匹配配置。 |
| D22 | `data\test_tmp\d1_3_d5cf0d0c-4bb4-455c-86b0-9f0fb1542bc1`，该目录的 `management.sqlite3`、`worker.sqlite3`、`leads.sqlite3` | 历史 D22 启动器和当前归档 UUID 与原 D18 工作区相同，原 Host 封套摘要匹配。 |

`test_tmp` 是项目管理器的隔离开发工作区基目录。DEV_LOCAL 第一次创建走 `fresh_business=True`、`fresh_osm=True`，Worker 和 Management 独立初始化。D22 继续沿用原 D18 持久工作区。早期准备工具可把线索/OSM 库复制到隔离目录，但该逻辑会新建 Worker，不会复制 Owner、Session 或 Run。GLOBAL-07 的 `state_before/state_after` 查询的是这两个持久开发工作区原件，未复制数据库，Owner、Session、Run 与预留是原件当前记录。pytest 的临时库及历史审计副本另属隔离证据。GLOBAL-07 通过的 100 项测试没有在这些原库上执行写入。[日常启动器](../../../scripts/windows_dev.py) · [隔离初始化](../../../scripts/m3_prepare_local.py) · [D22 原工作区](../d-series/D22_ACCEPTANCE.md)

## DEV_LOCAL 身份与队列

当前只有 1 条有效 Owner，UUID `31d5cc98-770e-4e9d-ae15-114c393627d8`，使用现有 Windows 用户匹配校验通过，且有 1 条未撤销、未到期的 Owner Session。Worker authority 为 `c7cc8a61-a438-4d6f-97a0-4fa16f7cfa26`。没有读取会话 Token、DPAPI 或 HMAC 原文。

| Run | 当前只读事实 |
| --- | --- |
| `3cb88d32-43a2-5880-9c41-fea39cb014f8` | `queued`，历史 `offline_fixture` 手动任务，原授权已过期，无当前租约、发送标记或检查点，原计划不在当前 collection-only Claim 范围。 |
| `a20bb46d-cc28-5466-b780-fd8debd0706d` | `queued`，历史 `offline_fixture` 手动任务，缺原授权绑定，无当前租约、发送标记或检查点，原计划不在当前 collection-only Claim 范围。 |
| `645191f9-c345-517f-85f1-a1e389b9691f` | `needs_reconciliation` / `unsafe_resume`，`external_pending=1`。无有效租约或令牌，保留历史租约所有者字段和回执，检查点为空。Usage ID `1` 为 `fixture_request`、`offline_simulation`、`reserved`，关联原 SG 任务、授权和预算，原预留及回执保留。 |

原 D26.4 识别第 3 条为 D25 合成演练。当前库没有对应 Provider 调用镜像。原估算和 collection 预算相关行均记录 0 成本，不据此推断真实送达或实际账单。未发现正在运行或仍有有效租约的任务。其他历史检查点保持原样。全局自动门当前开启，已登记的六项 collection 任务均关闭任务级自动，七条 collection child 计划均停用。[历史预留对账](../d-series/d26/D26.4_LEGACY_USAGE_RECONCILIATION.md)

## D22 历史归档

14 条 Run 中 9 完成、4 取消、1 阻塞，3 条 Challenge、2 条 Pending 均在，历史 Usage 为 0 条。40 条旧 Session 均已过期；没有 Owner identity、policy 或 decision。Management 和 Worker 均通过只读 `quick_check`，外键检查无异常。Worker authority 为 `5075ac3c-534a-4fb4-b5f6-b38974996244`。两个工作区的历史 `d4-run.json` 都仍写着 `running`，登记的 supervisor、API 和 Worker PID 均不存在，进程扫描也未发现可归属的活动进程。保留原标记，未做清理。

当前应用层的 GLOBAL-07 退役门禁继续拒绝 D22 原生 Owner 操作和 Worker 装配，包括创建身份、Session、Challenge、Policy、Decision，以及新 Run、Claim 和 Dispatch。本轮沿用原隔离回归证据，并在源码复核入口，未在原 D22 试发操作。Windows ACL 保持原有权限，文件仍由操作系统按原安全描述符管理。旧 EXE、Host 封套和所有历史数据保持原位。

## 实际运行验收暂缓

普通 DEV_LOCAL 启动器会检查 Owner、准备合成授权和工作区，再尝试复用或启动已管理后台。当前没有活的后台可复用，打开桌面会走冷启动并启动 Worker，`--prepare-only` 同样经过后台准备。两个旧排队 Run 虽被现行 collection-only Claim 排除，原待对账标记和预留仍须保护。**本轮不批准以桌面重开代替一次后台启动验收。GUI 和 Worker 冷启动均为 NOT RUN。**

后续仅在单独核准后台冷启动、且复核原队列和预留保护条件后，负责人可用原 `desktop/scripts/launch-windows-dev.cmd` 做 GUI 验收。确认工作台直接打开、原 Owner 和 UUID 可读、没有登记或续验提示，只查看任务及 Usage。关窗后，仅在确认同一后台仍在且可以复用时再次打开。只读复核两条旧队列、原待对账 Run 及 Usage ID 1；任何 Claim、状态漂移或身份提示应中止验收。当前不执行这些步骤。本轮未启动/停止进程、未请求 Provider、未读原 CSV、未写业务库。正式生产及真实来源权限沿用原边界。
