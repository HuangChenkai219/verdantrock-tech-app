# DOC-ARCHIVE-01 正式验收报告

## 1. 基本信息与结论

项目：`D:\Thoma\Codex files\verdantrock-tech-app`。执行日期2026-11-15至16。分支main，HEAD `936696d5d44dfacbc26415bf59d56bc88dce1fad`。不提交Git，不运行真实采集、业务服务、身份登记或数据库迁移。

**任务报告及配套资料集中归档、单份迁移、旧路径清理通过；历史资料完备性仍保留4项独立验收源待定位。** 不将8份当前动态矩阵当作不可变历史报告，不将旧版源码基线55项既有差异改写为PASS。

累计迁移312份文件：首批136份（135 MD＋1 SBOM）、追加2份历史MD快照、扩大范围174份任务资料。旧312路径均撤销，规范目录各保留一份。另有本轮新验收MD1份。49份非报告MD原位保留，不因TASK/M/D前缀盲搬现用契约。

## 2. 按负责人指令推进的范围

| 阶段 | 实际处理 | 依据与限制 |
| --- | --- | --- |
| 初始归档 | 136份有路径／摘要绑定的原件先创建保护副本 | 原件保护要求，未假定可以删除 |
| 批准单份迁移 | 撤掉136旧原件，更新37份MD的126处URL | [精确批准](evidence/doc_archive_01/relocation-approval.json)，旧基线不改 |
| 唯一目录追加 | 集中D2、D14两份完整历史MD快照，删除旧位置 | [追加指令与证明](evidence/doc_archive_01/supplemental-relocations.json)，不增加任务或PASS |
| 任务报告范围扩大 | 再迁移174份实施、测试、安全、审计、计划、调查及交付资料 | [逐文件角色计划](evidence/doc_archive_01/task-documents-plan.json)，不是按REPORT文件名筛选 |
| 非报告保护 | 保留49份README／AGENTS／许可证／现用规范 | 附原路径和理由；不是任务报告的文件不搬 |
| 必要规范引用 | 仅适配3份非报告规范的6个URL | [另行明确批准](evidence/doc_archive_01/nonreport-link-approval.json)，不移动文件、不改条款 |

Owner宿主实际读取的 `docs/d22/GOVERNANCE_POLICY.md` 原路径和字节不变；不修改Owner宿主、业务代码、国家或期限等治理规则。

## 3. 文件统计与目录

| 口径 | 开始 | 最终 |
| --- | ---: | ---: |
| 全工作区递归MD（含依赖、缓存） | 985 | 987 |
| 项目追踪／未忽略且存在的MD | 360 | 363 |
| 分类区MD | 0（报告分散） | 312 |
| 实际迁移旧文件 | 0 | 312（311 MD＋1 SBOM） |
| 本轮新验收MD | 0 | 1 |
| 非报告保留文件 | — | 49 |

最终项目MD多3份的原因：本轮新增INDEX／验收各1份，以及原Git忽略的D2历史快照进入追踪范围；不是多保留报告副本。全工作区只新增2份MD，任务文档迁移不增加全文副本。

```text
docs/acceptance/
├── README.md
├── INDEX.md
├── catalog.json
├── oss/                 9 MD + 1 SBOM
├── d-series/            141 MD
├── lead-collection/     107 MD
└── platform/            55 MD（含本轮验收）
    ├── generated/       原生成器输出的8份动态MD矩阵
    └── evidence/doc_archive_01/
```

分类区共312份MD和1份SBOM。正式验收MD91份（历史90＋本轮1）、历史验收MD快照2份、其他任务配套MD219份、SBOM1份。INDEX正式任务身份仍92行，不把配套资料或快照计作新增通过；另有174份任务资料索引。

根目录和旧D系列目录不再放任务报告；保留的M前缀契约等有明确非报告角色，详见49项保留清单。未创建空的crm／materials／other分类。D2、D3沿正式D系列归档。

## 4. 完整映射与无遗漏证据

