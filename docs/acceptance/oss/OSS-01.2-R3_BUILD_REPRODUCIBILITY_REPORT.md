# OSS-01.2-R3 Windows Wheel可审计重建路线评估（R3-01）

日期：2026-11-17。P-04结论：**PASS（完成可行性及成本评估）；实际完整编译、字节级复现、重建产物对比均NOT RUN。** 本报告不宣称官方Wheel已经可重复构建，也不授权安装工具链或升级生产。

## 1. 现有官方路线

具体运行、固定源码和文件身份见[构建来源报告](OSS-01.2-R3_BUILD_PROVENANCE_REPORT.md)。可复用的是[固定Crossbow工作流](https://github.com/ursacomputing/crossbow/blob/b65b1157e8cd8ca03a7889a2a7acb971d7df7e90/.github/workflows/crossbow.yml)及Arrow源码中的[Windows构建脚本](https://github.com/apache/arrow/blob/9e5d6978e9acf372cc989aaaf94e863fe8582c90/ci/scripts/python_wheel_windows_build.bat)，本轮仅阅读，未执行其中Docker服务控制或清理命令。

公开[PyArrow构建说明](https://arrow.apache.org/docs/developers/python/building.html)要求VS2022或Build Tools并选Windows SDK；Windows的Conda开发路线不等同官方发行Wheel流水线。精确官方Wheel路径还涉及Archery、Windows容器、vcpkg、Arrow C++、Python包装和修复／测试。

## 2. 构建材料和环境清单

| 材料 | 已掌握 | 重建前仍需冻结 |
|---|---|---|
| 源码 | Arrow`9e5d6978e9acf372cc989aaaf94e863fe8582c90`及正式／RC标签关系 | 源归档签名、全部submodule内容及SHA |
| 目标ABI | Python3.14／cp314／Windows x64 | 实际Python补丁版本、目标解释器及安装包SHA |
| 编译器 | Wheel自述MSVC19.44.35229.0，脚本VS2022 | 编译器／SDK／链接器安装包与精确版本证据 |
| 构建系统 | CMake Visual Studio17 2022；Archery；VS BuildTools环境 | CMake／Archery／Python打包依赖锁、安装包哈希及许可证 |
| 官方容器 | `ghcr.io/ursacomputing/arrow`，`python-wheel-windows-vs2022`路线 | 实际image digest、基础Windows层、许可及缓存；工作流注释说明镜像存在私有／Windows许可限制 |
| C++依赖 | VCPKG路径、`amd64-windows-static-md-release`；静态依赖模式 | vcpkg精确提交、port解算、下载源、patch、静态链接及构建SBOM |
| 可选功能 | 脚本含Parquet/ORC、Flight、S3/GCS/Azure、加密、各压缩编解码器 | 与官方产物一致的精确feature／环境变量及依赖版本 |
| 包装 | `SETUPTOOLS_SCM_PRETEND_VERSION=26.0.1`、repaired_wheels输出 | 时间戳、文件顺序、PE路径／调试信息、签名和zip打包元数据 |

常见依赖类别包括Brotli、BZ2、LZ4、Snappy、zlib、Zstd、Protobuf/gRPC、TLS和云SDK等；这些是脚本能力范围，不能据此确认全部实际静态版本。R3-02须依据实际材料补齐，不在本阶段编造锁定版本。官方[vcpkg/Windows说明](https://arrow.apache.org/docs/developers/cpp/windows.html)可指导环境建立，不能代替历史构建依赖解算记录。

## 3. 当前电脑准备情况与成本

[只读主机调查](../../oss/evidence/oss_01_2_r3/r3_01/host-build-readiness.json)记录：Windows x64、Python3.14.5、8逻辑CPU、约15.84GiB物理内存、工作区卷约465GiB可用。当前PATH未发现`cl`、`cmake`、`ninja`、`docker`；标准路径未发现vswhere。**这些检查只说明当前会话没有可直接使用的完整工具链，不证明全机绝对未安装VS。** Windows容器功能、Docker daemon、SDK可用性NOT RUN。

实际上游该run的编译步骤194分钟，随后测试约18分20秒。这是上游历史时序，不可直接换算当前8CPU电脑的耗时，也不能当作本轮性能基准。完整发行功能涉及大型Windows容器及静态依赖，构建时间、内存峰值、下载总量和最终工作目录大小本轮没有实测，不填造最低配置或保证数值。15.84GiB主机并行构建可能有内存压力，这是工程风险推断；低并行度可减峰值但会延长时间，尚未验证。

磁盘当前容量看起来能容纳一次受限演练，但不能据此保证全部镜像／缓存／调试数据空间足够。维护成本还包括Windows镜像授权、月度工具链补丁、CVE跟踪、所有静态组件许可、构建缓存、发布签名和持续回归。当前项目低运维、单机优先的目标不支持为了消除一个审计状态就无界扩展到自建发行工程。

## 4. 如未来另行批准重建，应怎样验证

1. 在独立构建机或虚拟机冻结上述全部输入及许可证，不使用生产`.venv`；先核验官方源码包及源码commit。
2. 采用固定上游脚本，保留工具链、容器digest、依赖树、下载哈希、构建参数及完整日志，控制并行度和存储配额。
3. 输出独立标识的自建Wheel、SBOM、签名及构建证明，不能冒充官方历史产物。
4. 对同ABI／同feature做功能、接口和项目兼容回归；在同一受控条件下重复构建，分别比较解包内容／PE／整体Wheel哈希。
5. 解释时间戳、PE调试路径、编译器与SDK补丁、压缩顺序及签名带来的差异。只有实测完全一致才能声称字节复现；不同不自动说明恶意，也不能用“预计差异”替代逐项分析。

上述是后续方案，不是本轮已执行步骤。自行重建成功只能证明自己的输入和产物，不能倒推官方Wheel的历史构建身份。

## 5. 路线选择

| 方案 | 优点 | 限制 | 本轮建议 |
|---|---|---|---|
| 固定官方Wheel | 与已完成R2离线兼容证据一致；维护负担较低；已有具体构建链和资产哈希 | 严格编译证明、原生闭包及资产义务仍有缺证 | CONDITIONAL，作为后续候选，尚不能生产升级 |
| 自建完整官方功能Wheel | 可记录自己的工具链与依赖并签署自己的证明 | 需要完整供应链／许可／编译基础设施，不保证官方字节复现 | NOT RUN；当前不建议开展昂贵全编译 |
| 精简feature自建 | 未来可能减少不需要的云／网络组件 | 与官方Wheel不同，必须重新评估功能、ABI、测试和维护成本 | NOT RUN；不是当前任务范围 |

**不需要立即自主重建。** 先保留公开构建链与缺证结论，将缺少的原生依赖信息交给R3-02审阅；严格准入不满足时暂缓生产采用。是否接受缺少独立构建证明的残余风险只能由负责人另行决定。本轮不改变现有标准，不启动R3-02，不修改任何生产依赖。
