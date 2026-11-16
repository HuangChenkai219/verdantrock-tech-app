# Task 5.1 — 离线来源检查及本地 OSM

所有以下预览命令不发 HTTP。`osm-local` 是明确的数据导入操作；导入前备份独立 ODbL 数据库，不修改正式 companies 或人工核实结果。没有真实地区 PBF 验收数据；测试中的 synthetic 文件不允许导入正式库。

## Windows PowerShell

在项目根目录执行（Python 3.12+）：

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e '.[test,osm-local]'
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources health
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources modes
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources vendors
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources vendor-check --vendor kompass
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources rights --vendor sg_acra
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources capabilities
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources budget-preview --vendor kompass --requests 1
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources dry-run --country SG --region Singapore --mode online
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources recovery --task-id 97c6271e-3330-525d-b9d6-debd00e75216 --mode local
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources quality-report
.\.venv\Scripts\python.exe -m pytest -q --basetemp=data/test_tmp/task5_1_user_run
```

已有 Python/虚拟环境无需重建。`osmium` 和 `psutil` 是可选本地解析依赖；本轮 Windows Python 3.14.5 已安装并实际执行其测试。其他模式不需要它们。没有可选依赖时，仅原生 PBF 测试跳过；验收运行必须安装该 extra，并检查无跳过。

## 小型合法 PBF 文件

先取得来源/许可明确的 `.osm.pbf`（≤32 MiB），另建 manifest。不要将本说明误当作大文件下载授权。

```yaml
source_url: https://download.geofabrik.de/asia/malaysia-singapore-brunei.html
license: ODbL-1.0
attribution: © OpenStreetMap contributors / Geofabrik
downloaded_at: '2026-10-12T00:00:00Z' # 改为实际下载日期
data_version: ACTUAL_SOURCE_VERSION
sha256: REPLACE_WITH_ACTUAL_64_HEX_SHA256
country_codes: [MY, SG, BN] # 必须符合实际文件范围
synthetic: false
```

manifest 是操作人对来源的声明，哈希仅验证文件一致性，不证明来源或许可已获授权。使用 PowerShell `Get-FileHash -Algorithm SHA256 -LiteralPath .\data\local\small.osm.pbf` 取得哈希；不要手工猜测下载日期或版本。

```powershell
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources osm-file-check --file data/local/small.osm.pbf --manifest data/local/manifest.yaml
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources osm-local --file data/local/small.osm.pbf --manifest data/local/manifest.yaml --country MY --region 'Kuala Lumpur' --max-records 100 --max-scan-elements 100000 --max-seconds 30 --max-rss-mb 256 --dry-run
# 查看 Dry Run 后，明确执行本地导入（不发网络请求）：
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources osm-local --file data/local/small.osm.pbf --manifest data/local/manifest.yaml --country MY --region 'Kuala Lumpur' --max-records 100
```

使用 Task 5 缓存且经过哈希检查的行政边界，不自动获取缺失边界。截止上限或出现无法组装的关系时，不能声称完整覆盖。原生面积组装可能两次读文件；primitive 数量不含其关系预扫描。32 MiB、100,000 primitive、30 秒、采样 RSS 256 MiB、结果内容 8 MiB 的默认上限适用于小型文件。读取是顺序遍历，处理某城市仍可能扫描城市外要素。

本地相同来源ID的旧/同/无法比较的对象版本不覆盖已有内容。更高版本保存此前内容和分类证据的扁平观察历史，当前评价与新对象版本对应；人工复核列保留，旧复核结论仍需要人判断对新观察是否适用。两种本地入口都使用这一策略及修改前备份。CLI 只输出 `local_hash_mismatch`、`local_pbf_invalid`、`local_file_limit`、`local_time_limit`、`local_memory_limit` 等安全错误码，不输出文件内容或任意异常文本。

## 恢复与权限

`recovery` 只输出新 UUID 的未授权建议，保留父任务、错误、时间和原范围；不是可直接交给旧 executor 的签名执行计划。下一次线上任务仍须新的明确授权和 Planner 配额检查。原有单次授权不可重用。

`source_reliability.yaml` 是明确端点选择/退避配置模板，各端点目前 pending，禁止自动轮换。只有审查服务用途和限制后才可设置 approved。可通过 OSM Provider 的 `options.online_policy` 使用这一经校验模型；原有 endpoint 保持兼容。是否重试仍由现有 `Limits.retries` 控制（当前 0），每次重试重新预留配额；429 不重试，Retry-After 超过配置等待上限则停止。未执行真实端点探测。

`b2b_sources.EnterpriseAdapter` 与地图 SourceAdapter 分离：法人、分支、工厂、地点分别标记；未观察字段保持缺失。RightsGrant 精确匹配 supplier/product/dataset/country/identity/field，商业内部使用、线索开发、CRM、保留权限任何未知/拒绝均阻断；CSV 另需导出许可。电话/邮箱需公开业务联系方式证据。到期授权和 marketing restriction 阻断；DTO 本身不是数据库写入授权。

离线示例只能是 `offline_example` + synthetic；没有真实供应商客户端。`prepare_enrichment` 只返回内存中的待人工审核字段信封。任务 4 的 EvidenceManager 尚不接收这些供应商，需要下一阶段另行实现授权桥接；注册编号相同只生成疑似关联，不自动合并法人和工厂。供应商预算预览不会购买服务，也不改变现有 Google US$1 上限。
