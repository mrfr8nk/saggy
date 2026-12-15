import { useSyncExternalStore } from "react";

// History-API router: real URLs (/features, /plans …) so search engines can index each page.
const listeners = new Set<() => void>();
const subscribe = (cb: () => void) => { listeners.add(cb); window.addEventListener("popstate", cb); return () => { listeners.delete(cb); window.removeEventListener("popstate", cb); }; };
const snapshot = () => (location.pathname.replace(/\/+$/, "") || "/");
export const usePath = (): string => useSyncExternalStore(subscribe, snapshot, () => "/");
export const navigate = (to: string, replace = false) => {
  if (to === location.pathname + location.search) return;
  history[replace ? "replaceState" : "pushState"](null, "", to); listeners.forEach(f => f()); window.scrollTo(0, 0);
};
export const queryParam = (k: string) => new URLSearchParams(location.search).get(k) || "";

/** old #/route links (and WhatsApp-era shares) keep working */
export function bootRouter() {
  if (location.hash.startsWith("#/")) { const to = location.hash.slice(1); history.replaceState(null, "", to); }
  document.addEventListener("click", e => {
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    const a = (e.target as HTMLElement | null)?.closest?.("a") as HTMLAnchorElement | null;
    if (!a || a.target || a.hasAttribute("download")) return;
    const h = a.getAttribute("href") || "";
    if (!h.startsWith("/") || h.startsWith("//") || /^\/(api|img|dist)\//.test(h)) return;
    e.preventDefault(); navigate(h);
  });
}
