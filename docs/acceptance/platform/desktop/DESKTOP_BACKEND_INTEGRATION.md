# 桌面前后端集成方案

2026-10-17；设计准备，不新增桌面工程或正式部署。采用 Architecture Baseline v1.0 的单租户模块化后台、共享权威和独立Worker；具体物理部署位置/OS/服务商仍 Undecided。

## 1. 最小集成

```mermaid
flowchart LR
  V[复用Workbuddy React页面] --> C[类型化API Client / ViewModel]
  C --> T[Tauri受限宿主桥或精确Origin传输]
  T --> A[lead-http.v1 / M3认证与RBAC]
  A --> L[LeadCollectionService / M1]
  A --> W[WorkerService / M2]
  W --> P[独立Worker与受控Provider]
  L --> D[现有存储与字段许可]
  P --> U[唯一授权与UsageLedger]
```

模板只提供展示/交互。Python保留全部采集、Router、身份去重、RightsGrant、审核、授权/预算和恢复逻辑。不把原业务CLI输出拼成第二API，不在前端执行Python函数、SQL、Provider URL或SDK。

Tauri2+现有React/TS为优先验证方案；本轮只核查复用条件，不声称已完成Tauri打包/插件安全或最新在线规范核查。无外部HTTP文档研究。Electron为验证失败后的候选，不预先重建第二前端。

## 2. 启停、连接、恢复

| 模式 | API/Worker生命周期 | 数据和安全边界 |
|---|---|---|
| D1隔离开发 | 宿主可仅启动自己创建的localhost隔离进程；API ready后显示；Worker独立PID | 新测试目录、短时开发身份、Mock Provider；不接受正式三库作为测试写入目标 |
| 连接共享后台 | 桌面只连接可信配置地址；关闭窗口不关闭公司API/Worker | 唯一权威后台与预算；未来正式员工认证后开放 |
| 未来本地/混合 | 独立部署决策后再设计服务安装与升级 | 不复制同一授权到多库独立消费，不因离线安装恢复旧额度 |

启动序列：加载受信连接配置→检查本地拥有进程/端口→必要时启动隔离API→有界health轮询→核对契约版本/mode→建立隔离会话→加载最小页面；Worker状态另行查询。端口占用不能盲杀现有进程；健康检查不当成员工登录或来源连通成功。

停止：取消UI订阅/轮询，撤销本机会话；仅优雅停止拥有的开发子进程，超时保留诊断并按已有租约恢复。共享Worker继续运行。没有公开HTTP关机API，不增设匿名管理后门。

断连：有界退避的只读重连、清晰离线状态；修改操作查询幂等结果，不能自行换Idempotency-Key重复执行。queued/running/completed/partial/blocked/waiting/needs_reconciliation等原状态完整映射；未知总量不画虚假的完整百分比。needs_reconciliation由受信应用流程解决，不把“重试”按钮映射成重建授权或Initiate。

## 3. API与页面边界

采用当前 OpenAPI 68路径/77操作，生成/维护TS DTO并验证三契约版本；ViewModel对照 [功能矩阵](BUSINESS_FEATURE_GAP_MATRIX.md)。命令需RBAC、Idempotency-Key、If-Match；错误只显示安全code/fields/request_id，不显示原始服务器异常或请求头。

- /leads 当前提供ACRA候选，地图使用/map/places及关联地点，不假造统一CRM身份。
- /map/places 的国家从服务端身份取值，来源只能osm/overture；显示许可与坐标可信度均受服务端投影约束。
- /exports必须服务端审批/字段/有效期检查后下载；不导出未显示但已接收的blocked字段。Review和Sales独立；Sales0不是故障。
- /configurations保存、publications发布、authorization审批、Worker启用不同状态；不能将UI开关等同正式联网授权。
- 缺少专门关系提议HTTP写入口、部门、CRM、研发、完整工作台聚合等已登记。不得以调用私有方法/直接DB临时补足。

## 4. 宿主权限与文件

前端到后台的传输方式在D1验证：优先评估Tauri能力限定的原生HTTP桥；若WebView直连，只接受精确开发/生产Origin和经过审核的CORS/令牌方案。当前API没有通配CORS，不自动放开。CSP限本地资源和获准连接；打开外链只用固定协议/校验域名/用户主动操作，不能从任意数据执行URL或shell。

跨平台路径用平台API/Path构造，用户数据目录与安装目录分离，不硬编码本机 D:\ 路径；只允许指定导出保存位置、用户确认覆盖、文件名清洗和尺寸限制。安装包不嵌入数据库副本、企业凭据、企业微信Secret或开发会话。若将来选Python sidecar，只封装受信服务启动参数，不能使安装包包含真实Provider密钥。

## 5. 模块、打包和更新

NAV_ITEMS保留五入口，未来独立模块注册导航/路由/权限；CRM/研发仅调用共享公开接口，不依赖verdantrock_leads ORM。没有业务后端时保留原页面和演示/未接入提示。

2026-10-18负责人修订：D1.5正式打包和跨平台发行移至Release，**Deferred / Pending Owner Approval**，未取消且不作为D1.3/D1.4或业务模块开发前置。Windows正式安装/卸载、Python环境分发、签名/更新、公司统一安装升级、最终发行兼容性，以及macOS包/实机/公证验收，均待负责人明确批准恢复。日常Windows开发保留WebView运行、安全路径、文件权限、进程归属及必要开发EXE回归，macOS兼容性仍为未验证；不启动正式打包或跨平台发行。更新不携带可消费账本，不自动迁移正式库、不回退授权状态；重大更新单独审核。当前未决定云商、OS、最终Python打包工具、自动更新服务或生产安装模式。

## 6. 当前结论

可开始经用户批准的隔离桌面接线验证；不具备正式员工生产开放条件。已在Windows实际运行API/Worker与既有本地数据副本，模板也已浏览器预览；macOS/Tauri实机尚未验证。M4-Lite通过不能转述成生产就绪或双平台发布验收。
