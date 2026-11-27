# D22-05_ACCEPTANCE_REPORT｜E2恢复候选审查与Medium可信运行环境准备

> **追溯整理声明：本报告是在 D22-05 原执行对话及已有证据基础上追溯整理生成，并非重新执行任务或重新进行运行验收。**
>
> 原任务结论保持 **CONDITIONAL**。本次只补建正式文件、归档原对话中已取得的数据并登记索引；不得将补档解释为恢复、复制、启动、重绑定或新授权已经完成。

## 1. 任务基本信息与结论

| 项目 | 记录 |
| --- | --- |
| 任务编号 | D22-05 |
| 原任务名称 | E2恢复候选审查与Medium可信运行环境准备 |
| 原执行日期 | 按原对话日期上下文为2026-11-19；精确开始/结束时刻未取得，不补造 |
| 本次追溯整理日期 | 2026-11-19，Asia/Shanghai |
| 工作区 | `D:\Thoma\Codex files\verdantrock-tech-app` |
| 原执行Git | `main` / `da99f8f4b417526aad25c5ca9f50497db986fe94` |
| 原任务最终结论 | **CONDITIONAL** |
| E2的定位 | 值得保留、优先审查的受控恢复候选；不是已通过运行验收的可信产物 |
| 实际恢复/启动/认证/重绑 | **NOT RUN** |
| 本次文件性质 | 对既有结果追溯归档，不是新一轮D22-05或新测试成绩 |

原最终答复的核心结论为：“D22-05 结论：E2 值得保留，具备继续评估‘不重新编译恢复’的充分依据，判定为 CONDITIONAL。”

结论边界：E2的源码、凭据验证代码和嵌入资源证据得到增强；但Low标签、Host摘要冲突及可信运行链尚未解决，不能直接启动用于Owner恢复。**CONDITIONAL不改为PASS。**

## 2. 范围、来源与证据分层

原任务只读检查E2、相关源码/构建记录、PDB、嵌入前端、系统依赖、Low继承链、Host历史关联及A/B/C方案。没有执行候选程序、构建、安装、业务写入或身份操作。

本次优先依据：

1. 本对话中“D22-05：E2恢复候选审查与Medium可信运行环境准备”的用户任务、实际工具调用返回及紧接其后的完整最终答复。
2. 原执行期间保留的结构化工具返回：PE、PDB、REA资源树、Brotli内存解压对照、Low标签及最终保护核验。
3. [原对话数据归档附件](evidence/d22_05_archive/source-records.json)，其 `original` 对象保存上述原执行数据。本文件是**本次从原对话执行数据整理的附件，不冒充原执行时已存在的独立原始日志**。
4. 原有[D22-Fix报告](D22_FIX_ACCEPTANCE.md)、[D22-03精确重绑方案](D22-03_EXACT_REBIND_PLAN.md)、[可信运行方案](D22-03_TRUSTED_RUNTIME_PLAN.md)、[Medium构建恢复方案](D22_MEDIUM_BUILD_RECOVERY_PLAN.md)，仅作适用范围内的历史交叉依据。
5. 既有[人工Medium截图](evidence/d22_medium_build/manual-medium-powershell.png)及[工具查询截图登记](evidence/d22_medium_build/manual-tool-discovery-20261119/receipt.json)。

已有截图只证明人工PowerShell Medium会话或工具查询，**没有取得E2在Medium环境启动、Owner窗口成功认证或重绑完成的截图**。本次不要求重复截图、不重新检测RID，不复制原截图制造新证据。

未取得：原平台完整消息ID、原执行精确起止时间、独立完整原始控制台日志文件、完整可信构建证明、全部前端源文件到编译包的精确映射。相关项目保持 **UNKNOWN / NOT VERIFIED**。

## 3. E2文件身份、PE与构建特征（原执行结果）

E2原路径：

`D:\Thoma\Codex files\verdantrock-tech-app\desktop\src-tauri\target\debug\verdantrock-desktop.exe`

