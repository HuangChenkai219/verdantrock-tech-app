/**
 * 员工个人外观偏好：localStorage 持久化 + 全局应用 + 变更订阅。
 * 原则：偏好跟随个人账号，不影响其他员工。
 */

export type ThemeMode = "light" | "dark" | "system";
export type Density = "compact" | "standard" | "comfortable";
export type FontSize = "small" | "standard" | "large";

export interface Prefs {
  theme: ThemeMode;
  density: Density;
  fontSize: FontSize;
  /** 界面缩放百分比，90–110 */
  zoom: number;
  transitions: boolean;
  reduceMotion: boolean;
  autoCollapseSidebar: boolean;
}

const KEY = "verdantrock:d1-demo:prefs";
const EVENT = "app:prefs-changed";

export const DEFAULT_PREFS: Prefs = {
  theme: "light",
  density: "standard",
  fontSize: "standard",
  zoom: 100,
  transitions: true,
  reduceMotion: false,
  autoCollapseSidebar: false,
};

export function loadPrefs(): Prefs {
  try {
    const raw = localStorage.getItem(KEY);
    if (!raw) return { ...DEFAULT_PREFS };
    return { ...DEFAULT_PREFS, ...(JSON.parse(raw) as Partial<Prefs>) };
  } catch {
    return { ...DEFAULT_PREFS };
  }
}

export function resolveDark(theme: ThemeMode): boolean {
  if (theme === "dark") return true;
  if (theme === "light") return false;
  return window.matchMedia("(prefers-color-scheme: dark)").matches;
}

/** 把偏好应用到 DOM（主题、密度、字号、缩放、动效） */
export function applyPrefs(p: Prefs): void {
  const el = document.documentElement;
  el.dataset.theme = resolveDark(p.theme) ? "dark" : "";
  el.dataset.density = p.density;
  el.dataset.fontsize = p.fontSize;
  el.dataset.motion = p.reduceMotion ? "reduce" : "";
  const root = document.getElementById("root");
  if (root) root.style.zoom = `${p.zoom}%`;
}

export function savePrefs(p: Prefs): void {
  localStorage.setItem(KEY, JSON.stringify(p));
  applyPrefs(p);
  window.dispatchEvent(new CustomEvent<Prefs>(EVENT, { detail: p }));
}

export function onPrefsChange(fn: (p: Prefs) => void): () => void {
  const handler = (e: Event) => fn((e as CustomEvent<Prefs>).detail);
  window.addEventListener(EVENT, handler);
  return () => window.removeEventListener(EVENT, handler);
}

/** 应用启动时调用一次：应用偏好并监听系统主题变化 */
export function initPrefs(): void {
  applyPrefs(loadPrefs());
  window
    .matchMedia("(prefers-color-scheme: dark)")
    .addEventListener("change", () => applyPrefs(loadPrefs()));
}

/* ===== 演示会话（未接入真实认证，勿存储任何密码） ===== */
const SESSION_KEY = "verdantrock:d1-demo:entered";

export function isAuthed(): boolean {
  return sessionStorage.getItem(SESSION_KEY) === "1";
}
export function signIn(): void {
  sessionStorage.setItem(SESSION_KEY, "1");
}
export function signOut(): void {
  sessionStorage.removeItem(SESSION_KEY);
  window.dispatchEvent(new Event("app:signed-out"));
}
export function onSignOut(fn: () => void): () => void {
  window.addEventListener("app:signed-out", fn);
  return () => window.removeEventListener("app:signed-out", fn);
}
