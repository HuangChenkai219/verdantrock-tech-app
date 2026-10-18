import { useState } from "react";
import { NavLink, Navigate, Route, Routes } from "react-router-dom";
import type { IconComponent } from "../../types/nav";
import {
  ChevronDownIcon,
  MenuRdAchIcon,
  MenuRdExpIcon,
  MenuRdFileIcon,
  MenuRdOverviewIcon,
  MenuRdPlanIcon,
  MenuRdProductIcon,
} from "../../components/ui/icons";
import MatOverviewPage from "./MatOverviewPage";
import MatProductsPage from "./MatProductsPage";
import MatExperimentsPage from "./MatExperimentsPage";
import MatFilesPage from "./MatFilesPage";
import MatPlanPage from "./MatPlanPage";
import MatResultsPage from "./MatResultsPage";
import "../leads/leads.css";
import "./material.css";

interface MatMenuItem {
  path: string;
  label: string;
  icon: IconComponent;
  page: React.ComponentType;
}

interface MatMenuGroup {
  /** 分组标题（可折叠） */
  title: string;
  items: MatMenuItem[];
}

/** 二级菜单：分组可折叠；新增子页面时在对应分组追加一项即可 */
const MENU_GROUPS: MatMenuGroup[] = [
  {
    title: "研发工作区",
    items: [
      { path: "overview", label: "研发总览", icon: MenuRdOverviewIcon, page: MatOverviewPage },
      { path: "products", label: "产品与项目", icon: MenuRdProductIcon, page: MatProductsPage },
    ],
  },
  {
    title: "研发过程",
    items: [
      { path: "experiments", label: "试验记录", icon: MenuRdExpIcon, page: MatExperimentsPage },
      { path: "files", label: "研发文件库", icon: MenuRdFileIcon, page: MatFilesPage },
      { path: "plan", label: "研发计划", icon: MenuRdPlanIcon, page: MatPlanPage },
    ],
  },
  {
    title: "研发沉淀",
    items: [{ path: "results", label: "研发成果", icon: MenuRdAchIcon, page: MatResultsPage }],
  },
];

const ALL_ITEMS = MENU_GROUPS.flatMap((g) => g.items);

export default function MaterialLayout() {
  const [collapsed, setCollapsed] = useState<Record<string, boolean>>({});

  return (
    <div className="module">
      <aside className="module-menu">
        <div className="module-menu__header">
          <span className="module-menu__title">材料研发</span>
          <span className="module-menu__badge">演示数据</span>
        </div>
        <nav className="module-menu__nav">
          {MENU_GROUPS.map((group) => {
            const isCollapsed = collapsed[group.title];
            return (
              <div key={group.title} className="mat-menu__group">
                <div
                  className="mat-menu__group-title"
                  onClick={() => setCollapsed((s) => ({ ...s, [group.title]: !s[group.title] }))}
                  role="button"
                  tabIndex={0}
                  aria-expanded={!isCollapsed}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      setCollapsed((s) => ({ ...s, [group.title]: !s[group.title] }));
                    }
                  }}
                >
                  <span>{group.title}</span>
                  <span
                    className={`mat-menu__group-caret${isCollapsed ? " mat-menu__group-caret--collapsed" : ""}`}
                  >
                    <ChevronDownIcon size={13} />
                  </span>
                </div>
                <div
                  className={`mat-menu__group-list${isCollapsed ? " mat-menu__group-list--collapsed" : ""}`}
                >
                  {group.items.map(({ path, label, icon: Icon }) => (
                    <NavLink
                      key={path}
                      to={path}
                      className={({ isActive }) =>
                        `module-menu__item${isActive ? " module-menu__item--active" : ""}`
                      }
                    >
                      <Icon size={15} />
                      <span>{label}</span>
                    </NavLink>
                  ))}
                </div>
              </div>
            );
          })}
        </nav>
        <div className="mat-menu__footer">二级菜单支持折叠 · 演示数据，未接入后端</div>
      </aside>
      <section className="module-body">
        <Routes>
          <Route index element={<Navigate to="overview" replace />} />
          {ALL_ITEMS.map(({ path, page: Page }) => (
            <Route key={path} path={path} element={<Page />} />
          ))}
          <Route path="*" element={<Navigate to="overview" replace />} />
        </Routes>
      </section>
    </div>
  );
}
