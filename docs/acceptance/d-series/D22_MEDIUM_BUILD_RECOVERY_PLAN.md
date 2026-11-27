# D22 Medium 原生构建恢复操作方案

**任务：D22-BUILD-UNBLOCK；性质：待执行的构建方案，非构建成功报告。**

**目标：**复用负责人已经实测通过的普通 Windows PowerShell 5.1 Medium 会话，在独立构建目录生成 Release + custom-protocol EXE。

**架构：**沿用项目原 npm、Cargo、Tauri 构建链；503份冻结源码仅作为校验后复制的数据输入。构建目录、工具和缓存与原 Low 工作区分离；不启用 D22 可信运行环境。

**技术栈：**Windows x64、PowerShell 5.1、现有 React/Vite、Rust/MSVC、Tauri 2。执行者按下面的准入条件连续实施，不拆成逐命令审批；本轮只准备流程，工具缺口尚待原生终端一次反馈。

依据：[前轮候选报告](D22_RELEASE_CANDIDATE_BUILD_REPORT.md)、[可信运行方案](D22-03_TRUSTED_RUNTIME_PLAN.md)、[冻结清单](evidence/d22_release_candidate/D22_RELEASE_BUILD_INPUT_MANIFEST.json)。

## 最新执行反馈（2026-11-19；优先于下文待查询描述）

**第3节只读查询已由负责人执行并返回四张截图，不再要求重复执行。** 本次可见输出时间为 `2026-11-19T00:52:29.5721476+08:00`，PowerShell为 `5.1.26100.9818`。此前人工Medium RID8192的PASS继续有效。截图而非原始JSON是本次材料，结构化摘录不冒充完整JSON导出。

| 本次实际可见结果 | 判断及后续 |
| --- | --- |
| Node.exe 24.16.0，OpenJS Foundation签名Valid；SHA与前轮相符；Program Files普通用户只有读取/执行权限 | 优先复用该Node发行；不需要重装Node。仍须连同npm目录/依赖审查，不用单个EXE签名代表整套工具闭包 |
| npm-cli.js为NotSigned，npm.cmd签名查询为UnknownError | 这些脚本没有独立Authenticode签名不等于被篡改；以所属Node/npm固定发行及文件摘要核验，不把两个状态误报成漏洞 |
| PATH找到`hermes\git\usr\bin\link.exe` | 不能当作MSVC链接器；不能依赖PATH中任意同名link.exe。没有运行该文件 |
| PowerShell.exe由Microsoft Windows有效签名 | 继续使用原生终端；不重复查询RID |
| 返回的工具列表未见Rust/Cargo、cl.exe、Windows SDK rc.exe；visualStudioInstances为空 | 仅表示本批PATH/指定安装位置未检出，不能推断整台电脑绝对没有其他安装；当前不足以直接编译 |
| `%LOCALAPPDATA%\VerdantRockBuild`不存在；用户`.cargo\registry`不存在 | 独立目录/用户Cargo缓存尚未准备，不假定已经存在 |
| 原项目Cargo/npm缓存都显示Low标签 | 只可把经固定摘要核验的归档作为数据输入，不执行原Low工具，不复制原安装树来宣称可信 |
| toolsExecuted/downloads/installed/buildExecuted均为false | 查询完成，不等于工具安装、构建或Release成功 |

原始截图、哈希和逐项摘录见[补充证据](evidence/d22_medium_build/manual-tool-discovery-20261119/receipt.json)。此前正式验收报告及首次核验记录保留原样；此次只更新现用方案/需求目录，不另开小型验收任务。

### 下一步：一次性工具准备范围（尚未获下载/安装授权）

