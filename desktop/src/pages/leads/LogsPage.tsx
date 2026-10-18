import { useMemo, useState } from "react";
import ConnectedWorkerPage from "../../api/ConnectedWorkerPage";
export default function ConnectedLogsPage(){return <ConnectedWorkerPage historyOnly/>;}
import { Tag, type TagTone } from "../../components/ui/Tag";
import { Table, type Column } from "../../components/ui/Table";
import { Drawer } from "../../components/ui/Drawer";
import { toast } from "../../components/ui/Toast";
import { ExportIcon } from "../../components/ui/icons";
import { LOG_RESULT_TEXT, MOCK_LOGS, type LogResult, type RunLog } from "../../mock/leads";

const RESULT_TONE: Record<LogResult, TagTone> = {
  success: "success",
  partial: "warning",
  failed: "danger",
};

const COUNTRIES = ["全部国家", ...Array.from(new Set(MOCK_LOGS.map((l) => l.country)))];
const TASKS = ["全部任务", ...Array.from(new Set(MOCK_LOGS.map((l) => l.task)))];
const SOURCES = ["全部数据源", ...Array.from(new Set(MOCK_LOGS.map((l) => l.source)))];
const RESULTS = ["全部结果", "成功", "部分成功", "失败"];

/** 运行日志：筛选 + 记录表格 + 分层详情抽屉 */
export function DemoLogsPage() {
  const [date, setDate] = useState("");
  const [country, setCountry] = useState(COUNTRIES[0]);
  const [task, setTask] = useState(TASKS[0]);
  const [source, setSource] = useState(SOURCES[0]);
  const [result, setResult] = useState(RESULTS[0]);
  const [current, setCurrent] = useState<RunLog | null>(null);

  const filtered = useMemo(
    () =>
      MOCK_LOGS.filter(
        (l) =>
          (!date || l.time.startsWith(date)) &&
          (country === COUNTRIES[0] || l.country === country) &&
          (task === TASKS[0] || l.task === task) &&
          (source === SOURCES[0] || l.source === source) &&
          (result === RESULTS[0] || LOG_RESULT_TEXT[l.result] === result)
      ),
    [date, country, task, source, result]
  );

  const columns: Column<RunLog>[] = [
    { key: "time", title: "运行时间", width: 150, sortable: true },
    { key: "batchId", title: "批次 ID", width: 150, render: (l) => <span className="link">{l.batchId}</span> },
    { key: "task", title: "任务名称", width: 200 },
    { key: "country", title: "国家/地区", width: 96 },
    { key: "source", title: "数据源", width: 130 },
    { key: "collected", title: "采集数量", width: 84, align: "right", sortable: true },
    { key: "deduped", title: "去重数量", width: 84, align: "right" },
    { key: "valid", title: "有效线索", width: 84, align: "right", sortable: true },
    {
      key: "result",
      title: "执行结果",
      width: 90,
      render: (l) => <Tag tone={RESULT_TONE[l.result]}>{LOG_RESULT_TEXT[l.result]}</Tag>,
    },
    {
      key: "error",
      title: "错误信息",
      width: 200,
      render: (l) =>
        l.error ? <span style={{ color: "var(--color-danger)" }}>{l.error}</span> : "—",
    },
  ];

  return (
    <div className="page">
      <header className="page__header">
        <div>
          <div className="page__title">运行日志</div>
          <div className="page__subtitle">采集批次执行记录（演示数据）</div>
        </div>
        <button className="btn" onClick={() => toast.success(`已导出 ${filtered.length} 条日志（演示）`)}>
          <ExportIcon size={14} /> 导出日志
        </button>
      </header>

      <div className="toolbar">
        <input
          className="input"
          type="date"
          value={date}
          onChange={(e) => setDate(e.target.value)}
          aria-label="按日期筛选"
        />
        <select className="select" value={country} onChange={(e) => setCountry(e.target.value)}>
          {COUNTRIES.map((c) => <option key={c}>{c}</option>)}
        </select>
        <select className="select" style={{ width: 200 }} value={task} onChange={(e) => setTask(e.target.value)}>
          {TASKS.map((t) => <option key={t}>{t}</option>)}
        </select>
        <select className="select" value={source} onChange={(e) => setSource(e.target.value)}>
          {SOURCES.map((s) => <option key={s}>{s}</option>)}
        </select>
        <select className="select" style={{ width: 110 }} value={result} onChange={(e) => setResult(e.target.value)}>
          {RESULTS.map((r) => <option key={r}>{r}</option>)}
        </select>
        <span className="toolbar__spacer" />
        <span className="toolbar__meta">共 {filtered.length} 条记录</span>
      </div>

      <Table
        columns={columns}
        data={filtered}
        rowKey={(l) => l.id}
        onRowClick={setCurrent}
        pageSize={10}
        resizable
        emptyTitle="没有匹配的运行记录"
        emptyDesc="调整筛选条件后重试"
      />

      <Drawer
        open={!!current}
        title={current ? `批次 ${current.batchId}` : ""}
        width={540}
        onClose={() => setCurrent(null)}
        footer={
          current && (
            <>
              <button className="btn" onClick={() => toast.info("已下载本批次原始数据（演示）")}>
                下载原始数据
              </button>
              {current.result === "failed" && (
                <button className="btn btn--primary" onClick={() => toast.success("已重新加入执行队列（演示）")}>
                  重新运行
                </button>
              )}
            </>
          )
        }
      >
        {current && (
          <>
            <div className="drawer-section">
              <div className="drawer-section__title">基本信息</div>
              <dl className="kv">
                <dt>任务</dt><dd>{current.task}</dd>
                <dt>国家/地区</dt><dd>{current.country}</dd>
                <dt>数据源</dt><dd>{current.source}</dd>
                <dt>运行时间</dt><dd>{current.time}</dd>
                <dt>执行结果</dt>
                <dd><Tag tone={RESULT_TONE[current.result]}>{LOG_RESULT_TEXT[current.result]}</Tag></dd>
              </dl>
            </div>

            <div className="drawer-section">
              <div className="drawer-section__title">执行步骤</div>
              <div className="timeline">
                <div className="timeline__item timeline__item--ok">
                  <div className="timeline__time">第 1 步 · 任务初始化</div>
                  <div className="timeline__text">加载配置与关键词，分片 5 个区域</div>
                </div>
                <div className={`timeline__item timeline__item--${current.result === "failed" ? "err" : "ok"}`}>
                  <div className="timeline__time">第 2 步 · 分片采集</div>
                  <div className="timeline__text">
                    {current.result === "failed"
                      ? `采集中断：${current.error}`
                      : `采集原始记录 ${current.collected} 条`}
                  </div>
                </div>
                {current.result !== "failed" && (
                  <>
                    <div className="timeline__item timeline__item--ok">
                      <div className="timeline__time">第 3 步 · 去重比对</div>
                      <div className="timeline__text">去除重复 {current.deduped} 条（名称/电话/地址三重规则）</div>
                    </div>
                    <div className={`timeline__item timeline__item--${current.result === "partial" ? "warn" : "ok"}`}>
                      <div className="timeline__time">第 4 步 · 验证入库</div>
                      <div className="timeline__text">
                        有效线索 {current.valid} 条已入库
                        {current.error ? `；${current.error}` : ""}
                      </div>
                    </div>
                  </>
                )}
              </div>
            </div>

            <div className="drawer-section">
              <details className="tech-detail">
                <summary>技术细节（运维人员可展开）</summary>
                <pre>{JSON.stringify(
                  {
                    batchId: current.batchId,
                    shards: current.result === "failed" ? "3/5 failed" : "5/5 done",
                    durationSec: 184,
                    httpStatus: current.result === "failed" ? 429 : 200,
                    retryPolicy: "exponential backoff ×3",
                  },
                  null,
                  2
                )}</pre>
              </details>
            </div>
          </>
        )}
      </Drawer>
    </div>
  );
}
