/**
 * ⚠️ 演示数据（Mock Data）· 材料研发模块
 *
 * 本文件所有数据仅用于「材料研发」模块的 UI 演示（布局、交互、状态），
 * 不是真实的研发数据、不是真实试验结论，也不代表任何真实材料性能。
 *
 * 设计说明（通用性）：
 * - 产品 / 研发项目 / 试验记录 / 研发文件 / 研发计划 / 研发成果 是六个互相解耦的数据域，
 *   通过 productId、projectId 建立关联，而不是把它们合并成同一种对象。
 * - 所有分类、阶段、模板、自定义字段均为数据驱动，可在界面上扩展，
 *   新增产品类别、试验类型、研发阶段时不需要改动任何页面组件。
 *
 * 接入后端后，以 API 返回值替换本文件导出即可，页面组件无需改动。
 */

/* ============================================================
 * 一、枚举与选项（数据驱动，界面可自行扩展）
 * ========================================================== */

/** 产品类别：当前仅为界面示例，不限制后续新增类别 */
export type ProductCategory =
  | "胶凝材料"
  | "混凝土掺合料"
  | "建筑材料"
  | "外加剂"
  | "其他新材料";
export const PRODUCT_CATEGORIES: ProductCategory[] = [
  "胶凝材料",
  "混凝土掺合料",
  "建筑材料",
  "外加剂",
  "其他新材料",
];

/** 产品状态 */
export type ProductStatus = "立项阶段" | "研发中" | "中试试产" | "量产中" | "已暂停";
export const PRODUCT_STATUS_OPTIONS: ProductStatus[] = [
  "立项阶段",
  "研发中",
  "中试试产",
  "量产中",
  "已暂停",
];

/** 研发阶段：与公司研发流程对齐的通用阶段，不绑定具体材料 */
export type ProjectStage = "需求分析" | "小试" | "中试" | "验证评估" | "结题归档";
export const PROJECT_STAGES: ProjectStage[] = [
  "需求分析",
  "小试",
  "中试",
  "验证评估",
  "结题归档",
];

/** 语义标签色：与现有模块保持一致，避免在多个页面各写一套映射 */
export type Tone = "success" | "running" | "warning" | "danger" | "neutral" | "primary";

export const PRODUCT_STATUS_TONE: Record<ProductStatus, Tone> = {
  立项阶段: "neutral",
  研发中: "running",
  中试试产: "warning",
  量产中: "success",
  已暂停: "neutral",
};

/** 研发项目状态 */
export type ProjectStatus = "未开始" | "进行中" | "待审核" | "已完成" | "已暂停";
export const PROJECT_STATUS_OPTIONS: ProjectStatus[] = [
  "未开始",
  "进行中",
  "待审核",
  "已完成",
  "已暂停",
];
export const PROJECT_STATUS_TONE: Record<ProjectStatus, Tone> = {
  未开始: "neutral",
  进行中: "running",
  待审核: "warning",
  已完成: "success",
  已暂停: "neutral",
};

/** 试验类型 */
export type ExpType =
  | "配方试验"
  | "性能试验"
  | "耐久性试验"
  | "原材料检测"
  | "工艺试验"
  | "对比试验";
export const EXP_TYPES: ExpType[] = [
  "配方试验",
  "性能试验",
  "耐久性试验",
  "原材料检测",
  "工艺试验",
  "对比试验",
];

/** 试验记录状态 */
export type ExpStatus = "草稿" | "进行中" | "待复核" | "已完成" | "已归档";
export const EXP_STATUS_OPTIONS: ExpStatus[] = ["草稿", "进行中", "待复核", "已完成", "已归档"];
export const EXP_STATUS_TONE: Record<ExpStatus, Tone> = {
  草稿: "neutral",
  进行中: "running",
  待复核: "warning",
  已完成: "success",
  已归档: "neutral",
};

/** 通用试验模板：不同产品可选用不同模板，模板列表可扩展 */
export interface ExpTemplate {
  id: string;
  name: string;
  /** 适用方向 */
  scope: string;
  /** 模板包含的分区 */
  sections: string[];
  desc: string;
}
export const EXP_TEMPLATES: ExpTemplate[] = [
  {
    id: "TPL-GEN",
    name: "通用试验模板",
    scope: "全部产品",
    sections: ["基本信息", "材料与配方", "试验条件", "试验结果", "试验附件", "试验结论"],
    desc: "适用于大多数试验的默认结构，字段通用，可按项目需要增删自定义字段。",
  },
  {
    id: "TPL-FORMULA",
    name: "配方筛选模板",
    scope: "胶凝材料 / 掺合料",
    sections: ["基本信息", "材料与配方", "试验条件", "试验结果", "试验附件", "试验结论"],
    desc: "重点关注不同配合比下的性能差异，配方表支持多组平行样品记录。",
  },
  {
    id: "TPL-DURA",
    name: "耐久性试验模板",
    scope: "建筑材料",
    sections: ["基本信息", "试验条件", "试验结果", "试验附件", "试验结论"],
    desc: "长周期试验，结果表支持按龄期（3d/7d/28d/56d）分组记录。",
  },
  {
    id: "TPL-RAW",
    name: "原材料检测模板",
    scope: "全部产品",
    sections: ["基本信息", "材料与配方", "试验结果", "试验附件", "试验结论"],
    desc: "用于进厂原材料检验与供应商比对，结果以指标判定为主。",
  },
  {
    id: "TPL-PROCESS",
    name: "工艺试验模板",
    scope: "全产品 / 产线",
    sections: ["基本信息", "试验条件", "试验结果", "试验附件", "试验结论"],
    desc: "记录工艺参数窗口与产线放大验证结果，条件区以设备与工艺参数为主。",
  },
];

/** 研发计划任务状态（看板列由此驱动） */
export type TaskStatus = "待开始" | "进行中" | "待审核" | "已完成" | "已暂停";
export const TASK_STATUS_COLUMNS: TaskStatus[] = ["待开始", "进行中", "待审核", "已完成", "已暂停"];
export const TASK_STATUS_TONE: Record<TaskStatus, Tone> = {
  待开始: "neutral",
  进行中: "running",
  待审核: "warning",
  已完成: "success",
  已暂停: "neutral",
};
export type Priority = "高" | "中" | "低";
export const PRIORITY_OPTIONS: Priority[] = ["高", "中", "低"];
export const PRIORITY_TONE: Record<Priority, Tone> = {
  高: "danger",
  中: "warning",
  低: "neutral",
};

/** 研发成果类型 */
export type ResultType =
  | "配方成果"
  | "工艺成果"
  | "技术报告"
  | "产品技术方案"
  | "专利相关资料"
  | "其他研发成果";
export const RESULT_TYPES: ResultType[] = [
  "配方成果",
  "工艺成果",
  "技术报告",
  "产品技术方案",
  "专利相关资料",
  "其他研发成果",
];
export type ReviewStatus = "草稿" | "待审核" | "已通过" | "已驳回";
export const REVIEW_STATUS_TONE: Record<ReviewStatus, Tone> = {
  草稿: "neutral",
  待审核: "warning",
  已通过: "success",
  已驳回: "danger",
};

/** 文件类型：统一风格图标由 FILE_META 驱动 */
export type FileType = "pdf" | "docx" | "xlsx" | "pptx" | "img" | "zip" | "txt" | "other";
export const FILE_META: Record<FileType, { label: string; color: string }> = {
  pdf: { label: "PDF", color: "#d93026" },
  docx: { label: "DOC", color: "#3370ff" },
  xlsx: { label: "XLS", color: "#12934f" },
  pptx: { label: "PPT", color: "#d97706" },
  img: { label: "IMG", color: "#7c49c6" },
  zip: { label: "ZIP", color: "#86909c" },
  txt: { label: "TXT", color: "#4e5969" },
  other: { label: "FILE", color: "#86909c" },
};

/** 研发文件顶级分类（另外可由用户在界面新增） */
export const TOP_FILE_FILTERS = [
  "全部文件",
  "产品技术资料",
  "试验记录与报告",
  "原材料资料",
  "配方与工艺文件",
  "技术标准与规范",
  "研发成果",
  "归档文件",
] as const;

/* ============================================================
 * 二、人员（与其它模块保持一致的口径）
 * ========================================================== */
export const RD_OWNERS = ["陈立群", "王雪敏", "刘启帆", "周予安", "吴桐", "赵沐"];

/** 界面角色：仅用于演示不同 UI 状态，不是真实权限系统 */
export type Role = "member" | "pm" | "admin";
export const ROLE_OPTIONS: { value: Role; label: string; desc: string }[] = [
  { value: "member", label: "普通研发员工", desc: "可新建试验、上传文件；不可删除归档资料、不可审核成果" },
  { value: "pm", label: "项目负责人", desc: "可管理本项目任务与成果；不可调整产品主数据" },
  { value: "admin", label: "管理员", desc: "全部操作可用，含归档、删除与审核" },
];

/* ============================================================
 * 三、产品（Product）—— 长期管理的材料产品 / 产品系列
 * ========================================================== */
export interface Product {
  /** 产品编号 */
  id: string;
  name: string;
  category: ProductCategory;
  intro: string;
  owner: string;
  status: ProductStatus;
  startedAt: string;
  updatedAt: string;
  /** 技术特征标签，用于快速识别产品方向（可扩展） */
  tags: string[];
}

