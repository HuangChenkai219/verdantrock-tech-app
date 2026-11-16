# Task 5.1 验收报告

日期：2026-10-12。本阶段代码、官方来源调研和离线验收完成；**没有进行新的真实企业查询、Overpass 复测、付费 API 或大文件下载**。新加坡采集恢复、真实地区 PBF 和商业供应商效果尚未联网验收；等待下一步指定来源及新的明确授权。

## 1. 审计结果

| 来源/模块 | 现有能力和限制 |
| --- | --- |
| Overture | 官方版本化 Places v2、分块/行政边界、taxonomy/basic_category、主体/地点/来源分离；保留既有许可检查与去重。历史 Task2 四块完成：132,210 次记录读取、95,224 次边界内读取、6 次候选观察；次数含跨块/历史重复，不代表唯一企业；正式主体5条。 |
| OSM 在线 | 标签 YAML → Overpass nwr 查询 → out meta center；node坐标、way/relation bbox center，不把地图要素直接视作法人。生产标签匹配及数据存入独立 ODbL 库；公开 Overpass 可受服务负载/限制影响。 |
| Google | 新旧38个 Place ID与所有授权标记保留；内容隔离和受限持久化阻断不变。未调用 Google、未改变 US$1 预算。 |
| Planner | 历史单次执行原子 claim 保留；failed/stopped不会改作完成。恢复建议为新UUID的未授权计划；未重用旧 ID。 |
| 企业补充/审核 | 字段证据和企业/设施/独立核实维度保持；本轮没有批准客户或联系方式。商业信封只是未来桥接接口，尚不写任务4证据表。 |

### 新加坡 HTTP 504

任务 `97c6271e-3330-525d-b9d6-debd00e75216`，UTC 2026-10-12T09:03:55.981257+00:00 至 2026-10-12T09:03:57.684482+00:00；一次请求约1.675秒，`api_http_504`，status=stopped，data_available=false，无重试。原地理分块 tile_index=8 / grid_size=4，bbox=[103.72613079999996, 1.3299808999999998, 103.84691169999996, 1.40041635]，行政边界 `SGP-ADM0-21272760:21272760B53444952688840` / `ODbL-1.0`，max_records100，max_pages1，OSM标签查询不是 Google 文本检索。

原端点 `https://maps.mail.ru/osm/tools/overpass/api/interpreter` 保持。QL timeout≤25秒、服务端 maxsize16MiB，客户端 timeout30秒/成功响应8MiB/重试0/每任务1次/每日5次/最短间隔5秒。504只确认网关超时类别；缺少上游日志和服务端诊断，**根因 unknown**，没有据此认定固定故障服务器、DNS失败或当地零企业。该分块未完成，未签发第二次请求。

## 2. 已实现

