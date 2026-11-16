# D19 统一实施与验收报告

日期：2026-10-25。范围：最终Windows开发版启动、用户主动选择并确认官方CSV、独立真实分类接收保护及原业务链路准入。正式发行仍为 Deferred / Pending Owner Approval。

## 验收结论与实际数量

**有限技术通过，真实业务闭环未通过；停在用户重新选择确认及后续独立批准边界。** 不把历史synthetic待审对象改成真实来源，不把测试、HTTP成功、组件编译或窗口打开计为业务入库。

| 环节 | D19实际结果 |
|---|---|
| 原生API启动 | 原所属工作区恢复成功；API监听阶段实测18.352秒，最终EXE读取当前API、审查材料及窗口重启回读通过 |
| 新的real_official_csv接收 | 0；已打开用户操作窗口，观察期内未产生新回执；脚本选择/确认动作0次 |
| 本次重新核验合格真实候选 | 尚未执行；历史文件扫描141,022行、筛出3条是旧synthetic接收证据，不能计为本次真实准入 |
| 新的真实待审投影 | 0 |
| 正式封存 | 0；没有独立当前封存批准 |
| Worker真实业务提交 | 0；没有封存、发布与业务提交批准 |
| Windows新增真实线索及重启回读 | 未执行；无本次已提交的真实候选 |
| 实际外部GET/下载/生产写入 | 全部0 |

当前状态取自 `evidence/d19/manual-receive.json`、`native-read.json`、`start-fixed.json`，并非Mock业务成功。独立授权不足时保持关闭。

## 启动与恢复修复

保留D18原隔离工作区 `d5cf0d0c-4bb4-455c-86b0-9f0fb1542bc1` 及既有客户、研发、线索资料。增加validate/import/compose/routes/listener阶段诊断，日志不输出凭据或业务行值。本次冷启动实际验证约7.840秒，导入完成13.660秒，服务装配16.006秒，路由18.249秒，监听18.352秒。

修复确定存在的问题：子进程/管理器有界启动预算分别调整为60/90秒；停止预算25秒覆盖两个所属子进程的安全退出上限；一个子进程清理失败不再跳过另一个；清理失败记录 `stop_incomplete`/`cleanup_unverified`，不假报全部停止；同工作区未归属的内部API/Worker即使未监听也阻断启动，不终止或接管未知进程。保留路径、版本、数据库完整性、身份有效期与进程归属验证。

历史最后一次超时的精确卡点缺少当时阶段日志，**仍无法确定**。诊断尝试中20秒faulthandler栈显示事件循环等待；API已经健康，不能据此宣称死锁。修复后的阶段日志及原生结果另存，不修改旧失败证据。

## 新接收流程与安全边界

原生 `api_acra_csv` 采用封闭枚举 Select / Confirm / Cancel / Catalog / Imports / Detail / Receipt。旧单步Receive不能反序列化；Renderer不能提供路径、任意URL、文件字节、角色或通用文件访问。

用户点击“选择CSV并验证”，原生系统选择器取得文件，可信宿主保留只读句柄及父路径保护，64KiB分块计算摘要，显示实际文件名、字节数、SHA、当前员工、有效期及来源声明。只接受已登记45,802,100字节与SHA `f95687759df45b5fc1c1995953ba861294882f8f86d20852799c9f7de9afa547`。固定C数据集、官方页面、2026-10-14版本及负责人声明的2026-10-25 13:17新加坡下载时间（分钟精度）。不匹配在发送前拒绝。

选择本身不上传。用户核对后勾选并点击“确认发送此CSV到隔离待审”，创建新操作UUID，复验当前身份/RBAC/SG范围、权利目录、同一只读句柄摘要及10分钟期限。API再次检查新分类、精确大小/摘要/元数据、实际流摘要、行结构及原来源权利。旧 `user_supplied_official_claim` 仅可读，不接受为新真实上传。原synthetic记录 `90e223e1-efcd-4e9c-91b2-b864c29fb018` 保持原分类及回执。