export const PRODUCTS: Product[] = [
  {
    id: "P-001",
    name: "LP-低碳胶凝材料 S1",
    category: "胶凝材料",
    intro: "面向低碳混凝土体系的低熟料胶凝材料，目标在保持工作性的前提下压降胶凝材料碳足迹。",
    owner: "陈立群",
    status: "量产中",
    startedAt: "2024-03-11",
    updatedAt: "2026-10-12",
    tags: ["低熟料", "高掺量", "已量产"],
  },
  {
    id: "P-002",
    name: "LP-混凝土掺合料 C2",
    category: "混凝土掺合料",
    intro: "以工业副产资源为主要原料的复合掺合料，用于常规强度等级混凝土的胶材替代。",
    owner: "王雪敏",
    status: "研发中",
    startedAt: "2025-05-06",
    updatedAt: "2026-10-15",
    tags: ["资源综合利用", "成本控制"],
  },
  {
    id: "P-003",
    name: "GS-石膏基自流平砂浆",
    category: "建筑材料",
    intro: "石膏基体系的地面自流平材料，重点解决早期强度与收缩开裂的平衡问题。",
    owner: "刘启帆",
    status: "中试试产",
    startedAt: "2025-01-20",
    updatedAt: "2026-10-09",
    tags: ["自流平", "石膏基"],
  },
  {
    id: "P-004",
    name: "LR-低碳外加剂 A1",
    category: "外加剂",
    intro: "针对低碳胶凝体系开发的专用外加剂，改善低熟料体系的分散性与经时损失。",
    owner: "周予安",
    status: "研发中",
    startedAt: "2025-09-02",
    updatedAt: "2026-10-14",
    tags: ["复配", "适应性"],
  },
  {
    id: "P-005",
    name: "MM-偏高岭土改性材料",
    category: "胶凝材料",
    intro: "偏高岭土的活性激发与改性，用于提升低碳体系的后期强度与致密性。",
    owner: "陈立群",
    status: "立项阶段",
    startedAt: "2026-08-18",
    updatedAt: "2026-10-08",
    tags: ["活性激发", "早期立项"],
  },
  {
    id: "P-006",
    name: "RA-再生骨料强化剂",
    category: "混凝土掺合料",
    intro: "针对再生骨料吸水率高、界面薄弱问题的强化处理剂，目前因原料供应问题暂停。",
    owner: "吴桐",
    status: "已暂停",
    startedAt: "2025-04-02",
    updatedAt: "2026-06-24",
    tags: ["再生骨料", "暂停中"],
  },
  {
    id: "P-007",
    name: "CP-地聚物胶凝材料",
    category: "其他新材料",
    intro: "碱激发地聚物体系的前瞻性研究，目标是常温养护条件下的稳定强度发展。",
    owner: "周予安",
    status: "研发中",
    startedAt: "2025-11-10",
    updatedAt: "2026-10-11",
    tags: ["地聚物", "前瞻储备"],
  },
  {
    id: "P-008",
    name: "FC-泡沫混凝土发泡剂",
    category: "建筑材料",
    intro: "已定型量产的发泡剂产品，当前仅保留工艺维护类的零星改进。",
    owner: "刘启帆",
    status: "量产中",
    startedAt: "2023-07-15",
    updatedAt: "2026-09-28",
    tags: ["已定型", "工艺维护"],
  },
];

export const productName = (id?: string) => PRODUCTS.find((p) => p.id === id)?.name ?? "—";

/* ============================================================
 * 四、研发项目（Project）—— 围绕某一产品开展的具体研发工作
 * 一个产品可对应多个研发项目（新配方 / 成本优化 / 性能提升 / 工艺改进 / 原材料适配 …）
 * ========================================================== */
export interface Project {
  /** 项目编号 */
  id: string;
  name: string;
  productId: string;
  goal: string;
  owner: string;
  members: string[];
  start: string;
  due: string;
  stage: ProjectStage;
  progress: number;
  status: ProjectStatus;
  updatedAt: string;
}

export const PROJECTS: Project[] = [
  {
    id: "RD-2026-001",
    name: "S1 新配方开发",
    productId: "P-001",
    goal: "在保证 28d 强度不降低的前提下，将胶凝材料熟料系数由 0.62 降至 0.50。",
    owner: "陈立群",
    members: ["陈立群", "赵沐", "吴桐"],
    start: "2026-01-12",
    due: "2026-12-30",
    stage: "中试",
    progress: 68,
    status: "进行中",
    updatedAt: "2026-10-12",
  },
  {
    id: "RD-2026-002",
    name: "S1 成本优化",
    productId: "P-001",
    goal: "通过原材料替代与掺量优化，单位胶凝材料成本下降 8%。",
    owner: "王雪敏",
    members: ["王雪敏", "吴桐"],
    start: "2026-03-02",
    due: "2026-11-28",
    stage: "小试",
    progress: 45,
    status: "进行中",
    updatedAt: "2026-10-14",
  },
  {
    id: "RD-2026-003",
    name: "S1 早期强度提升",
    productId: "P-001",
    goal: "在保持后期强度的前提下，将 1d 强度提升 25%，缩短拆模周期。",
    owner: "赵沐",
    members: ["赵沐", "陈立群"],
    start: "2026-05-18",
    due: "2027-03-31",
    stage: "小试",
    progress: 30,
    status: "进行中",
    updatedAt: "2026-10-10",
  },
  {
    id: "RD-2026-004",
    name: "S1 粉磨工艺改进",
    productId: "P-001",
    goal: "调整粉磨细度与级配，降低单位电耗并保证比表面积稳定。",
    owner: "吴桐",
    members: ["吴桐", "刘启帆"],
    start: "2025-10-08",
    due: "2026-09-30",
    stage: "验证评估",
    progress: 92,
    status: "待审核",
    updatedAt: "2026-10-08",
  },
  {
    id: "RD-2026-005",
    name: "C2 掺合料适配研究",
    productId: "P-002",
    goal: "建立 C2 掺合料在不同标号混凝土中的掺量窗口与适配规则。",
    owner: "王雪敏",
    members: ["王雪敏", "赵沐"],
    start: "2026-02-16",
    due: "2026-12-20",
    stage: "中试",
    progress: 58,
    status: "进行中",
    updatedAt: "2026-10-15",
  },
  {
    id: "RD-2026-006",
    name: "C2 原材料替代",
    productId: "P-002",
    goal: "引入第二种工业副产原料，降低单一供应依赖。",
    owner: "吴桐",
    members: ["吴桐"],
    start: "2026-06-01",
    due: "2027-01-31",
    stage: "需求分析",
    progress: 15,
    status: "进行中",
    updatedAt: "2026-10-09",
  },
  {
    id: "RD-2026-007",
    name: "GS 配方定型",
    productId: "P-003",
    goal: "完成自流平砂浆中试配方的稳定性确认，形成可移交生产的配方版本。",
    owner: "刘启帆",
    members: ["刘启帆", "王雪敏"],
    start: "2025-12-01",
    due: "2026-11-15",
    stage: "验证评估",
    progress: 78,
    status: "进行中",
    updatedAt: "2026-10-13",
  },
  {
    id: "RD-2026-008",
    name: "GS 收缩控制研究",
    productId: "P-003",
    goal: "将 28d 干燥收缩值控制在目标范围内，解决现场开裂反馈。",
    owner: "刘启帆",
    members: ["刘启帆", "赵沐"],
    start: "2026-04-10",
    due: "2027-02-28",
    stage: "小试",
    progress: 36,
    status: "进行中",
    updatedAt: "2026-10-06",
  },
  {
    id: "RD-2026-009",
    name: "A1 外加剂复配研究",
    productId: "P-004",
    goal: "针对低熟料体系筛选外加剂复配方案，改善经时损失。",
    owner: "周予安",
    members: ["周予安", "陈立群"],
    start: "2026-01-05",
    due: "2026-10-31",
    stage: "验证评估",
    progress: 85,
    status: "进行中",
    updatedAt: "2026-10-15",
  },
  {
    id: "RD-2026-010",
    name: "偏高岭土活性激发",
    productId: "P-005",
    goal: "确定激发剂类型与掺量的合理区间，完成实验室层面的可行性判断。",
    owner: "陈立群",
    members: ["陈立群", "周予安"],
    start: "2026-08-18",
    due: "2027-06-30",
    stage: "需求分析",
    progress: 12,
    status: "进行中",
    updatedAt: "2026-10-08",
  },
  {
    id: "RD-2026-011",
    name: "地聚物常温养护研究",
    productId: "P-007",
    goal: "在常温养护条件下实现稳定的早期与后期强度发展。",
    owner: "周予安",
    members: ["周予安", "吴桐"],
    start: "2026-03-23",
    due: "2027-04-30",
    stage: "小试",
    progress: 28,
    status: "进行中",
    updatedAt: "2026-10-11",
  },
  {
    id: "RD-2025-012",
    name: "再生骨料界面强化",
    productId: "P-006",
    goal: "通过界面强化处理提升再生骨料混凝土的强度与耐久性。",
    owner: "吴桐",
    members: ["吴桐"],
    start: "2025-04-02",
    due: "2026-05-31",
    stage: "小试",
    progress: 40,
    status: "已暂停",
    updatedAt: "2026-06-24",
  },
];

export const projectName = (id?: string) => PROJECTS.find((p) => p.id === id)?.name ?? "—";

/** 某产品的全部研发成果 */
export const resultsOfProduct = (productId: string) =>
  RESULTS.filter((r) => r.productId === productId);
export const projectCountOf = (productId: string) =>
  PROJECTS.filter((p) => p.productId === productId).length;
export const projectsOf = (productId: string) =>
  PROJECTS.filter((p) => p.productId === productId);

/* ============================================================
 * 五、试验记录（Experiment）—— 参考电子实验记录本（ELN）
 * ========================================================== */
