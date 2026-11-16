# M1.3.1｜传输预算与安全边界

## 1. 唯一权威与预留原子性

新试点的全部请求使用同一个既有 UsageLedger。provider_runs中的批次状态和provider_usage中的请求预留通过BEGIN IMMEDIATE及可选事务回调一起提交；不声称多个SQLite文件具有天然原子提交能力。

每次HTTP之前同时检查：新授权及有效期、业务Scope Hash、当前阶段、未决请求、批次请求余量、同一账本的每日计数/月度费用、实体字节信用。请求ID、usage_id、操作、URL的hash、Range、开始/结束时间、HTTP状态和安全诊断均可追溯。

成功完整读取后，最大实体信用收敛到实际读取值；失败/不确定请求保留整个信用，不退请求额度。中断时可观察字节可能少于实际已接收值，**不能将它报告为精确实际总量**；`byte_charge`是保守占用，`bytes_received`是已持久化观察量。

固定campaign身份与权威数据库路径绑定。重复Prepare、换authorization_id、复制数据库到新路径、重复Execute均不能取得新额度。唯一可恢复入口是已有 `waiting_admission` 检查点；需要新准入资料，但继续消费同一批次原剩余额度。pending/失败不能借此重发。

## 2. 强制上限

| 项目 | 上限及执行点 |
|---|---|
| HTTP尝试 | 24；包含STAC、3许可页、S3目录、所有Range及失败 |
| HTTP响应实体累计占用 | 32MiB；发送前预留，流读取量不超过信用 |
| 单响应实体 | 8MiB；STAC/许可额外收紧为256KiB、目录1MiB |
| 解码数据 | 16MiB；row group解码前保守上界检查，Arrow批次累计再检查 |
| 候选扫描 | 5,000；row group数量先检查、逐批持久化 |
| 目标地点 | 100；达到即停止，不再发后续请求 |
| 导入文件 | 1MiB；序列化前后有界检查，复用M1.3样本门禁 |
| 自动重试/重定向 | 0 / 0；含requests/urllib3的连接、读取、状态和redirect重试 |
| TLS | verify=True，不降低验证、不切换代理出口 |
| 超时 | connect 5秒/read 10秒；实体读取30秒检查期限，一个阻塞读取仍受read timeout约束 |

源schema变化、ETag或页脚hash变化、release锁定后变化、许可未通过均停止。响应不是精确206/Content-Range/长度时不退化为全文件200读取。

未知Content-Length响应达到信用时立即关闭，不额外读取一个字节探测EOF，因此可能保守拒绝恰好达限的合法响应。

## 3. “字节硬限额”的准确含义

**已实现：** 应用通过受控读取器交付的未压缩HTTP响应实体字节硬限额，以及不确定请求的保守信用占用。

**没有实现：** 网卡/内核缓冲、TCP重传、TLS握手/记录、代理CONNECT、HTTP报头及chunk framing的总线缆字节计量。requests/操作系统可能在应用读取前缓冲数据，不能据实体计数宣称物理接收流量严格等于32MiB。

因此授权模型新增明确的 `approve_http_entity_body_metric`，默认false。不接受该计量定义时Execute保持阻断；本任务没有绕过用户的“无法证明则阻断”要求。若需要物理总流量上限，需要另批网络层计量/限流方案，当前不实现、不切换出口。

16MiB也不等于整个Python进程RSS。读取器对选中列使用 `Σ[(num_values+1)*(uncompressed_size+128)+4096]` 的保守展开预算，拒绝负值/不可信边界，避免dictionary等放大被压缩体积掩盖；可能过度拒绝真实row group。它不是对损坏native解码器或整个进程内存的形式化证明。

## 4. Parquet最小获取实验证据

离线用实际PyArrow生成含模拟联系方式列的Parquet，证实未选列min/max值可能出现在页脚。**只选择九列并不证明没有接收其他业务值。**

受控读取器要求每个精确资产/ETag的页脚安全依据和hash；读取后再次校验，发现非选列业务统计则拒绝。对已证明无非选列值的fixture，测试确认Range没有覆盖联系方式数据页。

官方当前资产是否符合这种要求仍unknown。当前没有执行数据Range，也没有把接收后删除当作事前最小化。最小修复选择见准入报告。

## 5. 底层远程请求是否仍不可监管

**新入口没有旁路远程客户端**：PyArrow仅收到本地Python文件对象，所有真实远程读取经ControlledHTTP。测试将S3FileSystem构造设为失败仍能解码本地Parquet。

旧legacy采集器保留原行为，但新Execute不调用它。不能用旧CLI collect/search执行本试点来冒充新硬限额。M2正式联网仍未启用，未新增另一套预算控制面。
