# OSS-01.2-R3 证据缺口矩阵（R3-00冻结）

日期：2026-11-16（Asia/Shanghai）。工作区：`D:\Thoma\Codex files\verdantrock-tech-app`。分支/HEAD：`main / 936696d5d44dfacbc26415bf59d56bc88dce1fad`。本轮仅R3-00本地基线与缺口冻结，不执行R3-01～04。

**矩阵完成不代表缺口已解决。下列BLOCKED是技术证据状态；后续渠道尚未在本轮访问。** R3-00只核对R2现存证据，没有开展R3-01的提交追溯、R3-02的新增原生分析或R3-03的许可裁定。

| ID | 缺口范围 | 已掌握证据 | 缺失证据 | 后续可获取渠道/阶段 | 验证与关闭条件 | 当前状态 | R2证据文件 |
|---|---|---|---|---|---|---|---|
| P-01 | Wheel身份与源码映射 | R2官方PyPI元数据、固定Wheel SHA、CppBuildInfo、正式注释标签解引用均已保存 | 官方Wheel实际源码与构建工作流/产物的可验证绑定；仅哈希匹配不够 | R3-01：现有来源清单→Apache/PyPI证明→官方CI/Attestation渠道；本轮不联网核实是否提供 | 证据须绑定同一文件SHA及具体源码、构建身份；缺少则BLOCKED | BLOCKED | fixed-selection.json; fixed-runtime-build-info.json; release-tag-dereferenced.json |
| P-02 | 两个源码提交关系 | Wheel git_id=9e5d6978e9acf372cc989aaaf94e863fe8582c90，正式标签提交dff77c5d4dced6be5209a6299b7cebe6131125e3；R2比较查询404 | 两个提交的可验证继承/变更关系，不能以rc1字样判恶意或以正式包名判已证明 | R3-01：官方Git对象、发布过程及CI记录；404仅作历史观察，不推断对象不存在 | 证实关系和影响并解释差异；无法取得保持BLOCKED | BLOCKED | source-binding-gap.json; arrow-tag.json; release-tag-dereferenced.json |
| P-03 | 实际构建与证明 | 已有Windows构建模板、release包标识和MSVC版本；模板引用外部容器/缓存 | 此Wheel专属构建运行ID、镜像digest、依赖解算/构建日志、签名或可信Attestation | R3-01：官方构建发布日志、GitHub Artifact Attestation/SLSA等候选渠道；可获取性NOT RUN | 独立验证主体/签名/文件digest/源码digest；模板不是实际构建证明 | BLOCKED | wheel-build-current.yml; fixed-runtime-build-info.json |
| P-04 | 可审计重建条件 | 只有上游默认第三方版本和部分编译器信息；没有R2重建记录 | 固定完整工具链与依赖、可重建条件和二进制差异证据 | R3-01：先评估隔离重建路线；R3-00不装工具、不下载源码、不构建 | 重建路线可解释；自建成功不能倒推官方Wheel来源已证实；未构建NOT RUN | BLOCKED | thirdparty-versions-current.txt; source-declared-components.json |
| N-01 | 原生文件身份与版本 | 68个PE现存SHA匹配；全为x64，其中9项存在未验证版本资源；包括5个Scripts入口 | 逐项来源、实际版本证据、入口包装器来源及普通/延迟导入的完整映射 | R3-02：按原固定R2环境核查，不扩大整机；区分Scripts入口与包内DLL/PYD | 每个文件有独立身份/来源/版本依据；版本资源不能单独代表可信来源 | BLOCKED | native-assets.json |
| N-02 | 静态第三方闭包 | 47项上游源码默认版本；Arrow codec可用性已记录 | 实际链接组件清单、准确版本及完整嵌套闭包 | R3-02：供应商/精确构建SBOM、链接/依赖解算记录及可验证二进制证据 | 源码defaults或字符串不是实际静态版本充分证明，未知不得填默认版本 | BLOCKED | source-declared-components.json; native-closure-blockers.json |
| N-03 | Windows运行库 | 54个导入名：37单文件、3多候选、14 API-set；R2已做静态路径/摘要登记 | 可信实际加载解析、MSVC/UCRT/Python/OS提供方及版本/签名/传递关系 | R3-02：限定实际依赖；区分包自带、系统、Redistributable和未知组件 | API-set不伪装独立包；多候选未消除、未知来源保留BLOCKED | BLOCKED | windows-direct-runtime-dependencies.json |
| N-04 | 原生CVE适用性 | R2目标CVE默认行为对照及10包OSV/pip-audit有证据；GEOS3.14.1有运行值 | 已确认实际原生版本逐项公告适用性；未知静态组件无法完整扫描 | R3-02：组件版本先证实，再查询官方公告/OSV/NVD/供应商；本轮无新查询 | 记录影响/修复范围和适用性；未知版本的漏洞数不是0 | BLOCKED | pip-audit-fixed.json; osv-fixed-querybatch.json; native-closure-blockers.json |
| L-01 | 逐资产来源与版权 | 571项均属pyfiglet：550 FLF、21 TLF；本轮SHA全部匹配，已有部分许可头线索 | 每一文件对应的真实上游、版权所有者、许可与证据版本 | R3-03：按资产路径与内容组追溯原始来源，包MIT不能覆盖一切 | 每项PASS/CONDITIONAL/BLOCKED/NOT APPLICABLE有独立依据，不凭包名自动放行 | BLOCKED | noncode-assets.json; license-register.json |
| L-02 | 重复内容证据复用 | 571个路径对应569个SHA内容组，其中2组重复；没有删除任何条目 | 相同内容组的来源/许可是否可复用及每路径上下文 | R3-03：仅复用同内容的可信证据，不丢弃各路径登记 | 保留571条路径；内容相同不自动取得缺失许可；分组不是终审 | BLOCKED | noncode-assets.json |
| L-03 | 分发义务与NOTICE | 10包声明SPDX及LICENSE/NOTICE登记已完成；GEOS等包级附加义务已区分 | 资产逐项署名/NOTICE/附加条件；静态第三方义务与发布物范围 | R3-03并关联R3-02：建立义务矩阵及人工待审清单；本轮不作终审 | 义务明确且可落实；缺许可来源或证据不足仍BLOCKED | BLOCKED | license-register.json; noncode-assets.json |
| S-01 | 范围与最终准入 | R2 SBOM650组件/651引用；基础SDK10包，F17借用原依赖、审计工具另外登记 | R3汇总的新SBOM及全范围证据闭合；原项目/工具不应冒充同一已审闭包 | R3-04：只能在前序阶段分别确认后汇总，保留R2原SBOM | 官方Schema/模型/图完整性与真实证据分别验证；结构正确不授予生产资格 | BLOCKED | sbom-final-validation.json; audit-environment-dependencies.json; results-summary.json |

