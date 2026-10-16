# 任务 5.2.7｜真实历史质量与待执行比较报告

日期：2026-10-13。当前真实资料来自任务 5.2.4/5.2.6；本阶段数据 API 请求 0，新企业数据 0，新人工确认 0。

## 1. 三个新任务的测量状态

| 待执行任务 | CSV 行/有效 UEN | 活跃/非活跃 | 新增/已有关联 | 生产确认/联系方式/销售资格 |
|---|---|---|---|---|
| B Primary 23951 | 未采集 | 未采集 | 未采集 | 未评估 |
| A Secondary 23951 | 未采集 | 未采集 | 未采集 | 未评估 |
| C Primary 23959 | 未采集 | 未采集 | 未采集 | 未评估 |

未采集不是数量 0；没有把离线 fixtures 计入这些行。每任务未来会报告 Primary/Secondary 命中、主体/行业关联重复、业务文字支持程度、复核和销售准入，不能用登记匹配代替实际生产。

## 2. 已有真实历史

| 范围 | CSV 行 | 有效 UEN | 活跃暂存 | 非活跃排除 | 新复核 | 当次 HTTP / 文件 bytes |
|---|---:|---:|---:|---:|---:|---|
| C Primary 23951，任务 5.2.4 | 6 | 6 | 2 | 4 | 2 | 6 / 1,066 |
| A Primary 23951，任务 5.2.6 | 2 | 2 | 1 | 1 | 1 | 6 / 383 |

当前暂存主体 3 个，均 Live Company / Local Company / Primary 23951。上表只列两次成功过滤文件，不将更早失败诊断当作企业样本。旧 C 非活跃记录的完整 UEN 集合未重建，不能直接把两文件 8 行称为 8 个当前唯一企业或全国数量。

| 候选及 UEN | 分片 | 原评估 | 只读业务文字解释 | 人工状态 |
|---|---|---|---|---|
| CHINA YONGSHENG LIMITED / 197302032R | C | description_conflict | 业务文字没有全部 ready-mix 锚点；具体业务待确认 | 行业/生产/工厂 unknown，sales pending |
| CONCRETE INDUSTRIES PTE. LTD. / 200821841W | C | description_missing | 来源描述 NULL | 同上 |
| ALLIANCE CONCRETE SINGAPORE PTE. LTD. / 200516266D | A | possible | 来源描述 NULL；登记代码支持候选，不支持生产确认 | 同上 |

原状态未重写。旧词面冲突标签 1，当前主描述缺失 2、具体性未支持 1；**独立证明的行业矛盾数量未知**，不能把字符串锚点不全认定为错误行业。旧 0.40 与新版 0.55 等是规则权重，未经准确率校准。

所有三条均未准入正式 Company，也没有本阶段新增官网、电话、业务邮箱或工厂证据。ACRA 九字段未提供联系方式，源返回数为 0 不代表企业没有联系方式；实际可正式销售的已确认主体为 0。

## 3. 改进后的统计口径

- csv_processed_rows 为最多 20 行内实际处理数。若超过该限制，partial=true、csv_returned_rows=NULL、minimum_returned_rows 至少 21，不把样本数当文件全部行数。
- waiting 或失败且未得到合规 CSV 时，业务量保持 NULL；文件接收 bytes、响应 bytes、已知 HTTP 状态与预算预留独立记录。没有 HTTP 响应的预留标为 uncertain，不强行认定真实 HTTP 数。
- new_uen 和 existing_uen_associations 按文件开始前的已知主体/状态集合、不同有效 UEN 计算。active_candidates 等保留登记行口径；新增暂存和人工确认另按主体统计。
- 活跃准入以现有状态白名单为门槛；未在白名单不能当作实际仍在生产。状态原文继续保留，未知状态不提升为已核实注销或已核实经营结论。
- cross_shard_duplicates、cross_rule_duplicates、cross_industry_duplicates 分别表示已有来源分片、journal 关联的查询规则及历史目标代码关联；不是重复创建企业数。旧主体缺少查询 journal 时明确 legacy_scope_unresolved_uen，不补造历史关联。
- multi_industry_uen 表示同一返回登记行的主次字段具有两个不同已映射代码，不等于执行了两次查询或两家企业。
- 9 列实际同时提供另一目标 SSIC 时可以记录第二个登记关联，注明真实 query_side/query_code 和 returned_registration_field。没有依据的代码、网站或联系方式保持未知。
- description_lexical_mismatches 与 description_missing 可解释；description_conflicts 未有独立证据时为 NULL，不能伪造已证明矛盾。
- 生产、工厂、行业人工确认与销售资格分别读取当前准入门槛。needs_recheck 的旧确认不视为当前有效确认；商业价值不因联系电话缺失自动降为无价值。

