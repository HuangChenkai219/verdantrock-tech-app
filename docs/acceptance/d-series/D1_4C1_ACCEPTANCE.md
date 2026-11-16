# D1.4-C1 Windows 隔离配置验收

2026-10-18。**结论：七类配置草稿的Windows真实UI闭环通过有界技术验收，生产权限未开放。** 新增、编辑、保存后重读、版本冲突、权限拒绝、批量、版本审计及未生效反馈均有真实证据；不代表已发布或应用于Worker。

交付：[开发EXE](../../../desktop/artifacts/windows/verdantrock-desktop-d14c1.exe)，SHA-256 `e42ba1d33fc6181aa9169a6e91134cf8fe7130ab92b6e83899a4cecd03806bbc`。

项目根目录执行：

```powershell
./desktop/scripts/launch-d13.ps1 -ConfigurationWrites -Role admin
```

这是新隔离环境中的明确admin fixture，非生产员工或前端提权。默认researcher在配置页收到真实403；无可信配置直接打开EXE仍未连接。依赖本机已有Python环境/WebView2。启动器输出的精确StopDirectory只清理自身环境，关闭窗口不停止共享后台。

## 原生证据

实际Windows EXE的WebView2 → Rust IPC → localhost M3.1 → 新隔离管理库。测试通过真实页面按钮/表单操作，未以浏览器Mock或编译结果替代。主证据：[e2e.json](../../../desktop/evidence/d1_4c1/e2e.json)、[逐字段原生重读](../../../desktop/evidence/d1_4c1/e2e-readback.json)、[隔离环境](../../../desktop/evidence/d1_4c1/environment.json)。截图见 [screenshots](../../../desktop/evidence/d1_4c1/screenshots)。

| 验收 | 实际结果 |
|---|---|
| 七类新增及编辑 | 国家、地区、行业、关键词/排除词、组合搜索、Provider、执行策略全部由UI保存并重读；UUID由后台生成，更新保留UUID并递增revision |
| 字段正确 | 二次独立原生只读重开七类表单，逐字段比较名称、优先级、多语言数组、Provider组合、时区/频率/预算；与后台GET及SQLite持久化一致，未新增写入 |
| 国家/地区 | SG/MY已存草稿、state→city→district父链；切国后旧parent/bbox清空，选项不含原国地区；没有演示权威地区混入 |
| 版本冲突 | 原生表单旧版本遇实际并发PUT返回409/revision_conflict，不覆盖已保存数据；主动重新读取后正常保存 |
| 权限/异常 | researcher403、缺身份401、非法值422；删除/发布/任意URL/角色/业务ID等原生注入拒绝 |
| 幂等/不确定写入 | 并发IPC一次POST；提交后延迟引发真实宿主超时，通过原key回执恢复；renderer重载后查询恢复，未重发 |
| 批量 | UI两项原子新增、单项batch既有回执结构；重复自然键409全批回滚，无半批写入 |
| 草稿/发布/Worker | 单项启用/停用仅改草稿期望值；effective=false、发布快照0；真实Worker计划/执行历史前后相同，无新授权或任务 |
| 历史与激活 | Drawer读取真实版本审计与saved_revision、effective、published_snapshots、blocked_reasons；无伪激活操作 |
| 回归 | 22路由遍历，无pageErrors；1440×900及1280×800为WebView内容区检查；7条历史ACRA查询及B的Review导出申请仍返回真实7条 |
| 启动器 | [launcher-smoke.json](../../../desktop/evidence/d1_4c1/launcher-smoke.json)：交付EXE真实启动、管理身份/schema/空新库就绪，最终所属进程已停止 |

行定位调试记录保留：首轮以整行包含ID定位，误命中子地区的parent_id；第二次测试错误假定checkbox带ID。两次均为测试选择器问题，未篡改后台或清除草稿。最终采用精确ID单元格，在同一EXE/同一第二轮隔离环境中续测；七类创建和空库证据来自 [保留的创建记录](../../../desktop/evidence/d1_4c1/e2e-creation-before-row-fix.json)，主JSON显式记录该关联，后续编辑/异常闭环及独立重读全部完成。首次不同环境记录仍保留。

补充系统窗口捕获返回了非目标界面，未计入UI验收；有效UI证据是实际EXE内WebView2的原生交互及截图。启动进程/窗口元信息与API就绪另有记录，不用它们替代业务E2E。

## 测试与完整性

- [Python针对性回归](../../../desktop/evidence/d1_4c1/backend-tests.log)：**35 passed**（新配置回执、M3.1、D1.4-A/B）。
- [前端回归](../../../desktop/evidence/d1_4c1/frontend-tests-final.log)：**32 passed**，含超时锁定、不同回执、batch单项形状、层级/多语言与异步失效回归。
- [Rust回归](../../../desktop/evidence/d1_4c1/rust-green.log)：**9 passed**，含新固定配置操作和原有复核/导出安全面。
- [Windows构建](../../../desktop/evidence/d1_4c1/windows-build-final.log)：debug/no-bundle成功，随后取得上述原生证据。>500kB bundle提示继续登记，未降低阈值伪报消除。
- [覆盖门禁](../../coverage/check-result.json)：17项反误报测试与本机只检查门禁，含动态字段名/锁定属性扫描；状态不推导生产授权。
- [只读持久化/保护核验](../../../desktop/evidence/d1_4c1/integrity.json)：**18条配置、7类、32条配置审计、29条唯一管理命令**，原生重读值与隔离SQLite一致；integrity ok/FK错误0；publication与authorization_request对象均0。
- 正式三库SHA与本轮 [before.json](../../../desktop/evidence/d1_4c1/before.json) 相同；7条候选销售/复核状态不变。原模板74文件、26截图及原CSS不变，真实Provider请求0，token未嵌入EXE。
- [实际阶段边界](../../../desktop/evidence/d1_4c1/phase-boundaries-final.json)：任务、授权请求、发布及员工POST全部403。本轮自有API/Worker及测试窗口已停止，其他已有桌面/共享后台未停止。

## 未接通、关闭与延期

- CONFIG-DELETE、去重配置、批量更新/启停、历史值回滚：没有本轮可用Typed API/接线，保留禁用入口；不存在假成功。
- 配置发布、激活、授权审批、Worker任务控制：C2/C3未启动；保存和草稿enabled不授予使用权或采集执行权。
- 引用目录有界读取最多1000条，超出时错误提示并关闭相关写入；跨大样本分页尚无原生证据。列表搜索只作用于当前后台批次，真实总量未知。
- 查无幂等回执的未知写入保持锁定，人工对账终态暂未提供；不删除pending或换key重发。此情况有自动化状态测试，原生已验证“后台已提交”的超时与renderer恢复，不扩大到所有进程崩溃场景。
- 来源管理、系统设置等其他页面未同步变为真实配置页；CRM/研发等仍保留原Mock/未接线。真实SSO、采集、地图与生产授权关闭。
- macOS、正式发行/安装器/签名/更新仍 Deferred / Pending Owner Approval。

本轮停止于D1.4-C1，等待负责人审阅，不自动开始C2/C3。
