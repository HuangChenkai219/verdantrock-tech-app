import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Tag } from "../../components/ui/Tag";
import {
  AlertIcon,
  CheckIcon,
  ClockIcon,
  FlaskIcon,
  TargetIcon,
  UploadIcon,
  VersionIcon,
} from "../../components/ui/icons";
import {
  ACTIVITIES,
  PROJECTS,
  PROJECT_STATUS_TONE,
  buildOverviewStats,
  productName,
  projectName,
  MY_TODOS,
  type RdActivity,
} from "../../mock/material";

const ACT_ICON: Record<RdActivity["type"], typeof ClockIcon> = {
  试验记录: FlaskIcon,
  文件上传: UploadIcon,
  项目进度: TargetIcon,
  配方版本: VersionIcon,
  任务完成: CheckIcon,
  成果更新: AlertIcon,
};

export default function MatOverviewPage() {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(true);

  /** 演示「数据加载中」状态：真实接入后由请求状态驱动 */
  useEffect(() => {
    const t = setTimeout(() => setLoading(false), 420);
    return () => clearTimeout(t);
  }, []);

  const stats = useMemo(() => buildOverviewStats(), []);

  /** 项目按「进行中优先 + 预计完成时间」排序展示 */
  const runningProjects = useMemo(
    () =>
      [...PROJECTS]
        .filter((p) => p.status === "进行中" || p.status === "待审核")
        .sort((a, b) => (a.due < b.due ? -1 : a.due > b.due ? 1 : 0))
        .slice(0, 8),
    []
  );

  const progressTone = (v: number) => {
    if (v >= 80) return "";
    if (v >= 40) return "progress__bar--running";
    return "progress__bar--warning";
  };

  return (
    <div className="page">
      <div className="page__header">
        <div>
          <div className="page__title">研发总览</div>
          <div className="page__subtitle">
            材料研发模块的默认首页 · 数据为演示数据，指标由产品、项目、试验、文件实时推导
          </div>
        </div>
        <div className="toolbar">
          <button className="btn" onClick={() => navigate("/material/experiments")}>
            <FlaskIcon size={14} /> 新建试验
          </button>
          <button className="btn" onClick={() => navigate("/material/results")}>
            查看研发成果
          </button>
        </div>
      </div>

      {/* ===== 核心数据 ===== */}
      {loading ? (
        <div className="rd-stats">
          {Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="rd-stat">
              <div className="skeleton">
                <div className="skeleton__bar" style={{ width: "60%" }} />
                <div className="skeleton__bar" style={{ width: "40%", height: 18 }} />
              </div>
            </div>
          ))}
        </div>
      ) : (
        <div className="rd-stats">
          {stats.map((s) => (
            <div key={s.key} className="rd-stat">
              <span className="rd-stat__label">
                <span className={`rd-stat__accent rd-stat__accent--${s.tone}`} />
                {s.label}
              </span>
              <span className="rd-stat__value">
                {s.value}
                <small>{s.unit}</small>
              </span>
              <span className="rd-stat__hint">{s.hint}</span>
            </div>
          ))}
        </div>
      )}

      <div className="overview-grid">
        {/* ===== 左：项目进展 + 动态 ===== */}
        <div style={{ display: "flex", flexDirection: "column", gap: "var(--spacing-md)", minWidth: 0 }}>
          <section className="card">
            <div className="card__title">
              <span>研发项目进展</span>
              <small>共 {PROJECTS.length} 个项目 · 点击行查看项目详情</small>
            </div>
            <div className="prog-list">
              {runningProjects.length === 0 && (
                <div className="mat-empty-mini">当前没有进行中的研发项目</div>
              )}
              {runningProjects.map((p) => (
                <div
                  key={p.id}
                  className="prog-row"
                  onClick={() => navigate(`/material/products?project=${p.id}`)}
                >
                  <div className="prog-row__main">
                    <span className="prog-row__name">{p.name}</span>
                    <span className="prog-row__sub">
                      {p.id} · {productName(p.productId)}
                    </span>
                  </div>
                  <span className="prog-row__mini prog-row__hide-sm">{p.owner}</span>
                  <span className="prog-row__mini">{p.stage}</span>
                  <span>
                    <span className="progress">
                      <span
                        className={`progress__bar ${progressTone(p.progress)}`}
                        style={{ width: `${p.progress}%` }}
                      />
                    </span>
                    <span className="prog-row__sub" style={{ display: "block", marginTop: 3 }}>
                      {p.progress}%
                    </span>
                  </span>
                  <span className="prog-row__mini">{p.due}</span>
                  <span>
                    <Tag tone={PROJECT_STATUS_TONE[p.status]}>{p.status}</Tag>
                  </span>
                </div>
              ))}
            </div>
          </section>

          <section className="card">
            <div className="card__title">
              <span>最近研发动态</span>
              <small>近 10 条</small>
            </div>
            <div>
              {ACTIVITIES.map((a) => {
                const Icon = ACT_ICON[a.type];
                return (
                  <div key={a.id} className="act-item">
                    <span className="act-item__dot">
                      <Icon size={13} />
                    </span>
                    <div className="act-item__body">
                      <div className="act-item__text">{a.text}</div>
                      <div className="act-item__meta">
                        {a.type} · {a.actor} · {a.time}
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          </section>
        </div>

        {/* ===== 右：我的待办 ===== */}
        <section className="card" style={{ alignSelf: "start" }}>
          <div className="card__title">
            <span>我的研发待办</span>
            <small>演示数据，未按当前登录用户过滤</small>
          </div>
          {MY_TODOS.map((g) => (
            <div key={g.group} className={`todo-group${g.tone === "danger" ? " todo-group--danger" : ""}`}>
              <div className="todo-group__head">
                {g.tone === "danger" && <AlertIcon size={13} />}
                {g.tone === "warning" && <ClockIcon size={13} />}
                <span>{g.group}</span>
                <span className="todo-group__count">{g.items.length}</span>
              </div>
              {g.items.map((it) => (
                <div key={it.id} className="todo-item">
                  <span className="todo-item__text">{it.text}</span>
                  <span className="todo-item__meta">{it.meta}</span>
                </div>
              ))}
            </div>
          ))}
          <div className="mat-note">
            待办应由后端按当前用户角色与任务负责人计算；此处为演示固定数据，未做真实权限与提醒推送。
          </div>
        </section>
      </div>

      {/* ===== 关联入口 ===== */}
      <div className="rel-bar">
        <span>快速进入：</span>
        <button className="rel-bar__link" onClick={() => navigate("/material/products")}>
          产品与项目
        </button>
        <button className="rel-bar__link" onClick={() => navigate("/material/experiments")}>
          试验记录
        </button>
        <button className="rel-bar__link" onClick={() => navigate("/material/files")}>
          研发文件库
        </button>
        <button className="rel-bar__link" onClick={() => navigate("/material/plan")}>
          研发计划
        </button>
        <span className="toolbar__spacer" />
        <span style={{ color: "var(--color-text-tertiary)" }}>
          {projectName("RD-2026-001")} 等 {PROJECTS.length} 个项目的数据均为演示用途
        </span>
      </div>
    </div>
  );
}
