# M2 → M3｜调用与本地运行指南

日期：2026-10-15。M3尚未启动，无HTTP服务、客户端、部署或正式自动采集。

## 1. 最简单的可运行演示

在现有项目根目录PowerShell执行：

```powershell
Set-Location -LiteralPath 'D:\Thoma\Codex files\verdantrock-tech-app'
.\.venv\Scripts\python.exe scripts/m2_offline_demo.py
```

约半分钟，使用现有虚拟环境；每次显式演示新建隔离case。它创建每日计划，等待真实到期时间，由独立进程读取已有SG登记候选；第二次观察skip_unchanged。再终止一个合成任务进程，等待短租约过期，重启恢复。没有HTTP，不修改三份正式库，不增加客户/审核/正式授权。合成执行ID不是规避任何历史网络额度。

输出提供隔离数据库路径和diagnostics证据路径对应的demonstration_id；测试库与日志保留，不删除标记重跑旧网络任务。

## 2. 独立Worker与管理命令

以下路径替换成演示输出的isolated_database；**不要填三份正式数据库路径**。

```powershell
$WorkerDb = '替换为演示输出的worker.sqlite3绝对路径'
.\.venv\Scripts\python.exe -m verdantrock_leads.worker --database $WorkerDb plans
.\.venv\Scripts\python.exe -m verdantrock_leads.worker --database $WorkerDb history
.\.venv\Scripts\python.exe -m verdantrock_leads.worker --database $WorkerDb budget
.\.venv\Scripts\python.exe -m verdantrock_leads.worker --database $WorkerDb logs
.\.venv\Scripts\python.exe -m verdantrock_leads.worker --database $WorkerDb serve --poll-seconds 0.5
```

`serve`持续运行直到Ctrl+C/SIGTERM；本机开着此后台进程即可，与桌面生命周期无关。不是Windows服务或macOS launchd安装程序，不表示进程/主机关闭后仍能运行。正式常驻主机/服务管理以后另定。

```powershell
.\.venv\Scripts\python.exe -m verdantrock_leads.worker --database $WorkerDb pause --id 'plan_id'
.\.venv\Scripts\python.exe -m verdantrock_leads.worker --database $WorkerDb enable --id 'plan_id'
.\.venv\Scripts\python.exe -m verdantrock_leads.worker --database $WorkerDb trigger --plan 'plan_id' --operation 'stable-manual-command-001'
.\.venv\Scripts\python.exe -m verdantrock_leads.worker --database $WorkerDb run --id 'execution_id'
.\.venv\Scripts\python.exe -m verdantrock_leads.worker --database $WorkerDb cancel --id 'execution_id'
.\.venv\Scripts\python.exe -m verdantrock_leads.worker --database $WorkerDb resume --id 'waiting_execution_id'
```

新隔离库用init；create --json TaskSpec.json [--enabled]；update --id ... --revision ... --json ...；authorize-fixture --json StandingAuthorization.json；bind --plan ... --authorization ...；authorization/revoke --id ...。这些命令只操作隔离权威，参数Schema见M2_CONTRACT_SPEC。测试授权模板/生成见演示脚本，不提供把真实来源unknown改成permitted的模板。

重放同一trigger operation返回同一run；不可用新operation_id当作失败重试规避频率/预算。waiting恢复需要当前授权仍有效且无不确定请求；failed/blocked/needs_reconciliation不允许通用resume。绝对deadline不因暂停/恢复增加，过期必须报告并按新批准的任务处理，不能重置旧标记。

## 3. M3应用调用边界

M3组合根持有一个WorkerService，控制器调用其公开计划、状态、历史、授权、预算和日志接口，不直接SQL，不实例化第二个可消费同一授权的数据库。

```python
service = WorkerService(configured_isolated_authority_path)
plan = service.create_plan(TaskSpec.model_validate(request_body), enabled=False)
run = service.trigger(plan['plan_id'], operation_id=trusted_idempotency_key)
status = service.run(run['execution_id'])
history = service.history(plan['plan_id'], limit=50)
events = service.logs(run['execution_id'], after_id=0, limit=50)
```

这是Python应用调用，不是已实现HTTP端点。未来可映射 `/v1/collection/plans`、`/runs`、`/authorizations`、`/budget`、`/events`；创建/手动触发可返回202+execution_id，但不是已采集成功。

M3必须从后台身份注入操作者与审批权限，检查部门/资源范围，白名单化本地数据路径和可用handler，不信任客户端actor/reference或磁盘路径。fixture授权端点不得对员工当正式审批发布。不得暴露claim、lease_token、internal参数、ledger、SQL或任意插件加载。

建议错误映射：not_found→404；revision/operation/lease冲突→409；计划暂停/缺授权/权利或预算阻断→明确业务状态；参数错误→400；内部故障→安全500。M3需要选定统一HTTP错误结构；此处不提前创建完整API。

## 4. 与M1和未来Provider的关系

M1继续负责来源对象查询、证据、关系和审核/导出；M2只负责计划/运行生命周期与授权执行控制，不修改企业身份或销售资格。source route没有准入时可以保存停用计划，不启用真实任务。

未来接真实Provider时，一次完成：

1. 在经批准的唯一权威控制面部署并明确正式grant审批、源权限/字段范围与可用预算；禁止直接拷贝演示DB变生产。
2. 将受信适配器接到受控ExecutionContext，外部请求必须经同一个原子预算网关。ACRA继续使用原version_binding、原jobs和calls；需要对其既有预留回调作受控组合/对账，不再建立第二份可以独立消费的总账。
3. 首次版本发现计入预算，锁定后漂移停止；waiting恢复保留ACRA下载身份。对不确定请求先对账，不自动Initiate或重下载。
4. 完成来源准入、短期/常设授权和有界真实验收后，才能启用正式每日联网任务。

本轮真实Provider桥接尚未装配；不是增加一行enabled配置就可以投产。其余M3身份/API、M4验收和D1桌面依次另批，不把OSM试点pending作为M3来源无关代码开发的绝对前置条件。

## 5. 环境与依赖

现有Python>=3.12，Windows时区由tzdata提供；本机已离线配置2025.3。网络受限环境不清除禁网变量或切出口。macOS与Windows共享Python入口，但本轮实际进程演示仅在Windows完成，没有声称macOS运行验收。

SQLite用于同一可访问本地文件的少量Worker进程；不把网络共享盘、多服务器或复制数据库作为高可用预算方案。未来PostgreSQL/服务部署按Accepted ADR另作有界演进。
