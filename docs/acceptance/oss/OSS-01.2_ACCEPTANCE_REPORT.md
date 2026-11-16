# OSS-01.2 地理数据离线读取替代原型验收报告

## 1. 任务基本信息

| 项目 | 实际记录 |
|---|---|
| 日期 | 2026-11-15 |
| 工作区 | `D:\Thoma\Codex files\verdantrock-tech-app` |
| 分支 / HEAD | `main / 936696d5d44dfacbc26415bf59d56bc88dce1fad` |
| 任务前状态 | 工作区、暂存区干净，无未跟踪文件 |
| 原型目录 | `prototypes/oss_01_2/` |
| 证据目录 | `docs/oss/evidence/oss_01_2/` |
| 隔离环境及输入 | `.pytest-tmp/oss-01-2/`，不加入生产依赖或正式数据目录 |
| 总结论 | **部分通过：Arrow、DuckDB 离线原型取得一致性及资源实测；Overture 官方工具运行和完整固定构建依赖终审仍未完成，不能宣布全部验收通过。** |

## 2. 目标、范围与前置归档

按照负责人要求先建立统一验收规范，再归档 OSS-01.0/01.1，最后执行本原型。统一入口为 `docs/acceptance/README.md`，根 AGENTS.md 已建立执行要求；历史阶段文件不搬迁、不覆盖。

两份原始报告从当前聊天已发送的 final 消息取回，完整正文保留在对应报告附录和 `docs/oss/evidence/history/*_original.txt`。`verification.json` 证明归档正文一致（仅规范末尾换行），并核对现存 Word 底稿。原 OSS-01.0 的版本结论为当时本地/公开远程均为 936696d，831a201/554d594 是历史比较点。本次未访问远程 Git，也未重做历史研究。原 OSS-01.0 的旧任务建议原样保留，后续路线以 OSS-01.1 及本次负责人指令为准。

本轮仅做本地文件读取、原型测试、证据与文档维护。没有启动真实采集、访问供应商 API、消耗授权/Usage、迁移或写入正式数据库。未改生产 Worker、BusinessIngress、来源策略、发送围栏、API、前端、Rust、启动器或生产依赖。

## 3. 现有实现与实际调用关系

| 实现 | 已核对行为 | 原型处理 |
|---|---|---|
| `src/verdantrock_leads/providers.py::OvertureAdapter.iter_places` | 已复用 Arrow Dataset，固定列、bbox 相交过滤、原始行 limit、解码计数，再调用 `adapt_overture` | 用只替换 S3 文件系统/数据集解析的本地 I/O 接缝测试原函数；固定 release，拒绝网络；不修改源码 |
| `providers.py::adapt_overture` | 公司字段、bbox xmin/ymin、地址、来源 license/dataset/update_time、taxonomy 及中立 DTO 映射 | 所有候选复用同一映射，未替换业务规则 |
| `multi_source/overture.py::OvertureSource.search` | 原请求计量及来源包装 | 本轮不调用，不触碰 UsageLedger |
| `multi_source/overture_controlled/local_locator.py::select_local_records` | 受信字节清单、SHA/大小/地域/扫描/解码上限、行组筛选、原子返回 | 作为现有离线参考路径，真实函数读取同一文件 |
| `multi_source/overture_controlled/parquet.py` | 受控 Range、footer 摘要、字段权利、解码上界和请求计量 | 只静态核对并保留；通用 SQL/Arrow 不能接管这些职责 |
| `lead_collection/provider_protocol.py::run_offline_query` | 现有 fixture 摘要及离线业务 DTO | 引用其固定文件，运行三个已有本地读取定向回归；不调用正式业务入库 |

现有 SG 文件 SHA256 为 `aab0456463f9987017857b427ea6dd51466422f921580ce2cc1e570a3871ae9c`，3634 字节、2 条合成记录，只有 `id/names/bbox`。完整 OvertureAdapter 拒绝此简化 Schema 是正确行为，不是此次发现的生产缺陷。配置中的国家名称不能据此认定已具备真实国家数据源。

## 4. 技术实现与隔离环境

新增原型采用三个读取路径：原 `select_local_records`、Arrow Dataset 单线程有界批次、DuckDB 内存数据库固定 SELECT。原来已使用 Arrow，本轮评估的是扫描方式与 SQL 引擎价值，不是从自主 Parquet 解码器迁移。

