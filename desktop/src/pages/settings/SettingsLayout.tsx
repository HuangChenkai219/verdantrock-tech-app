import { NavLink, Navigate, Route, Routes } from "react-router-dom";
import type { IconComponent } from "../../types/nav";
import {
  MenuAccountIcon,
  MenuAppearanceIcon,
  MenuModuleIcon,
  MenuNotifyIcon,
} from "../../components/ui/icons";
import AccountPage from "./AccountPage";
import NotificationsPage from "./NotificationsPage";
import LeadsSettingsPage from "./LeadsSettingsPage";
import AppearancePage from "./AppearancePage";
import "./settings.css";

interface SettingsMenuItem {
  path: string;
  label: string;
  icon: IconComponent;
  page: React.ComponentType;
}

/** 设置分类菜单：新增模块设置时在 MODULE_SETTINGS 追加即可 */
const MAIN_ITEMS: SettingsMenuItem[] = [
  { path: "account", label: "账户与安全", icon: MenuAccountIcon, page: AccountPage },
  { path: "notifications", label: "通知设置", icon: MenuNotifyIcon, page: NotificationsPage },
  { path: "appearance", label: "外观设置", icon: MenuAppearanceIcon, page: AppearancePage },
];

const MODULE_SETTINGS: SettingsMenuItem[] = [
  { path: "module/leads", label: "线索采集", icon: MenuModuleIcon, page: LeadsSettingsPage },
];

export default function SettingsLayout() {
  return (
    <div className="settings">
      <aside className="settings-menu">
        <div className="settings-menu__title">系统设置</div>
        {MAIN_ITEMS.slice(0, 2).map(({ path, label, icon: Icon }) => (
          <NavLink
            key={path}
            to={path}
            className={({ isActive }) =>
              `settings-menu__item${isActive ? " settings-menu__item--active" : ""}`
            }
          >
            <Icon size={15} />
            <span>{label}</span>
          </NavLink>
        ))}
        <div className="settings-menu__group">模块设置</div>
        {MODULE_SETTINGS.map(({ path, label, icon: Icon }) => (
          <NavLink
            key={path}
            to={path}
            className={({ isActive }) =>
              `settings-menu__item${isActive ? " settings-menu__item--active" : ""}`
            }
          >
            <Icon size={15} />
            <span>{label}</span>
          </NavLink>
        ))}
        {MAIN_ITEMS.slice(2).map(({ path, label, icon: Icon }) => (
          <NavLink
            key={path}
            to={path}
            className={({ isActive }) =>
              `settings-menu__item${isActive ? " settings-menu__item--active" : ""}`
            }
          >
            <Icon size={15} />
            <span>{label}</span>
          </NavLink>
        ))}
      </aside>
      <section className="settings-body">
        <Routes>
          <Route index element={<Navigate to="account" replace />} />
          {[...MAIN_ITEMS, ...MODULE_SETTINGS].map(({ path, page: Page }) => (
            <Route key={path} path={path} element={<Page />} />
          ))}
          <Route path="*" element={<Navigate to="account" replace />} />
        </Routes>
      </section>
    </div>
  );
}
