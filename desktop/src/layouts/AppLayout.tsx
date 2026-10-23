import { Outlet, useLocation } from "react-router-dom";
import { DemoStatus } from "../desktop/DemoStatus";
import { Sidebar } from "./Sidebar";
import { ToastHost } from "../components/ui/Toast";
import "./layout.css";

/** 通用布局：左侧固定导航 + 右侧主内容区 */
export function AppLayout() {
  const {pathname}=useLocation();
  return (
    <div className="app-layout">
      <Sidebar />
      <main className="app-layout__content">
        <Outlet />
      </main>
      <ToastHost />
      <DemoStatus live={pathname.startsWith("/material/")||pathname.startsWith("/customers/")||["/workbench","/leads/overview","/leads/database","/leads/tasks","/leads/logs","/leads/config","/leads/sources","/settings/account","/settings/notifications","/settings/module/leads"].includes(pathname)}/>
    </div>
  );
}
