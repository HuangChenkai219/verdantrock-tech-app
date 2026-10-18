import { isLocalNavigation } from "./demo-policy";

/** WebView has no direct network/file authority; D1.3 reads use the restricted Rust bridge. */
export function installIsolation(): void {
  const explain = () => window.dispatchEvent(new Event("d1:external-blocked"));
  window.open = () => { explain(); return null; };
  document.addEventListener("click", (event) => {
    const anchor = (event.target as Element)?.closest?.("a[href]") as HTMLAnchorElement | null;
    if (anchor && !isLocalNavigation(anchor.href, location.origin)) {
      event.preventDefault(); event.stopPropagation(); explain();
    }
  }, true);
}
