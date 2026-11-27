# PROJECT-CONSOLIDATION-01-FINAL｜清理与同步补充验收

2026-11-27（北京时间）。**PASS。可重建产物已清理，历史归档复验通过，GitHub 已完成快进同步。**

## 实际清理与保留

- 已删除 `.pytest-tmp/oss015214-native-target`，合计 4,377 个可重建 Cargo 文件，其中 87 个 `.exe`。缓存中的主 EXE 与已安装的活动版 SHA256 一致。另删除 6 个各 20 字节的合成回退测试副本。共释放约 4.09 GB。
- 保留活动 EXE、`.14` 回退包、原 DEV_LOCAL 包及回退配置。D6 尚有完整性工具读其 EXE，D8 尚有原生验证器使用其 EXE，故保留相应诊断链。其他历史入口、Windows 认证组件和 D22 档案也继续保留。批量清理的第一次提议被自动审查拦截，随后以独立引用、摘要和运行状态检查限定删除范围。本轮删除的受版本管理历史启动器为 0。
- 106 项保护对象的前后 SHA256 一致。统一启动器和当前 SAFE_START／WORKER_DISABLED 装配沿用上一轮原生验收。本轮实际采集、权限激活、Scheduler 和正式业务写入均为 0。[清理与保护证据](evidence/project_consolidation_01_final/cleanup-and-protection.json)

## 历史归档与验证

`relocate.py verify` 只验证已提交的迁移记录、归档正文、原路径撤销与 URL 逆补丁。138 份历史正文全部可恢复，37 份 URL 编辑均已核验。后来修订的 ADR 索引使用初次归档 Git 对象，并同时核对补丁前后的 SHA256。原文件及已保存历史核验均保留。`task_documents.py verify` 只读核验 174 份配套资料，两项合计沿用原来的 312 处归档。本轮当前代码由 Git 差异及 41 项定向测试验证，数据库保护使用本轮前后摘要独立验证。

## GitHub

开始时已通过 Fetch 证实本地和远端 `main` 均为 `8f630dfbf46694bd06e07e70bc551963e8f1db91`。上一轮整合已经同步，已核对远端对应 Git 树的根目录与 `docs/acceptance`。本轮修复提交为 `7bdd59e48edc2bf924fd19297b99684785bcc81f`。首次快进推送被 HTTPS 连接重置中断，随后通过 GitHub 读接口复核远端仍在原基线。终端未检测到适用的 Git 代理配置、可用的默认 SSH 身份文件或已信任的 GitHub SSH 主机记录。使用单次 HTTP/1.1 重试成功。独立读回确认本地和远端收尾检查点均为 `2f28600d220f87877a6203c5ba5066824a0949aa`。同步回执随本报告补记，报告所在提交以 GitHub main 的提交记录为准。见[同步记录](evidence/project_consolidation_01_final/git-sync-result.json)。
