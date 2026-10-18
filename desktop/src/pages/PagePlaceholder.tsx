import type { ReactNode } from "react";

interface PagePlaceholderProps {
  title: string;
  description: string;
  children?: ReactNode;
}

/** 通用占位页：模块标题 + 简要说明，后续替换为真实业务组件 */
export function PagePlaceholder({ title, description, children }: PagePlaceholderProps) {
  return (
    <div className="page-placeholder">
      <h1 className="page-placeholder__title">{title}</h1>
      <p className="page-placeholder__desc">{description}</p>
      {children}
    </div>
  );
}