新增统计仅对将来的任务生效，不改写旧已保存统计。`acra batch quality` 中 C 历史任务是 receipt-only 引用，该侧库内 HTTP 数为 0，不代表当时没有真实请求；完整历史费用/请求仍保留在旧账本和阶段报告。

## 4. 去重测试与真实证据边界

隔离合成测试已验证：同一 UEN 的 C Primary 23959、A Secondary 23951、C Secondary 23951 三查询只产生一个候选，保留四个登记字段关联及三个任务观察，并保留原人工标志。第三查询只是测试输入，本阶段没有授权或执行对应真实 API。

重复行样本 21 条时只处理 20，新增 UEN 仍为 1，文件内重复不当作历史主体，状态 partial 且不宣称完整覆盖。三任务 17 请求预算时第三个文件被阻止；两个其他任务结果保留。

真实当前 A/C 没有相同 UEN 重叠，跨分片真实合并没有个案。真实主次过滤、多目标代码合并、状态更新和等待恢复仍需后续有界联网证据，不能用上述模拟测试声称已实测成功。

## 5. 独立核实清单与任务 4 接口

已为现有三候选各生成七项（共 21），稳定 ID、source_url=NULL、proposed_values=NULL、rights_status=unknown，不创建 FieldEvidence：

| 核实事项 | 任务 4 字段 / 操作 | 所需证据 |
|---|---|---|
| 当前法人/UEN | company_name、country_code；后续 existence 复核 | 当前登记身份与同一法人独立资料 |
| 官方业务资料 | industry_category、business_role；ACRA industry 复核 | 可合法使用的独立业务资料，不仅登记代码 |
| 主营产品 | products | 当前产品目录、官方资料或有使用权的人工证据 |
| 实际生产角色 | business_role；ACRA production 复核 | 当前制造、供应、承包角色的可核查区别 |
| 工厂 | factory_evidence；ACRA factory 复核 | 独立设施证据；注册地址不是工厂证明 |
| 官网 | website、官网身份及权限审核 | 官网归属与允许访问/保留的依据 |
| 公司公开业务电话/邮箱 | phone、email | 合法业务联系方式，排除无依据的个人信息 |

这些是准备任务，不是事实或许可。已有三候选 company_id=NULL，须经明确人工准入后，才能进入任务 4 的 propose/submit/decide 流程；无可靠证据与适当使用权时，不填字段或改确认状态，也不自动爬取网站。

只读 PowerShell 查看：

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -m verdantrock_leads.cli acra verification-plan
& $py -m verdantrock_leads.cli acra verification-plan --id "1f055371-43bb-451a-8aa5-21e761a47c55"
& $py -m verdantrock_leads.cli acra candidate-detail --id "4c89b4b6-1a96-4a7d-b1da-44a7fdb07599"
& $py -m verdantrock_leads.cli acra candidate-detail --id "3cbe65b4-d686-48e1-a110-364bb5cf2fd7"
& $py -m verdantrock_leads.cli acra batch quality
```

本阶段没有执行 acra review、promote、enrich propose/decide 或 website permit 等写入操作。21 项机器可读清单在 `data/diagnostics/task5_2_7_verification_plan.json`。

## 6. 许可、数据保护与局限

继续使用既有 [Singapore Open Data Licence](https://data.gov.sg/open-data-licence) 与字段 RightsGrant，Dataset ID、版本、任务规则和观察日期保留。登记、地图、独立业务证据分开；不混入 Google 字段，不抓取人员或完整 ACRA CSV，不改变 Google 预算。

全部历史正式/OSM/任务表行一致，3 候选、42 复核、33 字段证据及旧授权/费用账本未变；本次三新任务均未写入执行表，也未建立新实际授权。数据库版本没有迁移。

未有完整人工标签，Precision、Recall、当前生产有效率均未测量。B 结构仍未知，A Secondary 和 C 23959 真正返回数未知；所有新分片业务指标待用户授权后的实际响应。最终当前代码完整回归 **459 passed，0 failed**；模拟数据与真实历史统计已分离，详细证据见验收报告。
