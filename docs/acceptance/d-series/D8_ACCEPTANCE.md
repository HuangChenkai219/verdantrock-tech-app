# D8 统一实施与 Windows 隔离验收

日期：2026-10-22。结论：**历史真实 ACRA 离线重放的隔离业务闭环有限通过；D8 不宣称真实新采集或生产业务完全通过。** 未访问外部来源、未签发来源 RightsGrant、未修改正式三库。既有未提交成果全部保留，未提交或推送 Git。

## A. 完成的代码与桌面功能

- 扩展原 ProviderQuery / ProviderRecord / ProviderBatch，增加严格绑定的 retained ACRA 模式。原始 UEN、版本、观测时间、登记 DTO、RightsGrant、来源网址和证据引用保留；接口只投影允许的 company_name，登记标识等仍受字段权限控制。
- 新宿主适配器只有固定本地快照读取能力，没有 HTTP transport、任意路径或 Renderer 上传入口。哈希、字节量、国家、原 grant、当前 M1 权限上限均检查。合成 DTO 不能进入业务入库路径。
- 使用原 M1 `ACRACandidate / ACRAObservation / ReviewItem / ACRARun / ACRAAction`。新增 meta/links/receipts 仅记录事务归属和溯源，不建立第二套客户或线索主档。原始观察及人工决定不被覆盖。
- 复用 M3.1 配置 → 研究员申请 → 独立管理员审批 → 发布前校验 → 批准 → 发布暂停计划 → 隔离交接 → 手动触发。保存不自动启动；Worker 授权仍为开发 fixture 执行权限，不能当来源许可或生产批准。
- 抽取原 D7 intent → 目标事务回执 → Worker complete 协议。目标事务中原子提交候选、观察、复核项、审计和回执；中断恢复只读原回执，未知提交锁定待对账。Worker 完成与 business_ingested 分开；重复批次仅返回 duplicate，不虚报新增。
- 桌面增加“历史真实来源适配”只读入口；列表“历史真实资料重放”标签、详情来源证据/批次链接、Worker 结果和重复反馈沿用原组件。唯一新增公开操作为固定 `GET /v1/experience/retained-source`，受 tasks_read 和 SG 范围约束。无新增通用 HTTP、Shell、文件权限。

## B. 历史真实数据适配

正式源库只读检查有 **7 条非合成 ACRA**。全部原始 grant 的可存字段只有 company_name，所需内部处理/保留权限与当前 ceiling 均通过；原 grant 没有 expiry，不人为延长或增补。来源快照 SHA 为 `bbdc14416c3cf4d2fd497a31ab027661c5e0af706bda1ad00c9fccfcfe12ca49`。适配测试覆盖全部 7 条，不是重新采集。

本轮实际发布选择为 C 数据集 `d_c0650f23e94c42e7a20921f4c5b75c24`、primary SSIC 23951，准确选择 **2 条**。地区仅为执行规划边界，不从注册信息推断地点；geometry、工厂和生产能力保持未知。

另有 **5 条历史 Overture**，含旧逐记录来源/许可证元数据；尚未完成映射到当前 RightsGrant 和 Worker 业务准入，不能由来源名称或 ACRA 许可推断可导入。原记录原封保留。OSM 继续独立 ODbL 分区。详见 `evidence/d8/source-audit.json`。

## C. 实际验证的业务入库

工作区：`250104c4-0684-42fd-ba03-5afe774e5b4a`，全新空业务库由现有迁移创建，没有先复制再删除历史候选。

真实 Windows EXE → Rust 闭合枚举 → localhost Python API → 审批发布 → 独立 Worker → 原 M1 候选库事务，最终 **2 候选、2 观察、1 入库回执、2 来源链接**。重启 EXE/API/Worker 后原回执内容完全相同，列表与详情重新查询成功。入口 scope 明确为 isolated_business，synthetic=false、new_collection=false、production_authorized=false。

真实界面执行 1 次行业暂缓复核，产生 **1 条 ACRA 审计**，重启后仍可查。现有契约 defer 将确认值保持 unknown，通过理由和 review_industry 审计表达暂缓；没有另造 deferred 状态。生产/工厂仍 unknown、Sales pending、Company=0、CRM=0。添加客户实际被 Sales 门禁拒绝。

## D. 测试证据及实测边界

