/**
 * ⚠️ 本文件全部为【演示数据】，仅用于 UI 预览，不代表真实采集结果。
 * 接入真实业务后，由 API 层替换本文件的导出。
 */

/* ===== 类型定义 ===== */
export type TaskStatus = "running" | "completed" | "pending" | "paused" | "failed";
export type VerifyStatus = "verified" | "multi" | "pending" | "failed";
export type ReviewStatus = "pending" | "confirmed" | "flagged";
export type SyncStatus = "synced" | "waiting" | "failed";
export type SourceStatus = "ok" | "unconfigured" | "unavailable" | "error";
export type LogResult = "success" | "partial" | "failed";

export interface CountryStat {
  country: string;
  total: number;
  today: number;
  status: TaskStatus;
  lastRun: string;
}

export interface CollectTask {
  id: string;
  name: string;
  country: string;
  sources: string[];
  frequency: string;
  lastRun: string;
  nextRun: string;
  results: number;
  status: TaskStatus;
  progress?: number;
  error?: string;
}

export interface Lead {
  id: string;
  name: string;
  country: string;
  region: string;
  category: string;
  address: string;
  phone: string;
  website: string;
  source: string;
  verifyStatus: VerifyStatus;
  reviewStatus: ReviewStatus;
  syncStatus: SyncStatus;
}

export interface DataSource {
  id: string;
  name: string;
  category: string;
  countries: string[];
  status: SourceStatus;
  lastRun: string;
  lastError?: string;
  quotaUsed?: number; // 0-100
  quotaNote?: string;
}

export interface RunLog {
  id: string;
  time: string;
  batchId: string;
  task: string;
  country: string;
  source: string;
  collected: number;
  deduped: number;
  valid: number;
  result: LogResult;
  error?: string;
}

/* ===== 状态文案与标签映射 ===== */
export const TASK_STATUS_TEXT: Record<TaskStatus, string> = {
  running: "运行中",
  completed: "已完成",
  pending: "待执行",
  paused: "已暂停",
  failed: "执行失败",
};
export const VERIFY_TEXT: Record<VerifyStatus, string> = {
  verified: "已验证",
  multi: "多源匹配",
  pending: "待验证",
  failed: "验证失败",
};
export const REVIEW_TEXT: Record<ReviewStatus, string> = {
  pending: "待复核",
  confirmed: "已确认",
  flagged: "已标记异常",
};
export const SYNC_TEXT: Record<SyncStatus, string> = {
  synced: "已同步",
  waiting: "待同步",
  failed: "同步失败",
};
export const SOURCE_STATUS_TEXT: Record<SourceStatus, string> = {
  ok: "正常",
  unconfigured: "未配置",
  unavailable: "不可用",
  error: "异常",
};
export const LOG_RESULT_TEXT: Record<LogResult, string> = {
  success: "成功",
  partial: "部分成功",
  failed: "失败",
};

/* ===== 采集总览 ===== */
export const MOCK_COUNTRY_STATS: CountryStat[] = [
  { country: "新加坡", total: 1286, today: 42, status: "running", lastRun: "10 分钟前" },
  { country: "马来西亚", total: 948, today: 31, status: "running", lastRun: "26 分钟前" },
  { country: "印度尼西亚", total: 673, today: 18, status: "pending", lastRun: "2 小时前" },
  { country: "泰国", total: 421, today: 0, status: "paused", lastRun: "昨天 23:00" },
  { country: "越南", total: 356, today: 12, status: "completed", lastRun: "1 小时前" },
  { country: "阿联酋", total: 204, today: 9, status: "completed", lastRun: "3 小时前" },
  { country: "澳大利亚", total: 167, today: 0, status: "failed", lastRun: "昨天 21:40" },
  { country: "德国", total: 89, today: 4, status: "completed", lastRun: "5 小时前" },
];

