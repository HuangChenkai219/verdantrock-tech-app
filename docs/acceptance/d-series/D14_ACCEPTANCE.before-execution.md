# D14 统一实施与验收：执行宿主准备

日期：2026-10-23（新加坡）。**本轮仅完成独立批准前的执行保护与只读衔接；没有发生真实GET，没有新真实封存、业务入库或Windows业务回读。** 不能宣布真实来源闭环通过。

## 真实执行状态

| 项目 | 当前证据与结论 |
|---|---|
| D13原申请 | 原文件逐字节保留；完整SHA256 `6ef23e67451c15adcb396fb8a09772b84e0cfb454b11c8fff2c1ba71d610a905` |
| 精确请求URL SHA256 | `11abaed12abeac4888a44344a03ba60fae0622041ab80d0a45684a1a9d7a741f` |
| 负责人本次真实GET批准 | 未取得；没有生成或安装真实owner授权记录 |
| 独立Windows网络权限 | 未登记/尚待实际执行环境核实；本地测试放行不代表外部来源许可 |
| 真正官方HTTP GET | **未发生，尝试0次，单次意图未创建** |
| 官方返回数量、过滤与字段 | 未知/未验证，不是0行成功 |
| 新真实合规封存、入库 | 本轮未执行；不宣称历史7条或测试观察为新取得资料 |
| Windows新真实数据/重启回读 | 未执行、无新增证据；D13历史synthetic原生证据明确不充作D14真实证据 |
| synthetic与真实隔离 | 本轮虚构审批及内存响应仅pytest临时目录；真实capture目录/授权/数据包均未创建 |

实际只读状态：`desktop/evidence/d14/host-status.json`。真实请求证据目前不存在；不能用测试回执顶替。

## 实现及保护

`src/verdantrock_leads/lead_collection/acra_capture_host.py` 与固定入口 `scripts/d14_acra_once.py` 复用原Datastore请求配置和字段验证。无新数据库、Worker或员工身份体系。默认仅`--status`；普通UI没有执行路由/枚举/Shell权限。

1. 固定官方ACRA C单GET，primary23951 AND Local Company，6个原申请字段，10行/256KiB、socket30秒/整体35秒、0 USD、零重试/跳转/分页/备用。申请完整文件hash及URL hash不匹配立即拒绝，不更新原申请的can_execute=false。
2. 负责人批准与独立Windows联网许可为两份可信宿主操作证据，分别绑定批准ID、申请/请求/当前宿主代码hash、引用及不超过1小时的窗口。此记录不是M3员工或业务授权，也不自动生成。两者缺失/过期/错hash均在意图和网络动作前拒绝。
3. 单次意图以独占创建并fsync，早于Popen；nonce通过stdin传给唯一子进程，子进程再独占消费attempt，核对批准记录hash。意图存在即禁止再次dispatch，成功、失败、未知、启动失败均不释放次数；无reset/retry入口。
4. 使用真实base Python进程，避免venv转发器仅被终止。父进程35秒硬截止只终止拥有的子进程；子进程自身独立看门狗应对父进程中断。禁止代理隧道，TLS证书/hostname验证，无环境代理/凭据或重定向处理。
5. 消费体不超过256KiB，拒绝压缩、声明超限及不完整长度；未知长度恰好达到上限但无法证明EOF时拒绝，不读取cap+1探针。阶段日志仅时间、固定阶段、数量/HTTP状态，不保存原始错误、凭据、Cookies或服务器正文。
6. 完整响应才产生实际wire SHA。无记录、无有效候选、重复源ID、过滤/格式/权限异常分别停止。请求计量、实际响应、原始摘要、待审投影、正式封存、Worker提交不混为一谈；不能把请求意图当作已到达远端。

## 响应与后续业务边界

原申请要求raw response transient。本宿主在临时内存验证后，仅保存获准六字段的最小**非业务待审投影**至固定隔离目录 `data/test_tmp/d14_acra_capture`；wire hash与projection hash明确不同，receipt不冒充raw body。API/Worker/CRM均不直接读取该投影。当前权利检查失败只保存计量/摘要，不保存投影。待审资料有保留期限，读取时重新核对原意图、批准文件hash、消费记录、捕获时批准窗口、完整性、当前字段权利和保留期限；这不是新GET或延长网络批准。

