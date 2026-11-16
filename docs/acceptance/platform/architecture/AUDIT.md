# 当前 Python 项目架构审计

日期：2026-10-14。方法：读取当前源码、YAML、迁移和历史验收报告；三份 SQLite 以 mode=ro 检查。没有导入执行采集服务，没有调用企业数据 API，没有读取或输出 .env 密钥。

## 1. 当前技术基础

[pyproject.toml](../../../../pyproject.toml) 为 verdantrock-leads 0.3.0，Python >=3.12；使用 Pydantic、YAML、SQLAlchemy、Alembic、Requests、PyArrow、Shapely、RapidFuzz、python-dotenv。现有入口为 python -m verdantrock_leads.cli。

现有代码没有 FastAPI 服务、桌面客户端、员工账号系统或独立常驻任务队列。没有在本次添加这些依赖。

| 当前模块 | 可复用能力 | 审计发现与未来适配 |
|---|---|---|
| [providers.py](../../../../src/verdantrock_leads/providers.py) | Overture STAC、区域 Parquet 投影、v2 taxonomy/basic_category、有限读取 | 旧 ProviderAdapter 使用 iter_places；max_read_mb 是解码批次限制，不是精确网络字节限制 |
| [multi_source/types.py](../../../../src/verdantrock_leads/multi_source/types.py)、registry.py | Candidate、SearchRequest、SourceAdapter.search、配置注册 | SearchRequest 以 bbox/文本为主，不适合企业登记过滤；动态 import 仅适合受信本地配置 |
| classifier/rules/cleaning/scoring | 多语言、生产/经销/施工/零售规则、可解释证据 | 保留行业分数含义，不自动变成商业价值或事实确认 |
| [models.py](../../../../src/verdantrock_leads/models.py)、storage.py | 公司、地点、来源、任务、事务及幂等 | 公司和地图地点仍有语义耦合；坐标必填不适合登记主体；来源唯一键为 provider + record_id |
| review.py、quality.py、evaluation.py | 分维度复核、操作和撤销、质量评价 | actor 由调用方提供；没有可信员工身份、部门权限或客户分配 |
| scanning.py、runner.py | 行政边界分块、断点及读取覆盖 | 地图读取完成不等于现实企业覆盖；保留边界来源与许可 |
| multi_source/policy.py、usage.py、http.py | 许可硬上限、费用/请求预留、安全诊断、频率限制 | 不同引擎账本应由未来统一控制面协调；保留旧账本原文 |
| [enrichment/service.py](../../../../src/verdantrock_leads/enrichment/service.py) | 企业补充、网站许可、字段提案、审批和导出 | 是可封装服务层；仍依赖 SQLAlchemy Session 及既有来源准入 |
| [search_planning/](../../../../src/verdantrock_leads/search_planning) | 目录、稳定 ID、边界、规则、Dry Run、执行与统计 | 校验明确支持 Overture/OSM/Google；不是已完成的通用 Country Source Router |
| [b2b_sources/models.py](../../../../src/verdantrock_leads/b2b_sources/models.py)、adapter.py | EnterpriseDTO、FieldFact、RightsGrant、许可关卡 | 与地图接口不同；商业适配器目前主要为离线契约，不能宣称已接通供应商 |
| [b2b_sources/acra/](../../../../src/verdantrock_leads/b2b_sources/acra) | 九字段、Filtered Download、UEN、SSIC、暂存、人工准入、批次、版本 | 保留已成功协议与独立任务库；未来包裹统一接口，不重写下载核心 |

配置已有 countries/regions/industries、global_catalog、providers、field policies、limits、enrichment、ACRA 等；目录中的 enabled/needs_configuration 不代表实际数据源已经可用。config/roles.yaml 描述企业业务角色，不是员工 RBAC。

## 2. 数据及验收证据

