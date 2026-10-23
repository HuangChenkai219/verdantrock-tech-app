# D1.4-C1 配置管理实施报告

2026-10-18。基于干净的 `36d566a` 工作区实施，未重置、覆盖或丢弃历史成果。完成Windows隔离配置草稿的真实读写闭环；没有开始C2任务控制、C3授权发布或Release。

## 实现

复用M3.1 `ConfigurationWrite / CONFIG_MODELS / ManagementService.configuration`，不建立新数据库模型或业务校验体系。仅在显式 `--configuration-writes` 的新开发副本中装配管理服务，短时fixture身份由服务端建立；模板演示登录不授予API身份。新记录UUID由后端 `_insert` 生成；国家代码及稳定自然键由操作者填写/选择，后端判重，PUT不能改变自然键。

桌面沿用既有Connected页面组织：原ConfigPage通过默认导出接入ConnectedConfigPage，旧DemoConfigPage源码保留但不渲染，覆盖目录明确标legacy。保留原header、card、Tabs、搜索/批量工具栏、Table和Modal，复用Drawer补详情/版本审计/激活反馈。原六个页签保留对应位置/语义，最小增补行业、Provider两项；运行计划页签仅编辑拟议执行策略。原CSS均未修改。

表单读取真实 `/configuration-schema` 的七类字段、类型、枚举、默认值及上下界，薄适配层处理数组、可选bbox和嵌套DailySchedule。后端Pydantic、RBAC、国家写入范围和自然键约束仍为权威。国家/行业/父地区等选项来自实际已保存草稿；国家切换清空旧地区、父节点和bbox，父地区显示真实层级链。明确这些不是官方行政区目录，不使用MOCK_COUNTRY_REGIONS填充。

原生增加 `api_config` 封闭枚举：schema/list/detail/history/activation/receipt/create/update/batch。固定127.0.0.1与可信宿主配置，写入须显式configuration_writes；新建POST、更新PUT与If-Match、原子batch最多20项。禁止renderer传入任意方法/URL/角色或自定新建记录ID，不提供删除/发布操作。没有新增通用HTTP、Shell或文件系统权限；CSP不变。载荷最大64 KiB、响应上限512 KiB，沿用超时、无代理/重定向/自动重试。

每次写入先保存最小pending标记（操作UUID、类型、已有目标ID；不保存配置内容或token），宿主同key一次投递。真实回执后重新GET记录才显示已重读，超时/页面中断查询原key，查无回执继续锁定，不盲目重发。版本冲突明确409，保留表单，用户主动丢弃表单并重读后再保存。异步编辑读取使用LatestRead，防止旧请求覆盖新建/分类/身份或较新的编辑目标；独立复审发现并修复该竞态，补了失败先行测试。

## 最小公开接口扩展

增加只读 `GET /v1/configurations/operations/{operation_id}`，复用既有commands回执，不增加写服务或状态机。管理员验证后，仅查询当前员工自己的key；拒绝非配置命令结果，支持单项及batch现有回执结构。用于安全处理不确定写入。三项新增后端测试验证401/403、本人查询、非配置隔离、服务器UUID及batch回执。现有写API、幂等及If-Match规则保持不变。见 [API覆盖](D1_4C1_API_COVERAGE.md)。

## 安全与持续同步

新启动入口 `./desktop/scripts/launch-d13.ps1 -ConfigurationWrites -Role admin` 创建全新隔离管理库与短时admin fixture，国家范围SG/MY只属于该环境；默认researcher不能管理配置。旧D1.3/A/B开关保留原范围，未显式C1就不开放配置写入。关闭窗口不停止共享后台，清理只使用输出的精确StopDirectory。

服务中间件只加配置POST/batch及UUID路径PUT；真实任务、授权请求、发布和员工写入仍403。启用草稿字段只是期望值，不修改Worker、YAML、Router或历史授权；没有正式Provider请求。正式三库、销售/复核结论及原模板保持不变。

更新CONFIG七类、CONFIG-BATCH、CONFIG-REVISION、CONFIG-DELETE及新增CONFIG-RECEIPT，分开实现、接线、原生证据和生产授权。复核新增控件、旧未渲染控件、API、源码及需求签名后生成矩阵。扫描额外覆盖原生permissions TOML与两个依赖锁文件，补反例测试，未放宽门禁。历史保护基线/验收不覆写；本轮独立证据见 [验收](D1_4C1_ACCEPTANCE.md)。

本轮仅Windows未签名debug/no-bundle开发版，未创建安装器、部署、macOS验收、签名或自动更新。完成后停止，等待审阅。
