# OSS-01.5.2.13｜ACRA C 隔离候选、人工复核和真实试点预检

2026-11-26（Asia/Shanghai）。**代码、隔离验收和桌面端本地验证 PASS。真实试点预检 BLOCKED，真实 ACRA 采集 NOT EVALUATED，真实 Owner 执行授权 NOT ISSUED。** 保留 SAFE_START / WORKER_DISABLED，未启用真实发送、Scheduler 或全局 Recover。[机器验证](../../oss/evidence/oss_01_5_0213/verification.json) · [只读预检](../../oss/evidence/oss_01_5_0213/pilot-preflight.json)

| 项目 | 状态与证据 |
| --- | --- |
| 候选事务和 CandidateReceipt | PASS。原 Worker 在文件结算、前后 Metadata、Snapshot 和 SourceReceipt 通过后，使用固定 Worker Authority → 候选库锁顺序。候选、观察、ReviewItem、ACRAAction 及不可变回执同库提交。独立增量结构仅在临时隔离库装配。多记录和合法表头零记录分别产生提交回执。[事务验证](../../oss/evidence/oss_01_5_0213/candidate-transaction-verification.json) |
| 崩溃恢复 | PASS。故障注入涵盖候选提交前回滚、提交后确认丢失、零记录提交后中断和回执不可读。既有回执按原 Execution ID 重查，状态未明保持 UNKNOWN。保留原 Usage，无再下载或重复扣减。[恢复验证](../../oss/evidence/oss_01_5_0213/crash-recovery-verification.json) |
| 独立人工复核 | PASS。服务端验证 SG 及独立 Owner 会话，普通会话不能执行审核。证据可用、拒绝、待补充和撤销均追加记录，保存原 Snapshot、SourceReceipt、操作者、理由、修订和幂等键。复核不会写入正式企业、工厂、CRM 或销售数据。[权限验证](../../oss/evidence/oss_01_5_0213/review-permission-verification.json) |
| 桌面端复核 UI | PASS，限本地验证。在线索数据库接入候选 Drawer，沿用现有 Tauri 枚举和 IPC。覆盖筛选、列表、详情、理由、确认、服务端结果刷新、无权限和过期拒读。TypeScript/Vite、Node 客户端、Rust bridge 和本地 Chromium 合成 UI 均验证。现有 Windows EXE 未替换，真实工作区原生窗口 NOT EVALUATED。[桌面验证](../../oss/evidence/oss_01_5_0213/desktop-verification.json) |
| 留存与到期 | PASS，限合成存储。期限按来源、授权、字段权利和文件封套的最早边界。候选和复核权限失效即拒读，独立清理企业原文、复核理由、原 Metadata 及 DPAPI 封套。最小回执和结构审计保留内部对账用途。部分清理失败写入诊断，同键重放返回原结果。未配置定时器或验证历史离线备份的清理。[留存验证](../../oss/evidence/oss_01_5_0213/retention-verification.json) |
| 合成端到端与历史兼容 | PASS。49 项 Python 定向与回归用例通过，包括 .12 观测、快照和账本用例及 SAFE_START 回归。136 项 Node 测试与 12 项 Rust 桥接测试通过。保留初次失败及后续 JUnit。[回归](../../oss/evidence/oss_01_5_0213/regression.xml) · [首个失败](../../oss/evidence/oss_01_5_0213/initial-failure.xml) |

## 合成数据和保护边界

使用原固定 C 分片、SG、Primary SSIC 23951、Local Company、Live Company、53 列 Metadata 与九字段投影。接收入口复用已有 CSV 校验和 DPAPI。接收前落下持久意图，无可靠目标回执时冻结。目标事务提交证明来自原 SQLite 可重读回执，未宣称跨库原子。CandidateReceipt 是安全元数据，不包含原始 CSV。九字段只在许可期限内供隔离候选读取，审核理由与登记内容分别清理。复核不会收集联系方式或调度新任务。

本轮保持真实外部 HTTP、真实 CSV、正式企业库、CRM、DEV_LOCAL 原业务库写入、新 Owner 执行授权、真实迁移、Scheduler、全局 Recover 和官方咨询发送均为 0。受保护数据库、Owner、旧 EXE、D22、基线、ADR 及 .12 历史报告和证据前后摘要一致。Git HEAD、index 及原有未提交成果经过核对。[变更与保护](../../oss/evidence/oss_01_5_0213/file-changes.json)

## 真实试点阻塞

已只读确认当前 DEV_LOCAL Windows Owner 绑定、有效 Session 和 Worker Authority。现有协议库仍为 `acra_batch0002`，真实候选接收结构未装配。源端共享 API／文件限额为 NOT CONFIRMED，本地 UTC 账本仅供预检参考。启用前还须验证真实隔离库绑定、现用 RightsGrant 及留存政策，部署包含新命令的 Windows 包并进行原生验收，再由同一 Owner 使用新的业务范围和执行键签发单次授权。旧授权余额不可复用。英文询问草稿已包含元数据、下载计量、UTC 换日和官方版本问题，无新增外部发送。[官方咨询草稿](OSS-01.5.2.11_DATA_GOV_SG_INQUIRY_DRAFT.md)

停在只读预检，等待负责人验收。
