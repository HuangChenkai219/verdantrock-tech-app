import { useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { Table, type Column } from "../../components/ui/Table";
import { Drawer } from "../../components/ui/Drawer";
import { Tag } from "../../components/ui/Tag";
import { toast } from "../../components/ui/Toast";
import {
  AlertIcon,
  CalendarIcon,
  ChevronLeftIcon,
  ChevronRightIcon,
  GanttIcon,
  KanbanIcon,
  ListIcon,
  MilestoneIcon,
  PlusIcon,
  TargetIcon,
} from "../../components/ui/icons";
import { Crumbs, FileTypeBadge, NotWired } from "../../pages/material/parts";
import {
  PRODUCTS,
  PROJECTS,
  PRIORITY_OPTIONS,
  PRIORITY_TONE,
  RD_OWNERS,
  TASKS,
  TASK_STATUS_COLUMNS,
  TASK_STATUS_TONE,
  TODAY,
  addDaysISO,
  diffDays,
  dowLabel,
  endOfMonth,
  productName,
  projectName,
  startOfMonth,
  startOfWeek,
  type Priority,
  type Task,
  type TaskStatus,
} from "../../mock/material";

/* ============================================================================
 * 研发计划：同一批任务数据的四种视图（列表 / 看板 / 甘特 / 日历）
 * 参考成熟项目管理软件：不是简单的待办清单，而是多视角的计划台。
 * ========================================================================== */

const OWNERS = ["全部", ...RD_OWNERS];
const ALL = "全部";
const ALL_ID = "全部";

type ViewKey = "list" | "board" | "gantt" | "calendar";
const VIEW_ITEMS: { key: ViewKey; label: string; icon: typeof ListIcon }[] = [
  { key: "list", label: "列表视图", icon: ListIcon },
  { key: "board", label: "看板视图", icon: KanbanIcon },
  { key: "gantt", label: "甘特图", icon: GanttIcon },
  { key: "calendar", label: "日历视图", icon: CalendarIcon },
];

export default function MatPlanPage() {
  const navigate = useNavigate();
  const [sp] = useSearchParams();
  const projectParam = sp.get("project");

  const [view, setView] = useState<ViewKey>("list");
  const [productF, setProductF] = useState(ALL_ID);
  const [projectF, setProjectF] = useState(projectParam ?? ALL_ID);
  const [ownerF, setOwnerF] = useState(ALL);
  const [statusF, setStatusF] = useState(ALL);
  const [priorityF, setPriorityF] = useState(ALL);
  const [selected, setSelected] = useState<string[]>([]);
  const [active, setActive] = useState<Task | null>(null);
  const [creating, setCreating] = useState(false);

  const filtered = useMemo(
    () =>
      TASKS.filter(
        (t) =>
          (productF === ALL_ID || t.productId === productF) &&
          (projectF === ALL_ID || t.projectId === projectF) &&
          (ownerF === ALL || t.owner === ownerF) &&
          (statusF === ALL || t.status === statusF) &&
          (priorityF === ALL || t.priority === priorityF)
      ),
    [productF, projectF, ownerF, statusF, priorityF]
  );

  const overdueCount = filtered.filter((t) => t.status !== "已完成" && t.end < TODAY).length;
  const milestoneCount = filtered.filter((t) => t.milestone).length;

  const columns: Column<Task>[] = [
    { key: "name", title: "任务名称", width: 220, sortable: true, render: (r) => <span className="link">{r.name}</span> },
    { key: "id", title: "任务编号", width: 90 },
    { key: "productId", title: "关联产品", width: 170, render: (r) => productName(r.productId) },
    { key: "projectId", title: "关联研发项目", width: 170, render: (r) => projectName(r.projectId) },
    { key: "owner", title: "负责人", width: 82 },
    { key: "start", title: "开始日期", width: 96, sortable: true },
    {
      key: "end",
      title: "截止日期",
      width: 100,
      sortable: true,
      render: (r) => (
        <span className={r.status !== "已完成" && r.end < TODAY ? "overdue" : undefined}>{r.end}</span>
      ),
    },
    {
      key: "priority",
      title: "优先级",
      width: 76,
      render: (r) => <Tag tone={PRIORITY_TONE[r.priority]}>{r.priority}</Tag>,
    },
    {
      key: "progress",
      title: "完成进度",
      width: 120,
      render: (r) => (
        <span style={{ display: "flex", alignItems: "center", gap: 6 }}>
          <span className="progress" style={{ flex: 1 }}>
            <span className="progress__bar" style={{ width: `${r.progress}%` }} />
          </span>
          <span style={{ fontSize: "var(--font-size-xs)", minWidth: 26 }}>{r.progress}%</span>
        </span>
      ),
    },
    {
      key: "status",
      title: "当前状态",
      width: 86,
      render: (r) => <Tag tone={TASK_STATUS_TONE[r.status]}>{r.status}</Tag>,
    },
  ];

  return (
    <div className="page">
      <Crumbs items={[{ label: "材料研发", onClick: () => navigate("/material/overview") }, { label: "研发计划" }]} />

      <div className="page__header">
        <div>
          <div className="page__title">研发计划</div>
          <div className="page__subtitle">
            同一批任务的多视角呈现 · 支持列表、看板、甘特图与日历（演示数据）
          </div>
        </div>
        <div className="toolbar">
          <span className="mat-switch">
            {VIEW_ITEMS.map((v) => (
              <button
                key={v.key}
                className={`mat-switch__btn${view === v.key ? " mat-switch__btn--active" : ""}`}
                onClick={() => setView(v.key)}
              >
                <v.icon size={13} /> {v.label}
              </button>
            ))}
          </span>
          <button className="btn" onClick={() => toast.info("新建研发计划：表单待接入后端")}>
            <PlusIcon size={14} /> 新建计划
          </button>
          <button className="btn btn--primary" onClick={() => setCreating(true)}>
            <PlusIcon size={14} /> 新建任务
          </button>
        </div>
      </div>

      {/* 概览条 */}
      <div className="rel-bar">
        <span>共 {filtered.length} 个任务</span>
        {overdueCount > 0 && (
          <span style={{ color: "var(--color-danger)" }}>
            <AlertIcon size={12} /> 逾期 {overdueCount} 个
          </span>
        )}
        <span>
          <MilestoneIcon size={12} /> 里程碑 {milestoneCount} 个
        </span>
        <span className="toolbar__spacer" />
        <span style={{ color: "var(--color-text-tertiary)" }}>不绑定具体产品：{PRODUCTS.length} 个产品共用同一套计划数据结构</span>
      </div>

      {/* 筛选区（四视图共用） */}
      <div className="card">
        <div className="toolbar">
          <select className="select" value={productF} onChange={(e) => { setProductF(e.target.value); setProjectF(ALL_ID); }}>
            <option value={ALL_ID}>全部产品</option>
            {PRODUCTS.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
          <select className="select" value={projectF} onChange={(e) => setProjectF(e.target.value)}>
            <option value={ALL_ID}>全部研发项目</option>
            {PROJECTS.filter((p) => productF === ALL_ID || p.productId === productF).map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
          <select className="select" value={ownerF} onChange={(e) => setOwnerF(e.target.value)}>
            {OWNERS.map((o) => (
              <option key={o}>{o}</option>
            ))}
          </select>
          <select className="select" value={statusF} onChange={(e) => setStatusF(e.target.value)}>
            {[ALL, ...TASK_STATUS_COLUMNS].map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
          <select className="select" value={priorityF} onChange={(e) => setPriorityF(e.target.value)}>
            {[ALL, ...PRIORITY_OPTIONS].map((p) => (
              <option key={p}>{p}</option>
            ))}
          </select>
          <button
            className="btn"
            onClick={() => {
              setProductF(ALL_ID);
              setProjectF(ALL_ID);
              setOwnerF(ALL);
              setStatusF(ALL);
              setPriorityF(ALL);
            }}
          >
            重置
          </button>
          <span className="toolbar__spacer" />
          <span className="toolbar__meta">
            共 {filtered.length} 条{selected.length > 0 && ` · 已选 ${selected.length}`}
          </span>
        </div>
      </div>

      {view === "list" && (
        <div className="card" style={{ padding: 0 }}>
          <Table<Task>
            columns={columns}
            data={filtered}
            rowKey={(r) => r.id}
            selectable
            selectedKeys={selected}
            onSelectionChange={setSelected}
            onRowClick={setActive}
            pageSize={10}
            resizable
            emptyTitle="没有匹配的研发任务"
            emptyDesc="调整筛选条件，或点击右上角「新建任务」创建"
          />
        </div>
      )}

      {view === "board" && <BoardView tasks={filtered} onOpen={setActive} />}
      {view === "gantt" && <GanttView tasks={filtered} onOpen={setActive} />}
      {view === "calendar" && <CalendarView tasks={filtered} onOpen={setActive} />}

      {/* 任务详情抽屉 */}
      <TaskDrawer task={active} onClose={() => setActive(null)} />

      {/* 新建任务 */}
      <NewTaskDrawer
        open={creating}
        onClose={() => setCreating(false)}
        onCreate={() => {
          setCreating(false);
          toast.success("任务已创建（演示环境，未写入数据库）");
        }}
      />

      <NotWired text="任务的持久化、依赖计算、自动排期与提醒推送均需后端支持。" />
    </div>
  );
}

/* ============================================================================
 * 看板视图
 * ========================================================================== */
function BoardView({ tasks, onOpen }: { tasks: Task[]; onOpen: (t: Task) => void }) {
  const [dragging, setDragging] = useState<string | null>(null);
  const [overCol, setOverCol] = useState<TaskStatus | null>(null);

  return (
    <div className="plan-board">
      {TASK_STATUS_COLUMNS.map((status) => {
        const list = tasks.filter((t) => t.status === status);
        return (
          <div key={status} className="plan-col">
            <div className="plan-col__head">
              <span>{status}</span>
              <span className="plan-col__count">{list.length}</span>
            </div>
            <div
              className={`plan-col__body${overCol === status && dragging ? " plan-col__body--over" : ""}`}
              onDragOver={(e) => {
                e.preventDefault();
                setOverCol(status);
              }}
              onDragLeave={() => setOverCol(null)}
              onDrop={() => {
                if (dragging) {
                  const t = TASKS.find((x) => x.id === dragging);
                  toast.info(`演示：${t?.name ?? "任务"} → ${status}（未持久化）`);
                }
                setDragging(null);
                setOverCol(null);
              }}
            >
              {list.length === 0 ? (
                <div className="plan-col__empty">暂无任务</div>
              ) : (
                list.map((t) => (
                  <div
                    key={t.id}
                    className={`plan-card${dragging === t.id ? " plan-card--dragging" : ""}${
                      t.status !== "已完成" && t.end < TODAY ? " plan-card--overdue" : ""
                    }`}
                    draggable
                    onDragStart={() => setDragging(t.id)}
                    onDragEnd={() => setDragging(null)}
                    onClick={() => onOpen(t)}
                  >
                    <span className="plan-card__name">
                      {t.milestone && <MilestoneIcon size={13} style={{ color: "var(--color-primary)" }} />}
                      {t.name}
                    </span>
                    <span className="plan-card__meta">
                      <span>{t.owner}</span>
                      <span className={t.status !== "已完成" && t.end < TODAY ? "overdue" : undefined}>
                        {t.end}
                      </span>
                    </span>
                    <span className="progress">
                      <span className="progress__bar" style={{ width: `${t.progress}%` }} />
                    </span>
                    <span className="plan-card__foot">
                      <Tag tone={PRIORITY_TONE[t.priority]}>{t.priority}</Tag>
                      <span style={{ fontSize: "var(--font-size-xs)", color: "var(--color-text-tertiary)" }}>
                        {t.progress}%
                      </span>
                    </span>
                  </div>
                ))
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}

/* ============================================================================
 * 甘特图
 * ========================================================================== */
type Scale = "day" | "week" | "month";
const UNIT_WIDTH: Record<Scale, number> = { day: 34, week: 16, month: 6 };

function GanttView({ tasks, onOpen }: { tasks: Task[]; onOpen: (t: Task) => void }) {
  const [scale, setScale] = useState<Scale>("week");
  const [showParentOnly, setShowParentOnly] = useState(false);

  const list = useMemo(() => {
    /** 父子结构：父任务在前，子任务缩进跟随 */
    const roots = tasks.filter((t) => !t.parentId);
    const children = tasks.filter((t) => t.parentId);
    const ordered = [...roots];
    children.forEach((c) => {
      const idx = ordered.findIndex((x) => x.id === c.parentId);
      if (idx >= 0) {
        let insertAt = idx + 1;
        while (insertAt < ordered.length && ordered[insertAt].parentId === c.parentId) insertAt++;
        ordered.splice(insertAt, 0, c);
      } else {
        ordered.push(c);
      }
    });
    return showParentOnly ? ordered.filter((t) => !t.parentId) : ordered;
  }, [tasks, showParentOnly]);

  const range = useMemo(() => {
    if (list.length === 0) {
      return { start: startOfWeek(TODAY), end: addDaysISO(startOfWeek(TODAY), 41) };
    }
    const starts = list.map((t) => t.start);
    const ends = list.map((t) => t.end);
    const min = startOfWeek(starts.reduce((a, b) => (a < b ? a : b)));
    const max = ends.reduce((a, b) => (a > b ? a : b));
    return { start: min, end: addDaysISO(max, 7) };
  }, [list]);

  const totalDays = Math.max(1, diffDays(range.start, range.end) + 1);
  const unit = UNIT_WIDTH[scale];
  const width = totalDays * unit;

  /** 表头刻度 */
  const headUnits = useMemo(() => {
    const arr: { key: string; label: string; sub: string; left: number; width: number; weekend: boolean; today: boolean }[] = [];
    if (scale === "day") {
      for (let i = 0; i < totalDays; i++) {
        const d = addDaysISO(range.start, i);
        const dow = dowLabel(d);
        arr.push({
          key: d,
          label: d.slice(8),
          sub: dow.slice(1),
          left: i * unit,
          width: unit,
          weekend: dow === "周六" || dow === "周日",
          today: d === TODAY,
        });
      }
    } else if (scale === "week") {
      for (let i = 0; i < totalDays; i += 7) {
        const d = addDaysISO(range.start, i);
        arr.push({
          key: d,
          label: d.slice(5),
          sub: `第 ${Math.floor(i / 7) + 1} 周`,
          left: i * unit,
          width: 7 * unit,
          weekend: false,
          today: TODAY >= d && TODAY < addDaysISO(d, 7),
        });
      }
    } else {
      let i = 0;
      let cursor = range.start;
      while (cursor <= range.end) {
        const monthStart = cursor;
        const days = Math.max(1, diffDays(monthStart, endOfMonth(monthStart)) + 1);
        arr.push({
          key: monthStart,
          label: monthStart.slice(0, 7),
          sub: monthStart.slice(5, 7),
          left: i * unit,
          width: days * unit,
          weekend: false,
          today: TODAY.slice(0, 7) === monthStart.slice(0, 7),
        });
        i += days;
        cursor = addDaysISO(monthStart, days);
        if (diffDays(monthStart, cursor) === 0) break;
      }
    }
    return arr;
  }, [scale, range, totalDays, unit]);

  /** 月分组表头（第一行） */
  const months = useMemo(() => {
    const arr: { key: string; label: string; left: number; width: number }[] = [];
    let cursor = range.start;
    let offset = 0;
    while (cursor <= range.end) {
      const daysInMonth = diffDays(cursor, endOfMonth(cursor)) + 1;
      arr.push({ key: cursor, label: cursor.slice(0, 7), left: offset * unit, width: daysInMonth * unit });
      offset += daysInMonth;
      cursor = addDaysISO(cursor, daysInMonth);
    }
    return arr;
  }, [range, unit]);

  const x = (d: string) => diffDays(range.start, d) * unit;
  const todayX = x(TODAY);

  /** 依赖连线坐标 */
  const deps = useMemo(() => {
    const map = new Map(list.map((t) => [t.id, t]));
    const lines: { key: string; d: string }[] = [];
    list.forEach((t, i) => {
      (t.deps ?? []).forEach((depId) => {
        const from = map.get(depId);
        const fromIdx = list.findIndex((x) => x.id === depId);
        if (!from || fromIdx < 0) return;
        const x1 = x(from.end) + Math.max(8, diffDays(from.start, from.end) * unit);
        const y1 = fromIdx * 36 + 18;
        const x2 = x(t.start);
        const y2 = i * 36 + 18;
        const midX = Math.max(x1 + 10, x2 - 10);
        lines.push({
          key: `${depId}-${t.id}`,
          d: `M ${x1} ${y1} L ${midX} ${y1} L ${midX} ${y2} L ${x2 - 4} ${y2}`,
        });
      });
    });
    return lines;
  }, [list, unit]);

  return (
    <div className="gantt">
      <div className="gantt__toolbar">
        <span style={{ fontSize: "var(--font-size-sm)", color: "var(--color-text-secondary)" }}>
          时间范围：{range.start} ~ {range.end}（{totalDays} 天）
        </span>
        <span className="toolbar__spacer" />
        <label style={{ display: "inline-flex", alignItems: "center", gap: 6, fontSize: "var(--font-size-sm)", color: "var(--color-text-secondary)" }}>
          <input
            type="checkbox"
            checked={showParentOnly}
            onChange={(e) => setShowParentOnly(e.target.checked)}
          />
          仅显示父任务
        </label>
        <span className="mat-switch">
          {(["day", "week", "month"] as Scale[]).map((s) => (
            <button
              key={s}
              className={`mat-switch__btn${scale === s ? " mat-switch__btn--active" : ""}`}
              onClick={() => setScale(s)}
            >
              {s === "day" ? "日" : s === "week" ? "周" : "月"}
            </button>
          ))}
        </span>
      </div>

      <div className="gantt__layout">
        {/* 左侧任务列表 */}
        <div className="gantt__left">
          <div className="gantt__left-head">任务名称</div>
          {list.length === 0 && <div className="mat-empty-mini">当前筛选下没有任务</div>}
          {list.map((t) => (
            <div
              key={t.id}
              className={`gantt__left-row${t.parentId ? " gantt__left-row--child" : " gantt__left-row--parent"}`}
              onClick={() => onOpen(t)}
              style={{ cursor: "pointer" }}
            >
              {t.milestone ? (
                <MilestoneIcon size={13} style={{ color: "var(--color-primary)" }} />
              ) : t.parentId ? (
                <span style={{ color: "var(--color-text-tertiary)" }}>└</span>
              ) : (
                <TargetIcon size={13} style={{ color: "var(--color-primary)" }} />
              )}
              <span className="gantt__left-name" title={t.name}>
                {t.name}
              </span>
              <span style={{ fontSize: "var(--font-size-xs)", color: "var(--color-text-tertiary)" }}>
                {t.progress}%
              </span>
            </div>
          ))}
        </div>

        {/* 右侧时间轴 */}
        <div className="gantt__right">
          <div className="gantt__inner" style={{ width }}>
            <div className="gantt__head">
              {months.map((m) => (
                <div key={m.key} className="gantt__head-month" style={{ left: m.left, width: m.width }}>
                  {m.label}
                </div>
              ))}
              {headUnits.map((u) => (
                <div
                  key={u.key}
                  className={`gantt__head-unit${u.weekend ? " gantt__head-unit--weekend" : ""}${
                    u.today ? " gantt__head-unit--today" : ""
                  }`}
                  style={{ left: u.left, width: u.width }}
                >
                  <span>{u.label}</span>
                  <span style={{ fontSize: 9, opacity: 0.75 }}>{u.sub}</span>
                </div>
              ))}
            </div>

            <div style={{ position: "relative" }}>
              {list.map((t) => (
                <div key={t.id} className="gantt__row">
                  <span className="gantt__row-grid">
                    {months.map((m) => (
                      <span key={m.key} className="gantt__grid-line" style={{ left: m.left }} />
                    ))}
                  </span>
                  {t.milestone ? (
                    <span
                      className="gantt__ms"
                      style={{ left: Math.max(0, x(t.start) - 8) }}
                      title={`里程碑：${t.name}（${t.start}）`}
                      onClick={() => onOpen(t)}
                    />
                  ) : (
                    <span
                      className={`gantt__bar${
                        t.status === "已完成"
                          ? " gantt__bar--done"
                          : t.status === "待审核"
                          ? " gantt__bar--review"
                          : t.status === "已暂停"
                          ? " gantt__bar--paused"
                          : ""
                      }${t.parentId ? "" : " gantt__bar--parent"}`}
                      style={{
                        left: x(t.start),
                        width: Math.max(8, diffDays(t.start, t.end) * unit + unit),
                      }}
                      title={`${t.name}\n${t.start} ~ ${t.end}\n负责人：${t.owner} · 进度 ${t.progress}%`}
                      onClick={() => onOpen(t)}
                    >
                      <span className="gantt__bar-fill" style={{ width: `${t.progress}%` }} />
                      <span className="gantt__bar-label">{t.progress}%</span>
                    </span>
                  )}
                </div>
              ))}

              {/* 今天基准线与依赖线 */}
              <span
                className="gantt__today-line"
                style={{ left: todayX, top: 0, height: list.length * 36 }}
              />
              <svg className="gantt__deps" width={width} height={list.length * 36}>
                {deps.map((l) => (
                  <path key={l.key} d={l.d} fill="none" stroke="var(--color-text-tertiary)" strokeWidth="1" strokeDasharray="3 2" />
                ))}
              </svg>
            </div>
          </div>
        </div>
      </div>

      <div className="gantt__legend">
        <span className="gantt__legend-item">
          <span className="gantt__legend-swatch" /> 进行中（内填充为完成度）
        </span>
        <span className="gantt__legend-item">
          <span className="gantt__legend-swatch" style={{ background: "var(--color-success)" }} /> 已完成
        </span>
        <span className="gantt__legend-item">
          <span className="gantt__legend-swatch" style={{ background: "var(--color-warning)" }} /> 待审核
        </span>
        <span className="gantt__legend-item">
          <span className="gantt__legend-swatch" style={{ background: "var(--color-text-tertiary)" }} /> 已暂停
        </span>
        <span className="gantt__legend-item">
          <span className="gantt__legend-ms" /> 里程碑
        </span>
        <span className="gantt__legend-item">
          <span style={{ display: "inline-block", width: 12, borderTop: "1px dashed var(--color-text-tertiary)" }} /> 任务依赖
        </span>
        <span className="gantt__legend-item">
          <span style={{ display: "inline-block", width: 2, height: 12, background: "var(--color-danger)" }} /> 今天
        </span>
        <span style={{ marginLeft: "auto" }}>拖动右侧滚动条查看更多时间范围</span>
      </div>
    </div>
  );
}

/* ============================================================================
 * 日历视图（月 / 周）
 * ========================================================================== */
function CalendarView({ tasks, onOpen }: { tasks: Task[]; onOpen: (t: Task) => void }) {
  const [mode, setMode] = useState<"month" | "week">("month");
  const [anchor, setAnchor] = useState(TODAY);

  const days = useMemo(() => {
    if (mode === "week") {
      const s = startOfWeek(anchor);
      return Array.from({ length: 7 }, (_, i) => addDaysISO(s, i));
    }
    const gridStart = startOfWeek(startOfMonth(anchor));
    return Array.from({ length: 42 }, (_, i) => addDaysISO(gridStart, i));
  }, [mode, anchor]);

  const eventsOf = (d: string) => tasks.filter((t) => t.start <= d && t.end >= d);

  const shift = (dir: number) => {
    setAnchor((a) => (mode === "week" ? addDaysISO(a, dir * 7) : addDaysISO(startOfMonth(a), dir * 32).slice(0, 8) + "01"));
  };

  const title =
    mode === "week"
      ? `${days[0].slice(0, 10)} ~ ${days[6].slice(0, 10)}`
      : anchor.slice(0, 7);

  return (
    <div className="cal">
      <div className="gantt__toolbar">
        <button className="btn btn--icon" onClick={() => shift(-1)} aria-label="上一个">
          <ChevronLeftIcon size={14} />
        </button>
        <strong style={{ fontSize: "var(--font-size-md)" }}>{title}</strong>
        <button className="btn btn--icon" onClick={() => shift(1)} aria-label="下一个">
          <ChevronRightIcon size={14} />
        </button>
        <button className="btn btn--sm" onClick={() => setAnchor(TODAY)}>
          回到今天
        </button>
        <span className="toolbar__spacer" />
        <span className="mat-switch">
          <button
            className={`mat-switch__btn${mode === "month" ? " mat-switch__btn--active" : ""}`}
            onClick={() => setMode("month")}
          >
            月视图
          </button>
          <button
            className={`mat-switch__btn${mode === "week" ? " mat-switch__btn--active" : ""}`}
            onClick={() => setMode("week")}
          >
            周视图
          </button>
        </span>
      </div>
      <div className="cal__grid">
        {["一", "二", "三", "四", "五", "六", "日"].map((d) => (
          <div key={d} className="cal__dow">
            周{d}
          </div>
        ))}
        {days.map((d) => {
          const evts = eventsOf(d);
          const dim = d.slice(0, 7) !== anchor.slice(0, 7) && mode === "month";
          const isToday = d === TODAY;
          return (
            <div
              key={d}
              className={`cal__cell${dim ? " cal__cell--dim" : ""}${isToday ? " cal__cell--today" : ""}`}
            >
              <span className="cal__day">{Number(d.slice(8))}</span>
              {evts.slice(0, 3).map((t) => (
                <button
                  key={t.id}
                  className={`cal__evt${
                    t.milestone
                      ? " cal__evt--ms"
                      : t.status === "已完成"
                      ? " cal__evt--done"
                      : t.end < TODAY
                      ? " cal__evt--overdue"
                      : ""
                  }`}
                  title={`${t.name}（${t.start} ~ ${t.end}）`}
                  onClick={() => onOpen(t)}
                >
                  {t.milestone ? "◆ " : ""}
                  {t.name}
                </button>
              ))}
              {evts.length > 3 && (
                <span className="cal__more">还有 {evts.length - 3} 项…</span>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

/* ============================================================================
 * 任务详情抽屉
 * ========================================================================== */
function TaskDrawer({ task, onClose }: { task: Task | null; onClose: () => void }) {
  if (!task) return null;
  const parents = TASKS.filter((t) => t.parentId === task.id);
  const relatedFiles = task.files ?? [];
  return (
    <Drawer
      open={!!task}
      title={
        <span style={{ display: "flex", alignItems: "center", gap: 8 }}>
          {task.milestone && <MilestoneIcon size={15} />}
          {task.name}
          <Tag tone={TASK_STATUS_TONE[task.status]}>{task.status}</Tag>
        </span>
      }
      width={560}
      onClose={onClose}
      footer={
        <>
          <button className="btn" onClick={() => toast.info("编辑任务：演示环境未持久化")}>
            编辑任务
          </button>
          <button
            className="btn btn--primary"
            onClick={() => toast.info("变更状态/推进进度：演示操作")}
          >
            更新进度
          </button>
        </>
      }
    >
      <div className="mat-fields">
        {[
          ["任务编号", task.id],
          ["所属产品", productName(task.productId)],
          ["所属项目", projectName(task.projectId)],
          ["负责人", task.owner],
          ["开始日期", task.start],
          ["截止日期", task.end],
          ["优先级", task.priority],
          ["计划进度", `${task.progress}%`],
          ["父任务", task.parentId ? (TASKS.find((t) => t.id === task.parentId)?.name ?? task.parentId) : "—"],
          ["依赖任务", task.deps?.join("、") || "—"],
        ].map(([k, v]) => (
          <div key={k} className="mat-fields__item">
            <span className="mat-fields__label">{k}</span>
            <span
              className="mat-fields__value"
              style={
                k === "截止日期" && task.status !== "已完成" && task.end < TODAY
                  ? { color: "var(--color-danger)", fontWeight: 500 }
                  : undefined
              }
            >
              {v}
            </span>
          </div>
        ))}
        <div className="mat-fields__item mat-fields__item--full">
          <span className="mat-fields__label">完成进度</span>
          <span className="progress" style={{ marginTop: 4 }}>
            <span className="progress__bar" style={{ width: `${task.progress}%` }} />
          </span>
        </div>
        <div className="mat-fields__item mat-fields__item--full">
          <span className="mat-fields__label">任务说明</span>
          <span className="mat-fields__value">{task.description || "—"}</span>
        </div>
      </div>

      <div className="mat-section">
        <div className="mat-section__title">
          <span>子任务</span>
          <small>{(task.subtasks ?? []).length} 项</small>
        </div>
        {(task.subtasks ?? []).length === 0 && parents.length === 0 ? (
          <div className="mat-note">暂无子任务，也没有下级任务。</div>
        ) : (
          <>
            {(task.subtasks ?? []).map((s, i) => (
              <div key={i} className="att-row">
                <input type="checkbox" checked={s.done} readOnly />
                <span className="att-row__name">{s.name}</span>
                <Tag tone={s.done ? "success" : "neutral"}>{s.done ? "已完成" : "未完成"}</Tag>
              </div>
            ))}
            {parents.map((p) => (
              <div key={p.id} className="att-row">
                <span className="att-row__name">下级任务：{p.name}</span>
                <Tag tone={TASK_STATUS_TONE[p.status]}>{p.status}</Tag>
              </div>
            ))}
          </>
        )}
      </div>

      <div className="mat-section">
        <div className="mat-section__title">
          <span>相关文件</span>
          <small>{relatedFiles.length} 个</small>
        </div>
        {relatedFiles.length === 0 ? (
          <div className="mat-note">暂无关联文件，可在研发文件库中把已有文件关联到本任务。</div>
        ) : (
          relatedFiles.map((f, i) => (
            <div key={i} className="att-row">
              <FileTypeBadge type={f.type} size={24} />
              <span className="att-row__name">{f.name}</span>
              <button className="btn btn--sm" onClick={() => toast.info("打开文件：文件服务待接入")}>
                打开
              </button>
            </div>
          ))
        )}
      </div>

      <div className="mat-section">
        <div className="mat-section__title">备注</div>
        <div className="mat-note" style={{ marginTop: 0 }}>
          {task.note || "—"}
        </div>
      </div>
      <NotWired text="子任务、依赖与关联文件的保存均需后端支持。" />
    </Drawer>
  );
}

/* ============================================================================
 * 新建任务面板
 * ========================================================================== */
function NewTaskDrawer({
  open,
  onClose,
  onCreate,
}: {
  open: boolean;
  onClose: () => void;
  onCreate: () => void;
}) {
  const [form, setForm] = useState({
    name: "",
    productId: PRODUCTS[0].id,
    projectId: "",
    owner: RD_OWNERS[0],
    start: TODAY,
    end: addDaysISO(TODAY, 14),
    priority: "中" as Priority,
    status: "待开始" as TaskStatus,
    progress: 0,
    milestone: false,
    description: "",
    note: "",
  });

  const submit = () => {
    if (!form.name.trim()) {
      toast.error("请填写任务名称");
      return;
    }
    if (form.end < form.start) {
      toast.error("截止日期不能早于开始日期");
      return;
    }
    if (form.progress < 0 || form.progress > 100) {
      toast.error("计划进度需在 0–100 之间");
      return;
    }
    onCreate();
    setForm({ ...form, name: "", progress: 0, description: "", note: "" });
  };

  return (
    <Drawer
      open={open}
      title="新建研发任务"
      width={540}
      onClose={onClose}
      footer={
        <>
          <button className="btn" onClick={onClose}>
            取消
          </button>
          <button className="btn btn--primary" onClick={submit}>
            创建任务
          </button>
        </>
      }
    >
      <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
        <label className="mat-fields__item">
          <span className="mat-fields__label">
            任务名称 <b style={{ color: "var(--color-danger)" }}>*</b>
          </span>
          <input className="input" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="例如：C35 掺量窗口补充" />
        </label>
        <div className="mat-fields">
          <label className="mat-fields__item">
            <span className="mat-fields__label">所属产品</span>
            <select className="select" value={form.productId} onChange={(e) => setForm({ ...form, productId: e.target.value, projectId: "" })}>
              {PRODUCTS.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          </label>
          <label className="mat-fields__item">
            <span className="mat-fields__label">所属项目</span>
            <select className="select" value={form.projectId} onChange={(e) => setForm({ ...form, projectId: e.target.value })}>
              <option value="">不关联项目</option>
              {PROJECTS.filter((p) => p.productId === form.productId).map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          </label>
          <label className="mat-fields__item">
            <span className="mat-fields__label">负责人</span>
            <select className="select" value={form.owner} onChange={(e) => setForm({ ...form, owner: e.target.value })}>
              {RD_OWNERS.map((o) => (
                <option key={o}>{o}</option>
              ))}
            </select>
          </label>
          <label className="mat-fields__item">
            <span className="mat-fields__label">开始日期</span>
            <input type="date" className="input" value={form.start} onChange={(e) => setForm({ ...form, start: e.target.value })} />
          </label>
          <label className="mat-fields__item">
            <span className="mat-fields__label">截止日期</span>
            <input type="date" className="input" value={form.end} onChange={(e) => setForm({ ...form, end: e.target.value })} />
          </label>
          <label className="mat-fields__item">
            <span className="mat-fields__label">优先级</span>
            <select className="select" value={form.priority} onChange={(e) => setForm({ ...form, priority: e.target.value as Priority })}>
              {PRIORITY_OPTIONS.map((p) => (
                <option key={p}>{p}</option>
              ))}
            </select>
          </label>
          <label className="mat-fields__item">
            <span className="mat-fields__label">状态</span>
            <select className="select" value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value as TaskStatus })}>
              {TASK_STATUS_COLUMNS.map((s) => (
                <option key={s}>{s}</option>
              ))}
            </select>
          </label>
          <label className="mat-fields__item">
            <span className="mat-fields__label">计划进度（%）</span>
            <input
              type="number"
              className="input"
              min={0}
              max={100}
              value={form.progress}
              onChange={(e) => setForm({ ...form, progress: Number(e.target.value) })}
            />
          </label>
        </div>
        <label style={{ display: "flex", alignItems: "center", gap: 8, fontSize: "var(--font-size-sm)" }}>
          <input type="checkbox" checked={form.milestone} onChange={(e) => setForm({ ...form, milestone: e.target.checked })} />
          设为里程碑节点
        </label>
        <label className="mat-fields__item">
          <span className="mat-fields__label">任务说明</span>
          <textarea className="input" style={{ height: 64, padding: "8px 10px", resize: "vertical" }} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
        </label>
        <label className="mat-fields__item">
          <span className="mat-fields__label">备注</span>
          <textarea className="input" style={{ height: 56, padding: "8px 10px", resize: "vertical" }} value={form.note} onChange={(e) => setForm({ ...form, note: e.target.value })} />
        </label>
        <div className="mat-note">
          子任务、依赖任务与关联文件可在任务创建后，在详情面板中补充。
        </div>
      </div>
    </Drawer>
  );
}