/* ===== 采集任务 ===== */
export const MOCK_TASKS: CollectTask[] = [
  { id: "TASK-260915-001", name: "新加坡混凝土搅拌站采集", country: "新加坡", sources: ["Google Places", "ACRA"], frequency: "每日 02:00", lastRun: "2026-10-15 02:00", nextRun: "2026-10-16 02:00", results: 486, status: "running", progress: 62 },
  { id: "TASK-260915-002", name: "新加坡预制构件厂采集", country: "新加坡", sources: ["ACRA"], frequency: "每日 03:00", lastRun: "2026-10-15 03:00", nextRun: "2026-10-16 03:00", results: 214, status: "completed" },
  { id: "TASK-260914-003", name: "马来西亚建材企业采集", country: "马来西亚", sources: ["Google Places", "Overture Maps"], frequency: "每日 02:30", lastRun: "2026-10-15 02:30", nextRun: "2026-10-16 02:30", results: 948, status: "running", progress: 35 },
  { id: "TASK-260913-004", name: "印尼水泥制品厂采集", country: "印度尼西亚", sources: ["Google Places"], frequency: "每周一 04:00", lastRun: "2026-10-12 04:00", nextRun: "2026-10-19 04:00", results: 673, status: "pending" },
  { id: "TASK-260910-005", name: "泰国建筑施工企业采集", country: "泰国", sources: ["Google Places", "Overture Maps"], frequency: "每日 23:00", lastRun: "2026-10-14 23:00", nextRun: "—", results: 421, status: "paused" },
  { id: "TASK-260908-006", name: "越南建材经销商采集", country: "越南", sources: ["Google Places"], frequency: "每日 01:30", lastRun: "2026-10-15 01:30", nextRun: "2026-10-16 01:30", results: 356, status: "completed" },
  { id: "TASK-260905-007", name: "阿联酋混凝土企业采集", country: "阿联酋", sources: ["Google Places", "Overture Maps"], frequency: "每周三 05:00", lastRun: "2026-10-14 05:00", nextRun: "2026-10-21 05:00", results: 204, status: "completed" },
  { id: "TASK-260902-008", name: "澳大利亚预拌企业采集", country: "澳大利亚", sources: ["Google Places"], frequency: "每日 21:40", lastRun: "2026-10-14 21:40", nextRun: "2026-10-15 21:40", results: 167, status: "failed", error: "Google Places 配额耗尽（HTTP 429）" },
  { id: "TASK-260901-009", name: "德国建材集团采集", country: "德国", sources: ["Overture Maps"], frequency: "每周五 06:00", lastRun: "2026-10-10 06:00", nextRun: "2026-10-17 06:00", results: 89, status: "completed" },
  { id: "TASK-260828-010", name: "菲律宾搅拌站采集", country: "菲律宾", sources: ["Google Places"], frequency: "每日 22:30", lastRun: "2026-10-14 22:30", nextRun: "2026-10-15 22:30", results: 132, status: "paused" },
];