- 生产 Python：3.14.5；已有 PyArrow 23.0.1，无新生产安装。
- DuckDB：1.5.3，来自本机已有 cp312 Windows 缓存。独立 Python 3.12.14 环境离线复制，RECORD 验证 53 项，无摘要不一致；缓存来源不是本轮重新取得的上游构建来源鉴证。
- `prepare_environment.py` 仅使用显式本地缓存，验证 RECORD、建立独立 venv，不联网下载。初次 uv 尝试因沙箱缓存权限失败，改用本地离线复制；没有降低系统安全策略。
- DuckDB：单线程、64MB 引擎预算、禁止临时磁盘溢出、关闭扩展自动安装/加载、仅允许输入目录、关闭 external access 并锁定配置。固定 SELECT 使用文件原始行序保持 limit 语义；不是新业务数据库或第二账本。
- Arrow：64 行批次、单线程、关闭预读；解码量阈值拒绝超限。解码字节阈值不等于硬性 RSS 上限。
- 所有性能子进程设置 45 秒超时及 512MiB RSS 看门狗。Windows 原生进程计数器记录峰值工作集和私有提交量；RSS 看门狗不等同于系统级硬内存配额，也不能取代引擎和解码限制。
- Python 审计钩子阻断 socket/SQLite；原适配器网络 I/O 被替换为本地接缝。DuckDB 另实测外部 URL 在引擎配置处被拒绝。该证据证明本原型路径，不宣称全机操作系统级流量抓包。
- Overture 官方 `overturemaps` 包/CLI 未安装，也没有发现可复用缓存；本轮不下载，因此运行对照为 **BLOCKED / NOT RUN**。仅保留上轮实际读取的官方 manifest 副本作为历史静态资料，不能冒充固定正式版本运行证据。

## 5. 输入、输出一致性和兼容性

完整输入清单、Schema、SHA256、大小和来源版本见 `input-manifest.json`。

1. 原始 SG 两行文件：同一文件、同一 bbox、同一三列投影，对照正常范围、边界相交、全范围、空范围，三个路径逐字段相等。
2. 扩展规模文件：由原合成样本派生 8000 行，753553 字节，行组大小 16；明确合成标记。相同条件返回 250 行，完整记录及顺序一致。
3. 完整字段扩展样本：7 条合成原始记录，带来源、许可、地址、taxonomy、空列表/null、无效身份及边界位置。原适配器与候选共享原业务映射，输出一致；来源 release 和 manifest SHA 可追溯。
4. 合成 v2：version 从 int64 改为 int32，增加未选字段；显式投影结果保持一致，新增字段没有进入结果。
5. 必要字段缺失、bbox 变为字符串：三个路径均拒绝，不默认补值。
6. 原始行 limit 在校验/映射前生效，包括无效行；未将上限擅自解释为合格企业数量。

合成 v1/v2 只是受控 Schema 演进样本，不是两个真实官方发行版本。没有合法的本地真实发行文件，真实版本兼容与 GeoParquet WKB/CRS 扩展验证为 **NOT RUN**；本原型只验证当前代码使用的 bbox 字段，不声称验证了完整 GIS 几何处理。国家/地域、数据许可和来源真实性仍依原受信清单及权利服务，不能由文件过滤结果推断。

## 6. 实际测试与原始结果

| 组别 | 原始文件 | 实际结果 |
|---|---|---|
| 测试先行阶段 | `red.log`、`red.xml` | 原型未实现时收集错误 1，`ModuleNotFoundError: readers`；保留，不计入最终 PASS |
| 原型定向单测 | `first.log`、`first.xml`；`review-green.log/xml` | 首轮 11 PASS；补充输入拒绝与审计分类后最终 18 PASS、0 FAIL，复测不重复累计 |
| 三路径集成及资源用例 | `comparison-first.log`、`comparison.xml`、`comparison-results.json` | 14 个独立用例 PASS、0 FAIL；12 次计时子进程属于同一个资源用例，不另加通过数 |
| 原离线读取回归 | `regression.log`、`regression.xml` | 3 PASS、0 FAIL，只运行相关现有读取测试 |
| 目录覆盖测试/生成/漂移 | `coverage-*.log`、`coverage.xml` | 18 PASS、0 FAIL；生成及只读复查均无目录错误，不计为候选组件集成测试 |
| Overture 官方包/CLI 实测 | `comparison-results.json#/official_tool` | BLOCKED，NOT RUN |
| 真实数据发行、多机、Windows 桌面界面/安装包 | 无执行证据 | NOT RUN；本轮无 UI 修改，不冒充原生桌面验收 |
| 真实 Owner/来源授权、真实采集和正式入库 | 不在授权范围 | NOT_APPLICABLE，未实施 |

