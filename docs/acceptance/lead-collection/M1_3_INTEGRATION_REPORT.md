# M1.3｜双来源集成及真实数据报告

日期：2026-10-16。可检查证据：`data/diagnostics/m1_3_real_audit.json`。命令：

```powershell
Set-Location 'D:\Thoma\Codex files\verdantrock-tech-app'
& .\.venv\Scripts\python.exe scripts/m1_3_audit.py
& .\.venv\Scripts\python.exe -m verdantrock_leads.cli leads query --country SG --provider sg_acra
& .\.venv\Scripts\python.exe -m verdantrock_leads.cli leads query --country SG --provider overture
```

这些命令仅只读本地资料。写审计结果时可添加 `--output` 并指定一个不存在的新文件名；不会覆盖历史证据。

## 真实资料口径

| 指标 | 本轮核实 |
|---|---:|
| 正式历史 Company 容器 | 5（MY Overture 地点线索，不自动视作确认法人） |
| ACRA 活跃登记候选 / 不同 UEN | 7 / 7 |
| 本地 SG Overture 地点 | 0 |
| 本地 SG OSM 地点 | 0 |
| 本轮取得真实地图地点 | 0（未获新联网授权） |
| 真实跨来源建议 | 0 |
| 具有独立证据的真实关联 | 0 |
| 独立确认实际生产 / 销售资格 | 0 / 0 |

最后两项为当前记录中确认数，不能解读为企业现实没有生产业务或没有商业价值。地图地点样本不足导致关联结论 **unknown**，不代表七家不在该区域。

## 七条候选的核实清单

| UEN | 企业登记名称 | 当前关系结论 |
|---|---|---|
| 200516266D | ALLIANCE CONCRETE SINGAPORE PTE. LTD. | unknown |
| 200821841W | CONCRETE INDUSTRIES PTE. LTD. | unknown |
| 197302032R | CHINA YONGSHENG LIMITED | unknown |
| 202214760W | AUTO LEAN PTE. LTD. | unknown |
| 199200388D | CPP GLOBAL PRODUCTS PTE LTD | unknown |
| 196600224G | CEMAC TONG (PRIVATE) LIMITED | unknown |
| 198803193W | CEMENTONE (S) PTE LTD | unknown |

每家均需：合法地图观测 → 名称/行业辅助比对 → 独立官方公司业务资料或其他获准证据，明确 UEN 与地点之间的经营关系；分别核实主营产品、是否生产、工厂证据、官网及公司业务联系方式。ACRA 本次九字段不提供工厂坐标或登记地址；不能用国家中心点填充。

七条行业、存在、生产、工厂、联系方式和采购需求均保持 unknown，sales 保持 pending。原21项核实计划保留；未替员工执行任何真实确认/撤销。

## 隔离闭环的实际运行

自动化集成用明确 synthetic 的本地投影文件和隔离数据库，实际执行：旧适配器标准化 → 原入库 → 重复导入不新增 → 原名称匹配 → 关系建议 → 无证据确认拒绝 → fixture 独立证据确认 → 撤销 → Review 导出 → M3 地图查询及证据投影。

确认/撤销仅修改隔离关系日志，不提升法人/生产/销售维度。测试中的 example.invalid 证据和模拟许可不能作为真实公司确认依据。正式 API 认证仍保持 M3 原有锁定策略。

## 匹配、位置与权限的限度

- 名称相似度只是字符串证据，返回 `confidence_kind=name_similarity_only`、`identity_confirmed=false`，不是总体实体真实性概率。没有新增另一个去重/身份引擎。
- ACRA 缺少可以比较的地址/域名/坐标；本轮无法对它们进行真实关联验证，不能报告“地址已匹配”。
- 点位精度与地址类型保留 unknown，不能由有关联关系推断 production_facility。地图 POI 与登记法人具有不同 ID。
- M3 复用 `/v1/map/places?provider=overture`、`/v1/leads/{id}/places`、`/v1/leads/{id}/suggestions?provider=overture`、原复核与历史接口；默认 OSM 投影行为不变。
- Overture 字段证据包括源记录、版本、源字段、观察时间、许可；新样本额外包括声明资产与样本 hash。只有 API 获准字段的证据才输出。
- Map Search 与 Map Display 分离；本轮没有底图、SDK、瓦片请求或桌面地图。

## 尚未真实验证

SG Overture 覆盖和字段完整率、受硬 HTTP/字节预算的真实提取、真实跨来源重复/关系、真实独立证据确认、底图显示条款、正式关系持久化、真实销售导出，均未验收。测试结果不替代这些项目。
