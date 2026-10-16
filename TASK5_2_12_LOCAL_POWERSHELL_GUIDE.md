# 任务5.2.12｜本机PowerShell操作指南（当前仅准备，待明确批准）

日期：2026-10-15（Asia/Singapore）。

**当前没有B/A/C真实批次执行授权。先审阅本指南及执行计划，再在聊天中明确批准。第3节真实执行命令块现在不要运行。** Task5.2.11的B Metadata成功不构成新批次授权；不得重跑它或消费旧任务剩余额度。

## 1. 执行环境与文件

从Windows开始菜单独立打开Windows Terminal/PowerShell，或Win+R输入 powershell.exe -NoProfile。不要从Codex集成终端再派生进程来绕过禁网。项目：D:\Thoma\Codex files\verdantrock-tech-app；直接使用.venv/Scripts/python.exe，不依赖激活脚本，不安装依赖、不改API Key。

本机进程须由公司/设备策略明确允许 api-production.data.gov.sg 和 api-open.data.gov.sg 的出站HTTPS，以及官方Poll签发、现有校验器允许的文件来源。只访问已批准的3个Dataset及官方授权下载URL。TLS始终开启，禁网标志或未知代理/CA政策时停止，不删除环境变量、不禁用TLS、不换出口。若下载源不符合现有白名单则失败关闭，不能为完成任务放宽。

Codex当前仍受限。新独立终端没有禁网标志只意味着未发现该声明，不自动代表合法网络权限；第3节需要另行人工确认。现有传输trust_env=False；发现必须使用的环境代理/自定义CA时入口阻断，不要删除配置，应停止评审。

所有命令在项目根目录执行。单次Metadata真实回执位于data/diagnostics/task5_2_11/，本指南不修改、重放或重新签发这些记录。

## 2. 当前允许执行的纯离线检查

~~~powershell
Set-Location -LiteralPath 'D:\Thoma\Codex files\verdantrock-tech-app'
$batchPython = Join-Path (Get-Location).Path '.venv\Scripts\python.exe'
$batchScript = 'scripts\task5_2_12_batch_trial.py'
if (-not (Test-Path -LiteralPath $batchPython -PathType Leaf)) {
    throw '虚拟环境不存在，停止。'
}

# 仅显示3个固定任务、Hash、九字段和预算，不创建授权或正式任务。
& $batchPython $batchScript plan

# 只读检查3库、历史数据、来源目录、RightsGrant、测试证据及网络声明。
& $batchPython $batchScript preflight
# 退出码2时检查显示的原因；prohibited必须停止，不能调整限制变量。

# 只读查看是否已有本任务准备/执行记录；没有时prepared=false、actual_requests=0。
& $batchPython $batchScript verify
~~~

这三个阶段不备份、不迁移、不写正式数据库、不发HTTP。preflight的offline_ready只代表本地检查通过；network_permission=unconfirmed仍需人工确认。完整测试证据必须是data/diagnostics/task5_2_12_tests.xml，至少524项且0失败/错误；本轮已运行完整回归，详情见验收报告。任何源码/配置进一步变化都应先重新检查测试，不能以旧测试文件证明新代码正确。

PowerShell5.1不要用ConvertFrom-Json解析完整环境JSON（HTTP_PROXY/http_proxy等大小写同名键会冲突）；看程序输出和退出码即可。无需用curl/ping/DNS探测增加外部请求。

## 3. 仅在收到新的明确批准后执行（本轮不执行）

新的批准应明确包含：三个固定组合、18次总HTTP、6次总Poll/每任务2次、每文件2MiB/总6MiB、每任务20行/总60行，以及符合RightsGrant的活跃企业暂存和复核。本节两个确认短语是操作人对已存在批准和合法环境的确认，**不会创造或替代尚未给予的批准**。

下面整体命令块最多运行一次。prepare会先备份三库，然后生成新UUID授权、执行ID和业务Hash，在任务库登记新version_batch；不会发送HTTP或运行迁移。execute才开始最多18次HTTP的真实工作。不要使用task5_2_9_version_trial.py或task5_2_11_metadata_trial.py作为本批次入口。

