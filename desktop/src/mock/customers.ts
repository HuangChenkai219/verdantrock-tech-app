/**
 * ⚠️ 演示数据（Mock Data）
 * 本文件所有数据仅用于客户管理模块 UI 演示，不是真实客户/业务数据。
 * 接入后端后，以 API 替换本文件即可，页面组件无需改动。
 */

/* ===== 类型定义 ===== */

/** 客户状态 */
export type CustStatus = "待联系" | "跟进中" | "样品测试" | "合作中" | "已暂停";
/** 客户关系状态标签色 */
export const CUST_STATUS_TONE: Record<CustStatus, "neutral" | "running" | "warning" | "success"> = {
  待联系: "neutral",
  跟进中: "running",
  样品测试: "warning",
  合作中: "success",
  已暂停: "neutral",
};

export interface Customer {
  /** 客户编号 */
  id: string;
  name: string;
  country: string;
  city: string;
  /** 企业类别 */
  category: string;
  /** 主要联系人 */
  contact: string;
  phone: string;
  /** 客户负责人 */
  owner: string;
  status: CustStatus;
  lastFollow: string;
  nextFollow: string;
  createdAt: string;
  /** 数据来源 */
  source: "线索采集转化" | "手动创建" | "批量导入";
  /** 关联的原始线索编号（线索转化时保留） */
  leadId?: string;
  leadVerified?: string;
  address: string;
  website: string;
  /** E-teams 同步 */
  eteamsId?: string;
  eteamsSync: "已同步" | "待同步" | "同步失败" | "未接入";
  eteamsTime?: string;
}

export interface Contact {
  id: string;
  customerId: string;
  name: string;
  title: string;
  phone: string;
  email: string;
  dept: string;
  note: string;
  primary: boolean;
}

/** 低碳胶凝材料产品线 */
export const PRODUCT_LINES = [
  "超级粉煤灰",
  "超级掺合料",
  "低热矿粉",
  "管桩免压蒸掺合料",
  "其他产品",
] as const;

export interface ProductDemand {
  id: string;
  customerId: string;
  product: string;
  /** 预计采购量，如 "3,000 吨/月" */
  volume: string;
  cycle: string;
  targetPrice: string;
  requirements: string;
  equipment: string;
  note: string;
}

export type FollowMethod = "电话" | "邮件" | "企业微信" | "现场拜访" | "视频会议" | "其他";
export const FOLLOW_METHODS: FollowMethod[] = ["电话", "邮件", "企业微信", "现场拜访", "视频会议", "其他"];

export interface FollowUp {
  id: string;
  customerId: string;
  customerName: string;
  contact: string;
  owner: string;
  method: FollowMethod;
  date: string;
  content: string;
  feedback: string;
  nextPlan: string;
  nextDate: string;
  priority: "高" | "中" | "低";
  /** 是否已完成本次跟进 */
  done: boolean;
}

/** 商机阶段（顺序即看板列顺序） */
export const OPP_STAGES = ["初步接洽", "需求确认", "样品测试", "商务报价", "商务谈判", "成交/关闭"] as const;
export type OppStage = (typeof OPP_STAGES)[number];

export interface Opportunity {
  id: string;
  name: string;
  customerId: string;
  customerName: string;
  product: string;
  spec: string;
  /** 预计采购量 */
  volume: string;
  /** 预计成交金额（万元），仅预估口径，不代表实际销售收入 */
  amount: number;
  currency: string;
  owner: string;
  stage: OppStage;
  expectedDate: string;
  quotes: { date: string; price: string; note: string }[];
  sampleProgress: string;
  note: string;
}

/* ===== 客户档案（16 条演示数据） ===== */