/* ===== 线索数据库 ===== */
const LEAD_SEED: Array<[string, string, string, string, string, string, string, string, VerifyStatus, ReviewStatus, SyncStatus]> = [
  ["Alliance Concrete Singapore Pte Ltd", "新加坡", "新加坡", "混凝土搅拌站", "21 Sungei Kadut Street 1, Singapore 729345", "+65 6365 1188", "https://www.allianceconcrete.com.sg", "Google Places + ACRA", "multi", "confirmed", "synced"],
  ["Pan-United Corporation Ltd", "新加坡", "新加坡", "混凝土搅拌站", "7 Temasek Boulevard, Suntec Tower One", "+65 6589 0888", "https://www.panunited.com.sg", "ACRA", "verified", "confirmed", "synced"],
  ["YTL Cement Singapore", "新加坡", "裕廊", "水泥制品", "10 Jurong Port Road, Singapore 619110", "+65 6265 6233", "https://www.ytlcement.com.sg", "Google Places", "pending", "pending", "waiting"],
  ["Buildcon Precast Pte Ltd", "新加坡", "大士", "预制构件厂", "48 Tuas View Circuit, Singapore 637728", "+65 6861 2211", "https://www.buildconprecast.sg", "ACRA", "verified", "pending", "waiting"],
  ["Samwoh Corporation Pte Ltd", "新加坡", "克兰芝", "建筑施工", "25 Kranji Way, Singapore 739446", "+65 6266 3288", "https://www.samwoh.com.sg", "Google Places + ACRA", "multi", "confirmed", "synced"],
  ["Sunway Construction Sdn Bhd", "马来西亚", "吉隆坡", "建筑施工", "Level 8, Menara Sunway, Jalan Lagoon Timur", "+60 3 5639 8888", "https://www.sunwayconstruction.com.my", "Google Places", "verified", "pending", "waiting"],
  ["YTL Cement Berhad", "马来西亚", "吉隆坡", "水泥制品", "Level 31, Menara YTL, 205 Jalan Bukit Bintang", "+60 3 2038 0888", "https://www.ytlcement.com", "Overture Maps", "pending", "pending", "waiting"],
  ["Hume Concrete Sdn Bhd", "马来西亚", "雪兰莪", "预制构件厂", "Lot 6, Jalan Tandang, 46050 Petaling Jaya", "+60 3 7785 3388", "https://www.humeconcrete.com.my", "Google Places", "verified", "confirmed", "synced"],
  ["PT Semen Indonesia Tbk", "印度尼西亚", "南雅加达", "水泥制品", "Jl. Veteran, Gresik, East Java 61122", "+62 31 398 1732", "https://www.semenindonesia.com", "Google Places", "verified", "pending", "waiting"],
  ["PT Adhimix Precast Indonesia", "印度尼西亚", "雅加达", "预制构件厂", "Jl. Raya Bekasi Km 21, Cakung, Jakarta Timur", "+62 21 460 8888", "https://www.adhimix.co.id", "Google Places", "pending", "pending", "waiting"],
  ["PT Merah Putih Beton", "印度尼西亚", "雅加达", "混凝土搅拌站", "Jl. Raya Cakung Cilincing, Jakarta Utara", "+62 21 4483 0888", "https://www.merahputihbeton.com", "Google Places", "failed", "flagged", "failed"],
  ["Siam Cement Group (SCG)", "泰国", "曼谷", "水泥制品", "1 Siam Cement Road, Bangsue, Bangkok 10800", "+66 2 586 3333", "https://www.scg.com", "Overture Maps", "verified", "confirmed", "synced"],
  ["CPAC Concrete Co Ltd", "泰国", "曼谷", "混凝土搅拌站", "27th Floor, Rajanakarn Building, Sathorn Road", "+66 2 738 6000", "https://www.cpac.co.th", "Google Places", "pending", "pending", "waiting"],
  ["Vinamix Concrete JSC", "越南", "胡志明市", "混凝土搅拌站", "789 Nguyen Van Linh, District 7, HCMC", "+84 28 3775 6688", "https://www.vinamix.com.vn", "Google Places", "verified", "pending", "waiting"],
  ["Binh Duong Construction Materials JSC", "越南", "平阳省", "建材贸易", "1 Hung Vuong Street, Thu Dau Mot City", "+84 274 3822 456", "—", "Google Places", "pending", "pending", "waiting"],
  ["Unibeton Ready Mix LLC", "阿联酋", "阿布扎比", "混凝土搅拌站", "ICAD III, Musaffah Industrial Area, Abu Dhabi", "+971 2 550 3777", "https://www.unibetonrm.com", "Google Places + Overture", "multi", "confirmed", "synced"],
  ["Emirates Beton Ready Mix", "阿联酋", "迪拜", "混凝土搅拌站", "Al Quoz Industrial Area 3, Dubai", "+971 4 338 4040", "https://www.emiratesbeton.com", "Google Places", "verified", "pending", "waiting"],
  ["Boral Limited", "澳大利亚", "悉尼", "建材集团", "Level 3, 40 Mount Street, North Sydney NSW 2060", "+61 2 9220 6300", "https://www.boral.com.au", "Google Places", "verified", "pending", "waiting"],
  ["Heidelberg Materials AG", "德国", "海德堡", "建材集团", "Berliner Strasse 6, 69120 Heidelberg", "+49 6221 4810", "https://www.heidelbergmaterials.com", "Overture Maps", "verified", "confirmed", "synced"],
  ["Concrete Corp of Cagayan", "菲律宾", "卡加延德奥罗", "混凝土搅拌站", "Zone 3, Barangay Cugman, Cagayan de Oro", "+63 88 855 1234", "—", "Google Places", "pending", "pending", "waiting"],
  ["Holcim Philippines Inc", "菲律宾", "马尼拉", "水泥制品", "7th Floor, Two World Square, McKinley Hill, Taguig", "+63 2 8898 8888", "https://www.holcim.ph", "Google Places", "verified", "pending", "waiting"],
  ["Island Concrete (Private) Ltd", "新加坡", "裕廊", "混凝土搅拌站", "43/45 Shipyard Road, Singapore 628136", "+65 6268 2291", "https://www.islandconcrete.com.sg", "Google Places + ACRA", "multi", "pending", "waiting"],
  ["M Concrete Resources Sdn Bhd", "马来西亚", "柔佛", "混凝土搅拌站", "Lot 2265, Jalan Sungai Tiram, Ulu Tiram, Johor", "+60 7 861 3002", "—", "Overture Maps", "failed", "flagged", "waiting"],
  ["Euro-Concrete Pte Ltd", "新加坡", "樟宜", "混凝土搅拌站", "11A Tanjong Penjuru Crescent, Singapore 608974", "+65 6862 3388", "—", "Google Places", "pending", "pending", "waiting"],
];

