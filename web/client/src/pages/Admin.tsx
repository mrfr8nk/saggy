import { useCallback, useEffect, useState, type ReactNode } from "react";
import { api, ApiError, blobOf, tokens } from "../lib/api";
import { navigate, usePath } from "../lib/router";
import { useApp } from "../lib/store";
import { Icon } from "../ui/Icon";
import { Mascot } from "../ui/Brand";
import { Alert, Button, Card, Empty, Field, Select, Skeleton } from "../ui/kit";
import { PublicLayout } from "./Public";

const A = <T,>(p: string, body?: unknown, method?: string) => api<T>("/api/admin" + p, { admin: true, body, method });
const when = (t: number) => (t ? new Date(t * 1000).toLocaleDateString() : "—");
const TABS: [string, string][] = [["dash", "Overview"], ["payments", "Payments"], ["uploads", "Uploads"], ["users", "Students"], ["library", "Add to library"], ["requests", "Requests"], ["tools", "Gifts & notices"]];

export function AdminLogin() {
  const [u, setU] = useState("admin"); const [p, setP] = useState(""); const [err, setErr] = useState(""); const [busy, setBusy] = useState(false);
  useEffect(() => { if (tokens.admin) navigate("/admin/dash"); }, []);
  const go = async (e: { preventDefault: () => void }) => { e.preventDefault(); setBusy(true); setErr(""); try { const d = await api<{ token: string }>("/api/admin/login", { body: { username: u, password: p } }); tokens.setAdmin(d.token); navigate("/admin/dash"); } catch (x) { setErr((x as ApiError).message); setBusy(false); } };
  return <PublicLayout><div className="auth-wrap"><div className="auth-side"><Mascot size={280} /></div><div className="auth-form"><form className="auth-box" onSubmit={go}><h1>Admin login</h1><p style={{ marginBottom: 18 }}>Fundo AI control room.</p>
    <Field label="Username"><input value={u} onChange={e => setU(e.target.value)} /></Field><Field label="Password"><input type="password" value={p} onChange={e => setP(e.target.value)} autoFocus /></Field>{err && <Alert>{err}</Alert>}<Button type="submit" loading={busy} full size="lg">Log in</Button></form></div></div></PublicLayout>;
}
function AdminFrame({ children }: { children: ReactNode }) {
  const path = usePath(); const tab = path.split("/")[2];
  return <PublicLayout><div className="wrap" style={{ padding: "26px 0 60px", display: "grid", gap: 18 }}>
    <Card style={{ display: "flex", gap: 14, alignItems: "center", flexWrap: "wrap", background: "linear-gradient(120deg,#0b1a52,#1F4FE0)", color: "#fff", border: 0 }}><Icon name="admin" /><h3 style={{ color: "#fff" }}>Admin portal</h3>
      <div className="chips" style={{ marginLeft: "auto" }}>{TABS.map(t => <a key={t[0]} href={`#/admin/${t[0]}`} className={`chip ${tab === t[0] ? "on" : ""}`} style={tab === t[0] ? { background: "#fff", color: "#1F4FE0" } : undefined}>{t[1]}</a>)}<button className="chip" onClick={() => { tokens.setAdmin(null); navigate("/admin"); }}>Log out</button></div></Card>
    {children}</div></PublicLayout>;
}
function useLoad<T>(path: string) {
  const [d, setD] = useState<T | null>(null); const [err, setErr] = useState(""); const [n, setN] = useState(0);
  useEffect(() => { setD(null); A<T>(path).then(setD).catch(e => setErr((e as ApiError).message)); }, [path, n]);
  return { d, err, reload: useCallback(() => setN(x => x + 1), []) };
}
const Wait = ({ d, err }: { d: unknown; err: string }) => err ? <Alert>{err}</Alert> : !d ? <Skeleton h={160} /> : null;

