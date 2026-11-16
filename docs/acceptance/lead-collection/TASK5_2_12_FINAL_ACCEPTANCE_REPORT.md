# 任务5.2.12｜B/A/C真实采集最终验收归档

归档日期：2026-10-15（Asia/Singapore）。执行地点为用户确认的独立Windows PowerShell；本轮Codex仅只读审计和写报告，新增HTTP为0，未重跑Execute或消费剩余额度。

## 1. 最终结论

**本批次有界技术执行、官方数据获取、字段/身份校验、活跃候选暂存、复核创建和同批本地重复导入验收通过。** B/A的指定过滤文件处理完成；C为获授权的前20条样本，partial保护正确，**C完整过滤结果尚未采集完成**。没有新增已确认生产企业或正式销售客户。

不能将总体phase=completed解释为三个任务均完整覆盖，也不能将4个登记候选解释为4家实际工厂。

| 任务 | 状态 | HTTP | Poll | CSV字节 | 处理行 | 活跃/非活跃 | 新候选/新复核 |
|---|---|---:|---:|---:|---:|---:|---:|
| B / primary 23951 | completed | 5 | 1 | 275 | 1 | 0 / 1 | 0 / 0 |
| A / secondary 23951 | completed | 5 | 1 | 357 | 1 | 1 / 0 | 1 / 1 |
| C / primary 23959 | partial | 5 | 1 | 2467 | 20 | 3 / 17 | 3 / 3 |
| 合计 | 2 completed + 1 partial | **15** | **3** | **3,099** | **22** | **4 / 18** | **4 / 4** |

B为Primary23951、A为Secondary23951、C为Primary23959；法人过滤均Local Company。22条处理记录为22个不同有效UEN；与本轮之前已知UEN无重叠。B非活跃记录不进入活跃候选库。

## 2. 身份、授权与版本绑定

- authorization_id：acra_batch_task5_2_12_838862dd-bb07-47bd-8733-d2bcb99bc7a6
- execution_id：8d4533fe-5b1e-4d3c-bc20-4b99e3cc3c96
- 固定业务Hash：d60635bd70889cc5cc69d623091e7616e003639f698f46791ec8e8b38e05fd76
- 锁定执行Scope Hash：d9815ad75bc249805fe71fbae491f9f2bc92850d92b747e85d602bcc789a76f8
- 时间：2026-10-15 16:40:19.239–16:43:11.685（+08:00），总体约172.446秒；各HTTP记录耗时合计6.988秒，二者不可混用。

已核对baseline中的授权、data/authorizations/下原授权文件、claimed标记、任务库version_batches及15条SQL调用。授权文件一致、执行ID/claim对应，业务Hash及执行Hash独立重算一致；按当前已验证版本重新生成的三个稳定任务ID与真实记录相符，没有随机换ID或改旧Scope Hash。

| 分片 | 稳定任务ID | 锁定版本（UTC） | 字段/版本复核 |
|---|---|---|---|
| B | 501a4e97-544f-5984-a4ba-36f367d40214 | 2026-10-14T09:16:54+00:00 | 初次与下载前完全一致，九字段兼容 |
| A | 0d27487a-8a67-5ced-8a46-1d33ea8ccd85 | 2026-10-14T09:17:16+00:00 | 初次与下载前完全一致，九字段兼容 |
| C | 2cd2fa5a-a76c-52ab-a02a-fb85c9cbe104 | 2026-10-14T09:16:59+00:00 | 初次与下载前完全一致，九字段兼容 |

以上版本对应新加坡时间B 2026-10-14T17:16:54+08:00、A 17:17:16+08:00、C 17:16:59+08:00。各分片有独立c_*元数据映射；未把C映射套给A/B。配置分类体系为SSIC2025、规则acra-batch-2026-10-13-v1；元数据时间戳是数据发布版本，不是对SSIC分类版次的独立认证。

## 3. 调用与资源验收