export const CUSTOMERS: Customer[] = [
  { id: "C-2026-001", name: "Alliance Concrete Pte Ltd", country: "新加坡", city: "新加坡", category: "混凝土搅拌站", contact: "Daniel Tan", phone: "+65 6288 0142", owner: "张明", status: "合作中", lastFollow: "2026-10-14", nextFollow: "2026-10-21", createdAt: "2026-03-12", source: "线索采集转化", leadId: "LD-SG-00842", leadVerified: "已验证", address: "21 Sungei Kadut Street 1, Singapore", website: "allianceconcrete.com.sg", eteamsId: "ET-CU-10021", eteamsSync: "已同步", eteamsTime: "2026-10-14 18:02" },
  { id: "C-2026-002", name: "Euro-Concrete Pte Ltd", country: "新加坡", city: "新加坡", category: "混凝土搅拌站", contact: "Sarah Lim", phone: "+65 6451 7730", owner: "张明", status: "样品测试", lastFollow: "2026-10-13", nextFollow: "2026-10-16", createdAt: "2026-05-08", source: "线索采集转化", leadId: "LD-SG-01196", leadVerified: "已验证", address: "8 Tuas Ave 13, Singapore", website: "euro-concrete.sg", eteamsId: "ET-CU-10087", eteamsSync: "已同步", eteamsTime: "2026-10-13 17:40" },
  { id: "C-2026-003", name: "Harapan Ready Mix Sdn Bhd", country: "马来西亚", city: "新山", category: "混凝土搅拌站", contact: "Ahmad Razif", phone: "+60 7-351 2208", owner: "李婷", status: "跟进中", lastFollow: "2026-10-10", nextFollow: "2026-10-17", createdAt: "2026-06-19", source: "线索采集转化", leadId: "LD-MY-00318", leadVerified: "已验证", address: "Pasir Gudang, Johor, Malaysia", website: "—", eteamsSync: "待同步" },
  { id: "C-2026-004", name: "Bangkok Precast Co., Ltd.", country: "泰国", city: "曼谷", category: "预制构件厂", contact: "Somchai P.", phone: "+66 2 719 4400", owner: "李婷", status: "跟进中", lastFollow: "2026-10-09", nextFollow: "2026-10-14", createdAt: "2026-07-02", source: "线索采集转化", leadId: "LD-TH-00177", leadVerified: "待复核", address: "Bang Na, Bangkok, Thailand", website: "bangkokprecast.co.th", eteamsSync: "同步失败", eteamsTime: "2026-10-11 09:12" },
  { id: "C-2026-005", name: "VinaMix Concrete JSC", country: "越南", city: "胡志明市", category: "混凝土搅拌站", contact: "Nguyen Van An", phone: "+84 28 3896 5521", owner: "王强", status: "待联系", lastFollow: "—", nextFollow: "2026-10-16", createdAt: "2026-09-25", source: "线索采集转化", leadId: "LD-VN-00521", leadVerified: "已验证", address: "District 9, Ho Chi Minh City, Vietnam", website: "—", eteamsSync: "未接入" },
  { id: "C-2026-006", name: "Merdeka Beton PT", country: "印度尼西亚", city: "雅加达", category: "混凝土搅拌站", contact: "Budi Santoso", phone: "+62 21 460 8817", owner: "王强", status: "待联系", lastFollow: "—", nextFollow: "2026-10-15", createdAt: "2026-09-28", source: "线索采集转化", leadId: "LD-ID-00264", leadVerified: "待复核", address: "Cakung, Jakarta, Indonesia", website: "—", eteamsSync: "未接入" },
  { id: "C-2026-007", name: "GreenBuild Materials Sdn Bhd", country: "马来西亚", city: "吉隆坡", category: "建材贸易商", contact: "Chong Wei", phone: "+60 3 7782 3366", owner: "李婷", status: "跟进中", lastFollow: "2026-10-12", nextFollow: "2026-10-19", createdAt: "2026-04-15", source: "手动创建", address: "Petaling Jaya, Selangor, Malaysia", website: "greenbuild.my", eteamsId: "ET-CU-10045", eteamsSync: "已同步", eteamsTime: "2026-10-12 16:20" },
  { id: "C-2026-008", name: "Sunway Pile Works Sdn Bhd", country: "马来西亚", city: "莎阿南", category: "管桩厂", contact: "Lim Kah Seng", phone: "+60 3 5511 9020", owner: "张明", status: "样品测试", lastFollow: "2026-10-11", nextFollow: "2026-10-18", createdAt: "2026-05-30", source: "批量导入", address: "Shah Alam, Selangor, Malaysia", website: "—", eteamsId: "ET-CU-10063", eteamsSync: "已同步", eteamsTime: "2026-10-11 11:05" },
  { id: "C-2026-009", name: "Siam Cement Trading", country: "泰国", city: "曼谷", category: "建材贸易商", contact: "Nattaya K.", phone: "+66 2 586 7788", owner: "王强", status: "跟进中", lastFollow: "2026-10-08", nextFollow: "2026-10-15", createdAt: "2026-08-06", source: "线索采集转化", leadId: "LD-TH-00209", leadVerified: "已验证", address: "Sathorn, Bangkok, Thailand", website: "—", eteamsSync: "待同步" },
  { id: "C-2026-010", name: "MegaMix Concrete Pte Ltd", country: "新加坡", city: "新加坡", category: "混凝土搅拌站", contact: "Kelvin Ng", phone: "+65 6842 5510", owner: "张明", status: "合作中", lastFollow: "2026-10-15", nextFollow: "2026-10-22", createdAt: "2026-02-18", source: "手动创建", address: "50 Pioneer Rd, Singapore", website: "megamix.sg", eteamsId: "ET-CU-10008", eteamsSync: "已同步", eteamsTime: "2026-10-15 09:30" },
  { id: "C-2026-011", name: "An Phu Construction Materials", country: "越南", city: "河内", category: "工程承包商", contact: "Tran Minh", phone: "+84 24 3775 2214", owner: "王强", status: "已暂停", lastFollow: "2026-08-20", nextFollow: "—", createdAt: "2026-06-11", source: "批量导入", address: "Long Bien, Hanoi, Vietnam", website: "—", eteamsSync: "未接入" },
  { id: "C-2026-012", name: "Filcrete Corp.", country: "菲律宾", city: "马尼拉", category: "混凝土搅拌站", contact: "Maria Santos", phone: "+63 2 8890 1145", owner: "李婷", status: "待联系", lastFollow: "—", nextFollow: "2026-10-17", createdAt: "2026-10-06", source: "线索采集转化", leadId: "LD-PH-00093", leadVerified: "待复核", address: "Quezon City, Metro Manila, Philippines", website: "—", eteamsSync: "未接入" },
  { id: "C-2026-013", name: "UniPrecast Sdn Bhd", country: "马来西亚", city: "槟城", category: "预制构件厂", contact: "Ooi Boon Huat", phone: "+60 4 397 6620", owner: "张明", status: "跟进中", lastFollow: "2026-10-13", nextFollow: "2026-10-20", createdAt: "2026-07-22", source: "线索采集转化", leadId: "LD-MY-00402", leadVerified: "已验证", address: "Butterworth, Penang, Malaysia", website: "uniprecast.com.my", eteamsSync: "待同步" },
  { id: "C-2026-014", name: "Nusantara Readymix PT", country: "印度尼西亚", city: "泗水", category: "混凝土搅拌站", contact: "Dewi Lestari", phone: "+62 31 843 7702", owner: "王强", status: "跟进中", lastFollow: "2026-10-07", nextFollow: "2026-10-13", createdAt: "2026-08-29", source: "线索采集转化", leadId: "LD-ID-00311", leadVerified: "已验证", address: "Gresik, East Java, Indonesia", website: "—", eteamsSync: "未接入" },
  { id: "C-2026-015", name: "AsiaGreen Institute", country: "新加坡", city: "新加坡", category: "科研机构", contact: "Dr. Rachel Goh", phone: "+65 6516 2080", owner: "张明", status: "跟进中", lastFollow: "2026-10-14", nextFollow: "2026-10-28", createdAt: "2026-09-02", source: "手动创建", address: "Kent Ridge, Singapore", website: "—", eteamsSync: "未接入" },
  { id: "C-2026-016", name: "ThaiPile Manufacturing", country: "泰国", city: "罗勇", category: "管桩厂", contact: "Prasert W.", phone: "+66 38 632 540", owner: "李婷", status: "待联系", lastFollow: "—", nextFollow: "2026-10-19", createdAt: "2026-10-10", source: "线索采集转化", leadId: "LD-TH-00256", leadVerified: "已验证", address: "Rayong, Thailand", website: "—", eteamsSync: "未接入" },
];

