# ACRA 操作说明（Windows PowerShell）

所有命令在现有项目根目录运行。无需增加依赖，沿用 Python ≥3.12 和现有虚拟环境。本机实际验证为 Python 3.14.5。

## 离线查看

```powershell
.\.venv\Scripts\python.exe -m verdantrock_leads.cli acra status
.\.venv\Scripts\python.exe -m verdantrock_leads.cli acra datasets
.\.venv\Scripts\python.exe -m verdantrock_leads.cli acra ssic
.\.venv\Scripts\python.exe -m verdantrock_leads.cli acra preflight
.\.venv\Scripts\python.exe -m verdantrock_leads.cli acra search-preview
.\.venv\Scripts\python.exe -m verdantrock_leads.cli acra search --dry-run
.\.venv\Scripts\python.exe -m verdantrock_leads.cli acra candidates
.\.venv\Scripts\python.exe -m verdantrock_leads.cli acra quality-report
```

预检、预览和读取命令不联网、不迁移、不领取执行标记。`datasets` 展示官方页面核对过的配置，并非声称刚完成在线发现。修改地区/分片 ID 和映射使用 `config/acra.yaml` / `config/acra_ssic.yaml`，有格式和作用范围校验。发现接口在适配器 `discover()` 中；它本身同样需要授权并消耗一次请求。当前试点不调用发现接口。

## 迁移与测试

```powershell
# 现有 migrate() 在应用 Alembic 之前创建并验证 SQLite 备份。
.\.venv\Scripts\python.exe -m verdantrock_leads.cli init-db
.\.venv\Scripts\python.exe -m pytest -q --basetemp=data/test_tmp/acra_manual_20261012
```

重复测试请使用一个新的 `--basetemp` 名称，避免 Windows 锁文件冲突。正式数据库 `data/leads.sqlite3`，独立 OSM 库 `data/osm_leads.sqlite3`；测试全部使用临时数据库。`scripts/task5_2_acceptance.py` 只有 prepare/verify，没有联网执行阶段；已有基线拒绝覆盖。

## 授权后才可以执行的试点

当前尚未获得真实 ACRA 查询授权。请先查看并批准 `search-preview` 的具体配置哈希和范围；之后创建独立授权文件（存放于已忽略的 `data/authorizations/`，不包含密钥）。授权 JSON 要包含：

```json
{
  "authorization_id": "<新的独立授权ID>",
  "actor": "<授权人>",
  "reference": "<明确授权本次C分片23951有界试点的记录>",
  "issued_at": "<带时区的授权时间>",
  "config_hash": "<已批准的search-preview配置哈希>",
  "maximum_requests": 3,
  "maximum_records": 20
}
```

这个示例不是有效授权文件。程序不会替你生成授权或复用历史授权。配置变化、授权重复和请求配额不足都阻止执行。API 测试可不带 Key；若需要，在环境变量或项目 `.env` 设置 **DATA_GOV_SG_API_KEY**，使用既有安全读取器，不使用 Google Key。

```powershell
# 仅在获得新的明确授权、创建对应真实授权文件以后使用。
.\.venv\Scripts\python.exe -m verdantrock_leads.cli acra search --execute --authorization-file data/authorizations/<授权文件>.json
```

一次元数据、一次主 SSIC、一次次 SSIC，最多 3 次总请求和 20 条接收记录，第一页、无重试。失败立即停批次。每次请求先领取账本记录，失败/取消不能复用授权。官方免费 API 的费用估算为 US$0，不改变 Google US$1 预算。字段 ID 从本次元数据解析，先验证实际 schema，再构造单代码 filter；检查服务器每条返回记录是否满足该 filter。结果不正确则停止，不试探参数或下载 CSV。

## 候选、审核和补充接口

```powershell
.\.venv\Scripts\python.exe -m verdantrock_leads.cli acra candidates --limit 20
.\.venv\Scripts\python.exe -m verdantrock_leads.cli acra candidate-detail --id <候选ID>
.\.venv\Scripts\python.exe -m verdantrock_leads.cli acra review --id <候选ID> --dimension industry --value confirmed --actor "审核人" --reason "独立证据说明" --evidence-url https://<独立证据域名>/<页面>
.\.venv\Scripts\python.exe -m verdantrock_leads.cli acra undo-review --id <操作ID> --actor "审核人" --reason "更正说明"
.\.venv\Scripts\python.exe -m verdantrock_leads.cli acra promote --id <候选ID> --actor "审核人" --reason "批准登记候选进入企业核实流程"
.\.venv\Scripts\python.exe -m verdantrock_leads.cli acra handoff --id <候选ID>
.\.venv\Scripts\python.exe -m verdantrock_leads.cli enrich status --company-id <企业ID>
```

`promote` 只批准登记候选进入核实流程，不意味着有效客户；它创建独立公司和名称字段证据，不创建虚构坐标/工厂。相同 UEN 只有一个候选和一个公司，不同 UEN 永不自动合并。历史观察追加保存，旧版本不会覆盖较新登记观察或已审核公司名称。跨来源只保存疑似关联的标识和规则原因，OSM 内容仍留在 ODbL 库，Google 内容不参与匹配。

已准入候选被撤回后，不能直接重复 `promote` 绕过拒绝。须先用 `review --dimension candidate --value unknown` 或撤销原复核纠正拒绝，再由 `promote` 重新核查权限并记录重新准入操作；复用原企业 ID。增加地点不会改变 ACRA 来源身份或绕过销售审批。质量报告的销售资格数量沿用任务4实际导出门槛，历史批准被撤回后不继续算作合格。

生产、工厂、行业与销售分别用 `acra review` 的 dimension 审核。注册身份之外的确认需要独立证据。存在、联系方式、采购需求继续使用 `enrich verify-company`，四项判断独立。销售审批要求已确认行业、生产和独立存在，销售导出还需企业行业/存在核实及字段证据批准；缺少这些证据不能导出为销售客户。

```powershell
.\.venv\Scripts\python.exe -m verdantrock_leads.cli enrich verify-company --company-id <企业ID> --dimension existence --value confirmed --actor "审核人" --reason "独立存在核实" --evidence-url https://<独立证据域名>/<页面>
.\.venv\Scripts\python.exe -m verdantrock_leads.cli enrich website --company-id <企业ID> --url https://<已独立获得的官网>/ --provider manual --actor "审核人" --reason "独立官网证据"
```

网站身份和访问/保存权限继续按任务4的 `verify-website` / `permit` 流程处理，本任务不执行网站请求。地址全部暂缓，个人、个体经营及来源未明字段不落库。企业登记使用需标明 ACRA、数据发布/观察时间及 [Singapore Open Data Licence 1.0](https://data.gov.sg/open-data-licence)，不得暗示政府背书。
