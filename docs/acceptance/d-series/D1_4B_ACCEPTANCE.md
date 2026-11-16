# D1.4-B Windows 隔离验收报告

日期：2026-10-18。结论：**有界 Review 导出闭环通过本机技术验收；Sales资格不足保持拒绝；生产写入和正式发行未授权。** 本轮恢复既有实现，保留原dirty工作区与历史证据。

交付：[Windows开发EXE](../../../desktop/artifacts/windows/verdantrock-desktop-d14b.exe)，SHA-256 `553061f830e234f9e46f9b9efe2773000dc57c5f5e427de427acff94a814b3d4`。启动：项目根目录 `./desktop/scripts/launch-d13.ps1 -ExportWrites`。这是本机未签名开发版，依赖现有Python环境/WebView2；直接打开且无可信配置会保持未连接。

## 已实现并实测成功

原生证据使用实际EXE WebView2的CDP测试 → 真实Rust IPC → localhost Python API → 新隔离SQLite；保存/取消通过真实Windows原生对话框完成，不以浏览器Mock或编译代替。主要环境目录记录于 [environment.json](../../../desktop/evidence/d1_4b/environment.json)。

| 验收项 | 实际证据与范围 |
|---|---|
| 7条历史ACRA、详情/证据及D1.3查询回归 | [e2e.json](../../../desktop/evidence/d1_4b/e2e.json)：7条，真实查询/Worker合成计划与历史，无Mock回退 |
| Review申请、本人历史/详情/审计及真实回执 | 同上：作业 `ddae03e0-ef67-4806-8af0-0d9d45fb8cfb`，7条；[数据库核验](../../../desktop/evidence/d1_4b/integrity.json)：11导出作业、13导出审计、12唯一幂等命令 |
| 下载、原生主动保存、取消 | 2113 bytes，UTF-8 BOM，11列；文件读回SHA-256 `d05cfee7eccd786840612edb0f5aa1f73afe2406f3e1638463655e4e6028506f` 与后台一致；取消无下载记录 |
| 字段与内容 | CSV候选ID与后台7条逐项一致；只有获权业务列和来源/许可/署名，无blocked_fields；空值不补齐。公式注入/特殊字符由既有导出实现及后端回归验证 |
| 身份/RBAC/Sales | 缺身份401、readonly403；sales角色真实申请得到failed / sales_not_eligible，没有可保存Sales文件。Review身份不借用Sales权限 |
| 一次投递、超时、不确定结果 | 原生重复IPC一次POST；服务端提交后故意延迟导致宿主超时，查询原key回执恢复，未重发 |
| 并发、页面中断、断连 | [e2e-delivery.json](../../../desktop/evidence/d1_4b/e2e-delivery.json)：并发一次投递、renderer重载后查回执、API断连准确反馈，无Mock成功 |
| 真实筛选 | 同上：名称筛选1条、地区不匹配0条、精确复核状态筛选；非空地区和其他国家无当前样本，不扩大结论 |
| reject/defer补证 | 原生UI两动作各持久化并撤销；4动作、2undo关联正确，操作者UUID真实；最后销售资格和确认状态保持原值 |
| 22页回归 | e2e.routes完整22页、pageErrors为空，保留五主导航；本轮没有重新做26状态逐像素视觉验收 |
| 启动器 | [launcher-smoke.json](../../../desktop/evidence/d1_4b/launcher-smoke.json)：真实一键启动新隔离API/Worker与EXE，/v1/health就绪，最后只停止本轮所属进程 |

真实保存文件位于 `D:\Thoma\Documents\lead-export-ddae03e0-ef67-4806-8af0-0d9d45fb8cfb.csv`，不含正式数据写回。截图在 [screenshots](../../../desktop/evidence/d1_4b/screenshots)。

## 自动回归与权限检查

- [Python最终日志](../../../desktop/evidence/d1_4b/backend-final-tests.log)：**65 passed**；包含B四项、M3.1、A、M1及已有M3.2模拟发布到Review导出回归。验证幂等并发、当前许可撤销/到期/内容变更、Sales门禁和拒绝审计。
- [前端日志](../../../desktop/evidence/d1_4b/frontend-final-tests.log)：**22 passed**；失联回执查询、未知结果锁定、Sales失败、原生保存回执恢复与不同作业隔离。
- [Rust日志](../../../desktop/evidence/d1_4b/rust-final-tests.log)：**8 passed**；封闭桥、路径/URL/角色注入拒绝、新建保存摘要及不覆盖已有文件。
- [构建日志](../../../desktop/evidence/d1_4b/build-resume.log)：Windows debug/no-bundle成功；本EXE随后完成上述原生验证。
- 功能门禁结果见 [check-result.json](../../coverage/check-result.json)；16项防误报测试包含桌面启动/测试入口扫描回归。此门禁只证明映射和证据一致，不授予业务许可。

能力仅 `allow-api-read / allow-api-review / allow-api-export`；CSP继续限制本地应用，Rust固定127.0.0.1、白名单、超时/大小限制、不跟随重定向、不读代理、不自动重试。renderer不能提交文件路径或CSV字节；原生保存拒绝UNC/设备路径/ADS/非CSV，使用create_new防覆盖。下载在用户选择后再次执行服务端许可/身份/资格与内容摘要核验。

## 正式数据、原模板与进程完整性

[integrity.json](../../../desktop/evidence/d1_4b/integrity.json) 对照 [resume-before.json](../../../desktop/evidence/d1_4b/resume-before.json)：正式三库SHA不变、无新增WAL/SHM；原模板74文件、26基准截图指纹不变。仅隔离库执行integrity_check/FK检查，均ok/0。隔离7候选销售状态未变，reject/defer已撤销。管理会话token未嵌入EXE，真实Provider请求0；所属测试API/Worker已停止，未停止既有共享/其他桌面程序。

## 尚无完整实测证据、保持关闭及延期

- **关闭**：7候选无Sales资格；未取得合格Sales正向原生文件，不能宣布Sales业务可用或生产授权。真实SSO/采集/地图、CRM/研发等未接线部分保留原Mock标识。
- **实现但未完整原生验证**：自定义目录/中文文件名、磁盘满、整个原生进程在写盘中崩溃。默认Documents新建保存与取消已实测；宿主单元测试验证不覆盖。Windows文件写入失败可能留下新建的部分文件，绝不反馈成功；整进程中断后本地结果未知保持锁定，需人工核验，不能换key盲重试。
- **数据限制**：当前桥只开放ACRA来源，最多100条；正向地区、多国/Overture及跨100条历史分页无样本原生证据。历史作业有分页，尝试/审计明确仅本批，不宣称全集。
- **延期**：EXPORT-CLEANUP孤儿临时文件运维；大包>500kB提示；macOS保存/实机与D1.5 Release仍 Deferred / Pending Owner Approval。详见 [延期登记](../platform/DEFERRED_ISSUES_REGISTER.md)。

调试失败记录原样保留：首次对话框默认Documents与测试脚本预期工作区路径不同；之后原生输入工具未成功编辑路径；补充脚本重载后重复寻找演示登录。分别在 initial-save-path-mismatch / dialog-input-limitation / delivery-initial-login-reentry JSON 中留痕。最终完整主流程和补充流程均通过，没有覆盖失败证据。

验收限于上述平台、数据和动作；不等于生产可用、全部页面业务完成或macOS通过。本轮结束，等待负责人审阅。
