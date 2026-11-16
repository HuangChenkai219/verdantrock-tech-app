# OSS-01.2-R1 实施报告

任务日期：2026-11-15。根目录：`D:\Thoma\Codex files\verdantrock-tech-app`。分支/HEAD：`main / 936696d5d44dfacbc26415bf59d56bc88dce1fad`。

本轮仅技术补验，不做生产替换。原 OSS-01.2 报告、首次失败、全部旧原型和证据保留；本轮独立证据位于 `docs/oss/evidence/oss_01_2_r1/`，测试环境/包/数据位于 `.pytest-tmp/oss-01-2-r1/`。没有修改业务代码、正式数据库、Worker、UsageLedger、BusinessIngress、授权/预算/来源配置或生产依赖；没有Git提交或推送。

公开包、行政区样本和漏洞元数据准备**确实使用了外部HTTPS**，与测试运行时的离线拒绝分开。没有企业线索采集、实际业务入库、真实Owner或政策动作。本轮不是“所有外部请求为0”。

## 目标、实际工作与实现边界

完成固定包取得与离线安装、同Python版本数据交换对照、官方真实GeoParquet行组验证、依赖/许可证/SBOM/公开漏洞审查和替代决策。没有更改正式架构或API，新增内容均是独立原型和文档。

- 官方工具准确身份：[OvertureMaps/overturemaps-py](https://github.com/OvertureMaps/overturemaps-py)，包名`overturemaps`，官方渠道PyPI与GitHub发布。固定2.1.1的源标签树SHA为`3e693010468962c7cac6246904117fd2b42f6a0e`；实际Wheel来自PyPI，不能把标签SHA当Wheel构建签名。
- 固定10个运行包、28个审计工具包；所有Wheel记录官方下载URL和SHA256，离线`uv --offline --no-index --require-hashes`安装。首次`uv`硬链接失败自动复制的警告保留；维护候选环境显式`--link-mode copy`。不使用生产venv安装候选。
- 原1.5.3环境与后续1.5.6环境均保留，分别有锁文件和测试目录；不是覆盖失败后宣称首次通过。
- 真实样本来自官方`divisions/division`，不是企业/places观测，没有用它证明UEN、行业、CRM或真实线索功能。所需21列、嵌套类型与WKB经过实际读取和交换。
- 下载工具使用官方主机白名单、无重定向、无自动重试、Range+If-Match/ETag，并加入跨进程文件锁。准备阶段两个进程曾并发写下载统计JSON，留下计数缺口；原统计保留，按全部完整缓存文件及URL/Range确定性键补回3条记录，无未知文件，总保存响应体仍低于100MiB。这是原型准备缺陷，不涉及现有UsageLedger；未伪造原HTTP状态或源整文件SHA。

## 固定运行依赖

| 包 | 版本 | Windows/通用Wheel |
|---|---|---|
| click | 8.5.1 | click-8.5.1-py3-none-any.whl |
| colorama | 0.4.6 | colorama-0.4.6-py2.py3-none-any.whl |
| duckdb | 1.5.6 | duckdb-1.5.6-cp314-cp314-win_amd64.whl |
| numpy | 2.5.3 | numpy-2.5.3-cp314-cp314-win_amd64.whl |
| orjson | 3.13.0 | orjson-3.13.0-cp314-cp314-win_amd64.whl |
| overturemaps | 2.1.1 | overturemaps-2.1.1-py3-none-any.whl |
| pyarrow | 23.0.1 | pyarrow-23.0.1-cp314-cp314-win_amd64.whl |
| pyfiglet | 1.0.4 | pyfiglet-1.0.4-py3-none-any.whl |
| shapely | 2.2.0 | shapely-2.2.0-cp314-cp314-win_amd64.whl |
| tqdm | 4.70.1 | tqdm-4.70.1-py3-none-any.whl |

Python3.14.5、Nodev24.16.0、rustc1.99.1 (58cf8f9c3 2026-10-13)、cargo1.99.1 (5f94df478 2026-08-27)均已本机读取；Rust未在PATH，通过现有`.desktop-tools`定位，未安装新工具链。Node/Rust工程依赖未改。

## 修改范围与数据库/API/配置

新增 `prototypes/oss_01_2_r1/` 的基线、获取、固定解析、样本、验证、SBOM、报告和收尾脚本；新增本任务6份MD、SBOM及独立证据。修改唯一功能目录的相关需求/证据后，用原生成器更新派生目录。逐文件见`final-workspace.json`。

正式业务源码/API/数据库Schema/生产依赖/授权配置：无变化。删除已有模块：无。原日常启动器、旧测试和历史报告：未改。本轮未主动配置或使用生产业务凭据；venv不隔离全部继承环境，不能证明进程或主机无凭据。SQLite连接在测试程序中被拒绝。

## 验证与未完成事项

最终18个唯一运行用例PASS；18不是多个环境和性能重复次数之和。安全审查包含一个生产门槛FAIL与一个原生闭包BLOCKED，不能标完整安全通过。精确状态见TEST和SECURITY_AUDIT报告。

| 组件 | 决策 | 适用范围与限制 |
|---|---|---|
| PyArrow 23.0.1 | CONDITIONAL | 保留当前明文、已校验本地文件读取主方案；预读使用1，不能用本轮观察到停滞的双零配置。命中CVE-2026-92287版本范围，不能批准新增生产接管、KMS或分发；修复版26.0.0与项目`<24`约束冲突，需另行兼容评审，未自动升级。 |
| DuckDB 1.5.3 | REJECT（作为新接管候选） | 本轮确实复现默认GeoParquet→Arrow内部异常；只作为历史/比较环境保留，不推荐新接入选此旧维护版本。没有据此虚构其必然存在某个CVE。 |
| DuckDB 1.5.6 | CONDITIONAL | 当前cp314环境离线SQL/过滤/聚合/WKB直通已验证；必须设置`enable_geoparquet_conversion=false`后锁定配置、保留geo/CRS元数据映射和原业务围栏。未验证Spatial扩展、远程SQL/分布式场景或完整原生供应链。 |
| Overture官方overturemaps 2.1.1 | CONDITIONAL | 固定Wheel的CLI、公共reader本地I/O接缝、GeoJSON/GeoParquet writer已验证。网络、STAC及自动重试不能直接接入现有预算/发送围栏；SDK bbox严格不等号与现有包含边界不同，不能直接作为等价替代。依赖的PyArrow及原生许可限制共同适用。 |

不批准生产接管；不进入旧代码删除。可以保留原OvertureAdapter，未来仅讨论通用投影/读取/格式写出片段，继续自主控制来源权利、原企业身份与行业规则、Worker/唯一UsageLedger、UNKNOWN、原Key恢复、BusinessIngress、不可变回执及Windows身份。