原型及相关读取范围合计 **35 项最终测试/场景记录通过、0 个最终失败**（18 单测＋14 集成场景＋3 既有回归），包括不同层次对同一边界的覆盖，不换算为 35 项不同业务能力。目录门禁独立列出，复测与计时样本不再累计。早期配置试验中的 `allowed_directories` 不能在 DuckDB connect config 设置的错误已通过先初始化连接、再受控设置并锁定配置解决，首次现象保留在 `setup-attempts.json`；没有改安全门禁。

最终只读复核发现 UNC/device 路径可能在拒绝前进入 Windows 原生解析，已提升为本原型必须修复的离线边界问题。新增 6 项不访问真实共享目录的早拒绝测试和 1 项审计分类测试，先取得 7 FAIL 的 `review-red.xml/log`，再修复取得完整单测 18 PASS。修复仅提前拒绝 UNC/device/盘符相对路径，且审计只允许本轮精确登记的派生目录变化；没有业务安全契约变化。正常三路径读取及完整映射另以 `review-smoke.json` 复查，不计为新增用例。

### 性能条件与实测

同一 8000 行合成文件、相同 bbox、相同三列输出 250 行；每引擎预热 1 次，3 个独立进程计时，文件缓存未清空。计时包括各自读取入口校验和扫描，进程总时间另列；原入口还包含清单摘要、预解码边界等候选未替代的职责，因此不构成严格同职责性能排名。

| 路径 | 扫描时间中位数 | 进程总时间中位数 | 峰值工作集最大值 | 峰值私有提交量最大值 |
|---|---:|---:|---:|---:|
| 原离线 Locator | 1.3705 s | 6.7614 s | 103.44 MiB | 303.07 MiB |
| Arrow Dataset | 0.5588 s | 6.1275 s | 108.93 MiB | 307.41 MiB |
| DuckDB | 0.6363 s | 4.3642 s | 65.21 MiB | 50.63 MiB |

完整逐次数据见 `performance.json`。不同 Python 版本、导入链及安全校验成本不同；该小样本不能外推全球数据速度、长期资源占用或可靠节省比例。Arrow 在此样本更快但工作集略高，不能直接声称“全面更好”。DuckDB 1KB 引擎限额试验按预期拒绝，没有运行超额任务。

CPU 利用率、CPU 时间及磁盘吞吐专项未测，标记 NOT RUN；线程数配置不能代替 CPU 实测。本轮资源结论限于耗时、内存峰值、引擎/解码上限和进程超时。

## 7. 许可证与依赖审查

- PyArrow 23.0.1：Apache-2.0；基础 METADATA 无额外必需 Python 依赖。756 个 RECORD 摘要验证通过；随轮子提供的 LICENSE/NOTICE 已复制，包含 BSD/MIT/Boost 及第三方声明和专利文本，不能只保留 Apache 标题。
- DuckDB 1.5.3：核心 LICENSE 为 MIT；基础安装无必需外部 Python 依赖，`all` 中 fsspec/numpy/pandas/pyarrow/IPython 等为未安装 extras。Spark experimental 子树另有 Apache LICENSE，单独保留，不用 MIT 覆盖它。
- Overture 官方工具：历史官方 manifest 声明 MIT，依赖 click/colorama/orjson/pyfiglet/pyarrow/shapely/numpy/tqdm；manifest 为上轮研究的 main 资料、version 占位 0.0.0，不是本轮固定正式发行包。实际固定依赖安装与许可证闭包审查 **BLOCKED / NOT RUN**。
- 本轮审查了实际运行的基础分发 metadata、RECORD、LICENSE/NOTICE 及未安装 extras。完整原生构建 SBOM、可选扩展、所有二进制传递依赖逐项来源及漏洞终审尚未完成。不能据此批准正式打包、分发或生产依赖接管。
- 软件许可不授予真实 Overture/OSM/Google 等数据权利。本轮输入全部合成，不产生新的数据使用授权。

原始许可证及摘要见 `dependency-audit.json`、`licenses/`；本轮未联网查 CVE，不把“未扫描”写成“无漏洞”。

## 8. 验收标准逐项核对

