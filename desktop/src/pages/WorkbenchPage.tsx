import {useWorkbench} from '../system/workbench-client';
import {ConnectionBar,ErrorNotice} from '../api/connection';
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

/* ===== 服务端当前权限范围内的独立模块快照 ===== */


/* ===== 当前后台批次的业务链接 ===== */
interface TodoItem {
  id: string;
  title: string;
  sub: string;
  status: string;
  tone: TagTone;
  time: string;
  path: string;
}



/* ===== 服务端记录的最近活动 ===== */


/** 工作台首页：品牌展示 + 业务入口 + 运营概览 + 待办与动态 */
export default function WorkbenchPage() {
  const navigate = useNavigate();const summary=useWorkbench();const data=summary.data;
  const STATS=[{name:'当前范围登记候选',value:data?.leads?.data?.candidate_count,module:'leads'},{name:'正式线索',value:data?.leads?.data?.formal_leads,module:'leads'},{name:'已转为客户的线索',value:data?.leads?.data?.converted_leads,module:'leads'},{name:'当前国家客户',value:data?.crm?.data?.customers,module:'crm'},{name:'进行中研发项目',value:data?.material?.data?.active_projects,module:'material'},{name:'未完成研发计划',value:data?.material?.data?.open_plans,module:'material'}];
  const TODOS:TodoItem[]=[...(data?.leads?.data?.review_items||[]).slice(0,4).map(r=>({id:'lead:'+r.id,title:`候选 ${r.candidate_id.slice(0,8)}… 待核实`,sub:`行业 ${r.confirmations.industry||'unknown'} · 生产 ${r.confirmations.production||'unknown'} · 工厂 ${r.confirmations.factory||'unknown'}`,status:'待核实',tone:'warning' as const,time:'当前返回批次',path:'/leads/database?lead='+encodeURIComponent(r.id)})),...(data?.followups?.data?.items||[]).filter(r=>r.value.status==='planned').slice(0,4).map(r=>({id:'follow:'+r.id,title:r.value.content,sub:`客户 ${r.value.customer_id} · 跟进记录 ${r.id}`,status:'待跟进',tone:'warning' as const,time:r.value.due_at,path:'/customers/follow?customer='+encodeURIComponent(r.value.customer_id)})),...(data?.opportunities?.data?.items||[]).filter(r=>!['won','lost'].includes(r.value.stage)).slice(0,4).map(r=>({id:'opp:'+r.id,title:r.value.title,sub:`预计 ${r.value.amount} ${r.value.currency}`,status:r.value.stage,tone:'primary' as const,time:r.value.expected_close_at||'时间未定',path:'/customers/opps?opportunity='+encodeURIComponent(r.id)})),...(data?.plans?.data?.items||[]).filter(r=>!['completed','cancelled'].includes(String(r.value.status))).slice(0,4).map(r=>({id:'plan:'+r.id,title:String(r.value.name||r.id),sub:'研发计划 · '+r.id,status:String(r.value.status),tone:'neutral' as const,time:String(r.value.due_date||'时间未定'),path:'/material/plan?kind=plan&id='+encodeURIComponent(r.id)}))];
  const ACTIVITIES:TodoItem[]=[...(data?.leads?.data?.recent_runs||[]).slice(0,4).map(r=>({id:'run:'+r.execution_id,title:`任务 ${r.plan_id.slice(0,8)}…`,sub:r.execution_id,status:r.status,tone:'neutral' as const,time:r.created_at,path:'/leads/logs'})),...(data?.followups?.data?.items||[]).slice(-4).map(r=>({id:'follow:'+r.id,title:r.value.content,sub:'客户跟进 · '+r.value.customer_id,status:r.value.status,tone:'neutral' as const,time:r.created_at,path:'/customers/follow?customer='+encodeURIComponent(r.value.customer_id)})),...(data?.projects?.data?.items||[]).slice(-4).map(r=>({id:'project:'+r.id,title:String(r.value.name||r.id),sub:'研发项目 · '+r.id,status:String(r.value.status||'未知'),tone:'neutral' as const,time:r.updated_at,path:'/material/products?kind=project&id='+encodeURIComponent(r.id)})),...(data?.notifications?.data?.items||[]).slice(-4).map(r=>({id:'notification:'+r.id,title:r.value.event,sub:'个人后台通知 · '+r.value.resource_id,status:r.value.read?'已读':'未读',tone:'neutral' as const,time:r.created_at,path:'/settings/notifications'}))].sort((a,b)=>b.time.localeCompare(a.time));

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

        <ConnectionBar control/><ErrorNotice error={summary.error}/><button className="btn" onClick={summary.refresh}>刷新真实工作台</button><p>线索与CRM为当前身份首个授权国家 {summary.country||'未知'}；研发为当前权限可读范围。候选、客户和研发记录分别计量，不跨模块或国家相加；待办与动态仅展示各接口当前有界批次，今日新增、全量待办与趋势未知。</p>
        {data&&(['leads','crm','material','followups','opportunities','plans','projects','notifications'] as const).map(key=><div key={key} data-workbench-module={key}>{data[key]?.error&&<span>{({leads:'线索采集',crm:'客户统计',material:'研发统计',followups:'客户跟进',opportunities:'客户商机',plans:'研发计划',projects:'研发项目',notifications:'个人通知'})[key]}：状态未知</span>}<ErrorNotice error={data[key]?.error??null}/></div>)}
        {/* 第三区域：企业运营概览 */}
        <section className="wb-stats">
          {STATS.map((s) => (
            <div key={s.name} className="wb-stat" data-workbench-stat={s.module}>
              <div className="wb-stat__name">
                {s.name}
                {s.value==null && <Tag tone="neutral">未知</Tag>}
              </div>
              <div className={`wb-stat__value${s.value==null ? " wb-stat__value--pending" : ""}`}>
                {s.value??'未知'}
              </div>
            </div>
          ))}
        </section>

        {/* 第四区域：待办事项与最近动态 */}
        <section className="wb-panels">
          <div className="wb-panel">
            <div className="wb-panel__head">
              <span className="wb-panel__title">待办事项</span>
              <button className="wb-panel__more" onClick={() => navigate("/customers/follow")}>
                客户跟进
              </button>
            </div>
            {TODOS.length > 0 ? (
              <div className="wb-list">
                {TODOS.map((t) => (
                  <div key={t.id} className="wb-list__item" role="link" tabIndex={0} onKeyDown={e=>{if(e.key==='Enter')navigate(t.path);}} onClick={() => navigate(t.path)}>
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
                <div className="empty__title">{summary.loading?'正在读取待办':'当前批次未返回待办'}</div>
                <div className="empty__desc">失败或无权限模块保持未知；当前批次为空不代表全量无待办。</div>
              </div>
            )}
          </div>

          <div className="wb-panel">
            <div className="wb-panel__head">
              <span className="wb-panel__title">最近动态</span>
              <button className="wb-panel__more" onClick={() => navigate("/settings/notifications")}>
                个人通知
              </button>
            </div>
            {ACTIVITIES.length > 0 ? (
              <div className="wb-list">
                {ACTIVITIES.map((a) => (
                  <div key={a.id} className="wb-list__item" role="link" tabIndex={0} onKeyDown={e=>{if(e.key==='Enter')navigate(a.path);}} onClick={() => navigate(a.path)}>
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
                <div className="empty__title">{summary.loading?'正在读取动态':'当前批次未返回动态'}</div>
                <div className="empty__desc">读取失败或无权限模块保持未知，当前批次为空不代表全量无活动。</div>
              </div>
            )}
          </div>
        </section>
      </div>
    </div>
  );
}