~~~powershell
& {
    $ErrorActionPreference = 'Stop'
    Set-Location -LiteralPath 'D:\Thoma\Codex files\verdantrock-tech-app'
    $batchPython = Join-Path (Get-Location).Path '.venv\Scripts\python.exe'
    $batchScript = 'scripts\task5_2_12_batch_trial.py'
    if (-not (Test-Path -LiteralPath $batchPython -PathType Leaf)) {
        throw '项目虚拟环境不存在，停止。'
    }

    & $batchPython $batchScript preflight
    if ($LASTEXITCODE -ne 0) {
        throw '离线/环境预检未通过；停止，不创建或消费授权。'
    }

    $batchOwner = Read-Host '只有已收到负责人本批次明确批准，才输入 OWNER-APPROVED-ACRA-BAC-18'
    if ($batchOwner -cne 'OWNER-APPROVED-ACRA-BAC-18') {
        Write-Host '批准未确认，停止。'
        return
    }
    $batchNetwork = Read-Host '只有此独立本机终端已获准出站HTTPS，才输入 PERMITTED-HTTPS-ENVIRONMENT'
    if ($batchNetwork -cne 'PERMITTED-HTTPS-ENVIRONMENT') {
        Write-Host '执行环境权限未确认，停止。'
        return
    }

    # 新建本批次授权和执行ID、3库备份；不重用任何旧标记。
    & $batchPython $batchScript prepare --batch-authorized --environment-authorized
    if ($LASTEXITCODE -ne 0) {
        throw '准备失败或已有记录；停止，不删除baseline/claim/授权，不重复prepare。'
    }

    try {
        # 唯一网络阶段；原子配额账本覆盖全部Metadata、Initiate、Poll和CSV。
        & $batchPython $batchScript execute --batch-authorized --environment-authorized
        $batchExecuteExit = $LASTEXITCODE
        Write-Host ('真实执行退出码：' + $batchExecuteExit)
    }
    finally {
        # 只读核验，无网络，不创建第二次授权或重跑批次。
        & $batchPython $batchScript verify
    }
    Write-Host '本次结束；不重复execute。请保留结果和标记，回传安全统计。'
}
~~~

如果prepare已经成功但终端在execute前关闭，不要重复整块命令。先运行第2节verify并回传状态；确认授权未消费、范围/配置/历史未变化及环境合法后，再决定是否仅执行原来的execute。已claimed时绝不再次执行。

## 4. 新记录与保护

预计新文件：

- data/diagnostics/task5_2_12_baseline.json：历史行哈希、候选身份/人工判断指纹、新授权、备份路径；不是原始企业CSV。
- data/authorizations/acra_batch_task5_2_12_<UUID>.json：独立正式批次授权，18次含首次Metadata；不要编辑。
- data/diagnostics/task5_2_12_claimed.json：一次性执行标记；即使异常或无HTTP响应也不删除。
- data/diagnostics/task5_2_12_result.json：安全调用统计、版本快照、Scope Hash、各任务结果及本地去重重放计数。
- data/diagnostics/task5_2_12_integrity.json：执行结束时完整性核对。
- data/acra_tasks.sqlite3：新增授权、调用、快照、任务及合法观察；data/leads.sqlite3只允许合规ACRA暂存/来源观察/复核变化，不能改变既有正式企业和人工判断；OSM库保持不变。

现有acra_batch0002不迁移。备份采用既有SQLite backup机制，不复原旧库取得余额。所有历史Task5.2.9、10、11、旧Scope Hash及授权永久保留。Task11回执和Accepted架构文档也纳入未来运行的保护清单。

首次B/A/C各1次Metadata计入18次额度，验证当前结构和版本后才生成稳定jobID并锁定Scope Hash；下载前每分片再次检查，漂移即停。旧B版本不会直接绑定到新任务。

## 5. 结束、失败、中断和等待

| 结果 | 操作 |
|---|---|
| completed | 查看每个任务status、行数、UEN和暂存统计；不能仅以总体phase判断完整覆盖 |
| partial | 最多处理20行；保留截断标记，不提高上限、不把样本当全国总数 |
| waiting | 两次Poll仍未就绪；保留原Initiate身份，其他独立任务可按原预算继续；结束后不额外Poll |
| 4xx/5xx/网络错误 | 保留安全HTTP/异常类别，无响应与返回0企业分开；不重试、不改参数 |
| 中断、uncertain_initiation、没有结果文件 | 仅运行verify检查已预留请求；不能认为没发出，不删除claim或更换ID |
| version/schema/rights/URL/字节超限 | 停止，保留已完成结果，报告差异；不降级为全量CSV或关闭校验 |

需要恢复时，先提交当前version_batch/job状态、Initiate时间、已消耗HTTP/Poll及剩余字节/行额度；等待新的最小恢复授权。此入口不提供自动resume，也不允许通过重跑prepare把既有任务变成新任务。不要手动更改失败、waiting、partial或skip_unchanged状态。

## 6. 回传与正式验收

在修改任何报告前先完成只读verify，以免报告改动触发保护检查。回传verify的安全统计、result.json、integrity.json（如存在），不提供.env、密钥、原始企业CSV、签名下载URL或未脱敏异常。

关注每任务HTTP/Poll/CSV字节、真实行数、有效UEN、活跃/非活跃、新增/已有候选、多行业关联、复核和partial/waiting。未取得的指标保持unknown，不用HTTP200或SSIC代码确认工厂/生产/销售资格。

本指南当前仅供审阅。获批前不执行第3节；获批后的规定批次结束也立即停止，不开展其他分片/行业、全国扫描、每日调度、云部署、桌面或泛微同步。