export interface Experiment {
  id: string;
  name: string;
  productId: string;
  projectId: string;
  type: ExpType;
  /** 采用的试验模板编号 */
  templateId: string;
  date: string;
  owner: string;
  members: string[];
  status: ExpStatus;
  updatedAt: string;
  /** 当前版本 */
  version: string;
}

export const EXPERIMENTS: Experiment[] = [
  { id: "EXP-2026-0142", name: "S1 熟料系数 0.50 平行验证", productId: "P-001", projectId: "RD-2026-001", type: "配方试验", templateId: "TPL-FORMULA", date: "2026-10-12", owner: "陈立群", members: ["陈立群", "赵沐"], status: "已完成", updatedAt: "2026-10-14 16:22", version: "V2.1" },
  { id: "EXP-2026-0141", name: "S1 比表面积对强度影响", productId: "P-001", projectId: "RD-2026-004", type: "性能试验", templateId: "TPL-GEN", date: "2026-10-08", owner: "吴桐", members: ["吴桐", "刘启帆"], status: "已完成", updatedAt: "2026-10-10 09:40", version: "V1.3" },
  { id: "EXP-2026-0138", name: "S1 成本方案 B 试配", productId: "P-001", projectId: "RD-2026-002", type: "配方试验", templateId: "TPL-FORMULA", date: "2026-10-14", owner: "王雪敏", members: ["王雪敏"], status: "待复核", updatedAt: "2026-10-15 11:05", version: "V1.0" },
  { id: "EXP-2026-0136", name: "S1 1d 强度促凝方案筛选", productId: "P-001", projectId: "RD-2026-003", type: "对比试验", templateId: "TPL-GEN", date: "2026-10-09", owner: "赵沐", members: ["赵沐"], status: "进行中", updatedAt: "2026-10-13 15:18", version: "V1.1" },
  { id: "EXP-2026-0133", name: "C2 掺量窗口 C30 适配", productId: "P-002", projectId: "RD-2026-005", type: "性能试验", templateId: "TPL-GEN", date: "2026-10-15", owner: "王雪敏", members: ["王雪敏", "赵沐"], status: "进行中", updatedAt: "2026-10-15 17:30", version: "V1.0" },
  { id: "EXP-2026-0130", name: "C2 第二种副产原料比对", productId: "P-002", projectId: "RD-2026-006", type: "原材料检测", templateId: "TPL-RAW", date: "2026-10-07", owner: "吴桐", members: ["吴桐"], status: "待复核", updatedAt: "2026-10-09 10:12", version: "V2.0" },
  { id: "EXP-2026-0127", name: "GS 中试配方稳定性复验", productId: "P-003", projectId: "RD-2026-007", type: "工艺试验", templateId: "TPL-PROCESS", date: "2026-10-11", owner: "刘启帆", members: ["刘启帆", "王雪敏"], status: "已完成", updatedAt: "2026-10-13 08:55", version: "V3.0" },
  { id: "EXP-2026-0125", name: "GS 干燥收缩 28d 测定", productId: "P-003", projectId: "RD-2026-008", type: "耐久性试验", templateId: "TPL-DURA", date: "2026-10-05", owner: "刘启帆", members: ["刘启帆", "赵沐"], status: "进行中", updatedAt: "2026-10-10 14:02", version: "V1.2" },
  { id: "EXP-2026-0122", name: "A1 外加剂复配筛选第 5 轮", productId: "P-004", projectId: "RD-2026-009", type: "对比试验", templateId: "TPL-GEN", date: "2026-10-14", owner: "周予安", members: ["周予安"], status: "草稿", updatedAt: "2026-10-15 09:20", version: "V0.9" },
  { id: "EXP-2026-0119", name: "A1 经时损失 60min 测试", productId: "P-004", projectId: "RD-2026-009", type: "性能试验", templateId: "TPL-GEN", date: "2026-10-02", owner: "周予安", members: ["周予安", "陈立群"], status: "已完成", updatedAt: "2026-10-04 16:40", version: "V1.4" },
  { id: "EXP-2026-0116", name: "偏高岭土激发剂初筛", productId: "P-005", projectId: "RD-2026-010", type: "配方试验", templateId: "TPL-FORMULA", date: "2026-10-08", owner: "陈立群", members: ["陈立群"], status: "进行中", updatedAt: "2026-10-12 11:33", version: "V1.0" },
  { id: "EXP-2026-0112", name: "地聚物常温养护强度发展", productId: "P-007", projectId: "RD-2026-011", type: "性能试验", templateId: "TPL-GEN", date: "2026-10-11", owner: "周予安", members: ["周予安", "吴桐"], status: "已完成", updatedAt: "2026-10-13 15:47", version: "V1.1" },
  { id: "EXP-2026-0108", name: "再生骨料强化剂效果验证", productId: "P-006", projectId: "RD-2025-012", type: "性能试验", templateId: "TPL-GEN", date: "2026-06-20", owner: "吴桐", members: ["吴桐"], status: "已归档", updatedAt: "2026-06-24 10:00", version: "V1.0" },
  { id: "EXP-2026-0104", name: "FC 发泡剂工艺维护抽检", productId: "P-008", projectId: "RD-2026-001", type: "工艺试验", templateId: "TPL-PROCESS", date: "2026-09-28", owner: "刘启帆", members: ["刘启帆"], status: "已归档", updatedAt: "2026-09-28 17:25", version: "V1.0" },
];

/* ---- 试验详情结构化分区 ---- */
export interface FormulaRow {
  key: string;
  material: string;
  spec: string;
  ratio: string;
  unit: string;
  note: string;
}
export interface ConditionField {
  key: string;
  label: string;
  value: string;
  unit: string;
  /** true 表示为该项目自定义的扩展字段 */
  custom?: boolean;
}
export interface ResultRow {
  key: string;
  metric: string;
  unit: string;
  target: string;
  actual: string;
  judge: "达标" | "未达标" | "待判定";
}
export interface ExpAttachment {
  id: string;
  name: string;
  type: FileType;
  size: string;
  owner: string;
  addedAt: string;
}
export interface VersionItem {
  version: string;
  date: string;
  owner: string;
  note: string;
}

export interface ExpDetail {
  purpose: string;
  /** 结论摘要，列表与详情共用 */
  summary: string;
  formula: FormulaRow[];
  conditions: ConditionField[];
  results: ResultRow[];
  attachments: ExpAttachment[];
  conclusion: string;
  issues: string;
  suggestion: string;
  versions: VersionItem[];
}

/** 按试验类型生成示例结构：真实接入后由后端返回，这里只用于展示通用字段结构 */
function buildExampleDetail(e: Experiment): ExpDetail {
  const pid = e.productId;
  return {
    purpose: `${e.name}：验证 ${productName(pid)} 在本轮参数下的综合表现，为后续 ${e.type} 提供依据。`,
    summary: "示例记录结构，等待录入真实试验数据。",
    formula: [
      { key: "r1", material: "主体原材料 A", spec: "待填写", ratio: "—", unit: "kg/m³", note: "按批次登记" },
      { key: "r2", material: "掺合料 B", spec: "待填写", ratio: "—", unit: "kg/m³", note: "按批次登记" },
      { key: "r3", material: "外加剂 C", spec: "待填写", ratio: "—", unit: "kg/m³", note: "按固含量折算" },
    ],
    conditions: [
      { key: "c1", label: "试验温度", value: "—", unit: "℃" },
      { key: "c2", label: "相对湿度", value: "—", unit: "%" },
      { key: "c3", label: "搅拌时间", value: "—", unit: "s" },
      { key: "c4", label: "养护条件", value: "—", unit: "" },
    ],
    results: [
      { key: "s1", metric: "目标性能指标 1", unit: "—", target: "待设定", actual: "待录入", judge: "待判定" },
      { key: "s2", metric: "目标性能指标 2", unit: "—", target: "待设定", actual: "待录入", judge: "待判定" },
    ],
    attachments: [],
    conclusion: "",
    issues: "",
    suggestion: "",
    versions: [{ version: e.version, date: e.date, owner: e.owner, note: "创建记录" }],
  };
}

