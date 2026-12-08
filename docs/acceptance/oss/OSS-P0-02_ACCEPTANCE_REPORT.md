# OSS-P0-02｜目标版本依赖获取与隔离复验

日期：2026-12-08（北京时间）  
总验收：**PARTIAL**。DuckDB 2.0.1 合成隔离验收通过，可单独进入下一阶段整合评估。Trafilatura 2.4.0 安装及合成质量通过，但实际加载的原生库命中高危条目，整合准入 **BLOCKED**。

| 项目 | 状态 | 证据范围 |
| --- | --- | --- |
| Trafilatura 2.4.0 | BLOCKED | Windows 安装、离线解析及合成质量 PASS；加载的 libxml2 2.11.9 安全条件未解除 |
| DuckDB 2.0.1 | PASS | Windows ABI3 安装、内存数据库、合成 CSV/Parquet 与 bbox、性能对照及文件读取负向验证 |
| 代表性真实 HTML 质量 | NOT RUN | 本轮无同时具备已核实用途、使用权和固定正文真值的样本 |
| 100 万行扩展、生产整合、真实采集 | NOT RUN | 规模测试停止于完成 50 万行的预定证据范围 |

适用功能追溯为 `ENRICH-EXTRACT`、`QUALITY-DEDUPE`、`SOURCE-OVERTURE`。凭本报告登记候选技术证据，各功能及来源的正式验收状态沿用既有记录。前序的受阻结论保存在 [OSS-P0-01](OSS-P0-01_ACCEPTANCE_REPORT.md)。长期准入规则见 [OSS 复用规范](OSS_OPEN_SOURCE_REUSE_POLICY.md)。

## 1. 环境、依赖和供应链

同一 Windows x64 主机（系统 10.0.26300、AMD64、CPython 3.14.5、MSC v.1944）使用三个任务专属临时 venv。原 `.venv` 提供旧路径和回归对照。正式 Python 依赖及 `DEV_LOCAL` 配置保持原样。两个目标 wheel 从官方 PyPI 发布取得，固定对照从既有本地缓存取得并重新比对官方哈希。获取阶段的网络仅用于三个获准域名；安装阶段统一使用离线索引、固定哈希和预编译 wheel。

| 固定发行 | wheel | SHA256 | 已验证 RECORD 条目 |
| --- | --- | --- | ---: |
| Trafilatura 2.4.0 | `trafilatura-2.4.0-py3-none-any.whl` | `49dec72fb60d8bc0bb393a8b447706b511593fe88cfb1fd10d47e35ea2e2bf77` | 30 |
| DuckDB 2.0.1 | `duckdb-2.0.1-cp312-abi3-win_amd64.whl` | `67a7dab509897ec1f1d46283783edb8fdc005f02fde6e263fb77a8a3bf7f1b85` | 66 |
| DuckDB 1.5.6 | `duckdb-1.5.6-cp314-cp314-win_amd64.whl` | `ebcbd09cd8578ab1093393e9b16289cda0e8f1791ac595bf00eb5bad75c3cf00` | 53 |
| PyArrow 23.0.1 | `pyarrow-23.0.1-cp314-cp314-win_amd64.whl` | `3a4c85ef66c134161987c17b147d6bffdca4566f9a4c1d81a0a01cdf08414ea5` | 754 |

