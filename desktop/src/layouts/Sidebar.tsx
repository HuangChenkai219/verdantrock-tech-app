import { NavLink } from "react-router-dom";
import { NAV_ITEMS } from "../config/nav";

/** 左侧固定竖向导航栏，企业微信风格：图标在上、文字在下 */
export function Sidebar() {
  return (
    <nav className="sidebar">
      {NAV_ITEMS.map(({ path, label, icon: Icon }) => (
        <NavLink
          key={path}
          to={path}
          className={({ isActive }) =>
            `sidebar__item${path === "/settings" ? " sidebar__item--bottom" : ""}${isActive ? " sidebar__item--active" : ""}`
          }
        >
          <Icon size={24} className="sidebar__icon" />
          <span className="sidebar__label">{label}</span>
        </NavLink>
      ))}
    </nav>
  );
}
