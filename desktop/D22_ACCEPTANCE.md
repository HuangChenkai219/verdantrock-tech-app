# D22 — Single Owner governance / ACRA CSV

结论：新增治理、原生登记、分动作决定和原Worker技术接线已实现；**真实Owner尚未登记，政策未激活，真实业务入库闭环未通过**。不得据此宣布生产就绪。

## 真实结果

| 环节 | 本轮实际状态 |
|---|---|
| 制度确认 | D22用户已确认原则与证据分级；实现为`single_owner_governance.v1` |
| Windows Owner登记 | 0；未代填Windows凭据或代为确认 |
| 政策激活 | 0；必须绑定真实Owner、文件/代码摘要及新鲜验证 |
| 真实来源审核批准 | 0 |
| 原回执迁移Subject | 0；旧D20 Subject及草稿保留 |
| 正式封存 | 0 |
| Worker真实提交 | 0 |
| Windows新增线索及重启回读 | 尚未执行；没有用合成记录代替 |
| 新CSV接收/外部采集 | 0；未重复上传、下载或创建新接收对象 |

原真实回执仍为`7a19d2d5-013a-4d61-9885-bc42ddd7bda4`、revision 0、45,802,100字节、SHA256 `f95687759df45b5fc1c1995953ba861294882f8f86d20852799c9f7de9afa547`，官方声明更新日期2026-10-14；内部观察版本为`csv-observation-sha256:`加文件摘要，二者不混用。实际3条观察；2家历史已知企业、1家在已检查历史中未见。它们不是3家全球净新增企业。原synthetic对象保持原分类。

## 实现与约束

- Windows CredUI/LogonUser验证当前SID，复用M3员工UUID、会话、审计；密码不进入React或API。DPAPI绑定固定工作区和开发EXE；会话失效不退回fixture。该凭据仅为本机隔离身份，不是企业微信或外部法定认证。
- 原管理库持久化Owner、政策、Subject、决定、挑战、操作意图及回执；没有新账号库或平行业务数据库。原双人审批和历史结果保留。
- 政策激活绑定政策文件、代码、Owner UUID及当前验证引用；来源、封存、实际seal、Worker批准与实际排队分开。旧Subject不改写，新Subject引用旧摘要并绑定当前处理代码/权利/配置。
- 来源完整性、人工来源真实性、字段用途与许可分别记录。没有官方数字签章或HTTP wire证明时保持未验证，不伪造原HTTP证据。明确外部双人要求继续阻断，人工声明不能推翻系统硬拒绝。
- `OwnerCsvReception/Provider/Registry`为封闭类型扩展；复用ManagementService、PublicationService、WorkerService、BusinessIngress、UsageLedger及原三库模式。批准后只允许同一隔离`leads.sqlite3`的原业务模型，0外部请求，Sales/CRM/E-teams/生产始终排除。
- 当前配置版本绑定到Worker决定。针对本地已接收文件，发布快照收紧请求与费用到0，不改变原已保存配置、不自动开启调度。原Worker在轮询安全边界刷新受控Registry。
- 原幂等Key、revision、事务回滚与审计保留。副作用前持久化意图；不确定结果只读查询原命令/绑定/队列，不重放副作用。确定的纯验证拒绝有独立终态，不能显示成功。
- 撤权在最终入库管理锁内再次检查；封存决定续批产生新seal并保留旧seal。相同reauth并发请求不会重复撤销已返回会话。

## 验证证据及边界

- 受影响的原CSV/治理/Worker回归：`evidence/d22/business-tests.txt`，46 passed；不代表真实来源业务通过。
- D22审查前集中测试：`evidence/d22/targeted-final.txt`，24 passed。审查后身份验证绑定/并发续验/封存续批等定向验证：`targeted-post-review.txt`，26 passed。
- 前端Owner/CSV/原操作存储：`frontend-final.txt`，29 passed。Rust定向测试49 passed（原生实现任务记录）；构建日志`windows-build-final.txt`。编译成功不代替交互验收。
- 合成正向路径实际经过新Owner决定、原发布/Worker/BusinessIngress，提交后重开查询；另测试撤权、配置版本、恢复、并发。合成材料仅在pytest专用库，未产生真实批准。
- 本机固定D22 EXE窗口已由窗口清单发现。Computer Use选择该窗口时发生`Computer Use app approval timed out`，没有得到审批界面交互证据；未尝试绕过该控制授权。
- API实际启动及固定签名只读状态成功，运行代码摘要与当前源码一致。Owner/政策/目标计数见`evidence/d22/actual-state.json`。启动时修复Owner路由误套旧复核字段检查；按实际105秒冷启动日志，将原有受控等待从60/90秒调为180/210秒，路径/完整性/进程所有权验证不变，窗口启动前检查真实健康就绪。原生标题仍为历史“D5隔离开发工作区”；真实归属为原D18持久工作区ID `d5cf0d0c-4bb4-455c-86b0-9f0fb1542bc1`，没有迁移工作区。
- `integrity.json`验证499项受保护历史文件不变，包括原数据库、授权/回执/历史报告及原模板/截图。覆盖门禁仅验证目录与映射，不授予生产权限。

## 剩余操作与限制

由负责人本人打开系统设置→账号管理→Single Owner治理面板：登记Windows Owner、激活当前政策、生成新Subject、核对来源与权利、分别批准来源和封存、执行已批准seal，再批准Worker并执行。每步读取当前材料及期限；Codex不得代为决定。成功提交后才进行真实列表/详情/来源及重启验收。

当前缺少的是上述真实身份和对象决定，以及获准后的Windows真实业务证据。未签发长期真实来源授权；D18离线常设授权不能当作Owner真实联网常设权利。后续常设授权与EXE更换后的受控主机绑定迁移仍须单独实现/验证，不改变D15/D17旧申请。

运行：在项目根目录执行`./.venv/Scripts/python.exe -I -X utf8 scripts/d22_windows.py`。仅启动本机开发版。`--restart-owned`仅用于重载该工作区原管理器拥有的进程；关闭桌面不停止共享后台。主机绑定不允许静默替换，不制作正式安装包、跨平台发行或生产部署。
