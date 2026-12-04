import {Link} from 'react-router-dom';
import {Table} from '../components/ui/Table';
import {ConnectionBar,ErrorNotice} from './connection';
import {useSummary,ReviewQueue} from './ExperiencePanels';
export function ConnectedOverview(){
    const summary=useSummary(), data=summary.data, budget=data?.daily_acra_budget;
    const stats=[
        ['登记候选',data?.candidate_count], ['待复核',data?.pending_review], ['运行任务',data?.active_runs],
        ['待对账任务',data?.needs_reconciliation], ['正式线索',data?.formal_leads], ['已转为客户的线索',data?.converted_leads],
    ] as const;
    return <div className="page" data-live-overview>
        <header className="page__header"><h1 className="page__title">采集总览</h1><button className="btn" onClick={summary.refresh}>刷新总览</button></header>
        <ConnectionBar control/><ErrorNotice error={summary.error}/>
        <div className="stat-grid">{stats.map(([label,value])=><div className="stat-card" key={label}><div>
            <div className="stat-card__name">{label}</div><div className="stat-card__value">{value??'未知'}</div>
        </div></div>)}</div>
        {budget&&<p>ACRA 内部日额度 {budget.used} / {budget.maximum}，剩余 {budget.remaining} · UTC 00:00 重置</p>}
        {data?.candidate_basis==='authorized_acra_cases'&&<p>登记候选按合规保留且获准查看的企业去重。待复核按观察记录计数。</p>}
        {data?.formal_counts_partial&&<p>当前正式线索或转化统计暂无法核验。</p>}
        <div className="overview-grid"><div className="card"><h3>最近执行</h3>
            <Table columns={[{key:'execution_id',title:'执行ID',width:240},{key:'provider',title:'来源'},{key:'status',title:'状态'},{key:'created_at',title:'时间'}]} data={data?.recent_runs||[]} rowKey={r=>r.execution_id}/>
            <Link className="btn" to="/leads/logs">查看运行详情</Link>
        </div><div className="card"><h3>最近异常</h3>
            {data?.worker_partial&&<p>执行统计未完整读取。</p>}
            {(data?.alerts||[]).map(a=><p key={a.execution_id}><Link className="link" to="/leads/logs">{a.execution_id}</Link> · {a.status} · {a.error_code}</p>)}
        </div></div><ReviewQueue/>
    </div>;
}