export const MOCK_LEADS: Lead[] = LEAD_SEED.map((r, i) => ({
  id: `LEAD-${String(10001 + i)}`,
  name: r[0],
  country: r[1],
  region: r[2],
  category: r[3],
  address: r[4],
  phone: r[5],
  website: r[6],
  source: r[7],
  verifyStatus: r[8],
  reviewStatus: r[9],
  syncStatus: r[10],
}));

export const LEAD_COUNTRIES = Array.from(new Set(MOCK_LEADS.map((l) => l.country)));
export const LEAD_CATEGORIES = Array.from(new Set(MOCK_LEADS.map((l) => l.category)));
export const LEAD_SOURCES = Array.from(new Set(MOCK_LEADS.map((l) => l.source)));

/* ===== 数据源 ===== */
export const MOCK_SOURCES: DataSource[] = [
  { id: "SRC-001", name: "Google Places", category: "地图 POI", countries: ["新加坡", "马来西亚", "印度尼西亚", "泰国", "越南", "阿联酋", "澳大利亚", "菲律宾"], status: "ok", lastRun: "2026-10-15 02:35", quotaUsed: 82, quotaNote: "本月配额已用 82%，预计 5 天后触顶" },
  { id: "SRC-002", name: "Overture Maps", category: "开放地图数据", countries: ["全球"], status: "ok", lastRun: "2026-10-15 01:10", quotaUsed: 0 },
  { id: "SRC-003", name: "高德地图 Amap", category: "地图 POI", countries: ["中国"], status: "ok", lastRun: "2026-10-14 23:55", quotaUsed: 34 },
  { id: "SRC-004", name: "新加坡 ACRA", category: "企业登记", countries: ["新加坡"], status: "ok", lastRun: "2026-10-15 03:05" },
  { id: "SRC-005", name: "马来西亚 SSM 企业名录", category: "企业登记", countries: ["马来西亚"], status: "error", lastRun: "2026-10-14 02:40", lastError: "接口返回 403：API Key 已过期，需联系供应商续期" },
  { id: "SRC-006", name: "印尼 AHU 企业登记", category: "企业登记", countries: ["印度尼西亚"], status: "unconfigured", lastRun: "—" },
  { id: "SRC-007", name: "泰国 DBD 企业名录", category: "企业登记", countries: ["泰国"], status: "unavailable", lastRun: "2026-10-10 05:12", lastError: "目标站点维护中，官方公告预计 10-20 恢复" },
];

