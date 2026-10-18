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
      title="D1.4-A隔离复核：线索读与人工复核接线；任务/日志只读，其余页面和写操作仍Mock/未接入。演示进入不是员工认证。">{live?(connection.session?"隔离 API":"API 未连接"):"Mock · 未接线"}</div>
    {blocked && <div role="alert" style={{ position: "fixed", top: 16, right: 16, zIndex: 4000,
      padding: 16, background: "var(--bg-primary, white)", boxShadow: "0 4px 20px #0003", borderRadius: 8 }}>
      隔离演示：外部网站和地图尚未接入，未打开或发送地址。
      <button className="btn" onClick={() => setBlocked(false)}>关闭</button>
    </div>}
  </>;
}
