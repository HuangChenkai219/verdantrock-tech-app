import { useState } from "react";
import { Switch } from "../../components/ui/Switch";
import { Tag } from "../../components/ui/Tag";
import { toast } from "../../components/ui/Toast";

interface NotifyItem {
  key: string;
  name: string;
  desc: string;
  on: boolean;
  /** 适合汇总的通知提供频率选择 */
  frequency?: boolean;
  /** 企业级强制策略：员工不可关闭 */
  enforced?: boolean;
}

const INITIAL: Record<string, NotifyItem[]> = {
  general: [
    { key: "enable", name: "启用软件通知", desc: "总开关，关闭后不再接收任何软件通知", on: true },
    { key: "desktop", name: "桌面系统通知", desc: "通过 Windows / macOS 系统通知中心推送", on: true },
    { key: "inapp", name: "软件内消息提醒", desc: "软件内右上角通知铃铛与消息列表", on: true },
    { key: "sound", name: "通知提示音", desc: "收到通知时播放提示音", on: false },
    { key: "critical", name: "重要异常提醒", desc: "数据源失效、额度阻断等关键异常，企业级强制开启", on: true, enforced: true },
  ],
  leads: [
    { key: "taskDone", name: "采集任务完成通知", desc: "任务正常结束后通知", on: true, frequency: true },
    { key: "taskFailed", name: "采集任务失败通知", desc: "任务执行失败时及时提醒", on: true },
    { key: "newLeads", name: "新线索采集通知", desc: "有新企业线索入库时通知", on: false, frequency: true },
    { key: "review", name: "待人工复核提醒", desc: "有待复核线索积压时提醒", on: true, frequency: true },
    { key: "sourceError", name: "数据源异常提醒", desc: "数据源连接失败或授权失效时及时提醒", on: true, enforced: true },
    { key: "quota", name: "API 额度不足提醒", desc: "达到额度预警线时及时提醒", on: true, enforced: true },
    { key: "digest", name: "每日采集结果摘要", desc: "每天汇总一次采集成果", on: true, frequency: true },
  ],
};

const FREQS = ["实时通知", "每日汇总", "关闭通知"];

/** 通知设置：个人偏好自动保存；企业强制策略不可关闭 */
export default function NotificationsPage() {
  const [groups, setGroups] = useState(INITIAL);

  const update = (group: string, key: string, patch: Partial<NotifyItem>) => {
    setGroups((g) => ({
      ...g,
      [group]: g[group].map((i) => (i.key === key ? { ...i, ...patch } : i)),
    }));
    toast.success("通知偏好已自动保存（演示）");
  };

  const renderGroup = (group: string, title: string, desc: string) => (
    <div className="setting-group">
      <div className="setting-group__title">{title}</div>
      <div className="setting-group__desc">{desc}</div>
      {groups[group].map((item) => (
        <div key={item.key} className="setting-row">
          <div className="setting-row__main">
            <div className="setting-row__name">
              {item.name}{" "}
              {item.enforced && <Tag tone="primary">企业强制</Tag>}
            </div>
            <div className="setting-row__desc">{item.desc}</div>
          </div>
          <div className="setting-row__control">
            {item.frequency && item.on && (
              <select
                className="select"
                defaultValue="实时通知"
                onChange={() => toast.success("通知频率已自动保存（演示）")}
              >
                {FREQS.map((f) => <option key={f}>{f}</option>)}
              </select>
            )}
            <Switch
              checked={item.on}
              disabled={item.enforced}
              label={item.name}
              onChange={(on) => update(group, item.key, { on })}
            />
          </div>
        </div>
      ))}
    </div>
  );

  return (
    <div className="settings-page">
      <div>
        <div className="settings-page__title">通知设置</div>
        <div className="settings-page__desc">
          Mock 通知设置仅本页临时演示；未保存到后台、未发送通知，也不代表真实企业策略
        </div>
      </div>

      {renderGroup("general", "通用通知", "软件级通知的基础开关")}
      {renderGroup("leads", "线索采集通知", "采集任务、线索入库与数据源状态相关通知")}

      <div className="setting-group">
        <div className="setting-group__title">其他模块通知</div>
        <div className="setting-group__desc">客户管理、材料研发等模块的通知设置将随模块功能上线后在此扩展</div>
        <div className="setting-row">
          <div className="setting-row__main">
            <div className="setting-row__name" style={{ color: "var(--color-text-tertiary)" }}>
              客户管理 / 材料研发
            </div>
            <div className="setting-row__desc">暂未开放 · 预留扩展位置</div>
          </div>
          <div className="setting-row__control">
            <Tag tone="neutral">待接入</Tag>
          </div>
        </div>
      </div>
    </div>
  );
}
