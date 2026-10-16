# 任务 5.2.5 阶段性验收报告

日期：2026-10-13。范围：现有 Python 项目的 ACRA 多分片、多行业计划、执行控制及增量处理；本次没有授权新的企业数据 API 请求。

## 1. 验收结论

已实现离线可配置的多任务能力，并完成真实历史数据审计、Dry Run 和隔离数据库测试。**本阶段真实 ACRA HTTP 请求为 0；新分片真实采集、跨分片真实合并及新版规则真实入库尚未验收。** A 分片最小试点需另行取得明确授权。

原正式库仍为 `0007`，OSM 库仍为 `osm0001`。本阶段新增任务状态库 `data/acra_tasks.sqlite3`，由独立 Alembic 迁移 `acra_batch0001` 管理；候选准入继续使用原 ACRA 暂存表、EnterpriseDTO、RightsGrant、UEN 去重与人工审核接口。

## 2. 新增及修改文件

| 文件 | 职责 |
|---|---|
| `config/acra_batch.yaml` | 国家 SG、SSIC 版本、规则版本、任务/请求/Poll/字节/记录上限、代码证据权重 |
| `config/acra_batch_catalog.yaml` | 有官方页面证据的 A、C 分片种子；A 版本保留 NULL |
| `src/verdantrock_leads/b2b_sources/acra/batch.py` | 分片状态库、动态目录解析、确定性计划、UEN 关联、增量观察、复核摘要 |
| `src/verdantrock_leads/b2b_sources/acra/batch_executor.py` | 独立授权、总请求额度、每任务 Poll 限制、版本检查、租约及恢复 |
| `src/verdantrock_leads/b2b_sources/acra/batch_cli.py` | `acra batch` CLI、数据库备份、只读计划和详情 |
| `acra_batch_migrations/env.py`、`versions/0001_acra_batch.py` | 独立任务库的版本化迁移 |
| `scripts/task5_2_5_acceptance.py` | 禁用网络的备份、基线、Dry Run、逐行及历史文件完整性校验 |
| `tests/test_task5_2_5_batch.py`、`tests/test_task5_2_5_executor.py` | 新功能隔离回归测试 |
| 原 `acra/filtered_transport.py` | 为已验证客户端增加显式 dataset/side/code/字段及资源参数；默认旧行为保留 |
| 原 `acra/service.py` | 可覆盖的评估钩子；登记变动后的重新准入保护 |
| 原 `acra/cli.py` | 注册嵌套 batch 命令及安全错误处理 |

原有配置、SSIC 映射文件、历史报告、授权文件及 Google 预算没有修改。没有重建项目、重置数据库或执行远程推送。

## 3. 分片与行业管理

