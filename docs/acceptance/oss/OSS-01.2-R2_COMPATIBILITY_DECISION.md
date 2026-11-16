# OSS-01.2-R2 兼容性与生产替代决策

任务：OSS-01.2-R2。日期：2026-11-16（Asia/Shanghai）。工作区：`D:\Thoma\Codex files\verdantrock-tech-app`。分支/HEAD：`main / 936696d5d44dfacbc26415bf59d56bc88dce1fad`。本轮为隔离补验，不是生产升级。

## 六类验收分开判断

| 类别 | 结论 | 适用范围 |
|---|---|---|
| 技术功能 | PASS | 真实公开divisions、合成类型/边界、原读取代码，18ID两种版本 |
| 版本兼容 | PASS（离线指定调用） | Python3.14.5/x64、Arrow26.0.1、DuckDB1.5.6、SDK2.1.1；不等于生产约束允许或全应用通过 |
| 安全漏洞验证 | PASS（目标CVE） | 默认行为修复及公开包查询；完整原生CVE仍BLOCKED |
| 原生供应链 | BLOCKED | 静态版本、精确构建来源及OS完整闭包不足 |
| 许可证 | BLOCKED（全面终审） | 声明SPDX/NOTICE登记PASS，独立资产/静态义务不足 |
| 生产替换资格 | BLOCKED | 本轮未获生产升级授权，且上述阻断仍在 |

## 组件决策

| 组件 | 唯一决策 | 建议与限制 |
|---|---|---|
| PyArrow26.0.1 | CONDITIONAL | 候选离线明文读取/列投影/WKB通过；未来需单独批准调整pyarrow<24及完成供应链终审。保持加密KMS默认禁读文件URL，不直接广开不可信文件。 |
| DuckDB1.5.6 | CONDITIONAL | 复杂SQL、聚合备选，非必选纯扫描替换。锁定WKB模式、外部访问关闭、元数据显式映射，保留原治理。 |
| OvertureMaps2.1.1 | CONDITIONAL | 复用本地Reader/Writer能力；SDK严格bbox、自动STAC、重试/网络不能直接接管现有受控来源和发送。 |
| Windows原生依赖 | BLOCKED | 完整实际链接版本/许可/CVE与可信构建证明不足。 |

## 负责人问题逐项回答

1. **CVE-2026-92287修复版已验证：是，限26.0.1默认KMS URL转发行为。** 原版本仍受影响，历史结论不改。
2. **兼容当前项目：选定读取函数、真实divisions及合成places投影已通过。** 整项目干净安装、所有业务API、GUI及生产端到端NOT RUN；不作全部兼容承诺。
3. **未来要调整pyarrow<24：需要独立批准。** 当前约束确实排除26.0.1。本轮不改约束/锁；未来可评审26.x有界维护线，而不是无上限解除版本控制。
4. **完整原生供应链完成：否，BLOCKED。** 精确构建来源、静态版本、全部资产许可与原生CVE覆盖不足。
5. **能否进入生产替换：不能。** 目前只能提交离线技术证据，先解决阻断再另行批准接管。
6. **仍需条件：** 取得可绑定Wheel的构建/SBOM证明或可审核重建产物；完成静态依赖和附带资产许可/CVE；评审生产依赖解算、项目回归及原受控I/O适配。不得为此绕过原Worker/Owner/UsageLedger/UNKNOWN/BusinessIngress。

## 未来代码取舍

保留OvertureAdapter及local_locator的来源/大小/哈希/范围/身份和业务映射规则。可在后续批准任务中减少重复的Parquet读取、投影、通用SQL/格式Writer代码；本轮没有生产接管、没有删除旧目录/API/依赖。官方SDK不能接管来源权利、UEN、行业准入、唯一账本和发送围栏。

本轮观察到新版本读取更快且峰值略低，但未进行受控全机性能隔离或GB级实测，不能据此许诺长期加速倍数或节约人月。下一步应是针对已列阻断的证据补全评审，不自动启动OSS-01.3或生产替换。


数据库/API/Schema/Worker/UsageLedger/BusinessIngress/Single Owner/UNKNOWN/发送围栏及生产依赖未修改；无真实Provider、企业线索采集、业务写入、Owner登记、Git提交或推送。公开包、公告及漏洞元数据准备使用HTTPS，不能称全任务外部请求为0。历史OSS-01.2/R1结论与首次失败保留。不自动进入下一阶段。
