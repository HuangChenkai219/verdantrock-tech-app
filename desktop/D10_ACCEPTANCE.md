# D10 统一实施与 Windows 验收报告

收尾日期：2026-10-23；原生证据实际采集于 2026-10-22。结论：**READY_PENDING_EXTERNAL_APPROVAL**。本轮完成当前允许的本地技术准备，未通过新加坡第二真实来源业务验收，没有新增外部采集或生产权限。

## 实际交付

1. `osm_package.py`：从现有哈希校验的 SG 行政边界选小范围；固定来源包/政策文件、原始响应哈希、字段投影、国家/坐标/对象版本/时间/体积/数量校验。无网络客户端，Renderer 无路径或 URL 输入能力。显式 synthetic 标记不会在投影中丢失。
2. `osm_ingress.py`：复用 `osm_records`/`osm_assessments` 和原 ODbL 保存逻辑，在同一事务增加操作回执、来源版本链接、审计及不可变许可快照。独立测试与业务目标严格绑定；相同版本冲突拒绝，新版本保留旧证据；不会按相同名称/地址合并主体。正式三库受保护。
3. `OsmPackageProvider`：沿用 M3.1 配置编译、双人审批、发布、Worker 身份与预算、既有 durable intent/原回执恢复；固定本地包、零外部请求。关键词和排除词来自已编译配置。来源窗口、国家、字段许可及源内容变化均会阻断，未知提交保持对账状态，禁止盲目重发。
4. 原 ODbL 分区只有当前明确的 API 复核许可才投影字段；坐标与关联各自检查许可。合成、撤权、存储-only 或变更包在员工查询中不产生名称筛选/数量信号。关联仍复用原 RelationshipService，不能自动确认法人、工厂或 Sales。
5. 固定只读 `GET /v1/experience/osm-trial`，仅 SG 范围且具备 tasks_read 的会话可用；Rust 新增封闭枚举 `osm_trial`，不开放通用 HTTP/Shell/文件权限。原数据来源页增加准备状态、真实刷新、精确请求/许可/停止条件和禁用执行按钮。入库数量显示“尚未验证”，不是假 0 或成功 Toast。
6. 新持久工作区 `9bb9baac-ea99-49d5-bf5a-73ed8f400d63`；其 ACRA 为历史数据副本，OSM 为明确新建空分区；没有覆盖旧工作区，没有安装真实源包或签发真实 grant。

## 验证及证据

| 范围 | 结果与证据 | 不能据此声称 |
|---|---|---|
| 定向 Python 回归 | `evidence/d10/tests-final.txt`：25 通过，含 D10 协议/API/审批/Worker 与受影响 D9 交叉核验、ODbL 版本历史 | 新真实源成功 |
| 审查后定向复验 | `evidence/d10/audit-regression.txt`：17 通过，为上述 D10 子集；补核不可变许可快照/缓存，不能与25相加 | 42个独立测试 |
| Rust | `evidence/d10/rust-tests-fixed-temp.txt`：32 通过；固定读枚举拒绝 URL、路径、角色、授权参数覆盖 | 新通用能力授权 |
| Windows EXE | `evidence/d10/build.txt`：TS/Vite 和 Tauri debug --no-bundle 成功；独立 EXE SHA256 `fa85c0d60e7d32550e48b9d9a9433753ff0f32da8242d7deaee26df7c667a3f1` | 正式安装器/发行 |
| 真实原生操作 | `evidence/d10/e2e.json`：8项断言通过；准备面板与实际刷新、封闭枚举、401/403、7条历史ACRA及来源证据、无伪造第二来源/关联、受影响路由渲染、实际 EXE/API/自有进程重启回读 | 真实OSM入库/新真实Worker提交 |
| 截图 | `evidence/d10/screenshots/osm-pending-approval.png`、`historical-acra-evidence.png`、`restart-pending.png`；实际保留窗口状态下1024×700，未重做1440×900全页面截图审计 | 22页本轮全部重验 |
| 完整性 | `evidence/d10/integrity.json` 与日志：正式三库、旧隔离数据库、原模板74文件、26张截图、旧EXE逐项前后哈希；新工作区SQLite/FK检查和停止回执 | 生产部署或数据授权 |
| 覆盖门禁 | 唯一 `docs/coverage/features.json`；扫描后逐项映射，两次 render/无漂移门禁的实际结果见 `evidence/d10/coverage-render.txt`、`coverage-check.txt` 与生成矩阵 | 业务100%或生产就绪 |