/** 手工编写的完整示例详情（仅用于演示记录形态，不代表真实研发结论） */
const DETAIL_OVERRIDES: Record<string, ExpDetail> = {
  "EXP-2026-0142": {
    purpose: "验证熟料系数由 0.62 降至 0.50 后，胶砂强度与工作性的变化，确认是否进入中试。",
    summary: "28d 强度达到目标区间，需复核流动度经时损失后进入下一阶段。",
    formula: [
      { key: "r1", material: "主体熟料替代组分", spec: "S1-基料", ratio: "50.0", unit: "kg/m³", note: "熟料系数 0.50" },
      { key: "r2", material: "活性掺合料 A", spec: "II 级", ratio: "180", unit: "kg/m³", note: "批次 A-2026-10" },
      { key: "r3", material: "活性掺合料 B", spec: "S95", ratio: "120", unit: "kg/m³", note: "批次 B-2026-09" },
      { key: "r4", material: "外加剂", spec: "A1 复配", ratio: "1.8", unit: "% (折固)", note: "按胶材总量计" },
      { key: "r5", material: "拌合水", spec: "自来水", ratio: "165", unit: "kg/m³", note: "水胶比 0.42" },
    ],
    conditions: [
      { key: "c1", label: "试验温度", value: "22 ± 2", unit: "℃" },
      { key: "c2", label: "相对湿度", value: "≥ 60", unit: "%" },
      { key: "c3", label: "搅拌制度", value: "慢 60s + 停 15s + 快 90s", unit: "" },
      { key: "c4", label: "养护制度", value: "标准养护 20±1℃ / RH≥95%", unit: "" },
      { key: "c5", label: "成型方式", value: "振动成型 30s", unit: "" },
      { key: "c6", label: "试模规格", value: "40×40×160 三联模", unit: "", custom: true },
    ],
    results: [
      { key: "s1", metric: "初始流动度", unit: "mm", target: "≥ 200", actual: "215", judge: "达标" },
      { key: "s2", metric: "60min 流动度", unit: "mm", target: "≥ 180", actual: "176", judge: "未达标" },
      { key: "s3", metric: "3d 抗折强度", unit: "MPa", target: "≥ 4.0", actual: "4.6", judge: "达标" },
      { key: "s4", metric: "28d 抗压强度", unit: "MPa", target: "≥ 42.5", actual: "44.2", judge: "达标" },
      { key: "s5", metric: "胶砂需水量比", unit: "%", target: "≤ 105", actual: "103", judge: "达标" },
    ],
    attachments: [
      { id: "ATT-01", name: "S1 熟料系数0.50 记录原始数据表.xlsx", type: "xlsx", size: "268 KB", owner: "陈立群", addedAt: "2026-10-12" },
      { id: "ATT-02", name: "抗压试验原始曲线.pdf", type: "pdf", size: "1.4 MB", owner: "赵沐", addedAt: "2026-10-13" },
      { id: "ATT-03", name: "试块断面照片.jpg", type: "img", size: "3.2 MB", owner: "陈立群", addedAt: "2026-10-13" },
    ],
    conclusion:
      "熟料系数降至 0.50 后 28d 抗压仍满足目标区间，说明降熟料路径可行；但 60min 流动度损失偏大，需要在外加剂适配项上进一步调整后才能进入中试投料。",
    issues: "60min 流动度 176mm，低于 180mm 目标值；第二批平行样离散偏大，需复核投料顺序。",
    suggestion: "1) 联合 RD-2026-009 外加剂项目调整复配比例；2) 补做一组环境温度 30℃ 条件下的平行验证。",
    versions: [
      { version: "V2.1", date: "2026-10-14", owner: "陈立群", note: "补充平行样数据与结论" },
      { version: "V2.0", date: "2026-10-13", owner: "赵沐", note: "录入 28d 强度结果" },
      { version: "V1.0", date: "2026-10-12", owner: "陈立群", note: "创建记录" },
    ],
  },
  "EXP-2026-0133": {
    purpose: "确定 C2 掺合料在 C30 混凝土中的掺量窗口，兼顾工作性、强度与经济性。",
    summary: "15%–25% 掺量区间性能稳定，下一步验证 25% 以上的边界。",
    formula: [
      { key: "r1", material: "基准水泥", spec: "P·O 42.5", ratio: "根据掺量调整", unit: "kg/m³", note: "对照组 330" },
      { key: "r2", material: "C2 掺合料", spec: "C2-中试料", ratio: "0 / 15 / 25 / 35", unit: "%", note: "四组平行" },
      { key: "r3", material: "砂", spec: "中砂 II 区", ratio: "760", unit: "kg/m³", note: "" },
      { key: "r4", material: "碎石", spec: "5–25mm", ratio: "1060", unit: "kg/m³", note: "连续级配" },
      { key: "r5", material: "水", spec: "自来水", ratio: "170", unit: "kg/m³", note: "固定用水量" },
    ],
    conditions: [
      { key: "c1", label: "试验温度", value: "23 ± 2", unit: "℃" },
      { key: "c2", label: "搅拌制度", value: "60s + 90s", unit: "" },
      { key: "c3", label: "坍落度目标", value: "180 ± 20", unit: "mm" },
      { key: "c4", label: "养护制度", value: "标准养护", unit: "" },
      { key: "c5", label: "掺量分组", value: "0/15/25/35", unit: "%", custom: true },
    ],
    results: [
      { key: "s1", metric: "坍落度（25% 组）", unit: "mm", target: "180 ± 20", actual: "185", judge: "达标" },
      { key: "s2", metric: "7d 抗压（25% 组）", unit: "MPa", target: "≥ 22", actual: "24.1", judge: "达标" },
      { key: "s3", metric: "28d 抗压（25% 组）", unit: "MPa", target: "≥ 30", actual: "33.6", judge: "达标" },
      { key: "s4", metric: "28d 抗压（35% 组）", unit: "MPa", target: "≥ 30", actual: "27.8", judge: "未达标" },
    ],
    attachments: [
      { id: "ATT-04", name: "C2 掺量窗口拌合物状态照片.jpg", type: "img", size: "4.1 MB", owner: "王雪敏", addedAt: "2026-10-15" },
    ],
    conclusion: "15%–25% 掺量区间工作性与强度均可满足 C30 要求；35% 组早期与后期强度同步下降，不作为推荐区间。",
    issues: "35% 组泌水略明显，需评估现场施工条件差异。",
    suggestion: "补做 C25 / C35 两个强度等级的掺量窗口，形成完整的适配表。",
    versions: [
      { version: "V1.0", date: "2026-10-15", owner: "王雪敏", note: "创建记录，数据录入中" },
    ],
  },
  "EXP-2026-0127": {
    purpose: "对 GS 自流平砂浆中试配方进行连续三批次稳定性复验，确认是否可移交生产。",
    summary: "三批次关键指标一致性良好，建议排入定版流程（需审核通过后执行）。",
    formula: [
      { key: "r1", material: "石膏基材", spec: "脱硫石膏 β 型", ratio: "420", unit: "kg/t", note: "批次稳定" },
      { key: "r2", material: "胶结组分", spec: "P·O 52.5", ratio: "120", unit: "kg/t", note: "" },
      { key: "r3", material: "级配砂", spec: "40–70 目", ratio: "430", unit: "kg/t", note: "" },
      { key: "r4", material: "减水剂", spec: "聚羧酸", ratio: "2.5", unit: "kg/t", note: "" },
      { key: "r5", material: "缓凝/保水组分", spec: "复配", ratio: "按需微调", unit: "kg/t", note: "三批次用量见记录本" },
    ],
    conditions: [
      { key: "c1", label: "试验温度", value: "21 ± 2", unit: "℃" },
      { key: "c2", label: "相对湿度", value: "55 ± 5", unit: "%" },
      { key: "c3", label: "搅拌制度", value: "预混 30s + 主搅 120s", unit: "" },
      { key: "c4", label: "批次数", value: "3", unit: "批", custom: true },
      { key: "c5", label: "产线设备", value: "中试混料机 #2", unit: "", custom: true },
    ],
    results: [
      { key: "s1", metric: "初始流动度", unit: "mm", target: "≥ 140", actual: "146 / 143 / 145", judge: "达标" },
      { key: "s2", metric: "20min 流动度", unit: "mm", target: "≥ 130", actual: "134 / 131 / 133", judge: "达标" },
      { key: "s3", metric: "24h 抗压", unit: "MPa", target: "≥ 12", actual: "13.8 / 13.2 / 13.5", judge: "达标" },
      { key: "s4", metric: "28d 抗压", unit: "MPa", target: "≥ 20", actual: "22.4 / 21.9 / 22.1", judge: "达标" },
    ],
    attachments: [
      { id: "ATT-05", name: "GS 中试三批次复核报告.pdf", type: "pdf", size: "820 KB", owner: "刘启帆", addedAt: "2026-10-11" },
      { id: "ATT-06", name: "批次数据汇总.xlsx", type: "xlsx", size: "186 KB", owner: "王雪敏", addedAt: "2026-10-12" },
    ],
    conclusion: "三批次重复性良好，配方具备移交生产条件；移交前需完成工艺文件的同步更新。",
    issues: "第二批 24h 强度略低，与投料顺序有关，已在工艺文件中补充说明。",
    suggestion: "同步启动工艺文件定版与操作人员培训材料准备。",
    versions: [
      { version: "V3.0", date: "2026-10-13", owner: "刘启帆", note: "补充三批次汇总与移交建议" },
      { version: "V2.0", date: "2026-10-12", owner: "王雪敏", note: "录入第二批、第三批数据" },
      { version: "V1.0", date: "2026-10-11", owner: "刘启帆", note: "创建记录" },
    ],
  },
};

export const expDetail = (e: Experiment): ExpDetail => DETAIL_OVERRIDES[e.id] ?? buildExampleDetail(e);

/* ============================================================
 * 六、研发文件库（Folder tree + File items）
 * ========================================================== */
export interface FolderNode {
  id: string;
  name: string;
  parentId: string | null;
  /** 是否为可新增的自定义分类入口 */
  locked?: boolean;
}
export const FOLDERS: FolderNode[] = [
  { id: "root", name: "全部文件", parentId: null, locked: true },
  { id: "F-TECH", name: "产品技术资料", parentId: "root", locked: true },
  { id: "F-TECH-S1", name: "LP-低碳胶凝材料 S1", parentId: "F-TECH" },
  { id: "F-TECH-C2", name: "LP-混凝土掺合料 C2", parentId: "F-TECH" },
  { id: "F-TECH-GS", name: "GS-石膏基自流平砂浆", parentId: "F-TECH" },
  { id: "F-EXP", name: "试验记录与报告", parentId: "root", locked: true },
  { id: "F-EXP-26", name: "2026 年度", parentId: "F-EXP" },
  { id: "F-EXP-25", name: "2025 年度", parentId: "F-EXP" },
  { id: "F-RAW", name: "原材料资料", parentId: "root", locked: true },
  { id: "F-RAW-SUP", name: "供应商资料", parentId: "F-RAW" },
  { id: "F-RAW-TEST", name: "来料检测报告", parentId: "F-RAW" },
  { id: "F-FORMULA", name: "配方与工艺文件", parentId: "root", locked: true },
  { id: "F-FORMULA-NOW", name: "现行配方版本", parentId: "F-FORMULA" },
  { id: "F-FORMULA-OLD", name: "历史配方版本", parentId: "F-FORMULA" },
  { id: "F-FORMULA-PROC", name: "工艺规程", parentId: "F-FORMULA" },
  { id: "F-STD", name: "技术标准与规范", parentId: "root", locked: true },
  { id: "F-STD-NAT", name: "国家标准", parentId: "F-STD" },
  { id: "F-STD-INT", name: "内部标准", parentId: "F-STD" },
  { id: "F-ACH", name: "研发成果", parentId: "root", locked: true },
  { id: "F-ACH-PAT", name: "专利交底资料", parentId: "F-ACH" },
  { id: "F-ACH-REP", name: "技术报告", parentId: "F-ACH" },
  { id: "F-ARCH", name: "归档文件", parentId: "root", locked: true },
];

