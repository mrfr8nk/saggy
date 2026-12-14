import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api, setUnauthorizedHandler, tokens } from "./api";
import { navigate } from "./router";
import type { Config, Notice, User } from "./types";

interface Ctx {
  cfg: Config; user: User | null; notices: Notice[]; ready: boolean; theme: "light" | "dark";
  signIn: (token: string, user: User) => void; signOut: () => void; refresh: () => Promise<void>; setUser: (u: User) => void; toggleTheme: () => void;
  toast: (m: string, kind?: "ok" | "err") => void; toasts: { id: number; m: string; kind: string }[];
}
const EMPTY: Config = { name: "Fundo AI", tagline: "Learn • Create • Build • Excel", creator: "Darrell Mucheri", partner: "Crejinai Makanyisa", site: "fundoai.cv", channel: "", levels: [], paynow: false, manual: { ecocash: "", name: "" }, plans: [] };
const C = createContext<Ctx>(null as unknown as Ctx);
export const useApp = () => useContext(C);

export function AppProvider({ children }: { children: ReactNode }) {
  const [cfg, setCfg] = useState<Config>(EMPTY);
  const [user, setUser] = useState<User | null>(null);
  const [notices, setNotices] = useState<Notice[]>([]);
  const [ready, setReady] = useState(false);
  const [toasts, setToasts] = useState<{ id: number; m: string; kind: string }[]>([]);
  const [theme, setTheme] = useState<"light" | "dark">(() => { try { return (localStorage.getItem("fundo_theme") as "light" | "dark") || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"); } catch { return "light"; } });

  useEffect(() => { document.documentElement.dataset.theme = theme; try { localStorage.setItem("fundo_theme", theme); } catch { /* */ } }, [theme]);
  const signOut = useCallback(() => { tokens.setUser(null); setUser(null); navigate("/login"); }, []);
  const refresh = useCallback(async () => {
    if (!tokens.user) return;
    const d = await api<{ user: User; notices: Notice[] }>("/api/me"); setUser(d.user); setNotices(d.notices || []);
  }, []);
  const toast = useCallback((m: string, kind = "ok") => { const id = Date.now() + Math.random(); setToasts(t => [...t, { id, m, kind }]); setTimeout(() => setToasts(t => t.filter(x => x.id !== id)), 4200); }, []);

  useEffect(() => {
    setUnauthorizedHandler(admin => { if (admin) { tokens.setAdmin(null); navigate("/admin"); } else { tokens.setUser(null); setUser(null); navigate("/login"); toast("Please log in again.", "err"); } });
    (async () => {
      try { setCfg(await api<Config>("/api/config")); } catch { /* offline: keep defaults */ }
      try { await refresh(); } catch { /* not logged in */ }
      setReady(true);
    })();
  }, [refresh, toast]);

  const value = useMemo<Ctx>(() => ({
    cfg, user, notices, ready, theme, toasts, toast, refresh, setUser,
    signIn: (t, u) => { tokens.setUser(t); setUser(u); navigate("/app"); },
    signOut, toggleTheme: () => setTheme(t => (t === "dark" ? "light" : "dark")),
  }), [cfg, user, notices, ready, theme, toasts, toast, refresh, signOut]);
  return <C.Provider value={value}>{children}</C.Provider>;
}
