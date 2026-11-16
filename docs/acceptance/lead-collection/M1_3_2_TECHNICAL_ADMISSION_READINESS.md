# M1.3.2｜TechnicalAdmission准入准备

审核时间：2026-10-17T16:42:58.166307+08:00（新加坡时间）。仅使用本地已保存证据，本轮外部HTTP=0；不运行Prepare/Execute，不修改正式库、旧授权或Scope。

**最终结论：WAIT。** Discovery审计通过，但单资产新加坡覆盖证据及精确资产许可审核尚不足，不生成或签发TechnicalAdmission，不自动推进。

## 明确门禁结论

- **PASS（已核实部分）**：五次Discovery审计与原UsageLedger一致，三份本地文档hash一致，16资产元信息完整，原ID/Scope/执行目录有效且无待对账；技术原始内容接收风险确有原批准。
- **WAIT（整体）**：缺可靠SG单资产定位、对应混合许可完整审核及真实审核人的准入确认。
- **BLOCK证据**：没有发现整个来源已被明确禁止；当前不能执行是未满足门槛，不夸大为已经证明法律或服务不可用。

本轮**未生成TechnicalAdmission JSON草稿**，因为用户要求只有证据充分才生成；没有带空asset/虚构reviewer的伪可执行文件，也没有把technical_use自动置为permitted。

## 现有模型字段核对

本地只读检查TechnicalAdmission及validate_technical；不调用后续check_metadata或execute。

| 字段 | 本轮可确定内容 | 状态与限制 |
|---|---|---|
| release | 2026-09-23.1 | 已核对检查点及本地指南路径 |
| asset | 不填写/未选定 | 缺SG覆盖及精确资产许可证据 |
| document_sha256 | 三份实际hash，见Discovery报告 | 全部重算一致 |
| license_url | 模型只接受https://cdla.dev/permissive-2-0/ | 不是全部混合许可已合格的证明 |
| technical_use | Pending；不能填permitted | 尚无完整单资产审查 |
| reception_basis | explicit_bounded_content_approval可作为接收依据 | 原授权包含有限潜在敏感footer接收批准 |
| expected_footer_sha256 | None | 此模式不要求；没有真实预期hash，不虚构 |
| evidence_reference | 待精确资产完整审核材料 | 本轮四报告可作为依据的一部分，不能替代缺失证据 |
| reviewer | 待真实审核人 | 不复用原授权操作人冒充技术许可审核人 |
| approved_at | 待实际审核确认时间 | 当前报告时间不是准入批准时间 |

九字段实际schema、footer是否合格是未来技术检查的目标；不能因为尚未读取footer而要求预先证明其内容，制造循环前置条件。真正未满足的是技术检查前的单资产选择及许可审核。业务RightsGrant仍在后续独立阶段，不提前签发。

## 后续最多3次的精确协议（当前不执行）

只对最终获审的一个原目录资产：

1. `Range bytes=0-3`，检查PAR1；
2. `Range bytes=(Size-8)-(Size-1)`，读取footer长度及结束标记；
3. 若长度F有效且F<=2MiB，`Range bytes=(Size-8-F)-(Size-9)`。

每次If-Match绑定同一个原始带引号ETag，206/Content-Range/长度/ETag逐项检查，TLS开启、重试0、重定向0。所有尝试先在原UsageLedger预留；未知请求保留对账，不重复发送。失败、长度超限、未知结构或许可不合格立即停。

技术实体总量最多F+12<=2,097,164 bytes，不是三次各8MiB。相应Range接收还受单响应8MiB及整批32MiB双重约束。后续所有重复metadata/业务Range仍继续消费同一24次额度，不重新Prepare或恢复备份。

## 当前与剩余

当前run=a7a21e88-7151-4204-a231-3a9eb7827dbb，已用5次/446,417 bytes，技术0次，扫描0、地图地点0、真实企业关联0；没有新增生产/销售确认。剩余请求快照19、实体33,108,015 bytes。下一阶段理论上限3次，但**当前应执行0次，保持waiting_metadata_admission**。

补齐证据后，人工审核应先检查[资产报告](M1_3_2_ASSET_SELECTION_REPORT.md)及[许可报告](M1_3_2_LICENSE_REVIEW.md)，并在原授权有效期内准备真正的准入记录。若必须新增发现URL或改变Scope，先提交最小变更审批，绝不沿用旧剩余额度扩权；本轮不申请新授权、不改原账本。

## 本轮保护与结束

只读SQL与本地文件核对，实际外部HTTP=0，Prepare=0，Execute=0，远程Parquet/footer读取=0。以实际备份比较44张非系统表，历史差异0；三库完整性正常，审计记录不被本轮改动。四份报告与本地审核证据生成后，再核对所有既有受保护文件hash，不改业务代码、配置或ADR。

完成后停止，等待人工审查。M2/M3调度、M4、桌面及真实SSO均未启动。