/* ===== 运行日志 ===== */
export const MOCK_LOGS: RunLog[] = [
  { id: "LOG-001", time: "2026-10-15 02:00:12", batchId: "B20261015-SG-01", task: "新加坡混凝土搅拌站采集", country: "新加坡", source: "Google Places", collected: 128, deduped: 86, valid: 42, result: "success" },
  { id: "LOG-002", time: "2026-10-15 02:41:03", batchId: "B20261015-MY-01", task: "马来西亚建材企业采集", country: "马来西亚", source: "Google Places", collected: 54, deduped: 23, valid: 31, result: "success" },
  { id: "LOG-003", time: "2026-10-15 03:00:00", batchId: "B20261015-SG-02", task: "新加坡预制构件厂采集", country: "新加坡", source: "ACRA", collected: 61, deduped: 44, valid: 17, result: "success" },
  { id: "LOG-004", time: "2026-10-14 21:40:33", batchId: "B20261014-AU-01", task: "澳大利亚预拌企业采集", country: "澳大利亚", source: "Google Places", collected: 0, deduped: 0, valid: 0, result: "failed", error: "配额耗尽（HTTP 429）" },
  { id: "LOG-005", time: "2026-10-14 23:00:08", batchId: "B20261014-TH-01", task: "泰国建筑施工企业采集", country: "泰国", source: "Overture Maps", collected: 37, deduped: 37, valid: 0, result: "partial", error: "全部命中既有记录，无新增" },
  { id: "LOG-006", time: "2026-10-14 02:30:15", batchId: "B20261014-MY-02", task: "马来西亚建材企业采集", country: "马来西亚", source: "SSM 企业名录", collected: 0, deduped: 0, valid: 0, result: "failed", error: "API Key 过期（HTTP 403）" },
  { id: "LOG-007", time: "2026-10-14 02:00:10", batchId: "B20261014-SG-01", task: "新加坡混凝土搅拌站采集", country: "新加坡", source: "Google Places", collected: 132, deduped: 95, valid: 37, result: "success" },
  { id: "LOG-008", time: "2026-10-14 01:30:44", batchId: "B20261014-VN-01", task: "越南建材经销商采集", country: "越南", source: "Google Places", collected: 45, deduped: 33, valid: 12, result: "success" },
  { id: "LOG-009", time: "2026-10-13 22:30:02", batchId: "B20261013-PH-01", task: "菲律宾搅拌站采集", country: "菲律宾", source: "Google Places", collected: 28, deduped: 19, valid: 9, result: "success" },
  { id: "LOG-010", time: "2026-10-13 05:00:27", batchId: "B20261013-AE-01", task: "阿联酋混凝土企业采集", country: "阿联酋", source: "Overture Maps", collected: 22, deduped: 13, valid: 9, result: "partial", error: "3 条记录缺少联系电话" },
  { id: "LOG-011", time: "2026-10-12 04:00:19", batchId: "B20261012-ID-01", task: "印尼水泥制品厂采集", country: "印度尼西亚", source: "Google Places", collected: 96, deduped: 78, valid: 18, result: "success" },
  { id: "LOG-012", time: "2026-10-10 06:00:31", batchId: "B20261010-DE-01", task: "德国建材集团采集", country: "德国", source: "Overture Maps", collected: 15, deduped: 11, valid: 4, result: "success" },
];

/* ===== 采集配置 ===== */
export interface ConfigRow {
  id: string;
  name: string;
  scope: string;
  detail: string;
  enabled: boolean;
  updatedAt: string;
}

