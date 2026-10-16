# 任务 5.2.6｜ACRA A 分片真实数据质量报告

日期：2026-10-13。真实数据仅来自本次已授权的官方 A 分片过滤 CSV；模拟测试与历史 C 数据分别统计。

## 1. 真实指标

| 指标 | 结果 |
|---|---|
| 实际 HTTP / 预留额度 | 6 / 最大 7 |
| HTTP 状态顺序 | 200、200、201、201、200、200 |
| Poll | 1 / 最大 2 |
| 整次运行耗时 | 61.399 秒 |
| 全部响应正文 / CSV | 43,529 / 383 bytes |
| CSV 表头字段 | 9，严格投影一致 |
| 实际 CSV 数据行 | 2 |
| 有效 UEN / 不同有效 UEN | 2 / 2 |
| Primary 23951 命中 | 2 |
| Local Company 条件符合 | 2 |
| 活跃 / 非活跃 | 1 Live Company / 1 Struck Off |
| 新暂存 / 新复核 | 1 / 1 |
| 既有候选 UEN 关联 / 跨规则重复 | 0 / 0 |
| UEN、格式无效 / 权限、字段拒绝 | 0 / 0 |
| 状态/行业变化 | 0 / 0 |
| 部分采集限制触发 | 否，sample_truncated=false，任务 completed |
| 独立人工确认行业 / 生产 / 工厂 | 0 / 0 / 0 |
| ACRA 提供官网 / 电话 / 邮箱 | 0 / 0 / 0（不在请求字段中；企业是否有联系方式未知） |
| 本次正式销售资格 | 0 |
| 费用估算 | US$0，未调用任何商业数据服务 |

completed 只表示本次指定 Primary 23951、Local Company 过滤文件完整处理，没有达到本地字节/行上限；不证明 A 分片所有行业或全国企业完整覆盖。Secondary 23951 未查询，非 Local Company 未纳入。

## 2. 两条真实登记记录

| 项目 | 活跃候选 | 非活跃来源观察 |
|---|---|---|
| 名称 | ALLIANCE CONCRETE SINGAPORE PTE. LTD. | ADVANCE READY-MIX PTE. LTD. |
| UEN | 200516266D | 200606268K |
| 企业类型 | Local Company | Local Company |
| 注册状态 | Live Company | Struck Off |
| Primary SSIC | 23951 | 23951 |
| Secondary SSIC | 41009 | NULL |
| 系统处理 | 暂存、人工复核 | 非活跃，不新增候选 |
| 独立业务/生产/工厂确认 | unknown | 未确认，不凭名称判断 |
| 销售准入 | pending | 无 |

活跃候选 ID：`1f055371-43bb-451a-8aa5-21e761a47c55`。名称、UEN 和状态属于本次官方公司登记观察；**没有抓取企业官网、联系企业或人工确认其实际经营**。