- 15/18次HTTP尝试，3/6次Poll；各任务5/6次请求、1/2次Poll。
- 6次Metadata（各分片首次发现+下载前复核）、3次Initiate、3次Poll、3次文件GET，全部status=ok；9次HTTP200、6次HTTP201，不能笼统写成15次200。
- 15个调用ID唯一，原result与任务库调用逐条完全一致；无不确定/失败调用、自动重试或额外Collection查询。
- 三文件275、357、2,467字节，均低于2MiB，总3,099低于6MiB；全部响应体计86,137字节，与CSV字节指标分开。
- 每任务处理1/1/20行，均≤20，合计22≤60。C至少返回21行，总返回量未知，**22只是处理量**；整批已知返回行数下限为23，额外行的UEN及状态未校验。
- 剩余3次HTTP和3次Poll未消费，不能视作下一次采集授权。
- 费用账本估算US$0；未核对官方账户账单，无Google或商业API。

九字段列投影、Local Company及目标主/次SSIC在运行时由既有校验器验证；归档又对22条已留存来源观察DTO重验UEN、实体类型、SG、精确SSIC、company_name事实范围及无地址状态，全部通过。原始CSV/签发URL未持久化，因此本轮不声称重新解析原始CSV字节或数清C所有行。

## 4. 新增候选与业务边界

新增候选为AUTO LEAN PTE. LTD.、CEMAC TONG (PRIVATE) LIMITED、CEMENTONE (S) PTE LTD、CPP GLOBAL PRODUCTS PTE LTD。完整UEN、稳定候选/复核ID、描述问题及核实清单见 [最终质量报告](TASK5_2_12_FINAL_DATA_QUALITY_REPORT.md)。

四条均Live Company、Local Company，保持staged；industry/production/factory_confirmation=unknown、sales_approval=pending、company_id=NULL，四条复核事项open。名称/登记SSIC仅提供登记候选证据，未批准制造商、工厂或销售资格，未自动建立正式客户主档。

| 粒度 | 采集前→采集后 | 本轮含义 |
|---|---|---|
| 正式companies | 5→5 | 原业务主档，不能自动解释成已确认法人或销售客户 |
| ACRA活跃登记候选 | 3→7 | 新增4条，7条仍全部待独立核实 |
| 人工复核事项 | 42→46 | 新增4条open，不是4次已完成人工确认 |
| 本批次已独立确认生产企业 | 0 | 未进行独立业务证据核实 |
| 本批次正式销售资格 | 0 | 无新增准入，pending不等于拒绝 |

## 5. 去重与关联验收

真实处理22个不同UEN，新观察UEN22，其中18非活跃仅作登记观察，活跃4暂存。首次导入的同源/跨规则/跨分片/跨行业已知重复均0；没有真实跨分片同UEN或跨任务重复案例，不能据此宣称已真实验证这些合并场景。

原执行使用相同内存CSV通过同一导入链本地重放：B/A/C分别识别1/1/20条同源重复，新增候选0、新复核0；主库和任务库行哈希完全一致，额外HTTP0。归档只核对这些既有重放证据及代码，**没有再次导入或修改数据库**。

新增industry_links为25行，不是25家企业：22个UEN中3个非活跃UEN在同一登记行包含多个已映射SSIC，形成额外3个关联。这是单行多行业关联实测，不是跨规则重复实测。详情及27条累计关联、changes日志的口径见质量报告。

## 6. Partial原因与验收限制

C文件正常下载且未触发2MiB限制；parse_projected_csv在20行后发现额外记录而设置sample_truncated=true，任务状态partial。原始文件未保存，不能在归档中继续解析未处理部分；不重新下载、不修改partial标记。

下一次若用户希望完成C，可单独批准同一分片/23959/Local Company/九字段、保留2MiB但提高有界处理行上限的新试点（例如100行，仅建议）。新额度、资源范围、Scope Hash和确定性任务ID必须重新审阅，保留本次partial；不能复用本次剩余额度或更改旧标记。100行也不能预先保证完整，仍需EOF/实际总行数证明。详见 [下一阶段建议](TASK5_2_12_NEXT_STAGE_RECOMMENDATIONS.md)。

## 7. 历史完整性与本轮只读验证

重新运行的是专用入口**verify**，并对该进程阻断socket与Requests实际发送；没有prepare/execute、迁移、恢复或新授权。原integrity.json与本次只读verify结果完全一致，所有历史保护检查仍true。

