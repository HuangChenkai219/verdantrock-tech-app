# 任务5.2.12｜最终数据质量报告

归档日期：2026-10-15（Asia/Singapore）。范围仅B Primary23951、A Secondary23951、C Primary23959的本批已处理样本；不代表全部新加坡企业或全球覆盖。

## 1. 数据粒度与可用性结论

官方登记数据已经实际取得，**22条处理记录=22个不同UEN，4个活跃候选，18个非活跃观察**。适合进入受控人工核实，不足以形成已确认生产企业或正式销售客户目录。合法字段有限不表示企业没有官网或价值；未知不得视作不存在。

| 指标 | B | A | C | 全批次 |
|---|---:|---:|---:|---:|
| 文件接收字节 | 275 | 357 | 2,467 | 3,099 |
| 已处理登记记录 | 1 | 1 | 20 | 22 |
| 实际返回登记总行数 | 1 | 1 | 未知，至少21 | 未知，至少23 |
| 有效且不同UEN（已处理） | 1 | 1 | 20 | 22 |
| 完整性状态 | completed | completed | partial | 存在未处理范围 |

CSV完整字节已在限额内接收，C的partial由**业务处理行上限**触发，不是下载2MiB超限、HTTP失败或版本漂移。原始CSV不持久化，因此无法在本轮离线数清剩余行或恢复其内容；第21条存在不代表其UEN/类型/行业已验证。B/A的coverage_complete仅指该次指定过滤文件，不能延伸到整个分片、其他行业或全国。

## 2. 全部新增、重复及行业指标口径

| 指标 | 原字段/依据 | B | A | C | 合计 |
|---|---|---:|---:|---:|---:|
| 处理登记行 | csv_records | 1 | 1 | 20 | 22 |
| 有效/不同UEN | valid_uen / unique_uen | 1 / 1 | 1 / 1 | 20 / 20 | 22 / 22（联合核验） |
| 活跃登记 | active_candidates | 0 | 1 | 3 | 4 |
| 非活跃登记 | inactive_records | 1 | 0 | 17 | 18 |
| 新增观察UEN | new_uen | 1 | 1 | 20 | 22 |
| 已有UEN关联 | existing_uen_associations | 0 | 0 | 0 | 0 |
| 新增候选/复核 | new_candidates / new_reviews | 0 / 0 | 1 / 1 | 3 / 3 | 4 / 4 |
| 目标Primary命中 | primary_matches | 1 | 0 | 20 | 21 |
| 目标Secondary命中 | secondary_matches | 0 | 1 | 0 | 1 |
| 首次导入同源重复 | same_source_duplicates | 0 | 0 | 0 | 0 |
| 跨规则/分片/行业已知重复 | 三项duplicate指标 | 0 | 0 | 0 | 0 |
| 单行多映射行业UEN | multi_industry_uen | 1 | 0 | 2 | 3 |
| 查询侧描述缺失 | description_missing | 1 | 0 | 16 | 17 |
| 查询侧描述词面不支持 | description_lexical_mismatches | 0 | 1 | 4 | 5 |
| 独立确认行业/生产/销售 | 人工证据确认 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |

这些数字均为**首次导入**口径，已与任务库观察记录、行业关联和候选主体联合核对；不能把本地重放增加的重复计数混入首次采集总数。

### 关键解释

1. **new_uen=22不等于新增22个客户。** 该指标以本文件前已知登记身份为参照，包含18条非活跃；活跃暂存新增只有4。原主档companies未增，仍5。
2. **22个UEN联合唯一性已单独核验。** 三任务之间无交集，与基线备份中的已有候选/登记状态UEN也无交集；备份仅以只读连接查询，没有恢复。不存在真实跨规则/跨分片重复案例。
3. **行业关联新增25≠25个企业。** industry_links累计2→27，本批新增25：21条primary关联、4条secondary关联。22个UEN各至少一个映射，另3个UEN有第二个已映射代码，故22+3=25。额外关联来自同一登记行的另一SSIC字段，并非执行了其他行业查询；其中2个额外代码为23940、46639，只作为合法返回字段观察，不形成额外任务。
4. **3个多行业UEN全部非活跃。** B的1个UEN有23951/23959；C的2个分别有23959/46639、23959/23940。未形成活跃候选的跨任务多行业合并实测；全批cross_rule/cross_shard/cross_industry_duplicates仍0。
5. **changes新增22是观察日志，不是22次资料变更。** 本批22条changed_fields_json均为空，status_changes/industry_changes均0。record_states新增22使累计24，不能与活跃候选累计7混用。
6. **描述缺失17、词面不支持5的分母都是22。** 包含非活跃观察；4条活跃候选中2条描述缺失、2条词面不支持。description_conflicts为null，不能将词面不匹配定为已经证实的业务冲突。
7. **主21/次1是当前目标查询命中。** industry_links的次行业4还含3个行内额外关联，不能把次行业查询命中写成4。
8. **本地重放重复22不属于新增发现。** 重放每任务1/1/20条同源重复，新候选和新复核均0，主库/任务库行哈希完全不变；复用了原执行的内存CSV，没有额外HTTP。归档未再次导入。

