import type { ReactNode } from "react";
import type { IconProps } from "../../types/nav";

/** 线性图标工厂：统一 24 视窗、1.8 描边、currentColor 驱动 */
const make =
  (content: ReactNode) =>
  ({ size = 16, className, style, onClick }: IconProps) =>
    (
      <svg
        width={size}
        height={size}
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
        className={className}
        style={style}
        onClick={onClick}
        aria-hidden="true"
      >
        {content}
      </svg>
    );

export const SearchIcon = make(
  <>
    <circle cx="11" cy="11" r="7" />
    <path d="M20 20l-3.5-3.5" />
  </>
);
export const PlusIcon = make(<path d="M12 5v14M5 12h14" />);
export const CloseIcon = make(<path d="M6 6l12 12M18 6L6 18" />);
export const ChevronDownIcon = make(<path d="M6 9l6 6 6-6" />);
export const ChevronLeftIcon = make(<path d="M15 6l-6 6 6 6" />);
export const ChevronRightIcon = make(<path d="M9 6l6 6-6 6" />);
export const RefreshIcon = make(
  <>
    <path d="M21 12a9 9 0 1 1-2.6-6.3" />
    <path d="M21 4v5h-5" />
  </>
);
export const ExportIcon = make(
  <>
    <path d="M12 3v12" />
    <path d="M7 10l5 5 5-5" />
    <path d="M4 21h16" />
  </>
);
export const MoreIcon = make(
  <>
    <circle cx="5" cy="12" r="1" fill="currentColor" />
    <circle cx="12" cy="12" r="1" fill="currentColor" />
    <circle cx="19" cy="12" r="1" fill="currentColor" />
  </>
);
export const PlayIcon = make(<path d="M7 4.5v15l12-7.5z" />);
export const PauseIcon = make(<path d="M7 4h4v16H7zM13 4h4v16h-4z" />);
export const AlertIcon = make(
  <>
    <path d="M12 3L2.5 20h19L12 3z" />
    <path d="M12 10v4" />
    <circle cx="12" cy="17" r="0.5" fill="currentColor" />
  </>
);
export const CheckIcon = make(<path d="M4 12.5l5 5L20 6.5" />);
export const ClockIcon = make(
  <>
    <circle cx="12" cy="12" r="9" />
    <path d="M12 7v5l3.5 2" />
  </>
);
export const SunIcon = make(
  <>
    <circle cx="12" cy="12" r="4" />
    <path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" />
  </>
);
export const MoonIcon = make(<path d="M21 13A9 9 0 1 1 11 3a7 7 0 0 0 10 10z" />);
export const MapPinIcon = make(
  <>
    <path d="M12 21s-7-6.1-7-11a7 7 0 0 1 14 0c0 4.9-7 11-7 11z" />
    <circle cx="12" cy="10" r="2.5" />
  </>
);
export const LinkIcon = make(
  <>
    <path d="M10 14a5 5 0 0 0 7 0l3-3a5 5 0 0 0-7-7l-1.5 1.5" />
    <path d="M14 10a5 5 0 0 0-7 0l-3 3a5 5 0 0 0 7 7l1.5-1.5" />
  </>
);
export const EyeIcon = make(
  <>
    <path d="M2 12s3.5-6.5 10-6.5S22 12 22 12s-3.5 6.5-10 6.5S2 12 2 12z" />
    <circle cx="12" cy="12" r="2.5" />
  </>
);
export const EditIcon = make(
  <>
    <path d="M17 3a2.8 2.8 0 1 1 4 4L8 20l-5 1 1-5L17 3z" />
  </>
);
export const TrashIcon = make(
  <>
    <path d="M4 7h16" />
    <path d="M9 7V4h6v3" />
    <path d="M6 7l1 13h10l1-13" />
    <path d="M10 11v6M14 11v6" />
  </>
);

