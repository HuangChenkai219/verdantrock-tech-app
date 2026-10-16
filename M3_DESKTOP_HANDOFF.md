# M3｜桌面客户端接入资料

日期：2026-10-15。Tauri 2 + React + TypeScript 可开始隔离 API 联调；本任务未开发客户端，最终桌面框架仍待跨平台验证。

## 1. 可复用资料

- 契约：M3_API_CONTRACT.md。
- OpenAPI：docs/api/lead-http.v1.openapi.json（对象模型在 components.schemas）。
- 身份/角色/来源：M3_SECURITY_REPORT.md。
- 运行证据/上线边界：M3_ACCEPTANCE_REPORT.md。
- 既有应用语义：M1_CONTRACT_SPEC.md、M2_CONTRACT_SPEC.md。

客户端只访问 API，不导入 Python 模块、不打开 SQLite、不持有 Provider 密钥、不运行采集子进程或签发授权。

## 2. Windows PowerShell 本机流程

在项目根目录执行。下面创建全新的隔离目录，旧目录存在会拒绝；不要删除旧执行标记来重试。所有开发会话仅用于该隔离环境。

```powershell
Set-Location 'D:\Thoma\Codex files\verdantrock-tech-app'
$m3Dir = Join-Path (Get-Location) ('data\test_tmp\m3_desktop_' + [guid]::NewGuid().ToString())
.\.venv\Scripts\python.exe scripts/m3_prepare_local.py --directory $m3Dir
# 复制输出中的 directory 路径用于第二个终端，不输出 dev-sessions.json 内容。
.\.venv\Scripts\python.exe -m verdantrock_leads.api serve --settings "$m3Dir\settings.json" --identities "$m3Dir\identities.json"
```

服务前台保持运行，Ctrl+C 优雅关闭 API；不会自动启动 Worker 或每日调度。

第二个本机 PowerShell 终端：

```powershell
Set-Location 'D:\Thoma\Codex files\verdantrock-tech-app'
$m3Dir = '填写上一步新建的隔离目录绝对路径'
$m3Session = Get-Content -LiteralPath "$m3Dir\dev-sessions.json" -Raw | ConvertFrom-Json
$m3Headers = @{ Authorization = 'Bearer ' + $m3Session.tokens.admin }
$m3Base = 'http://127.0.0.1:8765'
Invoke-RestMethod "$m3Base/v1/health"
Invoke-RestMethod "$m3Base/v1/session" -Headers $m3Headers
Invoke-RestMethod "$m3Base/v1/leads?country_code=SG&limit=20" -Headers $m3Headers
Invoke-RestMethod "$m3Base/v1/map/places" -Headers $m3Headers
Invoke-RestMethod "$m3Base/v1/worker/plans" -Headers $m3Headers

$m3Command = @{
  Authorization = $m3Headers.Authorization
  'Idempotency-Key' = [guid]::NewGuid().ToString()
}
$m3Body = Get-Content -LiteralPath "$m3Dir\example-plan.json" -Raw
$m3Plan = Invoke-RestMethod "$m3Base/v1/worker/plans" -Method Post -Headers $m3Command -ContentType 'application/json' -Body $m3Body
$m3Plan.data
# 新计划默认 disabled。未装配隔离授权时，即使排队也不会通过 Worker 授权门禁。
```

不要打印 `$m3Session`、Authorization Header 或会话文件内容；不要把会话文件加入 Git、前端源码或共享聊天。会话过期后重新准备新的隔离环境即可，不更改正式凭据。示例固定端口冲突时，在 prepare 的 `--port` 指定另一回环端口并同步客户端地址。

默认锁定模式可直接启动：

```powershell
.\.venv\Scripts\python.exe -m verdantrock_leads.api serve
# health/OpenAPI 可访问；所有受保护业务返回 production_identity_unconfigured。
```

## 3. 客户端请求模式

```typescript
// developmentSession 来自隔离联调会话；不是生产登录方案，不硬编码。
const response = await fetch(`${baseUrl}/v1/leads?country_code=SG&limit=20`, {
  headers: { Authorization: `Bearer ${developmentSession}` },
  cache: "no-store",
});
const envelope = await response.json();
if (!response.ok) throw new Error(envelope.error.code);
const page = envelope.data;
```

Tauri 优先通过受控原生 HTTP 调用验证；当前 API 不开放 WebView Origin 的 CORS，不能为了联调设置 `*`。如后续选择浏览器直连，应在桌面任务中核实精确 Origin、认证及部署配置。

复核和任务修改先读 ETag/revision，再携带 Idempotency-Key + If-Match。遇到传输失败不自动创建新键；重发完全相同命令可读取原回执。409 提示刷新和人工确认，不能自动用新修订覆盖。202 显示“已排队”，继续查询 run 状态；cancel_requested 显示“正在取消”。waiting、partial、needs_reconciliation 不显示为成功完成。

## 4. 地图与权限 UI

根据 allowed_fields、blocked_fields、map_display 渲染；geometry=null 时显示“位置未知或尚未获准显示”，不通过公司地址文本或随机坐标造点。区分登记主体、地点、疑似设施、已确认设施和销售客户。

当前 OSM 地图字段阻断，保留署名/许可说明；不能绕过 API 调用 Google/OSM 抓取页面、从审计材料补地图或把查询结果作为销售导出。独立销售导出仍以原 M1 门禁为准。

## 5. M4 前需要解决

1. 选择并接入正式员工身份服务，定义部门/客户范围及离职撤销；生产模式通过独立安全验收后才开放。
2. 取得地图来源 HTTP/显示/跨来源使用权与真实点位证据；SG OSM 尚未准入，不作为来源无关客户端结构开发的绝对阻碍。
3. Worker 真实 Provider 接线、正式常设授权和版本/预算端到端验收；当前 isolated_only 不解除。
4. 在获批环境验收共享数据运行和客户端跨平台通信，服务器位置/OS/厂商继续 Undecided。

本次交付可用于客户端契约生成、列表/详情/复核/任务等隔离联调，不能作为正式员工系统或生产每日采集上线批准。
