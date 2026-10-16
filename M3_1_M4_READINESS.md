# M3.1 → M4 准备情况

日期：2026-10-16。这里只交接，不启动 M4。

## 已可复用

- `lead-http.v1` 加法扩展至 55 路径/63 操作；旧 lead-collection.v1、lead-worker.v1 与 MapPlace 保留。
- 受管员工 Principal 继续进入原 M1 复核及 M2 命令；actor 不由客户端指定。
- 员工/角色、资料偏好、七类配置 Schema、版本/幂等、导出作业、审批历史、本地通知接口可供未来设置页面直接对接。
- 完成的独立进程本机 API 演示和隔离测试可用于 M4 联测基础；不能算作生产身份或真实地图试点验收。

## 正式业务使用的真正阻塞项

| 项目 | 当前状态 | 最小后续工作 |
|---|---|---|
| 公司身份提供方 | Undecided，production fail-closed | 用户选定企业身份方案；成熟 OIDC 集成、员工生命周期、MFA/恢复、撤销及真实身份联调 |
| 正式运行初始化 | 管理库目前仅隔离初始化 | 明确公司控制的唯一后台及数据路径；批准正式初始化、备份/权限/运维方案，不预定部署位置 |
| 新配置发布 | 已保存，不改 YAML/Router/旧计划 | 正式准入后，将批准的配置修订编译为计划快照；复核能力/许可/授权/Scope Hash；不能原地扩大旧授权 |
| Standing Authorization | 有审批工作流，无可消费正式授权 | 复用唯一 Worker/Provider 权威；签发及在途撤销、对账、有界真实运行另行授权 |
| 新加坡地图真实数据 | M1.3.1 conditional，仍缺官方精确资产/许可核验和独立授权 | 沿用其硬传输预算入口，不另建引擎；取得独立真实地图试点证据 |
| 跨来源真实企业地点关系 | 尚无独立证据确认 | 合法地图数据 + ACRA 候选 + 独立业务证据；保持 unknown，不按相似名称自动确认 |

来源无关的 M4 联测可以在后续明确批准后使用隔离认证/模拟 Provider 继续；正式员工和联网生产运行则必须完成上述准入。不能因为新增管理 API 就宣布 M1–M4 已全部通过真实业务验收。

## 尚未包含的生产能力

没有生产 OIDC client、公众注册、多租户、密码账户系统、外部通知推送、长期导出缓存、自动发布配置、正式授权自动签发或真实调度。

本地通知已有应用钩子及查询/已读；持续消费 Worker/审批事件产生通知仍待按实际需要接线。导出为 <=100 条的有界作业，未开发大量后台导出。部门/客户分配不在本轮实现范围。

## 本机隔离操作

以下在项目根目录执行，均禁止外部请求，不操作正式业务库：

```powershell
# 独立进程闭环；随机创建新的隔离目录，不恢复旧授权或额度
.\.venv\Scripts\python.exe scripts\m3_1_local.py demo

# 人工接口联调（新目录名必须尚不存在）
$trialDir = Join-Path (Get-Location) ('data\test_tmp\m3_1_manual_' + [guid]::NewGuid())
.\.venv\Scripts\python.exe scripts\m3_1_local.py prepare --directory "$trialDir" --port 8765
.\.venv\Scripts\python.exe scripts\m3_1_local.py serve --directory "$trialDir"
```

在另一个 PowerShell 中读取该隔离目录的 `fixture-login.json`，只在内存选择一个 role 对应的一次性 code：先 POST `http://127.0.0.1:8765/v1/auth/login` 的空 JSON，再将返回 state 与该 code 传给 `/v1/auth/callback`，把 access_token 仅保留在内存，用 Bearer 调用 `/v1/me`。不要打印/提交凭证。

fixture code 注册后 5 分钟有效、消费一次；准备文件最多 8 小时可用于启动。它不是员工密码或真实 IdP。不要通过重启 fixture 服务绕过正式授权；服务不具有任何真实来源执行权限。原 `dev-sessions.json` 是旧隔离工具兼容文件，管理模式不接受其中 token。

按 Ctrl+C 停止 API；本轮不会自启任何正式 Worker。所有演示目录受既有 data/ ignore 保护，不应加入 Git。不要将这些测试身份用于部署。

## 下一步建议

先审阅本轮接口及验收证据；明确公司身份提供方最小决策。随后由用户选择批准 M4 隔离联合验收或一项精确有界的真实来源试点。物理后台部署、正式调度与桌面开发顺序仍由用户决定。
