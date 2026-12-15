import type { Job } from "./types";

let userToken: string | null = null, adminToken: string | null = null;
try { userToken = localStorage.getItem("fundo_token"); adminToken = sessionStorage.getItem("fundo_admin"); } catch { /* storage blocked */ }
export const tokens = {
  get user() { return userToken; }, get admin() { return adminToken; },
  setUser(t: string | null) { userToken = t; try { t ? localStorage.setItem("fundo_token", t) : localStorage.removeItem("fundo_token"); } catch { /* */ } },
  setAdmin(t: string | null) { adminToken = t; try { t ? sessionStorage.setItem("fundo_admin", t) : sessionStorage.removeItem("fundo_admin"); } catch { /* */ } },
};

export class ApiError extends Error {
  constructor(message: string, public status: number, public data: Record<string, any> = {}) { super(message); }
  get limit() { return !!this.data.limit; }
}
type Opts = { method?: string; body?: unknown; form?: FormData; admin?: boolean; signal?: AbortSignal };
let onUnauthorized: (admin: boolean) => void = () => {};
export const setUnauthorizedHandler = (f: (admin: boolean) => void) => { onUnauthorized = f; };

export async function api<T = any>(path: string, o: Opts = {}): Promise<T> {
  const headers: Record<string, string> = {}, tok = o.admin ? adminToken : userToken;
  if (tok) headers.Authorization = `Bearer ${tok}`;
  let body: BodyInit | undefined;
  if (o.form) body = o.form; else if (o.body !== undefined) { headers["Content-Type"] = "application/json"; body = JSON.stringify(o.body); }
  let r: Response;
  try { r = await fetch(path, { method: o.method ?? (body ? "POST" : "GET"), headers, body, signal: o.signal }); }
  catch (e) { if ((e as Error).name === "AbortError") throw new ApiError("Stopped.", 0, { aborted: true }); throw new ApiError("No connection. Check your internet and try again.", 0); }
  let d: any = {}; try { d = await r.json(); } catch { /* not json */ }
  if (r.status === 401 && !path.includes("/auth/") && !path.includes("/admin/login")) onUnauthorized(!!o.admin);
  if (!r.ok) throw new ApiError(d.error || `Something went wrong (${r.status}).`, r.status, d);
  return d as T;
}

export async function blobOf(url: string, admin = false): Promise<Blob> {
  const r = await fetch(url, { headers: { Authorization: `Bearer ${admin ? adminToken : userToken}` } });
  if (!r.ok) { let d: any = {}; try { d = await r.json(); } catch { /* */ } throw new ApiError(d.error || "Download failed.", r.status, d); }
  return r.blob();
}
export async function saveFile(url: string, name: string, view = false, admin = false) {
  const u = URL.createObjectURL(await blobOf(url, admin));
  if (view) { window.open(u, "_blank"); return; }
  const a = document.createElement("a"); a.href = u; a.download = name; document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(u), 60000);
}

/** Starts a background job and polls until it finishes. */
export async function runJob(start: () => Promise<{ job: string }>, onProgress: (m: string) => void): Promise<Job> {
  const { job } = await start();
  for (let i = 0; i < 500; i++) {
    await new Promise(r => setTimeout(r, 2000));
    const j = await api<Job>(`/api/jobs/${job}`);
    onProgress(j.progress);
    if (j.status === "error") throw new ApiError(`${j.error} Nothing was counted against your limit.`, 500);
    if (j.status === "done") return j;
  }
  throw new ApiError("This is taking too long. Please try again.", 504);
}