export const FILE_TYPES: FileType[] = ["pdf", "docx", "xlsx", "pptx", "img", "zip", "txt", "other"];
export const FILE_TYPE_OPTIONS = FILE_TYPES.map((t) => FILE_META[t].label);

export interface FileVersion {
  version: string;
  date: string;
  owner: string;
  note: string;
  size: string;
}
export interface FileItem {
  id: string;
  name: string;
  type: FileType;
  folderId: string;
  size: string;
  version: string;
  owner: string;
  createdAt: string;
  updatedAt: string;
  productId?: string;
  projectId?: string;
  tags: string[];
  note?: string;
  versions: FileVersion[];
}

const V = (version: string, date: string, owner: string, note: string, size: string): FileVersion => ({
  version,
  date,
  owner,
  note,
  size,
});

export const FILES: FileItem[] = [
  { id: "FL-001", name: "LP-S1 产品技术规格书 v3.2.pdf", type: "pdf", folderId: "F-TECH-S1", size: "2.4 MB", version: "V3.2", owner: "陈立群", createdAt: "2025-08-12", updatedAt: "2026-10-12", productId: "P-001", projectId: "RD-2026-001", tags: ["技术规格", "现行有效"], note: "对外版本与内部版本需区分引用。", versions: [V("V3.2", "2026-10-12", "陈立群", "更新熟料系数指标", "2.4 MB"), V("V3.1", "2026-05-20", "陈立群", "修正笔误", "2.3 MB"), V("V3.0", "2026-01-08", "陈立群", "量产版定稿", "2.2 MB")] },
  { id: "FL-002", name: "LP-S1 掺合料替代计算说明.xlsx", type: "xlsx", folderId: "F-TECH-S1", size: "640 KB", version: "V1.5", owner: "王雪敏", createdAt: "2026-03-04", updatedAt: "2026-10-14", productId: "P-001", projectId: "RD-2026-002", tags: ["成本测算"], versions: [V("V1.5", "2026-10-14", "王雪敏", "补充方案 B 测算", "640 KB"), V("V1.0", "2026-03-04", "王雪敏", "创建", "512 KB")] },
  { id: "FL-003", name: "LP-C2 掺合料产品简介.docx", type: "docx", folderId: "F-TECH-C2", size: "386 KB", version: "V2.0", owner: "王雪敏", createdAt: "2025-11-02", updatedAt: "2026-10-09", productId: "P-002", tags: ["对外材料", "待更新"], versions: [V("V2.0", "2026-10-09", "王雪敏", "更新应用案例", "386 KB")] },
  { id: "FL-004", name: "GS 自流平施工说明.docx", type: "docx", folderId: "F-TECH-GS", size: "512 KB", version: "V1.3", owner: "刘启帆", createdAt: "2026-02-18", updatedAt: "2026-10-13", productId: "P-003", projectId: "RD-2026-007", tags: ["对外材料", "现行有效"], versions: [V("V1.3", "2026-10-13", "刘启帆", "补充中试注意事项", "512 KB")] },
  { id: "FL-005", name: "EXP-2026-0142 原始记录.pdf", type: "pdf", folderId: "F-EXP-26", size: "1.4 MB", version: "V2.1", owner: "陈立群", createdAt: "2026-10-12", updatedAt: "2026-10-14", productId: "P-001", projectId: "RD-2026-001", tags: ["试验原始记录", "需复核"], versions: [V("V2.1", "2026-10-14", "陈立群", "补充平行样", "1.4 MB")] },
  { id: "FL-006", name: "EXP-2026-0127 中试复核报告.pdf", type: "pdf", folderId: "F-EXP-26", size: "820 KB", version: "V3.0", owner: "刘启帆", createdAt: "2026-10-11", updatedAt: "2026-10-13", productId: "P-003", projectId: "RD-2026-007", tags: ["已复核"], versions: [V("V3.0", "2026-10-13", "刘启帆", "三批次汇总", "820 KB")] },
  { id: "FL-007", name: "2026 试验台账汇总.xlsx", type: "xlsx", folderId: "F-EXP-26", size: "1.1 MB", version: "V1.8", owner: "赵沐", createdAt: "2026-01-06", updatedAt: "2026-10-15", tags: ["台账", "每周更新"], versions: [V("V1.8", "2026-10-15", "赵沐", "更新至第 142 号", "1.1 MB")] },
  { id: "FL-008", name: "2025 年度试验总结.pdf", type: "pdf", folderId: "F-EXP-25", size: "3.6 MB", version: "V1.0", owner: "陈立群", createdAt: "2026-01-15", updatedAt: "2026-01-20", tags: ["年度总结", "归档"], versions: [V("V1.0", "2026-01-20", "陈立群", "归档定稿", "3.6 MB")] },
  { id: "FL-009", name: "活性掺合料供应商资质包.zip", type: "zip", folderId: "F-RAW-SUP", size: "18.2 MB", version: "V1.2", owner: "吴桐", createdAt: "2026-04-22", updatedAt: "2026-10-07", tags: ["供应商", "资质文件"], versions: [V("V1.2", "2026-10-07", "吴桐", "新增第二供应商", "18.2 MB")] },
  { id: "FL-010", name: "来料检测台账 2026Q3.xlsx", type: "xlsx", folderId: "F-RAW-TEST", size: "920 KB", version: "V1.3", owner: "吴桐", createdAt: "2026-07-01", updatedAt: "2026-10-05", tags: ["检测台账"], versions: [V("V1.3", "2026-10-05", "吴桐", "补充 9 月数据", "920 KB")] },
  { id: "FL-011", name: "LP-S1 现行配方 2026-10.xlsx", type: "xlsx", folderId: "F-FORMULA-NOW", size: "340 KB", version: "V4.1", owner: "陈立群", createdAt: "2026-01-15", updatedAt: "2026-10-12", productId: "P-001", projectId: "RD-2026-001", tags: ["配方", "现行有效", "受控"], note: "修改需走配方变更流程。", versions: [V("V4.1", "2026-10-12", "陈立群", "熟料系数调整 0.62→0.50", "340 KB"), V("V4.0", "2026-06-30", "陈立群", "半年度定版", "328 KB")] },
  { id: "FL-012", name: "GS 自流平现行配方 2026-10.xlsx", type: "xlsx", folderId: "F-FORMULA-NOW", size: "286 KB", version: "V2.3", owner: "刘启帆", createdAt: "2026-03-10", updatedAt: "2026-10-13", productId: "P-003", projectId: "RD-2026-007", tags: ["配方", "现行有效"], versions: [V("V2.3", "2026-10-13", "刘启帆", "中试定版", "286 KB")] },
  { id: "FL-013", name: "LP-S1 历史配方存档（2024-2025）.zip", type: "zip", folderId: "F-FORMULA-OLD", size: "22.4 MB", version: "V1.0", owner: "陈立群", createdAt: "2026-01-05", updatedAt: "2026-01-05", productId: "P-001", tags: ["配方", "归档"], versions: [V("V1.0", "2026-01-05", "陈立群", "按年度打包", "22.4 MB")] },
  { id: "FL-014", name: "粉磨工艺规程 2026.pdf", type: "pdf", folderId: "F-FORMULA-PROC", size: "1.8 MB", version: "V2.0", owner: "吴桐", createdAt: "2025-12-10", updatedAt: "2026-10-08", productId: "P-001", projectId: "RD-2026-004", tags: ["工艺规程", "待审核"], versions: [V("V2.0", "2026-10-08", "吴桐", "补充电耗控制要求", "1.8 MB")] },
  { id: "FL-015", name: "通用硅酸盐水泥 GB 175-2023.pdf", type: "pdf", folderId: "F-STD-NAT", size: "2.8 MB", version: "V1.0", owner: "赵沐", createdAt: "2024-02-01", updatedAt: "2024-02-01", tags: ["国家标准", "外部文件"], versions: [V("V1.0", "2024-02-01", "赵沐", "收录", "2.8 MB")] },
  { id: "FL-016", name: "用于水泥中的粉煤灰 GB/T 1596.pdf", type: "pdf", folderId: "F-STD-NAT", size: "1.2 MB", version: "V1.0", owner: "赵沐", createdAt: "2024-02-01", updatedAt: "2024-02-01", tags: ["国家标准", "外部文件"], versions: [V("V1.0", "2024-02-01", "赵沐", "收录", "1.2 MB")] },
  { id: "FL-017", name: "低碳胶凝材料企业标准 Q/LP 001.pdf", type: "pdf", folderId: "F-STD-INT", size: "960 KB", version: "V2.1", owner: "陈立群", createdAt: "2025-06-18", updatedAt: "2026-09-30", tags: ["内部标准", "受控"], versions: [V("V2.1", "2026-09-30", "陈立群", "指标修订", "960 KB")] },
  { id: "FL-018", name: "试验操作安全规范.pdf", type: "pdf", folderId: "F-STD-INT", size: "720 KB", version: "V1.4", owner: "王雪敏", createdAt: "2024-05-10", updatedAt: "2026-08-16", tags: ["内部标准", "安全"], versions: [V("V1.4", "2026-08-16", "王雪敏", "补充异常处理", "720 KB")] },
  { id: "FL-019", name: "低熟料胶凝材料专利交底书.docx", type: "docx", folderId: "F-ACH-PAT", size: "1.1 MB", version: "V1.6", owner: "陈立群", createdAt: "2026-07-08", updatedAt: "2026-10-10", productId: "P-001", projectId: "RD-2026-001", tags: ["专利", "待提交"], versions: [V("V1.6", "2026-10-10", "陈立群", "补充实施例数据", "1.1 MB")] },
  { id: "FL-020", name: "熟料系数降低路径总结报告.pdf", type: "pdf", folderId: "F-ACH-REP", size: "2.2 MB", version: "V1.2", owner: "陈立群", createdAt: "2026-09-01", updatedAt: "2026-10-12", productId: "P-001", projectId: "RD-2026-001", tags: ["技术报告", "已审核"], versions: [V("V1.2", "2026-10-12", "陈立群", "补充对照组数据", "2.2 MB")] },
  { id: "FL-021", name: "现场应用照片 2026-10.zip", type: "zip", folderId: "F-EXP-26", size: "42.6 MB", version: "V1.0", owner: "刘启帆", createdAt: "2026-10-14", updatedAt: "2026-10-14", productId: "P-003", tags: ["现场记录"], versions: [V("V1.0", "2026-10-14", "刘启帆", "上传", "42.6 MB")] },
  { id: "FL-022", name: "配方变更审批记录.txt", type: "txt", folderId: "F-FORMULA-NOW", size: "12 KB", version: "V1.1", owner: "陈立群", createdAt: "2026-02-01", updatedAt: "2026-10-12", productId: "P-001", tags: ["审批记录"], versions: [V("V1.1", "2026-10-12", "陈立群", "追加审批条目", "12 KB")] },
  { id: "FL-023", name: "地聚物常温养护研究中期汇报.pptx", type: "pptx", folderId: "F-ACH-REP", size: "6.8 MB", version: "V1.0", owner: "周予安", createdAt: "2026-10-11", updatedAt: "2026-10-11", productId: "P-007", projectId: "RD-2026-011", tags: ["汇报材料"], versions: [V("V1.0", "2026-10-11", "周予安", "创建", "6.8 MB")] },
  { id: "FL-024", name: "2024 年度归档备份.zip", type: "zip", folderId: "F-ARCH", size: "186 MB", version: "V1.0", owner: "赵沐", createdAt: "2025-01-20", updatedAt: "2025-01-20", tags: ["归档", "备份"], versions: [V("V1.0", "2025-01-20", "赵沐", "年度归档", "186 MB")] },
];

