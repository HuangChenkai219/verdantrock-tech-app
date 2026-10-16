# 任务 5.2.5 数据质量报告

日期：2026-10-13。以下真实企业来自任务 5.2.4；本阶段没有新的企业数据 API、下载或人工确认。

## 1. 真实数据与本阶段统计边界

| 指标 | 任务 5.2.4 历史实测 | 任务 5.2.5 本阶段 |
|---|---:|---:|
| 真实 HTTP 请求 | 6 | 0 |
| 下载 CSV 字节 | 1,066 | 0 |
| CSV 登记记录 / 合法 UEN | 6 / 6 | 未采集 |
| Primary 23951、Local Company | 6 | 未采集 |
| 非活跃登记 / 活跃候选 | 4 / 2 | 未采集 |
| 新暂存 / 新复核事项 | 2 / 2 | 0 / 0 |
| 独立证据确认行业 / 实际生产 | 0 / 0 | 0 / 0 |
| ACRA 提供官网 / 电话 / 邮箱 | 0 / 0 / 0 | 未采集 |
| 已具正式销售资格 | 0 | 0 |

现存暂存主体 2 个；来源观察 2 条；未执行全国查询。未采集不能解释为该地区企业数量为 0。联系人缺失表示未知，不表示没有联系方式。

## 2. 候选一复核摘要

| 项目 | 已观察内容 |
|---|---|
| Candidate ID | `4c89b4b6-1a96-4a7d-b1da-44a7fdb07599` |
| UEN | `197302032R` |
| 名称 | CHINA YONGSHENG LIMITED |
| 法人 / 状态 | Local Company / Live Company |
| Primary / Secondary SSIC | 23951 / 08101 |
| Primary 来源描述 | PRODUCTION AND SUPPLY OF CONCRETE AND RELATED PRODUCTS |
| 旧评估 | description_conflict，未形成旧规则匹配 |
| 人工行业 / 生产 / 工厂 | unknown / unknown / unknown |
| 销售 | pending |

旧规则要求 `ready mix` 与 `concrete` 等锚点全部命中。这段来源文字只有较泛化的 concrete 业务描述，没有 ready mix，因而触发词面冲突。**可以确认规则不匹配原因，不能据此确认登记代码错误或该企业不是生产商。**

正式 SSIC 定义与登记记录的描述文字不是同一种证据。当前证据不能认定该文本一定是完整官方定义，也不能断言其提交者身份。本阶段将其解释为来源登记业务文本，保留“具体业务程度待核实”。新版只读摘要认可 23951 的登记候选意义，仍不确认实际经营、工厂或设备。

建议：优先核实这个 UEN 的当前法人身份及独立官方业务资料；说明是否实际生产 ready-mix/dry-mix concrete/mortar、当前设施及企业名称关系。公司名称不能单独证明实际业务。

## 3. 候选二复核摘要

| 项目 | 已观察内容 |
|---|---|
| Candidate ID | `3cbe65b4-d686-48e1-a110-364bb5cf2fd7` |
| UEN | `200821841W` |
| 名称 | CONCRETE INDUSTRIES PTE. LTD. |
| 法人 / 状态 | Local Company / Live Company |
| Primary / Secondary SSIC | 23951 / NULL |
| Primary 描述 | NULL |
| 旧评估 | description_missing，置信权重 0.40 |
| 人工行业 / 生产 / 工厂 | unknown / unknown / unknown |
| 销售 | pending |

description_missing 由源字段空值直接产生；未补造描述。登记代码提供初步行业信号，企业名称提供有限词面线索；二者不能证明实际工厂或采购需求。

新版主代码规则权重为 0.55，但现有记录的 0.40 和旧评估未被改写；0.55 是新批量规则的配置权重，不是新增实证或通过率。建议通过独立企业官方资料或业务人员核实 UEN、实际产品和生产角色；不依据名称自动确认。

## 4. SSIC 2025 行业映射与边界