样本活跃比例4/22≈18.2%，非活跃18/22≈81.8%；这反映文件前缀样本，不能作为全国行业活跃比例或线索精确率。没有独立人工真值，Precision/Recall均不计算。

## 3. 四条新增候选及稳定复核入口

登记字段来源：ACRA / data.gov.sg；A版本2026-10-14T17:17:16+08:00，C版本2026-10-14T17:16:59+08:00。保留原名称，不猜测官网、电话、邮箱或工厂地址。

| 登记名称 | UEN | 查询来源 | Candidate ID | Review ID |
|---|---|---|---|---|
| AUTO LEAN PTE. LTD. | 202214760W | A / Secondary23951 | 3765fa0f-98d8-47ad-8a54-083ee55d45f4 | 9834153a-8395-4aa8-99a5-87d8b3d424a0 |
| CEMAC TONG (PRIVATE) LIMITED | 196600224G | C / Primary23959 | 346b491b-4037-41d5-af5a-7440e832750d | e1d758ee-afab-4817-b70f-f727b7c5871c |
| CEMENTONE (S) PTE LTD | 198803193W | C / Primary23959 | 7b15c30b-a57a-4341-bfd7-6a33ebc40444 | c0caf10a-8d0b-4114-8c69-b85cc0659e4f |
| CPP GLOBAL PRODUCTS PTE LTD | 199200388D | C / Primary23959 | da2bfbaa-53a8-4df0-bb74-44c2c8080036 | 1d891d93-ae2c-494c-81e8-2aa29cb4aba1 |

四条均Local Company / Live Company；数据库status=staged、review.status=open，industry/production/factory_confirmation=unknown，sales_approval=pending，company_id=NULL。复核原因均registry_candidate_requires_independent_verification。本报告仅记载核实事项，**没有创建新的数据库任务或修改确认状态**。

### AUTO LEAN PTE. LTD.｜202214760W

- Primary23951并未命中：实际主行业为41001；本次命中**Secondary23951**。
- 主、次业务描述均为“GENERAL CONSTRUCTION & POST TENSIONING WORK”，不能由次行业代码断言拥有商品混凝土工厂。现规则标记business_text_specificity_unconfirmed，配置证据权重0.45不是经校准的45%真实性概率。
- 核实：准确法人/UEN对应、实际业务是否以施工/后张工程为主、是否生产/供应商品混凝土、工厂/搅拌站所属法人及独立公开产品证据；然后才核实官网与业务联系方式。

### CEMAC TONG (PRIVATE) LIMITED｜196600224G

- Primary23959，Secondary64202；主、次描述均“HOLDING COMPANIES”。这是重要的语义复核信号，尚不能定为错码，也不能认定控股公司自身经营工厂。
- 核实：是否为控股法人、实际产品经营主体/子公司/工厂与本法人关系，是否存在独立公开的23959类产品生产证据；避免把集团或关联公司的工厂归给本法人。

### CEMENTONE (S) PTE LTD｜198803193W

- Primary23959、Secondary41009，两个描述字段均null。配置权重0.55仅来自主行业登记代码，名称也不足以确认生产业务。
- 核实：当前主营产品、制造/经销/施工角色、实际工厂和经营法人；补充可用的独立官网、公司电话/业务邮箱证据。

### CPP GLOBAL PRODUCTS PTE LTD｜199200388D

- Primary23959、Secondary22215，描述均null。两个代码不自动证明同一制造设施、生产材料或客户需求。
- 核实：具体产品/材料、是否自有制造或仅销售、设施与本法人关系；对官网和公开业务联系方式逐字段记录来源和使用权。

**共同核实清单**：①当前法人/UEN；②官方或独立公开业务资料；③主营产品与制造/经销/承包角色；④实际生产与可验证工厂；⑤官网归属；⑥可使用的公司电话；⑦公开业务邮箱。各判断独立，有证据才更新；未核实项保持unknown。采购需求和销售准入另行确认，不因行业相关就自动批准。

旧3条ACRA候选及原21项独立核实计划保留，本报告没有将文档清单冒称为新增28项系统任务。

## 4. 分维度质量评价

