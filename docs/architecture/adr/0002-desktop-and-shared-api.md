# ADR-0002｜统一桌面客户端访问公司共享API

状态：Accepted。
创建日期：2026-10-14。
正式批准日期：2026-10-14。
批准依据：公司软件负责人已明确确认六项核心架构原则。
批准来源：本会话中《任务｜绿磐科技企业软件六项 ADR 正式批准与长期架构基线固化》的明确用户批准。
架构基线：[Architecture Baseline v1.0](../ARCHITECTURE_BASELINE.md)。

## 正式批准范围与实施边界

### Accepted Architecture Principles

Windows/macOS统一客户端通过稳定版本化API访问后台；核心Python业务留在后端；客户端不直连共享数据库、不持有外部来源核心密钥；身份、角色及资源权限由后台验证。

### Undecided Implementation Decisions

Tauri 2只作为优先验证候选，Electron为备用，最终框架待真实跨平台验证。本地sidecar、FastAPI/Pydantic、REST/SSE、OIDC/PKCE等原文支撑设计不因此获得具体选型、开发或发布批准。

Accepted表示上述核心架构原则被接受，不表示正文全部实施细节或软件功能已经最终定案/实现。原背景、决策、替代方案与影响保留；未纳入本次核心批准范围的具体方案仍为设计参考，按 [基线](../ARCHITECTURE_BASELINE.md) 管理。一般功能在基线内无需重新审批整个架构，重大偏离先评估并新增或明确取代ADR。

## 上下文

Windows/macOS员工应看到同一主数据、客户分配和任务状态，不需要电脑保持开机才能采集。

## 决策

桌面作为公司控制的唯一权威后台的HTTPS API客户端，Python保留核心业务。后台物理部署、服务器OS和服务商均为Undecided；客户端契约不依赖某种托管方式。FastAPI/Pydantic封装现有应用服务；REST命令查询、SSE进度、202任务提交，使用版本化OpenAPI。客户端不直连DB、不含Provider密钥、不直接执行生产采集。

优先验证Tauri 2 + TypeScript/React壳，Electron为兼容备用。框架最终选择以Windows/macOS实际验证为门槛。本地Python sidecar仅可选隔离试验模式，共享业务模式不依赖它。

多员工由公司身份认证或管理员开户，OIDC/PKCE系统浏览器登录，刷新令牌存系统凭据库。API服务器验证员工角色、客户范围及许可；客户端隐藏按钮不能替代权限检查。

## 替代方案

每个客户端内置完整引擎会分散配额和数据；直接共享SQLite文件存在并发/锁风险。PySide可考虑原生Python界面，但需要另外验证跨平台体验与许可。当前不同时维护多套不同桌面业务实现。

## 后果与验收

需后台常驻、TLS、凭据/离职撤销、API兼容窗口和断线恢复；UI不再拥有数据库事务。平台试验包括中文、SSO、导出、证书、签名、缓存权限。所有这些尚未实施。

详见 [通信与部署](../SYSTEM_ARCHITECTURE.md) 和 [API契约](../CONTRACTS.md)。

## 状态与修订记录

| 顺序/日期 | 状态 | 记录 |
|---|---|---|
| 创建：2026-10-14 | Proposed | 初版架构设计；原始创建日期保留 |
| 审阅修订：2026-10-14 | Proposed | 增补部署中立、常设授权、多来源协同及业务模块独立性；原背景/替代方案保留 |
| 正式批准：2026-10-14 | Accepted | 公司软件负责人明确批准修订后的六项核心架构原则；待定选型及执行/迁移授权不随状态扩张 |

后续如需取代本决策，新增ADR记录Supersedes关系并保留本文件正文/历史。具体重大变更流程见 [架构基线](../ARCHITECTURE_BASELINE.md)。
