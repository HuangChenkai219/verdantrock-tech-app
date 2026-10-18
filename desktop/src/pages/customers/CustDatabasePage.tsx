import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Table, type Column } from "../../components/ui/Table";
import { Drawer } from "../../components/ui/Drawer";
import { Tabs } from "../../components/ui/Tabs";
import { Tag, type TagTone } from "../../components/ui/Tag";
import { Modal } from "../../components/ui/Modal";
import { toast } from "../../components/ui/Toast";
import {
  ExportIcon,
  MapPinIcon,
  PlusIcon,
  EditIcon,
  CheckIcon,
} from "../../components/ui/icons";
import {
  CATEGORIES,
  CONTACTS,
  COUNTRIES,
  CUST_STATUS_OPTIONS,
  CUST_STATUS_TONE,
  CUSTOMERS,
  DEMANDS,
  FOLLOWUPS,
  OPPORTUNITIES,
  OWNERS,
  PRODUCT_LINES,
  type Customer,
} from "../../mock/customers";

type CustCol = Column<Customer> & { required?: boolean };

/** 全部可展示列；required 列不可隐藏 */
const ALL_COLUMNS: CustCol[] = [
  { key: "id", title: "客户编号", width: 100, sortable: true, required: true },
  { key: "name", title: "企业名称", width: 200, sortable: true, required: true },
  { key: "country", title: "国家/地区", width: 90, sortable: true },
  { key: "city", title: "城市", width: 90 },
  { key: "category", title: "企业类别", width: 110 },
  { key: "contact", title: "主要联系人", width: 110 },
  { key: "phone", title: "联系电话", width: 130 },
  { key: "owner", title: "客户负责人", width: 90 },
  {
    key: "status",
    title: "客户状态",
    width: 90,
    render: (r) => <Tag tone={CUST_STATUS_TONE[r.status]}>{r.status}</Tag>,
  },
  { key: "lastFollow", title: "最近跟进", width: 100, sortable: true },
  { key: "nextFollow", title: "下次跟进", width: 100, sortable: true },
  { key: "createdAt", title: "创建时间", width: 100, sortable: true },
];

const ETEAMS_TONE: Record<Customer["eteamsSync"], TagTone> = {
  已同步: "success",
  待同步: "warning",
  同步失败: "danger",
  未接入: "neutral",
};

