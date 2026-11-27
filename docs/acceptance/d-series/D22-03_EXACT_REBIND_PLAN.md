# D22-03｜Owner 精确重绑定实施方案

> 实施时使用 `superpowers:executing-plans`，在同一授权范围内连续完成，不自动分派子任务。本文件是方案，不是已执行的重绑定记录。

**Goal：**保留原 Windows 用户、DPAPI 密钥、工作区、历史数据库和唯一 Owner 体系，只更换经明确批准的原生 EXE pin。

**Architecture：**复用 `d22_owner_host.protect/load_host` 和原 Owner Runtime；增强历史一次性重绑工具的输入冻结、并发检查及崩溃恢复，不建立新身份服务。

**Tech Stack：**Python 3.14.5、Windows DPAPI、原 SQLite Management、现有 Win32 文件锁/句柄。

**Spec：**[本轮验收与边界](D22-03_ACCEPTANCE_REPORT.md)、[可信环境](D22-03_TRUSTED_RUNTIME_PLAN.md)、[启动写入范围](D22-03_STARTUP_WRITE_SCOPE.md)。

## 1. 当前输入和候选决定

| 对象 | 冻结值 |
| --- | --- |
| 原工作区 | `D:\Thoma\Codex files\verdantrock-tech-app\data\test_tmp\d1_3_d5cf0d0c-4bb4-455c-86b0-9f0fb1542bc1` |
| 原加密封套 SHA256 | `41d7cfe73b229bf4a9bcd82821f73e5656d503907dcf39d26ab2df51ded0ee8d` |
| 原 EXE pin | `0cdb46cd895f347fd6cf358071af8fe16d80e7fb4c5343012df61c0e5e3d1948` |
| 已有 Debug 比较候选 | `desktop/src-tauri/target/debug/verdantrock-desktop.exe`，SHA256 `893de9c328446f46d51b0b4e1b45d6b8475e35c895182eb7d883f55e2e25f061` |
| 最终选择 | 专用 **Release + custom-protocol** 候选，拟安装至 `D:\Thoma\VerdantRock-D22-Trusted\releases\d22-r001\desktop\verdantrock-desktop.exe` |
| 最终候选 SHA256 | **BLOCKED：尚未构建，没有可填写的真实值；不得用 Debug 摘要代替或接受通配目标。** |

现有 Debug 文件本轮仅作定点核验，不再搜索其他文件。没有找到把该具体 Debug 文件与完整当前源码、前端资产、编译输入逐项绑定的构建证据；历史 D22 日志的 `tauri build --debug --no-bundle` 不能证明当前 `893de…` 文件。`main.rs` 的 Debug 分支还允许导航到 `127.0.0.1:1420`。因此不建议直接将它重绑为最终可信产物。

选择 Release 是关闭原有 Debug 特例，不引入新 UI/身份系统。最终产物只有在离线构建、输入/输出冻结、可信环境检查和原生验收后，才能成为可接管对象；版本号 `0.1.0` 或“编译成功”本身均不构成来源证明。[候选决定及本轮实际摘要](evidence/d22_03/candidate-decision.json)。

## 2. 不可变边界

- 解密明文只能经原 DPAPI API 在当前 Windows 用户内存中处理。不可直接编辑 base64 或伪造加密 JSON。
- 明文只允许 `native_exe_sha256` 从上述原 pin 改为负责人审阅后的 **完整新 SHA256**；`version/key_hex/workspace_path/sid_sha256` 必须逐字段相等，密钥仍为原 32 字节。
- 外层 `version` 不变；`protected_key` 经原 `CryptProtectData` 重新加密必然变化，不将密文变化误称密钥轮换。
- 原数据库、authority_id/authority_path、员工 UUID、审批、预算、UNKNOWN、Run/Usage/Operation 均不改。当前数据库没有 `owner_identity` 或生效政策，仅有原 3 个 Owner challenge；保存这一未登记状态，不“恢复”或生成不存在的 Owner UUID。
- 如实施前已出现真实 Owner、政策、有效挑战/会话或不同封套，停止，不能自动套用“未登记宿主”方案。
- 不重跑 `d22_fix_rebind.py`。其 OLD_EXE、固定历史备份/审计路径已不适用；不删除旧记录。

