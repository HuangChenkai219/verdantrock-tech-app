# M1.3.2 SupplementalDiscovery｜实施报告

日期：2026-10-17（Asia/Singapore）。本轮仅代码开发、Mock HTTP、隔离数据库及只读正式状态检查，真实外部 HTTP **0 次**。遵守 Architecture Baseline v1.0 和六项 Accepted ADR。

## 1. 完成的入口与文件

| 文件 | 本次作用 |
|---|---|
| `src/verdantrock_leads/multi_source/overture_controlled/supplemental.py` | 独立调查模型、固定 Scope、父批次绑定、严格 URL 策略、原件保存、STAC 证据解析及只读核验 |
| `scripts/m1_3_2_supplemental_trial.py` | `preflight / authorize / register / execute / verify / export` 本机入口；本轮只运行 preflight |
| `tests/test_m1_3_2_supplemental.py` | Mock 传输、临时唯一账本、三个隔离数据库的风险回归 |
| `.../budget.py` | 为可信子类增加 caps 模型和同事务登记校验钩子，原 Campaign 的默认规则不变 |
| `.../http.py` | 抽出 URL 策略和安全响应头证据钩子；修复未知状态转换时诊断自身失败的问题；仍使用原受控实体读取器 |
| `.../trial.py` | 登记时可先设置目录 ACL，并可仅备份、不复制业务处理库；原入口默认行为保持兼容 |

没有新建采集引擎、预算表、数据库架构、Provider 或认证体系；没有更改原 M1.3.2 Scope 算法和正式数据。

## 2. 固定调查契约

按顺序仅 GET 以下三个精确 URL，每个最多一次：

1. `https://stac.overturemaps.org/catalog.json`
2. `https://www.apache.org/licenses/LICENSE-2.0`
3. `https://opensource.foursquare.com/places-notice-txt/`

总计最多 3 次尝试、786432 bytes；每响应最多 262144 bytes。拒绝查询参数、片段、尾部斜线变体、其他路径、Range、资产和其他操作。没有 HEAD 探测、链接跟随、自动重试、重定向、脚本执行或嵌入资源读取。

复用 requests 受控 Session：TLS 校验开启，重试次数为零，不使用 Cookie 或 netrc 身份；connect/read timeout 为 5/10 秒，读取阶段设 30 秒检查期限。该期限不是操作系统 DNS 等所有阶段的绝对墙钟保证。压缩响应拒绝，计量为 HTTP 响应实体字节，不能解释为 TCP/TLS 总流量。

## 3. 单一账本和历史保护

正式权威仍为 `data/leads.sqlite3` 的 `provider_runs + provider_usage`，provider 仍为 `overture`。新调查使用独立、确定性 campaign，未来本机确认时才生成新的授权 UUID 和 execution UUID。

登记校验与新 provider_runs 插入共用原 SQLite `BEGIN IMMEDIATE`。逐次请求前，原 UsageLedger 在同一写事务内检查调查次数、URL 次序、整批字节预留及同 UTC 日 Overture 总量，并插入调用记录。每次发送前保守占用 262144 bytes；已确定成功后按实际实体量结算；失败或不确定请求保留占用，不自动退款重发。

绑定父批次 Authorization ID、Execution ID、Scope、release、资产清单及整行 SHA256。每次请求前重新验证原行未变、原授权仍有效、父状态仍是 `waiting_metadata_admission`。新调查到期不得晚于父授权，不能通过新 UUID、重复登记或删除文件取得第二批额度。

当前原批次 5 次调用仍在原 run，新调查没有借用原剩余 19 次。若同 UTC 日调查成功执行 3 次，当天共同计数为 8/24、日余量最多 16；原业务 run 仍为 5 次，不能再按独立的 19 次日余量消费至 27。

## 4. 原始证据与安全回执

未来登记会先对执行目录设置受保护的 Windows ACL，并备份三个现有数据库。不会创建另一份可消费预算的数据库，也不会创建不必要的业务处理副本。

每次成功请求以排他创建方式保存 `stac.raw.json / apache.raw.txt / notice.raw.txt` 及 `evidence_0.json` 至 `evidence_2.json`。侧录包括完整固定 URL、HTTP 状态、开始/完成时间、实体量、SHA256、真实存在的 ETag/Last-Modified、request_id、usage_id；缺失的头保持 null。正文不写控制台。证据摘要同时锚定于本次账本状态；仅篡改原件与旁车不能通过 Verify。

STAC 只解析有界真实 JSON 中的节点 ID、href/rel、显式 link ID、内嵌子节点和匹配原 16 个精确 URL 的资产声明；保存原响应 hash。全球 bbox 不当作文件 bbox，不按序号、大小或排列选文件。链接只记录不请求。声明即使存在也仅为待人工审查证据，始终不自动选资产。

安全摘要只输出状态、ID、计量、文件名/hash 和数量，不输出原文、任意 href、操作人、代理值或凭据。原件与身份回执留在 Git 忽略的本地目录。

## 5. 停止和对账

- HTTP 非 200、未知状态、异常编码、预算/格式/版本/安全错误均停止整个调查，不访问剩余 URL。
- 超时和未知传输结果保留 request、字节占用及安全异常分类，进入 `needs_reconciliation`。
- 收到响应但证据保存失败，或证据/分析被篡改，Verify 要求对账，不能再次发送。
- 已知的 STAC JSON 格式错误保留原件，以 `blocked` 停止，不伪造为成功或网络空结果。
- 成功仅到 `completed_pending_review`，不是许可通过、单资产定位通过或技术准入。
- 领取、URL 次数和日预算均持久化；并发执行最多一个领取者。中断后不自动重领，不重跑 Execute。

## 6. 已运行与尚未运行

已实际运行 Mock HTTP + 三个临时数据库的登记、备份、发送、结算、原件保存和核验闭环；并在 Windows PowerShell 5.1.26100.9711 中只读执行新 Preflight，退出码 0。

相关最终测试结果见 [验收报告](M1_3_2_SUPPLEMENTAL_ACCEPTANCE_REPORT.md)。真实新授权文件、正式登记和真实调查均未执行；三个文档当前内容、真实 STAC 子项及 SG 文件级映射仍待本机获准调查与人工审核。