/** 文件常用标签（可在界面扩展） */
export const FILE_TAGS = [
  "现行有效",
  "待审核",
  "归档",
  "受控",
  "对外材料",
  "试验原始记录",
  "配方",
  "工艺规程",
  "内部标准",
  "国家标准",
];

/* ============================================================
 * 七、研发计划任务（Task）—— 列表/看板/甘特/日历共享同一份数据
 * ========================================================== */
export interface Task {
  id: string;
  name: string;
  productId?: string;
  projectId?: string;
  owner: string;
  start: string;
  end: string;
  priority: Priority;
  progress: number;
  status: TaskStatus;
  /** 父任务编号，用于甘特图的层级缩进 */
  parentId?: string;
  milestone?: boolean;
  /** 前置依赖任务编号 */
  deps?: string[];
  description?: string;
  subtasks?: { name: string; done: boolean }[];
  files?: { name: string; type: FileType }[];
  note?: string;
}

export const TASKS: Task[] = [
  { id: "T-100", name: "S1 降熟料路线整体方案", productId: "P-001", projectId: "RD-2026-001", owner: "陈立群", start: "2026-01-12", end: "2026-12-30", priority: "高", progress: 68, status: "进行中", description: "统筹 RD-2026-001 全周期，含方案评审与阶段放行。", subtasks: [{ name: "年度目标确认", done: true }, { name: "阶段评审安排", done: true }, { name: "中试投料计划", done: false }] },
  { id: "T-101", name: "熟料系数 0.50 平行验证", productId: "P-001", projectId: "RD-2026-001", owner: "陈立群", start: "2026-09-01", end: "2026-10-16", priority: "高", progress: 100, status: "已完成", parentId: "T-100", deps: ["T-102"], description: "完成三组平行样并出具结论。" },
  { id: "T-102", name: "中试试产准备", productId: "P-001", projectId: "RD-2026-001", owner: "吴桐", start: "2026-10-10", end: "2026-11-06", priority: "高", progress: 42, status: "进行中", parentId: "T-100", deps: ["T-101"] },
  { id: "T-103", name: "中试投料与跟踪", productId: "P-001", projectId: "RD-2026-001", owner: "吴桐", start: "2026-11-07", end: "2026-11-28", priority: "高", progress: 0, status: "待开始", parentId: "T-100", deps: ["T-102"] },
  { id: "T-104", name: "配方冻结评审（里程碑）", productId: "P-001", projectId: "RD-2026-001", owner: "陈立群", start: "2026-11-30", end: "2026-11-30", priority: "高", progress: 0, status: "待开始", parentId: "T-100", milestone: true, deps: ["T-103"] },
  { id: "T-110", name: "成本方案 B 经济性测算", productId: "P-001", projectId: "RD-2026-002", owner: "王雪敏", start: "2026-10-01", end: "2026-10-24", priority: "中", progress: 65, status: "进行中", description: "按最新原材料报价重算单位成本。" },
  { id: "T-111", name: "原材料替代供应商考察", productId: "P-001", projectId: "RD-2026-002", owner: "吴桐", start: "2026-10-08", end: "2026-10-09", priority: "中", progress: 0, status: "已暂停", deps: ["T-112"], description: "因供应商产能问题暂停，待重新排期。" },
  { id: "T-112", name: "成本方案评审（里程碑）", productId: "P-001", projectId: "RD-2026-002", owner: "王雪敏", start: "2026-11-28", end: "2026-11-28", priority: "中", progress: 0, status: "待开始", milestone: true },
  { id: "T-120", name: "促凝组分筛选", productId: "P-001", projectId: "RD-2026-003", owner: "赵沐", start: "2026-09-20", end: "2026-10-08", priority: "中", progress: 80, status: "待审核", description: "四种促凝组分的对比，待复核确认。" },
  { id: "T-121", name: "1d 强度验证试验", productId: "P-001", projectId: "RD-2026-003", owner: "赵沐", start: "2026-10-09", end: "2026-11-10", priority: "中", progress: 30, status: "进行中", deps: ["T-120"] },
  { id: "T-130", name: "粉磨工艺参数固化", productId: "P-001", projectId: "RD-2026-004", owner: "吴桐", start: "2026-08-15", end: "2026-10-10", priority: "高", progress: 100, status: "已完成" },
  { id: "T-131", name: "工艺文件定版审核", productId: "P-001", projectId: "RD-2026-004", owner: "吴桐", start: "2026-10-11", end: "2026-10-22", priority: "高", progress: 70, status: "待审核", deps: ["T-130"] },
  { id: "T-200", name: "C30 掺量窗口验证", productId: "P-002", projectId: "RD-2026-005", owner: "王雪敏", start: "2026-10-01", end: "2026-10-28", priority: "高", progress: 60, status: "进行中", description: "当前进行四组平行掺量的强度与工作性验证。" },
  { id: "T-201", name: "C35 掺量窗口补充", productId: "P-002", projectId: "RD-2026-005", owner: "赵沐", start: "2026-10-20", end: "2026-11-20", priority: "中", progress: 0, status: "待开始", deps: ["T-200"] },
  { id: "T-202", name: "适配表发布（里程碑）", productId: "P-002", projectId: "RD-2026-005", owner: "王雪敏", start: "2026-12-15", end: "2026-12-15", priority: "中", progress: 0, status: "待开始", milestone: true },
  { id: "T-210", name: "第二来源原料比对检测", productId: "P-002", projectId: "RD-2026-006", owner: "吴桐", start: "2026-09-28", end: "2026-10-07", priority: "低", progress: 90, status: "待审核" },
  { id: "T-300", name: "中试三批次稳定性复验", productId: "P-003", projectId: "RD-2026-007", owner: "刘启帆", start: "2026-09-25", end: "2026-10-13", priority: "高", progress: 100, status: "已完成" },
  { id: "T-301", name: "移交生产评审（里程碑）", productId: "P-003", projectId: "RD-2026-007", owner: "刘启帆", start: "2026-10-20", end: "2026-10-20", priority: "高", progress: 0, status: "待开始", milestone: true, deps: ["T-300"] },
  { id: "T-302", name: "操作培训材料编制", productId: "P-003", projectId: "RD-2026-007", owner: "刘启帆", start: "2026-10-21", end: "2026-11-10", priority: "中", progress: 0, status: "待开始", deps: ["T-301"] },
  { id: "T-310", name: "28d 干燥收缩测定", productId: "P-003", projectId: "RD-2026-008", owner: "刘启帆", start: "2026-09-20", end: "2026-10-06", priority: "中", progress: 0, status: "已暂停" },
  { id: "T-320", name: "外加剂复配第 5 轮验证", productId: "P-004", projectId: "RD-2026-009", owner: "周予安", start: "2026-10-05", end: "2026-10-17", priority: "高", progress: 85, status: "进行中" },
  { id: "T-321", name: "外加剂选型结论评审（里程碑）", productId: "P-004", projectId: "RD-2026-009", owner: "周予安", start: "2026-10-31", end: "2026-10-31", priority: "高", progress: 0, status: "待开始", milestone: true, deps: ["T-320"] },
  { id: "T-400", name: "激发剂类型初筛", productId: "P-005", projectId: "RD-2026-010", owner: "陈立群", start: "2026-09-15", end: "2026-10-15", priority: "中", progress: 55, status: "进行中" },
  { id: "T-401", name: "偏高岭土可行性判断（里程碑）", productId: "P-005", projectId: "RD-2026-010", owner: "陈立群", start: "2026-12-20", end: "2026-12-20", priority: "中", progress: 0, status: "待开始", milestone: true, deps: ["T-400"] },
  { id: "T-500", name: "常温养护强度跟踪", productId: "P-007", projectId: "RD-2026-011", owner: "周予安", start: "2026-09-10", end: "2026-10-20", priority: "中", progress: 72, status: "进行中" },
  { id: "T-501", name: "中期汇报材料编制", productId: "P-007", projectId: "RD-2026-011", owner: "周予安", start: "2026-10-06", end: "2026-10-14", priority: "中", progress: 100, status: "已完成" },
  { id: "T-510", name: "再生骨料强化剂复配确认", productId: "P-006", projectId: "RD-2025-012", owner: "吴桐", start: "2026-05-10", end: "2026-06-10", priority: "低", progress: 40, status: "已暂停" },
];

