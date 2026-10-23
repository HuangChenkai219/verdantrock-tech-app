import { useMemo, useState, type Dispatch, type ReactNode, type SetStateAction } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { Table, type Column } from "../../components/ui/Table";
import { Drawer } from "../../components/ui/Drawer";
import { Tabs } from "../../components/ui/Tabs";
import { Tag } from "../../components/ui/Tag";
import { toast } from "../../components/ui/Toast";
import {
  AlertIcon,
  ChevronDownIcon,
  CloseIcon,
  DownloadIcon,
  EyeIcon,
  HistoryIcon,
  PlusIcon,
  SearchIcon,
  TrashIcon,
  UploadIcon,
} from "../../components/ui/icons";
import { Crumbs, EmptyMini, FileTypeBadge, NotWired } from "../../pages/material/parts";
import {
  EXPERIMENTS,
  EXP_STATUS_OPTIONS,
  EXP_STATUS_TONE,
  EXP_TEMPLATES,
  EXP_TYPES,
  PRODUCTS,
  PROJECTS,
  RD_OWNERS,
  expDetail,
  productName,
  projectName,
  type ConditionField,
  type Experiment,
  type ExpStatus,
  type ExpType,
  type FormulaRow,
  type ResultRow,
} from "../../mock/material";

/* ============================================================================
 * 试验记录：参考电子实验记录本（ELN）
 * 列表 -> 文档式详情；新建采用六分区结构化编辑器 + 通用模板选择。
 * 所有字段均为通用设计，不绑定某一种具体材料。
 * ========================================================================== */

const OWNERS = ["全部", ...RD_OWNERS];
const DATE_FILTERS = [
  { key: "all", label: "全部时间" },
  { key: "7", label: "近 7 天" },
  { key: "30", label: "近 30 天" },
  { key: "90", label: "近 90 天" },
] as const;

type View = "list" | "detail" | "new";

