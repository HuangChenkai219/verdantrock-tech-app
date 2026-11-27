# OSS-01.5.2.15｜ACRA C 官方来源登记

访问日期为 2026-11-27（北京时间）。本次查阅官网公开页面和静态开发文档。核对字段时只引用字段定义及项目已保存的历史 Schema 证明，未调用示例 URL、真实数据端点或文件链接。网站标注与下面的 API 说明分别适用。

| 证据 | 官方文档 | 版本或页面日期 | 条款及适用范围 |
| --- | --- | --- | --- |
| S1 | Singapore Open Data Licence | About the Licence 明示 1.0 | Acceptance and grant、What you can do、Limitations、Attribution、Termination。对许可覆盖的数据允许全球、永久、免版税、非独占的商业及非商业使用，涵盖复制、传输、改编和衍生分析。个人数据、机构无权许可的第三方权利、专利、商标及设计权属于例外。产品须醒目署名并链接最新许可，不得暗示官方背书。违约时机构可终止许可，持续使用须关注许可版本更新。 [官方许可](https://developers.data.gov.sg/open-data-licence) |
| S2 | Privacy policy and terms of use / API terms of service | 页面未列独立条款版本号 | Terms of use §2 和 API Terms 的 What you can do、Limitations、Additional conditions、Suspension。数据集用途适用 S1。API 商业调用获准，另受个别端点及访问条件、适用凭据、保密、安全、身份要求和停权约束。API 返回或无意暴露个人数据，并不会授予其权利。隐私声明中网站为公共服务所设的自身留存规则，无权作为下载方留存期限。 [官方条款](https://developers.data.gov.sg/privacy-and-terms) |
| S3 | ACRA's Open Data Initiative | 正文更新 2026-01-29 | Basic entity information 列登记名、UEN、登记或成立日期、状态与类型。SSIC 列主、次商业活动。官方说明公开机器可读数据与 API 可供研究和商业解决方案。与 S4 交叉引用，未找到九字段逐值隐私保证、单独留存天数或覆盖所有地域法律的声明。 [ACRA 官方说明](https://www.acra.gov.sg/resources/open-data-initiative/) |
| S4 | ACRA Information on Corporate Entities ('C') | C 分片页面显示数据更新 2026-11-16 | Dataset ID `d_c0650f23e94c42e7a20921f4c5b75c24`。Licence 区指向 S1，页面展示 53 列。字段精确投影另与历史 Schema 回执交叉验证。未发现独立 B2B/字段期限附款。不能据此推定每条值、外部经营地点或后续用途均已确认。 [官方分片页](https://data.gov.sg/datasets/d_c0650f23e94c42e7a20921f4c5b75c24/view) · [历史 Schema](../../oss/evidence/oss_01_5_029/schema-verification.json) |
| S5 | API Rate Limits | 公开指南未列独立版本 | 按每 10 秒重置。无 Key／Dev／Prod：v2 Realtime 6／12／30，Datastore Search 4／8／20，Dataset Downloads 2／4／10。未单列 Dataset Metadata 或签名文件 GET。 [限流指南](https://guide.data.gov.sg/developer-guide/api-overview/api-rate-limits) |
| S6 | Download dataset | Public Download API 1.0.0 | 可用列及行筛选。Initiate 后 Poll 返回交付链接。页面配额提示为每分钟 5 次，超额可能 429，建议通过 Key 获取更高限流。与 S5 的叠加、计数键、签名文件边界及各档每分钟实际值未明确。 [下载指南](https://guide.data.gov.sg/developer-guide/dataset-apis/download-dataset) |
| S7 | How to request an API key | 公开指南未列独立版本 | Dashboard 申请 Developer 或 Production。Developer 面向测试或 staging，Production 面向运行用途和较高档限流。对内部持续使用的具体资格、账户级实际限制和审批条件，须另核实。 [Key 指南](https://guide.data.gov.sg/developer-guide/api-overview/how-to-request-an-api-key) |
| S8 | Get dataset metadata | Public API 1.0.11，路径 v2 | 公布元数据接口和字段 Schema。文档未明确端点分桶或专属配额。公开的 `lastUpdatedAt` 提供源状态观测，独立 Dataset Version 契约仍未确认。 [元数据指南](https://guide.data.gov.sg/developer-guide/dataset-apis/get-dataset-metadata) |
| S9 | Search and filter within dataset | Data.gov.sg APIs 1.0.0 | Datastore Search 支持行分页与字段投影，`limit` 默认 100，未从这份规范确认服务端最大值。与 Filtered Download 是不同接口，当前 C 分片执行授权草案排除该路径。 [Datastore Search 指南](https://guide.data.gov.sg/developer-guide/dataset-apis/search-and-filter-within-dataset) |
| S10 | PDPC Advisory Guidelines on Key Concepts in the PDPA | PDF 标示修订 2022-05-16 | §5 识别和商业联系资料、§18 Retention Limitation、§19 Transfer Limitation。自然人可识别性需考虑与其他可获取信息的组合；该指引不改变 S1 自身排除条款。对意外个人内容及部署地域须独立评估。 [PDPC 指引](https://www.pdpc.gov.sg/-/media/Files/PDPC/PDF-Files/Advisory-Guidelines/AG-on-Key-Concepts/Advisory-Guidelines-on-Key-Concepts-in-the-PDPA-17-May-2022.pdf) |

原文定位。S1 的授予条款使用 “worldwide, perpetual, royalty-free, non-exclusive licence”。限制部分明确列出 “any personal data in the dataset”。S2 说明 “Use of the datasets is governed by the Singapore Open Data Licence”。S6 提示 “5 requests per minute”。原文只作条款定位，适用条件以链接现行正文为准。

实施署名建议在内部列表、详情和使用数据的内部报告中醒目展示数据集英文名、ACRA、实际数据取得日期、数据集链接及最新许可链接，同时标明登记观察和源更新时间。未取得新数据前不填写实际访问时间。任何未来获准导出，署名和许可限制须随文件及交付界面保留。本草案不启用导出。
