# M1.3.2｜本地许可证据审核

审核时间：2026-10-17T16:42:58.166307+08:00（新加坡时间）。仅使用本地已保存证据，本轮外部HTTP=0；不运行Prepare/Execute，不修改正式库、旧授权或Scope。

**最终结论：WAIT。** Discovery审计通过，但单资产新加坡覆盖证据及精确资产许可审核尚不足，不生成或签发TechnicalAdmission，不自动推进。

## 证据来源及界限

本地真实licence_0.txt对应[官方Places指南](https://docs.overturemaps.org/guides/places/)，licence_1.txt对应[官方署名页](https://docs.overturemaps.org/attribution/)，licence_2.txt对应[CDLA文本](https://cdla.dev/permissive-2-0/)。三份原文SHA256已与五次调用检查点核对，见[Discovery报告](M1_3_2_DISCOVERY_REVIEW.md)。这些链接仅作来源标识，本轮没有访问。

可复查摘录：[document_sections.json](../../../data/diagnostics/m1_3_2_discovery_review/document_sections.json)，extracted_line是本次从本地HTML移除script/style后的文本行号，不是服务器原始行号。

## 已确认

1. Places指南的2026年9月说明与下载路径均指向本次release。指南及Attribution共同确认**按来源混合许可**：Meta、Microsoft、PinMeTo、Krick、RenderSEO、DAC、BrightQuery为CDLA-Permissive-2.0；Foursquare为Apache-2.0；AllThePlaces为CC0-1.0。不能把16个文件都标成纯CDLA。
2. Attribution的Foursquare项保留2024版权声明、Overture schema转换说明、2026-03-18修改日期及NOTICE.txt引用。页面列出这些条件，但本次没有取得NOTICE全文或Apache全文。
3. CDLA本地正文1.1允许遵约使用、修改和分享；2.1要求分享Data时附协议正文；3.1对定义中的Results不加使用/修改/分享约束；4节无担保、责任限制。不能据此把包含原始字段的企业库或CSV一概称为Results，绕开Data分享条件。
4. 指南称Places不含OSM数据；其他主题的ODbL不能仅因同处Attribution页就施加给全部Places。指南也提醒将CDLA数据与OSM合成衍生库可能引入ODbL；未来OSM混合需另审，当前不执行。
5. 官方指南提供公开S3读取及bbox提取方法，未在已保存文字中发现明确禁止本次有限技术检查的规定。这是一般技术访问与许可证据，**不是未定位单文件的所有权利已通过**。

## 适用范围与Pending

| 用途 | 本轮结论 |
|---|---|
| CDLA所覆盖数据的内部处理 | 一般许可依据已确认；真实资产/字段归属仍须对照 |
| 当前未锁定资产的技术Footer读取 | Pending：资产尚未选定、混合许可适用情况未形成完整审核依据 |
| 有限原始Footer接收风险 | 原用户批准及持久化flag=true已确认；不代替数据许可证 |
| 永久存储、关联ACRA、API或地图展示、Review导出 | 本次不自动批准；独立业务RightsGrant及逐字段/逐来源判断继续保留 |
| Apache/CC0完整条件及Foursquare NOTICE | 已保存官方页面确认相应许可标识；其引用的完整文本/NOTICE不在本次已下载三份文档中，细项Pending |
| 精确资产的来源构成及逐记录sources | 尚无业务行、未读footer，unknown，不虚构来源分布 |
| 对外署名、许可及通知包装 | 须随实际来源落实；至少保留Overture、release、原来源、许可链接/正文及适用通知，不用一个通用署名替代全部条件 |

TechnicalAdmission的license_url当前仅接受CDLA固定URL。该字段本身不足以记录或证明一个混合资产的全部许可审查；若后续资产可能含Apache/CC0，需在evidence_reference对应的实际完整审核材料中处理这些来源，不能因为模型接受CDLA URL就默认权利合格。本轮不改模型、不扩张允许许可、不生成permitted准入。

## 后续最小处理

先取得可定位到**同release、同对象URL/ETag**的空间与来源证据。若本地已有可信完整许可/NOTICE副本，可在不联网条件下审核；若没有，再另行提出明确页面及有限请求计划。Discovery五次分项已经用完，不能把剩余19次当作任意新文档URL的权限；本轮不访问引用链接。

只因缺少证据不能推断存在禁止：当前为WAIT/Pending，未发现需要直接宣判整个Overture来源BLOCK的证据。业务RightsGrant待审本身不应倒置为技术阶段必须先获业务准入；但单资产的技术许可仍需有事实依据。


---

# 2026-10-17追加｜真实SupplementalDiscovery许可材料审查

本节为本轮新增审查，前面的历史报告原始字节全部保留，不改写当时“尚未取得Apache正文/NOTICE”的事实。追加前原文SHA256：`1f2c79892cbbad2d228bc27577de3c92b0f7ccb881948af9a231842659724a05`。

本轮外部HTTP=0，读取已完成的真实调查原件，不修改数据库/授权/原件，不签发TechnicalAdmission或Business RightsGrant。以下是技术用途证据审核，不是自动生效的公司许可批准。

## A. 新取得资料及适用链

| 原始资料 | 本轮核验 | 意义与边界 |
|---|---|---|
| `apache.raw.txt` | 11358 bytes；SHA256 `cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30`；HTTP200/usage23 | Apache License 2.0正文，含第1–9节及附录；一般条款，不单独证明某资产适用 |
| `notice.raw.txt` | 91202 bytes；SHA256 `c5b92cfb81b0df1c7c3412bdd125ac4e957118658c5a5088e384dae89b17199d`；HTTP200/usage24 | 实际是官方Foursquare网页HTML，不是裸text/plain文件；网页中确有完整可见OS Places NOTICE主体，未执行脚本或加载资源 |
| 原 `licence_1.txt` | SHA256 `08b00a28152dcc23eaebe421ab1b53815f81e1c5e6b7418bcc4246bd5ee6a82e` | Overture署名页Places段明确指向这两个实际URL，建立“Overture所用来源→对应条款”的引用关系 |
| 原 `licence_0.txt` | SHA256 `da7078edb667520e6ddc4536caa49fd33904cca8b5a7da1b330c816e07df3eea` | 说明Places按来源使用CDLA、Apache及CC0；不是纯CDLA，也不应套用其他主题ODbL |
| 原 `licence_2.txt` | SHA256 `db4c25f9412aeff411b84fc5b6cbcf3a335514a98cc893abddec6f2213e37b82` | 已有CDLA正文；其Data/Results及分享条件仍按历史审查保留 |

精确来源：[Apache正文](https://www.apache.org/licenses/LICENSE-2.0)、[Foursquare NOTICE页面](https://opensource.foursquare.com/places-notice-txt/)、[Overture署名页](https://docs.overturemaps.org/attribution/)。这些链接仅作本地原件来源引用，本轮没有访问。

Foursquare网页标题为“Foursquare OS Places Notice”；去除script/style/noscript、保留可见段落后共68条非空文本行，NOTICE主体为第15–25行。全文保留在原始HTML；本轮只在内存解析，未把导航、cookie/其他产品入口误当成数据集许可，也没有把网页整体默认标成Apache授权作品。

## B. Apache-2.0的一般许可要求

以下行号按11358字节本地正文直接splitlines计，包含空行：

- **第2节，67–72行**：在许可条件下授予复制、衍生、公开展示、分发等权利，全球、免许可费等属性。未见限于非商业用途的条件，因此对确由权利人以Apache授权的数据，内部技术处理和商业用途有一般许可依据；这不是所有Overture数据、商标、个人资料或其他产品合同的总许可。
- **第3节，74–88行**：专利许可有适用范围及专利诉讼终止条件，不能夸大成对所有第三方权利的保证。
- **第4节，90–129行**：分发原作品或衍生作品时，向接收者提供许可证副本；修改文件需显著标注；保留适用的版权/专利/商标/归属声明；作品附NOTICE时，按规定在随附NOTICE、源码/文档或适当显示位置保留可读归属通知。
- **第4(d)节，107–122行**：NOTICE内容作为信息，不修改许可证本身。不能把NOTICE误解为可任意追加与Apache冲突的权限限制，也不能因其“仅信息”就删除要求保留的归属通知。
- **第6节，139–142行**：不授予一般商标使用权，保留合理来源描述及NOTICE相关例外。
- **第7–9节，144–175行**：无担保及责任边界；不能据此认定地点准确、企业真实生产或已获销售资格。

纯内部、有限内存检查与对外再分发不是同一事实场景。Apache第4节的分发条件不能直接误写为每次内存读取都必须公开发布软件或展示品牌徽章。工程上仍应保留来源、许可和NOTICE，便于未来实际分发/API/地图展示按用途落实义务。

## C. Foursquare NOTICE的实际内容

NOTICE主体确认：

1. 版权声明为 **2026 Foursquare Labs, Inc.**；对象为 **Foursquare OS Places Data**，适用Apache License Version 2.0。不是Foursquare所有商业API/产品的统一条款。
2. 主体说明使用、修改或分发须遵守许可证，并列明向接收者提供许可副本、适用时标明修改、保留Foursquare归属及NOTICE完整内容。
3. 对flat file形式，建议随数据附NOTICE及适用修改说明；对API形式，建议在开发者文档显著提供NOTICE内容。原文在这部分使用recommend语气，不能把所有建议夸大成独立强制的新合同。
4. 数据按AS IS提供、无担保，具体权限与限制仍以许可证为准；没有在本地可见NOTICE主体发现单独收费、禁止商业内部技术处理或要求独占的条款。

“未发现”限于本次取得正文，不是所有第三方权利、隐私、来源协议或法域义务均已排除。页面保留的All rights reserved与同段明确Apache授权不能单独解释为禁止一切使用。

**版本差异必须保留**：旧Overture署名原文是“Copyright 2024”、转换为Overture schema、Changed 2026-03-18；新Foursquare页面是Copyright 2026。两者不能互相覆盖或擅自统一年份。旧页确实链接当前NOTICE网址，但仅有当前网页不能证明它与2026-09-23.1资产随附的历史NOTICE逐字相同。差异本身也不等于已经发现冲突/禁令；应由实际限定技术用途审查确认版本适用依据，并保留两份原文。

## D. 混合来源和未来用途

| 场景 | 本轮可支持的结论 | 仍不能自动推出 |
|---|---|---|
| 有限技术元数据检查 | CDLA正文、Apache正文、Foursquare NOTICE及Overture来源引用已齐，可支持有边界的人工技术用途审查 | 当前未定位文件已经许可通过；所有第三方信息均无限制 |
| AllThePlaces/CC0 | 官方本地署名页明确标为CC0-1.0 | 本轮已取得/审查完整CC0法律文本或逐资产来源构成 |
| 内部保存与ACRA关联 | 对获准来源存在一般使用依据；需继续保留字段来源和关系不确定性 | 名称相似可确认法人、把注册地址认作工厂，或一次批准永久CRM用途 |
| Review/API/地图显示/再分发 | 需按实际来源携带许可、NOTICE、适用修改说明和字段投影 | 一个通用CDLA声明覆盖Apache/CC0或覆盖其他地图来源的限制 |
| 其他来源/产品 | 本地Places文档明确无OSM数据；未来加入OSM/Google需各自审查 | ODbL自动施于全部Places，或Apache自动放宽Google存储/展示限制 |

不要为了技术阶段，倒置要求先获得所有未来CRM/营销/地图公开展示权利；也不能把用户批准接收有限敏感footer视为已取得这些业务权利。

## E. TechnicalAdmission最小剩余材料

1. **首要仍是资产身份和空间证据**：同release、精确URL、Size/ETag或可信对象版本绑定，以及支持SG bbox的文件级定位依据。当前尚未选资产，不能签发准入。
2. 实际审核人对限定技术用途给出可追溯结论，引用现有CDLA、Apache、NOTICE和Overture归属材料，解释混合来源适用与上述NOTICE年份差异。无需为此先读取业务企业行或编造来源比例。
3. CC0完整细节目前仍未独立核实；是否确需额外材料应按限定技术风险判断，不能既默认permitted，也把全部未来业务许可条件无限提前。确需补充时再提出精确材料及独立审批，不自动请求更多许可网页。
4. 现有TechnicalAdmission固定CDLA的license_url不能独自证明混合资产合格；可否由其evidence_reference引用完整混合许可审核充分表达，须根据实际材料人工决定。本轮不改模型、不扩展白名单、不伪造reviewer/approved_at/footer hash。

**结论：一般技术许可材料已明显补齐，尚未发现本地正文中的明确全面禁止；正式TechnicalAdmission仍为WAIT，Business RightsGrant仍关闭。** 当前建议新增的最小请求只针对已确认的release子目录，数量为1；没有自动追加许可抓取或原始Parquet读取。详见 [定位决策](M1_3_2_GEO_ASSET_LOCATION_DECISION.md)。
