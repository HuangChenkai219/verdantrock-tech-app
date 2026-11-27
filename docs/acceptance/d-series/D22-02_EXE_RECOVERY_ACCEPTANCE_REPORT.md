# D22-02｜原始 Owner EXE 只读找回与 SHA256 核验

- 日期：2026-11-18；工作区：`D:\Thoma\Codex files\verdantrock-tech-app`。
- 分支：`main`；HEAD：`da99f8f4b417526aad25c5ca9f50497db986fe94`。
- **最终结论：BLOCKED。在本轮实际可检查范围内，未找到完整 SHA256 匹配的原始 EXE。不能证明文件在全机、未连接备份或外部存储中绝对不存在。**
- 目标 SHA256：`0cdb46cd895f347fd6cf358071af8fe16d80e7fb4c5343012df61c0e5e3d1948`。
- [证据目录](evidence/d22_02/)、[实际命令](evidence/d22_02/command-results.json)、[完整交付清单](evidence/d22_02/delivery-manifest.json)、[最终保护检查](evidence/d22_02/final-integrity.json)。

## 1. 目标、继承资料与执行边界

唯一目标是找回已存在的、字节身份完全匹配的原文件；没有重新构建、复制、移动、重命名或执行任何候选 EXE，没有部署运行环境或重绑 Owner。未启动 D22、DEV_LOCAL、API、Worker 或真实采集，未联网、安装工具、修改数据库/权限或提交 Git。

已阅读 [AGENTS](../../../AGENTS.md)、[统一归档规范](../README.md)、[D22-01](D22-01_ACCEPTANCE_REPORT.md)、[D22 历史验收](D22_ACCEPTANCE.md)、[D22-Fix](D22_FIX_ACCEPTANCE.md)；完整解析 D22-01 的 native-artifact-manifest、binding-verification、delivery-manifest、final-integrity、binding-change-proposal，并核对其既有新增交付摘要。历史 38 路径的检查不重复计作本轮新增成果。

原加密 `owner-host.json` 开始时 SHA256 为 `41d7cfe73b229bf4a9bcd82821f73e5656d503907dcf39d26ab2df51ded0ee8d`，与 D22-01 一致。目标 pin 继承原有效证据，不再解密密钥或重复认证；本轮只进行封套字节保护、当前用户 TokenUser 脱敏指纹前后核对及源码保护，不将其解释为 Owner 凭据验证成功。

## 2. T01/T02：目录搜索范围与结果

递归枚举最外层 `D:\Thoma`，覆盖下列重叠子目录一次；没有将重叠根重复遍历、相加统计。共枚举 **82,539 个目录、332,235 个文件条目**。所有 `.exe` 都完整哈希，不限于 verdantrock 文件名；同时检查相关备份别名的 MZ 头。重解析点不跟随。

| 实际范围 | EXE/备份候选路径 | 不同物理文件 | 目标匹配 |
| --- | ---: | ---: | ---: |
| 当前 `verdantrock-tech-app` 项目 | 334 | 275 | 0 |
| `D:\Thoma\Codex files`（包含当前项目） | 840 | 781 | 0 |
| `D:\Thoma\Workbuddy files` | 1 | 1 | 0 |
| `D:\Thoma` 总范围 | **845** | **786** | **0** |

物理身份由独立 `Path.stat()` 的设备号与文件号确定，硬链接复用同一次完整摘要；相同名称、版本或文件大小不作为身份依据。有效复核读取约 2,802,387,886 字节。全部 845 条摘要与初扫实际哈希一致，复核前后文件大小/修改时间/文件号稳定，没有发现真实文件漂移。

完整路径、大小、修改时间、物理标识、SHA256、PE 头和签名结果见 [有效候选逐文件清单](evidence/d22_02/filesystem-candidates-02.json)；范围、限制和复核说明见 [filesystem-search-02.json](evidence/d22_02/filesystem-search-02.json)。没有用文件名、日期或签名替代完整摘要比较。

### 无法访问和跳过范围

- **40 个目录仍无法访问**。已在普通 Windows 用户上下文只读重试，未使用管理员身份、修改 ACL 或取得所有权。它们位于其他项目的测试临时目录、工作树或测试缓存；完整路径和错误逐项保存在范围证据中。不能推断这些目录为空。
- **1 个重解析点未跟随**：`D:\Thoma\Codex files\concrete-leads-automation\.worktrees\release-1.0.0-candidate\.venv`。
- 当前项目目录枚举未发现上述访问失败或重解析跳过项；归档内部格式限制另见第 4 节。
- 没有搜索 `D:\Thoma` 之外的系统目录、其他磁盘、未挂载介质或远程/云端备份；未发起网络验证。

## 3. T03：Git 历史搜索

使用 `GIT_OPTIONAL_LOCKS=0`、`GIT_NO_LAZY_FETCH=1` 和禁止交互认证的环境，执行只读 `for-each-ref`、全 Reflog、`rev-list --objects --all --reflog`、`fsck --full --no-reflogs --unreachable`、`cat-file --batch-all-objects` 和流式 `cat-file --batch`。没有 fetch、checkout、GC、Prune 或 `--lost-found`。