## 3. 最小工具与精确顺序（本轮均 NOT RUN）

新增 `scripts/d22_exact_rebind.py`，接口建议 `exact_rebind(layout, approval) -> RebindReceipt`；复用既有 DPAPI 实现，不修改原 Owner 接口和状态机。`approval` 必含原/新 EXE 摘要、原封套摘要、固定工作区、可信输入 manifest 摘要与明确批准证据引用。新摘要为空或不等于实际文件时直接拒绝。

- [ ] 停止并核实原 D22 自有 GUI/API/Worker；未知同工作区进程只报阻断，不强杀、不接管。DEV_LOCAL 不停止。
- [ ] 先核验可信输入和目录身份，持有原有防重解析/防父目录替换句柄，取得 `d4-start.lock`；再取得原 Management `BEGIN IMMEDIATE`，只锁定和读取，不执行更新 SQL。维持原锁顺序，不持 Target 锁反向取 Worker 锁。
- [ ] 重读原封套 SHA、原 pin、SID/工作区、Owner 对象 ID/revision/内容摘要集合及挑战/会话状态。对外输出只含非敏感摘要、布尔比较和计数。
- [ ] 在受保护证据区以独占创建保存原始**加密**封套、原安全描述符和意图审计，flush/fsync。建议名称 `owner-host.pre-d22-restore-01.dpapi.json`、`d22-restore-01-rebind-audit.jsonl`；已存在必须查询原操作，不覆盖。
- [ ] 经原 DPAPI 解密、检查，仅变更一个明文字段，再用原 entropy `VerdantRock.OwnerHost.v1` 加密。生成同目录专属 pending，flush/fsync；不产生 Owner、政策或业务命令。
- [ ] 在同一锁内再次检查旧封套字节、Owner 状态快照、目标 EXE SHA/文件身份与批准 manifest；全部相同才 `os.replace` 原子替换。原目录须已达到审批后的 Medium 保护，防止 Low 在 CAS 间隙写入；仅有 Python 比较不能代替安全边界。
- [ ] 解密校验新封套：只有原生 pin 改变、原密钥/SID/路径/version 全同。提交审计后释放锁。重绑期间原数据库 SHA 应不变；正常启动的写入另行执行并验收。

Management 锁防止正常 Owner 命令在检查后并发修改身份；文件锁约束合作启动器，Medium 文件保护和固定目录句柄约束 Low 写入。不能描述为抵御有任意 Medium/管理员本机权限的恶意程序。

## 4. 崩溃、幂等及回滚

备份前失败不动宿主；pending 前后失败保留原封套和失败证据。已替换但审计尾记录缺失时，先核对当前封套与原操作：若新 pin 和所有保留字段已满足，补记原审计结果，不再次加密或再次重绑。出现未知第三种状态即停止。

只有确认无后续身份/业务变化，并且当前封套仍等于本操作的新版本，才能在同样锁和 CAS 下恢复原加密字节。恢复原 pin 后，新 EXE 将再次被拒绝；这只是安全回退，不代表旧 EXE 已找回。永不恢复旧数据库快照、抹除新消费或释放 UNKNOWN。后续 Owner/授权已变化时，不自动倒退封套。

## 5. Review Focus 与定向验收

只在合法独立合成环境补测：旧/新摘要不符、Owner 状态并发变化、backup/pending 冲突、替换前中断、替换后审计中断、重复执行、回滚输入漂移、密钥/SID/路径/version 相等。真实宿主只在批准后做一次精确操作及独立读回。

这些新增路径当前 **NOT RUN**。历史 DPAPI、RBAC、预算和 UNKNOWN 测试不重复运行、不改历史结论。没有最终新 EXE 的完整摘要与负责人审阅记录，就没有实际重绑执行资格。