## 基线数值与不变边界

R2五份报告及全部关键JSON已读取；SBOM原文件完整读取并解析650组件，其中639项file、11项library，651个唯一引用、无悬空依赖。只有11个library组件声明版本/许可，不能以650组件数量表示639个文件的静态依赖及许可均已证明。原SBOM不修改、不生成R3新SBOM。

现存68个PE、571项资产和原固定Wheel的SHA本轮重新核对一致；不执行这些EXE、不加载候选DLL、不启动原型功能。9个版本资源只是R2登记信息，不是本轮新验证的供应商版本。571资产的569内容组只用于后续工作量规划，不是许可终审。

完整基础运行环境、原生文件、资产独立路径及原始许可证据的可核验目录见[r3-evidence-inventory.json](../../oss/evidence/oss_01_2_r3/r3-evidence-inventory.json)。三个总缺口分别对应P-01～04、N-01～04、L-01～03；S-01是汇总边界，不新增独立治理系统或预算账本。

## 执行门禁

R3-01等待负责人确认R3-00；R3-02等待R3-01阶段审阅；R3-03等待前序阶段审阅；R3-04等待三类证据阶段成果。各阶段可以如实BLOCKED，不能以“上一阶段技术检查通过”替代真实证据。生产替换另需完整项目兼容性回归与负责人授权。

生产23.0.1、pyarrow>=18,<24和原依赖锁不动；不改数据库/API/Schema/Worker/UsageLedger/BusinessIngress/Single Owner/UNKNOWN/发送围栏；不真实采集、不使用凭据、不提交Git。

关键索引：[source-binding-gap.json](../../oss/evidence/oss_01_2_r2/source-binding-gap.json)、[native-closure-blockers.json](../../oss/evidence/oss_01_2_r2/native-closure-blockers.json)、[source-declared-components.json](../../oss/evidence/oss_01_2_r2/source-declared-components.json)、[native-assets.json](../../oss/evidence/oss_01_2_r2/native-assets.json)、[windows-direct-runtime-dependencies.json](../../oss/evidence/oss_01_2_r2/windows-direct-runtime-dependencies.json)、[noncode-assets.json](../../oss/evidence/oss_01_2_r2/noncode-assets.json)、[license-register.json](../../oss/evidence/oss_01_2_r2/license-register.json)、[fixed-runtime-build-info.json](../../oss/evidence/oss_01_2_r2/fixed-runtime-build-info.json)。
