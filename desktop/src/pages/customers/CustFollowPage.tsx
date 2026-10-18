import { useMemo, useState } from "react";
import { Table, type Column } from "../../components/ui/Table";
import { Drawer } from "../../components/ui/Drawer";
import { Tag, type TagTone } from "../../components/ui/Tag";
import { toast } from "../../components/ui/Toast";
import { CalendarIcon, KanbanIcon, ListIcon, PlusIcon } from "../../components/ui/icons";
import {
  CUSTOMERS,
  FOLLOWUPS,
  FOLLOW_METHODS,
  OWNERS,
  type FollowUp,
} from "../../mock/customers";

const TODAY = "2026-10-16";
type View = "all" | "todo" | "calendar";

const PRIORITY_TONE: Record<FollowUp["priority"], TagTone> = { 高: "danger", 中: "warning", 低: "neutral" };

const isOverdue = (f: FollowUp) => !f.done && f.nextDate < TODAY;
const isToday = (f: FollowUp) => !f.done && f.nextDate === TODAY;

export default function CustFollowPage() {
  const [view, setView] = useState<View>("all");
  const [method, setMethod] = useState("全部");
  const [owner, setOwner] = useState("全部");
  const [adding, setAdding] = useState(false);
  const [form, setForm] = useState({
    customerId: CUSTOMERS[0].id,
    contact: "",
    date: TODAY,
    method: "电话" as string,
    content: "",
    feedback: "",
    nextPlan: "",
    nextDate: "",
    owner: "张明",
  });

  const filtered = useMemo(() => {
    let list = FOLLOWUPS;
    if (view === "todo") list = list.filter((f) => !f.done);
    return list.filter(
      (f) =>
        (method === "全部" || f.method === method) &&
        (owner === "全部" || f.owner === owner)
    );
  }, [view, method, owner]);

  const columns: Column<FollowUp>[] = [
    { key: "customerName", title: "客户名称", width: 190, sortable: true },
    { key: "contact", title: "联系人", width: 110 },
    { key: "owner", title: "负责人", width: 80 },
    { key: "method", title: "跟进方式", width: 90 },
    { key: "date", title: "最近跟进时间", width: 105, sortable: true },
    {
      key: "nextDate",
      title: "下次跟进时间",
      width: 110,
      sortable: true,
      render: (r) =>
        isOverdue(r) ? (
          <span className="overdue">{r.nextDate}（逾期）</span>
        ) : isToday(r) ? (
          <span style={{ color: "var(--color-warning)", fontWeight: 500 }}>{r.nextDate}（今天）</span>
        ) : (
          r.nextDate
        ),
    },
    {
      key: "done",
      title: "跟进状态",
      width: 90,
      render: (r) =>
        r.done ? (
          <Tag tone="success">已跟进</Tag>
        ) : isOverdue(r) ? (
          <Tag tone="danger">逾期</Tag>
        ) : (
          <Tag tone="warning">待跟进</Tag>
        ),
    },
    {
      key: "priority",
      title: "优先级",
      width: 80,
      render: (r) => <Tag tone={PRIORITY_TONE[r.priority]}>{r.priority}</Tag>,
    },
  ];

  /* 简易日历：2026 年 10 月（演示） */
  const calendarCells = useMemo(() => {
    const year = 2026;
    const month = 9; // 10 月（0 基）
    const first = new Date(year, month, 1).getDay();
    const days = new Date(year, month + 1, 0).getDate();
    const cells: ({ day: number; events: FollowUp[] } | null)[] = [];
    for (let i = 0; i < first; i++) cells.push(null);
    for (let d = 1; d <= days; d++) {
      const dateStr = `${year}-10-${String(d).padStart(2, "0")}`;
      cells.push({ day: d, events: FOLLOWUPS.filter((f) => !f.done && f.nextDate === dateStr) });
    }
    return cells;
  }, []);

  const handleAdd = () => {
    if (!form.content.trim()) {
      toast.error("请填写沟通内容");
      return;
    }
    toast.success("跟进记录已保存（演示环境，未写入数据库）");
    setAdding(false);
    setForm({ ...form, content: "", feedback: "", nextPlan: "", nextDate: "" });
  };

  return (
    <div className="page">
      <div className="page__header">
        <div>
          <div className="page__title">跟进管理</div>
          <div className="page__subtitle">
            客户沟通与跟进任务 · 提醒规则沿用「系统设置 → 通知设置」（演示数据）
          </div>
        </div>
        <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
          <div className="view-switch">
            <button
              className={`view-switch__btn${view === "all" ? " view-switch__btn--active" : ""}`}
              onClick={() => setView("all")}
            >
              <ListIcon size={14} /> 全部跟进
            </button>
            <button
              className={`view-switch__btn${view === "todo" ? " view-switch__btn--active" : ""}`}
              onClick={() => setView("todo")}
            >
              <KanbanIcon size={14} /> 我的待办
            </button>
            <button
              className={`view-switch__btn${view === "calendar" ? " view-switch__btn--active" : ""}`}
              onClick={() => setView("calendar")}
            >
              <CalendarIcon size={14} /> 日历视图
            </button>
          </div>
          <button className="btn btn--primary" onClick={() => setAdding(true)}>
            <PlusIcon size={14} /> 新增跟进
          </button>
        </div>
      </div>

      {view !== "calendar" && (
        <>
          <div className="card">
            <div className="toolbar">
              <select className="select" value={method} onChange={(e) => setMethod(e.target.value)}>
                <option>全部</option>
                {FOLLOW_METHODS.map((m) => <option key={m}>{m}</option>)}
              </select>
              <select className="select" value={owner} onChange={(e) => setOwner(e.target.value)}>
                {OWNERS.map((o) => <option key={o}>{o}</option>)}
              </select>
              <span className="toolbar__spacer" />
              <span className="toolbar__meta">
                待跟进 {FOLLOWUPS.filter((f) => !f.done).length} 项 · 逾期{" "}
                <span className="overdue">{FOLLOWUPS.filter(isOverdue).length} 项</span>
              </span>
            </div>
          </div>
          <div className="card" style={{ padding: 0 }}>
            <Table<FollowUp>
              columns={columns}
              data={filtered}
              rowKey={(r) => r.id}
              pageSize={10}
              resizable
              onRowClick={() => toast.info("跟进详情：点击「新增跟进」可查看编辑面板样式（演示）")}
              emptyTitle="暂无跟进记录"
              emptyDesc="点击右上角「新增跟进」创建第一条记录"
            />
          </div>
        </>
      )}

      {view === "calendar" && (
        <div className="card">
          <div className="card__title">
            2026 年 10 月
            <small>显示计划跟进日期 · 红色为已逾期</small>
          </div>
          <div className="calendar">
            <div className="calendar__grid">
              {["日", "一", "二", "三", "四", "五", "六"].map((d) => (
                <div key={d} className="calendar__dow">周{d}</div>
              ))}
              {calendarCells.map((c, i) =>
                c ? (
                  <div
                    key={i}
                    className={`calendar__cell${c.day === 16 ? " calendar__cell--today" : ""}`}
                  >
                    <span className="calendar__day">{c.day}</span>
                    {c.events.map((f) => (
                      <div
                        key={f.id}
                        className={`calendar__evt${isOverdue(f) ? " calendar__evt--overdue" : ""}`}
                        title={`${f.customerName} · ${f.content}`}
                      >
                        {f.customerName}
                      </div>
                    ))}
                  </div>
                ) : (
                  <div key={i} className="calendar__cell calendar__cell--dim" />
                )
              )}
            </div>
          </div>
        </div>
      )}

      {/* 新增跟进抽屉 */}
      <Drawer
        open={adding}
        title="新增跟进记录"
        width={480}
        onClose={() => setAdding(false)}
        footer={
          <>
            <button className="btn" onClick={() => setAdding(false)}>取消</button>
            <button className="btn" onClick={() => toast.info("添加附件：复用项目现有文件存储机制（接口预留）")}>
              添加附件
            </button>
            <button className="btn btn--primary" onClick={handleAdd}>保存</button>
          </>
        }
      >
        <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          <label className="field-grid__item">
            <span className="field-grid__label">关联客户 *</span>
            <select className="select" value={form.customerId} onChange={(e) => setForm({ ...form, customerId: e.target.value })}>
              {CUSTOMERS.map((c) => (
                <option key={c.id} value={c.id}>{c.name}</option>
              ))}
            </select>
          </label>
          <div className="field-grid">
            <label className="field-grid__item">
              <span className="field-grid__label">联系人</span>
              <input className="input" value={form.contact} onChange={(e) => setForm({ ...form, contact: e.target.value })} />
            </label>
            <label className="field-grid__item">
              <span className="field-grid__label">跟进日期</span>
              <input className="input" type="date" value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} />
            </label>
            <label className="field-grid__item">
              <span className="field-grid__label">跟进方式</span>
              <select className="select" value={form.method} onChange={(e) => setForm({ ...form, method: e.target.value })}>
                {FOLLOW_METHODS.map((m) => <option key={m}>{m}</option>)}
              </select>
            </label>
            <label className="field-grid__item">
              <span className="field-grid__label">负责人</span>
              <select className="select" value={form.owner} onChange={(e) => setForm({ ...form, owner: e.target.value })}>
                {OWNERS.filter((o) => o !== "全部").map((o) => <option key={o}>{o}</option>)}
              </select>
            </label>
          </div>
          <label className="field-grid__item">
            <span className="field-grid__label">沟通内容 *</span>
            <textarea className="input" rows={3} value={form.content} onChange={(e) => setForm({ ...form, content: e.target.value })} />
          </label>
          <label className="field-grid__item">
            <span className="field-grid__label">客户反馈</span>
            <textarea className="input" rows={2} value={form.feedback} onChange={(e) => setForm({ ...form, feedback: e.target.value })} />
          </label>
          <div className="field-grid">
            <label className="field-grid__item">
              <span className="field-grid__label">下一步计划</span>
              <input className="input" value={form.nextPlan} onChange={(e) => setForm({ ...form, nextPlan: e.target.value })} />
            </label>
            <label className="field-grid__item">
              <span className="field-grid__label">下次跟进时间</span>
              <input className="input" type="date" value={form.nextDate} onChange={(e) => setForm({ ...form, nextDate: e.target.value })} />
            </label>
          </div>
        </div>
      </Drawer>
    </div>
  );
}