[ACRA 官方集合](https://data.gov.sg/collections/2/view)列出 A–Z 与 Others，共 27 个分片，并标示月度更新。当前本地任务目录只导入有证据的 A、C 两个 Dataset ID，不宣称已联网取得完整目录。

| 分片 | Dataset ID | 当前证据 |
|---|---|---|
| C | `d_c0650f23e94c42e7a20921f4c5b75c24` | 任务 5.2.4 真实元数据、投影 CSV 及版本证据；历史结果引用 |
| A | `d_8575e84912df3c28995b8e6e0e05205a` | [官方 A 页面](https://data.gov.sg/datasets/d_8575e84912df3c28995b8e6e0e05205a/view)确认 ID；元数据、版本和实际列结构待独立验证 |

实现 [Collection Metadata API](https://guide.data.gov.sg/developer-guide/collection-apis) 的目录解析：校验集合身份、数据集名称/ID/CSV 格式及更新时间，新增分片默认停用，只登记而不下载。分片支持启用、停用、优先级、独立进度；替换或缺失的 ID 保留历史，版本变化使旧结构验证失效。

沿用 SSIC 2020/2025 映射，补充 2025 `23999` 的宽泛相关材料候选配置。详细定义、业务局限及代码版本差异见数据质量报告。主、次行业各生成单代码 EQ 任务，不假定多代码 OR 能力。

## 4. 搜索计划与有界执行

计划复用任务 5 的稳定 ID 工具。输入必须明确给出分片、代码、主次行业、任务数与请求预算；不默认展开全国组合。任务包含来源版本、规则版本、Local Company 条件、9 字段投影、许可链接、资源上限及执行阻碍。

实际离线生成结果：

- A 单任务：Primary 23951；最多 7 HTTP（含一次集合目录发现），每任务最多 2 Poll，文件最多 2 MiB，处理前 20 条记录。
- A/C × 23951/23959 × primary/secondary：列出全部 8 个任务；C Primary 23951 因已采集同版本而跳过，其他 7 项估计最多 42 HTTP。**仅 Dry Run，未执行。**
- 纯 `plan --dry-run` 不写正式库或任务库，不下载企业资料。`save-plan` 才显式保存任务。

执行器保留已验证的 Initiate/Poll/签发 URL/流式下载协议。每次请求前原子预留额度；失败及无法确定的请求仍占用额度。全批次总量、每任务轮询及最小间隔均生效。下载前后检查各自分片的版本与结构；变动、额外列、超限或错误会停止相关处理，不自动重试或切换接口。

等待/中断任务通过显式 resume 授权恢复，沿用已发起下载，不能提高已登记授权的额度。已完成同版本范围跳过；改变任务 ID 不能重置授权账本。未知 Initiate 结果锁定为 `uncertain_initiation`，不能自动重复发起。临时文件 URL 仅在内存中使用；文件 HTTP 401/403/404 记录为访问或链接过期未确认，不编造过期原因。

## 5. 去重、更新及准入

UEN 对应一个候选主体；不同分片、主次行业及多个合法 SSIC 形成独立关联，不复制主体。历史观察保存 dataset/version/rule/观察时间/变化字段；旧版本不能覆盖较新快照。最新文件缺失 UEN 不触发删除。

企业名称、状态或行业变动生成带指纹的复核事项并标记 `needs_recheck`；保留原人工维度值和事件。该状态阻断正式准入/销售导出，需要新的独立复核，不能把旧确认自动转成当前确认。

正式候选写入与任务库关联记录采用两个独立事务。若进程在两库之间退出，UEN 幂等保护可防止重复主体，但需要有额度的显式恢复重新获取文件；**不是跨数据库原子事务**。下载 CSV 不做长期缓存。

## 6. 现有候选审查

两条候选的原 `description_conflict`/`description_missing` 评估及人工状态未改写。新摘要把正式登记代码、来源业务文字、人工行业确认及生产确认分开。主代码证据置信度 0.55、次代码 0.45 为可编辑的规则权重，未经过准确率校准，也不是商业价值分。

两条仍为待核实登记候选；实际生产、工厂、联系方式和销售资格均未新增确认。完整摘要与 CLI 人工步骤见数据质量报告。

## 7. 实际验证

实际全量回归 **442 passed，0 failed，271.86 秒**，包含原有全部 418 项测试。随后完善“人工确认与候选准入分别统计”的逻辑并增加一项回归，最终相关两文件 **25 passed，0 failed，45.88 秒**。两次执行覆盖当前 **443 个不同测试**；没有声称单次执行了 443 项。最后改动限于 batch 的质量统计，已由这 25 项针对性回归覆盖。

全量回归运行时阻断 socket 和 Requests 真实网络连接；所有新增 HTTP 测试使用合成响应和临时数据库，不能作为新分片真实连通证据。Python 虚拟环境启动会显示 `Failed to find real location of D:\\Python\\python.exe` 提示，但程序和测试退出码均为 0，本次未重建既有虚拟环境。

实际命令（项目根目录）：

```powershell
& .\.venv\Scripts\python.exe -m pytest -q --tb=short --basetemp=data/test_tmp/task5_2_5_verified --junitxml=data/diagnostics/task5_2_5_verified.xml
& .\.venv\Scripts\python.exe -m pytest tests/test_task5_2_5_batch.py tests/test_task5_2_5_executor.py -q --tb=short --basetemp=data/test_tmp/task5_2_5_quality_counts --junitxml=data/diagnostics/task5_2_5_quality_counts.xml
```

第一条的实际执行通过 `pytest.main` 包装添加网络阻断；上面列出其相同的测试参数供 PowerShell 重跑。不能通过重跑测试触发真实企业 API。

已实际执行的证据文件：

- `data/diagnostics/task5_2_5_pilot_dry_run.json`：单分片试点计划。
- `data/diagnostics/task5_2_5_multi_dry_run.json`：8 项组合与历史同版本跳过。
- `data/diagnostics/task5_2_5_baseline.json`：执行前基线、备份与受保护文件摘要。
- `data/diagnostics/task5_2_5_integrity.json`：正式表逐行、OSM 文件、配置/授权/历史报告校验。
- `data/diagnostics/task5_2_5_verified.xml`、`task5_2_5_quality_counts.xml`、`task5_2_5_test_summary.json`：实际测试结果、去重测试数及最终完整性再检查。

测试覆盖：目录变化、新分片停用、SSIC 版本、主次任务组合、跨分片 UEN、重复行业关联、增量状态和观察、旧版本保护、预算/Poll 限制、等待恢复、未知发起、租约、文件超限、额外个人列阻断、版本/类型漂移、文件访问错误、历史测试兼容及独立人工维度统计。

## 8. 数据完整性与权限

修改数据库前通过 SQLite backup 创建备份。基线与最终结果：

| 对象 | 前 | 后 |
|---|---:|---:|
| 正式企业 | 5 | 5 |
| OSM 要素 | 27 | 27 |
| Google Place ID | 38 | 38 |
| ACRA 暂存候选 | 2 | 2 |
| 复核事项 | 41 | 41 |
| 字段证据 | 33 | 33 |
| 原 ACRA 执行记录 | 6 | 6 |
| 原 ACRA HTTP 记录 | 10 | 10 |
| 原 ACRA 观察 / 人工动作 | 2 / 0 | 2 / 0 |

正式库全部表的行指纹一致，OSM 行及文件摘要一致；历史授权、既有配置及任务 5.2.4 报告/证据摘要一致。三库 integrity_check 为 ok、foreign_key_check 无错误；新任务库实际 HTTP 记录及真实变化记录均为 0。

继续执行 [Singapore Open Data Licence](https://data.gov.sg/open-data-licence) 与现有字段级 RightsGrant。仅限 9 个公司登记字段；额外列先拒绝，地址、人员、联系方式不作为登记字段导入。登记身份与行业代码不能自动构成生产业务或销售资格证明。

## 9. 局限与后续门槛

动态集合 API 和新 A 分片协议目前只通过离线测试；27 个分片的当前完整 ID/结构/版本未统一联网验证。必须逐分片做结构检查。资源上限截断的任务为 partial，不能宣称完成全分片覆盖；同版本 partial 不自动重新下载。

全国企业数、完整召回率、跨分片真实重复率未测量。没有完整人工标签，不报告准确率。恢复及临时链接行为需要未来有界真实试点补充证据。

建议下一步仅授权扩展计划中的 A Primary 23951 试点。本阶段停在离线验收，不使用旧授权剩余额度，不发起新 API 请求。
