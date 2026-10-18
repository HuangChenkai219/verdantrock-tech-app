import { useMemo, useState } from "react";
export { default } from "../../api/ConnectedWorkerPage";
import { Tag } from "../../components/ui/Tag";
import { Table, type Column } from "../../components/ui/Table";
import { Drawer } from "../../components/ui/Drawer";
import { Modal } from "../../components/ui/Modal";
import { Tabs } from "../../components/ui/Tabs";
import { toast } from "../../components/ui/Toast";
import { PauseIcon, PlayIcon, PlusIcon, SearchIcon } from "../../components/ui/icons";
import {
  MOCK_COUNTRY_REGIONS,
  MOCK_LOGS,
  MOCK_TASKS,
  TASK_STATUS_TEXT,
  type CollectTask,
  type TaskStatus,
} from "../../mock/leads";

const STATUS_TONE: Record<TaskStatus, "running" | "success" | "neutral" | "warning" | "danger"> = {
  running: "running",
  completed: "success",
  pending: "neutral",
  paused: "warning",
  failed: "danger",
};

const COUNTRIES = ["全部国家/地区", ...Object.keys(MOCK_COUNTRY_REGIONS)];
const STATUSES = ["全部状态", "运行中", "已完成", "待执行", "已暂停", "执行失败"];

