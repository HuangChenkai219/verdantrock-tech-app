import { useState } from "react";
import { Link } from "react-router-dom";
import { Switch } from "../../components/ui/Switch";
import { Tag } from "../../components/ui/Tag";
import { Modal } from "../../components/ui/Modal";
import { toast } from "../../components/ui/Toast";
import { AlertIcon, ChevronRightIcon, PlusIcon, CloseIcon } from "../../components/ui/icons";

interface LeadsSettings {
  // A 自动采集
  autoCollect: boolean;
  dailyRuns: number;
  period: string;
  customTimes: string[];
  timezone: string;
  maxConcurrent: number;
  retryMode: "none" | "auto";
  retryMax: number;
  retryInterval: number;
  // B 额度
  dailyLeadLimit: number;
  dailyApiBudget: number;
  sourceQuotas: { id: string; name: string; limit: number; unit: string }[];
  warnPercent: number;
  onExceed: string;
  // C 运行规则
  timeoutMin: number;
  globalConcurrent: number;
  pausePolicy: string;
  failPolicy: string;
  logRetention: string;
  // D 数据处理与同步
  autoDedup: boolean;
  crossVerify: boolean;
  manualReview: boolean;
  autoSync: boolean;
  syncTarget: string;
  syncFailNotify: boolean;
  // E 安全
  autoPauseOnError: boolean;
  failThreshold: number;
  sourceErrorNotify: boolean;
  overuseProtect: boolean;
  failRecordRetention: string;
  dangerConfirm: boolean;
}

const INITIAL: LeadsSettings = {
  autoCollect: true,
  dailyRuns: 3,
  period: "自定义时间",
  customTimes: ["02:00", "14:00", "22:00"],
  timezone: "Asia/Singapore（UTC+8）",
  maxConcurrent: 3,
  retryMode: "auto",
  retryMax: 2,
  retryInterval: 30,
  dailyLeadLimit: 500,
  dailyApiBudget: 9000,
  sourceQuotas: [
    { id: "google", name: "Google Places", limit: 8000, unit: "请求数/日" },
    { id: "overture", name: "Overture Maps", limit: 0, unit: "开放数据 · 不限量" },
    { id: "amap", name: "高德地图", limit: 30000, unit: "请求数/日" },
    { id: "acra", name: "新加坡 ACRA", limit: 500, unit: "查询数/日" },
  ],
  warnPercent: 80,
  onExceed: "暂停相关任务并通知",
  timeoutMin: 30,
  globalConcurrent: 3,
  pausePolicy: "失败后自动暂停，人工确认后恢复",
  failPolicy: "记录日志并通知管理员",
  logRetention: "90 天",
  autoDedup: true,
  crossVerify: true,
  manualReview: true,
  autoSync: false,
  syncTarget: "E-teams（泛微）",
  syncFailNotify: true,
  autoPauseOnError: true,
  failThreshold: 3,
  sourceErrorNotify: true,
  overuseProtect: true,
  failRecordRetention: "180 天",
  dangerConfirm: true,
};

/** 数值范围校验表 */
const RANGES: Record<string, [number, number, string]> = {
  dailyRuns: [1, 10, "每日采集次数范围为 1–10"],
  maxConcurrent: [1, 8, "最大并发任务数范围为 1–8"],
  retryMax: [1, 5, "最大重试次数范围为 1–5"],
  retryInterval: [5, 120, "重试间隔范围为 5–120 分钟"],
  dailyLeadLimit: [10, 5000, "每日线索上限范围为 10–5000"],
  dailyApiBudget: [100, 100000, "每日 API 额度范围为 100–100000"],
  warnPercent: [50, 95, "预警比例范围为 50–95%"],
  timeoutMin: [5, 180, "任务超时范围为 5–180 分钟"],
  globalConcurrent: [1, 8, "全局并发上限范围为 1–8"],
  failThreshold: [1, 10, "连续失败阈值范围为 1–10 次"],
};