| 检查项 | 原执行实际结果 | 限制 |
| --- | --- | --- |
| SHA256 | `893de9c328446f46d51b0b4e1b45d6b8475e35c895182eb7d883f55e2e25f061` | 是实际文件摘要，不是预期值 |
| 大小 | 18,946,560字节 | 不是仅凭文件名认定 |
| PE格式/机器 | PE32+；`0x8664`，Windows x64 | 静态读取 |
| Subsystem | 3，Windows Console | 不等于GUI窗口已出现 |
| 节区范围 | 所检查节区文件范围未越界 | 不证明所有加载及运行路径都成功 |
| 固定文件/产品版本 | 0.1.0.0；字符串版本0.1.0 | D1历史名称、版本号不作为D22身份依据 |
| 版本资源查询 | 原先按040904b0查询为空；随后读取到中性000004b0资源及固定版本 | 不把先前空结果误报为版本资源缺失 |
| FileFlags | 0 | **不能由此认定Release** |
| 构建类型 | Debug；现有Cargo指纹记录 `["custom-protocol"]` | 本地缓存证据不是签名构建证明 |
| 应用manifest | 含Common-Controls 6.0.0.0依赖；未声明requestedExecutionLevel | 未声明requireAdministrator，不等于实际Medium启动已验证 |

以上来自附件 `original.pe`、`original.build_data.fingerprints`、`original.resource_version_and_manifest_transcription`。本次未重新读取或解析E2。

## 4. PDB与原生源码对应

配套PDB：

`desktop/src-tauri/target/debug/verdantrock_desktop.pdb`

原执行结果：

- EXE CodeView与PDB的GUID均为 `ec4c2743-d360-4006-960c-a939097630ba`。
- age均为 `1`。
- PDB大小151,261,184字节；最终记录SHA256为 `8dfce054b460b9f5954d1d84a7737ec9c99c23a39495f1419c7a565d3f7a9a5f`。
- 原PDB解析返回864个stream、865个module记录；这些是结构记录数，**不是功能测试通过数量**。
- 原执行时项目原生src目录有11份Rust文件，PDB登记的SHA256均与当时实际文件一致。

| Rust文件 | 原PDB登记SHA256（与当时文件一致） | 原执行对照 |
| --- | --- | --- |
| main.rs | `f809c6d4ca8002dd64835fd7a8e2e39521d261c7cc38982cfbd1e482ddabf783` | 一致 |
| acra_csv.rs | `a68f03ceaeb8135c300d40183a5f69f6d79627ce7ee5ab3e49767ebf3c16c804` | 一致 |
| exports.rs | `44372ba0c7c891026ec0de54b34492e3ca6b828f45be53f409a4395889ae7706` | 一致 |
| material.rs | `939bdce5197e7732874eae66602d9a00e7253da1085efb48c98ff005895f38c7` | 一致 |
| bridge.rs | `af644cf1c6c1abe0d0e4ec88b69e91afc36decf6ca74846d714a9fcd6fa6d9d5` | 一致 |
| crm.rs | `c410b71c966aab7f5725ae181ad2f06764d2d176a3e02252ab35996ff43cb300` | 一致 |
| system.rs | `02b9e83a7040dfc894e608a43a30b4204129aa54f639c852efccdcf1f2bb119e` | 一致 |
| owner.rs | `f7766b76f1b576067f3108cf9f3f6df41b40c6cad2fe982e4be7560344d1566b` | 一致 |
| workspaces.rs | `79408072f4805f551878a049c6e5f39b71c1a860d79e22e2ae4a723323774f28` | 一致 |
| controls.rs | `91b19765bf78b417272e7845adddbbe5eba8a9dfce59a00c627d0eb989503eb9` | 一致 |
| configurations.rs | `2c6a210519fc0e1f1bcce342cf4e6afcb2cdd644e9e18263e755bdd071421d5f` | 一致 |

另有一条生成的 `out/resource.lib` 校验记录一致；它不是第12份Rust源文件，不能混计。

证据位置：附件 `original.pe.debug`、`original.pdb.project_file_checksums`、`original.protection_after.pdb_sha256`。

**证据效力：**支持E2的项目原生代码与当时源码对应，包括Owner实现；不等于完整可信构建证明，不覆盖全部前端源文件、Python后端、锁文件、工具链及构建命令。不能把“11份源文件摘要一致”写成“11项Owner功能测试通过”。

## 5. Owner静态功能与D22-Fix对应