/* ============================================================
 * 八、研发成果（Result）
 * ========================================================== */
export interface ResultMetric {
  key: string;
  name: string;
  unit: string;
  value: string;
}
export interface ResultFileLink {
  name: string;
  type: FileType;
  size: string;
}
export interface ResultItem {
  id: string;
  name: string;
  productId: string;
  projectId: string;
  type: ResultType;
  owner: string;
  completedAt: string;
  review: ReviewStatus;
  version: string;
  intro: string;
  background: string;
  metrics: ResultMetric[];
  expIds: string[];
  files: ResultFileLink[];
  note: string;
  versions: { version: string; date: string; owner: string; note: string }[];
}

export const RESULTS: ResultItem[] = [
  {
    id: "ACH-2026-008",
    name: "S1 熟料系数 0.50 配方体系",
    productId: "P-001",
    projectId: "RD-2026-001",
    type: "配方成果",
    owner: "陈立群",
    completedAt: "2026-10-14",
    review: "待审核",
    version: "V2.1",
    intro: "在保持 28d 强度目标区间不变的前提下，将熟料系数由 0.62 降至 0.50，形成可移交中试的配方版本。",
    background: "为响应下游对低碳胶凝材料的需求，同时在碳足迹核算口径下获得可验证的减排空间，启动了低熟料路线研究。",
    metrics: [
      { key: "m1", name: "熟料系数", unit: "", value: "0.50（原 0.62）" },
      { key: "m2", name: "28d 抗压强度", unit: "MPa", value: "44.2" },
      { key: "m3", name: "初始流动度", unit: "mm", value: "215" },
      { key: "m4", name: "胶砂需水量比", unit: "%", value: "103" },
    ],
    expIds: ["EXP-2026-0142", "EXP-2026-0141"],
    files: [
      { name: "LP-S1 现行配方 2026-10.xlsx", type: "xlsx", size: "340 KB" },
      { name: "EXP-2026-0142 原始记录.pdf", type: "pdf", size: "1.4 MB" },
      { name: "熟料系数降低路径总结报告.pdf", type: "pdf", size: "2.2 MB" },
    ],
    note: "60min 流动度仍偏低，需与外加剂项目联合改进后再归档。",
    versions: [
      { version: "V2.1", date: "2026-10-14", owner: "陈立群", note: "补充平行样数据" },
      { version: "V2.0", date: "2026-09-28", owner: "陈立群", note: "完成性能指标汇总" },
    ],
  },
  {
    id: "ACH-2026-007",
    name: "GS 自流平中试配方定型",
    productId: "P-003",
    projectId: "RD-2026-007",
    type: "配方成果",
    owner: "刘启帆",
    completedAt: "2026-10-13",
    review: "已通过",
    version: "V3.0",
    intro: "完成三批次中试稳定性复验，形成可移交生产的自流平砂浆配方版本。",
    background: "此前 HR-2025 版本在夏季施工场景下出现凝结时间波动，需要通过中试复核找到稳定窗口。",
    metrics: [
      { key: "m1", name: "初始流动度", unit: "mm", value: "143–146" },
      { key: "m2", name: "20min 流动度", unit: "mm", value: "131–134" },
      { key: "m3", name: "24h 抗压", unit: "MPa", value: "13.2–13.8" },
      { key: "m4", name: "28d 抗压", unit: "MPa", value: "21.9–22.4" },
    ],
    expIds: ["EXP-2026-0127"],
    files: [
      { name: "GS 自流平现行配方 2026-10.xlsx", type: "xlsx", size: "286 KB" },
      { name: "EXP-2026-0127 中试复核报告.pdf", type: "pdf", size: "820 KB" },
    ],
    note: "移交生产前需同步完成工艺文件更新与培训材料。",
    versions: [
      { version: "V3.0", date: "2026-10-13", owner: "刘启帆", note: "审核通过，准备移交" },
      { version: "V2.0", date: "2026-09-30", owner: "刘启帆", note: "完成第二批复核" },
    ],
  },
  {
    id: "ACH-2026-006",
    name: "S1 粉磨工艺降电耗方案",
    productId: "P-001",
    projectId: "RD-2026-004",
    type: "工艺成果",
    owner: "吴桐",
    completedAt: "2026-10-08",
    review: "待审核",
    version: "V2.0",
    intro: "通过调整粉磨细度与级配，在保证比表面积稳定的前提下降低单位电耗。",
    background: "生产侧反馈单位电耗偏高，且具有季节性波动，需要在工艺侧给出稳定的参数窗口。",
    metrics: [
      { key: "m1", name: "比表面积", unit: "m²/kg", value: "目标区间内稳定" },
      { key: "m2", name: "单位电耗", unit: "kWh/t", value: "待确认（需产线复测）" },
    ],
    expIds: ["EXP-2026-0141"],
    files: [{ name: "粉磨工艺规程 2026.pdf", type: "pdf", size: "1.8 MB" }],
    note: "电耗数据需产线正式投运后复测，当前数值不作为最终结论。",
    versions: [{ version: "V2.0", date: "2026-10-08", owner: "吴桐", note: "补充电耗控制要求" }],
  },
  {
    id: "ACH-2026-005",
    name: "低熟料胶凝材料专利交底书",
    productId: "P-001",
    projectId: "RD-2026-001",
    type: "专利相关资料",
    owner: "陈立群",
    completedAt: "2026-10-10",
    review: "草稿",
    version: "V1.6",
    intro: "围绕低熟料胶凝材料体系整理的专利交底材料，含实施例数据。",
    background: "对低熟料配方路线进行知识产权保护，需在公开披露之前完成提交。",
    metrics: [{ key: "m1", name: "实施例数量", unit: "组", value: "3" }],
    expIds: ["EXP-2026-0142"],
    files: [{ name: "低熟料胶凝材料专利交底书.docx", type: "docx", size: "1.1 MB" }],
    note: "提交前需经技术与知识产权双重审核。",
    versions: [{ version: "V1.6", date: "2026-10-10", owner: "陈立群", note: "补充实施例数据" }],
  },
  {
    id: "ACH-2026-004",
    name: "C2 掺合料掺量适配表（初稿）",
    productId: "P-002",
    projectId: "RD-2026-005",
    type: "产品技术方案",
    owner: "王雪敏",
    completedAt: "2026-10-15",
    review: "草稿",
    version: "V0.3",
    intro: "整理 C2 掺合料在不同强度等级混凝土中的掺量窗口，供商务与技术对接使用。",
    background: "商务侧需要一份可对外说明的掺量建议表，替代此前口头传递的经验值。",
    metrics: [
      { key: "m1", name: "推荐掺量（C30）", unit: "%", value: "15–25" },
      { key: "m2", name: "推荐掺量（C35）", unit: "%", value: "验证中" },
    ],
    expIds: ["EXP-2026-0133"],
    files: [{ name: "LP-C2 掺合料产品简介.docx", type: "docx", size: "386 KB" }],
    note: "C35 等级数据未完成，暂不作为正式发布版本。",
    versions: [{ version: "V0.3", date: "2026-10-15", owner: "王雪敏", note: "更新 C30 数据" }],
  },
  {
    id: "ACH-2026-003",
    name: "外加剂经时损失改善报告",
    productId: "P-004",
    projectId: "RD-2026-009",
    type: "技术报告",
    owner: "周予安",
    completedAt: "2026-10-04",
    review: "已通过",
    version: "V1.4",
    intro: "针对低熟料体系的经时损失问题，给出外加剂复配的建议方案与适用范围。",
    background: "现场反馈低熟料体系在高温天气下经时损失明显，需要给出可操作的改善路径。",
    metrics: [
      { key: "m1", name: "60min 经时损失", unit: "mm", value: "改善幅度待同步至整体结论" },
    ],
    expIds: ["EXP-2026-0119"],
    files: [{ name: "地聚物常温养护研究中期汇报.pptx", type: "pptx", size: "6.8 MB" }],
    note: "最终选型结论待第 5 轮复配验证后确认。",
    versions: [{ version: "V1.4", date: "2026-10-04", owner: "周予安", note: "补充 60min 数据" }],
  },
  {
    id: "ACH-2026-002",
    name: "再生骨料界面强化技术小结",
    productId: "P-006",
    projectId: "RD-2025-012",
    type: "技术报告",
    owner: "吴桐",
    completedAt: "2026-06-24",
    review: "已驳回",
    version: "V1.0",
    intro: "暂停前的阶段性小结，记录了界面强化处理的初步数据与被驳回的原因。",
    background: "原材料供应不稳定导致该项目暂停，阶段性数据整理归档供后续重启参考。",
    metrics: [{ key: "m1", name: "28d 抗压提升", unit: "%", value: "数据不完整，未形成结论" }],
    expIds: ["EXP-2026-0108"],
    files: [],
    note: "审核驳回原因：样本量不足，且缺少原材料来源稳定性说明。",
    versions: [{ version: "V1.0", date: "2026-06-24", owner: "吴桐", note: "阶段性归档" }],
  },
  {
    id: "ACH-2026-001",
    name: "地聚物常温养护中期技术报告",
    productId: "P-007",
    projectId: "RD-2026-011",
    type: "技术报告",
    owner: "周予安",
    completedAt: "2026-10-11",
    review: "已通过",
    version: "V1.1",
    intro: "常温养护条件下地聚物体系强度发展规律的中期总结。",
    background: "作为前瞻储备技术，需要在中期节点上判断是否有必要继续投入。",
    metrics: [
      { key: "m1", name: "7d 抗压", unit: "MPa", value: "实验数据详见记录" },
      { key: "m2", name: "28d 抗压", unit: "MPa", value: "实验数据详见记录" },
    ],
    expIds: ["EXP-2026-0112"],
    files: [{ name: "地聚物常温养护研究中期汇报.pptx", type: "pptx", size: "6.8 MB" }],
    note: "中期结论偏向继续投入，需在下个节点前完成水解体系稳定性评估。",
    versions: [{ version: "V1.1", date: "2026-10-11", owner: "周予安", note: "更新中期结论" }],
  },
];