- 检查当前唯一本地分支 main、本地保存的 remote-tracking refs 和 Codex checkpoint ref；它们只是本地引用，不代表本轮查询了 GitHub 最新状态。
- 当前本地 Tag 数 **0**；Reflog **122 条、8 个不同根提交**。
- 所有可枚举本地对象 **6,153 个**：10 Commit、861 Tree、5,282 Blob、0 Tag object。
- `fsck` 登记 **2,445 个不可达对象**；它们包含在对象库扫描中，不是仅检查 main 可达历史。
- 流式检查 **5,282 个 Blob** 的完整内容摘要和 MZ/路径性质，读取 575,951,458 字节，未发现 PE/EXE Blob，也没有 Git LFS 指针。因此不存在将 LFS 指针当成可执行文件的情况。
- Git 提示现有 `.git/objects/9a/tmp_obj_CksNTc` 为临时垃圾对象；保留原状，没有删除或修复。这不是可解析的完整 EXE Git Blob。

详见 [Git 搜索结果](evidence/d22_02/git-search.json)、[对象目录](evidence/d22_02/git-all-objects.txt)、[fsck 原始结果](evidence/d22_02/git-fsck.txt)、[Refs](evidence/d22_02/git-refs.txt)、[Reflog](evidence/d22_02/git-reflog.txt)。六项 Git 查询退出码均为 0。

当前 `target/` 和 `desktop/artifacts/` 受既有 `.gitignore` 排除；这说明这些常用构建路径通常不进入提交，不能据源码提交推定原 EXE 可恢复。真正的排除结论仍来自实际对象扫描，而不是忽略规则。

## 4. T04：压缩归档搜索

发现 **349 个归档路径、342 个不同物理归档**；7 个硬链接路径避免重复处理。使用当前已有的 Python 标准库 zipfile、tarfile、gzip 和系统 `tar.exe`（bsdtar/libarchive 3.8.9）。未安装工具、未执行安装器，没有把内部候选写出到磁盘。

对 ZIP/WHL/NUPKG/VSIX 等，除 EXE 名称外也读取成员头识别 MZ；对 TAR 检查普通成员、不追随链接。对已有命令行工具的 fallback 只流式读取可明确选择的 executable-name 成员，其识别盲区单独保留。115 个 `.gz` 文件中，已完成的 TAR 成员检查不重复抹除；另补查单文件 gzip。14 个嵌套 dateutil zoneinfo TAR 包通过内存读取核查，不执行包内内容。

完整哈希了 **13,531 个归档内部 PE/EXE 候选**（包含 DLL 等 MZ 候选，不能表述成 13,531 个桌面 EXE）；不同摘要 3,851 个，匹配 **0**。主扫描候选流式处理 6,733,540,434 字节。不同包中相同内容不作为新的独立验收测试。

| 归档路径最终处理状态 | 数量 | 含义 |
| --- | ---: | --- |
| CHECKED | 171 | 已完成相应普通成员检查 |
| CHECKED_SINGLE_COMPRESSED_STREAM | 94 | 单文件压缩流完整读取并核对解压后摘要，不冒充 TAR 成员扫描 |
| CHECKED_WITH_LIMITATIONS | 51 | 37 个 fallback 仅按可明确选择的成员名读取；14 个 TAR 跳过链接，限制保留 |
| BLOCKED | 26 | 当前读取工具无法按完整归档列出/核查 |
| DUPLICATE_PHYSICAL_ARCHIVE | 7 | 与已检查物理归档相同，保留路径关系 |

26 个 BLOCKED 路径包括：12 个 Windows SDK MSI、2 个 CAB，以及其他项目中 6 个 NUPKG/6 个 ZIP（这些 NUPKG/ZIP 仅 52/41 字节，不能按完整发行包处理）。不假定它们内部必然不存在原 EXE。完整限制、错误日志及原始 SHA 见 [有效归档汇总](evidence/d22_02/archive-effective-results-03.json)、[主扫描](evidence/d22_02/archive-search-02.json)、[gzip/嵌套包补查](evidence/d22_02/archive-supplement.json)。

本轮没有发现 `.7z`/RAR 文件，不声称已经实际验证此类样本。未索取密码；不支持、受保护或格式异常项保留限制。设置单成员 4 GiB、嵌套内存 64 MiB、主扫描累计 32 GiB 和嵌套 ZIP 深度 2 的资源保护，未以无限解压代替安全搜索；不能据本次结果宣称任意格式/嵌套深度都已穷尽。

## 5. SHA256、签名与完整匹配判断

完整字符串比较的目标始终为开头的 64 位 SHA256。文件、Git Blob、归档成员明确区分，文本中出现目标摘要不算找回二进制。

