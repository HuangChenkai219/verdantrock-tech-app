import {ConnectedOverview} from '../../api/ConnectedOverview';
import { Tag } from "../../components/ui/Tag";
import { Table, type Column } from "../../components/ui/Table";
import {
  AlertIcon,
  CheckIcon,
  ClockIcon,
  MenuDatabaseIcon,
  MenuTasksIcon,
  PlusIcon,
} from "../../components/ui/icons";
import {
  MOCK_COUNTRY_STATS,
  MOCK_LOGS,
  MOCK_TASKS,
  TASK_STATUS_TEXT,
  type CountryStat,
  type TaskStatus,
} from "../../mock/leads";

const STATUS_TONE: Record<TaskStatus, "running" | "success" | "neutral" | "warning" | "danger"> = {
  running: "running",
  completed: "success",
  pending: "neutral",
  paused: "warning",
  failed: "danger",
};

/** 采集总览：核心指标 + 运行情况 + 最近活动 */
export function DemoOverviewPage() {
  const runningTasks = MOCK_TASKS.filter((t) => t.status === "running");
  const failedTasks = MOCK_TASKS.filter((t) => t.status === "failed");

  const countryColumns: Column<CountryStat>[] = [
    { key: "country", title: "国家/地区", width: 110, sortable: true },
    { key: "total", title: "累计线索", width: 100, sortable: true, align: "right" },
    {
      key: "today",
      title: "今日新增",
      width: 90,
      sortable: true,
      align: "right",
      render: (r) => (r.today > 0 ? <b style={{ color: "var(--color-primary)" }}>+{r.today}</b> : "—"),
    },
    {
      key: "status",
      title: "任务状态",
      width: 100,
      render: (r) => (
        <Tag tone={STATUS_TONE[r.status]}>
          <span className="tag__dot" />
          {TASK_STATUS_TEXT[r.status]}
        </Tag>
      ),
    },
    { key: "lastRun", title: "最近运行", width: 110 },
  ];

  return (
    <div className="page">
      <header className="page__header">
        <div>
          <div className="page__title">采集总览</div>
          <div className="page__subtitle">全球采集运行情况一览 · 数据每 10 分钟刷新（演示）</div>
        </div>
        <button className="btn" onClick={() => window.location.reload()}>
          刷新
        </button>
      </header>

      {/* 核心指标 */}
      <div className="stat-grid">
        <div className="stat-card">
          <div className="stat-card__icon"><MenuDatabaseIcon size={18} /></div>
          <div>
            <div className="stat-card__name">累计采集线索</div>
            <div className="stat-card__value">4,144</div>
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-card__icon stat-card__icon--success"><PlusIcon size={18} /></div>
          <div>
            <div className="stat-card__name">今日新增线索</div>
            <div className="stat-card__value">116</div>
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-card__icon stat-card__icon--warning"><ClockIcon size={18} /></div>
          <div>
            <div className="stat-card__name">待人工复核</div>
            <div className="stat-card__value">57</div>
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-card__icon stat-card__icon--running"><MenuTasksIcon size={18} /></div>
          <div>
            <div className="stat-card__name">正在运行的任务</div>
            <div className="stat-card__value">{runningTasks.length}</div>
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-card__icon stat-card__icon--success"><CheckIcon size={18} /></div>
          <div>
            <div className="stat-card__name">采集成功率</div>
            <div className="stat-card__value">92.4<small>%</small></div>
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-card__icon stat-card__icon--danger"><AlertIcon size={18} /></div>
          <div>
            <div className="stat-card__name">异常任务数量</div>
            <div className="stat-card__value">{failedTasks.length}</div>
          </div>
        </div>
      </div>

      {/* 采集运行情况 */}
      <div className="overview-grid">
        <div className="card">
          <div className="card__title">
            全球各国家/地区采集情况
            <small>共 {MOCK_COUNTRY_STATS.length} 个国家/地区</small>
          </div>
          <Table columns={countryColumns} data={MOCK_COUNTRY_STATS} rowKey={(r) => r.country} />
        </div>

        <div className="card">
          <div className="card__title">任务运行状态</div>
          {runningTasks.map((t) => (
            <div key={t.id} className="task-run-item">
              <div className="task-run-item__row">
                <span className="task-run-item__name">{t.name}</span>
                <Tag tone="running">
                  <span className="tag__dot" />
                  {t.progress}%
                </Tag>
              </div>
              <div className="progress">
                <div className="progress__bar progress__bar--running" style={{ width: `${t.progress}%` }} />
              </div>
              <div className="task-run-item__meta">{t.country} · {t.sources.join(" + ")}</div>
            </div>
          ))}
          {failedTasks.map((t) => (
            <div key={t.id} className="task-run-item">
              <div className="task-run-item__row">
                <span className="task-run-item__name">{t.name}</span>
                <Tag tone="danger">执行失败</Tag>
              </div>
              <div className="task-run-item__meta" style={{ color: "var(--color-danger)" }}>
                {t.error}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* 最近活动 */}
      <div className="activity-grid">
        <div className="card">
          <div className="card__title">最近采集到的企业</div>
          <div className="activity-list">
            {[
              ["Euro-Concrete Pte Ltd", "新加坡 · 混凝土搅拌站", "10 分钟前"],
              ["M Concrete Resources Sdn Bhd", "马来西亚 · 混凝土搅拌站", "26 分钟前"],
              ["Island Concrete (Private) Ltd", "新加坡 · 混凝土搅拌站", "41 分钟前"],
              ["CPAC Concrete Co Ltd", "泰国 · 混凝土搅拌站", "1 小时前"],
              ["Vinamix Concrete JSC", "越南 · 混凝土搅拌站", "1 小时前"],
            ].map(([name, sub, time]) => (
              <div key={name} className="activity-item">
                <div className="activity-item__main">
                  <span className="activity-item__name">{name}</span>
                  <Tag tone="primary">新线索</Tag>
                </div>
                <span className="activity-item__sub">{sub} · {time}</span>
              </div>
            ))}
          </div>
        </div>
        <div className="card">
          <div className="card__title">最近执行的任务</div>
          <div className="activity-list">
            {MOCK_LOGS.slice(0, 5).map((l) => (
              <div key={l.id} className="activity-item">
                <div className="activity-item__main">
                  <span className="activity-item__name">{l.task}</span>
                  <Tag tone={l.result === "success" ? "success" : l.result === "partial" ? "warning" : "danger"}>
                    {l.valid} 条有效
                  </Tag>
                </div>
                <span className="activity-item__sub">{l.time} · {l.source}</span>
              </div>
            ))}
          </div>
        </div>
        <div className="card">
          <div className="card__title">待处理异常</div>
          <div className="activity-list">
            <div className="activity-item">
              <div className="activity-item__main">
                <span className="activity-item__name">Google Places 配额将耗尽</span>
                <Tag tone="warning">配额 82%</Tag>
              </div>
              <span className="activity-item__sub">预计 5 天后触顶，请提前调整配额或切换数据源</span>
            </div>
            <div className="activity-item">
              <div className="activity-item__main">
                <span className="activity-item__name">马来西亚 SSM 接口 403</span>
                <Tag tone="danger">需处理</Tag>
              </div>
              <span className="activity-item__sub">API Key 已过期，需联系供应商续期</span>
            </div>
            <div className="activity-item">
              <div className="activity-item__main">
                <span className="activity-item__name">2 条线索验证失败</span>
                <Tag tone="warning">待复核</Tag>
              </div>
              <span className="activity-item__sub">PT Merah Putih Beton 等 2 家企业信息不完整</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

export default function OverviewPage(){return <ConnectedOverview/>;}