/** 某成果通过产品 / 项目关系间接关联到的文件 */
export const filesOfResult = (resultId: string) => {
  const r = RESULTS.find((x) => x.id === resultId);
  if (!r) return [];
  const names = new Set(r.files.map((f) => f.name));
  return FILES.filter((f) => names.has(f.name));
};

/* ============================================================
 * 九、研发总览：核心指标 / 待办 / 动态
 * ========================================================== */

/** 核心指标卡：数值由上面数据实时推导，避免与列表不一致 */
export function buildOverviewStats() {
  const ongoingProjects = PROJECTS.filter((p) => p.status === "进行中").length;
  const pendingExp = EXPERIMENTS.filter((e) => e.status === "草稿" || e.status === "进行中" || e.status === "待复核").length;
  const doneExp = EXPERIMENTS.filter((e) => e.status === "已完成").length;
  const pendingFiles = FILES.filter((f) => f.tags.includes("待审核") || f.tags.includes("需复核")).length;
  const doneProjects = PROJECTS.filter((p) => p.status === "已完成").length;
  return [
    { key: "products", label: "产品总数量", value: String(PRODUCTS.length), unit: "个", tone: "primary" as const, hint: `覆盖 ${PRODUCT_CATEGORIES.length} 个类别` },
    { key: "ongoing", label: "进行中研发项目", value: String(ongoingProjects), unit: "项", tone: "running" as const, hint: `关联 ${new Set(PROJECTS.filter((p) => p.status === "进行中").map((p) => p.productId)).size} 个产品` },
    { key: "pendingExp", label: "待完成试验", value: String(pendingExp), unit: "次", tone: "warning" as const, hint: "含草稿、进行中、待复核" },
    { key: "doneExp", label: "本月完成试验", value: String(doneExp), unit: "次", tone: "success" as const, hint: "按当前筛时间口径统计" },
    { key: "pendingFiles", label: "待审核研发文件", value: String(pendingFiles), unit: "份", tone: "warning" as const, hint: "含待审核与需复核标签" },
    { key: "doneProjects", label: "已完成研发项目", value: String(doneProjects), unit: "项", tone: "success" as const, hint: "累计结题，存档可查" },
  ];
}

/** 我的研发待办（演示用固定集合，实际应由后端按当前用户计算） */
export const MY_TODOS: { group: string; tone: "running" | "warning" | "danger" | "neutral"; items: { id: string; text: string; meta: string }[] }[] = [
  {
    group: "今日待完成任务",
    tone: "running",
    items: [
      { id: "TD-01", text: "完成 T-320 外加剂复配第 5 轮验证数据录入", meta: "截止 10-17 · 高优先级" },
      { id: "TD-02", text: "整理 S1 降熟料路线的中试试产准备清单", meta: "截止 10-16 · T-102" },
    ],
  },
  {
    group: "待执行试验",
    tone: "running",
    items: [
      { id: "TD-03", text: "EXP-2026-0133 C2 掺量窗口 C30 适配", meta: "RD-2026-005 · 进行中" },
      { id: "TD-04", text: "EXP-2026-0136 S1 1d 强度促凝方案筛选", meta: "RD-2026-003 · 进行中" },
    ],
  },
  {
    group: "待审核记录",
    tone: "warning",
    items: [
      { id: "TD-05", text: "EXP-2026-0138 成本方案 B 试配（待复核）", meta: "王雪敏提交 · 10-15" },
      { id: "TD-06", text: "粉磨工艺规程 V2.0（待审核）", meta: "吴桐提交 · 10-08" },
    ],
  },
  {
    group: "即将到期的研发计划",
    tone: "warning",
    items: [
      { id: "TD-07", text: "T-301 GS 移交生产评审（里程碑）", meta: "10-20 · 剩余 4 天" },
      { id: "TD-08", text: "T-320 外加剂复配第 5 轮验证", meta: "10-17 · 剩余 1 天" },
    ],
  },
  {
    group: "已逾期任务",
    tone: "danger",
    items: [
      { id: "TD-09", text: "T-310 28d 干燥收缩测定（已暂停）", meta: "原定 10-06 · 逾期 10 天" },
      { id: "TD-10", text: "T-111 原材料替代供应商考察", meta: "原定 10-09 · 逾期 7 天" },
    ],
  },
];

/** 最近研发动态 */
export interface RdActivity {
  id: string;
  type: "试验记录" | "文件上传" | "项目进度" | "配方版本" | "任务完成" | "成果更新";
  time: string;
  text: string;
  actor: string;
}
export const ACTIVITIES: RdActivity[] = [
  { id: "A-01", type: "试验记录", time: "10-15 17:30", text: "新增试验记录《C2 掺量窗口 C30 适配》", actor: "王雪敏" },
  { id: "A-02", type: "文件上传", time: "10-15 16:02", text: "2026 试验台账汇总.xlsx 更新至 V1.8", actor: "赵沐" },
  { id: "A-03", type: "项目进度", time: "10-15 11:05", text: "RD-2026-002 成本优化项目进度更新至 45%", actor: "王雪敏" },
  { id: "A-04", type: "配方版本", time: "10-14 16:22", text: "LP-S1 熟料系数平行验证记录更新到 V2.1", actor: "陈立群" },
  { id: "A-05", type: "任务完成", time: "10-14 15:40", text: "T-501 中期汇报材料编制 已完成", actor: "周予安" },
  { id: "A-06", type: "文件上传", time: "10-14 09:20", text: "EXP-2026-0122 草稿记录新增 2 个附件", actor: "周予安" },
  { id: "A-07", type: "成果更新", time: "10-13 15:47", text: "成果 ACH-2026-007 审核通过，进入移交流程", actor: "刘启帆" },
  { id: "A-08", type: "试验记录", time: "10-13 08:55", text: "《GS 中试配方稳定性复验》提交复核", actor: "刘启帆" },
  { id: "A-09", type: "配方版本", time: "10-12 14:30", text: "LP-S1 现行配方更新至 V4.1（熟料系数调整）", actor: "陈立群" },
  { id: "A-10", type: "项目进度", time: "10-12 10:15", text: "RD-2026-001 阶段推进至 中试", actor: "陈立群" },
];

/* ============================================================
 * 十、日期工具（供甘特图 / 日历复用，纯 UI 计算）
 * ========================================================== */
const MS_PER_DAY = 86400000;

/** 解析 YYYY-MM-DD 为 UTC 零点时间戳，避免时区偏移 */
export function dayIndex(date: string): number {
  return Math.round(Date.parse(`${date}T00:00:00Z`) / MS_PER_DAY);
}
export function addDaysISO(iso: string, days: number): string {
  return new Date((dayIndex(iso) + days) * MS_PER_DAY).toISOString().slice(0, 10);
}
export function diffDays(a: string, b: string): number {
  return dayIndex(b) - dayIndex(a);
}
export function startOfWeek(iso: string): string {
  const d = new Date(dayIndex(iso) * MS_PER_DAY);
  const dow = d.getUTCDay(); // 0=周日
  const shift = dow === 0 ? -6 : 1 - dow; // 周一为一周起点
  return addDaysISO(iso, shift);
}
export function startOfMonth(iso: string): string {
  return `${iso.slice(0, 7)}-01`;
}
export function endOfMonth(iso: string): string {
  const y = Number(iso.slice(0, 4));
  const m = Number(iso.slice(5, 7));
  const last = new Date(Date.UTC(y, m, 0)).getUTCDate();
  return `${iso.slice(0, 7)}-${String(last).padStart(2, "0")}`;
}
export function dowLabel(iso: string): string {
  return ["周日", "周一", "周二", "周三", "周四", "周五", "周六"][new Date(dayIndex(iso) * MS_PER_DAY).getUTCDay()];
}

/** 今天的日期（演示固定为 2026-10-16，便于 UI 表现稳定） */
export const TODAY = "2026-10-16";