/* ===== 二级菜单图标 ===== */
export const MenuOverviewIcon = make(
  <>
    <rect x="3" y="3" width="8" height="10" rx="1.5" />
    <rect x="13" y="3" width="8" height="6" rx="1.5" />
    <rect x="13" y="11" width="8" height="10" rx="1.5" />
    <rect x="3" y="15" width="8" height="6" rx="1.5" />
  </>
);
export const MenuTasksIcon = make(
  <>
    <path d="M9 6h12M9 12h12M9 18h12" />
    <path d="M4 5.5l1.2 1.2L7.5 4.5" />
    <path d="M4 11.5l1.2 1.2 2.3-2.2" />
    <path d="M4 17.5l1.2 1.2 2.3-2.2" />
  </>
);
export const MenuDatabaseIcon = make(
  <>
    <ellipse cx="12" cy="5.5" rx="8" ry="2.8" />
    <path d="M4 5.5v6c0 1.5 3.6 2.8 8 2.8s8-1.3 8-2.8v-6" />
    <path d="M4 11.5v6c0 1.5 3.6 2.8 8 2.8s8-1.3 8-2.8v-6" />
  </>
);
export const MenuConfigIcon = make(
  <>
    <path d="M4 7h9M17 7h3" />
    <circle cx="15" cy="7" r="2.2" />
    <path d="M4 17h3M11 17h9" />
    <circle cx="9" cy="17" r="2.2" />
  </>
);
export const MenuSourcesIcon = make(
  <>
    <path d="M9 7V3M15 7V3" />
    <path d="M6 7h12v4a6 6 0 0 1-12 0V7z" />
    <path d="M12 17v4" />
  </>
);
export const MenuLogsIcon = make(
  <>
    <path d="M6 3h9l4 4v14H6z" />
    <path d="M15 3v4h4" />
    <path d="M9 12h7M9 16h7" />
  </>
);

/* ===== 设置菜单图标 ===== */
export const MenuAccountIcon = make(
  <>
    <circle cx="12" cy="8" r="4" />
    <path d="M4 21c0-4 3.6-6.5 8-6.5s8 2.5 8 6.5" />
  </>
);
export const MenuNotifyIcon = make(
  <>
    <path d="M18 9a6 6 0 1 0-12 0c0 6-2.5 7-2.5 7h17S18 15 18 9z" />
    <path d="M10 20a2.2 2.2 0 0 0 4 0" />
  </>
);
export const MenuModuleIcon = make(
  <>
    <path d="M12 3l8 4.5v9L12 21l-8-4.5v-9L12 3z" />
    <path d="M12 12l8-4.5M12 12v9M12 12L4 7.5" />
  </>
);
export const MenuAppearanceIcon = make(
  <>
    <circle cx="12" cy="12" r="9" />
    <path d="M12 3a9 9 0 0 1 0 18V3z" fill="currentColor" stroke="none" opacity="0.35" />
    <path d="M12 3v18" />
  </>
);

/* ===== 客户管理菜单图标 ===== */
/** 跟进管理：听筒 */
export const MenuFollowIcon = make(
  <path d="M5 4h4l2 5-2.5 1.5a12 12 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2z" />
);
/** 商机管理：靶心 */
export const MenuOppsIcon = make(
  <>
    <circle cx="12" cy="12" r="9" />
    <circle cx="12" cy="12" r="5" />
    <circle cx="12" cy="12" r="1.2" fill="currentColor" stroke="none" />
  </>
);
/** 客户分析：柱状图 */
export const MenuAnalysisIcon = make(
  <>
    <path d="M4 4v16h16" />
    <path d="M8 16v-5M12 16V8M16 16v-3" />
  </>
);
/** 日历 */
export const CalendarIcon = make(
  <>
    <rect x="3.5" y="5" width="17" height="16" rx="2" />
    <path d="M3.5 10h17M8 3v4M16 3v4" />
  </>
);
/** 列表视图 */
export const ListIcon = make(<path d="M8 6h13M8 12h13M8 18h13M3.5 6h.01M3.5 12h.01M3.5 18h.01" />);
/** 看板视图 */
export const KanbanIcon = make(
  <>
    <rect x="3.5" y="4" width="5" height="16" rx="1" />
    <rect x="10.5" y="4" width="5" height="11" rx="1" />
    <rect x="17.5" y="4" width="5" height="7" rx="1" />
  </>
);

