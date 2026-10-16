# M1.1｜独立 Windows PowerShell 四阶段操作指南

日期：2026-10-15。**目前只有离线准备可运行；真实Execute尚未准入，也尚未获得授权。** 本指南不会清除Codex禁网标志、改变代理/TLS、调用其他来源或执行旧批次。

## 1. Preflight（现在可运行）

在独立Windows PowerShell打开现有项目，使用已有虚拟环境，无需激活脚本或重装依赖：

```powershell
Set-Location -LiteralPath 'D:\Thoma\Codex files\verdantrock-tech-app'
$TrialPython = Join-Path (Get-Location) '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $TrialPython)) { throw '现有虚拟环境不存在，请先检查项目路径。' }
& $TrialPython scripts/m1_1_trial.py preflight
if ($LASTEXITCODE -ne 0) { throw '离线预检未通过；停止。' }
```

检查 `offline_checks_passed=true`，三库integrity=ok、foreign_key_errors=0，revision为0007/osm0001/acra_batch0002。当前真实资料应为正式企业5、OSM27（SG0）、Google标识38、ACRA候选7、复核46、字段证据33；变化须先解释，不回滚数据库恢复旧计数。

`execution_ready=false` 和来源/投影/授权阻断是当前预期状态；命令退出0只表示离线检查完成，**不是联网准入成功**。本机环境也可能显示unconfirmed，缺少禁网标志不等于具备出站权限。后续应由公司确认该独立终端可合法出站HTTPS，保留环境预检；prohibited时停止，不改变量取得连接。

复用M1查看候选/证据/建议（均不联网、不写库）：

```powershell
& $TrialPython -m verdantrock_leads.cli leads query --country SG --provider sg_acra
& $TrialPython -m verdantrock_leads.cli leads query --country SG --provider osm
& $TrialPython -m verdantrock_leads.cli leads suggest --candidate-id 3765fa0f-98d8-47ad-8a54-083ee55d45f4
& $TrialPython -m verdantrock_leads.cli leads relationships
```

证据入口使用query返回的稳定对象`id`：

```powershell
& $TrialPython -m verdantrock_leads.cli leads evidence --id '替换为query返回的id'
```

## 2. Prepare（离线草案，不能当授权）

```powershell
& $TrialPython scripts/m1_1_trial.py prepare
if ($LASTEXITCODE -ne 0) { throw '草案已存在或准备失败；保留现有文件并检查，不能删除标记重跑。' }
```

独占生成 `data/diagnostics/m1_1/prepared.json`，包含proposal_id、Scope Hash、配置/历史证据及三库指纹。`authorization_created=false`、authorization_id/execution_id=null、actual_requests=0。不会备份/迁移/初始化正式库，不复制候选正文到运行日志，也不消费额度。

本轮交付时已生成并验证一份草案；因此用户**通常直接Verify即可**。不要再次Prepare覆盖它。文档或配置后续变化导致指纹不同，应由下一实施任务审查并新建有解释的准备版本，不能删除旧包、claimed或调用记录。

## 3. Execute（现在禁止真实执行）

当前命令只有安全阻断功能：

```powershell
& $TrialPython scripts/m1_1_trial.py execute
```

应返回退出码2、`blocked_source_admission`、actual_requests=0。这不是网络失败，也不是HTTP响应，更不是地图0结果。本轮仅以此检查防误执行门禁。没有`--force`、`--approved`等解锁开关。

**不要绕过它直接调用原CLI source search或旧试验脚本。** 原默认查询/范围/输出/8MiB限制不符合本次最小试点。

获得单独的政策文档研究批准后，先完成来源及服务端投影审查。再由下一任务提交最终请求配置、严格1MiB执行验证、新的单次授权/账本绑定及获准工作库位置。用户明确批准一次真实地图请求后，才补充最终可联网Execute命令。当前不提供虚假的一键联网步骤，也不以本指南创建实际授权。

未来真执行必须：独立authorization/execution/request ID；既有持久化账本先预留；独占claimed；≤1请求、≤1MiB、≤100处理；失败/超时/取消即停，无重试/翻页/切源。工作库保留来源隔离；正式人工作业另批。环境禁网或来源权限未知时禁止调用。

## 4. Verify（只读，现在可运行）

```powershell
& $TrialPython scripts/m1_1_trial.py verify
if ($LASTEXITCODE -ne 0) { throw '计划或历史指纹变化；停止并审查差异，不重置历史。' }
```

当前应为prepared=true、plan_unchanged=true、history_unchanged=true、actual_requests=0、real_execution_implemented=false。未Prepare时prepared=false不表示真实执行完成。

后续真实验证要同时报告请求/HTTP状态、字节数、元素/处理/partial、来源版本、错误类别及账本。请求已预留或中断且发送不明时按已消耗/不确定保留，不重新Initiate或删除文件获取第二次请求。

## 5. 隔离验证与人工步骤

本轮已运行含M1完整关系/复核流程的离线测试。必要时本地复核同一功能：

```powershell
& $TrialPython scripts/m1_offline_tests.py tests/test_m1_1_trial_preparation.py tests/test_m1_application.py -q --basetemp=data/test_tmp/m1_1_manual_check
```

该入口阻断HTTP/DNS/socket；所有写流程使用临时数据库。不要用正式数据库运行`--write-isolated`，也不手工编辑旧判断。真实地图样本未获取时无法做实际关联确认；名称/坐标/同标签/ref:uen单独均不足以批准经营关系。

后续已获准的隔离副本复核仍用原M1命令：`leads --database ... --osm-database ... --write-isolated propose/review`，JSON结构沿用 `M1_CONTRACT_SPEC.md`，先具备真实适用的RelationshipPermission和独立证据。confirm/reject/defer/undo使用新operation_id和正确expected_revision，不把actor字符串当员工认证。

review导出只用现有合规出口；OSM内容/衍生关系CSV仍禁止。sales出口仍独立检查，不因试点运行成功增加销售资格。当前无需在真实数据上生成新CSV。