/* ===== 联系人 ===== */

export const CONTACTS: Contact[] = [
  { id: "CT-01", customerId: "C-2026-001", name: "Daniel Tan", title: "采购经理", phone: "+65 6288 0142", email: "d.tan@allianceconcrete.com.sg", dept: "采购部", note: "主要决策人", primary: true },
  { id: "CT-02", customerId: "C-2026-001", name: "Grace Lee", title: "实验室主管", phone: "+65 6288 0148", email: "g.lee@allianceconcrete.com.sg", dept: "技术部", note: "负责样品检测", primary: false },
  { id: "CT-03", customerId: "C-2026-002", name: "Sarah Lim", title: "运营总监", phone: "+65 6451 7730", email: "sarah@euro-concrete.sg", dept: "运营部", note: "", primary: true },
  { id: "CT-04", customerId: "C-2026-003", name: "Ahmad Razif", title: "厂长", phone: "+60 7-351 2208", email: "razif@harapanrm.com", dept: "生产部", note: "偏好 WhatsApp 沟通", primary: true },
  { id: "CT-05", customerId: "C-2026-008", name: "Lim Kah Seng", title: "技术负责人", phone: "+60 3 5511 9020", email: "ks.lim@sunwaypile.com", dept: "技术部", note: "", primary: true },
  { id: "CT-06", customerId: "C-2026-010", name: "Kelvin Ng", title: "总经理", phone: "+65 6842 5510", email: "kelvin@megamix.sg", dept: "管理层", note: "", primary: true },
];