/* ===== 材料研发模块：二级菜单图标 ===== */
/** 研发总览：靶心 + 环 */
export const MenuRdOverviewIcon = make(
  <>
    <rect x="3" y="3" width="7" height="7" rx="1.5" />
    <rect x="14" y="3" width="7" height="7" rx="1.5" />
    <rect x="3" y="14" width="7" height="7" rx="1.5" />
    <path d="M14 17.5h7M17.5 14v7" />
  </>
);
/** 产品与项目：产品层级 */
export const MenuRdProductIcon = make(
  <>
    <path d="M12 3l8 4.2v9.6L12 21l-8-4.2V7.2L12 3z" />
    <path d="M4 7.2l8 4.3 8-4.3M12 11.5V21" />
  </>
);
/** 试验记录：烧瓶 */
export const MenuRdExpIcon = make(
  <>
    <path d="M9 3h6v5l4.5 8.5A3 3 0 0 1 16.8 21H7.2a3 3 0 0 1-2.7-4.5L9 8V3z" />
    <path d="M7.4 14h9.2" />
  </>
);
/** 研发文件库：文件夹 */
export const MenuRdFileIcon = make(
  <>
    <path d="M3 7a2 2 0 0 1 2-2h4l2 2.5h8a2 2 0 0 1 2 2V18a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7z" />
  </>
);
/** 研发计划：时间轴 */
export const MenuRdPlanIcon = make(
  <>
    <path d="M4 5h11M4 12h6M4 19h14" />
    <circle cx="18" cy="5" r="2" />
    <circle cx="13" cy="12" r="2" />
  </>
);
/** 研发成果：徽章 */
export const MenuRdAchIcon = make(
  <>
    <circle cx="12" cy="9.5" r="5.5" />
    <path d="M8.5 14.5L7 21l5-2.6L17 21l-1.5-6.5" />
  </>
);

