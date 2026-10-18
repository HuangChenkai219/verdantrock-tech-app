import { Link, useNavigate } from "react-router-dom";
import { Tag, type TagTone } from "../components/ui/Tag";
import { LeadsIcon } from "../components/icons/LeadsIcon";
import { CustomersIcon } from "../components/icons/CustomersIcon";
import { MaterialIcon } from "../components/icons/MaterialIcon";
import { ChevronRightIcon } from "../components/ui/icons";
import "./workbench.css";

/* ===== 业务快捷入口配置 ===== */
const ENTRIES = [
  {
    path: "/leads",
    name: "线索采集",
    desc: "全球企业线索自动发现、采集与管理。",
    linkText: "进入线索采集",
    icon: LeadsIcon,
  },
  {
    path: "/customers",
    name: "客户管理",
    desc: "集中管理客户资料、跟进记录与合作信息。",
    linkText: "进入客户管理",
    icon: CustomersIcon,
  },
  {
    path: "/material",
    name: "材料研发",
    desc: "管理低碳胶凝材料研发项目与技术资料。",
    linkText: "进入材料研发",
    icon: MaterialIcon,
  },
];

/* ===== 运营概览（线索数据来自采集模块演示数据；其余待接入真实业务） ===== */
const STATS: Array<{
  name: string;
  value: string;
  demo?: boolean;
  pending?: boolean;
}> = [
  { name: "累计采集线索", value: "4,144", demo: true },
  { name: "今日新增线索", value: "116", demo: true },
  { name: "客户总数量", value: "待接入", pending: true },
  { name: "待处理事项", value: "5", demo: true },
];

/* ===== 待办事项（演示数据，点击跳转对应模块） ===== */
interface TodoItem {
  id: string;
  title: string;
  sub: string;
  status: string;
  tone: TagTone;
  time: string;
  path: string;
}

const TODOS: TodoItem[] = [
  { id: "t1", title: "57 条企业线索待人工复核", sub: "线索采集 · 线索数据库", status: "待复核", tone: "warning", time: "今天", path: "/leads/database" },
  { id: "t2", title: "Google Places 配额即将耗尽", sub: "数据源管理 · 配额已用 82%", status: "需处理", tone: "warning", time: "今天", path: "/leads/sources" },
  { id: "t3", title: "马来西亚 SSM 接口 403 异常", sub: "数据源管理 · API Key 已过期", status: "异常", tone: "danger", time: "昨天", path: "/leads/sources" },
  { id: "t4", title: "2 条线索验证失败待确认", sub: "线索数据库 · 验证状态", status: "待确认", tone: "warning", time: "昨天", path: "/leads/database" },
  { id: "t5", title: "澳大利亚采集任务执行失败", sub: "采集任务 · TASK-260902-008", status: "失败", tone: "danger", time: "昨天", path: "/leads/tasks" },
];

/* ===== 最近动态（演示数据） ===== */
const ACTIVITIES: TodoItem[] = [
  { id: "a1", title: "新加坡搅拌站采集完成，新增 42 条线索", sub: "批次 B20261015-SG-01 · Google Places", status: "已完成", tone: "success", time: "10 分钟前", path: "/leads/logs" },
  { id: "a2", title: "Euro-Concrete Pte Ltd 入库", sub: "线索数据库 · 新加坡", status: "新线索", tone: "primary", time: "26 分钟前", path: "/leads/database" },
  { id: "a3", title: "马来西亚建材企业采集中（35%）", sub: "采集任务 · TASK-260914-003", status: "运行中", tone: "running", time: "进行中", path: "/leads/tasks" },
  { id: "a4", title: "Alliance Concrete 复核确认为有效线索", sub: "线索数据库 · 人工复核", status: "已确认", tone: "success", time: "1 小时前", path: "/leads/database" },
  { id: "a5", title: "越南建材经销商采集完成，新增 12 条线索", sub: "批次 B20261014-VN-01 · Google Places", status: "已完成", tone: "success", time: "昨天 01:30", path: "/leads/logs" },
];

/** 工作台首页：品牌展示 + 业务入口 + 运营概览 + 待办与动态 */
export default function WorkbenchPage() {
  const navigate = useNavigate();

  return (
    <div className="wb">
      <div className="wb__inner">
        {/* 第一区域：企业品牌展示 */}
        <section className="wb-brand">
          <h1 className="wb-brand__name">绿磐科技</h1>
          <div className="wb-brand__sub">企业运营工作台</div>
          <div className="wb-brand__line" />
        </section>

        {/* 第二区域：核心业务快捷入口 */}
        <section className="wb-entries">
          {ENTRIES.map(({ path, name, desc, linkText, icon: Icon }) => (
            <Link key={path} to={path} className="wb-entry">
              <span className="wb-entry__icon">
                <Icon size={22} />
              </span>
              <span className="wb-entry__name">{name}</span>
              <span className="wb-entry__desc">{desc}</span>
              <span className="wb-entry__link">
                {linkText} <ChevronRightIcon size={14} />
              </span>
            </Link>
          ))}
        </section>

        {/* 第三区域：企业运营概览 */}
        <section className="wb-stats">
          {STATS.map((s) => (
            <div key={s.name} className="wb-stat">
              <div className="wb-stat__name">
                {s.name}
                {s.demo && <Tag tone="neutral">演示</Tag>}
                {s.pending && <Tag tone="neutral">待接入</Tag>}
              </div>
              <div className={`wb-stat__value${s.pending ? " wb-stat__value--pending" : ""}`}>
                {s.value}
              </div>
            </div>
          ))}
        </section>

        {/* 第四区域：待办事项与最近动态 */}
        <section className="wb-panels">
          <div className="wb-panel">
            <div className="wb-panel__head">
              <span className="wb-panel__title">待办事项</span>
              <button className="wb-panel__more" onClick={() => navigate("/leads/database")}>
                查看全部
              </button>
            </div>
            {TODOS.length > 0 ? (
              <div className="wb-list">
                {TODOS.map((t) => (
                  <div key={t.id} className="wb-list__item" onClick={() => navigate(t.path)}>
                    <div className="wb-list__main">
                      <div className="wb-list__title">{t.title}</div>
                      <div className="wb-list__sub">{t.sub}</div>
                    </div>
                    <div className="wb-list__side">
                      <Tag tone={t.tone}>{t.status}</Tag>
                      <span className="wb-list__time">{t.time}</span>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="empty">
                <div className="empty__title">暂无待办事项</div>
                <div className="empty__desc">所有事项均已处理完毕</div>
              </div>
            )}
          </div>

          <div className="wb-panel">
            <div className="wb-panel__head">
              <span className="wb-panel__title">最近动态</span>
              <button className="wb-panel__more" onClick={() => navigate("/leads/logs")}>
                查看全部
              </button>
            </div>
            {ACTIVITIES.length > 0 ? (
              <div className="wb-list">
                {ACTIVITIES.map((a) => (
                  <div key={a.id} className="wb-list__item" onClick={() => navigate(a.path)}>
                    <div className="wb-list__main">
                      <div className="wb-list__title">{a.title}</div>
                      <div className="wb-list__sub">{a.sub}</div>
                    </div>
                    <div className="wb-list__side">
                      <Tag tone={a.tone}>{a.status}</Tag>
                      <span className="wb-list__time">{a.time}</span>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="empty">
                <div className="empty__title">暂无最近动态</div>
                <div className="empty__desc">业务活动产生后将在此展示</div>
              </div>
            )}
          </div>
        </section>
      </div>
    </div>
  );
}
