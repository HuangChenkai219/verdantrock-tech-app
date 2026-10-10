# 任务 2 数据质量评估（吉隆坡，2026-10-09）

机器可读的逐企业结果：`data/diagnostics/task2_quality.json`。评分由 `src/verdantrock_leads/quality.py` 计算，与旧 `companies.match_score` 分开。下表为 **Overture 地点线索**，尚无人工确认的企业身份或采购需求。

| 地点名称 | 行业匹配置信度 | 规则状态 | 身份识别置信度 | 地理完整度 | 联系方式观测完整度 | 真实性置信指数 |
|---|---:|---|---:|---:|---:|---:|
| Batching Plant TASEK CONCRETE Sdn Bhd | 68 | review | 45 | 80 | 33 | 59 |
| Builcon Concrete, Kuchai Lama Plant | 46 | review | 60 | 80 | 33 | 65 |
| Buildcon Concrete Matrade Plant | 83 | review | 45 | 80 | 0 | 49 |
| Unipati Concrete Sdn Bhd Sg Besi Plant | 58 | review | 45 | 80 | 0 | 57 |
| Ytl Batching Plant | 85 | matched | 55 | 100 | 0 | 62 |

“联系方式观测完整度 0”表示本次合法来源未提供网站、电话或邮箱，不表示企业没有联系方式，更不意味着商业价值为零。全部 5 条的来源可信度为 60，更新时间新鲜度为 100（距本次评估不足 90 天）；真实性指数的已知证据权重覆盖为 80/100，缺少人工存在核实信号。Overture 的 `confidence` 只作为**地点存在**信号，不参与行业匹配置信度。行业匹配得分较高仍可因证据冲突处于 `review`。完整商业价值分数保持 `null`。

行业相关、企业存在、联系方式、采购需求四项人工确认计数目前均为 **0**。5 家企业的 Overture 来源许可可识别，未知许可 0；但销售导出需行业相关及企业存在双重人工确认，因此 `--mode sales` 目前导出 **0 条**。地图来源及边界许可的后续对外使用义务见 [TASK2_ACCEPTANCE_REPORT.md](TASK2_ACCEPTANCE_REPORT.md)。

32 条真实抽样中的行业样本为 31 条，已有人工可靠标签 0。规则把其中 4 条列为复核。精确率、召回率、误判数及漏判数保持未计算，不能据这些未标注样本宣称规则准确率提高。填写 `evaluation/task2_review_sample.csv` 的 `human_label`、`label_evidence`、`reviewer` 后，再运行：

```powershell
verdantrock-leads sample evaluate --input evaluation\task2_review_sample.csv
```