| 检查层次 | 原执行所见 | 判定边界 |
| --- | --- | --- |
| 原生命令 | `main.rs` 保留 `api_owner` 注册，PDB源码校验一致 | 静态注册存在，不是实际调用成功 |
| Windows凭据窗口 | E2导入 `CredUIPromptForWindowsCredentialsW` | 不证明窗口已经打开 |
| Windows账户验证 | 导入 `LogonUserW`；对应源码保留验证及身份比对链路 | 未输入/取得密码、PIN；未实际认证 |
| DPAPI | 导入 `CryptProtectData`、`CryptUnprotectData` | 本轮及原D22-05均未解密Host或会话 |
| D22-Fix实现 | `owner.rs` 摘要一致，保留相关原生错误分阶段、关联诊断等实现 | 不等于已复验原故障消失 |
| Owner前端 | 打包主JS包含登记按钮、本机Owner治理、api_owner、身份回执及错误处理标记 | 不等于实际GUI与权限链路通过 |
| 身份和业务回执 | 原机制保留 | 原Operation、未知回执和权限规则不能因恢复而绕过 |

原源码位置：[owner.rs](../../../desktop/src-tauri/src/owner.rs)、[main.rs](../../../desktop/src-tauri/src/main.rs)、[前端面板](../../../desktop/src/api/OwnerGovernancePanel.tsx)、[owner API](../../../desktop/src/api/owner.ts)。这些链接供定位，**不代表本次重新审查了当前文件或确认其自原执行后从未变化**。

## 6. 前端嵌入资源与dist对照

原执行使用只读资源检查、字节定位及现有.NET BrotliStream内存解压，没有运行前端脚本、启动Vite或输出解压文件。

1. REA静态PE资源检查绑定目标SHA256；Evidence ID：
   `ev_a7b2c4211d1ba6e6efdf9c3955b384e155149d2f345b212eecc09c5582250197`。
2. 资源树记录9项资源、22个资源目录条目，含图标、版本信息、manifest。该检查未打开反汇编数据库或运行EXE。
3. 构建依赖记录所指11份压缩前端资源，其完整字节均能在E2中定位。
4. 解压后的10份JS/CSS与当时 `desktop/dist` 文件逐字节一致。
5. HTML解压651字节，dist HTML为653字节，**字节不完全一致**。原对照所见为doctype、空白、自闭合及crossorigin写法规范化；入口引用仍为 `./assets/index-CBPa824I.js` 和 `./assets/index-CuZ5oJL5.css`。
6. HTML未做浏览器语义回归，不能把格式差异解释升级成运行PASS。
7. 主JS存在“登记本机 Owner”“本机 Owner 治理”“账户与安全”、api_owner及原回执处理标记；原记录没有source map，未取得全部TS/TSX到编译输出的精确证明。

证据：附件 `original.pe_resource_evidence`、`original.build_data.assets`、`original.embedded_assets`、`original.html_comparison_transcription`。

结论保持：支持E2含打包前端，不是必须依赖重新启动Vite的空壳；**不等于E2已成功加载WebView、页面或Owner交互**。

## 7. DLL、API-set、WebView2与锁文件

原PE记录31条DLL导入描述，含大小写重复名称及API-set，不能写成31个独立外部组件。

- 所检查的直接非API-set DLL均能在原执行时系统目录找到。
- API-set是Windows加载契约，不能仅按同名文件不存在判断缺依赖。
- 发现WebView2运行时文件，版本目录为157.0.4341.46和157.0.4341.60；没有启动，也未确认实际运行选择哪一份。
- 未完成全部递归依赖、动态加载、导出转发及实际加载器行为验证。
- 未取得“缺少Rust/Cargo/MSVC/SDK阻止现有E2运行”的证据；构建工具不是运行现有EXE的统一前置条件。

原记录的锁文件SHA256：

| 文件 | SHA256 |
| --- | --- |
| Cargo.lock | `ffecaf7557dd27d566a9032a794264a0d06511008577306f227d5c26865f4d64` |
| package-lock.json | `9cb4d61f9c556060cf7a5b1658b4e9fa9fb511f327ec2303c1540b9cc4f23336` |

原对话还读取了构建缓存中的Rust1.99.1、LLVM23.1.1及Windows MSVC x64目标等信息；锁文件所见包括Tauri2.12.4、tauri-build/codegen2.7.3、wry0.57.0、webview2-com0.39.1、CLI2.12.3。这些是**原执行时读取的本地锁/缓存记录**，不自动成为将E2全部字节绑定到这些工具的可信构建证明。未重新运行任何工具版本探针。

## 8. Low Mandatory Label及继承关系

原执行链路：

```text
项目根目录：显式 Low，可向下继承
  → desktop / src-tauri / target / debug：继承 Low
    → E2：继承 Low
```

