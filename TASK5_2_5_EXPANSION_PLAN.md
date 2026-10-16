# 任务 5.2.5 扩展及最小真实试点计划

日期：2026-10-13。**本文件是待授权计划，不是授权记录。本阶段没有执行新 ACRA API 请求。**

## 1. 推荐下一次试点

仅选择此前没有实际采集的 **A 分片**，使用已经在 C 分片验证的 Primary SSIC 23951 + Local Company 条件。A 的 ID 来自[官方 A 页面](https://data.gov.sg/datasets/d_8575e84912df3c28995b8e6e0e05205a/view)，其结构和当前版本尚未验证；不能把 C 的验证结果当作 A 的验收。

| 项目 | 边界 |
|---|---|
| 国家 / 集合 | Singapore / ACRA collection 2 |
| Dataset ID | `d_8575e84912df3c28995b8e6e0e05205a` |
| SSIC | 2025，Primary = 23951 |
| 企业类型 | Local Company |
| 活跃状态 | 本地严格校验；非活跃记录不新增活跃候选 |
| 字段 | 下表 9 个非个人公司登记字段 |
| 总 HTTP 上限 | 7，包括集合目录、元数据和下载请求 |
| Poll 上限 | 2（每个任务/授权）；不自动重试 |
| 最大文件接收 | 2 MiB（2,097,152 bytes） |
| 最大处理 | 前 20 条登记记录；截断明确标 partial |
| 费用估算 | 官方公开接口 US$0；不改变 Google/商业预算 |
| 失败处理 | 保留请求与任务状态，停止；不无过滤回退、不换接口 |

过滤 CSV 可能包含超过 20 行，服务器没有在这里承诺行数限制；下载仍受 2 MiB 硬上限，业务处理限定前 20 行，不能保证全部 A 分片行业覆盖。无 Content-Length 时也按流量上限中止，不先接收完整分片。

## 2. 请求与字段

参考[集合元数据协议](https://guide.data.gov.sg/developer-guide/collection-apis)及[官方 Filtered Download 文档](https://guide.data.gov.sg/developer-guide/dataset-apis/download-dataset)。采用任务 5.2.4 已验证的 GET JSON body 协议，字段名必须通过 A 自身的元数据映射验证后才能 Initiate。

| 顺序 | 请求 | 最大次数 |
|---|---|---:|
| 1 | GET `https://api-production.data.gov.sg/v2/public/api/collections/2/metadata?withDatasetMetadata=true`；发现目录，新增分片默认停用，不下载其他分片 | 1 |
| 2 | GET `/v2/public/api/datasets/d_8575e84912df3c28995b8e6e0e05205a/metadata`；独立校验字段、类型、版本 | 1 |
| 3 | GET `/v2/public/api/datasets/d_8575e84912df3c28995b8e6e0e05205a/initiate-download`，带如下受限 JSON body | 1 |
| 4 | GET 同 dataset `/poll-download`，按最小间隔查询生成状态 | 2 |
| 5 | GET 同 dataset `/metadata`，下载前复核版本及结构未改变 | 1 |
| 6 | GET 官方 Poll 返回并经白名单校验的签发文件 URL；不跟随任意重定向 | 1 |
| **合计** | 如一次 Poll 已就绪可少一次；任何额外重发不在本授权计划内 | **7** |

所有 HTTP 请求在账本原子预留后才能发送；保留状态、字节和安全诊断。最小请求间隔 12.1 秒；两次 Poll 仍未就绪则停在 waiting，不追加 Poll 或重新 Initiate。

预计 body（只有 A 元数据证实这些列名时才允许发送）：

```json
{
  "columnNames": [
    "uen", "entity_name", "entity_type_description",
    "entity_status_description", "registration_incorporation_date",
    "primary_ssic_code", "primary_ssic_description",
    "secondary_ssic_code", "secondary_ssic_description"
  ],
  "filters": [
    {"columnName": "primary_ssic_code", "type": "EQ", "value": "23951"},
    {"columnName": "entity_type_description", "type": "EQ", "value": "Local Company"}
  ]
}
```

元数据 c_* 标识、真实列名及 SSIC 版本单独记录。只验证同一 dataset，不复用 C 的 c_* ID。响应必须符合授权投影；额外列、个人数据风险、法人/行业过滤不一致、文件超限或结构改变立即停止相关入库。

## 3. 离线计划与独立授权

已生成的纯 Dry Run：

- task_id：`9827c174-2f6c-54e8-83f7-3e11ca64f71c`。
- scope_hash：`4e5ffc5b27a27de518a610da3ddb5560732106f2d1de207ea43432e30af96a03`（包含一次集合发现）。
- status：needs_metadata；executable：false。
- blockers：new_explicit_authorization_required、per_shard_metadata_required。
- 证据：`data/diagnostics/task5_2_5_pilot_dry_run.json`。

PowerShell 只读预览命令：

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -m verdantrock_leads.cli acra batch catalog
& $py -m verdantrock_leads.cli acra batch status
& $py -m verdantrock_leads.cli acra batch plan --shards A --codes 23951 --sides primary --max-tasks 1 --request-budget 7 --include-discovery --dry-run
```

以下仅为将来授权后的流程说明；本阶段未创建或使用新的实际授权文件、未保存 A 的执行任务：

1. 重新核对当前计划与资源范围，显式 `save-plan` 保存选定 A 单任务。
2. 新建 `kind=acra_batch_v1`、独立 `authorization_id`（acra_batch_ 前缀）、真实 actor/reference/issued_at 的授权记录；包含该 task_id、当前 scope_hash、maximum_requests=7、maximum_polls_per_task=2、mode=execute、include_discovery=true。
3. 仅在用户明确批准后运行 `acra batch execute --authorization-file <新的授权文件>`。
4. 保存全部安全调用及执行结果；不得复用任务 5.2.4/历史失败授权，也不能增加同一授权的已登记额度。

授权 hash 绑定计划范围；配置、任务或版本范围改变须重新审核计划。当前 A version 为 NULL，执行时独立元数据将锁定其真实版本，下载前再次核对。需要恢复时保持任务身份，显式使用 resume 授权及剩余额度；耗尽后另行授权。

## 4. 成功标准与数据处理

三层分别验收：

1. **协议和数据获取**：官方元数据/生成/文件响应合法，CSV 只有授权 9 列，大小合规；合法空结果可以证明协议，但不能证明全分片没有企业。
2. **登记质量**：处理样本 UEN 格式、Primary 23951、Local Company、登记状态、版本和字段权限合规。登记描述不是完整官方 SSIC 定义的必需同义文本；缺失/模糊业务仍保留复核。
3. **系统接入**：真实合规活跃记录进入原 ACRA 暂存；跨现有 UEN 去重、记录主次关联与版本观察、新增复核，重复导入不创建重复主体。实际生产及正式销售资格保持未确认，除非另有独立人工证据。

入库前备份正式库及任务库。原 5 企业、27 OSM、38 Google ID、2 ACRA 候选、41 复核、33 证据、历史授权与预算再次逐行校验。任何权限风险不得通过删除字段后假装安全处理。

## 5. 可配置多任务使用方式

当前配置实例（仍只 Dry Run）：

```powershell
& $py -m verdantrock_leads.cli acra batch plan --shards A C --codes 23951 23959 --sides primary secondary --max-tasks 8 --request-budget 48 --dry-run
```

每个分片/行业/主次组合生成一个独立 EQ 任务；UEN 主体合并、行业关联保留。新官方分片经目录 API 发现后默认关闭；用户选定并开启后才可计划，不自动启动下载。

现有 C Primary 23951 同版本历史已完成任务跳过。版本有变化时产生新的稳定任务范围；规则变化不能当作重新消耗旧授权的理由。增量是新版本过滤快照的 UEN 差异处理，**不是官方 change-feed**；不删除本次未看到的企业。

## 6. 全国扩展建议

先完成 A 小试点及两条现有候选的独立复核，再按官方目录更新时间选择少量分片/单代码批次。每个分片校验自己的列/类型/版本；分别核实 primary/secondary 的真实行为。

全国展开前应增加资源与质量基线：截断比例、每任务生成等待、实际文件大小、跨规则 UEN 重复、状态变化和人工复核成本。需要大于 2 MiB 或处理超过 20 条时，先提出新的范围与许可审查，不自动扩大。

当前没有全国覆盖或完整召回率证据。全国分片自动启用、定时调度、云端、GUI、泛微同步及其他国家均未开发。本阶段结束后等待用户授权 A 分片试点。
