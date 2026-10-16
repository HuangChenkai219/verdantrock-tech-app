# 任务 5.2.7｜离线验收报告

日期：2026-10-13。范围为离线开发、历史审计和三个限定真实试点的执行计划；本阶段未获新企业数据请求授权。

## 1. 结论

已实现三个明确选择的任务计划、跨查询登记关联与观察、更加清楚的 partial/waiting 质量统计，以及三条现有候选的独立核实清单。**本阶段数据 API 请求 0、实际新授权 0、新执行任务 0、新企业/复核/字段证据 0。**

建议批次上限：**18 HTTP、每任务 2 Poll（共 6）、每文件 2 MiB（共 6 MiB）、每任务处理 20 行（共 60）**，公开接口费用估算 US$0。目录沿用任务 5.2.6 的官方保存证据；若另行授权刷新目录，则需要 19 HTTP，当前推荐不刷新。

新授权后可进入受控真实预检，当前还不能直接执行：B 分片停用、结构待独立验证，三个任务也没有实际授权。未开展全国 27 分片扫描、其他国家、定时任务、GUI、云端或泛微同步。

## 2. 任务 5.2.6 审计

用户要求先重跑最终代码全量测试，已在修改前实际执行：**447 passed，0 failed，177.04 秒**。

| 历史范围 | 任务状态 | 数据版本 | 证据 |
|---|---|---|---|
| C Primary 23951 | completed | 2026-09-16T02:00:37+00:00 | 任务 5.2.4 原真实 CSV/运行；任务库为历史引用 |
| A Primary 23951 | completed | 2026-09-16T02:00:50+00:00 | 任务 5.2.6 真实 CSV、6 次请求及幂等重放 |

两分片已分别保留九字段映射；B 的真实 Dataset ID 和版本来自已保存的官方 collection 2 目录，但 B metadata/schema 未验证。27 个目录分片只有 A/C 启用，B 仍停用，没有导入未经核实的配置 ID。

确认 skip_unchanged 保存及重复领取保护继续通过测试；旧 C/A completed、所有旧授权/调用及三条候选保持原行一致。SSIC 配置与现有 Primary/Secondary 权重未修改；23951 和 23959 仍为登记行业候选信号，不能认定实际生产。

## 3. 代码改动

| 文件 | 功能 |
|---|---|
| `acra/batch_planning.py`（新增） | 明确的 `SHARD:side:SSIC` 列表，复用原 Planner，不展开额外组合；禁用分片也计入待执行预算 |
| `acra/batch_quality.py`（新增） | 按任务读取调用、Poll、接收字节、partial/waiting 和登记/人工指标，未知总量保留 NULL |
| `enrichment/planning.py`（新增） | 使用任务 4 已有字段定义生成七类独立核实任务，稳定 ID，值/证据/权限均未填写 |
| `acra/batch.py` | 文件开始前冻结已知 UEN，区分新增与已有关联；保留返回行中两个已映射 SSIC；journal 指纹加入任务身份 |
| `acra/batch_executor.py` | resume 跳过已完成任务；Poll 已耗尽先停止；已 Initiate 的任务在恢复时检查原 schema，不静默换用变动结构 |
| `acra/service.py`、`acra/cli.py` | 只读 verification-plan，保留准入及人工审核门槛 |
| `acra/batch_cli.py` | plan-selected / save-selected / quality；原命令接口保留 |
| `tests/test_task5_2_7_expansion.py`（新增） | 精确组合、预算、UEN/多行业、partial、等待恢复、结构变化和核实计划回归 |

以上 `acra/` 路径均位于 `src/verdantrock_leads/b2b_sources/acra/`；任务 4 工具位于 `src/verdantrock_leads/enrichment/`。没有重写下载模块，没有修改配置、行业映射、数据库结构或迁移版本。

## 4. 实际规划结果

| 任务 | Dataset ID | 过滤 | ID | 最大请求 |
|---|---|---|---|---:|
| 新 B 分片 | d_3a3807c023c61ddfba947dc069eb53f2 | Primary 23951 + Local Company | 4ed657ee-056b-5ea9-ace6-1cb9bc0afa8f | 6 |
| A 次行业 | d_8575e84912df3c28995b8e6e0e05205a | Secondary 23951 + Local Company | d34e6967-10e4-5871-89ff-71ec30505817 | 6 |
| C 新行业 | d_c0650f23e94c42e7a20921f4c5b75c24 | Primary 23959 + Local Company | a8b881e7-1b7a-5bfb-b049-27518106746f | 6 |

Scope Hash：`b87dba3912f5685f1d2054371303ff063dffbf3d2860c7fb0f6655acd483a703`。

原来的笛卡尔参数会生成非目标组合；新列表仅生成上述三个，顺序遵循用户选择。B 状态 disabled，A/C 为 ready_for_authorization；全部 executable=false。原同版本已完成任务仍跳过。

每任务元数据 1、Initiate 1、Poll 最多 2、版本复核 1、下载 1。不能以过去某分片通过为本次免检理由。API 端点继续使用任务 5.2.4/5.2.6 已验证的 v1 Init/Poll 和 v2 metadata，九列、单代码 EQ、Local Company、URL 白名单及流式上限保持。

## 5. 去重和来源关联

