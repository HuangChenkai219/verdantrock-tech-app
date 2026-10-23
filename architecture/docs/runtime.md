# 桌面运行与前后端通信（Runtime）

## 启动链路（已确认）

1. `desktop/scripts/launch-d13.ps1`
   - 调 `python scripts/d1_3_desktop.py prepare` 创建隔离目录 `data/test_tmp/d1_3_*`、复制 SQLite、生成身份与 `desktop-connection.json`。
   - 以 `serve` 拉起 supervisor。
   - 轮询 `/v1/health` 确认 `mode == development` 且 `real_network_enabled == false`。
   - 以 `VERDANTROCK_D13_CONFIG` 指向连接配置，启动桌面 EXE。
2. `scripts/d1_3_desktop.py`
   - `supervise()` 以子进程启动 `api` 与 `worker`，写 `owned-processes.json`。
   - `stop` 统一停止；关闭窗口不停止共享服务。
3. `api` 子进程：`uvicorn` 运行 `create_app(...)`，绑定 `127.0.0.1:<port>`。
4. `worker` 子进程：`WorkerService` + `Worker` 轮询执行计划。
5. 桌面 EXE：Tauri `main.rs` 创建 WebView2 窗口，加载 `dist` 或 dev `127.0.0.1:1420`。

## 通信链路（已确认）

```
React  api.read/write
  → window.__TAURI_INTERNALS__.invoke("api_read" | "api_review", {request})
  → Rust bridge.rs  ReadRequest/WriteRequest → endpoint() 固定路径
  → reqwest  http://127.0.0.1:{port}{path}  Authorization: Bearer <token>
  → FastAPI  /v1/*  → Envelope{api_version:"lead-http.v1", data, request_id}
```

- 桥只接受 `desktop-connection.json`（`VERDANTROCK_D13_CONFIG`），校验端口、token、过期时间、`development_only`。
- 写操作经 `*_writes` 开关与路由白名单；拒绝任意 URL/方法/头。
- 前端 `createClient` 校验 `api_version`、分页字段与回执 `revision == action_id`。

## 安全与隔离

- CSP：`default-src 'self'`、`connect-src ipc: http://ipc.localhost`（dev 额外 `ws://127.0.0.1:1420`）。
- 导航白名单：仅 `tauri.localhost` / `tauri://localhost` / dev `127.0.0.1:1420`；禁止新窗口。
- API：`host_denied`、`json_required`、请求体上限、`Cache-Control: no-store`、`X-Content-Type-Options`、`Referrer-Policy`。
- 默认 production 启动即锁定；开发身份为 SHA-256 token 哈希 + 过期时间。

## 已知风险

- 写权限由桥、`d1_3_desktop.py` 的 `read_only` 中间件、路由 `require()` 三处共同决定，需保持一致。
- 身份双轨（开发身份 vs 管理服务身份）需维持“单身份流”。
- 真实网络默认关闭；不得在未授权时开启。
