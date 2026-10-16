# 任务5.2.9｜执行摘要

日期：2026-10-14（Asia/Singapore）。

**版本机制已完成并通过离线验收；三任务真实企业采集因首个网络错误未完成。**

## 执行顺序及状态

1. 审计旧Scope Hash及任务5.2.8失败/未执行历史。
2. 实现固定业务授权、元数据发现、一次性版本绑定、共享预算和下载前版本复核；复用原下载和企业处理链路。
3. 新增12项回归；原468项保留。执行前480 passed，228.96秒。
4. 创建三库备份，安全将ACRA任务库0001升级0002；正式库0007和OSM osm0001不变。
5. 建立独立固定授权、执行ID及claimed标记。
6. 首次B metadata尝试发生network_error，没有HTTP响应；停止全批。未发起第二次请求，A/C未调用。
7. 请求后历史数据检查通过；最终480 passed，204.79秒。
8. 输出三份报告，不扩大采集。

普通PowerShell命令通道未返回后，备用只读检查确认准备标记未创建；通过直接Python进程完成准备。该通道的首次联网尝试未取得响应。没有重跑真实入口或改用其他接口试探。

## 资源和身份

| 项目 | 授权 | 实际 |
|---|---:|---:|
| 调用尝试（含首次metadata） | 18 | 1 |
| HTTP响应 | — | 0 |
| Poll | 总6，每任务2 | 0 |
| 文件接收 | 总6MiB，每文件2MiB | 0 |
| 企业处理 | 总60，每任务20 | 0 |
| 新候选/复核/行业关联 | 不预设企业数 | 0 / 0 / 0 |
| 费用估算 | US$0 | US$0，未核账单 |

执行ID：ca018975-172a-49f5-90ff-7c6dc7a60bfd。

授权ID：acra_batch_task5_2_9_82c7ebd2-9b92-442d-a4cc-84675af00b55。

固定Hash：d60635bd70889cc5cc69d623091e7616e003639f698f46791ec8e8b38e05fd76。

新调用ID：a5d2cce2-0352-4643-b6d9-3c754ad8ed78。首次元数据未取得，因此 locked Hash=NULL，没有生成新版可执行任务。不是source_version_changed_replan，也没有服务器409证据。

## 三个指定任务

- B / d_3a3807c023c61ddfba947dc069eb53f2 / Primary23951 / Local Company：发现阶段失败，B仍disabled。
- A / d_8575e84912df3c28995b8e6e0e05205a / Secondary23951 / Local Company：未执行。
- C / d_c0650f23e94c42e7a20921f4c5b75c24 / Primary23959 / Local Company：未执行。

均未绑定当前版本。没有Initiate、waiting、partial或可继续Poll的下载任务。当前版本、CSV返回数及行业质量unknown；实际接收0不代表合法空查询。

## 完整性

正式企业5、OSM27、Google IDs38、ACRA候选3、复核42、字段证据33保持。旧候选DTO和人工标志无变化；旧任务、授权、Scope Hash、观察、预算及执行标记保留。三库integrity_check=ok、外键错误0。

仅新增固定授权1、调用1、version_batches1、version_selections3、version_calls1。没有新企业、复核、来源观察、schema_history或job。已记录本次失败，不能删除标记后重跑。

## 不联网复核命令

```powershell
Set-Location 'D:\Thoma\Codex files\verdantrock-tech-app'
$py = '.\.venv\Scripts\python.exe'
& $py scripts/task5_2_9_version_trial.py verify
& $py -m verdantrock_leads.cli acra batch status
& $py -m verdantrock_leads.cli acra batch quality
```

准备及真实execute入口已被标记保护，不提供无授权重试命令。

## 下一步

现有回执只保留network_error，没有具体网络异常类别、HTTP状态或服务器错误正文。离线请求准备、证书文件和标准Requests/socket方法检查正常，不能据此确定DNS、代理、连接、TLS或执行通道权限的具体问题。

恢复前应核实具有联网权限的执行通道，补充安全的网络异常类别诊断；新的单次B metadata诊断需要明确授权。当前不重试，不消耗剩余17次，也不使用历史授权。

若重新授权完整三任务，保持原Dataset ID、条件及九字段，仍为18次含首次metadata、6Poll、6MiB、60行，新独立记录且首次快照锁定后不重绑。业务验收仍需实际文件、身份/过滤/许可和UEN验证；不扩大全国扫描、定时、云端、泛微或桌面软件。

[完整验收](<D:/Thoma/Codex files/verdantrock-tech-app/TASK5_2_9_ACCEPTANCE_REPORT.md>) · [数据质量](<D:/Thoma/Codex files/verdantrock-tech-app/TASK5_2_9_DATA_QUALITY_REPORT.md>) · [真实结果](<D:/Thoma/Codex files/verdantrock-tech-app/data/diagnostics/task5_2_9_result.json>) · [最终测试XML](<D:/Thoma/Codex files/verdantrock-tech-app/data/diagnostics/task5_2_9_final_tests.xml>)。
