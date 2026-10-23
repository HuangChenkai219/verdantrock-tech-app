import { useEffect, useState } from "react";
import { useConnection } from "../api/connection";

export function DemoStatus({live=false}:{live?:boolean}) {
  const connection=useConnection();
  const [blocked, setBlocked] = useState(false);
  useEffect(() => {
    const show = () => setBlocked(true);
    window.addEventListener("d1:external-blocked", show);
    return () => window.removeEventListener("d1:external-blocked", show);
  }, []);
  return <>
    <div data-d1-status={live?"live":"mock"} style={{ position: "fixed", bottom: 76, left: 4, zIndex: 3000, fontSize: 10,
      padding: "2px 5px", borderRadius: 4, background: "var(--bg-primary, white)", color: "var(--text-secondary, #4e5969)" }}
      title="隔离API：当前页面的真实接线、部分与未接线能力以各操作标识和业务回执为准；研发、CRM、线索、工作台及个人设置分别受后端权限限制。其余仍Mock/未接入，保存不等于发布或采集。演示进入不是员工认证。">{live?(connection.session?"隔离 API":"API 未连接"):"Mock · 未接线"}</div>
    {blocked && <div role="alert" style={{ position: "fixed", top: 16, right: 16, zIndex: 4000,
      padding: 16, background: "var(--bg-primary, white)", boxShadow: "0 4px 20px #0003", borderRadius: 8 }}>
      隔离演示：外部网站和地图尚未接入，未打开或发送地址。
      <button className="btn" onClick={() => setBlocked(false)}>关闭</button>
    </div>}
  </>;
}