export default function CustDatabasePage() {
  const navigate = useNavigate();
  const [q, setQ] = useState("");
  const [country, setCountry] = useState("全部");
  const [category, setCategory] = useState("全部");
  const [status, setStatus] = useState("全部");
  const [owner, setOwner] = useState("全部");
  const [selected, setSelected] = useState<string[]>([]);
  const [hiddenCols, setHiddenCols] = useState<string[]>([]);
  const [active, setActive] = useState<Customer | null>(null);
  const [tab, setTab] = useState("basic");
  const [adding, setAdding] = useState(false);
  const [confirmExport, setConfirmExport] = useState(false);

  /* 新增客户表单 */
  const [form, setForm] = useState({ name: "", country: "新加坡", city: "", category: "混凝土搅拌站", contact: "", phone: "", owner: "张明" });

  const filtered = useMemo(
    () =>
      CUSTOMERS.filter((c) => {
        const kw = q.trim().toLowerCase();
        const hitQ =
          !kw ||
          c.name.toLowerCase().includes(kw) ||
          c.id.toLowerCase().includes(kw) ||
          c.contact.toLowerCase().includes(kw);
        return (
          hitQ &&
          (country === "全部" || c.country === country) &&
          (category === "全部" || c.category === category) &&
          (status === "全部" || c.status === status) &&
          (owner === "全部" || c.owner === owner)
        );
      }),
    [q, country, category, status, owner]
  );

  const columns = ALL_COLUMNS.filter((c) => c.required || !hiddenCols.includes(c.key));

  /** 新增客户重复检查（演示逻辑：按企业名称模糊匹配） */
  const dupMatches = useMemo(() => {
    const kw = form.name.trim().toLowerCase();
    if (kw.length < 3) return [];
    return CUSTOMERS.filter((c) => c.name.toLowerCase().includes(kw));
  }, [form.name]);

  const openDetail = (c: Customer) => {
    setActive(c);
    setTab("basic");
  };

  const handleAdd = () => {
    if (!form.name.trim()) {
      toast.error("请填写企业名称");
      return;
    }
    if (dupMatches.length > 0) {
      toast.warning("检测到相似客户，请确认不重复后再保存");
      return;
    }
    toast.success("客户已创建（演示环境，未写入数据库）");
    setAdding(false);
    setForm({ name: "", country: "新加坡", city: "", category: "混凝土搅拌站", contact: "", phone: "", owner: "张明" });
  };

  const custContacts = active ? CONTACTS.filter((c) => c.customerId === active.id) : [];
  const custDemands = active ? DEMANDS.filter((d) => d.customerId === active.id) : [];
  const custFollows = active ? FOLLOWUPS.filter((f) => f.customerId === active.id) : [];
  const custOpps = active ? OPPORTUNITIES.filter((o) => o.customerId === active.id) : [];

  return (
    <div className="page">
      <div className="page__header">
        <div>
          <div className="page__title">客户档案</div>
          <div className="page__subtitle">正式客户资料库 · 与线索采集模块的「转为客户」流程衔接（演示数据）</div>
        </div>
        <button className="btn btn--primary" onClick={() => setAdding(true)}>
          <PlusIcon size={14} /> 新增客户
        </button>
      </div>

      {/* 工具栏 */}
      <div className="card">
        <div className="toolbar">
          <span style={{ position: "relative" }}>
            <input
              className="input input--search"
              placeholder="搜索企业名称 / 编号 / 联系人"
              value={q}
              onChange={(e) => setQ(e.target.value)}
            />
          </span>
          <select className="select" value={country} onChange={(e) => setCountry(e.target.value)}>
            {COUNTRIES.map((c) => <option key={c}>{c}</option>)}
          </select>
          <select className="select" value={category} onChange={(e) => setCategory(e.target.value)}>
            {CATEGORIES.map((c) => <option key={c}>{c}</option>)}
          </select>
          <select className="select" value={status} onChange={(e) => setStatus(e.target.value)}>
            {CUST_STATUS_OPTIONS.map((c) => <option key={c}>{c}</option>)}
          </select>
          <select className="select" value={owner} onChange={(e) => setOwner(e.target.value)}>
            {OWNERS.map((c) => <option key={c}>{c}</option>)}
          </select>
          <button className="btn" onClick={() => toast.info("高级筛选：接口预留，待接入后端查询")}>
            高级筛选
          </button>
          <span className="toolbar__spacer" />
          <details className="col-toggle" style={{ position: "relative" }}>
            <summary className="btn" style={{ cursor: "pointer", userSelect: "none" }}>显示列</summary>
            <div
              className="card"
              style={{ position: "absolute", right: 0, top: "110%", zIndex: 20, width: 160, padding: 8 }}
            >
              {ALL_COLUMNS.filter((c) => !c.required).map((c) => (
                <label
                  key={c.key}
                  style={{ display: "flex", gap: 6, alignItems: "center", fontSize: "var(--font-size-sm)", padding: "3px 0" }}
                >
                  <input
                    type="checkbox"
                    checked={!hiddenCols.includes(c.key)}
                    onChange={(e) =>
                      setHiddenCols((s) =>
                        e.target.checked ? s.filter((k) => k !== c.key) : [...s, c.key]
                      )
                    }
                  />
                  {c.title}
                </label>
              ))}
            </div>
          </details>
          <button className="btn" onClick={() => toast.info("批量导入：接口预留（复用现有文件存储机制）")}>
            导入
          </button>
          <button className="btn" onClick={() => setConfirmExport(true)}>
            <ExportIcon size={14} /> 导出
          </button>
          <button
            className="btn"
            disabled={selected.length === 0}
            onClick={() => toast.info(`批量分配负责人（已选 ${selected.length} 条）：演示操作`)}
          >
            批量分配
          </button>
        </div>
      </div>

      {/* 数据表格 */}
      <div className="card" style={{ padding: 0 }}>
        <Table<Customer>
          columns={columns}
          data={filtered}
          rowKey={(r) => r.id}
          selectable
          selectedKeys={selected}
          onSelectionChange={setSelected}
          onRowClick={openDetail}
          pageSize={10}
          resizable
          emptyTitle="没有匹配的客户"
          emptyDesc="调整筛选条件，或点击右上角「新增客户」创建档案"
        />
      </div>

      {/* ===== 客户详情抽屉 ===== */}
      <Drawer
        open={!!active}
        title={
          <span style={{ display: "flex", alignItems: "center", gap: 8 }}>
            {active?.name}
            {active && <Tag tone={CUST_STATUS_TONE[active.status]}>{active.status}</Tag>}
          </span>
        }
        width={560}
        onClose={() => setActive(null)}
        footer={
          <>
            <button className="btn" onClick={() => toast.info("编辑资料：演示环境未持久化")}>
              <EditIcon size={14} /> 编辑
            </button>
            <button className="btn btn--primary" onClick={() => { setActive(null); navigate("/customers/follow"); }}>
              新增跟进
            </button>
          </>
        }
      >
        {active && (
          <>
            <Tabs
              items={[
                { key: "basic", label: "基本信息" },
                { key: "contacts", label: `联系人（${custContacts.length}）` },
                { key: "demands", label: "产品需求" },
                { key: "follows", label: `跟进记录（${custFollows.length}）` },
                { key: "opps", label: `商机（${custOpps.length}）` },
                { key: "map", label: "地图位置" },
              ]}
              activeKey={tab}
              onChange={setTab}
            />
            <div style={{ marginTop: 14 }}>
              {tab === "basic" && (
                <>
                  {active.source === "线索采集转化" && (
                    <div className="lead-banner">
                      <CheckIcon size={14} />
                      由线索采集转化 · 原始线索 {active.leadId} · 验证状态：{active.leadVerified}
                    </div>
                  )}
                  <div className="field-grid">
                    {[
                      ["客户编号", active.id],
                      ["企业名称", active.name],
                      ["国家 / 地区", active.country],
                      ["城市", active.city],
                      ["企业类别", active.category],
                      ["公司网站", active.website],
                      ["联系电话", active.phone],
                      ["数据来源", active.source],
                      ["客户负责人", active.owner],
                      ["创建时间", active.createdAt],
                    ].map(([k, v]) => (
                      <div key={k} className="field-grid__item">
                        <span className="field-grid__label">{k}</span>
                        <span className="field-grid__value">{v}</span>
                      </div>
                    ))}
                    <div className="field-grid__item field-grid__item--full">
                      <span className="field-grid__label">企业地址</span>
                      <span className="field-grid__value">{active.address}</span>
                    </div>
                  </div>
                  <div className="drawer-section" style={{ marginTop: 16 }}>
                    <div className="drawer-section__title">E-teams 同步</div>
                    <div className="field-grid">
                      <div className="field-grid__item">
                        <span className="field-grid__label">外部系统编号</span>
                        <span className="field-grid__value">{active.eteamsId ?? "—"}</span>
                      </div>
                      <div className="field-grid__item">
                        <span className="field-grid__label">同步状态</span>
                        <span className="field-grid__value">
                          <Tag tone={ETEAMS_TONE[active.eteamsSync]}>{active.eteamsSync}</Tag>
                        </span>
                      </div>
                      <div className="field-grid__item">
                        <span className="field-grid__label">最近同步时间</span>
                        <span className="field-grid__value">{active.eteamsTime ?? "—"}</span>
                      </div>
                      <div className="field-grid__item">
                        <span className="field-grid__label">操作</span>
                        <span className="field-grid__value">
                          {active.eteamsSync === "同步失败" || active.eteamsSync === "待同步" ? (
                            <button
                              className="btn"
                              style={{ padding: "2px 10px", fontSize: "var(--font-size-xs)" }}
                              onClick={() => toast.warning("手动重新同步：接口未接入，未执行真实同步")}
                            >
                              重新同步
                            </button>
                          ) : (
                            <span style={{ color: "var(--color-text-tertiary)" }}>—</span>
                          )}
                        </span>
                      </div>
                    </div>
                    {active.eteamsSync === "同步失败" && (
                      <div className="analysis-note" style={{ color: "var(--color-danger)" }}>
                        失败原因（演示）：E-teams 接口返回字段校验失败。同步规则与字段映射沿用现有采集流程配置，未做修改。
                      </div>
                    )}
                  </div>
                </>
              )}

              {tab === "contacts" && (
                <>
                  {custContacts.map((c) => (
                    <div key={c.id} className="cust-item">
                      <div className="cust-item__head">
                        <span className="cust-item__name">
                          {c.name}
                          {c.primary && <Tag tone="primary">主要联系人</Tag>}
                        </span>
                        <span className="cust-item__ops">
                          {!c.primary && (
                            <button className="btn btn--icon" title="设为主要联系人" onClick={() => toast.success("已设为主要联系人（演示）")}>
                              <CheckIcon size={14} />
                            </button>
                          )}
                          <button className="btn btn--icon" title="编辑" onClick={() => toast.info("编辑联系人：演示")}>
                            <EditIcon size={14} />
                          </button>
                        </span>
                      </div>
                      <span className="cust-item__line">{c.title} · {c.dept}</span>
                      <span className="cust-item__line">{c.phone} · {c.email}</span>
                      {c.note && <span className="cust-item__line">备注:{c.note}</span>}
                    </div>
                  ))}
                  {custContacts.length === 0 && (
                    <div className="empty">
                      <div className="empty__title">暂无联系人</div>
                      <div className="empty__desc">点击下方按钮为该客户添加联系人</div>
                    </div>
                  )}
                  <button className="btn" onClick={() => toast.info("新增联系人：演示表单待接入")}>
                    <PlusIcon size={14} /> 新增联系人
                  </button>
                </>
              )}

              {tab === "demands" && (
                <>
                  {custDemands.map((d) => (
                    <div key={d.id} className="cust-item">
                      <div className="cust-item__head">
                        <span className="cust-item__name">{d.product}</span>
                        <Tag tone="running">{d.volume}</Tag>
                      </div>
                      <span className="cust-item__line">采购周期:{d.cycle} · 目标价格:{d.targetPrice}</span>
                      <span className="cust-item__line">技术要求:{d.requirements}</span>
                      <span className="cust-item__line">现有设备:{d.equipment}</span>
                      {d.note && <span className="cust-item__line">备注:{d.note}</span>}
                    </div>
                  ))}
                  {custDemands.length === 0 && (
                    <div className="empty">
                      <div className="empty__title">暂无产品需求记录</div>
                      <div className="empty__desc">可记录客户对低碳胶凝材料产品的采购意向</div>
                    </div>
                  )}
                  <button className="btn" onClick={() => toast.info(`可登记产品线:${PRODUCT_LINES.join(" / ")}`)}>
                    <PlusIcon size={14} /> 登记产品需求
                  </button>
                </>
              )}

              {tab === "follows" && (
                <div className="timeline">
                  {custFollows.length === 0 && <div className="empty__desc">暂无跟进记录</div>}
                  {custFollows.map((f) => (
                    <div key={f.id} className={`timeline__item ${f.done ? "timeline__item--ok" : "timeline__item--warn"}`}>
                      <div className="timeline__time">{f.date} · {f.method} · {f.owner}</div>
                      <div className="timeline__text">{f.content}</div>
                      {f.feedback && <div className="activity-item__sub">客户反馈:{f.feedback}</div>}
                      {f.nextPlan && <div className="activity-item__sub">下一步:{f.nextPlan}（{f.nextDate}）</div>}
                    </div>
                  ))}
                </div>
              )}

              {tab === "opps" && (
                <>
                  {custOpps.map((o) => (
                    <div key={o.id} className="cust-item" style={{ cursor: "pointer" }} onClick={() => { setActive(null); navigate("/customers/opps"); }}>
                      <div className="cust-item__head">
                        <span className="cust-item__name">{o.name}</span>
                        <Tag tone={o.stage === "成交/关闭" ? "success" : "running"}>{o.stage}</Tag>
                      </div>
                      <span className="cust-item__line">{o.product} · {o.volume}</span>
                      <span className="cust-item__line">
                        预计金额:{o.amount} {o.currency}（预估口径，非实际收入） · 负责人:{o.owner}
                      </span>
                    </div>
                  ))}
                  {custOpps.length === 0 && <div className="empty__desc">暂无关联商机</div>}
                </>
              )}

              {tab === "map" && (
                <>
                  <div className="map-placeholder">
                    <MapPinIcon size={22} className="pin" />
                    <span>{active.address}</span>
                    <span>地图服务待接入合规数据源 · 未验证坐标不生成定位</span>
                  </div>
                  <button
                    className="btn"
                    style={{ marginTop: 10 }}
                    onClick={() =>
                      window.open(`https://www.google.com/maps/search/${encodeURIComponent(active.address)}`, "_blank")
                    }
                  >
                    在外部地图中查看
                  </button>
                </>
              )}
            </div>
          </>
        )}
      </Drawer>

      {/* ===== 新增客户抽屉 ===== */}
      <Drawer
        open={adding}
        title="新增客户"
        width={480}
        onClose={() => setAdding(false)}
        footer={
          <>
            <button className="btn" onClick={() => setAdding(false)}>取消</button>
            <button className="btn btn--primary" onClick={handleAdd}>保存客户</button>
          </>
        }
      >
        <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          <div className="analysis-note">
            只需填写必要字段，其余资料可后续完善。保存前自动检查相似客户，避免重复建档。
          </div>
          <label className="field-grid__item">
            <span className="field-grid__label">企业名称 *</span>
            <input className="input" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="输入完整企业名称" />
          </label>
          {dupMatches.length > 0 && (
            <div className="source-card__error">
              检测到 {dupMatches.length} 个相似客户:{dupMatches.map((d) => `${d.name}（${d.id}）`).join("、")}。
              如为同一企业，请改为在现有档案上更新。
            </div>
          )}
          <div className="field-grid">
            <label className="field-grid__item">
              <span className="field-grid__label">国家/地区 *</span>
              <select className="select" value={form.country} onChange={(e) => setForm({ ...form, country: e.target.value })}>
                {COUNTRIES.filter((c) => c !== "全部").map((c) => <option key={c}>{c}</option>)}
              </select>
            </label>
            <label className="field-grid__item">
              <span className="field-grid__label">城市</span>
              <input className="input" value={form.city} onChange={(e) => setForm({ ...form, city: e.target.value })} />
            </label>
            <label className="field-grid__item">
              <span className="field-grid__label">企业类别</span>
              <select className="select" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
                {CATEGORIES.filter((c) => c !== "全部").map((c) => <option key={c}>{c}</option>)}
              </select>
            </label>
            <label className="field-grid__item">
              <span className="field-grid__label">客户负责人 *</span>
              <select className="select" value={form.owner} onChange={(e) => setForm({ ...form, owner: e.target.value })}>
                {OWNERS.filter((c) => c !== "全部").map((c) => <option key={c}>{c}</option>)}
              </select>
            </label>
            <label className="field-grid__item">
              <span className="field-grid__label">主要联系人</span>
              <input className="input" value={form.contact} onChange={(e) => setForm({ ...form, contact: e.target.value })} />
            </label>
            <label className="field-grid__item">
              <span className="field-grid__label">联系电话</span>
              <input className="input" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
            </label>
          </div>
          <div className="analysis-note">
            线索转化入口：通过复核的线索请在线索数据库使用「转为客户」，将自动保留来源与验证记录；此处为手动建档。
          </div>
        </div>
      </Drawer>

      {/* 导出确认 */}
      <Modal
        open={confirmExport}
        title="导出客户数据"
        onClose={() => setConfirmExport(false)}
        onConfirm={() => {
          setConfirmExport(false);
          toast.success(`已导出 ${filtered.length} 条客户数据（演示环境，未生成真实文件）`);
        }}
        confirmText="确认导出"
      >
        <p style={{ margin: 0, fontSize: "var(--font-size-sm)", color: "var(--color-text-secondary)" }}>
          将按当前筛选条件导出 {filtered.length} 条客户档案。客户数据属企业敏感信息，批量导出需管理员权限（实际权限由后端校验）。
        </p>
      </Modal>
    </div>
  );
}