**投影到正式seal仍保持阻断。** D13原接收器要求实际响应hash与原一小时封存/独立批准窗口，不能把重建JSON当原始响应。自动审批拒绝了曾拟议的projection-proof延长30天及改变批准窗口校验补丁，认为可能削弱授权边界；该补丁未落地。`capture_authority`原逻辑和原窗口完整保留。不回填valid_from、不延长旧expires_at、不替换回执或通过CLI写库。

因此，本次可单独批准**一次真实查询与许可范围内的待审接收**。即使取得响应，也应先标记“真实获取成功，业务入库待批/衔接待审”，不会自动封存或提交。后续投影证据如何进入原seal，仍须在保持原身份、权利和审批约束下明确审查；这项缺口不妨碍本轮按原范围验证官方查询，但本报告不宣称已经解决最终业务闭环。

独立业务准入满足后，继续复用原管理审批、ReceivedAcraProvider、Worker与BusinessIngress；Sales/CRM/E-teams/生产写入均不在本次外部查询批准内。OSM/BBBike保持原状态，不新增请求。

## 验证范围

`capture-red.txt`、`projection-red.txt`、`classification-red.txt`保留实现前失败。`seal-refactor-red.txt`记录抽取验证函数时发现的局部NameError，已修复，不覆盖失败证据。

`targeted-final.txt`：31项定向测试通过，包含缺失/错范围/过期owner与network拒绝、单次意图、无盲重发、严格体上限、成功/空结果/重复身份分类、原Worker封存回归、原批准窗口不变、错误nonce/批准文件替换/重复child消费/硬链接拒绝，以及既有只读API的401/403/405/未知参数拒绝。成功响应测试使用内存HTTP，不能当真实官方响应。

两项截止验证确实运行Windows本机进程：无网络sleep子进程由父进程硬终止；独立子进程看门狗自行退出。测试不是将mock timeout当硬截止证明。只读独立最终复核未发现Critical/Important实现缺陷；补充了其中建议的本地失败用例。Windows reparse/junction分支有显式拒绝代码，但未单独创建真实junction验证，保留为测试证据缺口。

本轮未重跑22普通页面、CRM/研发、D1—D13全量测试，也未重新打包EXE。

公开API仅在原 `/v1/experience/acra-reception` 附加execution_host诊断，沿用SG/tasks_read。原桌面“查看封存、限制与原事务回执”详情可呈现该后端对象；此项为现有UI入口复用及后端验证，**没有新原生点击证据**，不提升Windows E2E状态。没有普通UI触发真实外部请求的能力。

覆盖矩阵与原问题台账按真实状态更新；153功能/1767控件/197 API/607源码/219需求文档，17项覆盖机制测试通过。生成与无参数漂移门禁见coverage-render.txt/coverage-check.txt，business_acceptance=false。自动覆盖门禁仅证明映射/审查与派生文件一致，不证明官方查询或业务验收通过。完整性证据见 `desktop/evidence/d14/integrity.json`，112份受保护文件、24个既有数据库完整性正常且hash未变，原申请、正式三库、旧工作区/历史授权证据、原Workbuddy74文件/26截图及D13开发EXE未变化。

## 最短批准步骤

负责人如决定执行，回复：

> 批准D13原申请（完整文件SHA256：6ef23e67451c15adcb396fb8a09772b84e0cfb454b11c8fff2c1ba71d610a905）的ACRA C单次GET，最多10行/256KiB，30秒socket/35秒总体，0 USD、零重试/跳转/分页/备用；仅隔离接收与待审保存，不授权业务封存、Worker入库、CRM、Sales或生产写入。

不需要手工改文件。收到明确批准后，再核实独立Windows宿主的实际联网许可，登记本次新一小时窗口和两份绑定当前代码hash的操作证据；任一条件缺失就不执行。此前D10或D13批准/验收不会自动沿用。本轮未生成活跃批准、不运行`--execute`。

可安全查询准备状态：

```powershell
./.venv/Scripts/python.exe -X utf8 scripts/d14_acra_once.py --status
```

一旦存在意图，不删除/重置：只查询原状态和回执。若真实请求超时或异常，停止该一次性任务，保留证据；任何新请求都需新的独立批准和范围审查。
