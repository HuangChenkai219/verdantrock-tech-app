import { useMemo, useState } from "react";
export { default } from "../../api/ConnectedDatabasePage";
import { Tag, type TagTone } from "../../components/ui/Tag";
import { Table, type Column } from "../../components/ui/Table";
import { Drawer } from "../../components/ui/Drawer";
import { Tabs } from "../../components/ui/Tabs";
import { toast } from "../../components/ui/Toast";
import { CheckIcon, ExportIcon, MapPinIcon, SearchIcon } from "../../components/ui/icons";
import {
  LEAD_CATEGORIES,
  LEAD_COUNTRIES,
  LEAD_SOURCES,
  MOCK_LEADS,
  REVIEW_TEXT,
  SYNC_TEXT,
  VERIFY_TEXT,
  type Lead,
  type ReviewStatus,
  type SyncStatus,
  type VerifyStatus,
} from "../../mock/leads";

const VERIFY_TONE: Record<VerifyStatus, TagTone> = {
  verified: "success",
  multi: "primary",
  pending: "neutral",
  failed: "danger",
};
const REVIEW_TONE: Record<ReviewStatus, TagTone> = {
  pending: "warning",
  confirmed: "success",
  flagged: "danger",
};
const SYNC_TONE: Record<SyncStatus, TagTone> = {
  synced: "success",
  waiting: "neutral",
  failed: "danger",
};

const ALL_COLUMNS = [
  { key: "name", label: "企业名称" },
  { key: "country", label: "国家" },
  { key: "region", label: "省份/城市" },
  { key: "category", label: "企业类别" },
  { key: "address", label: "企业地址" },
  { key: "phone", label: "联系电话" },
  { key: "website", label: "企业网站" },
  { key: "source", label: "数据来源" },
  { key: "verifyStatus", label: "验证状态" },
  { key: "reviewStatus", label: "复核状态" },
  { key: "syncStatus", label: "E-teams 同步" },
];

