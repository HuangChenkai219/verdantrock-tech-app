import { useEffect, useMemo, useRef, useState, type CSSProperties, type MouseEvent as ReactMouseEvent } from "react";
import { useNavigate } from "react-router-dom";
import { Tag } from "../../components/ui/Tag";
import { Modal } from "../../components/ui/Modal";
import { Drawer } from "../../components/ui/Drawer";
import { toast } from "../../components/ui/Toast";
import {
  AlertIcon,
  ArchiveIcon,
  ChevronDownIcon,
  CloseIcon,
  CopyIcon,
  DownloadIcon,
  EyeIcon,
  FolderIcon,
  FolderOpenIcon,
  GridIcon,
  HistoryIcon,
  ListIcon,
  MoreIcon,
  MoveIcon,
  PanelRightIcon,
  SortIcon,
  TagIcon,
  TrashIcon,
  UploadIcon,
} from "../../components/ui/icons";
import { Crumbs, EmptyMini, FileTypeBadge, NotWired } from "../../pages/material/parts";
import {
  FILES,
  FILE_META,
  FILE_TAGS,
  FILE_TYPES,
  FOLDERS,
  PRODUCTS,
  PROJECTS,
  RD_OWNERS,
  TOP_FILE_FILTERS,
  productName,
  projectName,
  type FileItem,
} from "../../mock/material";

/* ============================================================================
 * 研发文件库：参照成熟企业文档管理软件的三栏布局
 * 左侧目录树（支持展开/折叠/调整宽度）| 中间文件列表（列表/网格）| 右侧详情面板
 * 同一份文件可通过 productId / projectId 关联到多个对象，不要求重复上传。
 * ========================================================================== */

const OWNERS = ["全部", ...RD_OWNERS];
const ALL = "全部";

/** 排序字段 */
type SortKey = "name" | "size" | "version" | "owner" | "updatedAt";