Trafilatura 基础闭包 13 包（含自身）。直接依赖为 certifi 2026.11.20、charset-normalizer 3.5.3、courlan 1.5.0、htmldate 1.11.0、lxml 6.2.1、urllib3 2.8.0。其余运行时依赖为 dateparser 1.5.1、python-dateutil 4.0.0、pytz 2026.6、regex 2026.12.6、tzdata 2026.6、tzlocal 5.4.5。实际选中 lxml 原生 Windows CPython 3.14 wheel，并成功加载；运行时 libxml2 为 2.11.9、libxslt 为 1.1.45。regex 分发版本和 `__version__` 不同，分别按安装元数据和运行时探针记录。DuckDB 2.0.1 wheel 的 ABI3 在本机经实际导入、运行 SQL 及读取文件验证；PyArrow 作为对照桥接和物化输出使用。三个环境的安装和 `pip check` 均通过。未安装 extras、未编译源码；Trafilatura 启动出现可选 PySocks 缺失提示，离线正文测试继续通过。 [依赖清单](evidence/oss_p0_02/dependency_manifest.json) · [Trafilatura 发行](https://pypi.org/project/trafilatura/2.4.0/) · [DuckDB 发行](https://pypi.org/project/duckdb/2.0.1/)

### 许可、证明与漏洞

- **Trafilatura** 的 wheel 主许可为 Apache-2.0；certifi 声明 MPL-2.0，regex 声明 Apache-2.0 AND CNRI-Python，lxml 随 wheel 附带 `LICENSE.txt` 与 `LICENSES.txt`。清单保存各包实际文件路径、哈希、许可证声明、版权行和可用的许可文件。复制最小源码单元的可维护边界尚未成立，正文逻辑依赖当前解析栈。若今后重新评估，先审查修复后的完整闭包及其原生许可证，再对比锁定本机依赖和按文件复制的维护成本。
- **DuckDB** 的 wheel 内核心 MIT 文本及 Spark 子包 Apache 文本已登记。PyArrow wheel 的 Apache-2.0 LICENSE 和 NOTICE 已登记。DuckDB 2.0.1 与 1.5.6 的 PyPI 发行证明主题均匹配文件及哈希；未在本地二次验签。Trafilatura、lxml 与 PyArrow 对应 PyPI 证明端点未提供该 wheel 的证明。PE 导入检查覆盖本次 wheel 中可解析的 43 个原生文件，静态链接组件的完整清单、二次分发义务和补丁状态终审尚未完成。DuckDB 的候选复用方式为锁定 Windows 本机 wheel，以小范围内部适配验证，避免拆分和维护原生引擎源码。
- OSV 对实际 16 个 PyPI 包版本未返回条目；补查 lxml 实际加载的原生 **libxml2 2.11.9** 时，**OSV-2021-777** 的受影响列表包含 `v2.11.9`，严重度 HIGH；对应 wheel 未取得可核验修复或适用性排除证据。libxslt 1.1.45 的同类查询未命中，记录为查询结果。PyArrow 23.0.1 的历史记录含 `CVE-2026-92287`，当前空查询无法解除既有风险；本轮对照输入是未加密的合成文件。公开库覆盖范围、原生组件和应用可达性均存在盲区。 [原生公告](https://api.osv.dev/v1/vulns/OSV-2021-777) · [安全证据](evidence/oss_p0_02/security_audit.json)

## 2. Trafilatura 正文质量与兼容性

复用 `tests/oss_p0/fixtures.py` 的九类 HTML、固定正文真值及原 token 多重集计数。现有调用链按原入口执行 `parse_page` 和 `parse_offline_html`（后者覆盖原字节校验、DOM 与证据字段构造）；候选独立读取同样的 HTML，并复用原评分代码。九类输入哈希一致，三轮独立冷进程及三轮热运行结果一致。

| 路径 | Precision | Recall | F1 | 冷 / 热墙钟中位数（ms） | 峰值 RSS（MiB） |
| --- | ---: | ---: | ---: | --- | ---: |
| `parse_page` | 0.660 | 1.000 | 0.770 | 现有两入口合计 29.5 / 16.3 | 40.8 |
| `parse_offline_html` | 0.695 | 1.000 | 0.796 | 同一基线进程 | 同一基线进程 |
| Trafilatura 2.4.0 正文 | 0.926 | 1.000 | 0.944 | 38.7 / 56.7 | 43.0 |

F1 较离线路径提升 **0.148**，达到 0.826 门槛。宏平均 Recall 和普通企业、产品、表格、中英混合、短正文的 Recall 均为 1.000；表格文本保留。八类候选页面的 F1 为 1.000；重复低质页面仍输出三份正文，Precision 0.333、Recall 1.000、F1 0.500。静态动态占位用例只验证已有 HTML。候选独立标题诊断 9/9 命中。两入口合计计时包含证据与拒绝职责，候选计时衡量正文及对照指标，结果用于资源观察；本合成负载没有速度优势。单案例指标、原字节摘要、各轮 CPU、启动、峰值和 I/O 均附在 [正文机器证据](evidence/oss_p0_02/trafilatura_benchmark.json)。

现有路径处理五种异常。空 HTML、无效编码、不支持编码和超大内容保持在原字节门禁；无效 JSON-LD 维持原 partial，候选只观察局部正文。现有标题、DOM、同域链接、电话联系人、结构化字段、企业识别、原始 HTML、字节/正文摘要、证据链、EvidenceManager、权利及人工复核继续由业务路径负责。候选的正文提取已取得合成质量收益。原生高危条目阻止下一阶段整合评估，真实业务质量为 **NOT RUN**。

## 3. DuckDB 正确性与性能

10 万行 CSV、Parquet、目录文件和 8,000 行地理文件逐字节复用 P0-01 的合成输入。50 万行由同一确定性生成器扩展，观察表和目录 Parquet 分别为 7,932,867 字节、875,895 字节。原 Python 计数 Oracle 独立核对。比较包括投影、类型转换、筛选、精确重复识别、稳定择胜、JOIN 与对账。规范化输出比较覆盖前导零、原始登记 ID、电话号码、国家及登记机构隔离、null/空串/UNKNOWN、来源版本与时间、证据字段和同名不同实体。每轮结果摘要与组内规范化摘要一致。

| 输入 | Input | Eligible | Winners | Joined | Observation Copies | 规范化数据 SHA256 |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 100,000 行 CSV / Parquet | 100,000 | 53,336 | 13,334 | 11,408 | 13,334 | `4fbda9437be29434207291d30430060a238e9cf37e0eb47b4f7b6b306cfcc05a` |
| 500,000 行 Parquet | 500,000 | 266,668 | 66,667 | 57,041 | 66,667 | `1ef891610331dbe07e9c0fa451833253a0853f741dff94d62652fcdec308f243` |
| 8,000 行 bbox | 8,000 | — | — | — | — | 输出 250 行，`55956749f854d7b2b499accc2c8db1880c17b89fe0059e3eb837b2bfee3984c1` |

bbox 的 Locator、Arrow Dataset 和两版 DuckDB 同投影、筛选、排序和结果。Locator 单独执行受信文件、清单、摘要、地域及预算校验；后两类为同一已核验合成输入上的查询原型。以后复用 DuckDB 时，生产的 Locator 检查必须先在原链路完成。

每引擎每输入三冷三热。冷运行采用新进程，未清除系统文件缓存；热运行先预热一次。下表为中位墙钟（冷 / 热，秒）及全组进程峰值 RSS（MiB）。机器证据含每轮 CPU、初始化、进程启动至退出、逻辑读写、输出摘要及错误。I/O 来自 Windows 进程计数器，区分于物理磁盘读写。

| 负载 | Arrow 23.0.1 / Python | DuckDB 1.5.6 | DuckDB 2.0.1 |
| --- | --- | --- | --- |
| 10 万 CSV | 2.615 / 2.283 · 172.6 | 1.635 / 1.768 · 108.1 | 1.251 / 1.349 · 97.2 |
| 10 万 Parquet | 2.733 / 2.504 · 209.2 | 0.701 / 0.744 · 96.1 | 0.782 / 0.698 · 94.3 |
| 50 万 Parquet | 12.532 / 12.342 · 789.2 | 3.533 / 3.677 · 278.3 | 3.446 / 3.621 · 242.3 |
| 8,000 bbox | 0.308 / 0.370 · 56.9 | 0.240 / 0.368 · 64.7 | 0.201 / 0.200 · 57.3 |

50 万行时，2.0.1 对 Arrow/Python 的热墙钟约快 3.41 倍，峰值少约 69%；与 1.5.6 的热墙钟只差约 1.5%，尚无证据表明这是稳定的版本升级收益。10 万行 CSV 对 1.5.6 热墙钟约短 24%，而 10 万行 Parquet 冷运行慢约 12%。Locator 的 bbox 旧路径为 0.966 / 0.829 秒，包含独立校验，不纳入等价引擎加速比。10 万行按原脚本设置 `128MB`，2.0.1 实际显示 122.0 MiB，低于 128 MiB 上限；50 万行按独立预算设置 `384MB`。两版 DuckDB 都单线程、禁止临时溢写，每子进程 100 秒超时；Arrow/Python 使用同样超时及有限输入，整进程 RSS 由实测记录，没有硬内存配额。50 万和 10 万的成绩分别比较。 [数据机器证据](evidence/oss_p0_02/duckdb_benchmark.json)

## 4. 安全边界、回归与回退

- DuckDB 内存连接实际验证禁自动安装和加载扩展、禁未签名扩展、禁外部访问、锁定配置、空扩展目录、限定本地文件清单。允许清单中的 Parquet 成功读出 100,000 行；同目录未列入清单的 CSV 被拒绝，尝试打开外部访问被配置锁拒绝，锁定后扩展仓库文件枚举被拒绝。HTTPFS、Spatial、AWS/Azure 扩展未加载。Python 审计护栏覆盖本轮解析及性能测试，未见非计划网络、SQLite 或子进程事件。另有原生设置及本地负向探针，未做系统级抓包。
- 运行 `test_oss_01_4_offline_html.py`、`test_oss_01_3_entity_matching.py`、`test_sg_overture.py`，带 Python 网络审计并使用任务专属 pytest 临时目录，**56 passed（129.80 秒）**。无 API、Worker、Scheduler 宿主启动，无真实来源访问或账本扣账。Owner、Windows 身份/RBAC、Provider、Router、Worker 围栏、Scheduler、账本、原 UNKNOWN Key、来源权利、BusinessIngress 与审计均沿用现状，本轮隔离路径无权调用业务准入。
- 三份正式 SQLite 文件、`pyproject.toml`、Windows 配置、P0-01 报告/机器证据和复用脚本共 9 文件，前后字节数及 SHA256 一致；未生成 SQLite 旁路文件。未运行正式数据库查询或写入，未读取历史业务原文。三个 venv、两个合成批次目录及回归临时目录已撤除；仅保留 Git 忽略目录内的任务 wheelhouse 和诊断证据。使用原 `.venv` 重跑 HTML，输出与 P0-01 及本轮原路径一致，摘要 `2340d005e2890d21576967cf0d245c8066d188445b040da9725e45f98434bc47`。实际命令、回退文件摘要及功能覆盖门禁见 [运行记录](evidence/oss_p0_02/run_manifest.json)。

## 5. 选型结论与准入

| 组件 | technical_grade | adoption_grade | conditions | license_review |
| --- | --- | --- | --- | --- |
| Trafilatura 2.4.0 | B | C | 取得修复或权威排除证据，重新验证原生版本、闭包及异常回归；在合规代表性样本到位时补验 | 已核查 wheel 许可文件；完整原生组件及实际复制/分发审查未完成 |
| DuckDB 2.0.1 | B | B | 单独进入受控本地批处理整合评估；保留身份规则、输入校验、回退和资源预算 | 核心、随附许可及 PE 导入已经隔离核查；补齐实际部署构建的原生清单与发行审查 |

下一阶段仅建议评估 DuckDB 小范围适配。选择一条重复扫描的本地批处理路径，在 Locator 受信检查之后比较原实现和候选的规范化输出与资源，设置回退到 PyArrow/Python。继续保留 PyArrow、Locator、身份匹配及业务去重；仅当重复的扫描、投影、条件筛选或 SQL 内精确去重已有替代证据时，再审查可清理范围。Trafilatura 的正文质量值得保留为证据，当前继续使用现有 HTML 正文入口。没有必要在本轮再引入其他候选组件。任何下一阶段执行另行安排。

## 6. 可复现命令、归档与 Git

依赖获取依次运行 `.venv/Scripts/python.exe -B -X utf8 tests/oss_p0/p0_02_supply.py <scratch> trafilatura|duckdb|reference|osv`（四次独立调用）。建环境使用 `python -B -m venv <venv>`；其 Python 使用 `-I -B -m pip --isolated --disable-pip-version-check install --no-index --no-cache-dir --only-binary :all: --require-hashes --find-links <wheelhouse> -r <lock>`，逐环境使用 `pip check`。首次 TLS 模块加载在普通沙箱报错，在允许的 Windows 本机隔离执行范围内复测成功，保留系统 TLS 校验。随后使用 `.venv/Scripts/python.exe -B -X utf8 tests/oss_p0/p0_02.py <scratch> prepare|html|data`，分别准备历史 10 万行、扩展到 50 万行并按规模运行。额外安全探针两次诊断及修正结果也附在机器证据。 [证据摘要](evidence/oss_p0_02/sha256sums.txt)

新增本报告、六份任务机器文件和两个隔离脚本，并追加 OSS 组件评估记录。交接、验收目录/索引、功能登记与派生文档沿原工作树同步。开始时 `main` 为 `170cecbb8470e12168b1d90be4021fe8e878111e`，本机已有 `4604c45b82fb800ba9c04229a2041204da3b0ae1` 历史，暂存区为空。共用文档已有 P0-01 未提交改动，保留在工作树。本任务范围内的新增证据/脚本、报告及组件登记使用单一本地提交 `test: verify pinned OSS P0 lead components offline`；其哈希可用 `git log -1 --format=%H -- docs/acceptance/oss/OSS-P0-02_ACCEPTANCE_REPORT.md` 读取。未推送。
