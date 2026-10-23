import { useMemo, useState } from "react";
export {default} from '../../api/ConnectedConfigPage';
import { Tag } from "../../components/ui/Tag";
import { Table, type Column } from "../../components/ui/Table";
import { Modal } from "../../components/ui/Modal";
import { Tabs } from "../../components/ui/Tabs";
import { toast } from "../../components/ui/Toast";
import { PlusIcon, SearchIcon, TrashIcon } from "../../components/ui/icons";
import { MOCK_CONFIG, MOCK_COUNTRY_REGIONS, type ConfigRow } from "../../mock/leads";

const TABS = [
  { key: "country", label: "国家配置" },
  { key: "region", label: "地区配置" },
  { key: "keyword", label: "关键词配置" },
  { key: "rule", label: "搜索规则" },
  { key: "dedup", label: "去重规则" },
  { key: "schedule", label: "运行计划" },
];

/** 采集配置：六个标签页 + 结构化可编辑表格，复杂配置走弹窗 */
export function DemoConfigPage() {
  const [tab, setTab] = useState("country");
  const [config, setConfig] = useState<Record<string, ConfigRow[]>>(MOCK_CONFIG);
  const [keyword, setKeyword] = useState("");
  const [selected, setSelected] = useState<string[]>([]);
  const [addOpen, setAddOpen] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<ConfigRow | null>(null);
  const [formCountry, setFormCountry] = useState("新加坡");
  const [formRegion, setFormRegion] = useState(MOCK_COUNTRY_REGIONS["新加坡"][0]);

  const rows = useMemo(
    () =>
      (config[tab] ?? []).filter(
        (r) => !keyword || r.name.includes(keyword) || r.detail.includes(keyword)
      ),
    [config, tab, keyword]
  );

  const updateRows = (fn: (r: ConfigRow) => ConfigRow, ids: string[]) => {
    setConfig((c) => ({
      ...c,
      [tab]: c[tab].map((r) => (ids.includes(r.id) ? fn(r) : r)),
    }));
  };

  const batchEnable = (enabled: boolean) => {
    if (selected.length === 0) return toast.warning("请先勾选配置项");
    updateRows((r) => ({ ...r, enabled }), selected);
    toast.success(`已批量${enabled ? "启用" : "停用"} ${selected.length} 项（演示）`);
    setSelected([]);
  };

  const addConfig = () => {
    const prefix = `CFG-${tab[0].toUpperCase()}-${String((config[tab]?.length ?? 0) + 1).padStart(3, "0")}`;
    const name = tab === "region" ? `${formCountry} / ${formRegion}` : `新配置项 ${prefix}`;
    const newRow: ConfigRow = {
      id: prefix,
      name,
      scope: tab === "region" ? "国家 › 地区" : TABS.find((t) => t.key === tab)?.label ?? "",
      detail: "待完善配置详情",
      enabled: true,
      updatedAt: "2026-10-16",
    };
    setConfig((c) => ({ ...c, [tab]: [...(c[tab] ?? []), newRow] }));
    setAddOpen(false);
    toast.success(`已新增配置 ${prefix}（演示）`);
  };

  const columns: Column<ConfigRow>[] = [
    { key: "id", title: "配置 ID", width: 110 },
    { key: "name", title: "名称", width: 220, sortable: true },
    { key: "scope", title: "层级/类别", width: 110 },
    { key: "detail", title: "配置说明", render: (r) => r.detail },
    {
      key: "enabled",
      title: "状态",
      width: 90,
      render: (r) => (
        <Tag tone={r.enabled ? "success" : "neutral"}>
          <span className="tag__dot" />
          {r.enabled ? "已启用" : "已停用"}
        </Tag>
      ),
    },
    { key: "updatedAt", title: "更新时间", width: 100, sortable: true },
    {
      key: "actions",
      title: "操作",
      width: 150,
      render: (r) => (
        <div onClick={(e) => e.stopPropagation()} style={{ display: "flex", gap: 4 }}>
          <button className="btn btn--text btn--sm" onClick={() => toast.info(`编辑「${r.name}」（演示）`)}>
            编辑
          </button>
          <button
            className="btn btn--text btn--sm"
            onClick={() => {
              updateRows((x) => ({ ...x, enabled: !x.enabled }), [r.id]);
              toast.success(`已${r.enabled ? "停用" : "启用"}（演示）`);
            }}
          >
            {r.enabled ? "停用" : "启用"}
          </button>
          <button
            className="btn btn--text btn--sm"
            style={{ color: "var(--color-danger)" }}
            onClick={() => setDeleteTarget(r)}
          >
            <TrashIcon size={13} /> 删除
          </button>
        </div>
      ),
    },
  ];

  return (
    <div className="page">
      <header className="page__header">
        <div>
          <div className="page__title">采集配置</div>
          <div className="page__subtitle">国家、地区、关键词与规则的可视化配置（演示数据）</div>
        </div>
        <button className="btn btn--primary" onClick={() => setAddOpen(true)}>
          <PlusIcon size={14} /> 新增配置
        </button>
      </header>

      <div className="card" style={{ padding: 0 }}>
        <div style={{ padding: "4px 12px 0" }}>
          <Tabs items={TABS} activeKey={tab} onChange={(k) => { setTab(k); setSelected([]); }} />
        </div>
        <div style={{ padding: 12, display: "flex", flexDirection: "column", gap: 12 }}>
          <div className="toolbar">
            <div style={{ position: "relative" }}>
              <input
                className="input input--search"
                style={{ paddingLeft: 30 }}
                placeholder="搜索名称 / 说明"
                value={keyword}
                onChange={(e) => setKeyword(e.target.value)}
              />
              <span style={{ position: "absolute", left: 9, top: 7, color: "var(--color-text-tertiary)" }}>
                <SearchIcon size={14} />
              </span>
            </div>
            <span className="toolbar__spacer" />
            <button className="btn" onClick={() => toast.info("批量修改：请在弹窗中统一编辑（演示）")}>
              批量修改
            </button>
            <button className="btn" onClick={() => batchEnable(true)}>批量启用</button>
            <button className="btn" onClick={() => batchEnable(false)}>批量停用</button>
            <span className="toolbar__meta">已选 {selected.length} 项</span>
          </div>
          <Table
            columns={columns}
            data={rows}
            rowKey={(r) => r.id}
            selectable
            selectedKeys={selected}
            onSelectionChange={setSelected}
            pageSize={10}
            emptyTitle="该分类下暂无配置"
            emptyDesc="点击右上角新增配置"
          />
        </div>
      </div>

      {/* 新增配置弹窗（国家-地区级联） */}
      <Modal
        open={addOpen}
        title={`新增${TABS.find((t) => t.key === tab)?.label}`}
        onClose={() => setAddOpen(false)}
        onConfirm={addConfig}
        confirmText="保存配置"
      >
        {(tab === "country" || tab === "region") && (
          <>
            <div className="field">
              <label className="field__label"><b>*</b>国家</label>
              <select
                className="select"
                value={formCountry}
                onChange={(e) => {
                  setFormCountry(e.target.value);
                  setFormRegion(MOCK_COUNTRY_REGIONS[e.target.value][0]);
                }}
              >
                {Object.keys(MOCK_COUNTRY_REGIONS).map((c) => <option key={c}>{c}</option>)}
              </select>
            </div>
            {tab === "region" && (
              <div className="field">
                <label className="field__label"><b>*</b>省份 / 州 / 城市</label>
                <select className="select" value={formRegion} onChange={(e) => setFormRegion(e.target.value)}>
                  {MOCK_COUNTRY_REGIONS[formCountry].map((r) => <option key={r}>{r}</option>)}
                </select>
                <div style={{ fontSize: "var(--font-size-sm)", color: "var(--color-text-tertiary)" }}>
                  当前「{formCountry}」已配置 {config.region.filter((r) => r.name.startsWith(formCountry)).length} 个地区
                </div>
              </div>
            )}
          </>
        )}
        {tab === "keyword" && (
          <>
            <div className="field">
              <label className="field__label"><b>*</b>关键词</label>
              <input className="input" placeholder="例如：ready-mix concrete" />
            </div>
            <div className="field">
              <label className="field__label">语言</label>
              <select className="select">
                <option>英文</option><option>中文</option><option>马来语</option><option>泰语</option><option>越南语</option>
              </select>
            </div>
          </>
        )}
        {(tab === "rule" || tab === "dedup" || tab === "schedule") && (
          <>
            <div className="field">
              <label className="field__label"><b>*</b>规则名称</label>
              <input className="input" placeholder="用一句话描述这条规则" />
            </div>
            <div className="field">
              <label className="field__label">规则说明</label>
              <textarea className="input" style={{ height: 72, padding: 8, resize: "vertical" }} placeholder="描述触发条件与处理方式" />
            </div>
          </>
        )}
        <div style={{ fontSize: "var(--font-size-sm)", color: "var(--color-text-tertiary)" }}>
          保存后系统自动生成配置 ID，立即生效可在「运行计划」中观察。
        </div>
      </Modal>

      {/* 删除确认 */}
      <Modal
        open={!!deleteTarget}
        title="删除确认"
        danger
        confirmText="确认删除"
        onClose={() => setDeleteTarget(null)}
        onConfirm={() => {
          if (!deleteTarget) return;
          setConfig((c) => ({ ...c, [tab]: c[tab].filter((r) => r.id !== deleteTarget.id) }));
          toast.success(`已删除「${deleteTarget.name}」（演示）`);
          setDeleteTarget(null);
        }}
      >
        <p style={{ fontSize: "var(--font-size-md)", lineHeight: 1.7 }}>
          确定删除配置「{deleteTarget?.name}」（{deleteTarget?.id}）吗？
          <br />
          <span style={{ color: "var(--color-danger)" }}>删除后引用该配置的采集任务将跳过此规则，操作不可撤销。</span>
        </p>
      </Modal>
    </div>
  );
}