23951 的定义包含 ready-mix/dry-mix concrete 与 mortars，见 [SSIC 2025 详细定义](https://www.singstat.gov.sg/files/202b4d92-0994-4dc6-9d05-8dc39c2fe156.pdf)。登记命中和企业名称不能确认工厂设备、产量、采购需求或当前生产活动。41009 只保留原始属性，不作为其他制造代码命中。

## 3. 元数据到 CSV 的实际映射

独立解析 A 元数据，未复用 C 的 c_* 标识；9 列全部通过 CSV 表头验证：

| 内部字段 | A 元数据标识 | metaMapping.name / CSV 表头 |
|---|---|---|
| uen | c_9mq44gt9ckibwdmuh6nkr7n7i | uen |
| company_name | c_33lztesmwyy6ej9h4ctcmooag | entity_name |
| entity_type | c_c8o80q97jn49qxgy03yjapa7q | entity_type_description |
| registration_status | c_2r9nrqfusku9gw2kru6srfuwu | entity_status_description |
| incorporation_date | c_dn4m5m5c6pdgdh0fmr1jqw5cc | registration_incorporation_date |
| primary_ssic_code | c_ew649a394l0nz78nisfzgx09p | primary_ssic_code |
| primary_ssic_description | c_56g6txjwgrfwak41myigmd9xk | primary_ssic_description |
| secondary_ssic_code | c_83f1dfl6btmr96xuxbi3wsv3u | secondary_ssic_code |
| secondary_ssic_description | c_ac4hrhqidp97agtts92e5m8f9 | secondary_ssic_description |

7 个字段的已识别 metadata dataType 为 text；UEN 与注册日期类型在当前安全记录中为 NULL，表示未识别或未提供，不能据此认定字段为空或类型已确认。真实 CSV 中 UEN、日期及 SSIC 按现有模型和校验器验证。下载前后的结构快照一致。

本次保存必要 9 列映射，没有保存全部原始元数据，也不假定 A 的全部字段数与 C 相同。

## 4. 来源、版本、授权和隐私

| 属性 | 记录 |
|---|---|
| Provider / 国家 | sg_acra / SG |
| Dataset ID | d_8575e84912df3c28995b8e6e0e05205a |
| 官方数据页面 | [ACRA A 分片](https://data.gov.sg/datasets/d_8575e84912df3c28995b8e6e0e05205a/view) |
| Source Version / Last Modified | 2026-09-16T02:00:50+00:00，即 UTC+8 10:00:50 |
| 查询及观察时间 | 2026-10-13，真实执行 UTC 12:57:17–12:58:19；逐记录观察日期在 DTO 中保存 |
| 规则 / SSIC 版本 | acra-batch-2026-10-13-v1 / 2025 |
| 许可 | [Singapore Open Data Licence](https://data.gov.sg/open-data-licence)，现有 RightsGrant 限制的非个人公司登记用途 |

元数据没有在保存证据中直接声明 SSIC 版本，2025 为显式规则配置，不伪称由服务器验证。两次元数据复核 source_version、9 列映射及已识别类型未变化。

请求只含 9 个必要登记字段；没有注册地址、个人姓名、负责人、曾用名或审计机构信息。取得的是有投影的过滤文件，没有下载完整 A 分片。解析器先验证表头与法人/行业过滤，再交给 DTO、RightsGrant 和暂存服务。

公司名进入原 ACRA EnterpriseDTO 的字段事实；其余登记属性保持登记层观察，不提升为已核实生产/联系信息。非活跃记录的必要非个人观察留在任务库，不进入活跃候选或正式销售库。临时文件 URL、请求头、密钥及原始 CSV 没有持久化。

## 5. 去重与历史共存

| 检查 | 真实结果 / 范围 |
|---|---|
| A 新样本内部 UEN 重复 | 0，2 个不同 UEN |
| 与现有 2 个 C 暂存候选 UEN 重合 | 0 |
| 同批真实资料本地重放 | 2 个来源关联判重，其中 1 个活跃候选、1 个非活跃观察 |
| 重放新增候选 / 复核 | 0 / 0 |
| 重放前后正式表行指纹 | 全部一致 |
| 跨分片同 UEN 合并 | 本次没有真实重复个案，只有离线合成测试 |
| 同 UEN 多目标 SSIC 关联 | 本次未执行多目标行业，只有离线合成测试 |
| 旧 C 数据 | 两条原始 DTO、评估、人工状态、观察及历史授权均保留 |

本次 A 两条非个人观察产生 2 个行业关联、2 个最新状态及首次观察 journal；只有活跃一条产生正式库 ACRAObservation 和人工复核。不把同源重复 2 解释为新发现 2 个候选。

当前 ACRA 暂存主体 **3**（C 2 + A 1），均仍待独立核实。两次成功文件历史累计 8 行（C 6 + A 2）不是全国覆盖数量；旧 C 非活跃记录的完整 UEN 集合未在本报告重建，不计算其与本次文件的整体唯一 UEN 总量。

## 6. 数据库完整性与新增来源

正式企业 5、OSM 27、Google ID 38、字段证据 33 未变化。复核 41→42、ACRA 暂存 2→3、正式库 ACRA 来源观察 2→3，均来自上述唯一 A 活跃候选。未新增人工确认、正式企业或销售记录。

三库完整性检查为 ok，外键错误 0，迁移版本 unchanged；旧行指纹、OSM 文件及旧配置/授权/阶段报告摘要一致。任务库本次新授权 1、HTTP 6，旧账本行保留。新发现 25 个分片仅登记目录、默认停用，没有查询其企业。

## 7. 测试与不能推导的指标

真实执行前相关测试 47 项通过；真实执行后全量 446 项通过。发现同版本计划保存状态问题后，修复后的相关 29 项通过，最终合计覆盖 447 个不同用例；安全缺陷的 RED 复现不计作通过。最新修复未产生新的真实请求。

本次没有可靠人工行业标签，因此 Precision、Recall、有效客户率和生产企业正确率均未测量。1/2 是登记样本活跃比例，不是客户有效率，也不能外推全国。

部分采集、Poll 达上限、真实断点恢复、资源超限、真实状态变化及跨分片重复均未触发；对应机制有离线测试，不能声称全部完成真实故障验收。建议下一阶段先核实新增候选的独立身份和业务资料，再另行授权有限的扩展；本任务已停止，不消耗剩余请求额度。