/* ===== 产品需求 ===== */

export const DEMANDS: ProductDemand[] = [
  { id: "DM-01", customerId: "C-2026-001", product: "超级粉煤灰", volume: "3,000 吨/月", cycle: "按月滚动采购", targetPrice: "待谈", requirements: "需满足 SS EN 450 标准，细度 ≤12%", equipment: "自有粉磨站", note: "现有供应商合同 2027 年 3 月到期" },
  { id: "DM-02", customerId: "C-2026-002", product: "超级掺合料", volume: "1,500 吨/月", cycle: "季度合同", targetPrice: "≤ 95 SGD/吨", requirements: "需先完成 C3A 适应性测试", equipment: "无粉磨设备，直接掺配", note: "" },
  { id: "DM-03", customerId: "C-2026-008", product: "管桩免压蒸掺合料", volume: "800 吨/月", cycle: "待定", targetPrice: "待谈", requirements: "免压蒸强度达标（管桩工艺）", equipment: "蒸养池 4 座", note: "样品测试进行中" },
  { id: "DM-04", customerId: "C-2026-010", product: "低热矿粉", volume: "2,000 吨/月", cycle: "半年框架", targetPrice: "≤ 88 SGD/吨", requirements: "大体积混凝土水化热控制", equipment: "—", note: "" },
];

/* ===== 跟进记录 ===== */

