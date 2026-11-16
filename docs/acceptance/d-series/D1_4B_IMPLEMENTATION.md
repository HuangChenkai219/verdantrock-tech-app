# D1.4-B 合规导出实施报告

2026-10-18，Windows 本机隔离开发。接续暂停前的 Python 导出实现和未提交代码，未重置、清理、覆盖工作区或改写历史。本轮完成 Review 桌面申请、历史、回执、下载及用户主动保存；Sales 独立门禁已接线并实测拒绝，不开放销售资格。见 [验收](D1_4B_ACCEPTANCE.md)、[API清单](D1_4B_API_COVERAGE.md)、[功能矩阵](../platform/generated/FEATURE_MATRIX.md)。

## 复用与修改

- 复用 `ManagementService`、M1导出服务、现有 RightsGrant/字段许可/RBAC/审计/幂等权威。D1.3隔离启动器在显式 `--export-writes` 下装配管理服务，创建全新管理库及短时 fixture 员工会话；Mock登录不产生API身份。服务端仍只允许本阶段复核和导出白名单写入。
- `ExportPanel.tsx` 在原线索数据库导出位置复用 Modal/Table/按钮，接国家、ACRA来源、名称、地区、复核状态、条数与有效期。历史呈现操作者UUID、时间、真实范围、状态、数量、失败与审计；字段、空结果和未知数量不补假数据。
- Rust `api_export` 仅接受 create/save/status 固定枚举；读取桥只增固定导出查询。localhost端口与短时身份来自宿主可信配置，无任意URL/方法/路径/角色/请求头入口，无通用HTTP、Shell或文件系统能力。
- 用户点击保存后打开原生CSV对话框，选择后才下载，服务端重新核验当前许可、资格及摘要；宿主验证CSV类型、UTF-8 BOM、大小上限512 KiB、导出ID与SHA-256。仅本地磁盘新建CSV，不覆盖已有文件；写入、同步及读回摘要核验完成后才显示成功，取消不下载。
- 原生文件选择使用 Windows [GetSaveFileNameW](https://learn.microsoft.com/en-us/windows/win32/api/commdlg/nf-commdlg-getsavefilenamew) / [OPENFILENAMEW](https://learn.microsoft.com/en-us/windows/win32/api/commdlg/ns-commdlg-openfilenamew)。非Windows保存明确保持未验证关闭；未增加跨平台通过声明。
- 前端按员工UUID保存最小pending标记，宿主同key一次投递。超时/页面重载先查幂等回执；未知结果持续锁定，不自动重新POST或下载。保存回执可在同一原生进程恢复，整个进程中断后的文件结果须人工对账。

独立复审发现并修复：既有 SimulationReviewPermit 导出重复参数导致回归；下载许可拒绝未进入本人尝试历史。保留先失败后修复日志，未绕过安全判断。

## 安全边界与覆盖同步

实际变更能力：EXPORT-REVIEW / SALES / HISTORY / RECEIPT / DOWNLOAD / SAVE / FILTERS，以及 REVIEW-REJECT / DEFER 原生补证、IDENTITY-DEVELOPMENT 和 SHELL-CONNECTION 回归。分别更新实现、接线、证据与生产授权，未将后端测试等同原生成功。EXPORT-CLEANUP继续延期。

逐控件复核新增表单、状态、历史、保存与回执入口后更新唯一 `features.json`。扫描范围补入桌面启动器、原生E2E脚本、build.rs及相关回归测试，增加反例测试；未放宽状态/证据/签名检查。历史审计保护基线和旧验收证据保留，新的业务变更使用本轮前后完整性证据。

正式三库、历史授权/复核/销售资格、Workbuddy原目录均未改。未注入生产身份、签发生产授权或发真实Provider请求；fixture身份及Worker许可仅在新隔离目录。保留五主导航22页面、现有CSS和设计系统，未接线页面继续Mock/演示。仅生成未签名 `--debug --no-bundle` 本机EXE，未制作安装器、部署、签名、自动更新或macOS验收。

本轮停止于D1.4-B，后续仅有 [准备清单](D1_4C_READINESS.md)，不自动实施。
