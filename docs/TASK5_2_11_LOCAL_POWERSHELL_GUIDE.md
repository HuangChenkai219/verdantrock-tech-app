# 任务5.2.11｜用户本机 PowerShell 单次 Metadata 操作指南

日期：2026-10-15（Asia/Singapore）。只授权一次 ACRA B Metadata GET；不下载企业数据。

## 1. 从独立、本机、获准联网的终端开始

从 Windows 开始菜单打开 Windows Terminal / PowerShell，或 Win+R 输入 powershell.exe -NoProfile。**不要从 Codex 集成终端启动另一个终端来规避限制。** 本文没有替您确认本机网络权限；执行者须确认公司/设备策略允许本进程对 api-production.data.gov.sg 出站 HTTPS（443）。

当前 Codex 的 Python 和其 Windows PowerShell 子进程均有 CODEX_SANDBOX_NETWORK_DISABLED=1，不能在其中执行真实请求。即使新终端仍有该标志，也必须停止，不删除、清空或覆盖它，不设置任何“解除禁网”变量，不关闭 TLS，不更换网络出口。不需要管理员权限，不安装依赖，不读取或输入 API Key。

缺少禁网标志仅表示未发现该声明，**不等于已经获准联网**。先确认独立终端的合法网络权限，再在下方输入确认短语。若有公司必需的代理/自定义 CA，保持其配置，停止并提供不含凭据的存在状态供检查；现有入口会在请求前阻断这种未评审配置，不能通过删除它们取得连接。

## 2. 完整可复制命令（最多执行一遍）

以下命令兼容 Windows PowerShell 5.1 和 PowerShell 7。不需要 Activate.ps1；直接使用项目虚拟环境。预检完全离线；禁网时以退出码2停止。JSON仅显示，不使用 PowerShell 5.1 的 ConvertFrom-Json（代理变量有大小写同名键）。

~~~powershell
& {
    $ErrorActionPreference = 'Stop'
    Set-Location -LiteralPath 'D:\Thoma\Codex files\verdantrock-tech-app'
    $trialPython = Join-Path (Get-Location).Path '.venv\Scripts\python.exe'
    $trialScript = 'scripts\task5_2_11_metadata_trial.py'
    if (-not (Test-Path -LiteralPath $trialPython -PathType Leaf)) {
        throw '项目虚拟环境不存在；停止，不改用其他 Python。'
    }

    # 纯离线；出现 prohibited 必须停止，不修改环境限制。
    & $trialPython $trialScript preflight
    if ($LASTEXITCODE -ne 0) {
        throw '预检拒绝或失败；没有进入真实请求。请保留输出并停止。'
    }

    $trialApproval = Read-Host '仅在此独立本机终端已获准出站HTTPS时，输入 ALLOW-ONE-B-METADATA'
    if ($trialApproval -cne 'ALLOW-ONE-B-METADATA') {
        Write-Host '未确认执行环境权限；停止，未创建或消费授权。'
        return
    }

    # 新任务5.2.11授权/执行/请求ID；不读取5.2.9或5.2.10授权。
    & $trialPython $trialScript prepare
    if ($LASTEXITCODE -ne 0) {
        throw '不能新建授权计划；停止。不得删除已有文件或重复创建ID。'
    }

    # 唯一可能发出HTTP的步骤：最多一次GET，无重试/翻页/其他API。
    & $trialPython $trialScript execute --environment-authorized
    $trialExecuteExit = $LASTEXITCODE

    # 只读本地回执，无网络。
    & $trialPython $trialScript verify
    Write-Host ('执行退出码：' + $trialExecuteExit + '。本次结束，不重新执行 execute。')
    Write-Host '请保留 data\diagnostics\task5_2_11 下的文件，不删除claim或调用记录。'
}
~~~

**准备计划和实际执行之间不要停留超过24小时。** 计划过期、已存在、claimed或发生本地写入异常时停止，不手改时间、不删除文件、不换目录或ID绕过保护，先回传安全结果。prepare被拒绝不证明历史请求为0；用只读verify核对。无需再次使用旧任务入口。

若请求过程被取消、终端关闭或结果文件未生成，也不能重试；持久化call可能已预留一次尝试，claimed之后的剩余额度不重新开放。

## 3. 预期范围与记录

- 固定 GET：https://api-production.data.gov.sg/v2/public/api/datasets/d_3a3807c023c61ddfba947dc069eb53f2/metadata。
- 新记录固定写到项目 data/diagnostics/task5_2_11/，不可通过CLI改输出目录。prepare创建 authorization_plan.json（新独立authorization_id、execution_id、operation_id、request_id，24小时有效）。
- 获准且通过执行检查后，HTTP前持久化 claimed.json、authorization.json、execution.json、call.json；结束后 result.json。不写正式SQLite、OSM或ACRA任务数据库。
- 最大1次尝试，65,536响应字节，连接/读取超时10/20秒，TLS开启，无跳转、无自动重试，费用预计US$0。超限/失败即停止。
- 当前Codex没有创建本任务的正式计划/claim/call；由上面的prepare在用户确认的环境中生成全新记录。Task5.2.10未执行计划仍完整保留。

## 4. 判断结果并回传

HTTP200本身不够；result中必须同时满足：

- actual_requests=1，http_status=200，synthetic=false；
- status=metadata_validated，metadata_connectivity_passed=true；
- evidence.dataset_id 为上述B分片；source_version有真实时间；necessary_field_count=9；
- evidence.fields含9个必要映射，未知字段类型保留null；elapsed_seconds/response_bytes记录实际消耗。

这只证明Metadata连通性与结构，不能证明企业CSV采集、SSIC过滤或销售客户质量通过。

失败时保留http_status、error_code及diagnostic.category/stage/evidence：有HTTP的错误与DNS/代理/TCP/TLS/连接或读取超时/unknown分别处理。网络失败不能解释为企业0条。无结果或actual_requests=null表示证据不足，不能按“没有请求”再发一次。

请将**程序输出的安全结果**及本次 result.json、call.json（若存在）交回本聊天用于更新验收报告；不要发送.env、API Key、代理凭据、完整环境变量或原始响应。此入口只保存白名单元数据和安全统计，不保存企业地点资料。

任何结果之后均立即停止；不运行任务5.2.9、不发起Initiate/Poll/CSV、不执行其他分片。只有后续用户明确批准的新采集任务，才可恢复B/A/C流程。