[当前312份新旧路径CSV](evidence/doc_archive_01/path-mapping.csv)含原／新绝对路径、任务、类型、大小、迁移时SHA、旧位置状态及版本证明。当前摘要另见[最终交付清单](evidence/doc_archive_01/final-delivery.json)，生成矩阵以当前生成结果为准。

[正式验收逐份对账](evidence/doc_archive_01/acceptance-completeness.json)：90份原正式报告＋2份历史快照＋本轮1份，预期93、实际93，漏迁0。完整递归检查正式验收目录外0，未识别候选0。[任务资料核验](evidence/doc_archive_01/task-documents-integrity.json)：174份追加资料逐份存在，旧路径0；目录外任务资料0（已核定的非报告49项除外）。

补充快照之一来自原Git忽略的旧临时目录，不能因为未追踪而漏掉。M4验收计划、D26矩阵、实施和来源报告等现已按任务配套资料归档，不再以“不是正式验收”留在外部。

## 5. 历史内容、版本链和其他文件

- 首批136份：73份字节相同，63份仅适配774处Markdown URL。
- 追加D14快照保持原字节；D2快照只沿用已核验D2映射适配13个URL，原SHA可恢复。
- 174份新增资料和44份受影响MD只作路径相关URL调整；源／新SHA和逆补丁均在[任务资料迁移日志](evidence/doc_archive_01/task-documents-ledger.json)。其中3份非报告规范恰为批准的6个URL，条款不变。
- 新旧两轮URL版本链按顺序逆向还原，不把后一次路径适配误判为正文丢失；数据库和非MD业务文件不能使用此文档映射。
- 8份动态派生MD由原feature_coverage.py在platform/generated更新。JSON／CSV权威源仍在docs/coverage；不手改矩阵、不复制出第二套功能目录。它们本来允许更新，保留迁移前SHA但不虚称每个旧生成全文均可恢复；当前内容通过原生成器无漂移核验。
- 原保护清单不修改、不重签。直接按旧物理路径检查会发现获批准迁移的MD缺失；[当前保护核验](evidence/doc_archive_01/relocation-integrity.json)明确用文档原字节证明承接这些逻辑路径，不声称旧路径仍在。
- 非报告49项不迁移。README必要导航随路径更新；3份规范仅改获准6个URL；AGENTS记录长期规范。实际运行治理政策、业务代码、数据库、真实来源配置、第三方许可证不改。

8份矩阵是动态输出，其余归档文档的变化限制在URL。所有历史验收状态、日期、测试数、业务ID与失败记录保留。旧代码引用仍作为历史记录保留，冻结旧阶段报告生成器，不重新执行历史真实来源任务。

## 6. 实际验证

| 检查 | 结果 | 证据 |
| --- | --- | --- |
| 文档与版本链定向测试 | PASS：40个文档用例＋19个覆盖用例，共59个独立节点 | [最终59项组合](evidence/doc_archive_01/final-unique-tests.xml)；先前40项选定复测为历史证据，不重复累计 |
| 原覆盖门禁 | PASS：19个用例；原生成器更新后无漂移 | [生成日志](evidence/doc_archive_01/task-documents-coverage-render.log)、[无漂移](evidence/doc_archive_01/task-documents-coverage-check.log) |
| 位置约束 | PASS：验收目录外0，任务资料目录外0 | [正式报告位置](evidence/doc_archive_01/report-location-check.json)、task-documents check |
| 本地文件链接 | PASS：1604处本地文件目标，缺失0 | [全项目链接](evidence/doc_archive_01/all-project-links.json) |
| 原件版本与单份目标 | PASS：138份原件及174份追加资料的旧位置清理、当前目标和版本链 | [第一批及快照](evidence/doc_archive_01/relocation-integrity.json)、[任务资料](evidence/doc_archive_01/task-documents-integrity.json) |
| 保护组499／39 | PASS（获准MD路径变化由原字节证明核验），非MD文件实际核验 | 同上；不说所有旧MD物理路径未变 |
| 原库31／历史副本3 | PASS：实际文件字节不变，不使用数据库别名 | 同上 |
| 正式库3／Workbuddy74／截图26 | PASS：原文件与摘要匹配 | [原始核验](evidence/doc_archive_01/formal-template-integrity.json) |
| 旧209源码基线 | FAIL保留：55项既有版本差异，不是本轮业务修改 | [逐项前后](evidence/doc_archive_01/legacy-protection-review.json)，不更新基线掩盖 |
| 问题／来源／能力状态 | PASS：89项问题ID及状态、23条禁用来源、159项功能能力状态保留 | [安全边界](evidence/doc_archive_01/safety-boundaries.json) |
| 外链远端、所有fragment、业务回归、Windows原生启动 | NOT RUN | 本轮不据此声称生产或原生业务通过 |

