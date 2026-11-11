# 功能覆盖与持续同步约定

默认遵循 [单人开发与 Windows 运行政策](docs/development/WINDOWS_DEVELOPMENT_POLICY.md)。日常启动使用 `desktop/scripts/launch-windows-dev.cmd`，默认 `DEV_LOCAL`。真实来源验证和业务动作分别使用原受控入口，开发或 Mock 身份不得跨模式使用。

保持本项目既有数据、身份、来源许可、RBAC及正式发行审批边界。Workbuddy 原目录只读，保留五主导航与22页面；未接线模块不能删除或伪装真实成功。

日常修改运行定向测试、必要构建和启动检查。中型任务与大型阶段集中执行下列覆盖和验收步骤，禁止逐小项重复生成报告或运行无关历史全量回归。

1. 审查新增/变更的用户业务能力、公开API、Worker/CLI操作及需求。内部函数不要求逐个按钮。
2. 对照桌面实际渲染入口、事件处理、原生枚举、服务端权限与业务回执，检查双向覆盖。
3. 更新唯一目录 `docs/coverage/features.json`：分别记录后端、UI、API接线、授权和E2E状态。更新已有ID；新能力才新增ID。未获独立证据的动作保持未验证。
4. 运行 `./.venv/Scripts/python.exe scripts/feature_coverage.py --inventory` 查看变化。**不得批量自动接受签名或把Mock按名字改为已接线**。逐项核对变化后更新目录映射及签名。
5. 执行受影响的业务/权限/异常回归；写操作含幂等、If-Match、不确定回执查询和审计；原生桌面闭环必须取得原生证据。HTTP 200、编译成功、路由存在和Toast不能代替业务验收。
6. 执行 `./scripts/check-feature-coverage.ps1 -Render`，再执行不带参数的同一命令，检查派生文档无漂移。若PowerShell脚本策略阻止，直接运行对应Python/pytest命令，不能降低系统策略。
7. 验收报告列出受影响功能ID、实际证据、仍未覆盖/Mock/因权限关闭/延期项。记录正式库和原模板前后完整性，禁止生产写入和自动开启真实采集。

详见 `docs/coverage/SYNC_PROCESS.md`。自动检查通过仅表示目录和变化审查完整，不授予生产权限，也不表示缺口已补齐。不得把历史验收当本次重测。Release 仍 Deferred / Pending Owner Approval。