- **Local OSM Extract**：可选 pyosmium/osmium + psutil；PBF头、SHA256、ODbL声明、署名、版本/下载日期、国家声明预检；原生进程解析节点、道路及可组装 multipolygon/boundary area，保持 node/way/relation ID、几何类型与对象版本。行政多边形与 bbox 相交筛选；代表点来自有效在范围内几何。
- 32MiB文件、100k primitive、30秒、采样RSS256MiB、结果内容8MiB、候选数量限制。资源截止或未解析关系不能声称全部覆盖；RSS是采样，非OS硬隔离保证。pyosmium面积组装可能双遍，primitive计数不含原生关系预扫描。[官方几何文档](https://docs.osmcode.org/pyosmium/latest/user_manual/03-Working-with-Geometries/)。
- 本地入库在修改前 SQLite 备份；重复来源ID幂等。旧、同或未知版本保留现有内容；高版本追加扁平观察历史和此前分类证据、更新当前评价。人工复核列保留。显式 `osm-local` 和兼容 Provider `mode=local` 都使用受保护保存，兼容CLI本地模式只读缓存边界。
- 在线故障分类覆盖429/500/502/503/504、typed DNS/超时/连接/中断；不记录任意错误消息。重试由Limits控制，每次重新预留配额、有界退避，支持数字及HTTP-date Retry-After，超过等待上限停止。429不重试、不自动切端点。新增端点配置全部pending，没有因配置列表自动得到使用权限。[OSM端点/服务政策](https://wiki.openstreetmap.org/wiki/Overpass_API)。
- `recovery`保留父任务、故障时间、类别和未完成范围，生成新UUID的awaiting_new_authorization / awaiting_local_manifest建议；不是可直接复用旧executor签名的执行任务。
- 商业 **EnterpriseDTO** 区分法人/分支/设施/地点；注册编号、所属集团、规模、主营行业和联系资料是可选字段。每字段源URL、原始字段、观察/更新日期、证据类别和许可粒度保留；四种人工确认不互相替代。
- **RightsGrant** 精确按供应商/产品/数据集/国家/身份/字段、用途/期限/保留/CSV权限检查；unknown、拒绝、到期、marketing restriction阻断。电话/邮箱须公开业务联系人证据。无真实商业客户端、无正式数据库写入器；示例明确synthetic，正式入口拒绝。
- 供应商档案/评分、数据源健康/模式/文件预检/能力/权限/预算/离线计划/质量CLI。凭据仅检查环境变量存在，不打印值、长度、片段或指纹；没有读取/显示现有 Google 密钥。

## 3. 实际执行与资源

| 项目 | 结果 |
| --- | --- |
| 新真实 Google/OSM/Overture/商业 API 请求 | 0 / 0 / 0 / 0 |
| 真实 PBF 下载/导入 | 0；工作区没有适合的真实本地文件 |
| 官方网页调研/依赖安装 | 已执行；这不是企业API验收。Windows venv安装 osmium4.3.1、psutil7.2.2；可选依赖避免影响其他来源 |
| 合成PBF原生解析 | 564 bytes，8 primitive，2 derived area，3 个样本候选；node/way/relation三种标识，1个范围外、1个未组装关系 |
| 合成解析耗时/RSS | 2.13秒 / 116.18MiB采样峰值；正式记录写入0 |
| 新请求费用 | US$0；历史账本保守预留US$0.128、上限US$1、账本剩余US$0.872不变，不等同Google账单 |

上述3个合成候选仅验证解析技术，不列入真实质量报告。测试中的重复导入/新旧版本更新均使用独立测试库。没有下载全球数据，也没有执行新加坡历史任务。

### 大文件计划（未执行）

[Geofabrik MY/SG/Brunei官方文件](https://download.geofabrik.de/asia/malaysia-singapore-brunei.html)本次页面显示约240MB（约251,874,432 bytes，快照时间2026-10-11T20:21:06Z），超出32MiB护栏。建议预留至少2GiB磁盘给原始文件、临时裁剪、索引、备份；这是规划估算，不是实测资源需求。完整区域文件本轮解析能力不予开放：先另行授权下载、确认磁盘/内存，然后有界生成关系成员完整的小提取或另行测试更大资源策略。当前不得把30秒/256MiB小文件测试推广为整地区吞吐保证。公共Geofabrik PBF可能去掉用户/changeset等贡献者信息；缺失保留空值。[下载说明](https://download.geofabrik.de/)。

## 4. 自动化测试

最终命令：

```powershell
.\.venv\Scripts\python.exe -m pytest -q --basetemp=data/test_tmp/task5_1_delivery --junitxml=data/diagnostics/task5_1_delivery_tests.xml
```

**278 passed，0 failed，0 errors，0 skipped**；原有223项保留，新增加55项。测试为离线故障/合成PBF/临时数据库测试，未替代真实供应商或地区验收。

记录：新模块先运行RED（不存在/错误行为），修复后GREEN。期间定位并修复CLI边界字段source_id/boundary_id错误；最终审查的旧PBF降级、HTTP-date退避、本地兼容入口联网边界三个Important均补回归验证，另补安全本地错误码。覆盖资源截止/国家/哈希/许可/几何、幂等/版本证据、源隔离/正式合成阻断、模型/字段许可/身份复核、费用/缺密钥、历史标记/只读CLI。实际环境Windows Python3.14.5；没有宣称macOS或所有Python版本均已实测。环境现有venv有Python路径提示，命令均成功退出；新环境可按操作文档安装。

测试机器证据 `data/diagnostics/task5_1_delivery_tests.xml`；原生合成解析和完整只读证据 `data/diagnostics/task5_1_final_evidence_7cf25b3fbea24ceda957dd5c19cdc58b.json`。

## 5. 历史完整性及迁移

两库SQLite integrity_check=ok、foreign_key_check=0；正式revision0006、OSMrevisionosm0001不变。**本轮不需要新schema迁移**：复用JSON provenance与独立OSM表，版本历史采用扁平JSON观察。已备份两库；全部表历史行哈希、数据库文件SHA256、任务1–5历史JSON标记、Google限制和完整调用/claim快照都严格一致。5公司、27OSM、38GoogleIDs、39open复核及33字段证据均未变化；没有实际商业数据入库。

备份：

- `data\backups\task5_before_task5_1_ea60a59d-7257-4418-9694-8af881eb07e7_leads.sqlite3`
- `data\backups\task5_before_task5_1_ea60a59d-7257-4418-9694-8af881eb07e7_osm_leads.sqlite3`

## 6. 文件和接口交付

| 路径 | 本轮内容 |
| --- | --- |
| src/verdantrock_leads/multi_source/osm_local.py | 原生本地worker、manifest/资源/预检、行政几何、备份和幂等导入 |
| multi_source/reliability.py | typed故障、端点/退避模型、未授权恢复建议 |
| multi_source/offline_cli.py | 新离线来源命令与只读预览 |
| multi_source/http.py / osm.py / service.py / types.py / cli.py | 兼容模式、安全诊断、HTTP-date等待、正式合成阻断、资源统计、缓存边界 |
| multi_source/odbl_store.py | 本地对象版本保护、旧观察/分类证据保留；在线原save默认兼容 |
| b2b_sources/models.py / adapter.py / catalog.py / quality.py | 企业DTO、字段许可、离线例子、预算/凭据、选型与真实只读质量 |
| config/b2b_providers.yaml / source_reliability.yaml | 8产品完整评价、评分证据；pending端点和退避配置 |
| pyproject.toml | 可选osm-local依赖 |
| tests/test_task5_1_*.py | 新测试，不删改原223项 |
| scripts/task5_1_catalog.py / task5_1_acceptance.py / task5_1_reports.py | 重现调研配置、只读核验/合成解析、报告生成（无供应商HTTP） |
| docs/plans/task5_1-provider-reliability.md / docs/TASK5_1_OPERATIONS.md / README.md | 计划/验证记录、PowerShell与权限/资源操作说明 |
| TASK5_1_PROVIDER_COMPARISON.md / TASK5_1_DATA_QUALITY_REPORT.md / 本报告 | 最终三份交付 |

Git中任务3–5此前已存在的修改未回退、未覆盖；没有commit、push、购买服务或正式发布。

## 7. 复跑与后续

最简单离线检查：

```powershell
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources quality-report
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources vendors
```

完整安装、健康、权限、费用、文件预检、本地Dry Run和恢复命令见 `docs/TASK5_1_OPERATIONS.md`。供应商逐项权限/价格/证据及最多三个调查对象见 `TASK5_1_PROVIDER_COMPARISON.md`；真实企业/联系/许可/复核/重复质量见 `TASK5_1_DATA_QUALITY_REPORT.md`。

建议下一阶段首先选ACRA身份小试，或取得Kompass/CIDB明确用途许可的小样本；先匹配法人ID/集团/设施并人工确认主营生产业务，再补充公司官网、总机、通用邮箱的独立证据。许可通过和有效客户确认必须分别完成。仍未解决：真实PBF覆盖/大区域资源、未组装非面积关系、供应商MY/SG覆盖和联系人真实性、合同终止保留权、零已确认客户。不得因此编造提高的召回率或有效客户数。

本阶段停止；不启动额外查询、全球扫描、调度、UI、云端或泛微同步。