| 能力 | 已有真实证据 | 限制 |
|---|---|---|
| Overture，任务 1–2 | 任务 1 上限 50,000，4 条候选；任务 2 同版本完成边界内 95,224 地点读取，保留 6 条候选，companies 共5 | 旧发布版本的区域读取结果；不等于全部现实企业、法人或销售客户 |
| Google，任务 3–3.3 | Pro 三词 HTTP200，第一页分别20/20/8个 ID 命中；存量不同 ID38 | 没有用受限内容构建行业名录；前两词存在未读取下一页，不认定为企业召回率 |
| OSM | 独立 ODbL 库27个要素 | 地图要素不等于27家公司；新加坡任务5收到504，未获新数据 |
| 补充引擎，任务4 | 33条字段证据/提案；权限和审批流程可用 | 独立生产、工厂和联系方式核实未形成销售档案验收 |
| ACRA C，任务5.2.4 | 9列、6登记行，4非活跃排除，2活跃候选；真实同批UEN重放不增主体 | 只在C Primary23951 Local Company范围；登记行业非生产确认 |
| ACRA A，任务5.2.6 | 9列、2登记行，1活跃候选；A/C共存、同批重放通过 | 没有真实跨分片相同UEN个案，多行业关联不能算真实验收 |
| 扩展，任务5.2.7–5.2.8 | 离线多任务能力；B元数据200，版本更新触发保护停止 | B企业CSV、A Secondary23951、C Primary23959均未取得 |
| 当前补充，任务5.2.9 | 两阶段授权/版本绑定离线通过；历史最终XML480 passed | 首次B metadata network_error，无HTTP响应；实际版本绑定、三任务企业采集未通过 |

历史来源：[任务2](../../lead-collection/TASK2_ACCEPTANCE_REPORT.md)、[任务3.3](../../lead-collection/TASK3_3_ACCEPTANCE_REPORT.md)、[任务4](../../lead-collection/TASK4_ACCEPTANCE_REPORT.md)、[任务5](../../lead-collection/TASK5_ACCEPTANCE_REPORT.md)、[任务5.1](../../lead-collection/TASK5_1_ACCEPTANCE_REPORT.md)、[任务5.2.4](../../lead-collection/TASK5_2_4_ACCEPTANCE_REPORT.md)、[任务5.2.6](../../lead-collection/TASK5_2_6_ACCEPTANCE_REPORT.md)、[任务5.2.8](../../lead-collection/TASK5_2_8_ACCEPTANCE_REPORT.md)、[任务5.2.9](../../lead-collection/TASK5_2_9_ACCEPTANCE_REPORT.md)。报告结果作为历史证据引用，本次未重复联网测量。

只读核验：leads.sqlite3 revision0007，osm_leads.sqlite3 revision osm0001，acra_tasks.sqlite3 revision acra_batch0002；integrity_check 均 ok，foreign_key_check 均0。正式表5、OSM27、Google标识38、ACRA候选3、复核42、字段证据33；ACRA任务库27个数据集登记、5个job、3个grant、8条call、1个version_batch。目录有27项不代表27分片均已执行或启用。

## 3. 必须先解决的架构缺口

1. 三套适配器签名不同：旧地图流、multi_source批次、EnterpriseAdapter登记信封。应新增适配门面和类型化范围，保持旧入口。
2. 主体语义：地图公司记录、工厂、法人、集团和客户账户尚未形成完整主数据模型；不能把旧5条直接标为5个法人。
3. 身份与权限：actor字符串无法证明真实员工身份；多员工后台需认证、服务器权限判断、客户归属与审计。
4. 运行生命周期：CLI和试点脚本不是常驻Worker。需持久化任务、租约、心跳和恢复，保持已耗授权和Initiate状态。
5. 持久化：storage.make_engine 明确只接受 SQLite；ACRA BatchStore 使用原生sqlite3，迁移多个库。不能因为用了SQLAlchemy就宣称已兼容PostgreSQL。
6. 跨库一致性：正式库和任务侧库不是一个原子事务，未来需要幂等写入、事务outbox和可修复接入回执；不声称现有系统有分布式事务。
7. 历史证据：旧 SourceRecord 更新最新版本；ACRA另有观察。未来应统一追加观察，不能追溯补造旧版本事实。
8. 来源政策：现有Overture许可实现较粗，未来按具体来源/产品/字段复核；隔离OSM数据库本身不证明全部ODbL义务已满足。
9. 客户端配置安全：本地YAML目前是可信执行配置；员工不可通过上传adapter模块路径执行任意Python。Provider安装与配置由管理员治理。

## 4. 本次审计边界

Git已有大量未提交成果，均保留。只新增 docs/architecture 文档；没有修改代码、配置、历史报告、数据库、授权、Google预算或密钥。没有重跑真实采集，没有联系第三方，没有迁移数据库或发布软件。文档检验和文件保护结果见 [VALIDATION.md](VALIDATION.md)。