| 维度 | 已有证据 | 局限/处理 |
|---|---|---|
| 登记身份 | 22个UEN格式合法、官方数据、Local Company；4条Live Company | 仅登记观察，实际经营存在与独立身份核实仍未知 |
| 行业相关性 | 精确查询侧SSIC22/22、4条候选命中配置类别 | 只是登记代码一致；0条独立行业/生产确认，4条均需复核 |
| 地理/设施 | SG登记辖区 | 未请求地址/坐标，不推断新加坡工厂或地点，完整性未测 |
| 联系方式 | 本批次获得0项 | 九字段不含联系方式；官网/电话/邮箱为未知，不代表不存在或无商业价值 |
| 来源/许可 | 官方Dataset ID、发布版本、九字段、观察时间和RightsGrant保留 | 本轮未联网重新审查条款；只沿用既有已评审许可，不能扩展到其他字段/产品 |
| 新鲜度 | 三分片锁定与下载前版本一致 | 数据集更新时间不等于每家企业业务/联系方式最后核实时间 |
| 人工状态 | 4条新增复核open；累计7个候选全待核实 | 0次新人工动作，不能把pending解读为已确认或不相关 |

现有RightsGrant的通用facts授权字段为company_name；UEN/登记状态/SSIC等保留在ACRA专用非个人九字段登记结构，不自动扩展通用CRM字段授权。没有地址、个人姓名、负责人、曾用名或审计机构字段进入候选。源使用限制、署名及身份/行业/生产/销售分离继续适用。

## 5. 数据层与增量对账

| 数据对象 | 之前 | 之后 | 增量 | 含义 |
|---|---:|---:|---:|---|
| companies | 5 | 5 | 0 | 正式主档，不等于ACRA候选 |
| acra_candidates | 3 | 7 | 4 | 活跃登记候选 |
| acra_observations | 3 | 7 | 4 | 主库活跃候选来源观察 |
| review_queue | 42 | 46 | 4 | 尚待人工处理的新增事项 |
| industry_links | 2 | 27 | 25 | 主/次登记行业关联，含非活跃记录 |
| record_states / changes | 2 / 2 | 24 / 24 | 22 / 22 | 登记状态/来源观察日志，不是新增客户或资料变更数 |
| 任务库calls | 8 | 23 | 15 | 本批次全部HTTP；主库acra_calls不承担本批次计费 |
| OSM / Google ID / 字段证据 | 27 / 38 / 33 | 相同 | 0 | 历史独立来源保留 |

原integrity与本轮只读核验一致，三库全部ok/FK0，旧候选DTO变化0。无新增production_confirmed、factory_confirmed、sales_eligible；这些0限于当前ACRA候选及本次来源链，不替代全公司其他业务的状态评价。

## 6. Partial后续和质量缺口

C采用文件前20条而非随机抽样，存在顺序选择偏差；没有证据证明官方排序语义或余下活跃企业数量。不能根据4/22提高“来源质量分”，也不把描述缺失直接计为无效企业。

建议以后单独授权C的有界更高行数试点，并记录完整文件总行数/解析上限/处理数/余量，保留2MiB及两次Poll限制。不能依赖未核实的服务端分页、OR或区间分块能力；新任务不得清除本次partial或假称继续读取已丢弃的原始CSV。具体方案见 [后续建议](TASK5_2_12_NEXT_STAGE_RECOMMENDATIONS.md)。

尚无真实跨分片重复、跨任务多行业同UEN、状态/行业变化、waiting恢复或故障恢复样本；独立业务标签、联系人核实与全量覆盖也缺失。优先补充这些证据，而非仅追求更多分片/企业数量。

## 7. 审计来源与检查方法

原文件：[result](../../../data/diagnostics/task5_2_12_result.json)、[integrity](../../../data/diagnostics/task5_2_12_integrity.json)、[baseline](../../../data/diagnostics/task5_2_12_baseline.json)。本轮：[安全审计汇总](../../../data/diagnostics/task5_2_12_final_archive_audit.json)。

只读查询以acra_candidates.id与baseline.candidates的ID集合差确定4条新增；以version_selections.job_id关联changes/industry_links，使用COUNT(DISTINCT uen)确认22；以calls.grant_id过滤本授权并与result.calls逐条比较15；逐候选review_id核对open状态。UEN格式/精确SSIC/实体类型使用已有模型与规则复验，Scope Hash与稳定任务ID通过现有纯规划函数重算，没有执行器调用。

本轮无代码修改或全套Pytest重跑；原完整532项通过属于执行前离线证据。新的24项只读审计断言全部成立，不称为新增24项Pytest或模拟采集结果。本次仅生成报告，原始记录和人工判断未更改。
