import { Tag, type TagTone } from "../../components/ui/Tag";
import { Table, type Column } from "../../components/ui/Table";
import { toast } from "../../components/ui/Toast";
import { MenuSourcesIcon } from "../../components/ui/icons";
import { MOCK_SOURCES, SOURCE_STATUS_TEXT, type DataSource, type SourceStatus } from "../../mock/leads";

const STATUS_TONE: Record<SourceStatus, TagTone> = {
  ok: "success",
  unconfigured: "neutral",
  unavailable: "warning",
  error: "danger",
};

interface CountrySourceRow {
  country: string;
  primary: string;
  crossCheck: string;
}

/** 各国启用的主数据源与交叉验证源（演示数据） */
const COUNTRY_SOURCE_MAP: CountrySourceRow[] = [
  { country: "新加坡", primary: "Google Places", crossCheck: "ACRA 企业登记" },
  { country: "马来西亚", primary: "Google Places", crossCheck: "SSM 企业名录（异常）" },
  { country: "印度尼西亚", primary: "Google Places", crossCheck: "AHU 企业登记（未配置）" },
  { country: "泰国", primary: "Google Places", crossCheck: "DBD 企业名录（不可用）" },
  { country: "越南", primary: "Google Places", crossCheck: "Overture Maps" },
  { country: "阿联酋", primary: "Google Places", crossCheck: "Overture Maps" },
  { country: "澳大利亚", primary: "Google Places", crossCheck: "Overture Maps" },
  { country: "德国", primary: "Overture Maps", crossCheck: "—" },
  { country: "中国", primary: "高德地图", crossCheck: "Overture Maps" },
];

/** 数据源管理：卡片总览 + 各国启用情况表 */
export default function SourcesPage() {
  const countryColumns: Column<CountrySourceRow>[] = [
    { key: "country", title: "国家/地区", width: 120, sortable: true },
    { key: "primary", title: "主采集源", width: 160 },
    {
      key: "crossCheck",
      title: "交叉验证源",
      render: (r) =>
        r.crossCheck.includes("（") ? (
          <span style={{ color: "var(--color-warning)" }}>{r.crossCheck}</span>
        ) : (
          r.crossCheck
        ),
    },
  ];

  return (
    <div className="page">
      <header className="page__header">
        <div>
          <div className="page__title">数据源管理</div>
          <div className="page__subtitle">全球数据源连接状态与配额监控（演示数据）</div>
        </div>
      </header>

      <div className="source-grid">
        {MOCK_SOURCES.map((s: DataSource) => (
          <div key={s.id} className="card source-card">
            <div className="source-card__head">
              <span className="source-card__name">
                <MenuSourcesIcon size={16} style={{ marginRight: 6, verticalAlign: -3 }} />
                {s.name}
              </span>
              <Tag tone={STATUS_TONE[s.status]}>
                <span className="tag__dot" />
                {SOURCE_STATUS_TEXT[s.status]}
              </Tag>
            </div>
            <div className="source-card__meta">
              <span>来源类别：{s.category}</span>
              <span>支持地区：{s.countries.join("、")}</span>
              <span>最近运行：{s.lastRun}</span>
            </div>
            {s.quotaUsed !== undefined && (
              <div className="source-card__quota">
                <div style={{ display: "flex", justifyContent: "space-between" }}>
                  <span>调用配额</span>
                  <span style={{ color: s.quotaUsed > 80 ? "var(--color-warning)" : undefined }}>
                    {s.quotaUsed}%
                  </span>
                </div>
                <div className="progress">
                  <div
                    className={`progress__bar${s.quotaUsed > 80 ? " progress__bar--warning" : ""}`}
                    style={{ width: `${s.quotaUsed}%` }}
                  />
                </div>
                {s.quotaNote && <span style={{ color: "var(--color-warning)" }}>{s.quotaNote}</span>}
              </div>
            )}
            {s.lastError && <div className="source-card__error">{s.lastError}</div>}
            <div className="source-card__foot">
              {s.status === "unconfigured" ? (
                <button className="btn btn--primary btn--sm" onClick={() => toast.info("打开数据源配置向导（演示）")}>
                  立即配置
                </button>
              ) : (
                <>
                  <button className="btn btn--sm" onClick={() => toast.success(`${s.name} 连接正常（演示测试）`)}>
                    测试连接
                  </button>
                  <button className="btn btn--sm" onClick={() => toast.info(`打开 ${s.name} 配置（演示）`)}>
                    配置
                  </button>
                </>
              )}
            </div>
          </div>
        ))}
      </div>

      <div className="card" style={{ padding: 0 }}>
        <div className="card__title" style={{ padding: "12px 12px 0" }}>
          各国家启用的数据源
          <small>主采集源 + 交叉验证源</small>
        </div>
        <div style={{ padding: 12 }}>
          <Table columns={countryColumns} data={COUNTRY_SOURCE_MAP} rowKey={(r) => r.country} />
        </div>
      </div>
    </div>
  );
}