/* ===== 材料研发模块：通用图标 ===== */
export const FolderIcon = make(
  <path d="M3 7a2 2 0 0 1 2-2h3.6l1.9 2.4H19a2 2 0 0 1 2 2V18a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7z" />
);
export const FolderOpenIcon = make(
  <>
    <path d="M3 8V6.5a1.5 1.5 0 0 1 1.5-1.5h3.2l1.9 2.2H19a1.5 1.5 0 0 1 1.5 1.5V9" />
    <path d="M3 10h18l-1.6 7.2a2 2 0 0 1-2 1.8H6.6a2 2 0 0 1-2-1.8L3 10z" />
  </>
);
export const DocIcon = make(
  <>
    <path d="M6 3h8l4 4v14H6z" />
    <path d="M14 3v4h4" />
    <path d="M9 12h7M9 16h7" />
  </>
);
export const UploadIcon = make(
  <>
    <path d="M12 16V4" />
    <path d="M7 9l5-5 5 5" />
    <path d="M4 18v2h16v-2" />
  </>
);
export const DownloadIcon = make(
  <>
    <path d="M12 4v12" />
    <path d="M7 11l5 5 5-5" />
    <path d="M4 20h16" />
  </>
);
export const MoveIcon = make(
  <>
    <path d="M4 7h16M4 12h10M4 17h16" />
    <path d="M17 9.5l2.5 2.5L17 14.5" />
  </>
);
export const TagIcon = make(
  <>
    <path d="M3.5 11.2V5a1.5 1.5 0 0 1 1.5-1.5h6.2L20 12.3 12.3 20 3.5 11.2z" />
    <circle cx="7.6" cy="7.6" r="1.1" />
  </>
);
export const ArchiveIcon = make(
  <>
    <rect x="3.5" y="4" width="17" height="4" rx="1.2" />
    <path d="M5 8v10a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8" />
    <path d="M10 12h4" />
  </>
);
export const FilterIcon = make(<path d="M4 5h16l-6 7v6l-4-2v-4L4 5z" />);
export const GridIcon = make(
  <>
    <rect x="3.5" y="3.5" width="7" height="7" rx="1.2" />
    <rect x="13.5" y="3.5" width="7" height="7" rx="1.2" />
    <rect x="3.5" y="13.5" width="7" height="7" rx="1.2" />
    <rect x="13.5" y="13.5" width="7" height="7" rx="1.2" />
  </>
);
export const SortIcon = make(
  <>
    <path d="M7 4v16M7 20l-3-3M7 20l3-3" />
    <path d="M13 6h7M13 11h5M13 16h3" />
  </>
);
export const HistoryIcon = make(
  <>
    <path d="M3.5 12a8.5 8.5 0 1 0 2.6-6.1" />
    <path d="M3.5 4v5h5" />
    <path d="M12 8v4.5l3.2 2" />
  </>
);
export const VersionIcon = make(
  <>
    <circle cx="12" cy="12" r="8.5" />
    <path d="M9.5 8.5h5l-5 7h5" />
  </>
);
export const CopyIcon = make(
  <>
    <rect x="9" y="9" width="11" height="11" rx="1.6" />
    <path d="M15 9V6a2 2 0 0 0-2-2H6.5A2.5 2.5 0 0 0 4 6.5V14a2 2 0 0 0 2 2H9" />
  </>
);
export const PanelRightIcon = make(
  <>
    <rect x="3.5" y="4" width="17" height="16" rx="2" />
    <path d="M15 4v16" />
  </>
);
export const CollapseIcon = make(
  <>
    <rect x="3.5" y="4" width="17" height="16" rx="2" />
    <path d="M9.5 4v16" />
    <path d="M7 12l2-2 2 2" />
  </>
);
export const ExpandIcon = make(
  <>
    <rect x="3.5" y="4" width="17" height="16" rx="2" />
    <path d="M15 4v16" />
    <path d="M16.5 10l2 2-2 2" />
  </>
);
export const ChevronUpIcon = make(<path d="M6 15l6-6 6 6" />);
export const ChevronFirstIcon = make(
  <>
    <path d="M6 6l6 6-6 6" />
    <path d="M18 5v14" />
  </>
);
export const ChevronLastIcon = make(
  <>
    <path d="M18 6l-6 6 6 6" />
    <path d="M6 5v14" />
  </>
);
export const TargetIcon = make(
  <>
    <circle cx="12" cy="12" r="8.5" />
    <circle cx="12" cy="12" r="4.5" />
    <circle cx="12" cy="12" r="1" fill="currentColor" stroke="none" />
  </>
);
export const MilestoneIcon = make(
  <>
    <path d="M6 3v18" />
    <path d="M6 4h11l-2.4 4L17 12H6" />
  </>
);
export const GanttIcon = make(
  <>
    <path d="M4 6h9M4 12h13M4 18h7" />
    <path d="M17.5 4v4M20 10v4" />
  </>
);
export const LockIcon = make(
  <>
    <rect x="5" y="10.5" width="14" height="9.5" rx="2" />
    <path d="M8.5 10.5V7.8a3.5 3.5 0 0 1 7 0v2.7" />
  </>
);
export const UserIcon = make(
  <>
    <circle cx="12" cy="8" r="3.8" />
    <path d="M4.5 20.5c0-3.8 3.4-6 7.5-6s7.5 2.2 7.5 6" />
  </>
);
export const PipelineIcon = make(
  <>
    <path d="M4 6h5v12H4zM10.5 6h5v12h-5zM17 6h3v12h-3z" />
  </>
);
export const FlaskIcon = make(
  <>
    <path d="M9.5 3h5v4.6l4.4 8.4A3 3 0 0 1 16.2 21H7.8a3 3 0 0 1-2.7-5L9.5 7.6V3z" />
    <path d="M7.4 14.5h9.2" />
  </>
);
export const RulerIcon = make(
  <>
    <rect x="2.5" y="8" width="19" height="8" rx="1.6" transform="rotate(-45 12 12)" />
    <path d="M9 8.5l1.6 1.6M12.5 6l1.6 1.6M16 8.5l-1.6 1.6" />
  </>
);
