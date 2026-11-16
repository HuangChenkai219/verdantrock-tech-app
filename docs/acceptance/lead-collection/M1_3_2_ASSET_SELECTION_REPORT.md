# M1.3.2｜新加坡单资产选择审核

审核时间：2026-10-17T16:42:58.166307+08:00（新加坡时间）。仅使用本地已保存证据，本轮外部HTTP=0；不运行Prepare/Execute，不修改正式库、旧授权或Scope。

**最终结论：WAIT。** Discovery审计通过，但单资产新加坡覆盖证据及精确资产许可审核尚不足，不生成或签发TechnicalAdmission，不自动推进。

## 固定范围

SG / sg_west_tile8，bbox `[103.72613079999996,1.3299808999999998,103.84691169999996,1.40041635]`。release为2026-09-23.1，theme=places/type=place；不更换来源、不扩大区域、不轮询其他资产。

## 16个精确对象清单

所有对象URL都严格等于以下前缀加表中原样文件名：

`https://overturemaps-us-west-2.s3.amazonaws.com/release/2026-09-23.1/theme=places/type=place/`

完整URL/Size/ETag对象也逐一保存在[evidence.json](../../../data/diagnostics/m1_3_2_discovery_review/evidence.json)的assets数组。表格保留目录原顺序仅供核对，**不表示选择或优先级**。ETag带引号保留；含分段上传后缀，不当作文件MD5或footer SHA256。

| 原文件名 | Size bytes | ETag | SG目标覆盖 |
|---|---:|---|---|
| `part-00000-417d568b-a25f-57b3-9e15-9876068be5d6-c000.zstd.parquet` | 680,811,676 | `"259b020fe477b9093b0f71f07c83181b-11"` | unknown |
| `part-00001-947ef15d-91bf-56dd-a6a3-aad846cc7a28-c000.zstd.parquet` | 736,561,336 | `"2929d79c4d772321c806f58853eb5698-11"` | unknown |
| `part-00002-c0c1dd40-1cc6-5636-81da-0df43a88fa9d-c000.zstd.parquet` | 752,486,655 | `"601e7eee0654807f6cdc1c59075625ec-12"` | unknown |
| `part-00003-d872971a-e957-5cc9-a661-27396e8592fc-c000.zstd.parquet` | 758,320,439 | `"4e5d328c5a47c837a3f69a74d05bad93-12"` | unknown |
| `part-00004-4792ea94-09f0-5546-beb1-f50d71febd84-c000.zstd.parquet` | 679,312,122 | `"80877f8203cf62db1a8fb4765b2ffbe8-11"` | unknown |
| `part-00005-19ebf8b3-812f-5237-8867-7e5b47d1d6dd-c000.zstd.parquet` | 693,781,428 | `"e2afdaca282affa5ea95b31fd24d773e-11"` | unknown |
| `part-00006-4f05dab3-5982-5cee-9cd0-714856eac08e-c000.zstd.parquet` | 729,007,835 | `"66f6c56063f01ee7786ad5b9f9c04e41-11"` | unknown |
| `part-00007-61ac23fc-0af6-5d61-8c46-5776ba7e6bf0-c000.zstd.parquet` | 728,373,349 | `"e835a9408433ecacea56e8af095b7612-11"` | unknown |
| `part-00008-7a297224-4f30-5864-bfad-ebbcb6047b29-c000.zstd.parquet` | 662,849,078 | `"12e2a9249cdb7e7c9a9581ebeec5a44d-10"` | unknown |
| `part-00009-3f7e01dc-2fb9-50a7-8be5-65df80c1cdd4-c000.zstd.parquet` | 621,355,675 | `"49cbaf2531c8de94f0e80072f6bf18b8-10"` | unknown |
| `part-00010-1c7c0e0e-408b-5c7c-8dc8-a1687f22ef6e-c000.zstd.parquet` | 632,147,404 | `"402ed5d358c0ab1a8772e3946d0dc3a8-10"` | unknown |
| `part-00011-9aa07e3a-309b-5031-8820-4ec743a80d43-c000.zstd.parquet` | 632,751,442 | `"ae8a967441ee3206e6acfc18df85ce16-10"` | unknown |
| `part-00012-5e6c496a-f443-52b4-bc5e-0b71af05ae54-c000.zstd.parquet` | 669,380,586 | `"49c03fb4e4f42212f696f19db31a09f8-10"` | unknown |
| `part-00013-87182afd-1282-5a98-b777-73886b671c42-c000.zstd.parquet` | 656,760,524 | `"20a42582e7f9e3571ccaa8ed8f094583-10"` | unknown |
| `part-00014-1d36203b-4312-5a97-b9e0-5c110ae7a274-c000.zstd.parquet` | 683,038,313 | `"4c0935cec442caf01e33a8b022d7dce0-11"` | unknown |
| `part-00015-b21e3943-1706-5729-88ab-f4f5777eaae4-c000.zstd.parquet` | 679,288,164 | `"573adc5fdd73751129fc11f1b01cd16e-11"` | unknown |

全部16个URL、Size、ETag通过当前白名单结构检查，URL唯一、release前缀一致。目录检查点directory_truncated=false；只说明这次前缀目录未截断，**不是SG或行业数据完整覆盖**。大小总计10,996,226,026 bytes，单文件621,355,675–758,320,439 bytes；没有下载它们。大于响应上限不等于Range技术路径不可用，但严禁全文件下载。

## 关键缺口：不能可靠选出一个文件

- 目录只提供对象URL/size/ETag，没有每文件空间范围、国家分区、行组空间统计或针对SG的索引。
- 文件名为part序号和UUID，不包含可核实的国家/地区定位语义；不能凭序号、最小文件或猜测空间排序选文件。
- 原始STAC与目录响应未存盘；锁定根catalog结果及指南下载路径没有提供本地可复查的单文件SG覆盖映射。主题/全球范围也不能替代单资产覆盖。
- 因此selected_asset=null。没有证据证明任意一个具体对象包含批准bbox内地点，更不能证明含目标行业企业；这不是证据证明16个文件都没有SG数据。

## 预算可行性与限制

已用5次，整批/同UTC日快照剩余19次；实体剩余33,108,015 bytes。若未来已有可靠单资产证据，头4、尾8及footer最多2MiB的技术检查在3次和2,097,164 bytes上界内可预算。当前真实footer长度、结构、字段与行组解码量均unknown；仍可能第2次后因长度或第3次后因结构拒绝。不能保证取得业务记录。

本轮允许下一阶段实际请求**0次**，因为尚未达到PASS；3次只是门槛通过后已有原批次允许的技术上限，不是现在的执行批准或新额度。

## 最小改进建议

优先让用户提供已合法取得的、可验证的官方**release级资产到空间范围/行组的索引或清单**，必须能映射到上述某一精确URL和ETag/对象版本；本地审核后才可选择。空间包络相交只证明有候选覆盖，不证明一定存在bbox内目标企业，实际数据仍需后续验证。

如不存在可用本地索引，再提出有界的官方STAC子项/空间索引技术调查方案，先核实其是否真的提供文件级空间映射，不预设接口能力。现有发现分项5次已耗尽；新增端点、目录或资产定位请求不得直接塞进原Scope剩余额度，需要用户审批且保持当前历史记录。当前不实现或请求。

不得逐个试16个footer（最多48次Range，且违背单资产/3技术Range范围），不得为了定位使用未经管控的PyArrow/DuckDB远程扫描，也不改用完整CSV/GeoParquet下载。不采用第一个文件作为临时试验对象。
