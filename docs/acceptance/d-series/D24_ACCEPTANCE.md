# D24 DEV_LOCAL 自主采集实施与验收

2026-11-09 · Windows 本机隔离开发。验收对象为原 DEV_LOCAL 工作区 `66709c82-9db4-4896-903c-546aa261a430`。

## 交付与实现

- 原 `launch-windows-dev.cmd` 继续使用。启动验证工作区、开发 EXE 摘要、所属本机 API、隔离会话及合成服务。当前工作区首次增加专用执行配置、地区与关键词样例、无登录凭据的 SG/MY 采集 fixture 身份，以及一份七天、外部请求与费用上限均为零的合成委托。配置操作使用稳定原键，完成标记绑定现有 Worker 库。使用已有 worker0005 表，未迁移或替换数据库。配置中的地区和城市只用于合成演练。
- 原 Worker 自动派发、领取、租约恢复仅筛选自主控制器登记的子计划，执行前再按原规则核验任务、授权、范围与 fixture 适配器。旧 3 个计划及 2 个排队运行原样保留。后台业务 API 和普通 DEV_LOCAL 会话仍为 SG 范围，Rust 只给固定自主采集枚举增加专用开关；`control_writes` 和 `configuration_writes` 仍关闭。
- 任务页为主操作入口，设置、日志及其他紧凑入口跳到同一任务页。进程健康、实际合成执行能力与来源联网禁用独立显示。现有旧计划、日志与诊断可查。CSV 目录区分来源许可、会话、服务装配和工作区写能力，UI 禁止选择，Rust 与 Python 保留独立门禁。

主要改动为 `scripts/d24_environment.py`、`scripts/windows_dev.py`、`scripts/d1_3_desktop.py`、`config/windows_dev.json`，以及 `worker/service.py`、`worker/autonomy.py`、`api/collection_control_routes.py`、`api/control_routes.py`、`api/acra_csv_routes.py`。桌面涉及 `bridge.rs`、`acra_csv.rs`、`CollectionControlPanel.tsx`、`collection-control.ts`、`ConnectedWorkerPage.tsx`、`AcraCsvPanel.tsx`。同步更新定向测试、开发政策、功能覆盖及唯一问题台账。

## 实际验证

| 验收项 | Windows 与后台证据 |
| --- | --- |
| 启动与装配 | 使用原日常启动器进入原工作区，实际 API run `08a6680c-a380-4fda-9705-412dcfad2d92`。原生任务页看到 API 已连接、Worker healthy、`synthetic_only`、合成任务可创建、真实来源禁止联网。开发版原有窗口标题中的 D5 为静态文字。 |
| 手动采集 | 从真实界面选 SG/MY 下级城市、预拌混凝土行业、两国关键词及 fixture 来源，设置目标 4，保持自动关闭。任务 `8688af3b-78b5-47fb-a9b5-d80710d4f654` 获持久创建回执，两个手动子运行实际完成、共处理 6 条合成记录，真实新增 0。 |
| 自动时隙 | 从界面启用一个受控的 20:39:07（Asia/Singapore）时隙。原 Worker 在两个子计划各派发一次，随后界面关闭自动。数据库核对原 `plan_id + occurrence_key` 唯一，实际无重复时隙。关闭后再次由界面手动开始。 |
| 运行控制 | 原生界面操作开始、暂停、继续和停止。看到两个后续手动运行进入 `paused`，继续保留 run ID，随后两者进入 `cancelled`，父任务为 `stopped`。原运行、检查点和操作历史保留。 |
| 窗口重开 | 关闭窗口，再通过原启动器重开。原 API run 和工作区保持，界面读回同一停止任务与原运行。最终合成生成和处理均 12，离线去重记录 6，重复 6，失败/阻断 0，取消 2，真实净新增 0。无效与待审指标仍显示未取得。 |
| 权限与幂等 | 原创建键重放返回同一回执，未增加运行。真实 Provider 被拒绝。真实 CSV、Owner、配置、发布和旧计划写接口均为 403。Windows CSV 接收按钮呈禁用，实际未打开文件选择或上传。 |
| 资料保护 | 外部调用及 Provider 账本 0，业务候选 0。重新核对 D22 既有 499 项保护基线，正式三库、历史审批证据与原 Workbuddy 模板均匹配。 |

可核对的任务、运行、操作键及安全断言见 [D24 实测证据](../../../desktop/evidence/d24/e2e.json)。Rust/Tauri debug 构建与 TypeScript 构建均通过；前端定向测试 21 项通过。Python 定向合跑有 52 项通过，1 项因固定委托时钟与系统时钟混用失败；统一测试时钟后，该项单独复测通过。覆盖门禁另核对功能和控件映射。

## 后续范围

本轮验证覆盖 `WORKSPACE-DEVELOPMENT`、`COLLECT-MANUAL-TARGET`、`COLLECT-STANDING-DELEGATION` 的合成装配，以及 `WORKER-RUNTIME`、`WORKER-HEALTH`、`WORKER-RUN-PAUSE`、`WORKER-CANCEL`、`WORKER-HISTORY`、`SOURCE-ACRA-CSV` 的上述分支。紧急门禁沿用既有机制，未重复执行其原生全量分支。时区、夏令时、漏时隙补偿和 Worker 异常重启留待 D25；真实来源、业务写入、Owner 和 Sales 不属于本轮验收。变更涉及现有 Owner 策略计算摘要所覆盖的公共启动及 Worker 文件，真实 Owner 环境若后续启用，继续依原规则验证当前代码绑定。

D24 离线闭环具备进入 D25 的技术条件，后续阶段等待负责人启动。