- 物理文件：845 条中，271 条嵌入签名使用 Windows WinVerifyTrust **缓存限定 URL 检索**验证通过；574 条未观察到嵌入签名。不做在线吊销查询，未调查目录签名。签名结果不影响 SHA 判定，也不代表同一版本。
- Git：没有发现 PE 候选，签名检查不适用。
- 归档：不落地、不执行候选；嵌入签名未作完整密码学验证，记录为 NOT RUN，不宣称归档签名有效。由于没有目标匹配，没有使用签名作替代认定。
- **完整匹配结果：0。匹配后的第二次独立 SHA256 复核为 NOT RUN：没有匹配对象。** 脚本包含匹配后重新打开并完整读取的路径，不能把其代码存在当成已执行证据。

未找到可核验的潜在匹配对象，因此不使用 CONDITIONAL；按本任务规则整体 **BLOCKED**。没有生成恢复出来的 EXE，没有复制任何候选。

## 6. 首次结果、错误与独立复核

首次目录枚举取得的 Windows `DirEntry.stat()` 文件号/设备号为零，而独立 `Path.stat()` 给出真实值；初版脚本据此错误去重并把文件号差异误判为变化。[诊断证据](evidence/d22_02/stat-diagnosis.json) 已确认这是审计辅助代码问题，不是历史资产漂移。

首次 [filesystem-search.json](evidence/d22_02/filesystem-search.json)、[归档初版](evidence/d22_02/archive-search.json)、原始候选 JSONL 和初版脚本完整保留；其物理计数、去重和“变化”判断不作为有效最终结果。随后依据完整候选清单，用新 `Path.stat()` 前后比较和非零物理身份重新哈希，并重试访问失败目录；有效结果为 `filesystem-*-02` 和 `archive-search-02`。

全部 845 条完整摘要一致、真实变化 0。归档从错误物理去重结果重新处理；gzip 与小型嵌套 TAR 另行补查。`archive-effective-results.json` 为中间展示，最终使用 `archive-effective-results-03.json`，明确保留 TAR 链接限制，未用单一 gzip 流检查掩盖成员扫描边界。原始失败不删除、不覆盖，不把复测重复计为新增独立测试。

## 7. 保护、Git、文件变更与文档检查

本轮独立 [基线](evidence/d22_02/baseline.json) 冻结 **4,184 份既有非敏感工作区文件、298 份数据库摘要**。基线 Git 在创建本轮辅助脚本后记录为 56 个 tracked 修改、1145 个 untracked，暂存为空；其中 1 个新增辅助脚本属于本轮，D22-01 结束时既有 untracked 为 1144。未将这些既存修改视为垃圾。

保护组继续按原文档迁移证明核验：499 保护文件、39 路径基线、31 原数据库、3 历史副本、68 原生文件、756 个生产 PyArrow 文件、571 个字体资产。组间可重叠，不相加冒充独立文件总量。Owner 封套摘要、当前 SID 脱敏指纹和身份代码前后对比保存在最终保护记录；未访问或变更 DPAPI 密钥，未进行凭据验证。

本轮只新增本报告和 `docs/acceptance/d-series/evidence/d22_02/` 调查资料，更新原 catalog、INDEX、报告需求映射和原生成器的受影响派生目录。没有业务源码、启动器、生产锁文件/依赖、授权配置、数据库或安全描述符改动，没有候选文件移动/删除/部署。准确新增与修改路径、用途、SHA 见 [交付清单](evidence/d22_02/delivery-manifest.json)。

唯一报告按用户指定文件名归档。使用原索引 renderer 生成目录内容并全文比对，不创建第二套索引。功能映射仅记录 `GOVERNANCE-SINGLE-OWNER`、`WORKSPACE-DEVELOPMENT` 的调查及持续阻断，不提升业务、权限或 E2E 状态；目录治理仍关联 `COVERAGE-GOVERNANCE`。必要文档门禁、链接、去重统计与生产资产保护的实际结果见命令记录和最终完整性，不能拿文档测试代替 EXE 找回。

最终分支、HEAD、暂存区及索引字节与本轮基线一致，既有未提交成果受保护；结束工作区状态及所有允许的目录文件变化逐项列在 [final-integrity.json](evidence/d22_02/final-integrity.json)。没有 Git 暂存、提交、推送或远程同步。

## 8. 下一步与停止

原 EXE **尚未找回**，D22-01 的启动与绑定阻断继续保留。本轮没有得到可部署的恢复文件，也不具备直接启动或重绑的依据。

负责人如掌握 `D:\Thoma` 之外的旧构建备份、未连接磁盘或独立保存位置，可另行明确只读搜索范围。若决定不再继续找回，应另行审阅 D22-01 已形成的精确重绑和可信运行方案；这不是本报告自动批准的动作。

本轮完成报告和保护核验后停止，**不启动 D22-03，不重建、不重绑、不复制部署、不执行候选，也不启动任何原服务**。即使未来找回成功，也仍须单独解决文件 Low 标签、可信运行产物边界及正常启动涉及的原库运行记录写入授权，不能将“找回”扩大为“启动恢复”。
