# D17 统一准备检查与阶段报告

日期：2026-10-24（新加坡）。**当前权限内准备检查完成；停于新的负责人GET批准与独立Windows联网许可边界。真实业务闭环尚未通过，can_execute=false。** 本任务指令不构成GET、正式封存或Worker写入批准，没有生成审批、第二审核身份、执行窗口或请求意图。

## 六环节实际结果

| 环节 | D17实际数量 | 状态及证据边界 |
|---|---:|---|
| 真实官方GET | 0次 | 未授权，未发送请求；没有DNS/socket/HTTP连通性探测 |
| 有效真实记录 | 未知 | 无本轮响应，HTTP状态、返回行数、Schema结果均未知；不能写成已查到0条合格记录 |
| 真实待审投影 | 0条 | 固定D15捕获目录不存在；未调用review subject生成或接收操作 |
| 正式封存 | 0条 | 无真实subject，未申请/签发独立封存批准、未调用封存桥 |
| Worker真实业务提交 | 0条 | 未触发Worker，未发放或验证本次数据的业务写入批准 |
| Windows真实回读 | 0条经本轮验证 | 未新增记录，未做真实列表/详情/证据或重启回读；不是Windows查询失败 |

以上数字仅统计D17，绝不覆盖D8历史真实入库、D14旧GET或历史库数量。D14曾HTTP200、2,527字节、records7、response_schema_stopped，其原始正文未保留、批准已消耗；本轮不把历史7行当新资料或Schema通过。

## 执行前核对

本轮直接调用既有`scripts/d16_preflight.py`的只读检查，并在原`scripts/d15_acra_once.py`的固定trial_context内读取status、调用不联网的host.preflight。没有执行`--execute`，没有重做捕获宿主、Worker、事务或数据库。

证据：[本轮预检](../../../desktop/evidence/d17/preflight.json)。

| 检查 | 实际结果 |
|---|---|
| D15完整申请SHA256 | `c30b95df9799359cd6e4ce2e53907e7a441797c4f9a74b1fe0fafe00852a4894`，与原申请及D16一致 |
| 固定URL SHA256 | `11abaed12abeac4888a44344a03ba60fae0622041ab80d0a45684a1a9d7a741f`，未变 |
| 捕获代码SHA256 | `2e302bba96e9bf4039b2aabe54c39843e5ba8f00eaa6de1d5466af0c6456af1c`，与D15 execution-binding及D16一致 |
| 投影处理代码SHA256 | `694a6706415e9fc786c2a0d58613a861ff8f692a9e97801776594cdbec69bfd8`，与D16一致 |
| 请求范围 | ACRA C / SG / primary23951 AND Local Company；1GET、10条、256KiB、30秒请求/35秒总体、0USD；不重试/跳转/分页/备用，未改申请 |
| 当前捕获状态 | READY_PENDING_OWNER_AND_NETWORK_APPROVAL；原宿主实际拒绝`owner_approval_required` |
| 新负责人批准 / 独立Windows联网许可 | 固定证据位置均未安装；本会话D17指令明确不授权真实GET |
| 有效一小时窗口 / 请求意图 / 尝试结果 | 均未建立，不提前消耗执行身份，不回填旧窗口 |
| 独立Windows条件 | 当前平台为Windows，默认TLS证书和hostname校验启用；未测试真实出站连通性，未核实独立出站许可，不能宣称可合法联网 |
| 当前源权利 | 已读取本地现有ACRA配置/RightsGrant，绑定其摘要；仅SG法人、company_name业务字段，登记身份字段按现有受控内部用途，不扩大地址/个人/联系字段 |

本地配置记录Singapore Open Data Licence 1.0及署名/非个人企业字段要求，未设置grant expires_at不等于无限期保存。本次不联网重新核验官方许可，也不把本地权利配置视为本次捕获、保存、封存或业务执行批准。实际获取必须在新批准的字段/用途范围内，投影最多30天且不得超过当前权利有效期；捕获之后仍需重新校验当前RightsGrant、版本及处理代码。数据集正式发布版本仍不能由历史页面日期或wire SHA推定。

## 封存与Worker衔接的当前状态

复用D16 `datastore_reviewed_projection`；wire SHA与projection SHA分别标识原HTTP和允许字段投影，不能互换或用投影伪造原文。真实捕获存在且合法后，才允许生成绑定原申请、批准、意图、实际执行、双摘要、观察时间、保留期、当前代码/配置/权利的subject。

