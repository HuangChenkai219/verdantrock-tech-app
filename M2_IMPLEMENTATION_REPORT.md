# M2｜独立 Worker 与持久化每日调度实施报告

日期：2026-10-15。Architecture Baseline v1.0、ADR-0001–0006、lead-collection.v1保持兼容。实施授权来自本次M2任务；不启动M3/M4/D1。

## 1. 已交付

可实际运行的独立Python Worker、SQLite持久化队列、每日IANA时区调度、原子领取/租约/心跳/fencing、检查点、取消/暂停/恢复、幂等、防重及隔离常设授权核心。CLI与Python应用服务均可操作，不依赖桌面客户端或长连接。

**当前发行能力限定为 isolated_only。** 内置离线合成任务和M1本地只读任务可以执行；真实Provider任务不能启用，无真实采集入口、正式授权、正式调度或来源配置变化。即使提供授权JSON，也不能解除此上限。

## 2. 实际复用与最小改动

| 现有能力 | M2处理 |
|---|---|
| LeadCollectionService | local_query直接复用查询/字段权限，既有候选只读，不生成企业或审核动作 |
| Country Source Router | local_query重新检查同国/行业/用途的本地可读计划，不把M1 Dry Run当真实授权 |
| CollectionScope、PlanLimits、ExecutionReceipt、stable_id、fingerprint | 复用类型/哈希/回执，未改lead-collection.v1 |
| UsageLedger | **复用原账本和原事务**；增加可选reservation_guard与测试clock，默认调用行为保持不变；Worker的授权/期限/租约/范围/总额度检查在该BEGIN IMMEDIATE事务中执行 |
| ACRA Filtered Download / 两阶段版本绑定 / 原jobs与授权 | 完整保留；未重新开发、迁移、清理、调用或自动重跑。当前Worker没有装配真实ACRA执行器，不声称已完成联网桥接 |
| ExecutionContext / ResultEnvelope | 审计确认此前主要是架构示意，未发现同名可复用运行时实现；M2增加小型执行上下文及安全结果封装，不引入全新采集引擎 |
| 原Provider/CLI/人工复核/导出 | 保持原路径；真实来源仍受旧准入限制 |

唯一旧业务源码改动是 `multi_source/usage.py` 的可选事务守卫及clock参数；未设置时沿用旧配额算法、SQL、费用及状态语义。授权总量通过同库worker_runs关联provider_usage计数，不另建HTTP费用副本。失败/预留请求仍消费次数，不退还、不靠新任务ID重置。

## 3. 新文件与依赖

- `src/verdantrock_leads/worker/`：contracts、schedule、store、service、runtime、__main__、__init__。
- `worker_migrations/env.py`、`versions/worker0001.py`：新隔离任务库的初始Alembic结构；原三库及其revision不变。
- `tests/test_m2_worker.py`：核心并发、恢复、授权、预算、DST、资源与增量风险测试。
- `scripts/m2_offline_demo.py`：真实子进程定时运行、增量skip与终止后恢复演示。
- `pyproject.toml`：增加tzdata>=2025.3，为Windows的zoneinfo提供IANA时区；没有引入队列broker、云、Web或桌面依赖。

当前venv原无tzdata。uv首次离线安装被其默认缓存写权限阻挡；后续未联网，直接从本机已有uv缓存的tzdata 2025.3及对应dist-info复制到工作区venv，验证Asia/Singapore与America/New_York可加载。依赖交付由pyproject声明，不依赖这个缓存路径；未修改系统Python。

## 4. 持久化与安全模型

新库显式初始化，默认不创建任何计划或授权。Store拒绝现有三份正式库及其同文件别名；已存在路径不覆盖。独立库记录authority_id、canonical authority_path、isolated_only；复制到另一位置不能作为第二个可消费权威打开。

worker0001拥有plans、authorizations、sources、runs、steps、events、meta；原UsageLedger初始化其provider_usage表。所有领取、状态/版本/检查点、总量与运行频率检查使用SQLite立即事务。业务步的幂等键、结果数量及检查点同事务提交；不是“整个外部世界exactly once”。

只有fixture和sg_acra本地只读用途存在隔离策略，真实Provider handler始终拒绝启用。常设授权均为m2_fixture前缀、synthetic=true、绑定当前authority；不可导入ACRA/Google历史授权，也不能修改已存授权内容或通过重装撤销记录复活。参见契约。

结构化日志只存事件ID、run_id、白名单code、UTC时间。检查点只允许整数step/offset/observed_count；不写来源正文、联系人、URL、密钥或任意异常文本。公开运行查询不返回lease_token；M3不能暴露内部领取API。

## 5. 调度与恢复策略

- 每日HH:MM:SS、IANA时区、anchor_date与every_days，next_run_at持久化为UTC。
- **默认skip漏跑**，支持显式coalesce只取最近一个到期时隙，不补无限历史；此前工作过程提及coalesce作为默认，最终按ADR采用skip。
- DST不存在的当地时间跳过该日；回拨重复时刻只选fold=0，不重复触发。
- 每plan+当地日期唯一scheduled occurrence；手动触发必须带稳定operation_id。计划时隙改版也不能重放同日已消费时隙。
- 多Worker原子领取；每plan同时至多一个running，fencing token与到期时间共同保护提交。心跳续租失败不发送新请求。
- 进程意外退出：安全本地检查点重新排队；有reserved调用或external_pending则needs_reconciliation，禁止自动重发。
- waiting仅显式resume；failed/blocked不自动重试。取消不返还额度；优雅停止将安全本地任务重新排队。
- timeout为首领任务后的绝对期限，等待/暂停不重置；执行为协作式取消。内置处理器有界，不声称能强制终止任意第三方阻塞代码。

## 6. 真实运行演示

最终代码证据 `data/diagnostics/m2_demo_750c0d62-78d1-45f8-8794-aa5ccf694662.json`：独立进程按真实时钟在2026-10-15T12:51:08Z到期执行本地登记查询，显式选择预拌混凝土和混凝土制品两个行业，读取现有7条候选；第二次观察skip_unchanged。另一个合成六步任务在步骤1后终止其实际PID，租约到期后新进程恢复到步骤6，唯一业务步数量6。

这是**实际本地进程/定时器/SQLite闭环**；崩溃任务数据是合成的，登记查询读取既有真实资料，均没有新增企业API请求或企业入库。没有等待真实24小时或经历真实DST切换，相关日历边界由隔离测试验证。

此前两次开发中演示证据保留，不作为最终行业范围正确性的依据；收尾已修复按行业选择与partial不能skip的缺口，最终采用上述新证据。没有删除旧演示或任何旧授权。

## 7. 未来仍需的准入

生产Worker部署位置/OS与正式调度实值仍待定。真实来源运行需要独立批准正式授权、来源许可、公司唯一预算权威及既有Provider执行上下文接线，完成有界真实验收；不能仅把synthetic改为false或启用provider字段。

ACRA继续复用原两阶段版本绑定和下载身份；OSM保持pending；Google预算US$1与禁用配置不变。此限制不阻碍M3基于当前任务应用契约开发，但本轮不自动开始M3。
