import { useMemo, useState } from "react";
import { toast } from "../../components/ui/Toast";
import {
  CUSTOMERS,
  DEMANDS,
  MONTHLY_NEW,
  OPPORTUNITIES,
  OPP_STAGES,
} from "../../mock/customers";

const RANGES = ["最近 7 天", "最近 30 天", "最近 90 天", "本年度", "自定义"] as const;

function groupCount<T>(list: T[], key: (item: T) => string) {
  const map = new Map<string, number>();
  list.forEach((item) => {
    const k = key(item);
    map.set(k, (map.get(k) ?? 0) + 1);
  });
  return [...map.entries()].map(([label, count]) => ({ label, count })).sort((a, b) => b.count - a.count);
}

export default function CustAnalysisPage() {
  const [range, setRange] = useState<(typeof RANGES)[number]>("本年度");

  const byCountry = useMemo(() => groupCount(CUSTOMERS, (c) => c.country), []);
  const byCategory = useMemo(() => groupCount(CUSTOMERS, (c) => c.category), []);
  const byOwner = useMemo(() => groupCount(CUSTOMERS, (c) => c.owner), []);
  const byProduct = useMemo(() => groupCount(DEMANDS, (d) => d.product), []);
  const byStage = useMemo(
    () =>
      OPP_STAGES.map((stage) => ({
        stage,
        count: OPPORTUNITIES.filter((o) => o.stage === stage).length,
        amount: OPPORTUNITIES.filter((o) => o.stage === stage).reduce((s, o) => s + o.amount, 0),
      })),
    []
  );

  const maxNew = Math.max(...MONTHLY_NEW.map((m) => m.count));
  const maxStage = Math.max(1, ...byStage.map((s) => s.count));
  const wonAmount = OPPORTUNITIES.filter((o) => o.stage === "成交/关闭").reduce((s, o) => s + o.amount, 0);
  const openAmount = OPPORTUNITIES.filter((o) => o.stage !== "成交/关闭").reduce((s, o) => s + o.amount, 0);

  const pickRange = (r: (typeof RANGES)[number]) => {
    if (r === "自定义") {
      toast.info("自定义时间范围：日期选择器接口预留");
      return;
    }
    setRange(r);
    toast.info(`统计口径已切换为「${r}」（演示数据不随时间变化）`);
  };

  return (
    <div className="page">
      <div className="page__header">
        <div>
          <div className="page__title">客户分析</div>
          <div className="page__subtitle">客户资源与销售进展统计（演示数据，金额均为预计口径）</div>
        </div>
        <div className="chip-row">
          {RANGES.map((r) => (
            <button
              key={r}
              className={`chip${range === r ? " chip--active" : ""}`}
              onClick={() => pickRange(r)}
            >
              {r}
            </button>
          ))}
        </div>
      </div>

      {/* 商机统计指标 */}
      <div className="stat-grid">
        <div className="stat-card">
          <span>
            <div className="stat-card__name">商机总数量</div>
            <div className="stat-card__value">{OPPORTUNITIES.length}</div>
          </span>
        </div>
        <div className="stat-card">
          <span>
            <div className="stat-card__name">成交商机数量</div>
            <div className="stat-card__value">{OPPORTUNITIES.filter((o) => o.stage === "成交/关闭").length}</div>
          </span>
        </div>
        <div className="stat-card">
          <span>
            <div className="stat-card__name">成交商机金额（万元）</div>
            <div className="stat-card__value">{wonAmount.toLocaleString("zh-CN")}</div>
          </span>
        </div>
        <div className="stat-card">
          <span>
            <div className="stat-card__name">进行中预计金额（万元）</div>
            <div className="stat-card__value">{openAmount.toLocaleString("zh-CN")}</div>
          </span>
        </div>
      </div>

      {/* 增长分析 */}
      <div className="analysis-grid">
        <div className="card">
          <div className="card__title">
            每月新增客户
            <small>2026 年 5–10 月</small>
          </div>
          <div className="vbars">
            {MONTHLY_NEW.map((m) => (
              <div key={m.month} className="vbars__col">
                <span className="vbars__value">{m.count}</span>
                <span className="vbars__bar" style={{ height: `${(m.count / maxNew) * 100}%` }} />
                <span className="vbars__label">{m.month}</span>
              </div>
            ))}
          </div>
          <div className="analysis-note">累计客户 {CUSTOMERS.length} 家（演示数据）</div>
        </div>

        <div className="card">
          <div className="card__title">
            商机阶段转化
            <small>各阶段商机数量</small>
          </div>
          <div className="funnel">
            {byStage.map((s) => (
              <div key={s.stage} className="funnel__row">
                <span
                  className="funnel__bar"
                  style={{
                    width: `${Math.max(18, (s.count / maxStage) * 70)}%`,
                    opacity: s.stage === "成交/关闭" ? 1 : 0.55 + 0.35 * (s.count / maxStage),
                  }}
                >
                  {s.stage} {s.count}
                </span>
                <span className="funnel__meta">预计 {s.amount.toLocaleString("zh-CN")} 万元</span>
              </div>
            ))}
          </div>
          <div className="analysis-note">
            预计金额为商机预估口径，未成交商机金额不计入实际销售收入。
          </div>
        </div>
      </div>

      {/* 结构分析 */}
      <div className="analysis-grid">
        {[
          { title: "按国家/地区", data: byCountry },
          { title: "按企业类别", data: byCategory },
          { title: "按意向产品（需求记录）", data: byProduct },
          { title: "按客户负责人", data: byOwner },
        ].map(({ title, data }) => {
          const max = Math.max(1, ...data.map((d) => d.count));
          return (
            <div key={title} className="card">
              <div className="card__title">{title}</div>
              <div className="hbar">
                {data.map((d) => (
                  <div key={d.label} className="hbar__row">
                    <span className="hbar__label">{d.label}</span>
                    <span className="hbar__track">
                      <span
                        className="hbar__fill"
                        style={{ width: `${(d.count / max) * 100}%`, display: "block" }}
                      />
                    </span>
                    <span className="hbar__value">{d.count}</span>
                  </div>
                ))}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