| 对象 | 原执行实际标签 |
| --- | --- |
| 项目根 | `S:AI(ML;OICI;NW;;;LW)` |
| target/debug | `S:AI(ML;OICIID;NW;;;LW)` |
| E2 | `S:AI(ML;ID;NW;;;LW)` |
| 原.venv/Scripts/python.exe | `S:AI(ML;ID;NW;;;LW)` |
| 原D22工作区 | `S:AI(ML;OICIID;NW;;;LW)` |
| 原owner-host.json | `S:AI(ML;ID;NW;;;LW)` |

LW为Low，ID为继承，OI/CI为向文件/子目录传播，NW为NoWriteUp。现有ACE支持“E2从父目录继承Low”，而非凭猜测认定对E2单独设置了Low。最初是谁、何时设置项目根Low，**UNKNOWN**。

DACL和MIC是不同控制层。普通用户DACL完全控制不代表忽略MIC。Medium Explorer不会自动把Low Python或Low EXE对应的执行上下文恢复为Medium。

原D22-05仅测得当次诊断Python RID4096；此前人工Medium PowerShell RID8192证据继续有效，**没有重复要求本人验证**。两者都不能替代E2本身在Medium环境中的运行证据。

## 9. Medium可信环境候选与未完成事项

原方案候选位置保持：

`D:\Thoma\VerdantRock-D22-Trusted`

原执行时D:\Thoma未观察到显式Low，候选目录不存在。它只是可继续准备的目录候选，未创建、未复制产物、未做写入或Low写拒绝测试。

原有建议：

- 保留原E2，未来在获批准目录建立相同内容副本；独立检查SHA256、DACL、MIC。
- 安全属性不属于EXE内容摘要；但“复制成功”或“SHA相同”不证明可信运行链已经建立。
- 后端解释器、依赖、源码、静态配置不得继续从Low可写环境无条件加载。
- 原七库和工作区authority_path保留原位，不新建第二套权威。
- Host、连接及运行控制文件保护须按原D22-03精确范围审查，不能递归修改项目根或DEV_LOCAL。
- Debug保留开发导航和工作区管理能力，不能等同Release安全边界。
- `workspaces.rs::host()` 缺少VERDANTROCK_DEV_ROOT时会拒绝相关管理调用，环境白名单可作为未来限制方案；本轮没有运行验证，也不等于移除Debug代码。
- D22-03关于Release、原生固定路径预检等未完成条件不能因本次候选审查自动通过。

## 10. Owner、Host、SID、DPAPI与工作区

原工作区：

`data/test_tmp/d1_3_d5cf0d0c-4bb4-455c-86b0-9f0fb1542bc1`

| 对象 | 原执行已取得的记录 |
| --- | --- |
| 原Host封套SHA256 | `41d7cfe73b229bf4a9bcd82821f73e5656d503907dcf39d26ab2df51ded0ee8d` |
| E1 | `5691f50cf06f739504bc728193c8708a1af95be1545ee6ef5cb91f1d92e1e11d` |
| 历史已验Host绑定EXE | `0cdb46cd895f347fd6cf358071af8fe16d80e7fb4c5343012df61c0e5e3d1948` |
| E2目标摘要 | `893de9c328446f46d51b0b4e1b45d6b8475e35c895182eb7d883f55e2e25f061` |
| pre-d22-fix旧封套SHA256 | `4e711fd801eaaa73d457375dcb700e1d492ec59456d5a080d63741a3d3011428` |

当前绑定值的判断来自原执行时封套摘要连续性、既有已验绑定资料与原重绑定审计交叉核对，不是本次解密。原D22-05和本次补档均没有解密DPAPI、取得口令/PIN/私人Token或输出原始SID。

复制E2或改变副本标签不会改变893de摘要，不能消除其与0cdb绑定的冲突。若要求Host完全不变，则A/B都无法让E2通过原摘要校验。

未来若获独立批准，最小字段变化是：

```text
native_exe_sha256:
  0cdb46cd895f347fd6cf358071af8fe16d80e7fb4c5343012df61c0e5e3d1948
  → 893de9c328446f46d51b0b4e1b45d6b8475e35c895182eb7d883f55e2e25f061
```

必须保留原内部密钥、SID、工作区路径、原Owner数据、七库及政策/决定/审计事实。不能直接编辑加密JSON；需要经批准的受控解封、校验、单字段更新、重新封装及并发校验。**上述都是未执行的方案。**

回滚须备份本次变更前的当前41d7封套，不能默认恢复更早的pre-d22-fix封套；只处理本次绑定，不回滚业务事实。旧审计保留，新操作另有可追溯记录；原一次性d22_fix_rebind.py不能当通用工具重跑。

