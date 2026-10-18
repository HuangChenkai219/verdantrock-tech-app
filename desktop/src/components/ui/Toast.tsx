import { useEffect, useState } from "react";
import { demoFeedback } from "../../desktop/demo-policy";

type ToastType = "success" | "error" | "warning" | "info";
interface ToastItem {
  id: number;
  type: ToastType;
  text: string;
}

let push: ((t: Omit<ToastItem, "id">) => void) | null = null;

/** 轻量全局提示：toast.success("已保存") */
export const toast = {
  success: (text: string) => push?.(demoFeedback("success", text)),
  error: (text: string) => push?.({ type: "error", text }),
  warning: (text: string) => push?.(demoFeedback("warning", text)),
  info: (text: string) => push?.(demoFeedback("info", text)),
};

export function ToastHost() {
  const [items, setItems] = useState<ToastItem[]>([]);

  useEffect(() => {
    push = (t) => {
      const id = Date.now() + Math.random();
      setItems((s) => [...s.slice(-3), { ...t, id }]);
      setTimeout(() => setItems((s) => s.filter((i) => i.id !== id)), 2600);
    };
    return () => {
      push = null;
    };
  }, []);

  return (
    <div className="toast-host" aria-live="polite">
      {items.map((i) => (
        <div key={i.id} className={`toast toast--${i.type}`}>
          {i.text}
        </div>
      ))}
    </div>
  );
}
