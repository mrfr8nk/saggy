import { useSyncExternalStore } from "react";

const subscribe = (cb: () => void) => { window.addEventListener("hashchange", cb); return () => window.removeEventListener("hashchange", cb); };
const snapshot = () => location.hash.replace(/^#/, "").split("?")[0] || "/";
export const usePath = (): string => useSyncExternalStore(subscribe, snapshot, () => "/");
export const navigate = (to: string) => { location.hash = "#" + to; window.scrollTo(0, 0); };
export const queryParam = (k: string) => new URLSearchParams(location.search).get(k) || new URLSearchParams(location.hash.split("?")[1] || "").get(k) || "";