先核实原Owner真实登记状态：已登记只复用/续验，不重复登记；未登记由负责人后续独立批准的原生流程处理，不能在重绑中自动登记。原记录中owner-bound/owner-session.dpapi不存在，**不能单凭标记不存在证明数据库未登记**。当前SID匹配、密钥可用性和登记状态本轮未重新验证，保持 **NOT VERIFIED**。

## 11. A/B/C方案比较与最终建议

| 方案 | SHA256影响 | 绑定 | 是否重建 | 对原身份/数据库影响及风险 | 原结论 |
| --- | --- | --- | --- | --- | --- |
| A：Medium直接使用原E2 | 内容不变 | 仍不匹配 | 不需要 | 原文件Low未解决；不能仅靠Medium父进程 | 不可直接采用 |
| B：保留原件，可信目录独立副本 | 可保持893de内容不变 | Owner使用前仍须独立批准 | 原则上可避免 | 配套可信链、安全属性、Debug范围和回滚须审查；副本准备不等于恢复 | **优先候选，CONDITIONAL** |
| C：重新构建 | 通常改变 | 通常仍需审查 | 需要 | 新增工具、构建来源和回归工作；原数据仍应保留 | 后备路线，不立即跳转 |

原建议的实施顺序（均未执行）：

1. 审阅B的独立准备范围：固定E2实际摘要、保留原件。
2. 准备获批准的Medium副本及可信后端运行材料，不无条件加载原Low环境。
3. 明确新目录、原工作区控制文件的精确安全描述符变更，保护原数据与DEV_LOCAL。
4. 对Debug恢复范围作明确决定，验证开发入口限制；不默许降低D22-03安全合同。
5. 静态准备合格后，再独立批准Host单字段精确重绑。
6. 最后才是获批准启动和负责人本人原生身份验证。

需要负责人另行批准的事项包括目录/副本及相应安全属性、必要的精确控制文件保护、Debug限定使用范围、Host绑定变化及启动/认证范围。不能将本报告或文档归档当成上述实施批准。

## 12. 原结论逐项保留

| 问题 | 原D22-05结论 |
| --- | --- |
| E2值得保留吗 | 是，新增源码和资源证据支持保留 |
| 能否不重新编译继续使用 | 有受控恢复路线，但未保证实际运行通过 |
| 能否不改变原始EXE | 可以优先保留原件，准备独立副本；复制未执行 |
| 能否保留原Owner身份、密钥、SID和工作区 | 技术上可以，精确重绑不要求更换这些内容；未在本轮实施 |
| 下一步最小变更 | B的独立Medium运行材料准备，不是立即启动或重绑 |
| Owner已恢复吗 | **否；NOT RUN，不得宣称恢复成功** |

## 13. 未完成及未验证范围

| 项目 | 状态 | 缺口 |
| --- | --- | --- |
| 完整可信构建来源 | UNKNOWN / NOT VERIFIED | PDB不足以覆盖所有来源、锁与工具链 |
| 全部前端TS/TSX到编译包精确对应 | NOT VERIFIED | 没有完整source map/源码快照绑定 |
| HTML浏览器语义与WebView加载 | NOT RUN | 只有静态对照 |
| 完整递归/动态依赖及实际加载 | NOT VERIFIED | 只核对直接依赖与运行时文件 |
| 原始Low设置者/时间 | UNKNOWN | 没有足够审计证据 |
| 合格Medium目录、低完整性写拒绝 | NOT RUN | 目录未建立 |
| E2在Medium中实际启动 | NOT RUN | 没有进程/GUI证据 |
| 本人Owner认证、当前SID及密钥运行可用性 | NOT RUN / NOT VERIFIED | 未进行认证/解密 |
| Host重绑及其回滚 | NOT RUN | 只有方案 |
| 七库及控制文件安全属性变更 | NOT RUN | 未获本轮实施授权 |
| D22-06、真实采集、Worker启动、业务入库 | NOT RUN | 不属于本任务 |

没有把历史功能测试数量、31个导入描述、9项资源、11份源码或11份资产累计为本轮运行PASS数量。

## 14. 原D22-05的Git与保护结果

原执行前后均为main / da99f8f4b417526aad25c5ca9f50497db986fe94，**56个tracked修改、1452个untracked文件，暂存为空**。

原最终工具返回记录：Git状态一致；21个定向保护对象（含原七库、Host、E2及部分源码/锁）内容摘要无变化；23个安全描述符对象无变化。原D22-05没有新增/修改项目文件、复制EXE、解密DPAPI、启动候选/服务、安装依赖或提交Git。