export const FOLLOWUPS: FollowUp[] = [
  { id: "FU-1001", customerId: "C-2026-001", customerName: "Alliance Concrete Pte Ltd", contact: "Daniel Tan", owner: "张明", method: "现场拜访", date: "2026-10-14", content: "10 月供货对账，讨论 11 月增量", feedback: "客户希望增加超级粉煤灰供应量", nextPlan: "提交增量报价单", nextDate: "2026-10-21", priority: "高", done: true },
  { id: "FU-1002", customerId: "C-2026-002", customerName: "Euro-Concrete Pte Ltd", contact: "Sarah Lim", owner: "张明", method: "视频会议", date: "2026-10-13", content: "第三批样品测试数据评审", feedback: "强度达标，和易性需微调", nextPlan: "调整配方后寄送第四批样品", nextDate: "2026-10-16", priority: "高", done: true },
  { id: "FU-1003", customerId: "C-2026-008", customerName: "Sunway Pile Works Sdn Bhd", contact: "Lim Kah Seng", owner: "张明", method: "电话", date: "2026-10-11", content: "免压蒸掺合料试产安排", feedback: "试产排期 10 月下旬", nextPlan: "确认试产日期并到场", nextDate: "2026-10-18", priority: "中", done: true },
  { id: "FU-1004", customerId: "C-2026-007", customerName: "GreenBuild Materials Sdn Bhd", contact: "Chong Wei", owner: "李婷", method: "企业微信", date: "2026-10-12", content: "介绍低碳胶凝材料产品线", feedback: "对超级掺合料有兴趣", nextPlan: "发送产品资料与价格表", nextDate: "2026-10-19", priority: "中", done: true },
  { id: "FU-1005", customerId: "C-2026-013", customerName: "UniPrecast Sdn Bhd", contact: "Ooi Boon Huat", owner: "张明", method: "邮件", date: "2026-10-13", content: "发送超级粉煤灰技术参数", feedback: "待客户内部评估", nextPlan: "一周后电话回访", nextDate: "2026-10-20", priority: "低", done: true },
  { id: "FU-1006", customerId: "C-2026-009", customerName: "Siam Cement Trading", contact: "Nattaya K.", owner: "王强", method: "电话", date: "2026-10-08", content: "初步需求沟通", feedback: "需要泰语版资料", nextPlan: "准备泰语资料后再次联系", nextDate: "2026-10-15", priority: "中", done: true },
  { id: "FU-1007", customerId: "C-2026-014", customerName: "Nusantara Readymix PT", contact: "Dewi Lestari", owner: "王强", method: "视频会议", date: "2026-10-07", content: "介绍公司与产品", feedback: "要求提供印尼 SNI 认证情况", nextPlan: "整理认证文件", nextDate: "2026-10-13", priority: "高", done: true },
  { id: "FU-1008", customerId: "C-2026-004", customerName: "Bangkok Precast Co., Ltd.", contact: "Somchai P.", owner: "李婷", method: "其他", date: "2026-10-09", content: "WhatsApp 沟通样品寄送地址", feedback: "确认收样地址", nextPlan: "安排样品寄送", nextDate: "2026-10-14", priority: "中", done: true },
  /* 待办：今天及逾期 */
  { id: "FU-1009", customerId: "C-2026-002", customerName: "Euro-Concrete Pte Ltd", contact: "Sarah Lim", owner: "张明", method: "视频会议", date: "2026-10-16", content: "第四批样品测试方案确认", feedback: "", nextPlan: "", nextDate: "2026-10-16", priority: "高", done: false },
  { id: "FU-1010", customerId: "C-2026-005", customerName: "VinaMix Concrete JSC", contact: "Nguyen Van An", owner: "王强", method: "电话", date: "2026-10-16", content: "首次联系，介绍产品线", feedback: "", nextPlan: "", nextDate: "2026-10-16", priority: "中", done: false },
  { id: "FU-1011", customerId: "C-2026-006", customerName: "Merdeka Beton PT", contact: "Budi Santoso", owner: "王强", method: "邮件", date: "2026-10-15", content: "发送公司介绍与产品目录", feedback: "", nextPlan: "", nextDate: "2026-10-15", priority: "低", done: false },
  { id: "FU-1012", customerId: "C-2026-014", customerName: "Nusantara Readymix PT", contact: "Dewi Lestari", owner: "王强", method: "邮件", date: "2026-10-13", content: "发送 SNI 认证文件（逾期未发）", feedback: "", nextPlan: "", nextDate: "2026-10-13", priority: "高", done: false },
  { id: "FU-1013", customerId: "C-2026-012", customerName: "Filcrete Corp.", contact: "Maria Santos", owner: "李婷", method: "电话", date: "2026-10-17", content: "首次电话联系", feedback: "", nextPlan: "", nextDate: "2026-10-17", priority: "中", done: false },
  { id: "FU-1014", customerId: "C-2026-010", customerName: "MegaMix Concrete Pte Ltd", contact: "Kelvin Ng", owner: "张明", method: "现场拜访", date: "2026-10-22", content: "季度合作回顾", feedback: "", nextPlan: "", nextDate: "2026-10-22", priority: "中", done: false },
];

