import type { NavItem } from "../types/nav";
import { WorkbenchIcon } from "../components/icons/WorkbenchIcon";
import { LeadsIcon } from "../components/icons/LeadsIcon";
import { CustomersIcon } from "../components/icons/CustomersIcon";
import { MaterialIcon } from "../components/icons/MaterialIcon";
import { SettingsIcon } from "../components/icons/SettingsIcon";
import WorkbenchPage from "../pages/WorkbenchPage";
import LeadsLayout from "../pages/leads/LeadsLayout";
import CustomersLayout from "../pages/customers/CustomersLayout";
import SettingsLayout from "../pages/settings/SettingsLayout";
import MaterialLayout from "../pages/material/MaterialLayout";

/**
 * 侧边导航配置 —— 增删模块只需改这一个数组：
 * 1. 在 src/pages 下新建页面组件
 * 2. 在 src/components/icons 下新建图标（如需要）
 * 3. 在此处追加一项 { path, label, icon, page }
 * 导航栏与路由均由本数组驱动，无需改其他文件。
 */
export const NAV_ITEMS: NavItem[] = [
  { path: "/workbench", label: "工作台", icon: WorkbenchIcon, page: WorkbenchPage },
  { path: "/leads", label: "线索采集", icon: LeadsIcon, page: LeadsLayout, nested: true },
  { path: "/customers", label: "客户管理", icon: CustomersIcon, page: CustomersLayout, nested: true },
  { path: "/material", label: "材料研发", icon: MaterialIcon, page: MaterialLayout, nested: true },
  { path: "/settings", label: "系统设置", icon: SettingsIcon, page: SettingsLayout, nested: true },
];
