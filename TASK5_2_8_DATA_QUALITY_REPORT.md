# 任务 5.2.8｜真实数据质量报告

日期：2026-10-14。依据本次持久化调用账本、只读数据库和真实结果；没有用模拟企业填补真实数据。

## 1. 结果口径

**B 元数据 HTTP 200，但版本变化导致三任务批次在企业下载前停止。** 本次实际收到企业记录 0 条，原因是未下载企业文件，不是行业查询返回了合法空结果。各任务的企业总体数量、活跃比例、唯一 UEN、描述质量及真实去重效果均为未测量，保持 unknown。

| 执行指标 | B Primary 23951 | A Secondary 23951 | C Primary 23959 | 批次 |
|---|---:|---:|---:|---:|
| HTTP 尝试/预留 | 1/1 | 0/0 | 0/0 | 1/1（上限18） |
| HTTP 响应 | metadata 200 | 未调用 | 未调用 | 1 个成功元数据响应 |
| Poll 次数 | 0 | 0 | 0 | 0（上限6） |
| API 正文字节 | 12,853 | 0 | 0 | 12,853 |
| CSV 文件字节 | 0，未下载 | 0，未下载 | 0，未下载 | 0（上限6MiB） |
| 实际处理行数 | 0，未执行 | 0，未执行 | 0，未执行 | 0（上限60） |
| CSV 真实返回行数 | unknown | unknown | unknown | unknown |
| 新增暂存候选 | 0 | 0 | 0 | 0 |
| 新增人工复核 | 0 | 0 | 0 | 0 |
| 新增行业关联/观察 | 0 | 0 | 0 | 0 |
| 任务状态 | failed：source_version_changed_replan | planned：未执行 | planned：未执行 | 停止，无自动恢复 |
| Waiting / Partial | 否 / 否 | 否 / 否 | 否 / 否 | 未 Initiate，无下载可恢复 |
| 费用估算 | US$0 | US$0（未调用） | US$0（未调用） | US$0 |

以下指标三个任务均未测量：有效 UEN、不同 UEN、活跃/非活跃登记、主/次 SSIC 命中、已有 UEN 关联、跨规则/跨分片重复、多行业关联、描述缺失或词面不一致、字段及权限拒绝数量。没有收到企业行，不能用“0 个拒绝”证明权限校验成功，也不能计算精确率、召回率或地区覆盖率。

## 2. 已取得的真实证据

B 的官方 Dataset ID、名称、CSV 格式和九个非个人列映射通过；字段元数据来自 B 自身，不使用 A/C 的 c_*。

- 旧计划版本：`2026-09-16T02:00:35+00:00`。
- 真实元数据版本：`2026-10-14T09:16:54+00:00`。
- 来源：[B 官方数据集](https://data.gov.sg/datasets/d_3a3807c023c61ddfba947dc069eb53f2/view)。
- 最新类型证据中 UEN 和登记日期类型为 unknown；SSIC 等已识别项为 text。不能以元数据替代真实 CSV 值验证。
- 字段投影、SSIC EQ、Local Company 的服务端执行效果尚未测试；没有发起 initiate/poll。

版本保护和授权边界已在真实情况下触发；这是安全执行证据，不是企业数据质量通过。

## 3. 原有真实候选的当前状态

本次只读复核，下列既有三条候选的旧行哈希、人工状态和来源观察完全保留。没有刷新它们的登记信息。

| UEN | 登记名称 | 既有主/次 SSIC | 现有登记状态 | 人工状态 |
|---|---|---|---|---|
| 197302032R | CHINA YONGSHENG LIMITED | 23951 / 08101 | Live Company | staged；行业/生产/工厂 unknown；销售 pending |
| 200821841W | CONCRETE INDUSTRIES PTE. LTD. | 23951 / unknown | Live Company | staged；行业/生产/工厂 unknown；销售 pending |
| 200516266D | ALLIANCE CONCRETE SINGAPORE PTE. LTD. | 23951 / 41009 | Live Company | staged；行业/生产/工厂 unknown；销售 pending |

| 当前 ACRA 候选指标 | 数量/结论 |
|---|---|
| 累计暂存主体 | 3，来自历史 A/C 查询 |
| 待核实候选 | 3 |
| 已独立确认行业相关 | 0 |
| 已独立确认生产业务/工厂 | 0 / 0 |
| 此次获得合法官网、电话、邮箱 | 0 / 0 / 0，未开展补充 |
| ACRA 正式销售准入 | 0，三个 company_id 均空、sales_approval=pending |
| 本次新增有效客户 | 0；不能从登记代码推定实际生产或采购 |

上述状态和数量仅指 ACRA 候选，不将原有 5 条正式企业一并计为 ACRA 销售客户。旧词面冲突/描述缺失标记没有为提高通过率而被修改。任务 5.2.7 的 21 项独立核实计划保留，尚未取得新独立证据。

## 4. 去重及多行业验收

- 本次没有取得真实 DTO，RAM 重放钩子未运行。真实新增 UEN、跨规则重复及多行业案例均未取得。
- 跨分片同 UEN 本次没有真实个案，不能宣称完成真实验收。
- 离线新增用例验证了同批重复导入不增加候选/复核，主库和任务库行哈希一致；历史多行业、跨分片、预算、partial/waiting 测试继续通过。
- 历史任务 5.2.4/5.2.6 的真实 UEN 重放证据保留，不能代替本次三个新查询的验收。

## 5. 权限、保存及完整性

沿用 [Singapore Open Data Licence 1.0](https://data.gov.sg/open-data-licence) 和现有字段级 RightsGrant：非个人公司登记字段、保留出处及访问时间、人工销售准入独立。许可证不覆盖个人数据权利；本次没有接收注册地址、个人姓名、负责人或无过滤企业文件。

正式企业 5、OSM 27、Google IDs 38、ACRA 候选 3、复核 42、字段证据 33 全部保持。主库旧行、OSM 文件、旧授权/观察/人工动作和预算文件哈希均一致，三库 integrity_check=ok、外键错误 0。只新增指定任务/授权/元数据调用及 B 的版本化结构证据。

最终 **468 项离线测试通过**。本次没有生产业务确认、联系方式核实或销售资格批准；企业数据获取、字段值质量、合规暂存和新查询去重的业务验收均未通过，等待版本重规划及新的明确执行授权。

证据：[真实结果](<D:/Thoma/Codex files/verdantrock-tech-app/data/diagnostics/task5_2_8_result.json>)、[旧候选状态快照](<D:/Thoma/Codex files/verdantrock-tech-app/data/diagnostics/task5_2_8_existing_quality.json>)、[三库完整性](<D:/Thoma/Codex files/verdantrock-tech-app/data/diagnostics/task5_2_8_integrity.json>)。