/* ===== 商机 ===== */

export const OPPORTUNITIES: Opportunity[] = [
  { id: "OP-2026-011", name: "Alliance 超级粉煤灰增量采购", customerId: "C-2026-001", customerName: "Alliance Concrete", product: "超级粉煤灰", spec: "SS EN 450，细度 ≤12%", volume: "+1,000 吨/月", amount: 540, currency: "SGD 万元", owner: "张明", stage: "商务谈判", expectedDate: "2026-11-30", quotes: [{ date: "2026-10-01", price: "90 SGD/吨", note: "首轮报价" }], sampleProgress: "已通过", note: "" },
  { id: "OP-2026-010", name: "Euro-Concrete 超级掺合料年度合同", customerId: "C-2026-002", customerName: "Euro-Concrete", product: "超级掺合料", spec: "C3A 适应性测试通过", volume: "1,500 吨/月", amount: 820, currency: "SGD 万元", owner: "张明", stage: "商务报价", expectedDate: "2026-12-15", quotes: [{ date: "2026-10-10", price: "94 SGD/吨", note: "含运费" }], sampleProgress: "第三批达标，第四批进行中", note: "" },
  { id: "OP-2026-009", name: "Sunway 免压蒸掺合料试产转量产", customerId: "C-2026-008", customerName: "Sunway Pile Works", product: "管桩免压蒸掺合料", spec: "免压蒸强度达标", volume: "800 吨/月", amount: 460, currency: "MYR 万元", owner: "张明", stage: "样品测试", expectedDate: "2027-01-31", quotes: [], sampleProgress: "试产排期 10 月下旬", note: "" },
  { id: "OP-2026-008", name: "GreenBuild 超级掺合料经销", customerId: "C-2026-007", customerName: "GreenBuild Materials", product: "超级掺合料", spec: "—", volume: "600 吨/月", amount: 300, currency: "MYR 万元", owner: "李婷", stage: "需求确认", expectedDate: "2026-12-31", quotes: [], sampleProgress: "—", note: "经销模式，价格敏感" },
  { id: "OP-2026-007", name: "UniPrecast 超级粉煤灰采购", customerId: "C-2026-013", customerName: "UniPrecast", product: "超级粉煤灰", spec: "待确认", volume: "1,200 吨/月", amount: 390, currency: "MYR 万元", owner: "张明", stage: "初步接洽", expectedDate: "2027-03-31", quotes: [], sampleProgress: "—", note: "" },
  { id: "OP-2026-006", name: "MegaMix 低热矿粉年度框架", customerId: "C-2026-010", customerName: "MegaMix Concrete", product: "低热矿粉", spec: "水化热控制达标", volume: "2,000 吨/月", amount: 960, currency: "SGD 万元", owner: "张明", stage: "成交/关闭", expectedDate: "2026-09-30", quotes: [{ date: "2026-08-20", price: "86 SGD/吨", note: "年度框架价" }], sampleProgress: "已通过", note: "已成交（演示数据）" },
  { id: "OP-2026-005", name: "Nusantara 超级粉煤灰试点", customerId: "C-2026-014", customerName: "Nusantara Readymix", product: "超级粉煤灰", spec: "SNI 认证要求待确认", volume: "500 吨/月", amount: 180, currency: "USD 万元", owner: "王强", stage: "需求确认", expectedDate: "2027-02-28", quotes: [], sampleProgress: "—", note: "" },
  { id: "OP-2026-004", name: "Bangkok Precast 掺合料试单", customerId: "C-2026-004", customerName: "Bangkok Precast", product: "超级掺合料", spec: "待样品测试确认", volume: "300 吨（试单）", amount: 60, currency: "THB 万元", owner: "李婷", stage: "样品测试", expectedDate: "2026-12-31", quotes: [], sampleProgress: "样品寄送中", note: "" },
];