原生使用真实 EXE → Rust → localhost Python，不使用请求路由 Mock。读取历史 ACRA 不重复采集；合成包只在 pytest 专用目标验证提交/重复/回滚/版本历史/许可拒绝/中断恢复/未知结果锁定。**没有在原生桌面演示合成包冒充真实来源入库。**旧22页、五导航和无关CRM/研发功能保持原代码，不重复D1–D9全量验收；历史验收只引用，不当作本次重测。

失败证据保留：早期语法错误、配置重复解析造成租约超时、API对独立ODbL目标的严格装配识别错误均已修复；原生第二次的bbox差异是Rust JSON浮点末位，最终仍精确匹配QL文本/查询SHA/边界SHA，显示坐标按1e-12比较。Rust首次LNK1104由系统临时目录造成，使用既有工作区临时目录后相同测试通过。没有降低系统策略。构建仍有既存大chunk非阻塞警告。

独立审查记录 `evidence/d10/review.json`：已修复 synthetic 标记、config_dir贯穿、哈希绑定映射缓存；无未解决 Critical/Important。源码中的业务正向许可分支虽已实现，仍缺真实样本原生证据，目录保持 partial。

## 当前业务状态

- **已实现并实测：** Windows 待批准准备界面、真实历史候选查询/证据、权限拒绝、原生重启；专用合成协议下的现有审批/Worker/ODbL事务、原回执及版本审计。
- **已实现但缺真实业务证据：** 实际 OSM 包字段投影、真实 Worker 提交、真实地点列表/坐标与重启回读、真实跨源建议及复核。本轮真实 OSM 输入为无，不能把缺样本改成 success。
- **保持关闭：** 未批准的真实联网、来源发布执行、Sales/CRM导入/商业导出、无独立许可的关联、真实底图、生产身份和正式库写入。
- **原有 Mock/未接线：** 原模板演示页仍显式 Mock；未将 Google/Overture/商业来源按钮按名称改成已接线。
- **延期：** 新目标上的旧 `osm-review/osm-quality/compare_sources` CLI 需要受控只读适配。新增表仍受旧构造白名单拒绝，不能简单放开通用写入。自动保留期清理尚未实施，过期数据先禁止使用，再受控处理。新加坡真实匹配不足时允许“已入库但尚未确认关联”。

唯一台账 `docs/d6/issues.json` 保留67项既有问题及其历史状态，追加D10外部批准、真实闭环证据和CLI兼容性三项；没有用本地测试关闭真实业务问题。受影响覆盖ID包括 `SOURCE-SG-OSM-TRIAL`、`WORKER-OSM-PACKAGE`、`SOURCE-OSM`、`LEAD-LIST`、`MAP-QUERY`、`LEAD-RELATION-READ` 和 `WORKER-HISTORY`，状态分别记录，不提升生产权限。

## 启动与下一步

在项目根目录运行 `./desktop/scripts/launch-d10.ps1`，选择上述工作区。开发热更新使用同一脚本 `-Dev -WorkspaceId 9bb9baac-ea99-49d5-bf5a-73ed8f400d63`。身份过期由现有工作区管理器取得新合法开发会话，不复用过期token。独立调试 EXE：`desktop/artifacts/windows/verdantrock-desktop-d10.exe`。

负责人只需审阅 [最小批准申请与许可核验](../docs/d10/SOURCE_LICENSE_REVIEW.md) 及精确JSON后，决定是否批准固定bbox的1次、1MiB、20条、0费用请求及隔离复核存储。当前停止于该边界。获准后仍需核验实际数据、绑定新包和许可、经过既有审批并取得真实提交/重启证据；许可不足或空结果不自动换来源、不扩大范围。正式SSO、安装器、macOS、生产与其他业务模块不在本轮。