重复IPC在首次await及选择令牌消费前预留同一操作ID；重复投递只返回查询原回执状态，不可能误用422清除未知结果锁。未知或中断仅查询原Key；不重发、不复活选择令牌。取消/过期释放只读句柄，不删除文件。审核材料随身份变化清空并丢弃旧身份异步回包。

`real_official_csv` 是独立登记接收分类，**不等于来源已独立审核、许可扩大、正式封存或生产授权**。CSV证据使用文件SHA与投影SHA，不伪造HTTP wire。未许可列不保存，不进入业务投影。

## 原Worker与审批衔接

复用既有 `official_csv_reviewed`、`csv_review_subject`、`receive_reviewed_csv`、ManagementService、CsvAcraProvider/Registry、PublicationService、WorkerService与BusinessIngress。未增加平行数据库或Worker。

收到新的真实待审回执后，才可生成绑定其ID、revision、文件/投影摘要、当前配置/代码及权利状态的当前review subject。现在没有该对象，不能制造批准申请中的假ID/摘要。现有审查材料按钮已真实接公开只读API。

正式封存须新的独立审核员工与当前有效业务授权；随后仍须原配置发布、当前Worker业务权限、国家/预算及字段许可。当前D18启动器的固定离线Registry不会自动激活新CSV；合法封存后需按现有受控装配切换到批准的CSV来源。该实际运行尚未获批/验证，不能把Provider类存在计为真实Worker提交。Sales、CRM转换、E-teams保持关闭。

## 定向验证与证据

- `evidence/d19/file-confirm-report.md`：实现范围；前端115项、Rust41项及CSV专项7项的初次离线结果、类型和Vite构建记录。该报告不宣称真实文件接收。
- `csv-flow-final.txt`：最终CSV状态流9项通过，含重复投递保持原Key。
- `admission-host.txt`：登记及API拒绝3项通过；不匹配大小/摘要、旧分类不会产生pending或seal。沙箱内ASGI测试未返回，停止该测试后在独立本机环境执行同一定向测试；无外部请求。
- `startup-final.txt`：启动预算、所有子进程清理、孤儿识别与不完整停止状态4项通过；旧失败日志保留。
- `native-read.json`：最终EXE真实API、审查按钮、旧synthetic不变及关闭窗口重启回读；未执行上传、封存或业务提交。
- 最终开发EXE SHA256：`1c5c4884fc259a919ef06ecfb95f14bd27bac009239c9a17503d7f701a977670`。修复后初次复验的直接hash导航未到目标页而超时；该失败JSON保留。随后通过软件实际“线索采集 → 数据源管理”入口完成相同只读及窗口重启验证，未改产品路由或权限。
- 最终Rust、构建日志及独立代码复核见 `rust-confirmation-final.txt`（42项通过）、`windows-build-releasecheck.txt`、`review.md`；以文件内实际结果为准。没有重复22页或D1—D18全量验收。
- `integrity.json`：412个受保护文件摘要不变，24个SQLite的integrity与foreign_key检查通过；Workbuddy74文件及26截图基准不变。历史授权、D14请求和原CSV证据保留。

功能目录更新 `SOURCE-ACRA-CSV`、`WORKSPACE-DEVELOPMENT` 及对应控件；后端、API接线、原生只读、实际真实接收与生产授权分别记录。覆盖门禁只表示映射和变化复核完整。

## Windows运行与剩余动作

从项目根目录执行 `./desktop/scripts/launch-d19.ps1`，使用原隔离工作区及合法开发会话；开发EXE为 `desktop/artifacts/windows/verdantrock-desktop-d19.exe`。只停止本工作区服务时执行同启动器 `-Stop`。不生成正式安装器。

负责人下一步只需在“数据来源 → 真实多来源准备 → SG → 接收官方CSV”主动选择此前同一文件，核对宿主显示后确认隔离待审。没有选择、摘要不符或会话不合法时停止。

新真实回执产生后，再审查实际候选及当前来源权利，形成绑定真实证据的封存申请，并取得独立封存与Worker业务批准。当前不签发、不代批、不回填窗口。唯一遗留项仍为 `ACRA-CSV-REAL-ADMISSION`；本次技术修复不关闭其真实业务验收条件。