1. **不再安排环境重复查询。** Node/PowerShell沿用本次证据；保持原503份源码快照与已有离线npm包核验成果。
2. 优先为独立目录准备Rust MSVC x64工具链、MSVC v143 x64和Windows SDK，避免安装完整Visual Studio IDE。原始候选版本是Rust1.99.1、MSVC14.44.35207、SDK10.0.26100.0；这些版本来自本地历史资料，**不自动构成新包的官方来源证明**。
3. Rust本地manifest列出rustc/cargo/rust-std三个固定组件的URL和SHA，但归档缓存为空。Microsoft旧下载日志记录457MB，不是本次预计下载量或当前官方包闭包证明。先从官方固定发行清单独立核实版本、包名、摘要、准确大小及许可；证据不齐时不下载载荷，不擅自换成latest。
4. 优先核验现有Microsoft VSIX/MSI/CAB原始包能否在Medium新目录安全地重新提取；只使用匹配官方固定清单的原始包，不搬运已安装Low EXE。该路线尚未验证，不执行原`portable-msvc.py`，不自动接受其许可提示，也不把该第三方脚本当成Microsoft官方工具。
5. Microsoft标准Build Tools安装是备选，可能要求UAC/系统级Installer、共享运行库和注册信息变化，**超出当前零系统改动范围**，不得自动运行。若独立包路线无法可靠完成，再集中提出具体安装影响及单独授权，不能把构建器提权当成修复成功。
6. 后续需一次批准的包准备范围仅限官方固定工具包来源核验、必要的准确包下载与暂存；不安装/执行包，不改原目录ACL/MIC、Owner、DPAPI、SID、数据库或生产依赖。实际工具部署及构建由负责人Medium会话按固化流程进行。包版本、摘要、大小或许可条件无法确定时，保留BLOCKED，不以估算数据申请静默安装。

官方资料：