/** 线索采集模块全局设置（管理员参数；国家/关键词等明细在模块内「采集配置」维护） */
export default function LeadsSettingsPage() {
  const [s, setS] = useState<LeadsSettings>(INITIAL);
  const [dirty, setDirty] = useState(false);
  const [pauseAllOpen, setPauseAllOpen] = useState(false);

  const set = <K extends keyof LeadsSettings>(key: K, value: LeadsSettings[K]) => {
    setS((prev) => ({ ...prev, [key]: value }));
    setDirty(true);
  };

  const numInput = (key: keyof typeof RANGES & keyof LeadsSettings) => (
    <input
      className="input"
      type="number"
      value={s[key] as number}
      min={RANGES[key][0]}
      max={RANGES[key][1]}
      onChange={(e) => set(key, Number(e.target.value) as never)}
    />
  );

  const save = () => {
    for (const key of Object.keys(RANGES) as (keyof typeof RANGES & keyof LeadsSettings)[]) {
      const v = s[key] as number;
      const [min, max, msg] = RANGES[key];
      if (Number.isNaN(v) || v < min || v > max) {
        toast.error(msg);
        return;
      }
    }
    setDirty(false);
    toast.success("设置已保存，将在下一轮采集计划生效（演示，待接入后端持久化）");
  };

  const row = (name: string, desc: string, control: React.ReactNode) => (
    <div className="setting-row">
      <div className="setting-row__main">
        <div className="setting-row__name">{name}</div>
        <div className="setting-row__desc">{desc}</div>
      </div>
      <div className="setting-row__control">{control}</div>
    </div>
  );

  const switchRow = (name: string, desc: string, key: keyof LeadsSettings) =>
    row(name, desc, (
      <Switch checked={s[key] as boolean} label={name} onChange={(v) => set(key, v as never)} />
    ));

  return (
    <div className="settings-page">
      <div>
        <div className="settings-page__title">线索采集设置</div>
        <div className="settings-page__desc">
          全局运行规则与额度控制 · 国家、关键词、任务明细请在模块内「采集配置」维护
        </div>
      </div>

      <div className="admin-note">
        <AlertIcon size={14} />
        本页参数影响全局采集行为，需管理员权限；修改以「保存更改」为准，并记录审计日志（接口预留）
      </div>

      {/* A 自动采集设置 */}
      <div className="setting-group">
        <div className="setting-group__title">自动采集</div>
        <div className="setting-group__desc">控制自动采集计划的全局开关与执行节奏</div>
        {switchRow("启用自动采集", "关闭后所有定时采集计划暂停，手动运行不受影响", "autoCollect")}
        {row("每日采集次数", "每日计划执行次数（区别于实际完成次数）", numInput("dailyRuns"))}
        {row("自动执行时间", "选择执行时段；自定义可添加多个具体时间", (
          <select className="select" value={s.period} onChange={(e) => set("period", e.target.value)}>
            <option>上午</option><option>下午</option><option>晚上</option><option>自定义时间</option>
          </select>
        ))}
        {s.period === "自定义时间" && (
          <div className="setting-row">
            <div className="setting-row__main">
              <div className="setting-row__desc" style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
                {s.customTimes.map((t, i) => (
                  <span key={t} className="tag tag--primary" style={{ height: 26 }}>
                    <input
                      type="time"
                      value={t}
                      style={{ border: "none", background: "none", color: "inherit", font: "inherit", width: 74 }}
                      onChange={(e) =>
                        set("customTimes", s.customTimes.map((x, j) => (j === i ? e.target.value : x)))
                      }
                    />
                    <CloseIcon
                      size={12}
                      style={{ cursor: "pointer" }}
                      onClick={() => set("customTimes", s.customTimes.filter((_, j) => j !== i))}
                    />
                  </span>
                ))}
                <button
                  className="btn btn--sm"
                  onClick={() => set("customTimes", [...s.customTimes, "12:00"])}
                >
                  <PlusIcon size={12} /> 添加时间
                </button>
              </div>
            </div>
          </div>
        )}
        {row("自动采集时区", "计划任务按此时区计算执行时间", (
          <select className="select" value={s.timezone} onChange={(e) => set("timezone", e.target.value)}>
            <option>Asia/Singapore（UTC+8）</option>
            <option>Asia/Shanghai（UTC+8）</option>
            <option>Asia/Dubai（UTC+4）</option>
            <option>Europe/Berlin（UTC+1）</option>
          </select>
        ))}
        {row("最大并发任务数", "同时执行的采集任务数量上限", numInput("maxConcurrent"))}
        {row("失败重试策略", "数据源授权限制禁止重试的任务不受此设置影响", (
          <>
            <select
              className="select"
              value={s.retryMode}
              onChange={(e) => set("retryMode", e.target.value as "none" | "auto")}
            >
              <option value="none">不自动重试</option>
              <option value="auto">按策略自动重试</option>
            </select>
            {s.retryMode === "auto" && (
              <>
                {numInput("retryMax")} 次
                {numInput("retryInterval")} 分钟
              </>
            )}
          </>
        ))}
      </div>

      {/* B 采集额度管理 */}
      <div className="setting-group">
        <div className="setting-group__title">采集额度</div>
        <div className="setting-group__desc">
          额度不能超过第三方数据源的真实服务限制；不同数据源按各自计量单位统计
        </div>
        {row("每日最大采集线索数", "每日允许新增入库的线索总量上限", numInput("dailyLeadLimit"))}
        {row("每日最大 API 调用额度", "所有数据源合计的每日请求预算", numInput("dailyApiBudget"))}
        {s.sourceQuotas.map((q, i) =>
          row(q.name, q.unit, q.limit > 0 ? (
            <input
              className="input"
              type="number"
              value={q.limit}
              min={0}
              onChange={(e) =>
                set("sourceQuotas", s.sourceQuotas.map((x, j) => (j === i ? { ...x, limit: Number(e.target.value) } : x)))
              }
            />
          ) : (
            <Tag tone="neutral">不限量</Tag>
          ))
        )}
        {row("额度预警", "达到每日额度的该比例时发出提醒", <>{numInput("warnPercent")} %</>)}
        {row("达到额度后的操作", "额度用尽时系统的默认行为", (
          <select className="select" value={s.onExceed} onChange={(e) => set("onExceed", e.target.value)}>
            <option>暂停相关任务并通知</option>
            <option>仅发送额度不足通知</option>
            <option>等待下一额度周期自动恢复</option>
          </select>
        ))}
        <div className="setting-row" style={{ alignItems: "flex-start" }}>
          <div className="setting-row__main">
            <div className="setting-row__name">额度使用情况</div>
            <div className="setting-row__desc">每日 00:00（采集时区）重置</div>
          </div>
          <div style={{ flex: 1, maxWidth: 380, display: "flex", flexDirection: "column", gap: 10 }}>
            <div className="quota-line">
              <span style={{ width: 96 }}>Google Places</span>
              <div className="progress"><div className="progress__bar progress__bar--warning" style={{ width: "82%" }} /></div>
              <span className="quota-line__num">6,560 / 8,000</span>
            </div>
            <div className="quota-line">
              <span style={{ width: 96 }}>高德地图</span>
              <div className="progress"><div className="progress__bar" style={{ width: "34%" }} /></div>
              <span className="quota-line__num">10,200 / 30,000</span>
            </div>
            <div className="quota-line">
              <span style={{ width: 96 }}>ACRA</span>
              <div className="progress"><div className="progress__bar" style={{ width: "0%" }} /></div>
              <span className="quota-line__num">暂无统计</span>
            </div>
            <div style={{ fontSize: "var(--font-size-xs)", color: "var(--color-text-tertiary)" }}>
              演示数据 · 用量统计接口待接入
            </div>
          </div>
        </div>
      </div>

      {/* C 全球任务运行规则 */}
      <div className="setting-group">
        <div className="setting-group__title">任务运行规则</div>
        <div className="setting-group__desc">
          优先级：数据源授权/系统安全上限 ＞ 全局规则 ＞ 国家/地区规则 ＞ 单任务覆盖；任务级覆盖不得突破配额与合规限制
        </div>
        {row("默认任务超时时间", "超过该时长的任务将被终止并记录（分钟）", numInput("timeoutMin"))}
        {row("默认并发执行上限", "全局并发默认值，可被任务级参数在允许范围内覆盖", numInput("globalConcurrent"))}
        {row("自动采集暂停/恢复策略", "异常发生时计划任务的处理方式", (
          <select className="select" value={s.pausePolicy} onChange={(e) => set("pausePolicy", e.target.value)}>
            <option>失败后自动暂停，人工确认后恢复</option>
            <option>失败后自动暂停，次日自动恢复</option>
            <option>仅告警不暂停</option>
          </select>
        ))}
        {row("任务失败处理策略", "单次任务失败后的默认动作", (
          <select className="select" value={s.failPolicy} onChange={(e) => set("failPolicy", e.target.value)}>
            <option>记录日志并通知管理员</option>
            <option>仅记录日志</option>
            <option>记录日志并自动重排队</option>
          </select>
        ))}
        {row("默认日志保留期限", "超期日志自动归档清理", (
          <select className="select" value={s.logRetention} onChange={(e) => set("logRetention", e.target.value)}>
            <option>30 天</option><option>90 天</option><option>180 天</option><option>365 天</option>
          </select>
        ))}
      </div>

      {/* D 数据处理与同步 */}
      <div className="setting-group">
        <div className="setting-group__title">数据处理与同步</div>
        <div className="setting-group__desc">
          数据质量审核与合规规则始终有效；去重/验证明细规则请在
          <Link to="/leads/config" className="link"> 采集配置 <ChevronRightIcon size={12} style={{ verticalAlign: -2 }} /></Link>
          中维护
        </div>
        {switchRow("启用自动去重", "按名称 / 电话 / 地址规则自动合并重复线索", "autoDedup")}
        {switchRow("启用跨来源交叉验证", "多数据源命中的企业自动标记为多源匹配", "crossVerify")}
        {switchRow("允许进入人工复核队列", "验证不通过的线索进入待复核而非直接丢弃", "manualReview")}
        {switchRow("启用自动同步", "复核通过的线索自动同步到目标系统", "autoSync")}
        {s.autoSync &&
          row("默认同步目标", "目前仅支持 E-teams，更多目标系统预留", (
            <select className="select" value={s.syncTarget} onChange={(e) => set("syncTarget", e.target.value)}>
              <option>E-teams（泛微）</option>
            </select>
          ))}
        {switchRow("同步失败通知", "同步到 E-teams 失败时通知管理员", "syncFailNotify")}
      </div>

      {/* E 运行安全与异常处理 */}
      <div className="setting-group">
        <div className="setting-group__title">运行安全与异常处理</div>
        <div className="setting-group__desc">防止异常任务消耗额度或产生脏数据</div>
        {switchRow("采集异常自动暂停", "任务达到连续失败阈值时自动暂停", "autoPauseOnError")}
        {s.autoPauseOnError && row("连续失败次数阈值", "达到该次数后触发自动暂停", numInput("failThreshold"))}
        {switchRow("数据源异常通知", "数据源连接失败或授权失效时及时提醒", "sourceErrorNotify")}
        {switchRow("超额使用保护", "接近数据源限额时自动降速或暂停", "overuseProtect")}
        {row("失败记录保留期限", "失败任务的详细执行记录保留时长", (
          <select className="select" value={s.failRecordRetention} onChange={(e) => set("failRecordRetention", e.target.value)}>
            <option>90 天</option><option>180 天</option><option>365 天</option>
          </select>
        ))}
        {switchRow("敏感操作二次确认", "暂停全部任务、清空队列等操作需再次确认", "dangerConfirm")}
      </div>

      {/* 危险操作区 */}
      <div className="danger-zone">
        <div className="setting-group__title">危险操作</div>
        <div className="setting-row">
          <div className="setting-row__main">
            <div className="setting-row__name">暂停全部自动采集任务</div>
            <div className="setting-row__desc">立即停止所有定时与进行中的采集计划，需管理员权限</div>
          </div>
          <div className="setting-row__control">
            <button className="btn btn--danger" onClick={() => setPauseAllOpen(true)}>
              暂停全部任务
            </button>
          </div>
        </div>
      </div>

      {/* 保存操作条 */}
      <div className="setting-actions">
        <button className="btn btn--primary" disabled={!dirty} onClick={save}>
          保存更改
        </button>
        <button
          className="btn"
          disabled={!dirty}
          onClick={() => {
            setS(INITIAL);
            setDirty(false);
            toast.info("已还原为保存前的配置");
          }}
        >
          放弃修改
        </button>
        <span className="setting-actions__hint">
          {dirty ? "演示设置已变更 · 不会提交后台或影响采集计划" : "仅本页演示状态 · 未保存到后台，刷新后重置"}
        </span>
      </div>

      {/* 危险操作确认 */}
      <Modal open={pauseAllOpen} title="暂停全部自动采集任务" danger confirmText="确认暂停"
        onClose={() => setPauseAllOpen(false)}
        onConfirm={() => {
          setPauseAllOpen(false);
          toast.warning("已暂停全部自动采集任务（演示）");
        }}>
        <p style={{ fontSize: "var(--font-size-md)", lineHeight: 1.7 }}>
          将立即停止所有定时计划与进行中的采集任务，运行中的分片会被中断。
          <br />
          <span style={{ color: "var(--color-danger)" }}>该操作影响全球所有国家的采集，确认继续吗？</span>
        </p>
      </Modal>
    </div>
  );
}
