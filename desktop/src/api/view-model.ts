import type { LeadDto, ApiPage } from "./contracts.ts";
export function leadView(row: LeadDto) {
  const field = (key:string) => row.blocked_fields.includes(key) ? "受限" : row.allowed_fields.includes(key) ? row.fields[key] || "—" : "—";
  return { id:row.id, name:field("company_name"), phone:field("phone"),address:field("address"),website:field("website"),
    country:row.country_code || "—",region:row.region || "—",category:row.industries.join("、") || "—",
    source:row.provider,review:row.review_status,production:row.confirmations.production || "unknown",sales:row.confirmations.sales || "unknown",raw:row };
}
export function pageSummary(page: Pick<ApiPage<unknown>,"items"|"total"|"partial"|"next_offset">): string {
  return `${page.total === null ? "总量未知" : `共 ${page.total} 条`} · 本页 ${page.items.length} 条${page.partial ? " · 部分结果" : page.next_offset !== null ? " · 还有更多" : ""}`;
}