/* ===== 总览页：待办与动态 ===== */

export interface CustTodo {
  id: string;
  title: string;
  sub: string;
  status: string;
  tone: "warning" | "danger" | "neutral";
  time: string;
  /** 点击跳转路径 */
  path: string;
}

export const CUST_TODOS: CustTodo[] = [
  { id: "td1", title: "Euro-Concrete 视频会议（样品方案确认）", sub: "今日待联系 · Sarah Lim", status: "今天", tone: "warning", time: "今天", path: "/customers/follow" },
  { id: "td2", title: "VinaMix Concrete 首次电话联系", sub: "今日待联系 · Nguyen Van An", status: "今天", tone: "warning", time: "今天", path: "/customers/follow" },
  { id: "td3", title: "Nusantara SNI 认证文件逾期未发送", sub: "逾期未跟进 · 原计划 10-13", status: "逾期", tone: "danger", time: "逾期 3 天", path: "/customers/follow" },
  { id: "td4", title: "Merdeka Beton 邮件跟进逾期", sub: "逾期未跟进 · 原计划 10-15", status: "逾期", tone: "danger", time: "逾期 1 天", path: "/customers/follow" },
  { id: "td5", title: "Filcrete Corp. 资料待完善（缺联系人邮箱）", sub: "客户资料 · 线索转化待补全", status: "待完善", tone: "neutral", time: "本周", path: "/customers/database" },
];

export const CUST_ACTIVITIES: CustTodo[] = [
  { id: "ac1", title: "新增客户：Filcrete Corp.（线索转化）", sub: "李婷 · 来自 LD-PH-00093", status: "新增客户", tone: "neutral", time: "10-10", path: "/customers/database" },
  { id: "ac2", title: "MegaMix 低热矿粉商机标记成交", sub: "张明 · OP-2026-006", status: "商机成交", tone: "neutral", time: "09-30", path: "/customers/opps" },
  { id: "ac3", title: "Alliance Concrete 新增跟进记录", sub: "张明 · 现场拜访", status: "跟进记录", tone: "neutral", time: "10-14", path: "/customers/follow" },
  { id: "ac4", title: "Euro-Concrete 样品第三批测试达标", sub: "张明 · OP-2026-010", status: "商机更新", tone: "neutral", time: "10-13", path: "/customers/opps" },
  { id: "ac5", title: "GreenBuild Materials 资料更新", sub: "李婷 · 更新联系方式", status: "资料更新", tone: "neutral", time: "10-12", path: "/customers/database" },
];

/** 客户状态分布（跟进状态漏斗） */
export const STATUS_DIST: { label: CustStatus; count: number }[] = [
  { label: "待联系", count: 4 },
  { label: "跟进中", count: 7 },
  { label: "样品测试", count: 2 },
  { label: "合作中", count: 2 },
  { label: "已暂停", count: 1 },
];

/** 月度新增客户（演示） */
export const MONTHLY_NEW: { month: string; count: number }[] = [
  { month: "5月", count: 2 },
  { month: "6月", count: 3 },
  { month: "7月", count: 3 },
  { month: "8月", count: 3 },
  { month: "9月", count: 3 },
  { month: "10月", count: 2 },
];

export const COUNTRIES = ["全部", "新加坡", "马来西亚", "泰国", "越南", "印度尼西亚", "菲律宾"];
export const CATEGORIES = ["全部", "混凝土搅拌站", "预制构件厂", "管桩厂", "工程承包商", "建材贸易商", "科研机构"];
export const OWNERS = ["全部", "张明", "李婷", "王强"];
export const CUST_STATUS_OPTIONS = ["全部", "待联系", "跟进中", "样品测试", "合作中", "已暂停"];