新的正式封存审批必须发生在真实捕获之后，引用该subject，使用当前有效批准/revision及合法独立审核人；不得修改原HTTP回执、延长D14/D15捕获批准或用synthetic材料生成真实审批。本轮**没有指定或核验本次真实业务审核人**，不能推断项目完全不存在第二名管理员；开发fixture、Mock admin和新造第二身份均不满足真实独立审核要求。取得真实subject后须核实另一名有效SG管理员及申请人/审核人的独立性，否则继续阻断。

正式封存不自动授予Worker写入。后续仍需当前有效配置、发布/交接、独立业务执行批准、员工及国家范围、来源/行业/字段权利、预算和版本检查。复用原Worker与BusinessIngress的事务、幂等、重复判定、回滚和回执恢复；未知结果先查询原Key，禁止重新发送GET或盲目写入。不得将既有候选的重复/观察更新计作新增线索。

没有新的真实响应或写入，所以本轮不启动Windows假验收、不创建新空业务工作区、不复测22页，也不重跑D12—D16的大量synthetic测试。D16已有33项技术组和后续5项配置漂移复测属于**历史证据复用**，不是本轮重新执行。正式CRM、Sales、E-teams、生产和长期采集权限均保持未开放。

## 现有长期需求核对与覆盖同步

已核对[正式产品补充](../../product/LEAD_COLLECTION_DAILY_OPERATIONS.md)、[路线图](../platform/DEVELOPMENT_SEQUENCE_AND_NEXT_TASK.md)及唯一`docs/coverage/features.json`：自动独立开关、一键手动、多国家/多层地区/净新增目标、暂停/继续/停止、集中授权、合法日常执行无需逐次审批、独立后台与UI真实接线均已登记。来源稳定后集中实施并一次统一验收，D17只承接D16的真实闭环优先级，不提前启动或授权这些能力。

新缺口ID `COLLECT-MANUAL-TARGET`、`WORKER-RUN-PAUSE`、`WORKER-EMERGENCY-STOP`继续missing / not_wired / not_verified / not_authorized；37项关联旧功能的历史状态和证据不升级。本轮复用 `SOURCE-ACRA-DATASTORE-CAPTURE`、`SOURCE-ACRA-RECEPTION`、`WORKER-RETAINED-INGRESS`及`COVERAGE-GOVERNANCE`记录D17边界。没有新增业务API、Rust能力、控件或业务功能ID。

唯一问题台账`docs/d6/issues.json`按既有ID追加本轮审查，不新建重复清单：`D14-ACRA-ONCE-HOST`仍仅技术已完成；`D14-REAL-RESPONSE-SCHEMA`仍UNRESOLVED；`D14-PENDING-PROJECTION-SEAL`保留技术CLOSED_IMPLEMENTED、父项READY_PENDING_EXTERNAL_APPROVAL。准备检查和覆盖门禁通过不能将父问题改为真实业务通过。

## 本轮验证与完整性

本轮核对范围仅为既有固定宿主、D16代码绑定、原申请、许可配置、权限拒绝、长期需求和目录记录。执行inventory后逐项审核需求文档变化，再执行覆盖Render与无参数门禁；结果见`evidence/d17/coverage-render.txt`、`coverage-check.txt`。没有业务实现变更，因此没有重新运行不受影响的原生页面或历史事务测试。

前后文件检查见`evidence/d17/integrity.json`，保护既有源码、正式/隔离数据库、D14/D15/D16证据、原申请、六份Accepted ADR及Workbuddy模板/截图。本轮只新增D17报告/检查证据、更新入口、台账与唯一目录及生成物，保留所有此前未提交代码，不做Git覆盖或历史改写。

## 负责人下一步决策

本轮停止于审批边界。若决定继续，需先明确批准**上述完整SHA的D15原申请**：1GET、10条、256KiB、30/35秒、0USD、零重试/跳转/分页/备用，以及许可范围内的隔离待审保存/去值结构诊断；不是正式封存、Worker、CRM、Sales或生产批准。随后由独立Windows宿主权限方提供实际出站许可依据，按当前绑定登记新的不超过一小时有效窗口；不能自行声称已有网络权利。

只有两项批准及窗口有效时，才可经现有固定宿主预检、持久单次意图和UsageLedger发送一次请求。成功与否均消耗该次尝试；任何异常都不重试。若取得有效真实投影，再对真实subject申请独立封存审批，封存后另行核验Worker批准；不得提前批准未知材料。

**结论：D17当前可授权准备工作完成，真实GET/Schema/封存/Worker/Windows新数据闭环未执行，不能宣称D17真实业务验收通过。**