function Dash() {
  const { d, err, reload } = useLoad<any>("/stats"); const { toast } = useApp(); const w = Wait({ d, err }); if (w) return w;
  const kp: [string, any][] = [["Students", d.students], ["Active 24h", d.active24h], ["Paid", d.paid], ["Revenue $", d.revenue], ["Proofs waiting", d.proofs], ["Library files", d.library?.approved ?? 0], ["Pending uploads", d.library?.pending ?? 0], ["Question bank", d.questions], ["Open requests", d.requests]];
  return <><div className="kpis">{kp.map(k => <div className="kpi" key={k[0]}><b>{k[1]}</b><span>{k[0]}</span></div>)}</div>
    <Card><h3>Plans</h3><div className="chips" style={{ margin: "10px 0 18px" }}>{Object.entries(d.plans).map(([k, v]) => <span className="chip" key={k}>{k}: {String(v)}</span>)}</div><h3>System</h3>
      <div className="chips" style={{ marginTop: 10 }}><span className={`chip ${d.mongo ? "on" : ""}`}>MongoDB mirror: {d.mongo ? "on" : "off"}</span>
        <button className={`chip ${d.unlimited ? "on" : ""}`} onClick={async () => { await A("/settings", { unlimited: !d.unlimited }); reload(); }}>Unlimited for everyone: {d.unlimited ? "ON" : "off"} (tap to toggle)</button>
        {d.mongo && <><button className="chip" onClick={async () => toast(`${(await A<{ count: number }>("/mongo/pull", {})).count} records pulled`)}>Pull from Mongo</button><button className="chip" onClick={async () => toast(`${(await A<{ count: number }>("/mongo/push", {})).count} records queued`)}>Push to Mongo</button></>}</div></Card></>;
}
function Payments() {
  const { d, err, reload } = useLoad<{ payments: any[] }>("/payments"); const { toast } = useApp(); const w = Wait({ d, err }); if (w) return w;
  const act = async (id: number, action: string) => { try { await A(`/payments/${id}`, { action }); toast("Done"); reload(); } catch (e) { toast((e as ApiError).message, "err"); } };
  const view = async (id: number) => window.open(URL.createObjectURL(await blobOf(`/api/admin/proof/${id}`, true)), "_blank");
  return <Card><h3>Payments</h3><div className="tablewrap"><table className="t"><thead><tr><th>#</th><th>Student</th><th>Plan</th><th>$</th><th>Method</th><th>Status</th><th>Proof</th><th /></tr></thead><tbody>
    {d!.payments.map(p => <tr key={p.id}><td>{p.id}</td><td>{p.phone}</td><td>{p.plan}</td><td>{p.amount}</td><td>{p.method}</td><td><b>{p.status}</b></td><td>{p.proof_url && <button className="chip" onClick={() => view(p.id)}>View</button>}</td>
      <td>{["proof", "pending"].includes(p.status) && <div style={{ display: "flex", gap: 6 }}><Button size="sm" onClick={() => act(p.id, "approve")}>Approve</Button><Button size="sm" variant="danger" onClick={() => act(p.id, "reject")}>Reject</Button></div>}</td></tr>)}</tbody></table></div></Card>;
}
function Uploads() {
  const { d, err, reload } = useLoad<{ items: any[] }>("/materials?status=pending"); const w = Wait({ d, err }); if (w) return w;
  const act = async (id: number, action: string) => { await A(`/materials/${id}`, { action }); reload(); };
  return <Card><h3>Pending uploads</h3>{d!.items.length ? <div className="list" style={{ marginTop: 12 }}>{d!.items.map(m => <div className="li" key={m.id}><div className="t">{m.title}<small>{[m.category, m.level, m.subject, m.year, `by ${m.uploader}`].filter(Boolean).join(" · ")}</small></div><Button size="sm" onClick={() => act(m.id, "approve")}>Approve</Button><Button size="sm" variant="danger" onClick={() => act(m.id, "reject")}>Reject</Button></div>)}</div> : <Empty icon="check" title="Nothing waiting 🎉" />}</Card>;
}
function Users() {
  const [q, setQ] = useState(""); const [qq, setQq] = useState(""); const { d, err, reload } = useLoad<{ users: any[]; total: number }>(`/users?q=${encodeURIComponent(qq)}`); const { cfg } = useApp(); const w = Wait({ d, err });
  const plan = async (phone: string, p: string) => { if (p) { await A(`/users/${phone}`, { action: "plan", plan: p }); reload(); } };
  return <Card><h3>Students {d ? `(${d.total})` : ""}</h3><div style={{ maxWidth: 360, margin: "10px 0" }}><input placeholder="Search name, phone, school (Enter)" value={q} onChange={e => setQ(e.target.value)} onKeyDown={e => e.key === "Enter" && setQq(q)} /></div>
    {w ?? <div className="tablewrap"><table className="t"><thead><tr><th>Student</th><th>Level</th><th>Plan</th><th>Credits</th><th>Last seen</th><th /></tr></thead><tbody>{d!.users.map(u => <tr key={u.phone}><td><b>{u.name || "—"}</b><br /><small>{u.phone} · {u.school}</small></td><td>{u.level_label} {u.grade}</td><td>{u.plan}</td><td>{u.credits}</td><td>{when(u.last_active)}</td>
      <td style={{ display: "flex", gap: 6 }}><Select value="" onChange={v => plan(u.phone, v)} options={[{ value: "", label: "Set plan…" }, ...cfg.plans.map(p => p.name)]} /><Button size="sm" variant="ghost" onClick={async () => { await A(`/users/${u.phone}`, { action: u.blocked ? "unblock" : "block" }); reload(); }}>{u.blocked ? "Unblock" : "Block"}</Button></td></tr>)}</tbody></table></div>}</Card>;
}
function AddLib() {
  const [f, setF] = useState({ category: "paper", level: "olevel", subject: "", grade: "", year: "", paper: "", title: "", url: "" }); const [m, setM] = useState<{ ok: boolean; t: string } | null>(null);
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  return <Card><h3>Add a file by link</h3><p style={{ marginBottom: 14 }}>Link a file already on the CDN (or any URL).</p>
    <div className="row"><Field label="Type"><Select value={f.category} onChange={v => setF({ ...f, category: v })} options={["syllabus", "paper", "marking", "textbook", "notes"]} /></Field><Field label="Level"><Select value={f.level} onChange={v => setF({ ...f, level: v })} options={[{ value: "primary", label: "Primary" }, { value: "olevel", label: "O Level" }, { value: "alevel", label: "A Level" }]} /></Field></div>
    <div className="row"><Field label="Subject"><input value={f.subject} onChange={set("subject")} /></Field><Field label="Grade (optional)"><input value={f.grade} onChange={set("grade")} /></Field></div>
    <div className="row"><Field label="Year"><input value={f.year} onChange={set("year")} /></Field><Field label="Paper"><input value={f.paper} onChange={set("paper")} placeholder="P1" /></Field></div>
    <Field label="Title"><input value={f.title} onChange={set("title")} /></Field><Field label="URL"><input value={f.url} onChange={set("url")} placeholder="https://…" /></Field>
    {m && <Alert kind={m.ok ? "ok" : "err"}>{m.t}</Alert>}<Button onClick={async () => { try { await A("/materials/add-url", f); setM({ ok: true, t: "Added ✅" }); } catch (e) { setM({ ok: false, t: (e as ApiError).message }); } }}>Add to library</Button></Card>;
}
function Requests() {
  const { d, err, reload } = useLoad<{ requests: any[] }>("/requests"); const w = Wait({ d, err }); if (w) return w;
  return <Card><h3>Material requests</h3>{d!.requests.length ? <div className="list" style={{ marginTop: 12 }}>{d!.requests.map(r => <div className="li" key={r.id}><div className="t">{r.text}<small>#{r.id} · {r.phone}</small></div><Button size="sm" onClick={async () => { await A(`/requests/${r.id}/close`, {}); reload(); }}>Done &amp; notify</Button></div>)}</div> : <Empty icon="check" title="No open requests" />}</Card>;
}
function Tools() {
  const { cfg, toast } = useApp(); const [plan, setPlan] = useState("PRO"); const [uses, setUses] = useState("1"); const [code, setCode] = useState(""); const [note, setNote] = useState("");
  return <div className="row"><Card><h3>Create gift code</h3><Field label="Plan"><Select value={plan} onChange={setPlan} options={cfg.plans.filter(p => p.price).map(p => p.name)} /></Field><Field label="Uses"><input type="number" min={1} value={uses} onChange={e => setUses(e.target.value)} /></Field>
    <Button onClick={async () => setCode((await A<{ code: string }>("/gift", { plan, uses: +uses })).code)}>Create</Button>{code && <p style={{ marginTop: 12, fontSize: "1.4rem", fontWeight: 800, color: "var(--ink)" }}>{code}</p>}</Card>
    <Card><h3>Post a notice</h3><Field label="Shown on every student's dashboard"><textarea rows={4} value={note} onChange={e => setNote(e.target.value)} /></Field><Button variant="blue" onClick={async () => { try { await A("/announce", { text: note }); toast("Published"); setNote(""); } catch (e) { toast((e as ApiError).message, "err"); } }}>Publish</Button></Card></div>;
}
export function AdminPage({ tab }: { tab: string }) {
  useEffect(() => { if (!tokens.admin) navigate("/admin"); }, []);
  if (!tokens.admin) return null;
  const V: Record<string, () => ReactNode> = { dash: Dash, payments: Payments, uploads: Uploads, users: Users, library: AddLib, requests: Requests, tools: Tools };
  const C = V[tab] ?? Dash; return <AdminFrame><C /></AdminFrame>;
}
