import { useEffect, useState } from "react";
import { HashRouter, Routes, Route, Navigate } from "react-router-dom";
import { AppLayout } from "./layouts/AppLayout";
import { NAV_ITEMS } from "./config/nav";
import { LoginScreen } from "./pages/settings/LoginScreen";
import { isAuthed, onSignOut, signIn } from "./utils/prefs";
import { WorkspacePicker } from "./workspaces/WorkspacePicker";
import { useConnection } from "./api/connection";

export default function App() {
  const [authed, setAuthed] = useState(isAuthed);
  const connection=useConnection();
  const workspaces=<WorkspacePicker initialOpen={connection.error?.code==='connection_not_configured'}/>;

  useEffect(() => onSignOut(() => setAuthed(false)), []);

  if (!authed) {
    return (
      <>{workspaces}<LoginScreen
        onSuccess={() => {
          signIn();
          setAuthed(true);
        }}
      /></>
    );
  }

  return (
    <>{workspaces}<HashRouter>
      <Routes>
        <Route element={<AppLayout />}>
          {/* 路由由导航配置驱动；nested 模块注册为 path/* 以承载子路由 */}
          {NAV_ITEMS.map(({ path, page: Page, nested }) => (
            <Route
              key={path}
              path={nested ? `${path}/*` : path}
              element={<Page />}
            />
          ))}
          <Route path="*" element={<Navigate to="/workbench" replace />} />
        </Route>
      </Routes>
    </HashRouter></>
  );
}