export const MOCK_CONFIG: Record<string, ConfigRow[]> = {
  country: [
    { id: "CFG-C-001", name: "新加坡", scope: "国家", detail: "全行业 · 8 个关键词 · 双源交叉验证", enabled: true, updatedAt: "2026-10-12" },
    { id: "CFG-C-002", name: "马来西亚", scope: "国家", detail: "建材/施工 · 6 个关键词", enabled: true, updatedAt: "2026-10-10" },
    { id: "CFG-C-003", name: "印度尼西亚", scope: "国家", detail: "水泥/预制 · 4 个关键词", enabled: true, updatedAt: "2026-10-08" },
    { id: "CFG-C-004", name: "澳大利亚", scope: "国家", detail: "预拌混凝土 · 3 个关键词", enabled: false, updatedAt: "2026-09-28" },
  ],
  region: [
    { id: "CFG-R-001", name: "新加坡 / 裕廊", scope: "国家 › 地区", detail: "半径 15km · 工业优先", enabled: true, updatedAt: "2026-10-12" },
    { id: "CFG-R-002", name: "新加坡 / 大士", scope: "国家 › 地区", detail: "半径 10km", enabled: true, updatedAt: "2026-10-12" },
    { id: "CFG-R-003", name: "马来西亚 / 吉隆坡", scope: "国家 › 城市", detail: "半径 25km", enabled: true, updatedAt: "2026-10-10" },
    { id: "CFG-R-004", name: "马来西亚 / 柔佛", scope: "国家 › 州", detail: "半径 20km", enabled: true, updatedAt: "2026-10-10" },
    { id: "CFG-R-005", name: "印尼 / 雅加达", scope: "国家 › 城市", detail: "半径 30km", enabled: false, updatedAt: "2026-09-30" },
  ],
  keyword: [
    { id: "CFG-K-001", name: "ready-mix concrete", scope: "英文", detail: "混凝土搅拌站", enabled: true, updatedAt: "2026-10-12" },
    { id: "CFG-K-002", name: "precast concrete", scope: "英文", detail: "预制构件厂", enabled: true, updatedAt: "2026-10-12" },
    { id: "CFG-K-003", name: "kilang konkrit", scope: "马来语", detail: "混凝土工厂", enabled: true, updatedAt: "2026-10-10" },
    { id: "CFG-K-004", name: "batching plant", scope: "英文", detail: "搅拌站", enabled: true, updatedAt: "2026-10-08" },
    { id: "CFG-K-005", name: "โรงงานคอนกรีต", scope: "泰语", detail: "混凝土工厂", enabled: false, updatedAt: "2026-09-25" },
  ],
  rule: [
    { id: "CFG-S-001", name: "企业名称必须含行业词", scope: "过滤规则", detail: "名称匹配关键词表任一词条", enabled: true, updatedAt: "2026-10-11" },
    { id: "CFG-S-002", name: "必须有电话或网站", scope: "过滤规则", detail: "两项均为空的记录直接丢弃", enabled: true, updatedAt: "2026-10-11" },
    { id: "CFG-S-003", name: "排除总部已收录的分支", scope: "过滤规则", detail: "同集团分支机构仅保留 1 条", enabled: false, updatedAt: "2026-10-05" },
  ],
  dedup: [
    { id: "CFG-D-001", name: "名称相似度 ≥ 0.9", scope: "模糊匹配", detail: "同城市内按编辑距离判定", enabled: true, updatedAt: "2026-10-11" },
    { id: "CFG-D-002", name: "电话号码完全一致", scope: "精确匹配", detail: "归一化后比对", enabled: true, updatedAt: "2026-10-11" },
    { id: "CFG-D-003", name: "地址距离 < 100m 且同名", scope: "地理匹配", detail: "坐标聚类判定", enabled: true, updatedAt: "2026-10-09" },
  ],
  schedule: [
    { id: "CFG-P-001", name: "东南亚主力批次", scope: "运行计划", detail: "每日 02:00 · 新/马/印尼", enabled: true, updatedAt: "2026-10-12" },
    { id: "CFG-P-002", name: "大洋洲批次", scope: "运行计划", detail: "每日 21:40 · 澳大利亚", enabled: true, updatedAt: "2026-10-08" },
    { id: "CFG-P-003", name: "欧洲批次", scope: "运行计划", detail: "每周五 06:00 · 德国", enabled: true, updatedAt: "2026-10-08" },
  ],
};

/** 国家-地区级联（演示数据） */
export const MOCK_COUNTRY_REGIONS: Record<string, string[]> = {
  新加坡: ["新加坡全域", "裕廊", "大士", "克兰芝", "樟宜"],
  马来西亚: ["吉隆坡", "雪兰莪", "柔佛", "槟城", "沙巴"],
  印度尼西亚: ["雅加达", "泗水", "万隆", "棉兰"],
  泰国: ["曼谷", "春武里", "清迈"],
  越南: ["胡志明市", "河内", "平阳省"],
  阿联酋: ["迪拜", "阿布扎比", "沙迦"],
  澳大利亚: ["悉尼", "墨尔本", "布里斯班"],
  德国: ["海德堡", "慕尼黑", "柏林"],
  菲律宾: ["马尼拉", "宿务", "卡加延德奥罗"],
};
