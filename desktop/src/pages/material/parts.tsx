import type { ReactNode } from "react";
import { FILE_META, type FileType } from "../../mock/material";
import { DocIcon } from "../../components/ui/icons";

/** 统一风格的文件类型徽标：颜色由 FILE_META 驱动，新增类型不需要改组件 */
export function FileTypeBadge({
  type,
  size = 30,
  rounded = true,
}: {
  type: FileType;
  size?: number;
  rounded?: boolean;
}) {
  const meta = FILE_META[type];
  return (
    <span
      className={`ftype${size === 24 ? " ftype--sm" : ""}`}
      style={{ background: meta.color, width: size, height: size, borderRadius: rounded ? 4 : 6 }}
      title={meta.label}
    >
      {meta.label}
    </span>
  );
}

/** 面包屑：支持点击跳转的层级导航 */
export function Crumbs({ items }: { items: { label: string; onClick?: () => void }[] }) {
  return (
    <nav className="crumbs" aria-label="面包屑导航">
      {items.map((it, i) => (
        <span key={it.label + i} style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
          {i > 0 && <span className="crumbs__sep">/</span>}
          {it.onClick ? (
            <button className="crumbs__item" onClick={it.onClick}>
              {it.label}
            </button>
          ) : (
            <span className="crumbs__item crumbs__item--static">{it.label}</span>
          )}
        </span>
      ))}
    </nav>
  );
}

/** 轻量分区标题 */
export function SectionTitle({ children, extra }: { children: ReactNode; extra?: ReactNode }) {
  return (
    <div className="mat-section__title">
      <span>{children}</span>
      {extra}
    </div>
  );
}

/** 小空态 */
export function EmptyMini({ text, desc }: { text: string; desc?: string }) {
  return (
    <div className="empty" style={{ padding: "28px 12px" }}>
      <div className="empty__title">{text}</div>
      {desc && <div className="empty__desc">{desc}</div>}
    </div>
  );
}

/** 未接入提示条 */
export function NotWired({ text }: { text: string }) {
  return <div className="mat-note">{text}（演示界面，未接入后端）</div>;
}

/** 文档占位图标 */
export function DocStub({ size = 22 }: { size?: number }) {
  return <DocIcon size={size} />;
}
