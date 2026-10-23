import { useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { Table, type Column } from "../../components/ui/Table";
import { Tabs } from "../../components/ui/Tabs";
import { Tag } from "../../components/ui/Tag";
import { Modal } from "../../components/ui/Modal";
import { toast } from "../../components/ui/Toast";
import {
  AlertIcon,
  ClockIcon,
  EditIcon,
  FlaskIcon,
  GridIcon,
  ListIcon,
  LockIcon,
  PlusIcon,
  SearchIcon,
  TargetIcon,
  TrashIcon,
  UploadIcon,
} from "../../components/ui/icons";
import { Crumbs, EmptyMini, FileTypeBadge, NotWired } from "../../pages/material/parts";
import {
  EXPERIMENTS,
  EXP_STATUS_TONE,
  FILES,
  PRODUCTS,
  PRODUCT_CATEGORIES,
  PRODUCT_STATUS_OPTIONS,
  PRODUCT_STATUS_TONE,
  PROJECTS,
  PROJECT_STAGES,
  PROJECT_STATUS_OPTIONS,
  PROJECT_STATUS_TONE,
  RD_OWNERS,
  RESULTS,
  REVIEW_STATUS_TONE,
  TASKS,
  TASK_STATUS_TONE,
  TODAY,
  resultsOfProduct,
  projectsOf,
  projectCountOf,
  productName,
  projectName,
  type Product,
  type Project,
  type ProjectStage,
} from "../../mock/material";

const OWNERS = ["全部", ...RD_OWNERS];

/* ============================================================================
 * 产品与项目：两级管理工作区
 * 列表 -> 产品详情（5 标签） -> 项目详情（6 标签），层级通过 URL 参数串联，
 * 便于从任意页面深链跳转。
 * ========================================================================== */

export default function MatProductsPage() {
  const navigate = useNavigate();
  const [sp, setSp] = useSearchParams();

  const listTab = sp.get("list") === "projects" ? "projects" : "products";
  const productId = sp.get("product");
  const projectId = sp.get("project");

  /** 项目详情可独立深链：只传 project 时，自动从其 productId 推导所属产品 */
  const projectById = PROJECTS.find((p) => p.id === projectId);
  const product = PRODUCTS.find((p) => p.id === productId) ?? (projectById ? PRODUCTS.find((p) => p.id === projectById.productId) : undefined);
  const project = projectById;

  const goList = (tab: "products" | "projects") =>
    setSp(tab === "products" ? {} : { list: "projects" });
  const goProduct = (id: string) => setSp({ product: id });
  const goProject = (id: string) => setSp({ project: id });

  /** 演示用的角色：真实场景中由后端下发 */
  const [role] = useState<"member" | "pm" | "admin">("pm");
  const canEditProduct = role === "admin";

  return (
    <div className="page">
      {/* 面包屑：材料研发 / 产品与项目 / 产品 / 项目 */}
      <Crumbs
        items={[
          { label: "材料研发", onClick: () => navigate("/material/overview") },
          { label: "产品与项目", onClick: () => goList(listTab) },
          ...(product
            ? [{ label: product.name, onClick: project ? () => goProduct(product.id) : undefined }]
            : []),
          ...(project && product ? [{ label: project.name }] : []),
        ]}
      />

      {project && product ? (
        <ProjectWorkspace
          project={project}
          product={product}
          onOpenProduct={() => goProduct(product.id)}
          onBack={() => goList("projects")}
          onOpenExp={(id) => navigate(`/material/experiments?exp=${id}`)}
          onOpenFile={() => navigate("/material/files")}
          onOpenPlan={() => navigate(`/material/plan?project=${project.id}`)}
          onOpenResult={(id) => navigate(`/material/results?ach=${id}`)}
          role={role}
        />
      ) : product ? (
        <ProductWorkspace
          product={product}
          onBack={() => goList("products")}
          onOpenProject={(id) => goProject(id)}
          onOpenExp={(id) => navigate(`/material/experiments?exp=${id}`)}
          onOpenFile={() => navigate("/material/files")}
          onOpenResult={(id) => navigate(`/material/results?ach=${id}`)}
          canEdit={canEditProduct}
        />
      ) : (
        <>
          <div className="page__header">
            <div>
              <div className="page__title">产品与项目</div>
              <div className="page__subtitle">
                产品是长期管理的材料对象，研发项目是围绕产品开展的具体研发工作 · 演示数据
              </div>
            </div>
          </div>
          <Tabs
            items={[
              { key: "products", label: `产品管理（${PRODUCTS.length}）` },
              { key: "projects", label: `研发项目（${PROJECTS.length}）` },
            ]}
            activeKey={listTab}
            onChange={(k) => goList(k === "projects" ? "projects" : "products")}
          />
          {listTab === "products" ? (
            <ProductList onOpen={goProduct} />
          ) : (
            <ProjectList onOpen={goProject} />
          )}
        </>
      )}
    </div>
  );
}

/* ============================ 产品列表 ============================ */
function ProductList({ onOpen }: { onOpen: (id: string) => void }) {
  const [q, setQ] = useState("");
  const [category, setCategory] = useState("全部");
  const [status, setStatus] = useState("全部");
  const [owner, setOwner] = useState("全部");
  const [mode, setMode] = useState<"table" | "card">("table");

  const filtered = useMemo(
    () =>
      PRODUCTS.filter((p) => {
        const kw = q.trim().toLowerCase();
        return (
          (!kw ||
            p.name.toLowerCase().includes(kw) ||
            p.id.toLowerCase().includes(kw) ||
            p.intro.toLowerCase().includes(kw)) &&
          (category === "全部" || p.category === category) &&
          (status === "全部" || p.status === status) &&
          (owner === "全部" || p.owner === owner)
        );
      }),
    [q, category, status, owner]
  );

  const columns: Column<Product>[] = [
    { key: "id", title: "产品编号", width: 92, sortable: true },
    {
      key: "name",
      title: "产品名称",
      width: 200,
      sortable: true,
      render: (r) => <span className="link">{r.name}</span>,
    },
    { key: "category", title: "产品类别", width: 116 },
    { key: "intro", title: "产品简介", width: 320, render: (r) => <span title={r.intro}>{r.intro}</span> },
    { key: "owner", title: "研发负责人", width: 96 },
    {
      key: "projects",
      title: "关联项目",
      width: 84,
      align: "right",
      render: (r) => <b>{projectCountOf(r.id)}</b>,
    },
    {
      key: "status",
      title: "产品状态",
      width: 92,
      render: (r) => <Tag tone={PRODUCT_STATUS_TONE[r.status]}>{r.status}</Tag>,
    },
    { key: "updatedAt", title: "最近更新", width: 100, sortable: true },
  ];

  return (
    <>
      <div className="card">
        <div className="toolbar">
          <input
            className="input input--search"
            placeholder="搜索产品名称 / 编号 / 简介"
            value={q}
            onChange={(e) => setQ(e.target.value)}
          />
          <select className="select" value={category} onChange={(e) => setCategory(e.target.value)}>
            {["全部", ...PRODUCT_CATEGORIES].map((c) => (
              <option key={c}>{c}</option>
            ))}
          </select>
          <select className="select" value={status} onChange={(e) => setStatus(e.target.value)}>
            {["全部", ...PRODUCT_STATUS_OPTIONS].map((c) => (
              <option key={c}>{c}</option>
            ))}
          </select>
          <select className="select" value={owner} onChange={(e) => setOwner(e.target.value)}>
            {OWNERS.map((c) => (
              <option key={c}>{c}</option>
            ))}
          </select>
          <button
            className="btn"
            onClick={() => {
              setQ("");
              setCategory("全部");
              setStatus("全部");
              setOwner("全部");
            }}
          >
            重置
          </button>
          <span className="toolbar__spacer" />
          <span className="toolbar__meta">共 {filtered.length} 个产品</span>
          <div className="mat-switch">
            <button
              className={`mat-switch__btn${mode === "table" ? " mat-switch__btn--active" : ""}`}
              onClick={() => setMode("table")}
            >
              <ListIcon size={13} /> 列表
            </button>
            <button
              className={`mat-switch__btn${mode === "card" ? " mat-switch__btn--active" : ""}`}
              onClick={() => setMode("card")}
            >
              <GridIcon size={13} /> 卡片
            </button>
          </div>
          <button className="btn btn--primary" onClick={() => toast.info("新建产品：表单待接入后端")}>
            <PlusIcon size={14} /> 新增产品
          </button>
        </div>
      </div>

      {mode === "table" ? (
        <div className="card" style={{ padding: 0 }}>
          <Table<Product>
            columns={columns}
            data={filtered}
            rowKey={(r) => r.id}
            onRowClick={(r) => onOpen(r.id)}
            pageSize={10}
            resizable
            emptyTitle="没有匹配的产品"
            emptyDesc="调整筛选条件，或点击「新增产品」创建新的产品对象"
          />
        </div>
      ) : (
        <div className="prod-grid">
          {filtered.map((p) => (
            <div key={p.id} className="prod-card" onClick={() => onOpen(p.id)}>
              <div className="prod-card__head">
                <div style={{ minWidth: 0 }}>
                  <div className="prod-card__name">{p.name}</div>
                  <div className="prod-card__id">
                    {p.id} · {p.category}
                  </div>
                </div>
                <Tag tone={PRODUCT_STATUS_TONE[p.status]}>{p.status}</Tag>
              </div>
              <div className="prod-card__intro">{p.intro}</div>
              <div className="tag-row">
                {p.tags.map((t) => (
                  <span key={t} className="mini-tag">
                    {t}
                  </span>
                ))}
              </div>
              <div className="prod-card__foot">
                <span>{p.owner}</span>
                <span>关联项目 {projectCountOf(p.id)} 个</span>
                <span>{p.updatedAt}</span>
              </div>
            </div>
          ))}
          {filtered.length === 0 && (
            <div className="card" style={{ gridColumn: "1 / -1" }}>
              <EmptyMini text="没有匹配的产品" desc="请调整筛选条件后重试" />
            </div>
          )}
        </div>
      )}
    </>
  );
}

/* ============================ 研发项目列表 ============================ */
function ProjectList({ onOpen }: { onOpen: (id: string) => void }) {
  const [q, setQ] = useState("");
  const [productF, setProductF] = useState("全部");
  const [owner, setOwner] = useState("全部");
  const [stage, setStage] = useState("全部");
  const [status, setStatus] = useState("全部");
  const [selected, setSelected] = useState<string[]>([]);

  const filtered = useMemo(
    () =>
      PROJECTS.filter((p) => {
        const kw = q.trim().toLowerCase();
        return (
          (!kw || p.name.toLowerCase().includes(kw) || p.id.toLowerCase().includes(kw)) &&
          (productF === "全部" || p.productId === productF) &&
          (owner === "全部" || p.owner === owner) &&
          (stage === "全部" || p.stage === stage) &&
          (status === "全部" || p.status === status)
        );
      }),
    [q, productF, owner, stage, status]
  );

  const columns: Column<Project>[] = [
    { key: "id", title: "项目编号", width: 116, sortable: true },
    { key: "name", title: "项目名称", width: 190, sortable: true, render: (r) => <span className="link">{r.name}</span> },
    { key: "productId", title: "所属产品", width: 180, render: (r) => productName(r.productId) },
    { key: "goal", title: "研发目标", width: 300, render: (r) => <span title={r.goal}>{r.goal}</span> },
    { key: "owner", title: "项目负责人", width: 96 },
    { key: "start", title: "开始日期", width: 96, sortable: true },
    { key: "due", title: "计划完成", width: 96, sortable: true },
    { key: "stage", title: "当前阶段", width: 92 },
    {
      key: "progress",
      title: "完成进度",
      width: 110,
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
      title: "项目状态",
      width: 88,
      render: (r) => <Tag tone={PROJECT_STATUS_TONE[r.status]}>{r.status}</Tag>,
    },
  ];

  return (
    <>
      <div className="card">
        <div className="toolbar">
          <input
            className="input input--search"
            placeholder="搜索项目名称 / 编号"
            value={q}
            onChange={(e) => setQ(e.target.value)}
          />
          <select className="select" value={productF} onChange={(e) => setProductF(e.target.value)}>
            <option value="全部">全部产品</option>
            {PRODUCTS.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
          <select className="select" value={owner} onChange={(e) => setOwner(e.target.value)}>
            {OWNERS.map((c) => (
              <option key={c}>{c}</option>
            ))}
          </select>
          <select className="select" value={stage} onChange={(e) => setStage(e.target.value)}>
            {["全部", ...PROJECT_STAGES].map((c) => (
              <option key={c}>{c}</option>
            ))}
          </select>
          <select className="select" value={status} onChange={(e) => setStatus(e.target.value)}>
            {["全部", ...PROJECT_STATUS_OPTIONS].map((c) => (
              <option key={c}>{c}</option>
            ))}
          </select>
          <span className="toolbar__spacer" />
          <span className="toolbar__meta">
            共 {filtered.length} 项{selected.length > 0 && ` · 已选 ${selected.length}`}
          </span>
          <button
            className="btn"
            disabled={selected.length === 0}
            onClick={() => toast.info(`批量导出（${selected.length} 项）：演示操作`)}
          >
            批量操作
          </button>
          <button className="btn btn--primary" onClick={() => toast.info("新建研发项目：表单待接入后端")}>
            <PlusIcon size={14} /> 新建研发项目
          </button>
        </div>
      </div>

      <div className="card" style={{ padding: 0 }}>
        <Table<Project>
          columns={columns}
          data={filtered}
          rowKey={(r) => r.id}
          selectable
          selectedKeys={selected}
          onSelectionChange={setSelected}
          onRowClick={(r) => onOpen(r.id)}
          pageSize={10}
          resizable
          emptyTitle="没有匹配的研发项目"
          emptyDesc="可按产品、负责人、阶段或状态重新筛选"
        />
      </div>
    </>
  );
}

/* ============================ 产品详情工作区 ============================ */
function ProductWorkspace({
  product,
  onBack,
  onOpenProject,
  onOpenExp,
  onOpenFile,
  onOpenResult,
  canEdit,
}: {
  product: Product;
  onBack: () => void;
  onOpenProject: (id: string) => void;
  onOpenExp: (id: string) => void;
  onOpenFile: () => void;
  onOpenResult: (id: string) => void;
  canEdit: boolean;
}) {
  const [tab, setTab] = useState("basic");
  const projects = projectsOf(product.id);
  const exps = EXPERIMENTS.filter((e) => e.productId === product.id);
  const files = FILES.filter((f) => f.productId === product.id);
  const results = resultsOfProduct(product.id);

  const projColumns: Column<Project>[] = [
    { key: "id", title: "项目编号", width: 116, sortable: true },
    { key: "name", title: "项目名称", width: 200, render: (r) => <span className="link">{r.name}</span> },
    { key: "goal", title: "研发目标", width: 340, render: (r) => <span title={r.goal}>{r.goal}</span> },
    { key: "owner", title: "负责人", width: 90 },
    { key: "due", title: "计划完成", width: 100, sortable: true },
    { key: "stage", title: "当前阶段", width: 92 },
    {
      key: "progress",
      title: "进度",
      width: 120,
      render: (r) => (
        <span style={{ display: "flex", alignItems: "center", gap: 6 }}>
          <span className="progress" style={{ flex: 1 }}>
            <span className="progress__bar" style={{ width: `${r.progress}%` }} />
          </span>
          <span style={{ fontSize: "var(--font-size-xs)" }}>{r.progress}%</span>
        </span>
      ),
    },
    {
      key: "status",
      title: "状态",
      width: 84,
      render: (r) => <Tag tone={PROJECT_STATUS_TONE[r.status]}>{r.status}</Tag>,
    },
  ];

  const expColumns: Column<(typeof exps)[number]>[] = [
    { key: "id", title: "试验编号", width: 116, sortable: true },
    { key: "name", title: "试验名称", width: 210, render: (r) => <span className="link">{r.name}</span> },
    { key: "projectId", title: "关联项目", width: 180, render: (r) => projectName(r.projectId) },
    { key: "type", title: "试验类型", width: 96 },
    { key: "date", title: "试验日期", width: 96, sortable: true },
    { key: "owner", title: "负责人", width: 84 },
    { key: "version", title: "版本", width: 62 },
    {
      key: "status",
      title: "状态",
      width: 84,
      render: (r) => <Tag tone={EXP_STATUS_TONE[r.status]}>{r.status}</Tag>,
    },
  ];

  return (
    <div className="ws">
      <div className="ws__head">
        <div style={{ minWidth: 0 }}>
          <div className="ws__title">
            {product.name}
            <Tag tone={PRODUCT_STATUS_TONE[product.status]}>{product.status}</Tag>
            <span className="mini-tag">{product.category}</span>
          </div>
          <div className="ws__desc">{product.intro}</div>
        </div>
        <div className="ws__ops">
          <button className="btn" onClick={onBack}>
            返回列表
          </button>
          {canEdit ? (
            <button className="btn" onClick={() => toast.info("编辑产品信息：演示操作")}>
              <EditIcon size={14} /> 编辑产品
            </button>
          ) : (
            <button
              className="btn"
              disabled
              title="产品主数据仅管理员可修改（演示权限状态）"
              onClick={() => toast.warning("权限不足：产品主数据需管理员操作")}
            >
              <LockIcon size={14} /> 编辑产品
            </button>
          )}
          <button className="btn btn--primary" onClick={() => toast.info("围绕该产品新建研发项目：表单待接入")}>
            <PlusIcon size={14} /> 新建研发项目
          </button>
        </div>
      </div>

      <div className="ws__panels">
        <div className="panel-card">
          <div className="panel-card__title">关联研发项目</div>
          <div className="panel-card__value">{projects.length}</div>
        </div>
        <div className="panel-card">
          <div className="panel-card__title">累计试验记录</div>
          <div className="panel-card__value">{exps.length}</div>
        </div>
        <div className="panel-card">
          <div className="panel-card__title">技术文件</div>
          <div className="panel-card__value">{files.length}</div>
        </div>
        <div className="panel-card">
          <div className="panel-card__title">研发成果</div>
          <div className="panel-card__value">{results.length}</div>
        </div>
      </div>

      <Tabs
        items={[
          { key: "basic", label: "产品概况" },
          { key: "projects", label: `研发项目（${projects.length}）` },
          { key: "exps", label: `试验记录（${exps.length}）` },
          { key: "files", label: `技术文件（${files.length}）` },
          { key: "results", label: `研发成果（${results.length}）` },
        ]}
        activeKey={tab}
        onChange={setTab}
      />

      <div className="card" style={{ padding: 0, border: "none", boxShadow: "none" }}>
        {tab === "basic" && (
          <div className="card">
            <div className="mat-fields">
              {[
                ["产品编号", product.id],
                ["产品名称", product.name],
                ["产品类别", product.category],
                ["产品状态", product.status],
                ["研发负责人", product.owner],
                ["立项日期", product.startedAt],
                ["最近更新", product.updatedAt],
                ["技术特征", product.tags.join(" / ")],
              ].map(([k, v]) => (
                <div key={k} className="mat-fields__item">
                  <span className="mat-fields__label">{k}</span>
                  <span className="mat-fields__value">{v || "—"}</span>
                </div>
              ))}
              <div className="mat-fields__item mat-fields__item--full">
                <span className="mat-fields__label">产品简介</span>
                <span className="mat-fields__value">{product.intro}</span>
              </div>
            </div>

            <div className="mat-section" style={{ marginTop: 16 }}>
              <div className="mat-section__title">当前研发阶段分布</div>
              <StageDistribution projects={projects} />
            </div>

            <div className="mat-section">
              <div className="mat-section__title">进行中的研发项目</div>
              {projects.filter((p) => p.status === "进行中").length === 0 ? (
                <EmptyMini text="暂无进行中的项目" />
              ) : (
                projects
                  .filter((p) => p.status === "进行中")
                  .map((p) => (
                    <div key={p.id} className="mat-item" onClick={() => onOpenProject(p.id)} style={{ cursor: "pointer" }}>
                      <div className="mat-item__head">
                        <span className="mat-item__name">{p.name}</span>
                        <Tag tone={PROJECT_STATUS_TONE[p.status]}>{p.stage}</Tag>
                      </div>
                      <span className="mat-item__line">
                        {p.goal}
                      </span>
                      <span className="mat-item__line">
                        {p.owner} · 计划完成 {p.due} · 进度 {p.progress}%
                      </span>
                    </div>
                  ))
              )}
            </div>
            <NotWired text="产品主数据的保存、变更记录与版本管理均待后端接入。" />
          </div>
        )}

        {tab === "projects" && (
          <div className="card" style={{ padding: 0 }}>
            <Table<Project>
              columns={projColumns}
              data={projects}
              rowKey={(r) => r.id}
              onRowClick={(r) => onOpenProject(r.id)}
              pageSize={8}
              resizable
              emptyTitle="该产品暂无研发项目"
              emptyDesc="点击右上角「新建研发项目」即可围绕该产品立项"
            />
          </div>
        )}

        {tab === "exps" && (
          <div className="card" style={{ padding: 0 }}>
            <Table
              columns={expColumns}
              data={exps}
              rowKey={(r) => r.id}
              onRowClick={(r) => onOpenExp(r.id)}
              pageSize={8}
              resizable
              emptyTitle="该产品暂无试验记录"
            />
          </div>
        )}

        {tab === "files" && (
          <div className="card">
            {files.length === 0 ? (
              <EmptyMini text="暂无技术文件" desc="可在研发文件库上传后关联到本产品" />
            ) : (
              files.map((f) => (
                <div key={f.id} className="mat-item">
                  <div className="mat-item__head">
                    <span className="mat-item__name">
                      <FileTypeBadge type={f.type} size={24} />
                      {f.name}
                    </span>
                    <span className="mat-item__line">V {f.version}</span>
                  </div>
                  <span className="mat-item__line">
                    {f.size} · {f.owner} · 更新于 {f.updatedAt}
                  </span>
                </div>
              ))
            )}
            <button className="btn" style={{ marginTop: 8 }} onClick={onOpenFile}>
              <SearchIcon size={14} /> 在文件库中查看
            </button>
          </div>
        )}

        {tab === "results" && (
          <div className="card">
            {results.length === 0 ? (
              <EmptyMini text="暂无研发成果" />
            ) : (
              results.map((r) => (
                <div key={r.id} className="mat-item" onClick={() => onOpenResult(r.id)} style={{ cursor: "pointer" }}>
                  <div className="mat-item__head">
                    <span className="mat-item__name">{r.name}</span>
                    <Tag tone={REVIEW_STATUS_TONE[r.review]}>{r.review}</Tag>
                  </div>
                  <span className="mat-item__line">
                    {r.type} · {r.owner} · 完成于 {r.completedAt}
                  </span>
                </div>
              ))
            )}
          </div>
        )}
      </div>
    </div>
  );
}

/** 阶段分布：按项目当前阶段聚合，纯 CSS 条形图 */
function StageDistribution({ projects }: { projects: Project[] }) {
  const counts = PROJECT_STAGES.map(
    (s) => [s, projects.filter((p) => p.stage === s).length] as [ProjectStage, number]
  );
  const max = Math.max(1, ...counts.map(([, v]) => v));
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
      {counts.map(([stage, v]) => (
        <div key={stage} style={{ display: "grid", gridTemplateColumns: "76px 1fr 32px", alignItems: "center", gap: 10, fontSize: "var(--font-size-sm)" }}>
          <span style={{ color: "var(--color-text-secondary)" }}>{stage}</span>
          <span style={{ height: 8, background: "var(--color-bg-secondary)", borderRadius: 4, overflow: "hidden" }}>
            <span
              style={{
                display: "block",
                height: "100%",
                width: `${(v / max) * 100}%`,
                background: v === 0 ? "transparent" : "var(--color-primary)",
                opacity: 0.85,
              }}
            />
          </span>
          <span style={{ textAlign: "right", color: "var(--color-text-secondary)" }}>{v}</span>
        </div>
      ))}
    </div>
  );
}

/* ============================ 研发项目详情工作区 ============================ */
function ProjectWorkspace({
  project,
  product,
  onOpenProduct,
  onBack,
  onOpenExp,
  onOpenFile,
  onOpenPlan,
  onOpenResult,
  role,
}: {
  project: Project;
  product: Product;
  onOpenProduct: () => void;
  onBack: () => void;
  onOpenExp: (id: string) => void;
  onOpenFile: () => void;
  onOpenPlan: () => void;
  onOpenResult: (id: string) => void;
  role: "member" | "pm" | "admin";
}) {
  const [tab, setTab] = useState("basic");
  const [confirmClose, setConfirmClose] = useState(false);

  const exps = EXPERIMENTS.filter((e) => e.projectId === project.id);
  const files = FILES.filter((f) => f.projectId === project.id);
  const results = RESULTS.filter((r) => r.projectId === project.id);
  const tasks = TASKS.filter((t) => t.projectId === project.id);

  const canOperate = role === "pm" || role === "admin";
  const currentStageIdx = PROJECT_STAGES.indexOf(project.stage);

  /** 演示：由项目相关数据合成动态时间线（真实场景由后端事件流提供） */
  const timeline = useMemo(() => {
    const items: { id: string; time: string; text: string; actor: string; kind: "exp" | "file" | "task" | "result" }[] = [];
    exps.forEach((e) => items.push({ id: e.id, time: e.updatedAt, text: `试验记录《${e.name}》更新至 ${e.version}`, actor: e.owner, kind: "exp" }));
    files.forEach((f) => items.push({ id: f.id, time: f.updatedAt, text: `文件《${f.name}》更新至 V${f.version}`, actor: f.owner, kind: "file" }));
    tasks.filter((t) => t.status === "已完成").forEach((t) => items.push({ id: t.id, time: t.end, text: `任务「${t.name}」已完成`, actor: t.owner, kind: "task" }));
    results.forEach((r) => items.push({ id: r.id, time: r.completedAt, text: `成果《${r.name}》审核状态：${r.review}`, actor: r.owner, kind: "result" }));
    return items.sort((a, b) => (a.time < b.time ? 1 : -1)).slice(0, 12);
  }, [exps, files, tasks, results]);

  const taskColumns: Column<(typeof tasks)[number]>[] = [
    { key: "name", title: "任务名称", width: 220, render: (r) => <span className="link">{r.name}</span> },
    { key: "owner", title: "负责人", width: 84 },
    { key: "start", title: "开始", width: 92, sortable: true },
    { key: "end", title: "截止", width: 92, sortable: true },
    { key: "priority", title: "优先级", width: 74, render: (r) => <Tag tone={r.priority === "高" ? "danger" : r.priority === "中" ? "warning" : "neutral"}>{r.priority}</Tag> },
    {
      key: "progress",
      title: "进度",
      width: 110,
      render: (r) => (
        <span style={{ display: "flex", alignItems: "center", gap: 6 }}>
          <span className="progress" style={{ flex: 1 }}>
            <span className="progress__bar" style={{ width: `${r.progress}%` }} />
          </span>
          <span style={{ fontSize: "var(--font-size-xs)" }}>{r.progress}%</span>
        </span>
      ),
    },
    { key: "status", title: "状态", width: 84, render: (r) => <Tag tone={TASK_STATUS_TONE[r.status]}>{r.status}</Tag> },
  ];

  return (
    <div className="ws">
      <div className="ws__head">
        <div style={{ minWidth: 0 }}>
          <div className="ws__title">
            {project.name}
            <Tag tone={PROJECT_STATUS_TONE[project.status]}>{project.status}</Tag>
            {project.status === "已暂停" && (
              <span className="perm-tip">
                <AlertIcon size={12} /> 已暂停
              </span>
            )}
          </div>
          <div className="ws__desc">
            {project.id} · 所属产品：
            <button className="rel-bar__link" onClick={onOpenProduct}>
              {product.name}
            </button>
            <div style={{ marginTop: 4 }}>{project.goal}</div>
          </div>
        </div>
        <div className="ws__ops">
          <button className="btn" onClick={onBack}>
            返回列表
          </button>
          <button className="btn" onClick={onOpenPlan}>
            <ClockIcon size={14} /> 查看研发计划
          </button>
          <button className="btn btn--primary" onClick={() => toast.info("新建试验：请先在下拉中选择所属产品与项目")}>
            <FlaskIcon size={14} /> 新建试验
          </button>
        </div>
      </div>

      {/* 阶段流程条 */}
      <div className="card">
        <div className="mat-section__title">
          <span>研发阶段</span>
          <small>
            {project.stage} · 整体进度 {project.progress}%
          </small>
        </div>
        <div className="stage-flow">
          {PROJECT_STAGES.map((s, i) => (
            <span key={s} style={{ display: "inline-flex", alignItems: "center" }}>
              {i > 0 && <span className="stage-flow__line" />}
              <span
                className={`stage-flow__node${
                  i === currentStageIdx
                    ? " stage-flow__node--current"
                    : i < currentStageIdx
                    ? " stage-flow__node--done"
                    : ""
                }`}
              >
                {s}
              </span>
            </span>
          ))}
        </div>
        <span className="progress" style={{ marginTop: 12, display: "block" }}>
          <span className="progress__bar" style={{ width: `${project.progress}%` }} />
        </span>
      </div>

      <Tabs
        items={[
          { key: "basic", label: "项目概况" },
          { key: "plan", label: `研发计划（${tasks.length}）` },
          { key: "exps", label: `试验记录（${exps.length}）` },
          { key: "files", label: `项目文件（${files.length}）` },
          { key: "results", label: `研发成果（${results.length}）` },
          { key: "dynamic", label: "项目动态" },
        ]}
        activeKey={tab}
        onChange={setTab}
      />

      {tab === "basic" && (
        <div className="card">
          <div className="mat-fields">
            {[
              ["项目编号", project.id],
              ["项目名称", project.name],
              ["所属产品", product.name],
              ["项目负责人", project.owner],
              ["项目成员", project.members.join("、")],
              ["开始日期", project.start],
              ["计划完成", project.due],
              ["当前阶段", project.stage],
              ["完成进度", `${project.progress}%`],
              ["项目状态", project.status],
              ["最近更新", project.updatedAt],
              ["是否逾期", project.status !== "已完成" && project.due < TODAY ? "已逾期" : "正常"],
            ].map(([k, v]) => (
              <div key={k} className="mat-fields__item">
                <span className="mat-fields__label">{k}</span>
                <span
                  className="mat-fields__value"
                  style={k === "是否逾期" && v === "已逾期" ? { color: "var(--color-danger)", fontWeight: 500 } : undefined}
                >
                  {v}
                </span>
              </div>
            ))}
            <div className="mat-fields__item mat-fields__item--full">
              <span className="mat-fields__label">研发目标</span>
              <span className="mat-fields__value">{project.goal}</span>
            </div>
          </div>
          <div className="ws__ops" style={{ marginTop: 12 }}>
            {canOperate ? (
              <>
                <button className="btn" onClick={() => toast.info("推进阶段：演示操作，未持久化")}>
                  <TargetIcon size={14} /> 推进阶段
                </button>
                <button className="btn" onClick={() => toast.info("更新进度：演示操作")}>
                  <EditIcon size={14} /> 更新进度
                </button>
                <button className="btn btn--danger" onClick={() => setConfirmClose(true)}>
                  <TrashIcon size={14} /> 暂停项目
                </button>
              </>
            ) : (
              <span className="perm-tip">
                <LockIcon size={12} /> 仅项目负责人 / 管理员可推进阶段与暂停项目（演示权限状态）
              </span>
            )}
          </div>
          <NotWired text="阶段推进、进度计算与成员协作均需后端服务支持。" />
        </div>
      )}

      {tab === "plan" && (
        <div className="card" style={{ padding: 0 }}>
          {tasks.length === 0 ? (
            <EmptyMini text="该项目暂无计划任务" desc="可在「研发计划」页面新建任务并关联本项目" />
          ) : (
            <Table
              columns={taskColumns}
              data={tasks}
              rowKey={(r) => r.id}
              onRowClick={onOpenPlan}
              pageSize={8}
              resizable
            />
          )}
        </div>
      )}

      {tab === "exps" && (
        <div className="card">
          {exps.length === 0 ? (
            <EmptyMini text="该项目暂无试验记录" />
          ) : (
            exps.map((e) => (
              <div key={e.id} className="mat-item" onClick={() => onOpenExp(e.id)} style={{ cursor: "pointer" }}>
                <div className="mat-item__head">
                  <span className="mat-item__name">{e.name}</span>
                  <Tag tone={EXP_STATUS_TONE[e.status]}>{e.status}</Tag>
                </div>
                <span className="mat-item__line">
                  {e.id} · {e.type} · {e.date} · {e.owner} · {e.version}
                </span>
              </div>
            ))
          )}
        </div>
      )}

      {tab === "files" && (
        <div className="card">
          {files.length === 0 ? (
            <EmptyMini text="该项目暂无关联文件" desc="可从研发文件库把已有文件关联到本项目，无需重复上传" />
          ) : (
            files.map((f) => (
              <div key={f.id} className="mat-item">
                <div className="mat-item__head">
                  <span className="mat-item__name">
                    <FileTypeBadge type={f.type} size={24} />
                    {f.name}
                  </span>
                  <span className="mat-item__line">V{f.version}</span>
                </div>
                <span className="mat-item__line">
                  {f.size} · {f.owner} · 更新于 {f.updatedAt}
                </span>
              </div>
            ))
          )}
          <button className="btn" style={{ marginTop: 8 }} onClick={onOpenFile}>
            <UploadIcon size={14} /> 关联已有文件
          </button>
        </div>
      )}

      {tab === "results" && (
        <div className="card">
          {results.length === 0 ? (
            <EmptyMini text="该项目暂无研发成果" desc="项目结题后可在此归档成果" />
          ) : (
            results.map((r) => (
              <div key={r.id} className="mat-item" onClick={() => onOpenResult(r.id)} style={{ cursor: "pointer" }}>
                <div className="mat-item__head">
                  <span className="mat-item__name">{r.name}</span>
                  <Tag tone={REVIEW_STATUS_TONE[r.review]}>{r.review}</Tag>
                </div>
                <span className="mat-item__line">
                  {r.type} · {r.owner} · {r.completedAt}
                </span>
              </div>
            ))
          )}
        </div>
      )}

      {tab === "dynamic" && (
        <div className="card">
          {timeline.length === 0 ? (
            <EmptyMini text="暂无项目动态" />
          ) : (
            <div className="timeline">
              {timeline.map((t) => (
                <div
                  key={t.id + t.kind}
                  className={`timeline__item${
                    t.kind === "task" ? " timeline__item--ok" : t.kind === "result" ? " timeline__item--warn" : ""
                  }`}
                >
                  <div className="timeline__time">
                    {t.time} · {t.actor}
                  </div>
                  <div className="timeline__text">{t.text}</div>
                </div>
              ))}
            </div>
          )}
          <NotWired text="完整的动态事件流（含审批、评论、@提醒）需后端事件服务支持。" />
        </div>
      )}

      <Modal
        open={confirmClose}
        title="暂停研发项目"
        danger
        confirmText="确认暂停"
        onClose={() => setConfirmClose(false)}
        onConfirm={() => {
          setConfirmClose(false);
          toast.warning("演示环境未执行真实暂停操作");
        }}
      >
        <p style={{ margin: 0, fontSize: "var(--font-size-sm)", color: "var(--color-text-secondary)" }}>
          暂停后项目下的未完成任务将一并标记为「已暂停」，正在进行的试验仍需单独处理。该操作仅为演示交互，不会写入数据。
        </p>
      </Modal>
    </div>
  );
}