代码及定义核对依据为 [SingStat SSIC 页面](https://www.singstat.gov.sg/standard-classifications/national-classifications/singapore-standard-industrial-classification-ssic)、[2025 完整结构](https://www.singstat.gov.sg/files/603e56e4-d7b3-416e-91fa-24ec2e6ab54f.pdf)及[2025 详细定义](https://www.singstat.gov.sg/files/202b4d92-0994-4dc6-9d05-8dc39c2fe156.pdf)。

| 代码 | 本项目候选用途 | 定义与识别局限 |
|---|---|---|
| 23951 | P1 预拌相关制造登记候选 | 定义包括 ready-mix、dry-mix concrete 与 mortars；不能只解释为商品混凝土工厂 |
| 23959 | P1 混凝土/水泥制品候选 | 含混凝土管及粉状砂浆等，排除 precast components；不能直接识别管桩专门厂家 |
| 23993 | P1 非结构预制构件候选 | 对应 2025 非结构预制；材料/工厂仍需验证 |
| 43904 | P1 预制生产相关候选 | 生产混凝土、木材、钢材预制构件；虽在 construction 类下，明确包含 production，不能按整个建设大类一律排除，也不能全部当混凝土厂 |
| 23940 | P2 水泥、石灰、石膏候选 | 包括相关水泥制造；不能确认水泥粉磨工艺或独立矿渣粉设备 |
| 23999 | P3 其他非金属矿物制品候选 | 宽泛兜底类；不是已验证的专门 GGBFS/复合掺合料代码 |
| 46633 | P3 结构黏土/混凝土制品批发 | 经销角色，不是制造确认 |
| 46639 | P3 建材等广义批发 | 包含非目标五金等，需要排除与复核 |

没有确认独立适用的“矿物掺合料工厂/矿渣粉粉磨”专属代码，不添加猜测代码。41001 建筑施工和普通零售不进入当前制造任务选择。

2020 的非结构预制代码 23994 与 2025 的 23993 分开管理；2025 的 23994 不按预制类处理。计划显式记录 SSIC version，不依靠字符串代码跨版本类推。

## 5. 新质量统计口径

每个任务持久化 HTTP 实测数/状态/字节/耗时、文件字节数、处理 CSV 行数、是否截断、合法及唯一 UEN、主次代码命中、活跃/非活跃/未知状态、同范围/跨规则重复、新增/更新/再观察/状态及行业变化、复核事项和人工确认。

- CSV 处理行数是资源上限内的样本行，不是完整文件企业数；超过处理上限标 partial，未处理范围保持未知。
- 登记命中及重复次数按处理记录计算；唯一 UEN、独立人工确认及销售资格另按实体去重。
- 公司主体按 UEN 去重；多分片、多 SSIC、多主次角色保留关联和来源观察。
- 销售资格复用任务 4 实际导出准入条件，不根据 SSIC 命中直接赋值。needs_recheck 的历史确认不当作当前有效确认。
- 联系方式统计明确限于登记来源；本次 9 字段不提供联系方式。独立补充继续留在任务 4 证据模块，不能用 NULL 判定没有联系方式。
- 本阶段新增数据质量链路通过合成样本验证，跨分片真实重复率、全国企业数、Precision/Recall 均未测量。

## 6. PowerShell 复核步骤

在项目根目录运行。下列查看命令只读，不联网：

```powershell
$py = ".\.venv\Scripts\python.exe"
$first = "4c89b4b6-1a96-4a7d-b1da-44a7fdb07599"
$second = "3cbe65b4-d686-48e1-a110-364bb5cf2fd7"
& $py -m verdantrock_leads.cli acra batch review-summary --id $first
& $py -m verdantrock_leads.cli acra candidate-detail --id $first
& $py -m verdantrock_leads.cli acra batch review-summary --id $second
& $py -m verdantrock_leads.cli acra candidate-detail --id $second
```

取得并检查独立证据之后，才能运行以下操作模板。请替换真实操作人、原因与独立证据链接；本阶段没有执行这些写入命令：

```powershell
& $py -m verdantrock_leads.cli acra review --id $first --dimension industry --value confirmed --actor "操作人" --reason "已核查的独立行业证据摘要" --evidence-url "https://实际独立来源链接"
& $py -m verdantrock_leads.cli acra review --id $first --dimension production --value confirmed --actor "操作人" --reason "已核查的当前实际生产证据摘要" --evidence-url "https://实际独立来源链接"
```

只有一个维度的证据，就只处理该维度。尚不能判断时使用 `--value unknown`；有可靠反证时使用 `rejected`。`factory`、生产、行业、公司真实存在及销售准入为不同判断。复核不执行自动官网抓取。

CLI 返回 action_id 后，最近一次误操作可用以下命令追加撤销事件（非删除历史）；有后续冲突会拒绝撤销：

```powershell
& $py -m verdantrock_leads.cli acra undo-review --id "刚才返回的action_id" --actor "操作人" --reason "纠正原因"
```

不建议在现有证据下执行 `acra promote` 或批准 sales。实际生产与法人存在未确认，当前正式销售资格为 0。

## 7. 权限、完整性及验证

保留 [Singapore Open Data Licence](https://data.gov.sg/open-data-licence)、Dataset ID、发布日期、观察日期、字段事实及 RightsGrant。投影严格为 9 列；注册地址、人员资料与不必要字段被阻断。不把 Google 内容用于本阶段企业核实。

两条真实候选、41 条复核、33 条字段证据和全部历史人工/授权记录保持逐行一致；正式企业 5、OSM 27、Google ID 38 保持完整。

实际全量回归 442 项通过（包括原有 418 项）；最后质量统计改动后相关 25 项通过，包括独立人工维度统计的新用例。合计覆盖 443 个不同测试，失败为 0；详细 XML 与测试摘要见验收报告。测试中的人工状态和企业行均为隔离的合成 fixtures，不是实际人工标签。两个真实候选的任何新业务结论仍为未核实。
