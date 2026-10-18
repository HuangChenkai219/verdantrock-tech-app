import type { ReactNode } from "react";

export type TagTone =
  | "success"
  | "running"
  | "warning"
  | "danger"
  | "neutral"
  | "primary";

interface TagProps {
  tone?: TagTone;
  children: ReactNode;
}

/** 状态标签：浅底色 + 语义色文字 */
export function Tag({ tone = "neutral", children }: TagProps) {
  return <span className={`tag tag--${tone}`}>{children}</span>;
}