| 标准 | 状态 | 依据 / 限制 |
|---|---|---|
| 同文件、范围、条件输出一致 | PASS（Arrow/DuckDB） | 四种范围、扩展规模、完整映射；官方工具 BLOCKED |
| 记录数、关键字段、bbox、来源信息一致 | PASS（合成范围） | 原记录逐字段一致，原映射及清单保留 |
| 数据版本与字段映射可追溯 | PASS（合成演进） | manifest SHA、固定 release、显式列；真实发行 NOT RUN |
| 资源可监测并有界拒绝 | PASS（原型范围） | 解码阈值/引擎限额/看门狗/原生内存计数；非硬实时配额 |
| 完全离线执行 | PASS | 本地缓存与文件、原型出站拒绝、无供应商调用 |
| 无正式数据库写入 | PASS，须最终摘要一致 | 只读文件对照，无业务入口调用；见 integrity.json |
| 候选与传递依赖审查 | 部分完成 | 运行基础包已审；官方工具及完整二进制闭包 NOT RUN |
| Windows 安装/运行兼容 | 部分完成 | 本机 cp314 Arrow、隔离 cp312 DuckDB 可运行；cp314 DuckDB/官方工具/桌面发布 NOT RUN |
| 减少维护价值 | 有依据的建议 | 复用列投影、行组过滤与 SQL；无生产接管或工时收益实测 |
| 明确保留原实现范围 | PASS | 不删除清单、许可、Range、准入和原业务映射 |

## 9. 文件、数据库、API、配置与 Git 变化

- 新增统一规范 README、两份历史 MD、本报告、历史原文/核对 JSON、6 个离线原型脚本/测试及本轮证据。
- 修改 `AGENTS.md`：后续正式任务强制工作区 MD 验收入口。
- 修改 `docs/coverage/features.json`：只登记新文档、原型证据与相关需求，不升级 UI/真实授权/E2E 状态；使用原生成器更新派生目录。
- 数据库、业务 API、生产配置、生产依赖及已有业务源码变化：**无**。
- 删除已有文件：**无**。未改历史问题台账、历史测试、旧报告或原始数据。
- 实际新增/修改逐文件清单及状态见 `final-workspace.json`，`integrity.json` 核对 499/39/31/3 组及已跟踪历史文件；原模板摘要另核。
- Git 未暂存、未提交，HEAD/分支保持原值；没有执行 add/commit/fetch/pull/push。未启动或重新操作 Windows 软件。

## 10. 可退役范围、保留要求与技术建议

优先继续使用现有 Arrow，后续可将本地列投影、向量 bbox 筛选交给 Arrow Dataset；DuckDB 作为复杂本地筛选/统计备选，待同 Python 版本、完整依赖和代表性真实获准文件评测后决定是否引入。当前不推荐为 141 行适配文件增加完整平台或独立服务。

未来候选退役仅限 `providers.py::iter_places`、`local_locator.py`、`parquet.py` 中经过等价验证的通用扫描片段，不能删除整个目录。必须保留：`adapt_overture` 业务映射、受信文件清单和 SHA、大小/地域/字段权利、来源版本、Range/请求证据与计量、Worker/UsageLedger/Single Owner/UNKNOWN/BusinessIngress、原 Key 及审计。现有 API、UI、表、回执和历史证据不因本原型删除。

本轮没有达到替换生产代码或清理旧模块的授权/证据门槛。采用组件可以减少今后重复开发的格式/扫描技术工作，但本次未证明大规模性能、运维成本或确定工时节省。

**复现方式和证据保护：**原型入口为 `prepare_environment.py`、`test_readers.py` 和 `run_comparison.py`。前者需要显式指定已有本机 Python 3.12 和固定 DuckDB 缓存，不会下载。比较脚本默认输出本任务固定目录，重复默认运行可能覆盖 JSON/XML；此低优先级易用性问题尚未修改，后续复跑必须设置全新的证据目录，不要直接覆盖本轮文件。例如从 Python 导入 `run_comparison` 后，将其 `OUT` 改为本轮 evidence 下全新子目录并先创建，再调用 `main()`。该限制不影响本轮已保留的首次失败及最终证据，默认禁止自动复跑。

## 11. 遗留事项、最终结论与后续条件

**已完成并通过：**统一验收规范、两份历史报告真实归档、Arrow/DuckDB 本机离线合成一致性与有界资源原型、相关定向回归。**尚未执行/需后续验证：**Overture 官方工具固定版本离线包、同环境 DuckDB/Python 兼容、真实获准发行样本及完整 GeoParquet 几何/CRS、固定构建传递依赖/安全终审。

因此 OSS-01.2 **部分通过，不能记为完整验收通过**；没有实际生产集成和真实来源授权。建议负责人先审阅此结果，再决定是否提供或批准准备固定离线包及合法代表性发行样本以补验；不自动进入 OSS-01.3 或替换/删除任何现有模块。