export default function MatFilesPage() {
  const navigate = useNavigate();

  /* ---- 目录状态 ---- */
  const [currentFolder, setCurrentFolder] = useState("root");
  const [expanded, setExpanded] = useState<Record<string, boolean>>({ root: true, "F-TECH": true });
  const [topFilter, setTopFilter] = useState<string>("全部文件");
  const [treeWidth, setTreeWidth] = useState(232);
  const treeResizeRef = useRef<{ startX: number; startW: number } | null>(null);

  /* ---- 列表状态 ---- */
  const [view, setView] = useState<"list" | "grid">("list");
  const [q, setQ] = useState("");
  const [productF, setProductF] = useState(ALL);
  const [projectF, setProjectF] = useState(ALL);
  const [typeF, setTypeF] = useState(ALL);
  const [tagF, setTagF] = useState(ALL);
  const [ownerF, setOwnerF] = useState(ALL);
  const [dateF, setDateF] = useState(ALL);
  const [sortKey, setSortKey] = useState<SortKey>("updatedAt");
  const [sortDesc, setSortDesc] = useState(true);
  const [showFilter, setShowFilter] = useState(false);

  /* ---- 选择与详情 ---- */
  const [selected, setSelected] = useState<string[]>([]);
  const [detail, setDetail] = useState<FileItem | null>(null);
  const [showPanel, setShowPanel] = useState(true);

  /* ---- 弹窗 / 菜单 ---- */
  const [preview, setPreview] = useState<FileItem | null>(null);
  const [versions, setVersions] = useState<FileItem | null>(null);
  const [ctxMenu, setCtxMenu] = useState<{ x: number; y: number; target: FileItem | null } | null>(null);
  const [renameTarget, setRenameTarget] = useState<FileItem | null>(null);
  const [renameValue, setRenameValue] = useState("");
  const [confirmDelete, setConfirmDelete] = useState<FileItem[] | null>(null);
  const [moveOpen, setMoveOpen] = useState(false);
  const [newFolderOpen, setNewFolderOpen] = useState(false);
  const [newFolderName, setNewFolderName] = useState("");
  const [role] = useState<"member" | "admin">("admin");
  const canDestructive = role === "admin";

  /* ---- 演示用：新建文件夹追加到树（仅内存，刷新即失） ---- */
  const [extraFolders, setExtraFolders] = useState<{ id: string; name: string; parentId: string | null }[]>([]);
  const folders = useMemo(() => [...FOLDERS, ...extraFolders], [extraFolders]);

  /** 当前目录子树下的全部文件夹 id（含自身） */
  const subtree = useMemo(() => {
    const ids = new Set<string>();
    const walk = (id: string) => {
      ids.add(id);
      folders.filter((f) => f.parentId === id).forEach((c) => walk(c.id));
    };
    if (topFilter === "全部文件") {
      walk("root");
    } else {
      const hit = folders.find((f) => f.name === topFilter && f.parentId === "root");
      if (hit) walk(hit.id);
      else walk("root");
    }
    return ids;
  }, [folders, topFilter]);

  const visibleIds = useMemo(() => {
    const ids = new Set<string>();
    const walk = (id: string) => {
      ids.add(id);
      folders.filter((f) => f.parentId === id).forEach((c) => walk(c.id));
    };
    walk(currentFolder);
    return ids;
  }, [folders, currentFolder]);

  const fileList = useMemo(() => {
    const kw = q.trim().toLowerCase();
    const now = new Date(Date.parse("2026-10-16T00:00:00Z"));
    const dateLimit = (key: string) => {
      if (key === ALL) return 0;
      const days = key === "7" ? 7 : key === "30" ? 30 : 365;
      return now.getTime() - days * 86400000;
    };
    const limit = dateLimit(dateF);
    return FILES.filter((f) => {
      const hitKw = !kw || f.name.toLowerCase().includes(kw);
      const inScope = visibleIds.has(f.folderId);
      const topOk = topFilter === "全部文件" || subtree.has(f.folderId);
      const dateOk = !limit || Date.parse(`${f.updatedAt}T00:00:00Z`) >= limit;
      return (
        hitKw &&
        inScope &&
        topOk &&
        dateOk &&
        (productF === ALL || (f.productId ?? "") === productF) &&
        (projectF === ALL || (f.projectId ?? "") === projectF) &&
        (typeF === ALL || FILE_META[f.type].label === typeF) &&
        (tagF === ALL || f.tags.includes(tagF)) &&
        (ownerF === ALL || f.owner === ownerF)
      );
    });
  }, [q, visibleIds, topFilter, subtree, dateF, productF, projectF, typeF, tagF, ownerF]);

  const sortedList = useMemo(() => {
    const arr = [...fileList];
    arr.sort((a, b) => {
      let cmp = 0;
      if (sortKey === "size") cmp = parseFloat(a.size) - parseFloat(b.size);
      else if (sortKey === "version") cmp = a.version.localeCompare(b.version, "zh-CN");
      else cmp = String(a[sortKey]).localeCompare(String(b[sortKey]), "zh-CN");
      return sortDesc ? -cmp : cmp;
    });
    return arr;
  }, [fileList, sortKey, sortDesc]);

  /** 当前目录下的子文件夹（用于中间区域显示） */
  const childFolders = useMemo(
    () =>
      folders.filter(
        (f) =>
          f.parentId === currentFolder &&
          (topFilter === "全部文件" || subtree.has(f.id)) &&
          (!q.trim() || f.name.toLowerCase().includes(q.trim().toLowerCase()))
      ),
    [folders, currentFolder, topFilter, subtree, q]
  );

  /* ---- 树宽度拖拽 ---- */
  const startTreeResize = (e: ReactMouseEvent) => {
    treeResizeRef.current = { startX: e.clientX, startW: treeWidth };
    const onMove = (ev: MouseEvent) => {
      const r = treeResizeRef.current;
      if (!r) return;
      setTreeWidth(Math.min(420, Math.max(160, r.startW + ev.clientX - r.startX)));
    };
    const onUp = () => {
      treeResizeRef.current = null;
      document.removeEventListener("mousemove", onMove);
      document.removeEventListener("mouseup", onUp);
    };
    document.addEventListener("mousemove", onMove);
    document.addEventListener("mouseup", onUp);
  };

  /* ---- 右键菜单关闭 ---- */
  useEffect(() => {
    if (!ctxMenu) return;
    const close = () => setCtxMenu(null);
    window.addEventListener("click", close);
    window.addEventListener("scroll", close, true);
    return () => {
      window.removeEventListener("click", close);
      window.removeEventListener("scroll", close, true);
    };
  }, [ctxMenu]);

  const toggleAll = () => {
    if (selected.length === sortedList.length) setSelected([]);
    else setSelected(sortedList.map((f) => f.id));
  };
  const toggleOne = (id: string) =>
    setSelected((s) => (s.includes(id) ? s.filter((x) => x !== id) : [...s, id]));

  const openDetail = (f: FileItem) => {
    setDetail(f);
    setShowPanel(true);
  };

  const crumbTrail = useMemo(() => {
    const trail: { id: string; name: string }[] = [];
    let cur = folders.find((f) => f.id === currentFolder);
    while (cur) {
      trail.unshift({ id: cur.id, name: cur.name });
      cur = cur.parentId ? folders.find((f) => f.id === cur?.parentId) : undefined;
    }
    return trail;
  }, [folders, currentFolder]);

  const selectFiles = sortedList.filter((f) => selected.includes(f.id));

  return (
    <div className="page">
      <Crumbs
        items={[
          { label: "材料研发", onClick: () => navigate("/material/overview") },
          { label: "研发文件库" },
          ...crumbTrail.map((c, i) => ({
            label: c.name,
            onClick: i === crumbTrail.length - 1 ? undefined : () => setCurrentFolder(c.id),
          })),
        ]}
      />

      <div className="page__header">
        <div>
          <div className="page__title">研发文件库</div>
          <div className="page__subtitle">
            集中管理公司各类研发资料 · 同一文件可关联到产品与研发项目，无需重复上传（演示数据）
          </div>
        </div>
        <div className="toolbar">
          <span className="mat-switch">
            <button
              className={`mat-switch__btn${view === "list" ? " mat-switch__btn--active" : ""}`}
              onClick={() => setView("list")}
            >
              <ListIcon size={13} /> 列表
            </button>
            <button
              className={`mat-switch__btn${view === "grid" ? " mat-switch__btn--active" : ""}`}
              onClick={() => setView("grid")}
            >
              <GridIcon size={13} /> 网格
            </button>
          </span>
          <button className="btn" onClick={() => setShowPanel((s) => !s)}>
            <PanelRightIcon size={14} /> {showPanel ? "关闭详情" : "显示详情"}
          </button>
          <button
            className="btn"
            onClick={() => setNewFolderOpen(true)}
            title="在当前目录下新建子文件夹"
          >
            新建文件夹
          </button>
          <button className="btn" onClick={() => setMoveOpen(true)} disabled={selected.length === 0}>
            <MoveIcon size={14} /> 移动到
          </button>
          <button className="btn btn--primary" onClick={() => toast.info("上传文件：文件存储服务待接入，未产生真实文件")}>
            <UploadIcon size={14} /> 上传文件
          </button>
        </div>
      </div>

      <div
        className={`files${showPanel ? "" : " files--no-panel"}`}
        style={{ ["--tree-w"]: `${treeWidth}px` } as CSSProperties}
      >
        {/* ================= 左：目录树 ================= */}
        <aside className="files__tree" style={{ width: treeWidth }}>
          <div className="files__tree-head">
            <span>文件分类目录</span>
            <button
              className="btn btn--sm"
              onClick={() => setExpanded((s) => ({ ...s, root: !s.root }))}
              title="展开 / 折叠全部"
            >
              {expanded.root ? "折叠" : "展开"}
            </button>
          </div>
          {TOP_FILE_FILTERS.map((t) => (
            <button
              key={t}
              className={`tree-item${topFilter === t ? " tree-item--active" : ""}`}
              onClick={() => {
                setTopFilter(t);
                const hit = folders.find((f) => f.name === t && f.parentId === "root");
                if (hit) setCurrentFolder(hit.id);
                else if (t === "全部文件") setCurrentFolder("root");
              }}
            >
              {t === "全部文件" ? <FolderIcon size={15} /> : <FolderIcon size={15} />}
              <span className="tree-item__label">{t}</span>
              <span className="tree-item__count">
                {t === "全部文件"
                  ? FILES.length
                  : FILES.filter((f) => {
                      const hit = folders.find((x) => x.name === t && x.parentId === "root");
                      if (!hit) return false;
                      const ids = new Set<string>();
                      const walk = (id: string) => {
                        ids.add(id);
                        folders.filter((y) => y.parentId === id).forEach((c) => walk(c.id));
                      };
                      walk(hit.id);
                      return ids.has(f.folderId);
                    }).length}
              </span>
            </button>
          ))}

          <div style={{ height: 1, background: "var(--color-border)", margin: "8px 4px" }} />
          <TreeNodes
            parentId="root"
            folders={folders}
            expanded={expanded}
            currentFolder={currentFolder}
            onToggle={(id) => setExpanded((s) => ({ ...s, [id]: !s[id] }))}
            onSelect={(id) => {
              setTopFilter("全部文件");
              setCurrentFolder(id);
            }}
            depth={0}
          />
          <div className="mat-note">支持多级目录，层级与文件数量不设限制。</div>
        </aside>
        <div className="col-resizer" onMouseDown={startTreeResize} title="拖动调整目录宽度" />

        {/* ================= 中：文件列表 ================= */}
        <div className="files__main">
          <div className="toolbar" style={{ padding: "10px 12px", borderBottom: "1px solid var(--color-border)" }}>
            <input
              className="input input--search"
              placeholder="搜索文件名"
              value={q}
              onChange={(e) => setQ(e.target.value)}
            />
            <select className="select" value={typeF} onChange={(e) => setTypeF(e.target.value)}>
              <option value={ALL}>全部类型</option>
              {FILE_TYPES.map((t) => (
                <option key={t} value={FILE_META[t].label}>
                  {FILE_META[t].label}
                </option>
              ))}
            </select>
            <select className="select" value={dateF} onChange={(e) => setDateF(e.target.value)}>
              <option value={ALL}>全部时间</option>
              <option value="7">近 7 天</option>
              <option value="30">近 30 天</option>
              <option value="365">近 1 年</option>
            </select>
            <button
              className={`btn${showFilter ? " btn--primary" : ""}`}
              onClick={() => setShowFilter((s) => !s)}
            >
              <SortIcon size={14} /> 筛选排序
            </button>
            <span className="toolbar__spacer" />
            <select
              className="select"
              value={sortKey}
              onChange={(e) => setSortKey(e.target.value as SortKey)}
              style={{ width: 130 }}
            >
              <option value="name">按名称</option>
              <option value="updatedAt">按修改时间</option>
              <option value="size">按大小</option>
              <option value="version">按版本</option>
              <option value="owner">按修改人员</option>
            </select>
            <button className="btn btn--icon" onClick={() => setSortDesc((s) => !s)} title={sortDesc ? "降序" : "升序"}>
              {sortDesc ? "↓" : "↑"}
            </button>
            <span className="toolbar__meta">
              {sortedList.length} 个文件{selected.length > 0 && ` · 已选 ${selected.length}`}
            </span>
          </div>

          {showFilter && (
            <div style={{ padding: "12px 12px", borderBottom: "1px solid var(--color-border)", background: "var(--color-bg-secondary)" }}>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(230px, 1fr))", gap: "8px 16px" }}>
                <div className="filter-row">
                  <span className="filter-row__label">所属产品</span>
                  <select className="select" value={productF} onChange={(e) => setProductF(e.target.value)}>
                    <option value={ALL}>全部</option>
                    {PRODUCTS.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="filter-row">
                  <span className="filter-row__label">关联项目</span>
                  <select className="select" value={projectF} onChange={(e) => setProjectF(e.target.value)}>
                    <option value={ALL}>全部</option>
                    {PROJECTS.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="filter-row">
                  <span className="filter-row__label">文件标签</span>
                  <select className="select" value={tagF} onChange={(e) => setTagF(e.target.value)}>
                    <option value={ALL}>全部</option>
                    {FILE_TAGS.map((t) => (
                      <option key={t}>{t}</option>
                    ))}
                  </select>
                </div>
                <div className="filter-row">
                  <span className="filter-row__label">修改人员</span>
                  <select className="select" value={ownerF} onChange={(e) => setOwnerF(e.target.value)}>
                    {OWNERS.map((o) => (
                      <option key={o}>{o}</option>
                    ))}
                  </select>
                </div>
              </div>
              <div className="toolbar" style={{ marginTop: 8 }}>
                <span className="tag-row">
                  {FILE_TAGS.slice(0, 6).map((t) => (
                    <button key={t} className={`chip${tagF === t ? " chip--active" : ""}`} onClick={() => setTagF(tagF === t ? ALL : t)}>
                      {t}
                    </button>
                  ))}
                </span>
                <span className="toolbar__spacer" />
                <button
                  className="btn btn--sm"
                  onClick={() => {
                    setProductF(ALL);
                    setProjectF(ALL);
                    setTypeF(ALL);
                    setTagF(ALL);
                    setOwnerF(ALL);
                    setDateF(ALL);
                    setQ("");
                  }}
                >
                  清空筛选
                </button>
              </div>
            </div>
          )}

          {selected.length > 0 && (
            <div className="bulkbar">
              <span className="bulkbar__count">已选中 {selected.length} 个文件</span>
              <span className="bulkbar__ops">
                <button className="btn btn--sm" onClick={() => setMoveOpen(true)}>
                  <MoveIcon size={13} /> 移动
                </button>
                <button className="btn btn--sm" onClick={() => toast.info(`复制 ${selected.length} 个文件：演示操作`)}>
                  <CopyIcon size={13} /> 复制
                </button>
                <button className="btn btn--sm" onClick={() => toast.info("下载：文件存储服务待接入")}>
                  <DownloadIcon size={13} /> 下载
                </button>
                <button className="btn btn--sm" onClick={() => toast.info("添加标签：演示操作")}>
                  <TagIcon size={13} /> 添加标签
                </button>
                <button className="btn btn--sm" onClick={() => toast.info("归档：演示操作")}>
                  <ArchiveIcon size={13} /> 归档
                </button>
                <button
                  className="btn btn--sm btn--danger"
                  disabled={!canDestructive}
                  title={canDestructive ? undefined : "仅管理员可删除（演示权限状态）"}
                  onClick={() => setConfirmDelete(selectFiles)}
                >
                  <TrashIcon size={13} /> 删除
                </button>
                <button className="btn btn--sm" onClick={() => setSelected([])}>
                  取消选择
                </button>
              </span>
            </div>
          )}

          <div style={{ flex: 1, overflowY: "auto" }}>
            {sortedList.length === 0 && childFolders.length === 0 ? (
              <EmptyMini
                text={q.trim() ? "没有搜索结果" : "此文件夹为空"}
                desc={
                  q.trim()
                    ? "试试更短的关键词，或清空筛选条件后重新查找"
                    : "可上传文件到该目录，或从其他位置移动文件到此"
                }
              />
            ) : view === "list" ? (
              <>
                <div className="file-row file-row__head">
                  <span className="file-row__cell" style={{ display: "flex", gap: 8 }}>
                    <input type="checkbox" checked={sortedList.length > 0 && selected.length === sortedList.length} onChange={toggleAll} aria-label="全选" />
                    文件名称
                  </span>
                  <span className="sortable-th">文件类型</span>
                  <span>所属产品 / 项目</span>
                  <span className="sortable-th">文件大小</span>
                  <span className="sortable-th">版本</span>
                  <span>修改人员</span>
                  <span className="sortable-th">修改时间</span>
                </div>

                {childFolders.map((f) => (
                  <div
                    key={f.id}
                    className="file-row"
                    onDoubleClick={() => setCurrentFolder(f.id)}
                    onContextMenu={(e) => {
                      e.preventDefault();
                      toast.info("文件夹右键菜单：演示交互");
                    }}
                    onClick={() => setCurrentFolder(f.id)}
                  >
                    <span className="file-row__name">
                      <FolderIcon size={16} style={{ color: "var(--color-primary)" }} />
                      <span className="file-row__label" style={{ fontWeight: 500 }}>
                        {f.name}
                      </span>
                    </span>
                    <span className="file-row__cell file-row__cell--muted">文件夹</span>
                    <span className="file-row__cell file-row__cell--muted">—</span>
                    <span className="file-row__cell file-row__cell--muted">
                      {FILES.filter((x) => x.folderId === f.id).length} 项
                    </span>
                    <span className="file-row__cell file-row__cell--muted">—</span>
                    <span className="file-row__cell file-row__cell--muted">—</span>
                    <span className="file-row__cell file-row__cell--muted">—</span>
                  </div>
                ))}

                {sortedList.map((f) => (
                  <div
                    key={f.id}
                    className={`file-row${selected.includes(f.id) ? " file-row--selected" : ""}`}
                    onClick={(e) => {
                      if (e.metaKey || e.ctrlKey) toggleOne(f.id);
                      else openDetail(f);
                    }}
                    onContextMenu={(e) => {
                      e.preventDefault();
                      setCtxMenu({ x: e.clientX, y: e.clientY, target: f });
                    }}
                  >
                    <span className="file-row__name">
                      <input
                        type="checkbox"
                        checked={selected.includes(f.id)}
                        onClick={(e) => e.stopPropagation()}
                        onChange={() => toggleOne(f.id)}
                        aria-label="选择文件"
                      />
                      <FileTypeBadge type={f.type} size={24} />
                      <span className="file-row__label" title={f.name}>
                        {f.name}
                      </span>
                    </span>
                    <span className="file-row__cell">{FILE_META[f.type].label}</span>
                    <span className="file-row__cell" title={`${productName(f.productId)} / ${projectName(f.projectId)}`}>
                      {f.productId ? productName(f.productId) : "未关联"}
                    </span>
                    <span className="file-row__cell">{f.size}</span>
                    <span className="file-row__cell">{f.version}</span>
                    <span className="file-row__cell">{f.owner}</span>
                    <span className="file-row__cell file-row__cell--muted">{f.updatedAt}</span>
                  </div>
                ))}
              </>
            ) : (
              <>
                {childFolders.map((f) => (
                  <div key={f.id} style={{ display: "inline-block", width: "100%" }}>
                    <div className="file-card" onDoubleClick={() => setCurrentFolder(f.id)} onClick={() => setCurrentFolder(f.id)} style={{ display: "inline-flex" }}>
                      <FolderOpenIcon size={30} style={{ color: "var(--color-primary)" }} />
                      <span className="file-card__name">{f.name}</span>
                    </div>
                  </div>
                ))}
                <div className="file-grid">
                  {sortedList.map((f) => (
                    <div
                      key={f.id}
                      className={`file-card${selected.includes(f.id) ? " file-card--selected" : ""}`}
                      onClick={() => openDetail(f)}
                      onContextMenu={(e) => {
                        e.preventDefault();
                        setCtxMenu({ x: e.clientX, y: e.clientY, target: f });
                      }}
                    >
                      <FileTypeBadge type={f.type} size={36} />
                      <span className="file-card__name" title={f.name}>
                        {f.name}
                      </span>
                      <span className="file-card__meta">
                        {f.size} · {f.version}
                      </span>
                    </div>
                  ))}
                </div>
              </>
            )}
          </div>
        </div>

        {/* ================= 右：详情面板 ================= */}
        {showPanel && (
          <aside className="files__aside">
            {detail ? (
              <>
                <div className="files__aside-head">
                  <span className="files__aside-title">文件详情</span>
                  <button className="btn btn--icon" onClick={() => setShowPanel(false)} aria-label="关闭详情面板">
                    <CloseIcon size={14} />
                  </button>
                </div>
                <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 8, padding: "8px 0 14px", borderBottom: "1px solid var(--color-border)" }}>
                  <FileTypeBadge type={detail.type} size={44} />
                  <span style={{ fontSize: "var(--font-size-md)", fontWeight: 500, textAlign: "center", wordBreak: "break-all" }}>
                    {detail.name}
                  </span>
                  <span style={{ fontSize: "var(--font-size-xs)", color: "var(--color-text-tertiary)" }}>
                    {FILE_META[detail.type].label} · {detail.size} · {detail.version}
                  </span>
                </div>
                <div className="mat-fields" style={{ marginTop: 12 }}>
                  {[
                    ["所属产品", detail.productId ? productName(detail.productId) : "未关联"],
                    ["关联项目", detail.projectId ? projectName(detail.projectId) : "未关联"],
                    ["所在目录", folders.find((x) => x.id === detail.folderId)?.name ?? "—"],
                    ["文件大小", detail.size],
                    ["当前版本", detail.version],
                    ["修改人员", detail.owner],
                    ["上传时间", detail.createdAt],
                    ["修改时间", detail.updatedAt],
                  ].map(([k, v]) => (
                    <div key={k} className="mat-fields__item mat-fields__item--full">
                      <span className="mat-fields__label">{k}</span>
                      <span className="mat-fields__value">{v}</span>
                    </div>
                  ))}
                  <div className="mat-fields__item mat-fields__item--full">
                    <span className="mat-fields__label">文件标签</span>
                    <span className="tag-row" style={{ marginTop: 2 }}>
                      {detail.tags.length === 0 && <span className="mat-fields__value">无标签</span>}
                      {detail.tags.map((t) => (
                        <Tag key={t} tone={t.includes("待审核") || t.includes("复核") ? "warning" : "neutral"}>
                          {t}
                        </Tag>
                      ))}
                    </span>
                  </div>
                  {detail.note && (
                    <div className="mat-fields__item mat-fields__item--full">
                      <span className="mat-fields__label">备注</span>
                      <span className="mat-fields__value">{detail.note}</span>
                    </div>
                  )}
                </div>
                <div className="ws__ops" style={{ marginTop: 12, flexDirection: "column", alignItems: "stretch" }}>
                  <button className="btn" onClick={() => setPreview(detail)}>
                    <EyeIcon size={14} /> 预览文件
                  </button>
                  <button className="btn" onClick={() => setVersions(detail)}>
                    <HistoryIcon size={14} /> 版本记录（{detail.versions.length}）
                  </button>
                  <button className="btn" onClick={() => toast.info("下载：文件存储服务待接入")}>
                    <DownloadIcon size={14} /> 下载文件
                  </button>
                  <button className="btn" onClick={() => toast.info("关联到产品 / 项目：接口预留")}>
                    <TagIcon size={14} /> 关联对象
                  </button>
                </div>
                <NotWired text="详情中的版本、关联与下载均依赖后端文件服务。" />
              </>
            ) : (
              <>
                <div className="files__aside-head">
                  <span className="files__aside-title">文件详情</span>
                  <button className="btn btn--icon" onClick={() => setShowPanel(false)} aria-label="关闭详情面板">
                    <CloseIcon size={14} />
                  </button>
                </div>
                <EmptyMini text="未选择文件" desc="点击任意文件查看详情，双击文件夹进入下一层" />
              </>
            )}
          </aside>
        )}
      </div>

      <NotWired text="文件的上传、移动、复制、版本管理与全文检索均需文件存储服务，当前仅展示 UI 状态。" />

      {/* ================= 右键菜单 ================= */}
      {ctxMenu && ctxMenu.target && (
        <div className="ctx-menu" style={{ left: ctxMenu.x, top: ctxMenu.y }} onClick={(e) => e.stopPropagation()}>
          <button className="ctx-menu__item" onClick={() => { openDetail(ctxMenu.target!); setCtxMenu(null); }}>
            <EyeIcon size={14} /> 打开详情
          </button>
          <button className="ctx-menu__item" onClick={() => { setPreview(ctxMenu.target!); setCtxMenu(null); }}>
            <EyeIcon size={14} /> 预览
          </button>
          <button className="ctx-menu__item" onClick={() => { toast.info("下载：待接入"); setCtxMenu(null); }}>
            <DownloadIcon size={14} /> 下载
          </button>
          <div className="ctx-menu__sep" />
          <button className="ctx-menu__item" onClick={() => { setMoveOpen(true); setCtxMenu(null); }}>
            <MoveIcon size={14} /> 移动到
          </button>
          <button className="ctx-menu__item" onClick={() => { toast.info("复制：演示操作"); setCtxMenu(null); }}>
            <CopyIcon size={14} /> 复制到
          </button>
          <button className="ctx-menu__item" onClick={() => { setVersions(ctxMenu.target!); setCtxMenu(null); }}>
            <HistoryIcon size={14} /> 版本记录
          </button>
          <button
            className="ctx-menu__item"
            onClick={() => {
              setRenameTarget(ctxMenu.target!);
              setRenameValue(ctxMenu.target!.name);
              setCtxMenu(null);
            }}
          >
            <MoreIcon size={14} /> 重命名
          </button>
          <div className="ctx-menu__sep" />
          <button
            className="ctx-menu__item ctx-menu__item--danger"
            disabled={!canDestructive}
            onClick={() => {
              setConfirmDelete([ctxMenu.target!]);
              setCtxMenu(null);
            }}
          >
            <TrashIcon size={14} /> 删除
          </button>
        </div>
      )}

      {/* ================= 文件预览 ================= */}
      <Modal open={!!preview} title="文件预览" width={920} onClose={() => setPreview(null)}>
        {preview && (
          <div className="preview-shell">
            <div className="preview-shell__stage">
              <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <FileTypeBadge type={preview.type} size={30} />
                <span style={{ fontWeight: 500, wordBreak: "break-all" }}>{preview.name}</span>
              </div>
              <div className="preview-stage-box">
                {preview.type === "img" ? (
                  <div className="preview-imgbox" style={{ width: "100%", height: 260, background: "repeating-linear-gradient(45deg, var(--color-bg-page) 0 12px, var(--color-bg-secondary) 12px 24px)" }}>
                    <span style={{ color: "var(--color-text-tertiary)", fontSize: "var(--font-size-sm)" }}>
                      图片预览区 · 预览服务待接入
                    </span>
                  </div>
                ) : ["pdf", "docx", "xlsx", "pptx", "txt"].includes(preview.type) ? (
                  <div className="preview-doc">
                    {[100, 92, 96, 64, 88, 72, 94, 58, 80].map((w, i) => (
                      <span key={i} className="preview-doc__line" style={{ width: `${w}%` }} />
                    ))}
                    <span style={{ marginTop: 8, fontSize: "var(--font-size-xs)", color: "var(--color-text-tertiary)" }}>
                      文档预览占位 · 需接入文档转码/占位渲染服务
                    </span>
                  </div>
                ) : (
                  <div style={{ textAlign: "center", color: "var(--color-text-tertiary)" }}>
                    <AlertIcon size={22} />
                    <div style={{ fontSize: "var(--font-size-sm)", marginTop: 6 }}>
                      暂不支持在线预览该格式
                    </div>
                    <div style={{ fontSize: "var(--font-size-xs)" }}>可下载后使用本地软件打开</div>
                  </div>
                )}
              </div>
              <div className="ws__ops">
                <button className="btn" onClick={() => toast.info("下载：文件存储服务待接入")}>
                  <DownloadIcon size={14} /> 下载文件
                </button>
                <button className="btn" onClick={() => setVersions(preview)}>
                  <HistoryIcon size={14} /> 版本记录
                </button>
              </div>
            </div>
            <div className="preview-shell__side">
              <div className="mat-section__title">文件属性</div>
              <div className="mat-fields">
                {[
                  ["文件名称", preview.name],
                  ["文件类型", FILE_META[preview.type].label],
                  ["文件大小", preview.size],
                  ["当前版本", preview.version],
                  ["上传时间", preview.createdAt],
                  ["修改时间", preview.updatedAt],
                  ["修改人员", preview.owner],
                  ["所属产品", preview.productId ? productName(preview.productId) : "未关联"],
                  ["关联项目", preview.projectId ? projectName(preview.projectId) : "未关联"],
                  ["所在目录", folders.find((x) => x.id === preview.folderId)?.name ?? "—"],
                ].map(([k, v]) => (
                  <div key={k} className="mat-fields__item mat-fields__item--full">
                    <span className="mat-fields__label">{k}</span>
                    <span className="mat-fields__value">{v}</span>
                  </div>
                ))}
                <div className="mat-fields__item mat-fields__item--full">
                  <span className="mat-fields__label">标签</span>
                  <span className="tag-row" style={{ marginTop: 2 }}>
                    {preview.tags.map((t) => (
                      <Tag key={t}>{t}</Tag>
                    ))}
                  </span>
                </div>
                <div className="mat-fields__item mat-fields__item--full">
                  <span className="mat-fields__label">备注</span>
                  <span className="mat-fields__value">{preview.note || "—"}</span>
                </div>
              </div>
            </div>
          </div>
        )}
      </Modal>

      {/* ================= 版本历史 ================= */}
      <Drawer
        open={!!versions}
        title="文件版本历史"
        width={520}
        onClose={() => setVersions(null)}
        footer={
          <>
            <button className="btn" onClick={() => setVersions(null)}>
              关闭
            </button>
            <button className="btn btn--primary" onClick={() => toast.info("上传新版本：版本管理待接入")}>
              上传新版本
            </button>
          </>
        }
      >
        {versions && (
          <>
            <div className="rolebar" style={{ marginBottom: 12 }}>
              <strong>当前版本：</strong>
              <span>
                {versions.version}（{versions.updatedAt} · {versions.owner}）
              </span>
            </div>
            <div className="timeline">
              {versions.versions.map((v) => (
                <div key={v.version} className="timeline__item timeline__item--ok">
                  <div className="timeline__time">
                    {v.date} · {v.owner} · {v.size}
                  </div>
                  <div className="timeline__text">
                    {v.version} — {v.note}
                  </div>
                  <div style={{ display: "flex", gap: 6, marginTop: 4 }}>
                    <button className="btn btn--sm" onClick={() => toast.info(`查看旧版本 ${v.version}：待接入`)}>
                      查看旧版本
                    </button>
                    <button className="btn btn--sm" onClick={() => toast.info("版本对比：待接入")}>
                      与当前版本对比
                    </button>
                  </div>
                </div>
              ))}
            </div>
            <NotWired text="版本号生成、差异对比与回滚均由后端版本服务实现，本页面仅提供 UI 入口。" />
          </>
        )}
      </Drawer>

      {/* ================= 移动到 ================= */}
      <Modal
        open={moveOpen}
        title={`移动 ${selected.length} 个文件`}
        onClose={() => setMoveOpen(false)}
        onConfirm={() => {
          setMoveOpen(false);
          toast.success("演示环境未执行真实移动操作");
        }}
        confirmText="移动到此处"
      >
        <p style={{ margin: "0 0 10px", fontSize: "var(--font-size-sm)", color: "var(--color-text-secondary)" }}>
          选择目标文件夹。移动后文件所属的产品与项目关联保持不变。
        </p>
        <select className="select" style={{ width: "100%" }}>
          {folders.map((f) => (
            <option key={f.id}>{f.name}</option>
          ))}
        </select>
      </Modal>

      {/* ================= 重命名 ================= */}
      <Modal
        open={!!renameTarget}
        title="重命名文件"
        onClose={() => setRenameTarget(null)}
        onConfirm={() => {
          setRenameTarget(null);
          toast.success("演示环境未执行真实重命名");
        }}
        confirmText="保存"
      >
        <input className="input" style={{ width: "100%" }} value={renameValue} onChange={(e) => setRenameValue(e.target.value)} />
      </Modal>

      {/* ================= 删除确认 ================= */}
      <Modal
        open={!!confirmDelete}
        title="删除文件确认"
        danger
        confirmText="确认删除"
        onClose={() => setConfirmDelete(null)}
        onConfirm={() => {
          setConfirmDelete(null);
          setSelected([]);
          toast.warning("演示环境未执行真实删除操作");
        }}
      >
        <p style={{ margin: 0, fontSize: "var(--font-size-sm)", color: "var(--color-text-secondary)" }}>
          即将删除 {confirmDelete?.length ?? 0} 个文件。删除后文件将进入回收站并在保留期满后清理，关联的研发项目与试验结果不受影响。
        </p>
        <ul style={{ margin: "8px 0 0 18px", fontSize: "var(--font-size-xs)", color: "var(--color-text-tertiary)", maxHeight: 140, overflowY: "auto" }}>
          {(confirmDelete ?? []).map((f) => (
            <li key={f.id} style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
              {f.name}
            </li>
          ))}
        </ul>
      </Modal>

      {/* ================= 新建文件夹 ================= */}
      <Modal
        open={newFolderOpen}
        title="新建文件夹"
        onClose={() => setNewFolderOpen(false)}
        onConfirm={() => {
          const name = newFolderName.trim();
          if (!name) {
            toast.error("请填写文件夹名称");
            return;
          }
          setExtraFolders((prev) => [
            ...prev,
            { id: `NF-${Date.now()}`, name, parentId: currentFolder },
          ]);
          setNewFolderName("");
          setNewFolderOpen(false);
          toast.success("已在当前层级创建文件夹（演示环境，刷新后丢失）");
        }}
        confirmText="创建"
      >
        <p style={{ margin: "0 0 10px", fontSize: "var(--font-size-sm)", color: "var(--color-text-secondary)" }}>
          在「{folders.find((f) => f.id === currentFolder)?.name}」下新建子文件夹，层级不限。
        </p>
        <input
          className="input"
          style={{ width: "100%" }}
          placeholder="文件夹名称"
          value={newFolderName}
          onChange={(e) => setNewFolderName(e.target.value)}
        />
      </Modal>
    </div>
  );
}

