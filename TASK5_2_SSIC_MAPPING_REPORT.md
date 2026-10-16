# 任务 5.2｜SSIC 行业映射报告

核查日期：2026-10-12。规则版本：`acra-ssic-2026-10-12-v1`。配置：`config/acra_ssic.yaml`。

## 版本依据与限制

[SingStat 分类主页](https://www.singstat.gov.sg/standard-classifications/national-classifications/singapore-standard-industrial-classification-ssic) 将 SSIC 2025 列为现行分类，同时提供 2020 定义及对应表。ACRA 的[官方更新材料](https://isomer-user-content.by.gov.sg/277/fb21ae42-6cf4-442a-8e03-beaa3418cb35/ACRA%20Webinar%20Supporting%20Your%20Business%20with%20Regulatory%E2%80%AFMeasures%E2%80%AFand%20Digital%E2%80%AFEnhancements%20Slides%E2%80%AF.pdf)说明 2026-05-09 起转换主、次 SSIC；官方 [Bizfile 主页通知](https://www.bizfile.gov.sg/)也列出了该日期（查到的是官方索引通知文本，未执行企业搜索）。

当前已核查分片的页面更新时间为 2026-09-16，因此配置选择 2025。这不是每条企业记录自身提供的版本字段：程序保留配置版本及规则版本，并校验实际描述是否冲突。授权后还需检查实时元数据及行描述；未知版本或缺失描述保留待复核，不升级真实性判断。保存历史数据时应明确使用 2020 映射，不能直接用 2025 解释相同数字代码。

## 映射与业务含义

| SSIC | 2025 含义概要 | 绿磐内部候选类别 | 优先级 | 识别限制 |
|---|---|---|---|---|
| 23951 | 预拌混凝土制造，范围也含干混混凝土和砂浆 | 商品混凝土制造候选 | P1 | 无法证明目前开工、设备或采购需求 |
| 23959 | 混凝土、水泥、石膏制品，排除另列的预制构件 | 混凝土制品制造候选 | P1 | 包括管、块、板及粉状砂浆等多种产品；不能直接确认管桩专业厂 |
| 43904 | 预制构件生产，包含多种材料 | 预制混凝土方向待材料复核 | P1 | 位于施工分类，但定义含生产；也可能是木材或钢材，不能一律视为混凝土厂 |
| 23993 | 非结构预制构件制造 | 非结构预制件待材料复核 | P1 | 需要独立材料及生产设施证据 |
| 23940 | 水泥、石灰、石膏制造 | 水泥方向待材料复核 | P2 | 不能单凭代码确定水泥粉磨工艺或矿物掺合料业务 |
| 46633 | 结构陶土和混凝土制品批发 | 建材供应商 | P3 | 经销身份，不认定制造能力 |
| 46639 | 广泛建材及相关硬件、设备批发 | 建材经销候选 | P3 | 范围包含非核心产品，需业务复核 |

分类解释依据 [2025 详细定义](https://www.singstat.gov.sg/-/media/files/standards_and_classifications/industrial_classification/ssic2025-detailed-definitions.ashx)及 [SingStat 服务业分类说明](https://www.singstat.gov.sg/-/media/files/find_data/industry/notessss.ashx)。PDF 直连在本环境部分返回读取错误，分类内容通过官方索引的定义摘录核对；这不构成企业 API 连通证据。

## 2020 与 2025 的关键差别

2020 的非结构预制件为 **23994**，2025 为 **23993**。2020 的 **23993** 是其他绝缘材料；2025 的 **23994** 是沥青预混料。本规则对这两组易混淆代码有单独回归测试，避免跨版本直接套用。依据 [2020 详细定义](https://www.singstat.gov.sg/-/media/files/standards_and_classifications/industrial_classification/ssic2020a-detailed-definitions.pdf)。

## 可解释规则

- 主行业、次行业分别评估，次行业命中不会因主行业为承包商而丢失。
- 单次服务端请求只筛一个字段、一个五位代码。多个代码不假设 OR；同时覆盖两个行业字段需两个请求。
- 主行业代码及描述一致的证据权重 0.75，次行业一致 0.60，描述缺失 0.40。这是声明行业匹配置信度，不是企业真实性、商业价值或有效客户概率。
- 描述与正式定义锚点冲突，标记 `description_conflict`；材料未明确，标记 `material_unconfirmed`；批发标记 `related_supplier`。
- 以上都保留生产、工厂、联系方式、采购需求的独立未知状态。注册代码不能将这些状态自动改成已确认。
- 历史记录保留原名称和规范化名称、主次代码/描述、数据集更新日期、观察日期及规则版本。名称规范化使用 Unicode NFKC 和新加坡常见法人后缀，不靠名称相似自动合并不同 UEN。

## 已知遗漏

管、桩、干混砂浆可出现在较宽类别中，但本阶段不声称精准区分；矿渣粉、复合掺合料及具体粉磨工艺尚无经过独立核实的一对一代码，不能猜测。未纳入映射的代码也可能包含相关企业，当前试点只查 **C 分片的 23951 主、次行业第一页**。其他分片、类别和分页均未覆盖，不能计算全新加坡召回率。

---

## 真实元数据补充（2026-10-12）

此前为离线分类核查；本节追加真实API证据。本轮 C 分片元数据HTTP200，53列，实际更新时刻 `2026-09-16T10:00:37+08:00`。真实字段ID为不透明的 `c_*`，区别于离线协议样本中的可读列名；现有动态映射已正确解析：

| 行业字段 | 实际元数据ID |
|---|---|
| Primary SSIC Code | `c_7t001n9rq4ae7j4jg7a6mr8eq` |
| Primary SSIC Description | `c_ahn670c1he79spam4ldmovx54` |
| Secondary SSIC Code | `c_nbmsl7mvhhluozkg8faylzxg` |
| Secondary SSIC Description | `c_ah4a3pjnq5n589o9em5mmlk8t` |

元数据没有明确声明 SSIC 分类版本，因此 **2025仍是既有官方转换依据下的配置版本，非本次元数据直接确认的行级版本**。Primary 23951搜索返回HTTP409，Secondary未执行；没有取得真实行业描述，无法确认或修订行级映射，也不能判断服务器是否接受元数据ID作为筛选字段。

本次未发现可证实的SSIC定义差异，**规则版本和配置未改变**。分类定义核查仍成立，但真实企业描述一致性及制造身份评估未完成。不能把本次请求失败当成行业0命中，更不能确认实际混凝土生产能力。
