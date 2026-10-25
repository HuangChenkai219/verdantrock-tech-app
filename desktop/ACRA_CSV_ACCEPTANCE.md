# ACRA官方CSV接收与真实入库阻塞修复｜统一验收

日期：2026-10-25，新加坡。结论：**CSV接收、受审封存和原Worker技术衔接已实现并通过离线验证；Windows待审查询及窗口重启在本阶段前一开发EXE通过。最终EXE新增审查材料按钮的原生补验因所属API启动超时未完成；新的真实业务封存、Worker提交与线索库回读未获授权，不能宣布真实业务闭环通过。**

## 官方结构核查与Datastore修复

本轮只读访问官方文档、数据集和许可页面，没有调用Datastore/Filtered API、下载CSV或其他来源。核查时间为2026-10-25；没有可验证的2026-10-24完整文档快照，不回填日期。

- [Datastore官方规范](https://guide.data.gov.sg/developer-guide/dataset-apis/search-and-filter-within-dataset)：成功结构含布尔success、result及resource_id/fields/records；limit/total可选，fields描述项为开放对象。现有代码已兼容字段顺序、可选元数据和_id，未经请求的列不进入业务投影。本轮新增修复：可选描述项type不是业务字段，不再强制其为字符串；任意描述值均丢弃。行字段类型、UEN、23951、Local Company、来源身份和许可仍严格验证。见schema-red.txt与schema-final.txt。
- [官方C数据集](https://data.gov.sg/datasets/d_c0650f23e94c42e7a20921f4c5b75c24/view)按名称首字母C分片，不是混凝土行业分片；页面标注2026-10-14更新。六个现行输入键为uen、entity_name、entity_type_description、entity_status_description、registration_incorporation_date、primary_ssic_code。文字显示标签不代替实际CSV字段校验，CSV列值均按流式输入验证。
- [全集说明](https://data.gov.sg/collections/2/view)有A—Z及Others共27分片。当前CSV只接已审核C，现有配置仅C/Others；长期应逐分片核实ID、版本、schema和字段权利，共用原配置/Worker/去重，不凭C估计全国覆盖，不自动扩大本次GET范围。
- [Filtered文档](https://guide.data.gov.sg/developer-guide/dataset-apis/download-dataset)仍描述GET的可选JSON筛选体；手工CSV不是这个HTTP协议，不伪造六份回执。[开放数据许可](https://data.gov.sg/open-data-licence)允许条款范围内复用并要求来源/访问日期/许可链接署名，排除个人数据及无权许可的第三方权利，不能暗示官方背书。该许可不自动授予内部业务写入、Sales或生产权限。

**D14具体失败项仍未证实。**HTTP200、2527字节、7条records是历史事实；正文未保留，不能证明本轮修复就是当时触发条件。未逆推SHA或重构“真实”正文。

本轮代码修改会改变当前处理代码绑定。旧D15申请文件、execution-binding、批准、意图和D14消耗记录不变；旧绑定现在应安全拒绝reviewed_code_or_proposal_changed，而不是自动重签或沿用历史窗口。新GET若以后需要，必须独立核对当前代码及申请，不因CSV工作放行。

## CSV实际实现

来源管理→真实多来源准备→**接收官方CSV**，复用原Modal、Table和主题。当前限admin/SG开发身份；员工角色不由前端选择。原生选文件，读取路径/文件名/原始字节不暴露给Renderer。仅新增api_acra_csv封闭命令权限，CSP及通用HTTP/Shell/文件权限不放宽。

输入上限128MiB、100万行、128列、每逻辑行64KiB、UTF-8/BOM；本地上传30秒、解析120秒保护。Rust与Python均按块处理并校验完整文件SHA；不把大文件一次性载入内存。临时原始文件结束或失败即关闭清除，临时去重索引只含身份哈希及行摘要，不是第二套业务数据库；最大体量性能未做128MiB/100万行压测。

精确筛选23951/Local Company，通过原ACRAAdapter的UEN、状态、日期、行业及权利规则，最多十条有效候选形成不可变待审对象。整文件继续扫描并校验摘要，重复/冲突/不合格/截断分开统计；同UEN冲突不自动择一。未知列只记数量，地址、电话等未经许可的值不保存。没有合格行不伪造成功线索。

证据为独立**official_csv_file / official_csv_reviewed**契约：文件SHA、投影SHA、官方页面、用户声明下载时间/版本、服务器接收时间、现行RightsGrant及保留期；没有HTTP wire字段。六个登记身份输入按既有受控内部身份合同保留，业务投影仅company_name，不自动扩大字段许可。

五项固定API为catalog、imports、imports/{id}、operations/{key}的GET和receive的POST。接收只形成acra_csv_pending，**不是正式封存或Worker启动**。审核材料从详情只读取得，仍受当前身份及范围控制。未知上传只查询原Key，不能自动重发；原生取消和确定的选择前错误不冒充业务成功。

正式封存服务receive_reviewed_csv要求新的独立authorization_request、当前管理员、SG范围、正确revision、来源/用途/行业、零请求零费用、当前时间、受审文件/投影/代码/配置/权利/保留期绑定；没有批准即拒绝。复用ManagementService的事务、幂等、审计及原回执。原Worker发布、审批、执行和BusinessIngress目标事务继续独立验证。撤权与目标提交串行保护，回执可读不等于可重放执行。

CsvReception/CsvAcraProvider为原接收与Provider上的专用适配；原PublicationService、WorkerService和BusinessIngress只增加精确CSV类型，不放开任意子类、平行Worker或第二权威库。封存服务保留可信宿主边界，普通CSV页面不开放业务封存/执行命令。

## 本轮真实文件情况与证据边界

原生验证期间实际选入的文件与预设synthetic样本不同：45802100字节，SHA256 **f95687759df45b5fc1c1995953ba861294882f8f86d20852799c9f7de9afa547**。服务器扫描141022行，7行命中行业/企业类型，其中4行按现有状态规则排除，3条进入待审投影，47个额外列不保存。没有持久保存完整原始CSV。原待审ID为90e223e1-efcd-4e9c-91b2-b864c29fb018。

负责人已确认这是其手动选择的官方CSV，给出上述C数据集页面、2026-10-25新加坡时间13:17下载（分钟精度）、2026-10-14更新时间。补充声明单独记录于unexpected-selection.json，去掉跟踪参数后的来源URL与原URL分别保留。

**该原接收来自测试表单，原不可变记录的classification仍为synthetic_fixture。**不修改历史回执、不翻转synthetic、不将三条待审记录宣布为新增业务线索。正确真实分类接收及独立来源/权利审核、封存和Worker批准仍待完成；用户提供来源信息不等于这些批准。

再次运行原生上传脚本被自动审批拒绝，原因是脚本无法确保选择指定测试文件，存在再次接收未知/敏感资料风险。本轮停止上传，没有绕过拒绝。改用**没有文件选择或上传代码的纯只读脚本**，验证已存在待审对象及窗口重启回读。该结果不能代替指定synthetic文件原生上传的完整验收，更不能代替真实线索入库。

## 定向测试及Windows结果

- CSV领域24项通过，另1项撤权/目标提交竞争测试通过；原D12 Worker/D16非API回归29项通过、1项明确排除。完整CSV→独立测试审批→原Worker→事务→候选查询→重新打开，是synthetic隔离技术证据，business_ingested=false。
- CSV API与既有Schema定向组合53项曾通过；其后描述type兼容修改及旧代码绑定拒绝适配，Schema最终48项通过，最新CSV API结果见api-final.txt。没有把早期结果当成后续修改后重跑。
- 前端五项回执/未知锁/取消/预发送错误测试通过；Rust37项通过；Windows开发版构建成功。保留首次离线依赖未缓存、链接器系统临时目录拒绝、旧后台未加载新路由及沙箱TestClient挂起的日志；分别改用已缓存HTTP body契约、工作区临时链接目录、所属后台重载和获准localhost环境处理，不下载新依赖、不降低安全规则。
- native-readonly-main.json：本阶段前一实际Windows EXE→固定Rust→Python读取已存在待审资料，关闭/重启窗口后同一摘要及状态回读，无页面运行错误、无新上传、无封存/Worker副作用。该成功JSON曾被同阶段后续失败补验写到同一latest路径，已按当时工具输出原样恢复并注明来源，不能算新EXE成功。最终EXE新增审查材料入口后，后台重载发生workspace_start_timeout/owned_shutdown_incomplete，补验未取得页面连接；失败保留在native-readonly-failed-review-entry.json、native-readonly.json及相关日志。没有因此反复测试22页、绕过进程所有权或伪称最终原生完全通过。
- 源码/控件映射逐项更新唯一features.json，派生矩阵经Render及无漂移门禁；正式库、历史审批/证据、原Workbuddy模板和截图前后核对见integrity.json。自动门禁只是覆盖登记检查，不是业务成功或新权限。

## 日常常设授权迁移

保留研究单次GET批准为独立命名空间；不将D15/D17转换成常设许可。D18已有fixture员工委托/共享预算/撤销/紧急门禁可复用，但不自动变为真实来源授权。

真实来源稳定后，用现有管理对象建立受审来源授权版本，绑定数据集/Provider、国家/行业/字段、内部用途、许可与保留期、凭据引用、累计/每日请求及费用额度；再给员工RBAC范围化执行委托。每次任务检查当前版本、来源权利、员工范围、余额、紧急门禁并记录审计；撤权/过期/来源变更立即阻断新派发，未知请求先对账。新来源、扩大国家/用途/字段/预算或权限，继续走变更审批。允许范围内的日常任务不逐次找负责人。该迁移本轮仅安排，不签发真实常设授权。

## 剩余条件与启动

当前真实GET **0**、真实正式封存 **0**、真实Worker提交 **0**、新业务线索回读 **0**。来源文件已由负责人确认，但正确分类接收与独立批准尚缺；D14具体Schema原因仍未知。全量27分片覆盖、最大文件性能、常设真实来源装配和生产运行均未验收。不得用历史D8或本轮synthetic技术结果补齐这些数字。

开发EXE：desktop/artifacts/windows/verdantrock-desktop-acra-csv.exe。专用薄启动器沿原工作区管理器恢复已有D18隔离API/合法会话，再打开该EXE；不覆盖D18已交付EXE、不生成安装器。仓库根目录：

```powershell
./desktop/scripts/launch-acra-csv.ps1
# 显式停止仅当前所属后台：
./desktop/scripts/launch-acra-csv.ps1 -Stop
```

建议后续仅对负责人提供的官方文件，以真实分类和准确来源信息受控接收，取得独立来源处理、封存及原Worker业务批准后验证少量记录，不重新下载或重跑历史全套阶段。本轮完成权限内工作后停止，不自动执行这些步骤。