/* ============================================================================
 * 目录树递归节点
 * ========================================================================== */
function TreeNodes({
  parentId,
  folders,
  expanded,
  currentFolder,
  onToggle,
  onSelect,
  depth,
}: {
  parentId: string;
  folders: { id: string; name: string; parentId: string | null }[];
  expanded: Record<string, boolean>;
  currentFolder: string;
  onToggle: (id: string) => void;
  onSelect: (id: string) => void;
  depth: number;
}) {
  const children = folders.filter((f) => f.parentId === parentId);
  if (children.length === 0) return null;
  return (
    <div className={depth > 0 ? "tree-children" : undefined}>
      {children.map((c) => {
        const kids = folders.filter((f) => f.parentId === c.id);
        const isOpen = expanded[c.id];
        const isActive = currentFolder === c.id;
        return (
          <div key={c.id}>
            <div
              className={`tree-item${isActive ? " tree-item--active" : ""}`}
              onClick={() => {
                onSelect(c.id);
                if (kids.length > 0) onToggle(c.id);
              }}
              style={{ paddingLeft: 8 + depth * 6 }}
            >
              <span
                className={
                  kids.length === 0
                    ? "tree-item__caret tree-item__caret--hidden"
                    : `tree-item__caret${isOpen ? "" : " tree-item__caret--collapsed"}`
                }
                onClick={(e) => {
                  e.stopPropagation();
                  onToggle(c.id);
                }}
              >
                <ChevronDownIcon size={13} />
              </span>
              {isOpen && kids.length > 0 ? (
                <FolderOpenIcon size={15} />
              ) : (
                <FolderIcon size={15} />
              )}
              <span className="tree-item__label" title={c.name}>
                {c.name}
              </span>
              <span className="tree-item__count">
                {FILES.filter((f) => f.folderId === c.id).length || ""}
              </span>
            </div>
            {isOpen && (
              <TreeNodes
                parentId={c.id}
                folders={folders}
                expanded={expanded}
                currentFolder={currentFolder}
                onToggle={onToggle}
                onSelect={onSelect}
                depth={depth + 1}
              />
            )}
          </div>
        );
      })}
    </div>
  );
}
