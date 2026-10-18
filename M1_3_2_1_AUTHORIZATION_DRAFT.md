# M1.3.2.1｜精确调查范围及授权申请草案

日期：2026-10-17。**本文件仅为申请，不是可消费授权。没有创建正式ID、批准文件、账本行或请求预留。**

## 1. 拟申请的完整范围

| 项目 | 唯一范围 |
|---|---|
| URL | `https://stac.overturemaps.org/2026-09-23.1/catalog.json` |
| 来源证据 | 已取得root `$.links[4].href`；原件SHA256 `5336b76af0b630f05c51c8c8bf3106a2466f7a5110df28081202c7c1775bd7f3` |
| 方法/次数 | GET，最多1次实际尝试，失败和未知也计数；不HEAD |
| 响应实体 | 单次/整批最多262144 bytes，禁止压缩，计量不含TLS/TCP/报头 |
| 日上限 | 原唯一UsageLedger、provider=overture、UTC日24次，计入所有同日旧行；当前快照8/24，不能另加24 |
| 自动行为 | 重试0、重定向0、跟随子链接0、切release/provider0 |
| 内容 | 该官方STAC技术目录原文及其元数据；无Parquet、registry访问、企业行/业务字段或业务导出 |
| 费用 | 拟确认为公开技术GET、估算US$0；必须由操作人明确确认，费用/许可未知即不执行，不默认为已核账单 |
| 用途 | 只核对release、Places入口、真实links/assets及空间声明；不是Business RightsGrant或TechnicalAdmission |
| 期限 | 实际本机确认后生效，不能晚于原业务 `2026-10-23T00:00:00+08:00`；不延长原批准 |
| 正式新增 | 经批准并备份后，仅在原权威provider_runs新增1行、provider_usage最多新增1行及本次结算/审计 |

## 2. Scope及父证据

新Scope：`592e37fad08d2d58ae23e85b613c9c9919369ebafb6fecf5c775b8b1913a050c`。

父业务Authorization ID=`m1_3_2_91e7dfe6-bf4b-4c9d-8296-71be6dd63233`，Execution ID=`a7a21e88-7151-4204-a231-3a9eb7827dbb`，Scope=`0ee4c26ea0b63e4001c917e4fc5083b8f411f5ab286a5ec702ed87de90338aab`。

前次补充调查Authorization ID=`m1_3_2_supplemental_62294b08-82f9-48ee-a976-6366324a935a`，Execution ID=`225a4f2b-4102-41c7-9922-fd85845794dd`，Scope=`a9864b727e1a60f45b94b4fd4a447a8fd405c18b8b2e2b3329a4a7f436c58cd3`，已消费3次，不能追加。

原业务5次、补充调查3次，原run和原件均不可改。本次新Scope同时绑定既有根STAC/Apache/NOTICE的真实hash及上述源Scope，未来登记再锁定两份原run的实际整行hash和ID。新权限不能借原业务剩余19次或补充调查剩余字节。

## 3. 非可消费字段示意

以下缺项/false必须保持待批，不要直接复制成有效授权文件，也不要伪造操作人或时间：

```json
{
  "task": "m1_3_2_1",
  "authorization_id": null,
  "actor": null,
  "reference": null,
  "approved_at": null,
  "expires_at_not_later_than": "2026-10-23T00:00:00+08:00",
  "scope_hash": "592e37fad08d2d58ae23e85b613c9c9919369ebafb6fecf5c775b8b1913a050c",
  "technical_use_approved": false,
  "technical_review_reference": null,
  "cost_confirmed_zero": false,
  "confirm_live_network": false,
  "network_permission_reference": null,
  "formal_authorization_issued": false
}
```

这是申请摘要，含非模型提示字段且故意无效；真实批准对象由未来明确获批的交互authorize流程按ReleaseApproval校验后生成。必须填写实际操作人、本人/明确受托关系、真实批准和技术许可审查引用、受信本机网络许可依据；时间按当时真实时钟记录。

## 4. 仍需用户决定

1. 是否批准上述**精确单GET、256KiB、原账本必要追加和期限**，而非笼统批准继续探索。
2. 是否确认此有限目录接收/技术分析有足够使用依据及零费用条件；未知时不能以默认true放行。
3. 实际本人或明确受托操作人、独立Windows执行环境的合法出站HTTPS权限。

当前Codex仍禁网。正式用户同意后才能运行本机authorize/Prepare/Execute；本次不运行这些阶段、不生成真实Authorization ID或Execution ID。详见 [PowerShell指南](M1_3_2_1_LOCAL_POWERSHELL_GUIDE.md)。