/** 采集任务：专业数据表格 + 右侧详情抽屉 + 分步新建 */
export function DemoTasksPage() {
  const [tasks, setTasks] = useState<CollectTask[]>(MOCK_TASKS);
  const [keyword, setKeyword] = useState("");
  const [country, setCountry] = useState(COUNTRIES[0]);
  const [status, setStatus] = useState(STATUSES[0]);
  const [selected, setSelected] = useState<string[]>([]);
  const [current, setCurrent] = useState<CollectTask | null>(null);
  const [drawerTab, setDrawerTab] = useState("config");
  const [createOpen, setCreateOpen] = useState(false);
  const [step, setStep] = useState(0);

  const filtered = useMemo(
    () =>
      tasks.filter(
        (t) =>
          (!keyword || t.name.includes(keyword) || t.id.includes(keyword)) &&
          (country === COUNTRIES[0] || t.country === country) &&
          (status === STATUSES[0] || TASK_STATUS_TEXT[t.status] === status)
      ),
    [tasks, keyword, country, status]
  );

  const batchSet = (s: TaskStatus) => {
    if (selected.length === 0) {
      toast.warning("请先勾选任务");
      return;
    }
    setTasks((ts) => ts.map((t) => (selected.includes(t.id) ? { ...t, status: s } : t)));
    toast.success(`已${s === "running" ? "启用" : "暂停"} ${selected.length} 个任务（演示）`);
    setSelected([]);
  };

  const openDetail = (t: CollectTask) => {
    setCurrent(t);
    setDrawerTab("config");
  };

  const columns: Column<CollectTask>[] = [
    {
      key: "name",
      title: "任务名称",
      width: 220,
      sortable: true,
      render: (t) => (
        <div>
          <div className="link">{t.name}</div>
          <div style={{ fontSize: "var(--font-size-xs)", color: "var(--color-text-tertiary)" }}>{t.id}</div>
        </div>
      ),
    },
    { key: "country", title: "国家/地区", width: 96, sortable: true },
    { key: "sources", title: "采集数据源", width: 180, render: (t) => t.sources.join(" + ") },
    { key: "frequency", title: "执行频率", width: 110 },
    { key: "lastRun", title: "上次运行", width: 140, sortable: true },
    { key: "nextRun", title: "下次计划", width: 140 },
    { key: "results", title: "结果数量", width: 90, align: "right", sortable: true },
    {
      key: "status",
      title: "运行状态",
      width: 96,
      render: (t) => (
        <Tag tone={STATUS_TONE[t.status]}>
          <span className="tag__dot" />
          {TASK_STATUS_TEXT[t.status]}
        </Tag>
      ),
    },
    {
      key: "actions",
      title: "操作",
      width: 120,
      render: (t) => (
        <div onClick={(e) => e.stopPropagation()} style={{ display: "flex", gap: 4 }}>
          {t.status === "paused" || t.status === "failed" ? (
            <button
              className="btn btn--text btn--sm"
              onClick={() => {
                setTasks((ts) => ts.map((x) => (x.id === t.id ? { ...x, status: "pending" } : x)));
                toast.success(`已启用「${t.name}」（演示）`);
              }}
            >
              <PlayIcon size={13} /> 启用
            </button>
          ) : (
            <button
              className="btn btn--text btn--sm"
              onClick={() => {
                setTasks((ts) => ts.map((x) => (x.id === t.id ? { ...x, status: "paused" } : x)));
                toast.info(`已暂停「${t.name}」（演示）`);
              }}
            >
              <PauseIcon size={13} /> 暂停
            </button>
          )}
          <button className="btn btn--text btn--sm" onClick={() => openDetail(t)}>
            详情
          </button>
        </div>
      ),
    },
  ];

  const taskLogs = current ? MOCK_LOGS.filter((l) => l.task === current.name) : [];

  return (
    <div className="page">
      <header className="page__header">
        <div>
          <div className="page__title">采集任务</div>
          <div className="page__subtitle">创建与管理全球采集任务（演示数据）</div>
        </div>
        <button className="btn btn--primary" onClick={() => { setStep(0); setCreateOpen(true); }}>
          <PlusIcon size={14} /> 新建采集任务
        </button>
      </header>

      <div className="toolbar">
        <div style={{ position: "relative" }}>
          <input
            className="input input--search"
            style={{ paddingLeft: 30 }}
            placeholder="搜索任务名称 / ID"
            value={keyword}
            onChange={(e) => setKeyword(e.target.value)}
          />
          <span style={{ position: "absolute", left: 9, top: 7, color: "var(--color-text-tertiary)" }}>
            <SearchIcon size={14} />
          </span>
        </div>
        <select className="select" value={country} onChange={(e) => setCountry(e.target.value)}>
          {COUNTRIES.map((c) => <option key={c}>{c}</option>)}
        </select>
        <select className="select" value={status} onChange={(e) => setStatus(e.target.value)}>
          {STATUSES.map((s) => <option key={s}>{s}</option>)}
        </select>
        <span className="toolbar__spacer" />
        <button className="btn" onClick={() => batchSet("running")}>批量启用</button>
        <button className="btn" onClick={() => batchSet("paused")}>批量暂停</button>
        <span className="toolbar__meta">已选 {selected.length} 项</span>
      </div>

      <Table
        columns={columns}
        data={filtered}
        rowKey={(t) => t.id}
        selectable
        selectedKeys={selected}
        onSelectionChange={setSelected}
        onRowClick={openDetail}
        pageSize={8}
        resizable
        emptyTitle="没有匹配的采集任务"
        emptyDesc="调整筛选条件，或点击右上角新建任务"
      />

      {/* 任务详情抽屉 */}
      <Drawer
        open={!!current}
        title={current?.name ?? ""}
        width={540}
        onClose={() => setCurrent(null)}
        footer={
          current && (
            <>
              <button className="btn" onClick={() => toast.info("已手动触发一次运行（演示）")}>
                立即运行
              </button>
              <button
                className="btn"
                onClick={() => {
                  const next: TaskStatus = current.status === "paused" ? "pending" : "paused";
                  setTasks((ts) => ts.map((x) => (x.id === current.id ? { ...x, status: next } : x)));
                  setCurrent({ ...current, status: next });
                  toast.success(next === "paused" ? "任务已暂停（演示）" : "任务已启用（演示）");
                }}
              >
                {current.status === "paused" ? "启用任务" : "暂停任务"}
              </button>
              <button className="btn btn--primary" onClick={() => toast.success("已保存修改（演示）")}>
                保存修改
              </button>
            </>
          )
        }
      >
        {current && (
          <>
            <Tabs
              items={[
                { key: "config", label: "任务配置" },
                { key: "history", label: "执行历史" },
                { key: "progress", label: "运行进度" },
                { key: "error", label: "异常信息" },
              ]}
              activeKey={drawerTab}
              onChange={setDrawerTab}
            />
            <div style={{ paddingTop: 16 }}>
              {drawerTab === "config" && (
                <dl className="kv">
                  <dt>任务 ID</dt><dd>{current.id}</dd>
                  <dt>目标国家</dt><dd>{current.country}</dd>
                  <dt>数据源</dt><dd>{current.sources.join(" + ")}</dd>
                  <dt>执行频率</dt><dd>{current.frequency}</dd>
                  <dt>上次运行</dt><dd>{current.lastRun}</dd>
                  <dt>下次计划</dt><dd>{current.nextRun}</dd>
                  <dt>累计结果</dt><dd>{current.results} 条</dd>
                  <dt>当前状态</dt>
                  <dd><Tag tone={STATUS_TONE[current.status]}>{TASK_STATUS_TEXT[current.status]}</Tag></dd>
                </dl>
              )}
              {drawerTab === "history" && (
                taskLogs.length > 0 ? (
                  <div className="timeline">
                    {taskLogs.map((l) => (
                      <div key={l.id} className={`timeline__item timeline__item--${l.result === "success" ? "ok" : l.result === "partial" ? "warn" : "err"}`}>
                        <div className="timeline__time">{l.time} · 批次 {l.batchId}</div>
                        <div className="timeline__text">
                          采集 {l.collected} 条，去重 {l.deduped} 条，有效 {l.valid} 条
                        </div>
                        {l.error && <div className="timeline__time" style={{ color: "var(--color-danger)" }}>{l.error}</div>}
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="empty"><div className="empty__title">暂无执行历史</div></div>
                )
              )}
              {drawerTab === "progress" && (
                <div className="drawer-section">
                  {current.status === "running" ? (
                    <>
                      <div className="drawer-section__title">本轮采集进度：{current.progress}%</div>
                      <div className="progress" style={{ marginBottom: 12 }}>
                        <div className="progress__bar progress__bar--running" style={{ width: `${current.progress}%` }} />
                      </div>
                      <dl className="kv">
                        <dt>当前分片</dt><dd>第 3 / 5 片（裕廊工业区）</dd>
                        <dt>已采集</dt><dd>{Math.round(current.results * (current.progress ?? 0) / 100)} 条</dd>
                        <dt>预计剩余</dt><dd>约 12 分钟</dd>
                      </dl>
                    </>
                  ) : (
                    <div className="empty">
                      <div className="empty__title">当前未在运行</div>
                      <div className="empty__desc">任务状态：{TASK_STATUS_TEXT[current.status]}</div>
                    </div>
                  )}
                </div>
              )}
              {drawerTab === "error" && (
                current.error ? (
                  <div className="drawer-section">
                    <div className="source-card__error">{current.error}</div>
                    <p style={{ marginTop: 12, fontSize: "var(--font-size-sm)", color: "var(--color-text-secondary)" }}>
                      建议：检查数据源配额与密钥状态，必要时切换至备用数据源后重新运行。
                    </p>
                  </div>
                ) : (
                  <div className="empty"><div className="empty__title">无异常记录</div></div>
                )
              )}
            </div>
          </>
        )}
      </Drawer>

      {/* 分步新建任务 */}
      <Modal
        open={createOpen}
        title="新建采集任务"
        width={560}
        onClose={() => setCreateOpen(false)}
        onConfirm={() => {
          if (step < 2) {
            setStep(step + 1);
            return;
          }
          setCreateOpen(false);
          toast.success("任务已创建，进入待执行队列（演示）");
        }}
        confirmText={step < 2 ? "下一步" : "创建任务"}
      >
        <div className="steps">
          {["基本信息", "采集规则", "运行计划"].map((s, i) => (
            <span key={s} style={{ display: "contents" }}>
              <span className={`steps__item${i === step ? " steps__item--active" : ""}`}>
                <span className="steps__num">{i + 1}</span>
                {s}
              </span>
              {i < 2 && <span className="steps__sep" />}
            </span>
          ))}
        </div>
        {step === 0 && (
          <>
            <div className="field">
              <label className="field__label"><b>*</b>任务名称</label>
              <input className="input" placeholder="例如：新加坡混凝土搅拌站采集" />
            </div>
            <div className="field">
              <label className="field__label"><b>*</b>目标国家/地区</label>
              <select className="select">
                {Object.keys(MOCK_COUNTRY_REGIONS).map((c) => <option key={c}>{c}</option>)}
              </select>
            </div>
            <div className="field">
              <label className="field__label">采集数据源（可多选）</label>
              <select className="select" multiple size={3} style={{ height: "auto" }}>
                <option>Google Places</option>
                <option>Overture Maps</option>
                <option>当地企业登记源（自动匹配）</option>
              </select>
            </div>
          </>
        )}
        {step === 1 && (
          <>
            <div className="field">
              <label className="field__label"><b>*</b>采集关键词（每行一个）</label>
              <textarea
                className="input"
                style={{ height: 90, padding: 8, resize: "vertical" }}
                placeholder={"ready-mix concrete\nprecast concrete\nbatching plant"}
              />
            </div>
            <div className="field">
              <label className="field__label">企业类别</label>
              <select className="select">
                <option>全部类别</option>
                <option>混凝土搅拌站</option>
                <option>预制构件厂</option>
                <option>建材贸易</option>
                <option>建筑施工</option>
              </select>
            </div>
          </>
        )}
        {step === 2 && (
          <>
            <div className="field">
              <label className="field__label"><b>*</b>执行频率</label>
              <select className="select">
                <option>每日一次</option>
                <option>每周一次</option>
                <option>仅手动运行</option>
              </select>
            </div>
            <div className="field">
              <label className="field__label">执行时间</label>
              <input className="input" type="time" defaultValue="02:00" />
            </div>
            <div className="field">
              <label className="field__label">单次采集上限</label>
              <input className="input" type="number" defaultValue={200} min={1} />
            </div>
          </>
        )}
      </Modal>
    </div>
  );
}
