import { useEffect, useState } from "react";
import { NavLink } from "react-router-dom";
import { NAV_ITEMS } from "../config/nav";
import { MoonIcon, SunIcon } from "../components/ui/icons";
import { loadPrefs, onPrefsChange, resolveDark, savePrefs } from "../utils/prefs";

/** 左侧固定竖向导航栏，企业微信风格：图标在上、文字在下 */
export function Sidebar() {
  const [dark, setDark] = useState(() => resolveDark(loadPrefs().theme));

  useEffect(() => onPrefsChange((p) => setDark(resolveDark(p.theme))), []);

  const toggleTheme = () => {
    const p = loadPrefs();
    savePrefs({ ...p, theme: dark ? "light" : "dark" });
  };

  return (
    <nav className="sidebar">
      {NAV_ITEMS.map(({ path, label, icon: Icon }) => (
        <NavLink
          key={path}
          to={path}
          className={({ isActive }) =>
            `sidebar__item${isActive ? " sidebar__item--active" : ""}`
          }
        >
          <Icon size={24} className="sidebar__icon" />
          <span className="sidebar__label">{label}</span>
        </NavLink>
      ))}
      <div className="sidebar__spacer" />
      <button
        className="sidebar__item sidebar__theme-toggle"
        onClick={toggleTheme}
        aria-label={dark ? "切换为浅色模式" : "切换为深色模式"}
        title={dark ? "浅色模式" : "深色模式"}
      >
        {dark ? <SunIcon size={20} /> : <MoonIcon size={20} />}
        <span className="sidebar__label">{dark ? "浅色" : "深色"}</span>
      </button>
    </nav>
  );
}
