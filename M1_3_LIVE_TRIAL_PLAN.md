# M1.3｜下一次 Overture 有界真实试点计划

日期：2026-10-16。**提案，未获本次联网授权，不可直接 Execute。** 本轮真实 HTTP=0，不签发授权，不消费任何历史余额。

## 固定业务范围

| 项目 | 拟议边界 |
|---|---|
| 国家 / 地区 | SG / sg_west_tile8 |
| WGS84 bbox，west/south/east/north | `[103.72613079999996, 1.3299808999999998, 103.84691169999996, 1.40041635]` |
| 主要地图来源 | Overture 官方 Places v2；ACRA 仅复用七条既有登记候选 |
| 数据集 | 锁定 release 下的 `theme=places/type=place`；当前 release 及资产文件名待真实发现，不伪填 |
| 地理条件 | 原矩形相交筛选；样本入口要求精确点 bbox 位于矩形内且来源地址国家=SG；未知国家/非点不得猜测 |
| 行业条件 | 既有可解释行业规则；重点 ready mix concrete、precast concrete、concrete products、cement；未明确者待复核，非工厂确认 |
| 九列 | `id, version, names, basic_category, taxonomy, addresses, sources, bbox, operating_status` |
| 排除 | websites、phones、emails、评论、贡献者信息；不获取完整几何、无关业务字段 |
| 目标 | 新的隔离副本及来源观察；不修改正式三库或七条候选人工状态 |

矩形来自已缓存并核对的国界网格，不证明它是精确工业区或七家企业所在地。沿用既有范围，不在本轮调整到另一个区域。

## 端点及拟授权资源包

这些是**建议上限**，不沿用 M1.1 的单个 Overpass 请求授权，也不宣称目前已在 Arrow 内部强制落实。

1. `GET https://stac.overturemaps.org/catalog.json`：最多1次，<=256 KiB，30秒，禁止重定向/自动重试；发现并锁定一次 release。
2. 必要许可补证仅限以下三个 GET，各最多1次、<=256 KiB：
   - `https://docs.overturemaps.org/guides/places/`
   - `https://docs.overturemaps.org/attribution/`
   - `https://cdla.dev/permissive-2-0/`
3. 仅官方 `https://overturemaps-us-west-2.s3.amazonaws.com`，锁定 `/release/{release}/theme=places/type=place/` 下的目录/资产元数据及必要 Parquet Range GET。具体资产依正式发布清单发现，执行前记录白名单；不接受任意域名、重定向或替代数据源。

**整批拟定最多24次真实 HTTP 尝试，所有发现/许可/目录/Range GET/失败均计数；总接收<=32 MiB、单响应<=8 MiB、解码<=16 MiB、最多扫描5,000条候选、最多处理100条目标地点、导入文件<=1 MiB。** 范围内也可能没有目标地点。最多零次自动失败重试，不翻全局分区，不自动切源，不重新查询 ACRA/Google。估算 Provider API 费用 US$0，不代表网络/云资源成本保证为0；不新建付费资源。

这些上限并非保证足以读到一批地点；S3 元数据/row group 开销可能先耗尽预算。遇限立即停止，报告已消耗实际次数与字节；无可靠全量计数不报告区域全覆盖。

## 实际执行前的必要最小工作

现有 `OvertureSource` 只给一次逻辑 extraction 记账；`max_read_mb` 只限制解码数据。**不能直接运行旧 collect/search 命令来冒充上述24次/32MiB硬上限。**

下一次获批任务需为原读取器接入受审计的文件系统/传输包装：每个目录/元数据/Range 请求先经现有唯一 UsageLedger 预留，接收流累计字节、禁重试/重定向，并保持 TLS 校验。此包装是预算接线，不另建采集引擎/预算控制面。若底层不能证明硬限额，应停在预检，不发业务数据请求。

首次锁定真实 release、资产列表和字段/许可后生成新 Scope Hash、独立授权 ID / execution ID / 调用记录，保留现有授权。下载前后元数据发生版本漂移时停止，不静默重绑。未知/混合许可记录不进入此 CDLA-only 路径。

九列是 Parquet 读取投影；不是已验证的服务端 SQL 投影，也不能据此宣称网络层从未接收邻接列字节。当前仍需通过底层受控传输证据确认读取行为。不能以客户端删除敏感字段替代最小获取准入。

## 本机 PowerShell 流程

当前只可执行 Preflight / Plan / Verify，不提供真实 Execute 命令，防止误用旧无硬传输预算入口。

```powershell
Set-Location 'D:\Thoma\Codex files\verdantrock-tech-app'
$python = Join-Path $PWD '.venv\Scripts\python.exe'
# Preflight：只读三库、历史状态及来源缺口。
& $python scripts/m1_3_audit.py
# Plan：当前路由应保留未准入来源阻断，不签发授权。
& $python -m verdantrock_leads.cli leads plan --country SG --region sg_west_tile8 --industry ready_mix_concrete_manufacturer
# Verify：当前应得到 SG 地点0；不运行 collect/search/旧批次Execute。
& $python -m verdantrock_leads.cli leads query --country SG --provider overture
```

`CODEX_SANDBOX_NETWORK_DISABLED=1` 的 Codex 通道不能运行真实采集。未来只在用户确认允许出站 HTTPS 的独立 Windows PowerShell 环境执行；不清除限制变量、不改代理出口、不关闭 TLS。

未来取得授权、真实文件及获审许可后，可使用**隔离副本**的以下入口；占位路径必须换成实际已批准文件，不能据此签发许可：

```powershell
& $python -m verdantrock_leads.cli leads --database '<isolated-leads.sqlite3>' --osm-database '<isolated-osm.sqlite3>' --write-isolated --overture-permission-json '<reviewed-map-permission.json>' import-map-sample --input '<projected-sample.json>' --manifest-json '<sample-manifest.json>'
& $python -m verdantrock_leads.cli leads --database '<isolated-leads.sqlite3>' --osm-database '<isolated-osm.sqlite3>' --overture-permission-json '<reviewed-map-permission.json>' query --country SG --provider overture
```

副本应使用 SQLite backup API 取得一致快照，不在活动数据库上粗暴复制文件。样本清单含官方资产URL、精确release、SHA256、接收时间、授权引用及synthetic标志；它是声明，必须核对真实调用回执。真实样本不能混入 fixture 目录作为验收来源。

## 业务验收与异常

- 成功不以固定企业数衡量：正式官方输入及许可可追溯，按范围标准化、去重并有正确回执；允许合法空结果。
- 地点/登记主体不合并；名称只是建议证据。只有获准的独立企业业务资料明确对应 UEN 与地点后才人工确认经营关系；生产/工厂/销售维度另审。
- 一批真实样本在本地重导验证幂等，不为此追加网络请求。
- 失败/超时不重试；请求结果不确定保留对账状态；资源截断为 partial，不把样本当全量；无真实输出时关联 unknown。
- 本方案不启用每日调度、不要求新加坡全境或所有七家都匹配、不获取联系方式、不批准正式关系写入。

**当前结论：离线消费与关联入口可用；真实采集尚需新授权、当前资产/许可证据以及可验证的实际传输门禁。**
