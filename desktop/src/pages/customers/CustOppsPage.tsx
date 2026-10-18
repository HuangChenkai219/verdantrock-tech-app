import { useMemo, useState } from "react";
import { Table, type Column } from "../../components/ui/Table";
import { Drawer } from "../../components/ui/Drawer";
import { Tag, type TagTone } from "../../components/ui/Tag";
import { Modal } from "../../components/ui/Modal";
import { toast } from "../../components/ui/Toast";
import { KanbanIcon, ListIcon, PlusIcon } from "../../components/ui/icons";
import { CUSTOMERS, OPPORTUNITIES, OPP_STAGES, PRODUCT_LINES, type Opportunity, type OppStage } from "../../mock/customers";

const STAGE_TONE: Record<OppStage, TagTone> = {
  初步接洽: "neutral",
  需求确认: "running",
  样品测试: "warning",
  商务报价: "warning",
  商务谈判: "primary",
  "成交/关闭": "success",
};

export default function CustOppsPage() {
  const [view, setView] = useState<"kanban" | "table">("kanban");
  const [opps, setOpps] = useState<Opportunity[]>(OPPORTUNITIES);
  const [active, setActive] = useState<Opportunity | null>(null);
  const [adding, setAdding] = useState(false);
  const [confirmStage, setConfirmStage] = useState<{ id: string; to: OppStage } | null>(null);
  const [form, setForm] = useState({
    name: "",
    customerId: CUSTOMERS[0].id,
    product: PRODUCT_LINES[0] as string,
    volume: "",
    amount: "",
    owner: "张明",
    expectedDate: "",
  });

  /** 阶段变更：更新状态（演示环境为内存状态，接入后由后端持久化并校验权限） */
  const applyStage = (id: string, to: OppStage) => {
    setOpps((s) => s.map((o) => (o.id === id ? { ...o, stage: to } : o)));
    setActive((a) => (a && a.id === id ? { ...a, stage: to } : a));
    setConfirmStage(null);
    toast.success(`商机阶段已更新为「${to}」（演示环境）`);
  };

  const handleAdd = () => {
    if (!form.name.trim()) {
      toast.error("请填写商机名称");
      return;
    }
    const cust = CUSTOMERS.find((c) => c.id === form.customerId)!;
    const opp: Opportunity = {
      id: `OP-2026-0${12 + opps.length}`,
      name: form.name,
      customerId: cust.id,
      customerName: cust.name,
      product: form.product,
      spec: "待确认",
      volume: form.volume || "待评估",
      amount: Number(form.amount) || 0,
      currency: "SGD 万元",
      owner: form.owner,
      stage: "初步接洽",
      expectedDate: form.expectedDate || "待定",
      quotes: [],
      sampleProgress: "—",
      note: "演示环境新建，未持久化",
    };
    setOpps((s) => [opp, ...s]);
    setAdding(false);
    setForm({ name: "", customerId: CUSTOMERS[0].id, product: PRODUCT_LINES[0], volume: "", amount: "", owner: "张明", expectedDate: "" });
    toast.success("商机已创建（演示环境，未写入数据库）");
  };

  const columns: Column<Opportunity>[] = [
    { key: "id", title: "商机编号", width: 105, sortable: true },
    { key: "name", title: "商机名称", width: 220, sortable: true },
    { key: "customerName", title: "客户名称", width: 170 },
    { key: "product", title: "意向产品", width: 140 },
    { key: "volume", title: "预计采购量", width: 110 },
    { key: "amount", title: "预计金额（万元）", width: 120, sortable: true, align: "right" },
    { key: "owner", title: "负责人", width: 80 },
    {
      key: "stage",
      title: "当前阶段",
      width: 100,
      render: (r) => <Tag tone={STAGE_TONE[r.stage]}>{r.stage}</Tag>,
    },
    { key: "expectedDate", title: "预计成交日期", width: 110, sortable: true },
  ];

  const openAmount = useMemo(
    () => opps.filter((o) => o.stage !== "成交/关闭").reduce((sum, o) => sum + o.amount, 0),
    [opps]
  );

  return (
    <div className="page">
      <div className="page__header">
        <div>
          <div className="page__title">商机管理</div>
          <div className="page__subtitle">
            进行中商机 {opps.filter((o) => o.stage !== "成交/关闭").length} 个 · 预计金额合计{" "}
            {openAmount.toLocaleString("zh-CN")} 万元（预估口径，不代表实际销售收入）· 演示数据
          </div>
        </div>
        <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
          <div className="view-switch">
            <button
              className={`view-switch__btn${view === "kanban" ? " view-switch__btn--active" : ""}`}
              onClick={() => setView("kanban")}
            >
              <KanbanIcon size={14} /> 看板视图
            </button>
            <button
              className={`view-switch__btn${view === "table" ? " view-switch__btn--active" : ""}`}
              onClick={() => setView("table")}
            >
              <ListIcon size={14} /> 表格视图
            </button>
          </div>
          <button className="btn btn--primary" onClick={() => setAdding(true)}>
            <PlusIcon size={14} /> 新增商机
          </button>
        </div>
      </div>

      {view === "kanban" && (
        <div className="kanban">
          {OPP_STAGES.map((stage) => {
            const list = opps.filter((o) => o.stage === stage);
            return (
              <div key={stage} className="kanban__col">
                <div className="kanban__head">
                  <span>{stage}</span>
                  <span className="kanban__count">{list.length}</span>
                </div>
                {list.map((o) => (
                  <div key={o.id} className="opp-card" onClick={() => setActive(o)}>
                    <div className="opp-card__name">{o.name}</div>
                    <div className="opp-card__meta">
                      <span>{o.customerName}</span>
                      <span>{o.product}</span>
                    </div>
                    <div className="opp-card__meta">
                      <span className="opp-card__amount">{o.amount} 万元</span>
                      <span>{o.owner} · {o.expectedDate}</span>
                    </div>
                  </div>
                ))}
                {list.length === 0 && <div className="opp-card__empty">暂无商机</div>}
              </div>
            );
          })}
        </div>
      )}

      {view === "table" && (
        <div className="card" style={{ padding: 0 }}>
          <Table<Opportunity>
            columns={columns}
            data={opps}
            rowKey={(r) => r.id}
            pageSize={10}
            resizable
            onRowClick={setActive}
            emptyTitle="暂无商机"
            emptyDesc="点击右上角「新增商机」创建"
          />
        </div>
      )}

      {/* 商机详情抽屉 */}
      <Drawer
        open={!!active}
        title={
          <span style={{ display: "flex", alignItems: "center", gap: 8 }}>
            {active?.name}
            {active && <Tag tone={STAGE_TONE[active.stage]}>{active.stage}</Tag>}
          </span>
        }
        width={520}
        onClose={() => setActive(null)}
        footer={
          active && active.stage !== "成交/关闭" ? (
            <>
              <button className="btn" onClick={() => toast.warning("标记失败需填写原因：演示弹窗待接入")}>
                标记失败
              </button>
              <button
                className="btn btn--primary"
                onClick={() => {
                  const idx = OPP_STAGES.indexOf(active.stage);
                  setConfirmStage({ id: active.id, to: OPP_STAGES[idx + 1] });
                }}
              >
                推进到「{OPP_STAGES[OPP_STAGES.indexOf(active.stage) + 1]}」
              </button>
            </>
          ) : undefined
        }
      >
        {active && (
          <>
            <div className="field-grid">
              {[
                ["商机编号", active.id],
                ["关联客户", active.customerName],
                ["商机负责人", active.owner],
                ["意向产品", active.product],
                ["产品规格要求", active.spec],
                ["预计采购量", active.volume],
                ["预计成交金额", `${active.amount} ${active.currency}（预估）`],
                ["预计成交日期", active.expectedDate],
              ].map(([k, v]) => (
                <div key={k} className="field-grid__item">
                  <span className="field-grid__label">{k}</span>
                  <span className="field-grid__value">{v}</span>
                </div>
              ))}
            </div>

            <div className="drawer-section" style={{ marginTop: 16 }}>
              <div className="drawer-section__title">报价记录</div>
              {active.quotes.length === 0 && <div className="empty__desc">暂无报价记录</div>}
              {active.quotes.map((qt, i) => (
                <div key={i} className="cust-item">
                  <span className="cust-item__line">{qt.date} · {qt.price}</span>
                  <span className="cust-item__line">{qt.note}</span>
                </div>
              ))}
            </div>

            <div className="drawer-section">
              <div className="drawer-section__title">样品测试进展</div>
              <div className="cust-item__line">{active.sampleProgress}</div>
            </div>

            {active.note && (
              <div className="drawer-section">
                <div className="drawer-section__title">备注</div>
                <div className="cust-item__line">{active.note}</div>
              </div>
            )}

            <div className="analysis-note">
              成交金额与商务信息修改需相应权限，由后端校验。客户关系状态与商机阶段相互独立，同一客户可存在多个产品的商机。
            </div>
          </>
        )}
      </Drawer>

      {/* 阶段变更确认 */}
      <Modal
        open={!!confirmStage}
        title="确认更新商机阶段"
        onClose={() => setConfirmStage(null)}
        onConfirm={() => confirmStage && applyStage(confirmStage.id, confirmStage.to)}
        confirmText="确认更新"
      >
        <p style={{ margin: 0, fontSize: "var(--font-size-sm)", color: "var(--color-text-secondary)" }}>
          阶段变更将更新实际业务状态并记录历史，不是仅修改界面显示。接入后端后由服务端持久化并做权限校验。
        </p>
      </Modal>

      {/* 新增商机抽屉 */}
      <Drawer
        open={adding}
        title="新增商机"
        width={480}
        onClose={() => setAdding(false)}
        footer={
          <>
            <button className="btn" onClick={() => setAdding(false)}>取消</button>
            <button className="btn btn--primary" onClick={handleAdd}>保存商机</button>
          </>
        }
      >
        <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          <label className="field-grid__item">
            <span className="field-grid__label">商机名称 *</span>
            <input className="input" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="如：XX 公司超级粉煤灰年度采购" />
          </label>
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
              <span className="field-grid__label">意向产品</span>
              <select className="select" value={form.product} onChange={(e) => setForm({ ...form, product: e.target.value })}>
                {PRODUCT_LINES.map((p) => <option key={p}>{p}</option>)}
              </select>
            </label>
            <label className="field-grid__item">
              <span className="field-grid__label">预计采购量</span>
              <input className="input" value={form.volume} onChange={(e) => setForm({ ...form, volume: e.target.value })} placeholder="如 1,000 吨/月" />
            </label>
            <label className="field-grid__item">
              <span className="field-grid__label">预计成交金额（万元）</span>
              <input className="input" type="number" min={0} value={form.amount} onChange={(e) => setForm({ ...form, amount: e.target.value })} />
            </label>
            <label className="field-grid__item">
              <span className="field-grid__label">预计成交日期</span>
              <input className="input" type="date" value={form.expectedDate} onChange={(e) => setForm({ ...form, expectedDate: e.target.value })} />
            </label>
          </div>
          <div className="analysis-note">新商机默认进入「初步接洽」阶段，报价与样品进展可后续补充。</div>
        </div>
      </Drawer>
    </div>
  );
}
