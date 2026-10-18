import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Tag } from "../../components/ui/Tag";
import {
  CUST_ACTIVITIES,
  CUST_TODOS,
  CUSTOMERS,
  FOLLOWUPS,
  OPPORTUNITIES,
  STATUS_DIST,
} from "../../mock/customers";
import { MenuDatabaseIcon, MenuFollowIcon, MenuOppsIcon, CheckIcon, ClockIcon, PlusIcon } from "../../components/ui/icons";

const fmt = (n: number) => n.toLocaleString("zh-CN");

export default function CustOverviewPage() {
  const navigate = useNavigate();
  const [countryFilter, setCountryFilter] = useState("全部");

  /** 国家分布（按筛选联动） */
  const dist = useMemo(() => {
    const map = new Map<string, number>();
    CUSTOMERS.forEach((c) => map.set(c.country, (map.get(c.country) ?? 0) + 1));
    return [...map.entries()]
      .map(([label, count]) => ({ label, count }))
      .sort((a, b) => b.count - a.count);
  }, []);
  const distShown = countryFilter === "全部" ? dist : dist.filter((d) => d.label === countryFilter);
  const distMax = Math.max(1, ...dist.map((d) => d.count));

  const stats = [
    { name: "客户总数量", value: fmt(CUSTOMERS.length), icon: <MenuDatabaseIcon size={18} /> },
    { name: "本月新增客户", value: fmt(CUSTOMERS.filter((c) => c.createdAt.startsWith("2026-10")).length), icon: <PlusIcon size={18} /> },
    { name: "正在跟进客户", value: fmt(CUSTOMERS.filter((c) => c.status === "跟进中" || c.status === "样品测试").length), icon: <MenuFollowIcon size={18} /> },
    { name: "待跟进客户", value: fmt(FOLLOWUPS.filter((f) => !f.done).length), icon: <ClockIcon size={18} /> },
    { name: "进行中的商机", value: fmt(OPPORTUNITIES.filter((o) => o.stage !== "成交/关闭").length), icon: <MenuOppsIcon size={18} /> },
    { name: "已成交商机", value: fmt(OPPORTUNITIES.filter((o) => o.stage === "成交/关闭").length), icon: <CheckIcon size={18} /> },
  ];

  const statusMax = Math.max(...STATUS_DIST.map((s) => s.count));

  return (
    <div className="page">
      <div className="page__header">
        <div>
          <div className="page__title">客户总览</div>
          <div className="page__subtitle">客户资源、跟进进展与近期业务动态（演示数据）</div>
        </div>
      </div>

      {/* 核心指标 */}
      <div className="stat-grid">
        {stats.map((s) => (
          <div key={s.name} className="stat-card">
            <span className="stat-card__icon">{s.icon}</span>
            <span>
              <div className="stat-card__name">{s.name}</div>
              <div className="stat-card__value">{s.value}</div>
            </span>
          </div>
        ))}
      </div>

      {/* 客户业务概况 */}
      <div className="overview-grid">
        <div className="card">
          <div className="card__title">
            客户分布
            <select
              className="select"
              style={{ width: 120 }}
              value={countryFilter}
              onChange={(e) => setCountryFilter(e.target.value)}
            >
              <option>全部</option>
              {dist.map((d) => (
                <option key={d.label}>{d.label}</option>
              ))}
            </select>
          </div>
          <div className="hbar">
            {distShown.map((d) => (
              <div key={d.label} className="hbar__row">
                <span className="hbar__label">{d.label}</span>
                <span className="hbar__track">
                  <span
                    className="hbar__fill"
                    style={{ width: `${(d.count / distMax) * 100}%`, display: "block" }}
                  />
                </span>
                <span className="hbar__value">{d.count}</span>
              </div>
            ))}
            {distShown.length === 0 && <div className="empty__desc">该国家/地区暂无客户</div>}
          </div>
        </div>

        <div className="card">
          <div className="card__title">
            客户跟进状态
            <small>按客户关系状态统计</small>
          </div>
          <div className="hbar">
            {STATUS_DIST.map((s) => (
              <div key={s.label} className="hbar__row">
                <span className="hbar__label">{s.label}</span>
                <span className="hbar__track">
                  <span
                    className={`hbar__fill${s.label === "已暂停" ? " hbar__fill--muted" : ""}`}
                    style={{ width: `${(s.count / statusMax) * 100}%`, display: "block" }}
                  />
                </span>
                <span className="hbar__value">{s.count}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* 待办与动态 */}
      <div className="overview-grid">
        <div className="card">
          <div className="card__title">我的待办</div>
          <div className="activity-list">
            {CUST_TODOS.map((t) => (
              <div
                key={t.id}
                className="activity-item"
                style={{ cursor: "pointer" }}
                onClick={() => navigate(t.path)}
              >
                <div className="activity-item__main">
                  <span className="activity-item__name">{t.title}</span>
                  <Tag tone={t.tone}>{t.status}</Tag>
                </div>
                <span className="activity-item__sub">
                  {t.sub} · {t.time}
                </span>
              </div>
            ))}
          </div>
        </div>
        <div className="card">
          <div className="card__title">最近动态</div>
          <div className="activity-list">
            {CUST_ACTIVITIES.map((t) => (
              <div
                key={t.id}
                className="activity-item"
                style={{ cursor: "pointer" }}
                onClick={() => navigate(t.path)}
              >
                <div className="activity-item__main">
                  <span className="activity-item__name">{t.title}</span>
                  <Tag tone="neutral">{t.status}</Tag>
                </div>
                <span className="activity-item__sub">
                  {t.sub} · {t.time}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