- UEN 为主体身份，已知主体从正式 ACRA 暂存与任务状态观察读取；行重复不会将文件内新 UEN 错报为历史已有。
- 同一九列登记行若实际给出两个已映射 SSIC，保留两份代码关联。关联注明 returned_registration_field 和真正执行的 query_side/query_code，不能把另一个字段当作已经查询的行业。
- 不同查询任务记录各自观察 journal；相同任务重放保持幂等。旧 journal 未改写，新的指纹包含任务 ID，区分不同查询；兼容旧格式且同任务的指纹，防止格式升级本身增加重复观察。
- 保留人工判断；状态/代码/描述变化继续产生 needs_recheck 和新复核事项，不自动升级行业、生产、工厂或销售资格。
- 真实 A/C 样本未形成同 UEN 跨分片重复个案；本阶段跨分片/多行业合并仅为合成隔离测试，不能称真实验证通过。

legacy_scope_unresolved_uen 明示旧暂存记录缺少新任务 journal 的查询关联时存在的统计限制；已知 UEN 身份仍能去重，不能强行补造旧查询证据。

## 6. partial、waiting 和预算保护

partial 保留处理行数及“至少上限+1 行”的界限，文件总返回行数 NULL，不宣称完整覆盖。waiting 未收到企业文件时，业务指标 NULL，不填 0；已执行请求/Poll、实际接收字节和预算预留独立统计。

多任务 resume 跳过 completed/partial/skip_unchanged。某任务原授权 Poll 已用完时，在另一个 HTTP 前停止；新恢复授权的元数据若与原 Initiate schema 不同，也在 Poll 前停止。不会重复 Initiate、修改已登记上限或替换原下载条件。

合成三任务测试将预算压为 17，第三个文件请求被阻止，账本没有第 18 个请求。失败/等待未破坏其他任务结果。建议未来正式批次授权为 18，不能沿用任务 5.2.6 剩余额度。

## 7. 人工核实准备

只读命令已为 3 个登记候选生成 **21 项独立核实任务**：当前法人/UEN、官方业务、产品、实际生产角色、工厂、官网身份及使用权、公开公司电话/业务邮箱。

复用任务 4 的 company_name/country_code、industry_category/business_role、products、factory_evidence、website、phone/email 字段与 propose/submit/decide 工作流。目前没有 company_id 准入目标，也没有证据值/链接或使用权，FieldEvidence 写入仍被门槛阻止；未调用原 handoff 来绕过审批。

现有三企业均保持行业/生产/工厂 unknown、sales pending。源登记名只用于指认候选，不是独立业务证据。人工核实具体清单与 CLI 见数据质量报告。

## 8. 验证与数据完整性

最终当前代码完整回归：**459 passed，0 failed，180.29 秒**，包含原有 447 项及新增 12 项。最后完整运行在全部代码修复之后；没有以多次测试的去重合集替代本次全量结果。

此前相关 39 项通过。开发时通过 RED 用例复现了恢复结构变更和旧 journal 格式重复观察风险，修复后对应 GREEN 用例通过；曾有测试 fixture 错误读取不存在的 candidate_id，也已更正。全部验证均为离线或注入响应，没有因此发起真实请求。

全量测试执行中阻断 socket.connect/connect_ex 和 Requests HTTPAdapter.send，使用当前 pytest 参数运行：

```powershell
& .\.venv\Scripts\python.exe -m pytest -q --tb=short --basetemp=data/test_tmp/task5_2_7_final_complete --junitxml=data/diagnostics/task5_2_7_final_complete_tests.xml
```

上述列出相同测试参数；实际运行由 pytest.main 包装添加网络阻断。虚拟环境启动仍有既有 Python 路径提示，但命令退出码 0，未为本任务重建环境。

已实际执行新 CLI Dry Run、verification-plan 和逐行校验；报告证据：

- `data/diagnostics/task5_2_7_dry_run.json`：精确三任务及预算。
- `task5_2_7_verification_plan.json`：21 项待核实清单。
- `task5_2_7_current_quality.json`：当前真实历史质量。
- `task5_2_7_baseline.json`、`task5_2_7_final_integrity.json`：三库基线、最终行指纹及历史文件保护。
- `task5_2_7_baseline_tests.xml`、`task5_2_7_final_complete_tests.xml`：修改前及最终全量测试。

| 数据 | 前后数量 |
|---|---:|
| 正式企业 | 5→5 |
| OSM 要素 | 27→27 |
| Google Place ID | 38→38 |
| ACRA 候选 | 3→3 |
| 人工复核 | 42→42 |
| 字段证据 | 33→33 |
| 正式 ACRA 来源观察 / 人工动作 | 3→3 / 0→0 |
| 旧正式 ACRA 执行 / 调用 | 6→6 / 10→10 |
| 任务库任务 / 授权 / 调用 | 2→2 / 1→1 / 6→6 |

三库全部表行指纹一致；配置、旧授权及任务 5.2.6 报告/证据摘要一致，integrity_check=ok，foreign_key_check=0。版本保持 0007 / osm0001 / acra_batch0001。未修改数据库，无需迁移或新增数据库写入备份；原已有备份保留。

## 9. 后续范围

离线能力已准备；等待仅上述三任务的新授权。当前缺少新分片/Secondary/23959 的真实协议、行和去重证据，不推断新增客户数量。最坏 18 请求未保证文件在两次 Poll 内生成；未就绪需提交单任务最多 5 请求的独立恢复方案。

行业代码与实际业务不等价；没有独立人工标签，不计算准确率、召回率或客户有效率。本阶段完成后停止，不扩展其他任务。