所有首次失败保留：模块缺失RED、规则排除3项、单份迁移7项、数据库别名与未执行迁移2项、外部模板路径1项、发现目录外快照、规范／索引分类RED、英文／不可读候选3项、追加任务资料与生成路径4项、二轮URL版本链1项、独立复核发现按名称豁免1项。修复通过不抹除初次记录。不把20／27／30／33／36／40等跨轮重叠数量相加；最终为40个文档用例＋19个覆盖用例共59个独立节点。

## 7. 长期约束与实际修改

新任务报告及其实施／测试／安全／审计／计划资料直接在docs/acceptance对应分类保存唯一正文，维护catalog后生成INDEX。日常共同覆盖脚本同时检查正式报告和所有已核定任务资料的位置；新未知项目MD需要先分类；仅豁免已核定49个非报告路径，不能用README、AGENTS或许可证名称绕过。

保持README、AGENTS、许可证和现用契约规范的非报告用途；不把它们全部搬进报告目录。旧迁移execute已提交，不重跑。verify只对业务和受保护内容只读，会更新本轮JSON核验元数据；不等于整个证据目录无写入。

实际代码范围只有文档工具tools/doc_archive/*、两份文档检查脚本scripts/feature_coverage.py和check-feature-coverage.ps1、文档测试。前端、Rust、Worker、UsageLedger、Owner、业务API、数据库、权限和生产依赖无改动。[实际文件清单](evidence/doc_archive_01/final-file-list.json)。

独立最终复核无Critical／Important问题；发现1项Minor：按文件名豁免范围过宽。已保留首次失败，收紧为精确路径分类，再运行59项测试通过。复核只读重算138＋174迁移、37＋44文档编辑及499／39／31／3保护组，全部匹配；[复核记录](evidence/doc_archive_01/task-documents-final-review.json)。

## 8. Git与完整性

初始main/936696d，已有11份跟踪修改和207份前两轮未跟踪成果、暂存为空；首次工具测试后采集214份未跟踪含本轮7份工件，明确区分并冻结2758份既存文件。

本轮不切换分支，不reset／clean／stash，不暂存或提交。Git中删除／新增是迁移的未提交表现，不是丢失原始报告；旧内容由原SHA及版本链可核验。最终分支、HEAD、索引与逐文件变更见[最终工作区](evidence/doc_archive_01/final-workspace.json)。原始SQL库及非MD证据、模板、真实来源数据没有被清空或重建。

## 9. 遗留与验收结论

- D23、D26.1、D26.5.3、TASK5.2.1的独立完整验收MD源未取得，维持MISSING_SOURCE；现存审计／诊断／计划已归档。不是漏搬已经存在的文件，更不能凭聊天摘要补写PASS。
- OSS-01.2仍部分通过；OSS-01.2-R1仍部分通过，安全FAIL及原生供应链BLOCKED不改。
- D26.6.2原FAIL、Fix及最终技术结论并存；不把D26.5专项原生通过扩大成全阶段通过。
- 旧源码基线55项差异保持记录，未经授权不恢复历史源码或重签旧基线。

**现存任务报告及配套资料的集中、去重、位置和保护验收通过；档案历史完备性仍有上述4项缺源，真实Owner、来源准入及生产权限不在本次验收范围。** 完成后停止，不启动后续OSS／D阶段，不提交Git。
