export type FeedbackType = "success" | "error" | "warning" | "info";

export function demoFeedback(type: FeedbackType, text: string): { type: FeedbackType; text: string } {
  if (type === "error") return { type, text };
  if (type === "success" || /已|成功|连接正常|下载中/.test(text)) {
    return { type: "info", text: "隔离演示：仅预览本地交互；业务未接入，未提交后台、未执行真实业务操作。" };
  }
  return { type, text: `隔离演示（未执行真实业务操作）：${text}` };
}

export function isLocalNavigation(url: string, origin: string): boolean {
  try {
    const target = new URL(url, origin);
    return target.origin === origin && ["http:", "https:", "tauri:"].includes(target.protocol);
  } catch {
    return false;
  }
}
