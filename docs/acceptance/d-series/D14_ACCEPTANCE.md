# D14 统一实施与验收：首次获准真实GET结果

日期：2026-10-23（新加坡）。**已完成一次获准官方请求；HTTP200、records7条，严格schema校验未通过，已停止。未保存投影、未正式封存、未Worker入库，不能宣布真实业务线索闭环通过。**

## 本次真实证据

| 项目 | 结果 |
|---|---|
| 唯一端点/方法 | GET https://data.gov.sg/api/action/datastore_search |
| 范围 | 原ACRA C、primary_ssic_code=23951 AND entity_type_description=Local Company；6个原申请字段；limit10/offset0 |
| 原申请完整SHA256 | 6ef23e67451c15adcb396fb8a09772b84e0cfb454b11c8fff2c1ba71d610a905，未修改 |
| URL SHA256 | 11abaed12abeac4888a44344a03ba60fae0622041ab80d0a45684a1a9d7a741f |
| 新批准窗口（SGT） | 2026-10-23 20:00:15.142352 至21:00:15.142352；当前批准已消耗，窗口未结束也不能重试 |
| 负责人批准 | 本聊天本次明确批准，批准ID 7c8729e4-3987-4dfd-a147-330c9bcf3711 |
| 独立本机联网许可 | 本次固定外部操作通过require_escalated运行时审批后才登记；permission ID c3c1c0f2-8586-4aa3-ae48-ccb8fbc1a9df。无预探测、无防火墙/系统策略更改 |
| 尝试/HTTP | 1次，HTTP200，完整响应2,527字节，无重试、跳转、分页或备用请求 |
| 响应读取完成（SGT） | 20:00:18.883493；未触发30秒socket/35秒总体截止 |
| 原始响应SHA256 | a3217c28663f3fdd18c2b9928163677fb85425ed7e6f89ec350b9a722c4fe697 |
| 官方records数组 | 7条；仅数组数量已确认，不能据此称7条合格候选或7家新企业 |
| 字段/schema/筛选 | response_schema_stopped；未通过全套校验，SSIC/UEN/实体类型有效性未确认 |
| 响应内重复源ID计数 | 已记录0；不代表与历史库去重完成，跨历史重复数未知 |
| 有效候选/业务重复/待复核 | 未知、未验证，不自动补为0条成功 |
| 待审投影/正式封存/业务提交 | 未保存投影；正式封存0，提交0，未调用真实Worker处理；无CRM/Sales/生产写入 |

原始证据：`desktop/evidence/d14_trial/owner-approval.json`、`network-permission.json`、`intent.json`、`attempt-consumed.json`、`progress.jsonl`、`result.json`、`host-status.json`。只查询这些原记录，不执行同一请求第二次。

## 已确认事实与诊断边界

阶段日志证明TCP连接、TLS证书连接、GET调用返回、HTTP响应头及完整响应体均完成。本次不是D10式超时，也不能再将Datastore标记为未取得真实HTTP响应。

失败位于原严格schema门禁。该门禁包含success、resource_id、fields集合/形状、limit等条件；当前错误码不足以区分其中哪个具体条件。原申请规定原始正文仅临时处理，失败正文未持久化，也未保留字段ID差异快照。因此不能声称是某个自动列、列名或服务器过滤错误，更不能凭推测放宽校验或改变请求。

未通过schema就停止，不生成伪造六回执、不保存未经验证字段，不把7条response rows直接封存/入库。实际wire摘要保留，但摘要不能还原字段或证明筛选通过；本次没有可用于后续业务处理的合格包。

## 状态显示与针对性检查

来源页复用原组件，按持久宿主回执显示“本次授权已消耗，不可复用或重试”、HTTP状态/字节/records数量、未保存/未封存/未提交及结构失败；不再把这次请求误报成等待首次批准。按钮继续disabled，没有请求执行事件、任意HTTP或Shell能力。

新只读状态映射2项Node测试通过；既有API测试曾错误依赖真实host的“尚未安装授权”状态，实际请求后暴露该耦合，已改为临时无授权host夹具，定向1项测试通过；原RED证据保留。测试夹具不覆盖真实日志，不执行任何新外部请求或真实Worker。

Windows debug/no-bundle开发版已构建：`desktop/artifacts/windows/verdantrock-desktop-d14-trial.exe`，SHA256 `60776a93615865ac5726d5623cbcc37ef3ccea7e62e32ab9316b13530240be52`。TypeScript/Vite/Tauri构建日志见build.txt；存在原有chunk大小警告，构建包装命令尾部因helper切换目录而读取相对日志路径失败，编译日志及独立新EXE已核对，未为此重复构建。

**未取得本轮新原生窗口点击/重启回读证据**，不可将开发版构建或前端单测写成Windows业务验收通过。因为没有合格投影/新候选，本轮也不执行业务数据库回读或用历史7条冒充新写入。D13历史synthetic原生证据保持原范围。

## 数据与授权保护

`integrity.json`确认112份受保护历史文件/24个既有数据库hash不变、SQLite完整性正常，正式三库及历史授权不变；Workbuddy原模板74文件/26截图不变。采集宿主代码hash仍为 `eae7066adf8d1a482204d38cb05ff638fc40ba0a8c408a817aac1c4c254e7caa`，与批准/意图一致。只有本次获准证据区域新增；无遗留采集子进程，无待审数据目录。

原capture_authority及窗口规则保留。之前自动审批拒绝的延长封存窗口方案没有落地，不能通过切标志、回填批准或重建HTTP正文绕过。当前这次人类批准也仅允许隔离接收和许可范围内待审保存，不授予正式seal/Worker/CRM/Sales/生产权利。

## 下一步最小修复（不自动执行）

1. 离线补充schema失败诊断：只记录success/resource_id/limit及返回字段ID/类型等必要非业务结构摘要，不保存行正文或未经许可字段值。
2. 对受控真实协议差异进行最小兼容审查；当前没有实际字段差异证据，不预先把某个列加入allowlist或放宽schema。
3. 只有诊断/校验修改完成且另获独立批准后，才考虑一次新的原范围GET。不得复用本次窗口、意图或批准，不能扩大数据集/参数/预算或自动启用Filtered Download。
4. 真正取得合法有效观察后，再独立审查业务封存/Worker准入；本次失败记录和“待审投影转seal仍阻断”问题均留在原唯一台账，不删除。

原申请继续复用 `desktop/evidence/d13/request-proposal.json`，本轮没有制造第二份重复采集清单。OSM/BBBike不变，未发新请求。本次已停止，等待审阅。

## 执行前技术准备历史

准备阶段31项定向保护测试及17项覆盖检查记录仍在 `desktop/evidence/d14/`；这些是历史本地技术证据，不代表本次schema或真实入库成功。执行前统一报告完整保留在 `desktop/evidence/d14_trial/D14_ACCEPTANCE.before-execution.md`，没有覆盖历史事实。当前功能覆盖矩阵与本轮漂移门禁以最新生成结果为准。