| 检查 | 本轮实际结果与证据 |
|---|---|
| D8 许可/DTO/预算/篡改/重复/回滚/原决定保护/审批/恢复 | `tests-final.txt`：10 passed；临时隔离库 |
| 共用 D7 提交机制回归 | `worker-tests.txt` 中 D7 5 项通过；该次另有 D8 测试字段断言错误，不能把整个首次运行写成通过 |
| 原生主流程 | `e2e.json` completed=true；EXE SHA `275fd2564dd183221894c6d7010061a098bbc3d4247d702da9c8ed79108abe57` |
| 真实 UI 暂缓、审计及重启 | `review-e2e.json` completed=true，与主证据同 EXE、同工作区；已提交复核只查询原历史，不重发 |
| 编译 | `build.txt` TypeScript、Vite、Rust/Tauri debug --no-bundle 成功；既有 chunk >500k 警告保留 |
| API 契约 | `contract-diff.json`：192 个既有操作结构不变，新增 1 个只读操作，4 个 DTO schema 差异经审阅 |
| 数据/模板保护 | `integrity.json`：正式3库、既有301隔离库、17历史EXE、74模板文件、26截图不变；目标库完整性及FK通过；所属进程停止 |

未重测无关 CRM、研发和所有22页面；静态导航/路由一致性由现有覆盖门禁检查，不能据此宣称22页面本轮全部原生重测。未执行全项目测试、真实联网、macOS、安装器或 HMR 验收。

首次原生主流程遇到 Drawer 遮挡回执查询，保留 attempt 和日志，修正脚本后从同一原状态继续，没有重发审批。补验脚本首次错误期待 defer='deferred'，实际服务契约是 unknown；保存失败证据、读取已提交审计后完成，不重复写入。

独立审查发现混合 registry 可能把 offline_fixture 回执误标为真实，`fixture-red2.txt` 复现后修复，最终10项测试含该回归。首次工作区初始化演示队列的旧回执保留其历史内容，不回写粉饰；它们 handler=offline_fixture，绝不作为真实来源证据。真实入库证据只取本次 provider/sg_acra 原始 DTO 及业务事务。审查修复后的补充原生回读验证通过。

初次受限扫描无法读取原模板而记录 template={}，不是空模板；另存只读 `template-before.json` 捕获74文件再与验收后比对，没有覆写初次失败基线。

## E. 外部批准与未完成事项

| 项目 | 当前状态 / 下一步最小准入条件 |
|---|---|
| 新 ACRA 远端版本与新观察入库 | READY_PENDING_EXTERNAL_APPROVAL；没有新观测不能声称来源更新正向实测通过。实现保留旧观察，同版本不同内容/非较新观测拒绝；正向新版需原证据及授权 |
| Overture 真实 DTO → 当前 Worker 业务入库 | UNRESOLVED；旧逐记录权利映射、字段/国家/用途审阅后再批准隔离代表样本，不能借本轮 ACRA 通过升级状态 |
| OSM 真实业务投影 | READY_PENDING_EXTERNAL_APPROVAL；保持 ODbL 隔离、用途/字段/投影审查，D7 仍只证明测试持久化 |
| 新联网与收费来源 | 未批准、未执行；Google Places、地图外部底图及 E-teams 不在本轮接通 |
| 正式客户准入与生产库 | 继续关闭；登记候选不等于法人核实、地点/工厂认定或Sales资格 |

有限联网批准清单（**仅提案，未执行**）：优先 ACRA 官方现有代码中的 data.gov.sg 目录/metadata 及 Filtered Download 端点；国家SG、C分片、primary23951、内部核验；最多6次请求、2MiB响应、20行、费用0；仅存原许可允许的company_name及受控内部来源身份/版本证据；保留规则按原 grant，任何字段/用途不明确即停止。负责人需明确数据版本、执行窗口（建议一次运行、最长1小时）、环境及上述上限；跳转域/版本变更、超额、授权失效、许可不匹配或一次代表样本完成即停止。不自动把提案写成运行授权。

## F. 功能覆盖、遗留台账及运行

更新唯一 `docs/coverage/features.json`，新增 WORKER-RETAINED-INGRESS；复用 LEAD-LIST、LEAD-DETAIL、LEAD-EVIDENCE、PLAN-EXECUTE 等既有ID记录本轮范围。矩阵由生成器产生，不手改。`docs/d6/issues.json` 保留65项历史，向相关问题追加D8分范围证据，不删除D6/D7结论，不把多来源完全闭环宣称已完成。覆盖门禁结果另见本目录证据 `coverage-render.txt` / `coverage-check.txt`；门禁仅表示映射完整，不授予生产权限。

启动：在项目根目录运行 `./desktop/scripts/launch-d8.ps1 -Role admin`，在既有工作区管理器选择上面的 D8 工作区恢复。开发身份到期通过管理器取得新的合法 fixture 会话，不延长旧凭证。`-Dev -WorkspaceId 250104c4-0684-42fd-ba03-5afe774e5b4a` 使用既有 Vite/Tauri 开发流；本轮验证的是独立 EXE，不宣称 HMR 新验收通过。

本轮结束后停止。后续优先处理 Overture 旧权利映射和获准的新版本代表样本；生产身份、真实联网与正式发行仍需单独批准。