/** 线索数据库：核心页面，密集表格 + 右侧企业详情面板 */
export function DemoDatabasePage() {
  const [leads, setLeads] = useState<Lead[]>(MOCK_LEADS);
  const [keyword, setKeyword] = useState("");
  const [country, setCountry] = useState("全部国家");
  const [category, setCategory] = useState("全部类别");
  const [source, setSource] = useState("全部来源");
  const [verify, setVerify] = useState("全部验证状态");
  const [dedup, setDedup] = useState("全部去重状态");
  const [selected, setSelected] = useState<string[]>([]);
  const [visibleCols, setVisibleCols] = useState<string[]>(ALL_COLUMNS.map((c) => c.key));
  const [colMenuOpen, setColMenuOpen] = useState(false);
  const [current, setCurrent] = useState<Lead | null>(null);
  const [drawerTab, setDrawerTab] = useState("basic");

  const filtered = useMemo(
    () =>
      leads.filter(
        (l) =>
          (!keyword || l.name.toLowerCase().includes(keyword.toLowerCase())) &&
          (country === "全部国家" || l.country === country) &&
          (category === "全部类别" || l.category === category) &&
          (source === "全部来源" || l.source === source) &&
          (verify === "全部验证状态" || VERIFY_TEXT[l.verifyStatus] === verify) &&
          (dedup === "全部去重状态" || (dedup === "存在相似企业") === l.name.includes("Concrete"))
      ),
    [leads, keyword, country, category, source, verify, dedup]
  );

  const setReview = (id: string, status: ReviewStatus) => {
    setLeads((ls) => ls.map((l) => (l.id === id ? { ...l, reviewStatus: status } : l)));
    setCurrent((c) => (c && c.id === id ? { ...c, reviewStatus: status } : c));
    toast.success(`复核结果已记录：${REVIEW_TEXT[status]}（演示）`);
  };

  const toggleCol = (key: string) => {
    setVisibleCols((cols) =>
      cols.includes(key) ? cols.filter((k) => k !== key) : [...cols, key]
    );
  };

  const allColumns: Column<Lead>[] = [
    {
      key: "name",
      title: "企业名称",
      width: 240,
      sortable: true,
      render: (l) => <span className="link">{l.name}</span>,
    },
    { key: "country", title: "国家", width: 90, sortable: true },
    { key: "region", title: "省份/城市", width: 100 },
    { key: "category", title: "企业类别", width: 110, sortable: true },
    { key: "address", title: "企业地址", width: 240 },
    { key: "phone", title: "联系电话", width: 140 },
    {
      key: "website",
      title: "企业网站",
      width: 180,
      render: (l) =>
        l.website === "—" ? (
          "—"
        ) : (
          <a href={l.website} target="_blank" rel="noreferrer" onClick={(e) => e.stopPropagation()}>
            {l.website.replace("https://", "")}
          </a>
        ),
    },
    { key: "source", title: "数据来源", width: 160 },
    {
      key: "verifyStatus",
      title: "验证状态",
      width: 96,
      render: (l) => <Tag tone={VERIFY_TONE[l.verifyStatus]}>{VERIFY_TEXT[l.verifyStatus]}</Tag>,
    },
    {
      key: "reviewStatus",
      title: "复核状态",
      width: 96,
      render: (l) => <Tag tone={REVIEW_TONE[l.reviewStatus]}>{REVIEW_TEXT[l.reviewStatus]}</Tag>,
    },
    {
      key: "syncStatus",
      title: "E-teams 同步",
      width: 106,
      render: (l) => <Tag tone={SYNC_TONE[l.syncStatus]}>{SYNC_TEXT[l.syncStatus]}</Tag>,
    },
  ];
  const columns = allColumns.filter((c) => visibleCols.includes(c.key));

  return (
    <div className="page">
      <header className="page__header">
        <div>
          <div className="page__title">线索数据库</div>
          <div className="page__subtitle">共 {filtered.length} 条企业线索（演示数据）</div>
        </div>
        <button
          className="btn"
          onClick={() => toast.success(`已导出 ${selected.length || filtered.length} 条线索（演示）`)}
        >
          <ExportIcon size={14} /> 导出数据
        </button>
      </header>

      {/* 工具栏 */}
      <div className="toolbar">
        <div style={{ position: "relative" }}>
          <input
            className="input input--search"
            style={{ paddingLeft: 30 }}
            placeholder="搜索企业名称"
            value={keyword}
            onChange={(e) => setKeyword(e.target.value)}
          />
          <span style={{ position: "absolute", left: 9, top: 7, color: "var(--color-text-tertiary)" }}>
            <SearchIcon size={14} />
          </span>
        </div>
        <select className="select" value={country} onChange={(e) => setCountry(e.target.value)}>
          {["全部国家", ...LEAD_COUNTRIES].map((c) => <option key={c}>{c}</option>)}
        </select>
        <select className="select" value={category} onChange={(e) => setCategory(e.target.value)}>
          {["全部类别", ...LEAD_CATEGORIES].map((c) => <option key={c}>{c}</option>)}
        </select>
        <select className="select" value={source} onChange={(e) => setSource(e.target.value)}>
          {["全部来源", ...LEAD_SOURCES].map((s) => <option key={s}>{s}</option>)}
        </select>
        <select className="select" value={verify} onChange={(e) => setVerify(e.target.value)}>
          {["全部验证状态", "已验证", "多源匹配", "待验证", "验证失败"].map((s) => <option key={s}>{s}</option>)}
        </select>
        <select className="select" value={dedup} onChange={(e) => setDedup(e.target.value)}>
          {["全部去重状态", "存在相似企业", "无相似企业"].map((s) => <option key={s}>{s}</option>)}
        </select>
        <div style={{ position: "relative" }}>
          <button className="btn" onClick={() => setColMenuOpen(!colMenuOpen)}>
            显示列
          </button>
          {colMenuOpen && (
            <div
              style={{
                position: "absolute", top: 34, left: 0, zIndex: 20, minWidth: 140,
                background: "var(--color-bg-white)", border: "1px solid var(--color-border)",
                borderRadius: "var(--radius-md)", boxShadow: "var(--shadow-popup)", padding: 8,
                display: "flex", flexDirection: "column", gap: 6, fontSize: "var(--font-size-sm)",
              }}
            >
              {ALL_COLUMNS.map((c) => (
                <label key={c.key} style={{ display: "flex", gap: 6, alignItems: "center", cursor: "pointer" }}>
                  <input type="checkbox" checked={visibleCols.includes(c.key)} onChange={() => toggleCol(c.key)} />
                  {c.label}
                </label>
              ))}
            </div>
          )}
        </div>
        <span className="toolbar__spacer" />
        <button
          className="btn"
          onClick={() => {
            if (selected.length === 0) return toast.warning("请先勾选线索");
            selected.forEach((id) => setReview(id, "confirmed"));
            setSelected([]);
          }}
        >
          批量确认有效
        </button>
        <span className="toolbar__meta">已选 {selected.length} 项</span>
      </div>

      <Table
        columns={columns}
        data={filtered}
        rowKey={(l) => l.id}
        selectable
        selectedKeys={selected}
        onSelectionChange={setSelected}
        onRowClick={(l) => {
          setCurrent(l);
          setDrawerTab("basic");
        }}
        pageSize={12}
        resizable
        emptyTitle="没有匹配的企业线索"
        emptyDesc="调整筛选条件，或等待下一轮采集"
      />

      {/* 企业详情抽屉 */}
      <Drawer
        open={!!current}
        title={current?.name ?? ""}
        width={560}
        onClose={() => setCurrent(null)}
        footer={
          current && (
            <button className="btn btn--primary" onClick={() => toast.success("已同步至 E-teams（演示）")}>
              同步到 E-teams
            </button>
          )
        }
      >
        {current && (
          <>
            <Tabs
              items={[
                { key: "basic", label: "基本资料" },
                { key: "verify", label: "来源验证" },
                { key: "map", label: "地图位置" },
                { key: "dedup", label: "去重记录" },
                { key: "review", label: "审核记录" },
              ]}
              activeKey={drawerTab}
              onChange={setDrawerTab}
            />
            <div style={{ paddingTop: 16 }}>
              {drawerTab === "basic" && (
                <>
                  <dl className="kv">
                    <dt>线索编号</dt><dd>{current.id}</dd>
                    <dt>企业名称</dt><dd>{current.name}</dd>
                    <dt>国家/地区</dt><dd>{current.country} · {current.region}</dd>
                    <dt>企业类别</dt><dd>{current.category}</dd>
                    <dt>企业地址</dt><dd>{current.address}</dd>
                    <dt>联系电话</dt><dd>{current.phone}</dd>
                    <dt>企业网站</dt>
                    <dd>
                      {current.website === "—" ? "—" : (
                        <a className="link" href={current.website} target="_blank" rel="noreferrer">{current.website}</a>
                      )}
                    </dd>
                    <dt>数据来源</dt><dd>{current.source}</dd>
                    <dt>验证状态</dt><dd><Tag tone={VERIFY_TONE[current.verifyStatus]}>{VERIFY_TEXT[current.verifyStatus]}</Tag></dd>
                    <dt>同步状态</dt><dd><Tag tone={SYNC_TONE[current.syncStatus]}>{SYNC_TEXT[current.syncStatus]}</Tag></dd>
                  </dl>
                  <div className="drawer-section" style={{ marginTop: 16 }}>
                    <div className="drawer-section__title">人工复核</div>
                    <div className="review-actions">
                      <button className="btn btn--primary btn--sm" onClick={() => setReview(current.id, "confirmed")}>
                        <CheckIcon size={13} /> 确认有效
                      </button>
                      <button className="btn btn--sm" onClick={() => setReview(current.id, "flagged")}>
                        标记异常
                      </button>
                      <button className="btn btn--sm" onClick={() => setReview(current.id, "pending")}>
                        保留待复核
                      </button>
                      <Tag tone={REVIEW_TONE[current.reviewStatus]}>当前：{REVIEW_TEXT[current.reviewStatus]}</Tag>
                    </div>
                  </div>
                </>
              )}
              {drawerTab === "verify" && (
                <div className="drawer-section">
                  <div className="drawer-section__title">多源交叉验证</div>
                  <div className="timeline">
                    <div className="timeline__item timeline__item--ok">
                      <div className="timeline__time">来源 1 · Google Places</div>
                      <div className="timeline__text">名称、地址、电话一致（相似度 0.97）</div>
                    </div>
                    {current.source.includes("+") || current.verifyStatus === "multi" ? (
                      <div className="timeline__item timeline__item--ok">
                        <div className="timeline__time">来源 2 · {current.source.includes("ACRA") ? "ACRA 企业登记" : "Overture Maps"}</div>
                        <div className="timeline__text">注册名称匹配，交叉验证通过</div>
                      </div>
                    ) : (
                      <div className="timeline__item timeline__item--warn">
                        <div className="timeline__time">来源 2 · 企业登记源</div>
                        <div className="timeline__text">未找到匹配登记记录，建议人工复核</div>
                      </div>
                    )}
                    <div className="timeline__item timeline__item--ok">
                      <div className="timeline__time">网站可达性检查</div>
                      <div className="timeline__text">{current.website === "—" ? "未提供网站" : "HTTP 200 · 域名与企业名称匹配"}</div>
                    </div>
                  </div>
                </div>
              )}
              {drawerTab === "map" && (
                <div className="drawer-section">
                  <div className="map-placeholder">
                    <MapPinIcon size={28} className="pin" />
                    <span>{current.address}</span>
                    <span>地图视图占位 · 接入合规地图服务后展示企业位置</span>
                  </div>
                </div>
              )}
              {drawerTab === "dedup" && (
                <div className="drawer-section">
                  <div className="drawer-section__title">相似企业</div>
                  {current.name.includes("Concrete") ? (
                    <div className="timeline">
                      <div className="timeline__item timeline__item--warn">
                        <div className="timeline__time">相似度 0.91 · 名称模糊匹配</div>
                        <div className="timeline__text">{current.name.replace("Pte Ltd", "Pte. Ltd.")}（疑似同一家）</div>
                      </div>
                      <div className="timeline__item timeline__item--ok">
                        <div className="timeline__time">去重状态</div>
                        <div className="timeline__text">未合并 · 等待人工确认是否为同一企业</div>
                      </div>
                    </div>
                  ) : (
                    <div className="empty">
                      <div className="empty__title">未发现相似企业</div>
                      <div className="empty__desc">按名称 / 电话 / 地址三重规则比对</div>
                    </div>
                  )}
                </div>
              )}
              {drawerTab === "review" && (
                <div className="drawer-section">
                  <div className="drawer-section__title">操作历史</div>
                  <div className="timeline">
                    <div className="timeline__item">
                      <div className="timeline__time">2026-10-15 09:12 · 系统</div>
                      <div className="timeline__text">线索入库（批次 B20261015-SG-01）</div>
                    </div>
                    <div className="timeline__item timeline__item--ok">
                      <div className="timeline__time">2026-10-15 09:13 · 系统</div>
                      <div className="timeline__text">自动验证完成：{VERIFY_TEXT[current.verifyStatus]}</div>
                    </div>
                    <div className="timeline__item timeline__item--warn">
                      <div className="timeline__time">当前 · 人工复核</div>
                      <div className="timeline__text">{REVIEW_TEXT[current.reviewStatus]}</div>
                    </div>
                  </div>
                </div>
              )}
            </div>
          </>
        )}
      </Drawer>
    </div>
  );
}