- [Rust官方安装渠道](https://rust-lang.org/install)与[MSVC前置要求](https://rust-lang.github.io/rustup/installation/windows-msvc.html)。
- [Tauri Windows前置要求](https://v2.tauri.app/start/prerequisites/)。本阶段只准备候选，不因文档提到WebView2就自动安装或启动桌面程序。
- [Microsoft Build Tools组件表](https://learn.microsoft.com/en-us/visualstudio/install/workload-component-id-vs-build-tools?view=vs-2022)与[离线布局说明](https://learn.microsoft.com/en-us/visualstudio/install/create-an-offline-installation-of-visual-studio?view=vs-2022)。不能将标准安装的权限要求省略成一条普通用户无副作用命令。

本轮官方文档查询可用；Rust固定manifest通过网页工具无法取得，系统Python只读HTTPS尝试被当前Codex网络策略拒绝（WinError10013，尚未得到HTTP响应），**不是官方404或版本不存在的证据**。不重复重试，不提权绕过；固定工具包真实性/大小仍待补齐，Release仍NOT RUN。

## 1. 已确认事实与不再重复的检查

- **人工环境验证 PASS**：负责人在 Windows PowerShell 5.1 执行 `whoami /groups | Select-String 'S-1-16-'`，截图显示 `Mandatory Label\Medium Mandatory Level`、`S-1-16-8192`。这是负责人原生终端的实际证据，不是 Codex 会话的结果；不再要求重复执行该命令。[截图存档](evidence/d22_medium_build/manual-medium-powershell.png)。
- Codex 原 Low 上下文不能据此被标记为 Medium，也不能代替负责人执行本地构建。Medium 会话成立不等于 Rust/MSVC/缓存已合格。
- 当前 `main` / `da99f8f4b417526aad25c5ca9f50497db986fe94`。本轮定向复核503份原/快照文件一致；未发现后续源码漂移。不重新冻结另一批源码。
- 保留旧 BLOCKED、未执行日志、503份快照和全部未提交成果。现在仍没有 Release EXE 和候选 SHA256。

## 2. 工具复用结论

| 对象 | 当前证据 | 处理 |
| --- | --- | --- |
| PowerShell 5.1 | 人工原生 Medium RID8192 已通过 | 复用该普通用户会话，不提权 |
| 系统 Node | `C:\Program Files\nodejs\node.exe`；前序版本 v24.16.0，摘要见原预检 | 优先复用；原生终端集中读取实际签名/标签及 npm 来源后决定，不将历史版本当本轮运行结果 |
| npm | 系统 package 元数据11.13.0 | 同时审查 npm.cmd、npm-cli.js及所属Node发行来源；只看 node.exe 不覆盖 npm 全部文件 |
| Rust/Cargo | 原 `.desktop-tools` 文件明确 Low；历史1.99.1；crate声明最低1.90 | 原工具不执行、不改标签；先查已安装的独立官方工具链 |
| MSVC / SDK | 原本地14.44.35207 / 10.0.26100.0文件 Low | 不执行；查询普通安装位置与 VS 实例元数据，优先复用已有官方安装 |
| Tauri CLI | lock/package记录2.12.3；原 node_modules wrapper/native binding Low | 不执行原安装；在新目录由固定锁和核验后的离线包重建，不复制原 Low `.node`/EXE充当可信工具 |
| Cargo/npm缓存 | 原记录413个Cargo包（含本项目）、137个npm条目（含根）；本轮已做归档字节核验，见下文 | 部分缓存已有固定摘要证据；不等于工具可执行或目标闭包通过 |

本轮首次静态核验[离线缓存数据](evidence/d22_medium_build/offline-cache-data.json)：412个Cargo registry锁条目中，271个归档SHA256匹配、141个归档未找到、0个已找到归档摘要不匹配。**这是全平台清单，不是141个Windows必需缺包**；需要合格Cargo识别实际目标闭包后才能提出准确补包范围。136个npm非根锁条目中76个SRI匹配；其余60个OS/CPU限制不适用Windows x64，未发现适用Windows x64或不限定平台的条目缺少SRI匹配归档。该结果仅证明已有缓存字节，不证明离线安装/Hook执行、索引数据或工具链闭包通过。所有核验只读，没有执行npm/Cargo或旧安装树。

Codex可见的几个常规系统Rust/VS位置未检出替代工具，**不代表负责人Medium终端也没有工具**。本轮不重复搜全电脑，不安排安装。若没有合格替代品，集中形成准确版本、官方URL、安装范围、大小、哈希/签名验证和回退方案后再取得下载/安装批准；目前不编造这些未知值。

## 3. 已执行的只读查询（留作记录，无需重跑）

下面保留负责人已在**截图中确认的普通 Medium PowerShell**执行的整块命令。无需再次粘贴；不把历史操作文字作为新操作要求。该命令不用管理员身份、不运行项目脚本、不重复完整性验收、不执行任何被查询的构建工具。

作用：读取候选文件路径、静态版本、SHA256、签名、文件/目录安全标签，以及缓存是否存在；最后输出一份JSON。**副作用：仅本会话内存变量；不新建目录/文件，不改ACL/MIC，不联网，不安装、不构建。** 不读取 `.npmrc`、Cargo credentials、私钥或凭据。`icacls`只用于查询，不带任何修改参数。遇到查询被拒绝保留错误，不提权。

```powershell
$D22Repo = 'D:\Thoma\Codex files\verdantrock-tech-app'
$D22Candidates = @("$PSHOME\powershell.exe", 'C:\Program Files\nodejs\node.exe',
  'C:\Program Files\nodejs\npm.cmd', 'C:\Program Files\nodejs\node_modules\npm\bin\npm-cli.js')
$D22Candidates += @(Get-Command node.exe,npm.cmd,rustc.exe,cargo.exe,cl.exe,link.exe,rc.exe -All -CommandType Application -ErrorAction SilentlyContinue | ForEach-Object { $_.Source })
$D22Patterns = @(
  "$env:USERPROFILE\.rustup\toolchains\*\bin\rustc.exe",
  "$env:USERPROFILE\.rustup\toolchains\*\bin\cargo.exe",
  "$env:ProgramFiles\Rust*\bin\rustc.exe",
  "$env:ProgramFiles\Rust*\bin\cargo.exe",
  "$env:ProgramFiles\Microsoft Visual Studio\*\*\VC\Tools\MSVC\*\bin\Hostx64\x64\cl.exe",
  "$env:ProgramFiles\Microsoft Visual Studio\*\*\VC\Tools\MSVC\*\bin\Hostx64\x64\link.exe",
  "${env:ProgramFiles(x86)}\Microsoft Visual Studio\*\*\VC\Tools\MSVC\*\bin\Hostx64\x64\cl.exe",
  "${env:ProgramFiles(x86)}\Microsoft Visual Studio\*\*\VC\Tools\MSVC\*\bin\Hostx64\x64\link.exe",
  "${env:ProgramFiles(x86)}\Windows Kits\10\bin\*\x64\rc.exe")
foreach ($D22Pattern in $D22Patterns) {
  $D22Candidates += @(Get-ChildItem -Path $D22Pattern -File -ErrorAction SilentlyContinue | ForEach-Object { $_.FullName })
}
$D22VS = @(Get-ChildItem -Path "$env:ProgramData\Microsoft\VisualStudio\Packages\_Instances\*\state.json" -File -ErrorAction SilentlyContinue | ForEach-Object {
  try { $v = Get-Content -LiteralPath $_.FullName -Raw | ConvertFrom-Json
    [pscustomobject]@{ installationPath=$v.installationPath; installationVersion=$v.installationVersion }
  } catch { [pscustomobject]@{ error=$_.Exception.Message } }
})
$D22Tools = @($D22Candidates | Where-Object { $_ } | Sort-Object -Unique | ForEach-Object {
  $p = $_
  try {
    $f = Get-Item -LiteralPath $p -ErrorAction Stop
    $sig = Get-AuthenticodeSignature -LiteralPath $p -ErrorAction Stop
    [pscustomobject]@{ path=$f.FullName; bytes=$f.Length
      sha256=(Get-FileHash -LiteralPath $p -Algorithm SHA256 -ErrorAction Stop).Hash.ToLowerInvariant()
      fileVersion=$f.VersionInfo.FileVersion; productVersion=$f.VersionInfo.ProductVersion
      signatureStatus=[string]$sig.Status; signerSubject=if ($sig.SignerCertificate) { $sig.SignerCertificate.Subject } else { $null }
      attributes=[string]$f.Attributes
      security=((& "$env:WINDIR\System32\icacls.exe" $p 2>&1 | Out-String) -replace 'S-1-5-21-[0-9-]+','[USER-SID]')
      parentSecurity=((& "$env:WINDIR\System32\icacls.exe" $f.DirectoryName 2>&1 | Out-String) -replace 'S-1-5-21-[0-9-]+','[USER-SID]') }
  } catch { [pscustomobject]@{ path=$p; queryError=$_.Exception.Message } }
})
$D22Locations = @($env:LOCALAPPDATA, "$env:LOCALAPPDATA\VerdantRockBuild", "$env:USERPROFILE\.cargo\registry",
  "$env:LOCALAPPDATA\npm-cache", "$D22Repo\.desktop-tools\cargo\registry", "$D22Repo\.desktop-tools\npm-cache")
$D22Dirs = @($D22Locations | ForEach-Object {
  $p = $_; $exists = Test-Path -LiteralPath $p -PathType Container
  [pscustomobject]@{ path=$p; exists=$exists; security=if ($exists) {
    ((& "$env:WINDIR\System32\icacls.exe" $p 2>&1 | Out-String) -replace 'S-1-5-21-[0-9-]+','[USER-SID]')
  } else { $null } }
})
[pscustomobject]@{ kind='D22_MEDIUM_READONLY_TOOL_DISCOVERY'; capturedAt=(Get-Date).ToString('o')
  powershell=$PSVersionTable.PSVersion.ToString(); humanMediumEvidence='ALREADY_ACCEPTED_RID8192'
  tools=$D22Tools; visualStudioInstances=$D22VS; directories=$D22Dirs
  toolsExecuted=$false; downloads=$false; installed=$false; buildExecuted=$false } | ConvertTo-Json -Depth 7
```

**本批输出已经通过四张截图返回，不要求补跑或重新导出。** 查询失败、NotSigned、没有显式Low、目录存在都不能自动算工具合格。本块只收集元数据，不会因发现工具便执行它们。没有证据证明另有自定义安装时，不再扩大查询范围或重做完整性/身份验收。

## 4. 合并执行的准备与构建流程

以下是完整执行顺序；**尚未执行**。第3节输出用于固化准确工具路径与缺包清单，在这些输入未确定前不要盲目运行下面的条件性命令。负责人尚未批准新增下载/安装或新安全描述符，不在本方案中默许这些动作。

### 4.1 独立目录与输入

- [ ] 建议目录：`$env:LOCALAPPDATA\VerdantRockBuild\D22\<时间戳>-<随机GUID>`。这是构建目录，不是D22运行目录，不含原数据库或封套。
- [ ] Medium会话检查父目录及所有实际路径段的DACL、MIC、重解析点；新目录须普通用户可写、Low不能写，不能仅凭路径认定合格。拒绝Low标签、链接回原Low目录、宽泛可篡改入口或无法读取的安全边界。若需调整描述符，先列出精确对象/差异/回退，不自行调整。
- [ ] 只在不存在的新目录创建 `inputs`、`npm-cache`、`cargo-home`、`target`、`logs`；任何同名冲突停止，不删除旧目录。
- [ ] 按原503条清单将 `snapshot_path` 的**字节数据**写入新文件；保留原始相对路径。逐项校验原文件、快照、新文件的SHA256及长度，检查路径越界、重解析点、遗漏/额外文件。记录源码的未提交状态，不以HEAD替代。
- [ ] 文件按新目录安全属性创建，不复制原SACL/DACL；复制后检查实际MIC。已冻结源码作为受审数据输入，复制本身不证明代码安全。不得复制原target/dist、数据库、Owner封套、`.venv`、凭据或整个node_modules。

此阶段仅产生新构建目录文件；原503条及其manifest保持不变。普通Release未包含D22-03尚待实现的运行布局防护，不能把构建通过当成可信运行资格通过。

### 4.2 工具及离线依赖一次性准入

- [ ] 固定通过审查的Node/npm、Rust/Cargo、MSVC、SDK实际路径及版本；核对官方发行/安装证据、签名或官方摘要、配套DLL/脚本/标准库及父目录安全边界。无签名不自动判恶意，也不自动放行。只执行来源与边界已接受的工具。
- [ ] 不能从旧Low目录加载 `.node`、DLL、EXE、工具脚本、Cargo配置或用户级插件；不通过把Low EXE复制到Medium目录来“洗白”来源。
- [ ] npm包按固定package-lock的SRI校验；向新缓存转移的只能是受校验的缓存数据。用现有npm离线重建依赖，不直接复用原Low安装树。检查Windows可选包（Tauri native binding、esbuild、Rollup等）完整且版本匹配。
- [ ] Cargo `.crate`逐一对应Cargo.lock的checksum，固定registry索引数据来源；只转移核验数据，不转移credentials/config/工具。若有git/path来源单独固化来源；不用新版锁重解依赖。检查平台标准库、build.rs、proc-macro与链接工具闭包。
- [ ] 缺少包或官方可信工具即停止一次，输出准确清单（版本、平台、官方来源、大小、哈希验证办法、影响范围）；不联网重试，不安装，不换版本绕过锁。
- [ ] 独立 `CARGO_HOME`、npm cache/config和目标目录。拒绝未知项目/用户全局配置、环境注入、原Low路径或危险Hook；不读取凭据文件。只有审查过的本地配置才能参与构建。

没有必要引入Python生产依赖来构建Tauri前端/EXE；不调用原`.venv`。当前生产PyArrow与依赖锁均不变。

### 4.3 原生离线构建命令模板

下列变量由第3节结果一次固化：`$D22Node`为合格node.exe，`$D22NpmCli`为合格npm-cli.js，`$D22RustBin`为合格Rust工具目录，`$D22Build`为新目录；MSVC/SDK环境由**合格官方安装**的对应开发者环境脚本设置，不能调用旧Low脚本。

```powershell
# 仅在目录、工具和缓存全部准入后，由已验证Medium会话执行。
$env:CARGO_HOME = Join-Path $D22Build 'cargo-home'
$env:CARGO_TARGET_DIR = Join-Path $D22Build 'target'
$env:CARGO_NET_OFFLINE = 'true'
$env:RUSTUP_AUTO_INSTALL = '0'
$env:npm_config_offline = 'true'
$env:npm_config_audit = 'false'
$env:npm_config_fund = 'false'
$env:npm_config_cache = Join-Path $D22Build 'npm-cache'
# PATH及npm配置须事先固化；不可包含原Low工具、未知wrapper或注入项。
Set-Location -LiteralPath (Join-Path $D22Build 'inputs\desktop')
& $D22Node $D22NpmCli ci --offline --ignore-scripts --no-audit --no-fund
if ($LASTEXITCODE -ne 0) { throw 'Offline npm closure incomplete; stop, no network retry' }
# 审查新安装树及原生binding的来源/标签后才能运行本地CLI。
& $D22Node '.\node_modules\@tauri-apps\cli\tauri.js' build --help
if ($LASTEXITCODE -ne 0) { throw 'Local Tauri CLI unavailable' }
# 以上help确认参数后；原beforeBuildCommand保留npm run build (tsc -b && vite build)。
& $D22Node '.\node_modules\@tauri-apps\cli\tauri.js' build --no-bundle --features custom-protocol -- --locked --offline
if ($LASTEXITCODE -ne 0) { throw 'Release build failed; preserve first log' }
```

执行时日志保存到新目录 `logs`，记录实际命令/退出码/工具版本/环境白名单/前后锁摘要。模板不是可跳过前置检查的一键脚本。npm忽略安装脚本后若esbuild等确实需要初始化，先审查具体官方本地脚本及离线行为，不整体打开所有postinstall。

**网络约束：**Cargo/npm离线参数仅约束相应包管理器，不证明任意构建Hook不能联网。正式构建须在负责人确认的离线网络条件下执行（可由本人手动断开网络连接），不自动改防火墙/适配器/安全策略；Hook仍须审阅，不具备离线保证则不开始。公开工具资料查询/任何新增下载另有批准范围，不夹带到构建中。

### 4.4 EXE验收与停止

预期产物：`<新构建目录>\target\release\verdantrock-desktop.exe`，以Cargo/Tauri实际输出为准。**不启动EXE。**

```powershell
$D22Exe = Join-Path $D22Build 'target\release\verdantrock-desktop.exe'
if (-not (Test-Path -LiteralPath $D22Exe -PathType Leaf)) { throw 'No Release EXE' }
Get-Item -LiteralPath $D22Exe | Select-Object FullName,Length,LastWriteTimeUtc
Get-FileHash -LiteralPath $D22Exe -Algorithm SHA256
& "$env:WINDIR\System32\certutil.exe" -hashfile $D22Exe SHA256
Get-AuthenticodeSignature -LiteralPath $D22Exe | Select-Object Status,StatusMessage
& "$env:WINDIR\System32\icacls.exe" $D22Exe
```

- [ ] 两种完整SHA结果须一致，不能用预期/旧Debug摘要代替。
- [ ] 静态检查PE架构、导入DLL/外部引用，结合实际日志核实Release profile、custom-protocol与打包资源；路径叫release、HTTP200或字符串存在不能单独证明特性。
- [ ] 记录运行时依赖，候选未签名如实记录；不将文件签名等同Owner绑定。
- [ ] 首次失败日志保留，复测使用新日志；首次构建成功后再决定是否有必要做第二份独立快照，未经第二次构建不宣称可重复构建。
- [ ] 复核503条原输入、原target/dist、七库、Host、Git；原库不连接、不启动服务。
- [ ] 提交实际EXE路径、大小/SHA、工具与依赖清单、构建日志、PE/安全属性结果后停止；不部署、不重绑、不启动D22。

## 5. 本轮结果、风险和需要本人操作的范围

| 检查层次 | 本轮状态 |
| --- | --- |
| 原生普通用户PowerShell Medium | **PASS（人工截图及声明）**，不要求复验 |
| 503份源码与快照连续性 | PASS，定向摘要复核 |
| 原D22七库与Host文件保护 | PASS，定向摘要核对；未重新解密或认证 |
| 原生工具查询 | PASS（负责人截图）；第3节已完成，无需重复 |
| Rust/MSVC/SDK合格工具链准备 | BLOCKED；本批未检出合格替代，固定包来源/大小及准备授权尚未齐备 |
| 新构建目录及合格工具准备 | NOT RUN |
| Tauri Release/custom-protocol/EXE/SHA | NOT RUN，尚无产物 |
| Owner绑定、可信运行、身份验证、生产业务 | NOT RUN，未获本轮实施授权 |

**目前不需要本人再执行第3节或RID查询，也不需要重新提供JSON。** 下一步应一次性补齐固定工具包来源、准确大小及准备范围，取得必要的下载/准备授权；标准MSVC安装如需UAC或系统改动须单独明确，不默认批准。不索取密码/PIN/Token，不制造“当前整台Windows不能构建”的结论。

后续构建准备必须保持原Owner、DPAPI、SID、七库、原开发目录标签和DEV_LOCAL不变。没有原生工具结果时，不能安全地臆造工具路径或宣称已经可以完成离线编译。