证据：附件 `original.protection_before`、`original.protection_after`。**这些属于原执行结果，不是本次补档的新保护测试。**

## 15. 本次补档的实际变更、检查与保护

本次补档起始Git为main / da99f8f4b417526aad25c5ca9f50497db986fe94，56个tracked修改、1458个untracked文件，暂存为空。与原任务1452不同的既存成果全部保留，不清理、不推定应恢复旧数量。

本次新增：

- 本正式报告；
- `evidence/d22_05_archive/source-records.json`：原对话工具数据与追溯说明；
- `evidence/d22_05_archive/archive-check.json`：仅本次文档归档检查，含实际最终Git、文件清单及SHA。

必要文档更新：

- `docs/acceptance/catalog.json`：新增唯一D22-05条目，保持CONDITIONAL；
- `docs/acceptance/INDEX.md`：按原归档生成器生成；
- `docs/coverage/features.json`：仅补报告及索引需求映射/签名，不改变业务状态；
- 原生成器对应的 `SOURCE_MAP.json` 与 `REQUIREMENTS_INDEX.md` 必要派生更新。

最终新增/修改路径、摘要及归档检查结果见[本次归档核验](evidence/d22_05_archive/archive-check.json)。只验证报告完整性、数据对应、链接、目录和索引；没有重跑D22-05、构建、PE/PDB解析、标签检查、依赖检查或身份验证。

原D22/M0报告、总基线正文、AGENTS、旧截图及原执行证据保留不动。M0关于当时D22-05原始证据缺失和旧分类门禁未解决的PARTIAL记录不被回写；本次新增正式材料由统一索引追溯。旧归档分类门禁若仍报总基线未登记，按实际结果列明，不改历史保护清单或检查器来制造PASS。

本次实际文档检查另外发现：既存 `VERDANTROCK_PROJECT_MASTER_PLAN.md` 与 `docs/acceptance/platform/M0_PROJECT_BASELINE_INTEGRATION_REPORT.md` 未登记到功能覆盖需求目录。两者在本次开始前已存在；不自动纳入本任务或修改其原结论。完整MD需求登记检查因此保留FAIL，而D22-05新增报告及本次更新的索引映射单独核对。仅运行原纯文档渲染函数，不宣称完整coverage门禁通过。首次辅助逆补丁核验还因原JSON的CRLF换行及旧索引签名差异失败；后续取未改动的原SOURCE_MAP回溯旧映射，完整重建原catalog/features摘要后通过。本次归档核验JSON保留这些首次结果及独立复核，不作为D22-05新运行测试。

## 16. 追溯对应表、辅助错误及最终停止

| 报告内容 | 原执行定位 | 本次归档附件路径 |
| --- | --- | --- |
| PE身份、导入、调试信息 | 原只读PE解析成功返回 | `original.pe` |
| PDB GUID/age、11份SHA | 原PDB MSF/CodeView只读解析成功返回 | `original.pdb` |
| 9项资源 | 原REA inspect_pe_resources Evidence | `original.pe_resource_evidence` |
| 11份嵌入资源、10份字节一致 | 原字节定位及.NET BrotliStream内存对照 | `original.build_data.assets`、`original.embedded_assets` |
| HTML差异 | 原对照工具返回及最终答复 | `original.html_comparison_transcription` |
| DLL/WebView2/构建缓存 | 原PE/目录/缓存读取 | `original.pe.direct_runtime_resolution`、`original.build_data` |
| Low继承链 | 原GetNamedSecurityInfoW只读结果 | `original.security_labels` |
| 绑定及保护结论 | 原只读审计及最终核验 | `original.binding_transcription`、`original.protection_after` |
| 人工Medium | 早先截图，只证明其限定范围 | `screenshots` |

原对话中的辅助解析出现过临时PE脚本语法错误、PDB magic长度断言错误和大输出截断后的JSON解析错误；后续修正分析代码、缩小输出后取得本报告引述结果。这些是**分析辅助过程错误，不是E2运行失败或成功证据**。原对话保留首次输出；未取得独立全量原始日志文件，本次没有补造日志。

原执行没有完成程序运行、Owner认证、复制、重绑或安全属性变更。本报告继续保持 **CONDITIONAL**；所有未来方案停留在待批准状态。**本次补档完成后停止，不启动D22-06或任何恢复实施。**