- 三库integrity_check=ok，foreign_key_check错误0；revision保留0007 / osm0001 / acra_batch0002。
- 原5条正式企业、27条OSM、38个Google Place ID、旧3条ACRA候选、旧42条复核、33条字段证据和21项独立核实计划完整保留。
- 旧候选DTO变化0，身份及人工标志不变；来源观察和历史授权/预算/调用/claimed均保留。
- 此次真实采集的预期增量为候选4、复核4、主库ACRA观察4；任务库新job3、grant1、calls15、行业关联25、record_states22、观察日志changes22、schema_history3、version_batch1等，详见原integrity。
- 原主库acra_calls仍10，本批次15次调用存于独立任务库calls，不在两处相加重算本批请求量。

历史完整回归JUnit为**532通过、0失败/错误/跳过**，时间2026-10-15T16:02:35+08:00，发生于真实批次之前。本次无代码修改，未重跑全套测试，采用新的只读审计断言和文档检查，不把旧532项当成本轮重新执行。

## 8. 尚未真实验证

跨分片/跨规则同UEN重复合并、同一UEN在不同任务命中新行业、真实状态/行业变更后的重新复核、waiting耗尽Poll后的恢复、网络中断/不确定Initiate恢复、短期URL过期、真实版本漂移停止、超大文件边界等未由本批真实实例覆盖。已有离线测试与本批正向结果不能替代这些真实场景。

C剩余记录/完整过滤覆盖、全国27分片覆盖、制造/工厂/合法联系方式/采购需求及销售准入均未验收；没有人工标准标签，不提供Precision/Recall或全国召回率。

嵌套plan仍有mode=dry_run、actual_authorization_created=false、B disabled等规划时快照标志，实际phase/授权/账本/jobs已完成执行。这是回执语义缺陷，不能当成未执行证据；本轮保留原文件，建议后续用兼容的planning_snapshot与execution_state分离展示。

## 9. 调用清单与证据

| 序号 | 分片 | 阶段/操作 | HTTP | 响应字节 | 调用ID |
|---:|---|---|---:|---:|---|
| 1 | B | discover / metadata | 200 | 12853 | 723055d1-fda5-40dd-b963-022256b21e21 |
| 2 | A | discover / metadata | 200 | 12840 | c810eb29-b70f-4a1c-8b6b-b1da3619e6e1 |
| 3 | C | discover / metadata | 200 | 12846 | 9fd5f4a5-3dc7-4bb0-b799-8f0c15b02343 |
| 4 | B | execute / initiate_download | 201 | 103 | cd9e475b-dc34-4fc4-9154-05329fd50448 |
| 5 | B | execute / poll_download | 201 | 1883 | aa38f19d-8ec4-4237-bd34-a8a494fd353f |
| 6 | B | execute / metadata | 200 | 12853 | c2f46523-9d69-44a9-a56d-7c82008542ac |
| 7 | B | execute / download_file | 200 | 275 | b51e63e8-b1f7-4aba-8f5e-6c6e6a7d907d |
| 8 | A | execute / initiate_download | 201 | 103 | 69328ad0-71d0-475a-a252-688411e29c37 |
| 9 | A | execute / poll_download | 201 | 1883 | de63b461-b9b9-47c4-9726-dce6572983a7 |
| 10 | A | execute / metadata | 200 | 12840 | e27f9fa7-e650-4a10-a992-96a6bfc82d1b |
| 11 | A | execute / download_file | 200 | 357 | ba37b8cd-135d-4993-a9be-53db371c9c8f |
| 12 | C | execute / initiate_download | 201 | 103 | 2e3d154d-2af9-44c9-84b9-c375a9b0010a |
| 13 | C | execute / poll_download | 201 | 1885 | e6729763-d15d-4c6b-971d-f059dafb3fbe |
| 14 | C | execute / metadata | 200 | 12846 | 7fa51ea5-f53a-4419-b09c-7d101ed9b5bc |
| 15 | C | execute / download_file | 200 | 2467 | c283645d-03aa-47c3-9647-765cbcad6e58 |

来源： [真实结果](../../../data/diagnostics/task5_2_12_result.json)、[原完整性报告](../../../data/diagnostics/task5_2_12_integrity.json)、[原基线](../../../data/diagnostics/task5_2_12_baseline.json)、[本轮安全审计](../../../data/diagnostics/task5_2_12_final_archive_audit.json)。登记数据来源ACRA / data.gov.sg，许可记录Singapore Open Data Licence 1.0，署名及非个人字段限制保留；本次没有重新进行外网许可审查。

已完成归档，等待用户决定下一阶段。不启动新HTTP、全国采集、调度、共享后台或桌面开发。
