# OSS-01.2-R1 兼容性及替代决策

任务日期：2026-11-15。根目录：`D:\Thoma\Codex files\verdantrock-tech-app`。分支/HEAD：`main / 936696d5d44dfacbc26415bf59d56bc88dce1fad`。

本轮仅技术补验，不做生产替换。原 OSS-01.2 报告、首次失败、全部旧原型和证据保留；本轮独立证据位于 `docs/oss/evidence/oss_01_2_r1/`，测试环境/包/数据位于 `.pytest-tmp/oss-01-2-r1/`。没有修改业务代码、正式数据库、Worker、UsageLedger、BusinessIngress、授权/预算/来源配置或生产依赖；没有Git提交或推送。

公开包、行政区样本和漏洞元数据准备**确实使用了外部HTTPS**，与测试运行时的离线拒绝分开。没有企业线索采集、实际业务入库、真实Owner或政策动作。本轮不是“所有外部请求为0”。

## 实测兼容边界

| 能力 | 状态 | 实际结论 |
|---|---|---|
| 当前Python3.14.5 Windows安装/导入 | PASS | 10包完整官方Wheel闭包，不再借用3.12测试DuckDB |
| 真实GeoParquet 21列/嵌套MAP/LIST/结构体/WKB读取 | PASS | R1-02/03/06；实际官方division行组 |
| Arrow/DuckDB属性、空间过滤、聚合、交换 | PASS | R1-04/05/12；显式WKB模式 |
| NULL、缺失、损坏、int64与decimal128 | PASS | R1-10/11适配预检及R1-18直接原生异常；异常精度用合成控制，未冒充真实异常数据 |
| GeoParquet/GeoJSON输出与坐标精度 | PASS | R1-07/08；WKB逐值一致，GeoJSON双精度往返 |
| 默认DuckDB1.5.3自动GeoParquet转换 | FAIL | 真实样本复现ActiveTransaction内部异常；诊断和保留失败日志 |
| SDK默认bbox与当前包含边界完全等价 | FAIL | SDK使用严格不等号，确定性边界控制返回0，现有语义返回1；原SDK不修改 |
| 完整原生供应链/二进制漏洞闭包 | BLOCKED | 不是10包Python闭包完整即可替代 |
| 任意真实places/企业业务Schema兼容 | NOT RUN | 本样本是divisions，不证明行业线索、UEN、CRM映射 |
| 真实网络、STAC、发送围栏与自动重试 | NOT RUN | 未授权业务执行；离线I/O接缝不证明真实传输兼容 |

## 几何与元数据处理

GeoParquet1.1.0、WKB Point；`crs`缺省，按标准默认OGC:CRS84解释，不伪造原文件存在显式EPSG字段。`R1-02`记录实际坐标范围、空/无效几何数量。没有测试非Point真实几何或重投影；相关范围NOT RUN。

初始行组样本保留父文件geo元数据，父文件级bbox是更大的保守包围范围，不宣称等于子集精确范围；实际坐标范围另算。正式输出通过官方writer去掉失效文件bbox，并保留per-row covering与CRS。

DuckDB的Arrow输出不自动保留完整文件级geo元数据；必须将经过核实的原Schema元数据显式绑定，并由writer移除失效bbox。仅字段值相同不能视为GeoParquet导出合格。未启用Spatial/HTTPFS扩展或自动安装。

## 是否值得替换

本例同Python、同输入和相同摘要生成下Arrow中位时间更低；DuckDB不是纯扫描性能的必选替换。复杂SQL、聚合和跨列分析可降低将来重复实现成本，但本轮不证明确定工时或百分比收益。Overture官方writer可作为格式能力复用候选，官方reader的网络行为和边界语义仍需适配。

| 组件 | 决策 | 适用范围与限制 |
|---|---|---|
| PyArrow 23.0.1 | CONDITIONAL | 保留当前明文、已校验本地文件读取主方案；预读使用1，不能用本轮观察到停滞的双零配置。命中CVE-2026-92287版本范围，不能批准新增生产接管、KMS或分发；修复版26.0.0与项目`<24`约束冲突，需另行兼容评审，未自动升级。 |
| DuckDB 1.5.3 | REJECT（作为新接管候选） | 本轮确实复现默认GeoParquet→Arrow内部异常；只作为历史/比较环境保留，不推荐新接入选此旧维护版本。没有据此虚构其必然存在某个CVE。 |
| DuckDB 1.5.6 | CONDITIONAL | 当前cp314环境离线SQL/过滤/聚合/WKB直通已验证；必须设置`enable_geoparquet_conversion=false`后锁定配置、保留geo/CRS元数据映射和原业务围栏。未验证Spatial扩展、远程SQL/分布式场景或完整原生供应链。 |
| Overture官方overturemaps 2.1.1 | CONDITIONAL | 固定Wheel的CLI、公共reader本地I/O接缝、GeoJSON/GeoParquet writer已验证。网络、STAC及自动重试不能直接接入现有预算/发送围栏；SDK bbox严格不等号与现有包含边界不同，不能直接作为等价替代。依赖的PyArrow及原生许可限制共同适用。 |

不批准生产接管；不进入旧代码删除。可以保留原OvertureAdapter，未来仅讨论通用投影/读取/格式写出片段，继续自主控制来源权利、原企业身份与行业规则、Worker/唯一UsageLedger、UNKNOWN、原Key恢复、BusinessIngress、不可变回执及Windows身份。

## 后续技术条件

先解决PyArrow高危版本与`pyarrow<24`的兼容约束、补齐固定构建静态原生SBOM/许可与资产范围、取得对原业务DTO和发送围栏的独立接管证据。然后由负责人另行批准最小生产适配任务。不能直接删`providers.py`、`local_locator.py`或整个`overture_controlled/`。