export default function MatExperimentsPage() {
  const navigate = useNavigate();
  const [sp, setSp] = useSearchParams();
  const expParam = sp.get("exp");

  const [view, setView] = useState<View>(expParam ? "detail" : "list");
  const [active, setActive] = useState<Experiment | null>(
    EXPERIMENTS.find((e) => e.id === expParam) ?? null
  );

  /* ---- 列表筛选条件 ---- */
  const [q, setQ] = useState("");
  const [productF, setProductF] = useState("全部");
  const [projectF, setProjectF] = useState("全部");
  const [typeF, setTypeF] = useState("全部");
  const [ownerF, setOwnerF] = useState("全部");
  const [statusF, setStatusF] = useState("全部");
  const [dateF, setDateF] = useState<string>("all");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [selected, setSelected] = useState<string[]>([]);

  const dateToday = Date.parse("2026-10-16T00:00:00Z");

  const filtered = useMemo(() => {
    return EXPERIMENTS.filter((e) => {
      const kw = q.trim().toLowerCase();
      const hit =
        !kw ||
        e.name.toLowerCase().includes(kw) ||
        e.id.toLowerCase().includes(kw) ||
        e.owner.toLowerCase().includes(kw);
      const d = Date.parse(`${e.date}T00:00:00Z`);
      const within = dateF === "all" ? true : dateToday - d <= Number(dateF) * 86400000 && d <= dateToday;
      const fromOk = !dateFrom || e.date >= dateFrom;
      const toOk = !dateTo || e.date <= dateTo;
      return (
        hit &&
        (productF === "全部" || e.productId === productF) &&
        (projectF === "全部" || e.projectId === projectF) &&
        (typeF === "全部" || e.type === typeF) &&
        (ownerF === "全部" || e.owner === ownerF) &&
        (statusF === "全部" || e.status === statusF) &&
        within &&
        fromOk &&
        toOk
      );
    });
  }, [q, productF, projectF, typeF, ownerF, statusF, dateF, dateFrom, dateTo]);

  const projectOptions =
    productF === "全部"
      ? PROJECTS
      : PROJECTS.filter((p) => p.productId === productF);

  const openDetail = (e: Experiment) => {
    setActive(e);
    setView("detail");
    setSp({ exp: e.id });
  };
  const backToList = () => {
    setView("list");
    setActive(null);
    setSp({});
  };

  const columns: Column<Experiment>[] = [
    { key: "id", title: "试验编号", width: 120, sortable: true },
    { key: "name", title: "试验名称", width: 220, sortable: true, render: (r) => <span className="link">{r.name}</span> },
    { key: "productId", title: "所属产品", width: 180, render: (r) => productName(r.productId) },
    { key: "projectId", title: "关联研发项目", width: 180, render: (r) => projectName(r.projectId) },
    { key: "type", title: "试验类型", width: 100 },
    { key: "date", title: "试验日期", width: 100, sortable: true },
    { key: "owner", title: "试验负责人", width: 100 },
    { key: "version", title: "版本", width: 64 },
    { key: "status", title: "试验状态", width: 88, render: (r) => <Tag tone={EXP_STATUS_TONE[r.status]}>{r.status}</Tag> },
    { key: "updatedAt", title: "最近修改", width: 130, sortable: true },
  ];

  if (view === "new") {
    return (
      <ExperimentEditor
        onCancel={backToList}
        onSave={() => {
          toast.success("试验记录已保存（演示环境，未写入数据库）");
          backToList();
        }}
      />
    );
  }

  if (view === "detail" && active) {
    return (
      <ExperimentDetail
        exp={active}
        siblings={filtered.length > 0 ? filtered : EXPERIMENTS}
        onSwitch={(e) => {
          setActive(e);
          setSp({ exp: e.id });
        }}
        onBack={backToList}
      />
    );
  }

  return (
    <div className="page">
      <Crumbs items={[{ label: "材料研发", onClick: () => navigate("/material/overview") }, { label: "试验记录" }]} />

      <div className="page__header">
        <div>
          <div className="page__title">试验记录</div>
          <div className="page__subtitle">
            统一管理不同产品的研发试验、技术参数与试验结果 · 支持模板化记录（演示数据）
          </div>
        </div>
        <div className="toolbar">
          <button className="btn" onClick={() => toast.info("试验模板管理：接口预留，当前展示内置模板")}>
            模板设置
          </button>
          <button className="btn btn--primary" onClick={() => setView("new")}>
            <PlusIcon size={14} /> 新建试验
          </button>
        </div>
      </div>

      <div className="card">
        <div className="toolbar">
          <input
            className="input input--search"
            placeholder="搜索试验名称 / 编号 / 负责人"
            value={q}
            onChange={(e) => setQ(e.target.value)}
          />
          <select className="select" value={productF} onChange={(e) => { setProductF(e.target.value); setProjectF("全部"); }}>
            <option value="全部">全部产品</option>
            {PRODUCTS.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
          <select className="select" value={projectF} onChange={(e) => setProjectF(e.target.value)}>
            <option value="全部">全部研发项目</option>
            {projectOptions.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
          <select className="select" value={typeF} onChange={(e) => setTypeF(e.target.value)}>
            {["全部", ...EXP_TYPES].map((t) => (
              <option key={t}>{t}</option>
            ))}
          </select>
          <select className="select" value={ownerF} onChange={(e) => setOwnerF(e.target.value)}>
            {OWNERS.map((o) => (
              <option key={o}>{o}</option>
            ))}
          </select>
          <select className="select" value={statusF} onChange={(e) => setStatusF(e.target.value)}>
            {["全部", ...EXP_STATUS_OPTIONS].map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
          <select className="select" value={dateF} onChange={(e) => setDateF(e.target.value)}>
            {DATE_FILTERS.map((d) => (
              <option key={d.key} value={d.key}>
                {d.label}
              </option>
            ))}
          </select>
          <input type="date" className="input" style={{ width: 138 }} value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} />
          <span style={{ color: "var(--color-text-tertiary)" }}>至</span>
          <input type="date" className="input" style={{ width: 138 }} value={dateTo} onChange={(e) => setDateTo(e.target.value)} />
          <button
            className="btn"
            onClick={() => {
              setQ("");
              setProductF("全部");
              setProjectF("全部");
              setTypeF("全部");
              setOwnerF("全部");
              setStatusF("全部");
              setDateF("all");
              setDateFrom("");
              setDateTo("");
            }}
          >
            重置
          </button>
          <span className="toolbar__spacer" />
          <span className="toolbar__meta">
            共 {filtered.length} 条{selected.length > 0 && ` · 已选 ${selected.length}`}
          </span>
          <button
            className="btn"
            disabled={selected.length === 0}
            onClick={() => toast.info(`批量导出 ${selected.length} 条试验记录：演示操作`)}
          >
            批量导出
          </button>
        </div>
      </div>

      <div className="card" style={{ padding: 0 }}>
        <Table<Experiment>
          columns={columns}
          data={filtered}
          rowKey={(r) => r.id}
          selectable
          selectedKeys={selected}
          onSelectionChange={setSelected}
          onRowClick={openDetail}
          pageSize={10}
          resizable
          emptyTitle="没有匹配的试验记录"
          emptyDesc="调整筛选条件，或点击右上角「新建试验」创建记录"
        />
      </div>

      <NotWired text="试验数据的真实计算、单位换算与判定规则需后端服务提供，当前仅显示记录结构。" />
    </div>
  );
}

/* ============================================================================
 * 试验详情：文档式布局 + 左侧快速切换
 * ========================================================================== */
function ExperimentDetail({
  exp,
  siblings,
  onSwitch,
  onBack,
}: {
  exp: Experiment;
  siblings: Experiment[];
  onSwitch: (e: Experiment) => void;
  onBack: () => void;
}) {
  const detail = expDetail(exp);
  const [tab, setTab] = useState("doc");
  const [showVersions, setShowVersions] = useState(false);

  return (
    <div className="page">
      <Crumbs
        items={[
          { label: "材料研发" },
          { label: "试验记录", onClick: onBack },
          { label: productName(exp.productId) },
          { label: exp.name },
        ]}
      />
      <div className="ws__head">
        <div style={{ minWidth: 0 }}>
          <div className="ws__title">
            {exp.name}
            <Tag tone={EXP_STATUS_TONE[exp.status]}>{exp.status}</Tag>
            <span className="mini-tag">{exp.type}</span>
            <span className="mini-tag">{exp.id}</span>
          </div>
          <div className="ws__desc">
            {productName(exp.productId)} · {projectName(exp.projectId)} · 模板 {exp.templateId} · 版本{" "}
            {exp.version}
          </div>
        </div>
        <div className="ws__ops">
          <button className="btn" onClick={onBack}>
            返回列表
          </button>
          <button className="btn" onClick={() => setShowVersions(true)}>
            <HistoryIcon size={14} /> 版本历史
          </button>
          <button className="btn" onClick={() => toast.info("导出 PDF：接口预留")}>
            <DownloadIcon size={14} /> 导出记录
          </button>
          <button className="btn btn--primary" onClick={() => toast.info("编辑此记录：演示环境未持久化")}>
            编辑记录
          </button>
        </div>
      </div>

      <div style={{ display: "flex", gap: "var(--spacing-md)" }}>
        {/* 左侧：同批试验快速切换 */}
        <aside className="exp-nav">
          <div className="mat-section__title">
            <span>快速切换</span>
            <small>{siblings.length}</small>
          </div>
          {siblings.map((e) => (
            <button
              key={e.id}
              className={`exp-nav__item${e.id === exp.id ? " exp-nav__item--active" : ""}`}
              onClick={() => onSwitch(e)}
            >
              <span className="exp-nav__name">{e.name}</span>
              <span className="exp-nav__meta">
                {e.id} · {e.status}
              </span>
            </button>
          ))}
        </aside>

        {/* 右侧：文档主体 */}
        <div style={{ flex: 1, minWidth: 0 }}>
          <Tabs
            items={[
              { key: "doc", label: "试验文档" },
              { key: "attach", label: `附件（${detail.attachments.length}）` },
              { key: "link", label: "关联信息" },
            ]}
            activeKey={tab}
            onChange={setTab}
          />
          <div className="card" style={{ marginTop: "var(--spacing-md)" }}>
            {tab === "doc" && (
              <>
                {detail.summary && (
                  <div className="rolebar" style={{ marginBottom: 12 }}>
                    <strong>结论摘要：</strong>
                    <span>{detail.summary}</span>
                  </div>
                )}

                <div className="mat-section">
                  <div className="mat-section__title">试验目的</div>
                  <div style={{ fontSize: "var(--font-size-md)", lineHeight: 1.7 }}>{detail.purpose}</div>
                </div>

                <div className="mat-section">
                  <div className="mat-section__title">
                    <span>材料与配方</span>
                    <small>{detail.formula.length} 条记录</small>
                  </div>
                  <div className="edit-table-wrap">
                    <table className="edit-table">
                      <thead>
                        <tr>
                          <th style={{ width: 160 }}>原材料</th>
                          <th style={{ width: 120 }}>规格牌号</th>
                          <th style={{ width: 100 }}>配合比例</th>
                          <th style={{ width: 90 }}>计量单位</th>
                          <th>备注</th>
                        </tr>
                      </thead>
                      <tbody>
                        {detail.formula.map((r) => (
                          <tr key={r.key}>
                            <td>{r.material}</td>
                            <td>{r.spec}</td>
                            <td>{r.ratio}</td>
                            <td>{r.unit}</td>
                            <td style={{ color: "var(--color-text-secondary)" }}>{r.note || "—"}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>

                <div className="mat-section">
                  <div className="mat-section__title">
                    <span>试验条件</span>
                    <small>含自定义扩展字段</small>
                  </div>
                  <div className="mat-fields">
                    {detail.conditions.map((c) => (
                      <div key={c.key} className="mat-fields__item">
                        <span className="mat-fields__label">
                          {c.label}
                          {c.custom && <span className="mini-tag" style={{ marginLeft: 4 }}>自定义</span>}
                        </span>
                        <span className="mat-fields__value">
                          {c.value || "—"} {c.unit}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="mat-section">
                  <div className="mat-section__title">
                    <span>试验结果</span>
                    <small>判定规则由各项目自定义</small>
                  </div>
                  <div className="edit-table-wrap">
                    <table className="edit-table">
                      <thead>
                        <tr>
                          <th style={{ width: 180 }}>指标项</th>
                          <th style={{ width: 80 }}>单位</th>
                          <th style={{ width: 120 }}>目标值</th>
                          <th style={{ width: 140 }}>实测值</th>
                          <th style={{ width: 80 }}>判定</th>
                        </tr>
                      </thead>
                      <tbody>
                        {detail.results.map((r) => (
                          <tr key={r.key}>
                            <td>{r.metric}</td>
                            <td>{r.unit}</td>
                            <td>{r.target}</td>
                            <td>{r.actual}</td>
                            <td>
                              <JudgeCell judge={r.judge} />
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  <div className="chart-box" style={{ marginTop: 12 }}>
                    <span>
                      结果对比图表区（按产品 / 项目 / 指标维度）
                    </span>
                    <span style={{ fontSize: "var(--font-size-xs)" }}>
                      图表组件待接入 · 不伪造真实数据曲线
                    </span>
                  </div>
                </div>

                <div className="mat-section">
                  <div className="mat-section__title">试验结论</div>
                  <div style={{ fontSize: "var(--font-size-md)", lineHeight: 1.7 }}>
                    {detail.conclusion || "暂无结论（等待录入）"}
                  </div>
                </div>

                {detail.issues && (
                  <div className="mat-section">
                    <div className="mat-section__title">问题记录</div>
                    <div style={{ fontSize: "var(--font-size-sm)", color: "var(--color-text-secondary)", lineHeight: 1.7 }}>
                      {detail.issues}
                    </div>
                  </div>
                )}

                {detail.suggestion && (
                  <div className="mat-section">
                    <div className="mat-section__title">后续建议</div>
                    <div style={{ fontSize: "var(--font-size-sm)", color: "var(--color-text-secondary)", lineHeight: 1.7 }}>
                      {detail.suggestion}
                    </div>
                  </div>
                )}
              </>
            )}

            {tab === "attach" && (
              <>
                {detail.attachments.length === 0 ? (
                  <EmptyMini text="暂无附件" desc="可在编辑模式下关联 PDF / Word / Excel / 图片等资料" />
                ) : (
                  detail.attachments.map((a) => (
                    <div key={a.id} className="att-row">
                      <FileTypeBadge type={a.type} size={24} />
                      <span className="att-row__name">{a.name}</span>
                      <span className="att-row__meta">
                        {a.size} · {a.owner} · {a.addedAt}
                      </span>
                      <button className="btn btn--sm" onClick={() => toast.info("预览：预览服务待接入")}>
                        <EyeIcon size={13} /> 预览
                      </button>
                      <button className="btn btn--sm" onClick={() => toast.info("下载：文件存储服务待接入")}>
                        <DownloadIcon size={13} /> 下载
                      </button>
                    </div>
                  ))
                )}
                <NotWired text="附件的真实上传、预览与下载依赖文件存储服务。" />
              </>
            )}

            {tab === "link" && (
              <>
                <div className="rel-bar">
                  <span>关联对象：</span>
                  <span className="rel-bar__link">{productName(exp.productId)}</span>
                  <span className="rel-bar__link">{projectName(exp.projectId)}</span>
                  <span className="rel-bar__link">{detail.attachments.length} 个附件</span>
                </div>
                <div className="mat-fields" style={{ marginTop: 12 }}>
                  {[
                    ["试验编号", exp.id],
                    ["试验类型", exp.type],
                    ["采用模板", EXP_TEMPLATES.find((t) => t.id === exp.templateId)?.name ?? exp.templateId],
                    ["试验日期", exp.date],
                    ["试验负责人", exp.owner],
                    ["参与人员", exp.members.join("、")],
                    ["当前版本", exp.version],
                    ["最近修改", exp.updatedAt],
                  ].map(([k, v]) => (
                    <div key={k} className="mat-fields__item">
                      <span className="mat-fields__label">{k}</span>
                      <span className="mat-fields__value">{v}</span>
                    </div>
                  ))}
                </div>
              </>
            )}
          </div>
        </div>
      </div>

      <Drawer
        open={showVersions}
        title="试验记录版本历史"
        width={520}
        onClose={() => setShowVersions(false)}
        footer={
          <>
            <button className="btn" onClick={() => setShowVersions(false)}>
              关闭
            </button>
            <button className="btn btn--primary" onClick={() => toast.info("上传新版本：版本服务待接入")}>
              上传新版本
            </button>
          </>
        }
      >
        <div className="timeline">
          {detail.versions.map((v) => (
            <div key={v.version} className="timeline__item timeline__item--ok">
              <div className="timeline__time">
                {v.date} · {v.owner}
              </div>
              <div className="timeline__text">
                {v.version} — {v.note}
              </div>
              <div style={{ display: "flex", gap: 6, marginTop: 4 }}>
                <button className="btn btn--sm" onClick={() => toast.info(`查看 ${v.version}：版本服务待接入`)}>
                  查看此版本
                </button>
                <button className="btn btn--sm" onClick={() => toast.info("版本对比：待接入")}>
                  与当前版本对比
                </button>
              </div>
            </div>
          ))}
        </div>
        <NotWired text="版本号、差异对比与回滚均为 UI 占位，未实现真实版本管理算法。" />
      </Drawer>
    </div>
  );
}

function JudgeCell({ judge }: { judge: ResultRow["judge"] }) {
  const cls = judge === "达标" ? "judge-cell--ok" : judge === "未达标" ? "judge-cell--no" : "judge-cell--na";
  return <span className={`judge-cell ${cls}`}>{judge}</span>;
}

/* ============================================================================
 * 新建试验：六分区结构化编辑器 + 通用模板
 * ========================================================================== */
interface UploadingItem {
  key: string;
  name: string;
  progress: number;
}

function ExperimentEditor({ onCancel, onSave }: { onCancel: () => void; onSave: () => void }) {
  const navigate = useNavigate();
  const [collapsed, setCollapsed] = useState<Record<string, boolean>>({});
  const [templateId, setTemplateId] = useState(EXP_TEMPLATES[0].id);
  const template = EXP_TEMPLATES.find((t) => t.id === templateId) ?? EXP_TEMPLATES[0];

  const [form, setForm] = useState({
    name: "",
    id: `EXP-2026-${String(EXPERIMENTS.length + 143)}`,
    productId: PRODUCTS[0].id,
    projectId: "",
    date: "2026-10-16",
    owner: RD_OWNERS[0],
    purpose: "",
    type: EXP_TYPES[0] as ExpType,
    status: "草稿" as ExpStatus,
  });

  const [rows, setRows] = useState<FormulaRow[]>([
    { key: "r1", material: "", spec: "", ratio: "", unit: "kg/m³", note: "" },
    { key: "r2", material: "", spec: "", ratio: "", unit: "kg/m³", note: "" },
  ]);
  const [conds, setConds] = useState<ConditionField[]>([
    { key: "c1", label: "试验温度", value: "", unit: "℃" },
    { key: "c2", label: "相对湿度", value: "", unit: "%" },
    { key: "c3", label: "搅拌时间", value: "", unit: "s" },
  ]);
  const [results, setResults] = useState<ResultRow[]>([
    { key: "s1", metric: "", unit: "", target: "", actual: "", judge: "待判定" },
  ]);
  const [atts, setAtts] = useState<{ key: string; name: string; type: "pdf"; size: string }[]>([]);
  const [uploading, setUploading] = useState<UploadingItem[]>([]);
  const [dragOver, setDragOver] = useState(false);
  const [conclusion, setConclusion] = useState({ conclusion: "", issues: "", suggestion: "" });
  const [errors, setErrors] = useState<string[]>([]);

  const toggleBlock = (key: string) => setCollapsed((s) => ({ ...s, [key]: !s[key] }));

  const addRow = <T,>(setter: Dispatch<SetStateAction<T[]>>, make: () => T) =>
    setter((prev) => [...prev, make()]);
  const updateRow = <T extends { key: string }>(
    setter: Dispatch<SetStateAction<T[]>>,
    key: string,
    patch: Partial<T>
  ) => setter((prev) => prev.map((r) => (r.key === key ? { ...r, ...patch } : r)));
  const removeRow = <T extends { key: string }>(
    setter: Dispatch<SetStateAction<T[]>>,
    key: string
  ) => setter((prev) => prev.filter((r) => r.key !== key));

  /** 模拟文件上传进度：仅演示 UI 状态，不产生任何真实文件 */
  const simulateUpload = (fileName: string) => {
    const key = `up-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;
    setUploading((prev) => [...prev, { key, name: fileName, progress: 0 }]);
    let p = 0;
    const timer = setInterval(() => {
      p += 12 + Math.random() * 18;
      if (p >= 100) {
        clearInterval(timer);
        setUploading((prev) => prev.filter((u) => u.key !== key));
        setAtts((prev) => [...prev, { key, name: fileName, type: "pdf", size: "—" }]);
        toast.success(`${fileName} 上传完成（演示环境，未写入文件存储）`);
      } else {
        setUploading((prev) => prev.map((u) => (u.key === key ? { ...u, progress: Math.round(p) } : u)));
      }
    }, 220);
  };

  const validate = () => {
    const errs: string[] = [];
    if (!form.name.trim()) errs.push("请填写试验名称");
    if (!form.projectId) errs.push("请选择关联研发项目");
    if (!form.purpose.trim()) errs.push("请填写试验目的");
    setErrors(errs);
    return errs.length === 0;
  };

  const save = (submit: boolean) => {
    if (!validate()) {
      toast.error("请先补全必填项");
      return;
    }
    const verb = submit ? "提交复核" : "保存草稿";
    toast.success(`试验记录已${verb}（演示环境，未写入数据库）`);
    onSave();
  };

  const Block = ({
    k,
    title,
    desc,
    children,
    ops,
  }: {
    k: string;
    title: string;
    desc: string;
    children: ReactNode;
    ops?: ReactNode;
  }) => {
    const isCollapsed = collapsed[k];
    return (
      <section className="exp-block">
        <div className="exp-block__head">
          <span className="exp-block__index">{title.charAt(0)}</span>
          <span>{title}</span>
          <span className="exp-block__desc">{desc}</span>
          <span className="exp-block__ops">
            {ops}
            <button className="btn btn--icon" onClick={() => toggleBlock(k)} aria-label="折叠分区">
              <span className={isCollapsed ? "tree-item__caret tree-item__caret--collapsed" : "tree-item__caret"}>
                <ChevronDownIcon size={14} />
              </span>
            </button>
          </span>
        </div>
        {!isCollapsed && <div className="exp-block__body">{children}</div>}
      </section>
    );
  };

  const show = (label: string) => template.sections.includes(label);

  return (
    <div className="page">
      <Crumbs
        items={[
          { label: "材料研发", onClick: () => navigate("/material/overview") },
          { label: "试验记录", onClick: onCancel },
          { label: "新建试验" },
        ]}
      />
      <div className="page__header">
        <div>
          <div className="page__title">新建试验记录</div>
          <div className="page__subtitle">
            采用通用模板的结构化记录 · 字段可按产品与项目需要增删，不绑定单一材料
          </div>
        </div>
        <div className="toolbar">
          <button className="btn" onClick={onCancel}>
            取消
          </button>
          <button className="btn" onClick={() => save(false)}>
            保存草稿
          </button>
          <button className="btn btn--primary" onClick={() => save(true)}>
            提交复核
          </button>
        </div>
      </div>

      {errors.length > 0 && (
        <div className="card" style={{ borderColor: "var(--color-danger)" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 6, color: "var(--color-danger)", fontSize: "var(--font-size-md)" }}>
            <AlertIcon size={14} /> 以下信息需要补全后再提交
          </div>
          <ul style={{ margin: "6px 0 0 18px", fontSize: "var(--font-size-sm)", color: "var(--color-text-secondary)" }}>
            {errors.map((e) => (
              <li key={e}>{e}</li>
            ))}
          </ul>
        </div>
      )}

      {/* 模板选择 */}
      <div className="card">
        <div className="mat-section__title">
          <span>试验模板</span>
          <small>不同产品可选用不同模板，模板可在「模板设置」中扩展</small>
        </div>
        <select className="select" value={templateId} onChange={(e) => setTemplateId(e.target.value)} style={{ minWidth: 240 }}>
          {EXP_TEMPLATES.map((t) => (
            <option key={t.id} value={t.id}>
              {t.name}（{t.scope}）
            </option>
          ))}
        </select>
        <div className="mat-note">
          {template.desc} · 当前模板包含分区：{template.sections.join(" / ")}
        </div>
      </div>

      <div className="exp-editor">
        {/* A. 基本信息 */}
        <Block k="basic" title="A 基本信息" desc="试验归属与责任人">
          <div className="mat-fields">
            <label className="mat-fields__item">
              <span className="mat-fields__label">
                试验名称 <b style={{ color: "var(--color-danger)" }}>*</b>
              </span>
              <input
                className="input"
                value={form.name}
                placeholder="例如：C2 掺量窗口 C30 适配"
                onChange={(e) => setForm({ ...form, name: e.target.value })}
              />
            </label>
            <label className="mat-fields__item">
              <span className="mat-fields__label">试验编号</span>
              <input className="input" value={form.id} readOnly style={{ color: "var(--color-text-tertiary)" }} />
            </label>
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
              <span className="mat-fields__label">
                关联研发项目 <b style={{ color: "var(--color-danger)" }}>*</b>
              </span>
              <select className="select" value={form.projectId} onChange={(e) => setForm({ ...form, projectId: e.target.value })}>
                <option value="">请选择研发项目</option>
                {PROJECTS.filter((p) => p.productId === form.productId).map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="mat-fields__item">
              <span className="mat-fields__label">试验类型</span>
              <select className="select" value={form.type} onChange={(e) => setForm({ ...form, type: e.target.value as ExpType })}>
                {EXP_TYPES.map((t) => (
                  <option key={t}>{t}</option>
                ))}
              </select>
            </label>
            <label className="mat-fields__item">
              <span className="mat-fields__label">试验日期</span>
              <input type="date" className="input" value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} />
            </label>
            <label className="mat-fields__item">
              <span className="mat-fields__label">试验人员</span>
              <select className="select" value={form.owner} onChange={(e) => setForm({ ...form, owner: e.target.value })}>
                {RD_OWNERS.map((o) => (
                  <option key={o}>{o}</option>
                ))}
              </select>
            </label>
            <label className="mat-fields__item">
              <span className="mat-fields__label">记录状态</span>
              <select className="select" value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value as ExpStatus })}>
                {EXP_STATUS_OPTIONS.map((s) => (
                  <option key={s}>{s}</option>
                ))}
              </select>
            </label>
            <label className="mat-fields__item mat-fields__item--full">
              <span className="mat-fields__label">
                试验目的 <b style={{ color: "var(--color-danger)" }}>*</b>
              </span>
              <textarea
                className="input"
                style={{ height: 64, padding: "8px 10px", resize: "vertical" }}
                value={form.purpose}
                placeholder="说明本次试验要验证的问题或要达到的目标"
                onChange={(e) => setForm({ ...form, purpose: e.target.value })}
              />
            </label>
          </div>
        </Block>

        {/* B. 材料与配方 */}
        {show("材料与配方") && (
          <Block
            k="formula"
            title="B 材料与配方"
            desc="通用字段：原材料 / 规格 / 配合比例 / 单位 / 备注"
            ops={
              <button
                className="btn btn--sm"
                onClick={() =>
                  addRow<FormulaRow>(setRows, () => ({
                    key: `r${Date.now()}`,
                    material: "",
                    spec: "",
                    ratio: "",
                    unit: "kg/m³",
                    note: "",
                  }))
                }
              >
                <PlusIcon size={13} /> 添加原材料
              </button>
            }
          >
            <div className="edit-table-wrap">
              <table className="edit-table">
                <thead>
                  <tr>
                    <th style={{ width: 170 }}>原材料</th>
                    <th style={{ width: 130 }}>规格牌号</th>
                    <th style={{ width: 110 }}>配合比例</th>
                    <th style={{ width: 100 }}>计量单位</th>
                    <th>备注</th>
                    <th style={{ width: 44 }} />
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r) => (
                    <tr key={r.key}>
                      <td>
                        <input className="input" value={r.material} placeholder="原材料名称" onChange={(e) => updateRow(setRows, r.key, { material: e.target.value })} />
                      </td>
                      <td>
                        <input className="input" value={r.spec} placeholder="规格" onChange={(e) => updateRow(setRows, r.key, { spec: e.target.value })} />
                      </td>
                      <td>
                        <input className="input" value={r.ratio} placeholder="比例" onChange={(e) => updateRow(setRows, r.key, { ratio: e.target.value })} />
                      </td>
                      <td>
                        <input className="input" value={r.unit} onChange={(e) => updateRow(setRows, r.key, { unit: e.target.value })} />
                      </td>
                      <td>
                        <input className="input" value={r.note} placeholder="批次 / 折算说明" onChange={(e) => updateRow(setRows, r.key, { note: e.target.value })} />
                      </td>
                      <td style={{ textAlign: "center" }}>
                        <button className="btn btn--icon" onClick={() => removeRow(setRows, r.key)} aria-label="删除行">
                          <CloseIcon size={13} />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="mat-note">
              配方字段为通用设计，可按产品需要增删行；单位支持自定义输入，不做材料专用限制。
            </div>
          </Block>
        )}

        {/* C. 试验条件 */}
        {show("试验条件") && (
          <Block
            k="cond"
            title="C 试验条件"
            desc="结构化字段，支持追加自定义技术参数"
            ops={
              <button
                className="btn btn--sm"
                onClick={() =>
                  addRow<ConditionField>(setConds, () => ({
                    key: `c${Date.now()}`,
                    label: "自定义参数",
                    value: "",
                    unit: "",
                    custom: true,
                  }))
                }
              >
                <PlusIcon size={13} /> 添加自定义字段
              </button>
            }
          >
            <div className="edit-table-wrap">
              <table className="edit-table">
                <thead>
                  <tr>
                    <th style={{ width: 170 }}>条件项</th>
                    <th style={{ width: 180 }}>参数值</th>
                    <th style={{ width: 100 }}>单位</th>
                    <th>说明</th>
                    <th style={{ width: 44 }} />
                  </tr>
                </thead>
                <tbody>
                  {conds.map((c) => (
                    <tr key={c.key}>
                      <td>
                        <input className="input" value={c.label} onChange={(e) => updateRow(setConds, c.key, { label: e.target.value })} />
                      </td>
                      <td>
                        <input className="input" value={c.value} placeholder="参数值" onChange={(e) => updateRow(setConds, c.key, { value: e.target.value })} />
                      </td>
                      <td>
                        <input className="input" value={c.unit} onChange={(e) => updateRow(setConds, c.key, { unit: e.target.value })} />
                      </td>
                      <td>
                        <span style={{ fontSize: "var(--font-size-xs)", color: "var(--color-text-tertiary)" }}>
                          {c.custom ? "自定义扩展字段" : "模板内置字段"}
                        </span>
                      </td>
                      <td style={{ textAlign: "center" }}>
                        <button className="btn btn--icon" onClick={() => removeRow(setConds, c.key)} aria-label="删除行">
                          <CloseIcon size={13} />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Block>
        )}

        {/* D. 试验结果 */}
        {show("试验结果") && (
          <Block
            k="result"
            title="D 试验结果"
            desc="数值 + 单位 + 目标值 + 判定"
            ops={
              <button
                className="btn btn--sm"
                onClick={() =>
                  addRow<ResultRow>(setResults, () => ({
                    key: `s${Date.now()}`,
                    metric: "",
                    unit: "",
                    target: "",
                    actual: "",
                    judge: "待判定",
                  }))
                }
              >
                <PlusIcon size={13} /> 添加指标
              </button>
            }
          >
            <div className="edit-table-wrap">
              <table className="edit-table">
                <thead>
                  <tr>
                    <th style={{ width: 190 }}>指标项</th>
                    <th style={{ width: 90 }}>单位</th>
                    <th style={{ width: 130 }}>目标值</th>
                    <th style={{ width: 150 }}>实测值</th>
                    <th style={{ width: 110 }}>判定</th>
                    <th style={{ width: 44 }} />
                  </tr>
                </thead>
                <tbody>
                  {results.map((r) => (
                    <tr key={r.key}>
                      <td>
                        <input className="input" value={r.metric} placeholder="例如：28d 抗压强度" onChange={(e) => updateRow(setResults, r.key, { metric: e.target.value })} />
                      </td>
                      <td>
                        <input className="input" value={r.unit} placeholder="MPa" onChange={(e) => updateRow(setResults, r.key, { unit: e.target.value })} />
                      </td>
                      <td>
                        <input className="input" value={r.target} placeholder="≥ 42.5" onChange={(e) => updateRow(setResults, r.key, { target: e.target.value })} />
                      </td>
                      <td>
                        <input className="input" value={r.actual} placeholder="实测数值" onChange={(e) => updateRow(setResults, r.key, { actual: e.target.value })} />
                      </td>
                      <td>
                        <select
                          className="select"
                          value={r.judge}
                          onChange={(e) => updateRow(setResults, r.key, { judge: e.target.value as ResultRow["judge"] })}
                        >
                          <option>待判定</option>
                          <option>达标</option>
                          <option>未达标</option>
                        </select>
                      </td>
                      <td style={{ textAlign: "center" }}>
                        <button className="btn btn--icon" onClick={() => removeRow(setResults, r.key)} aria-label="删除行">
                          <CloseIcon size={13} />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="chart-box" style={{ marginTop: 10 }}>
              <span>数据对比 / 图表展示区</span>
              <span style={{ fontSize: "var(--font-size-xs)" }}>
                需接入图表组件与真实试验数据，当前为占位
              </span>
            </div>
          </Block>
        )}

        {/* E. 试验附件 */}
        {show("试验附件") && (
          <Block k="attach" title="E 试验附件" desc="支持 PDF / Word / Excel / 图片等">
            <div
              className={`dropzone${dragOver ? " dropzone--over" : ""}`}
              onDragOver={(e) => {
                e.preventDefault();
                setDragOver(true);
              }}
              onDragLeave={() => setDragOver(false)}
              onDrop={(e) => {
                e.preventDefault();
                setDragOver(false);
                const names = Array.from(e.dataTransfer.files).map((f) => f.name);
                (names.length ? names : ["拖拽放入的文件.pdf"]).forEach(simulateUpload);
              }}
              onClick={() => simulateUpload(`试验原始记录-${atts.length + 1}.pdf`)}
            >
              <UploadIcon size={20} className="dropzone__icon" />
              <span>将文件拖拽到此处，或点击选择文件上传</span>
              <span style={{ fontSize: "var(--font-size-xs)" }}>演示环境不会真实落盘，仅展示上传进度状态</span>
            </div>

            {uploading.map((u) => (
              <div key={u.key} className="up-item">
                <span style={{ minWidth: 0, flex: "0 0 46%" }} className="att-row__name">
                  {u.name}
                </span>
                <span className="up-item__bar">
                  <span className="up-item__fill" style={{ width: `${u.progress}%` }} />
                </span>
                <span style={{ color: "var(--color-text-tertiary)", fontSize: "var(--font-size-xs)" }}>{u.progress}%</span>
              </div>
            ))}

            <div style={{ marginTop: 10 }}>
              {atts.length === 0 && uploading.length === 0 ? (
                <div className="mat-note">尚未关联附件。</div>
              ) : (
                atts.map((a) => (
                  <div key={a.key} className="att-row">
                    <FileTypeBadge type={a.type} size={24} />
                    <span className="att-row__name">{a.name}</span>
                    <span className="att-row__meta">刚刚上传</span>
                    <button className="btn btn--icon" onClick={() => setAtts((prev) => prev.filter((x) => x.key !== a.key))} aria-label="移除附件">
                      <TrashIcon size={13} />
                    </button>
                  </div>
                ))
              )}
            </div>
          </Block>
        )}

        {/* F. 试验结论 */}
        {show("试验结论") && (
          <Block k="conclusion" title="F 试验结论" desc="结论 / 问题 / 后续建议">
            <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              <label className="mat-fields__item">
                <span className="mat-fields__label">试验结论</span>
                <textarea
                  className="input"
                  style={{ height: 84, padding: "8px 10px", resize: "vertical" }}
                  placeholder="综合结果给出本次试验的结论"
                  value={conclusion.conclusion}
                  onChange={(e) => setConclusion({ ...conclusion, conclusion: e.target.value })}
                />
              </label>
              <label className="mat-fields__item">
                <span className="mat-fields__label">问题记录</span>
                <textarea
                  className="input"
                  style={{ height: 64, padding: "8px 10px", resize: "vertical" }}
                  placeholder="记录过程中出现的异常或待核实项"
                  value={conclusion.issues}
                  onChange={(e) => setConclusion({ ...conclusion, issues: e.target.value })}
                />
              </label>
              <label className="mat-fields__item">
                <span className="mat-fields__label">后续建议</span>
                <textarea
                  className="input"
                  style={{ height: 64, padding: "8px 10px", resize: "vertical" }}
                  placeholder="下一步试验或工艺调整建议"
                  value={conclusion.suggestion}
                  onChange={(e) => setConclusion({ ...conclusion, suggestion: e.target.value })}
                />
              </label>
            </div>
          </Block>
        )}
      </div>

      <div className="toolbar" style={{ justifyContent: "flex-end" }}>
        <button className="btn" onClick={onCancel}>
          取消
        </button>
        <button className="btn" onClick={() => save(false)}>
          保存草稿
        </button>
        <button className="btn btn--primary" onClick={() => save(true)}>
          <SearchIcon size={14} /> 提交复核
        </button>
      </div>
      <NotWired text="保存草稿、提交复核、模板生效与版本生成均需后端支持。" />
    </div>
  );
}
