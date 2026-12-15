import { ShareBanner } from "../pages/Public";
import { useEffect, useState } from "react";
import { api, ApiError } from "../lib/api";
import { useApp } from "../lib/store";
import type { PlanInfo, User } from "../lib/types";
import { Icon } from "../ui/Icon";
import { Alert, Button, Card, Field, Progress, Select, Tabs } from "../ui/kit";
import { SchoolInput } from "../pages/Auth";
import { PlanCards, planLine } from "../pages/Public";
import { PageHead } from "./Shell";

export const Meter = ({ u, k, label }: { u: User; k: "chat" | "image" | "pdf" | "mock"; label: string }) => {
  const x = u.usage[k]; const unlimited = u.unlimited || x.limit == null; const used = unlimited ? 0 : Math.max(0, (x.limit as number) - (x.left as number));
  return <div className="meter"><div><span>{label}</span><span>{unlimited ? "Unlimited" : `${x.left} left ${x.per === "day" ? "today" : "this month"}`}</span></div><Progress value={unlimited ? 100 : (used / (x.limit as number)) * 100} /></div>;
};

interface Sg { icon: string; title: string; text: string; to: string }
function Suggestions() {
  const [items, setItems] = useState<Sg[] | null>(null); const [ai, setAi] = useState(false); const [busy, setBusy] = useState(false);
  const load = (refresh = false) => { setBusy(true); api<{ items: Sg[]; ai: boolean }>(`/api/suggestions${refresh ? "?refresh=1" : ""}`).then(d => { setItems(d.items); setAi(d.ai); }).catch(() => setItems([])).finally(() => setBusy(false)); };
  useEffect(() => load(), []);
  const tint = ["t1", "t2", "t3", "t4"];
  return <div><div className="sec-row"><h3><Icon name="sparkle" size={20} />Picked for you {ai && <span className="ai-badge">AI</span>}</h3><Button variant="ghost" size="sm" icon="refresh" loading={busy && !!items} onClick={() => load(true)}>Refresh</Button></div>
    <div className="sugg-grid">{items === null ? [0, 1, 2, 3].map(i => <div key={i} className="shimmer-blk" style={{ height: 130 }} />) : items.map((s, i) => <a key={s.title} href={s.to}><Card hover className="sugg-card"><div className={`ico ${tint[i % 4]}`}><Icon name={s.icon in ICONS ? s.icon : "bolt"} /></div><h3>{s.title}</h3><p>{s.text}</p></Card></a>)}</div></div>;
}
const ICONS: Record<string, 1> = { mock: 1, notebook: 1, quiz: 1, chat: 1, library: 1, project: 1, image: 1, voice: 1 };

export function Dashboard() {
  const { user, notices } = useApp(); if (!user) return null;
  const T: [string, string, string, string, string][] = [["/app/chat", "chat", "t1", "Chat with Fundo AI", "Ask anything"], ["/app/project", "project", "t2", "Project PDF", "ZIMSEC school-based"], ["/app/notebook", "notebook", "t4", "AI Notebook", "Revision notes"], ["/app/mock", "mock", "t3", "Mock exam", "Real past-paper questions"], ["/app/quiz", "quiz", "t5", "Flash quiz", "Test yourself"], ["/app/library", "library", "t6", "Library", "Papers & books"], ["/app/image", "image", "t1", "Images", "Posters & diagrams"], ["/app/voice", "voice", "t2", "Voice", "Hear it read out"]];
  return <>
    <div className="hello"><div><h1>Hi {user.name.split(" ")[0] || "there"} 👋</h1><p>What would you like to do today?</p></div><img src="/img/mascot.png" alt="" /></div>
    {notices.slice(-3).reverse().map(n => <div className="notice" key={n.ts}><span>📢</span><div style={{ flex: 1 }}><b>{n.link ? "For you" : "Notice from Fundo AI"}</b><p style={{ color: "var(--ink)" }}>{n.text}</p></div>{n.link && <Button href={n.link} size="sm" variant="soft">Open</Button>}</div>)}
    <Suggestions />
    <ShareBanner small />
    <div className="dash-grid"><div className="tool-grid">{T.map(t => <a key={t[0]} href={`${t[0]}`}><Card hover className="tool"><div className={`ico ${t[2]}`}><Icon name={t[1]} /></div><h3>{t[3]}</h3><p>{t[4]}</p></Card></a>)}</div>
      <Card style={{ alignSelf: "start" }}><h3>Your plan: {user.plan}</h3><Meter u={user} k="chat" label="Chats" /><Meter u={user} k="image" label="Images" /><Meter u={user} k="pdf" label="PDFs" /><Meter u={user} k="mock" label="Mock exams" />
        <p style={{ fontSize: ".85rem", marginTop: 12 }}>🎁 Bonus: {user.bonus.chats} chats · {user.bonus.images} images · {user.bonus.pdfs} PDFs{user.credits ? ` · 💳 ${user.credits.toLocaleString()} credits` : ""}</p>
        {user.plan === "FREE" && <Button href="/app/plans" size="sm" style={{ marginTop: 12 }}>Upgrade</Button>}</Card></div></>;
}

function Pay({ plan, onDone }: { plan: PlanInfo; onDone: () => void }) {
  const { cfg, setUser, toast } = useApp(); const [mode, setMode] = useState<"eco" | "proof">(cfg.paynow ? "eco" : "proof");
  const [eco, setEco] = useState(""); const [note, setNote] = useState(""); const [file, setFile] = useState<File | null>(null); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState(""); const [err, setErr] = useState("");
  const paynow = async () => { setBusy(true); setErr(""); try { const d = await api<{ payment: number; instructions: string }>("/api/pay/paynow", { body: { plan: plan.name, ecocash: eco } }); setMsg(d.instructions);
      for (let i = 0; i < 80; i++) { await new Promise(r => setTimeout(r, 4000)); const s = await api<{ status: string; user: User | null }>(`/api/pay/status/${d.payment}`); if (s.status === "paid" && s.user) { setUser(s.user); toast("Payment confirmed! 🎉"); onDone(); return; } if (["rejected", "failed"].includes(s.status)) throw new ApiError("Payment was not completed.", 400); } }
    catch (e) { setErr((e as ApiError).message + ((e as ApiError).data?.fallback_manual ? " Use “Send proof” instead." : "")); setMsg(""); } setBusy(false); };
  const proof = async () => { if (!file) { setErr("Attach your screenshot."); return; } setBusy(true); setErr(""); const fd = new FormData(); fd.append("plan", plan.name); fd.append("file", file); fd.append("note", note);
    try { setMsg((await api<{ message: string }>("/api/pay/proof", { form: fd })).message); } catch (e) { setErr((e as ApiError).message); } setBusy(false); };
  return <Card><h3>Pay for {plan.name}: ${plan.price}</h3><div style={{ margin: "12px 0" }}><Tabs value={mode} onChange={setMode} items={[...(cfg.paynow ? [{ id: "eco" as const, label: "EcoCash (instant)" }] : []), { id: "proof" as const, label: "Send proof of payment" }]} /></div>
    {mode === "eco" ? <><Field label="EcoCash number"><input value={eco} inputMode="tel" onChange={e => setEco(e.target.value)} placeholder="0771234567" /></Field><Button onClick={paynow} loading={busy}>Send payment prompt</Button></>
      : <><p style={{ marginBottom: 12 }}>Send <b>${plan.price}</b> by EcoCash{cfg.manual.ecocash && <> to <b>{cfg.manual.ecocash}</b></>}{cfg.manual.name && <> ({cfg.manual.name})</>}, then upload the screenshot. An admin approves it and activates your plan.</p>
        <Field label="Screenshot (PNG, JPG or PDF)"><input type="file" accept="image/*,.pdf" onChange={e => setFile(e.target.files?.[0] ?? null)} /></Field><Field label="Note (optional)"><input value={note} onChange={e => setNote(e.target.value)} /></Field><Button onClick={proof} loading={busy}>Submit proof</Button></>}
    {msg && <Alert kind="ok">{msg}</Alert>}{err && <Alert>{err}</Alert>}</Card>;
}
export function PlansApp() {
  const { user, setUser, toast, cfg } = useApp(); const [sel, setSel] = useState<PlanInfo | null>(null); const [code, setCode] = useState("");
  if (!user) return null;
  const link = `${location.origin}/signup?ref=${user.referral_code}`;
  const redeem = async () => { try { const d = await api<{ user: User; message: string }>("/api/redeem", { body: { code } }); setUser(d.user); toast(d.message); } catch (e) { toast((e as ApiError).message, "err"); } };
  return <><PageHead title="Plans & payments" sub={<>You're on <b>{user.plan}</b>{user.expires && ` until ${user.expires}`}. Plans last 30 days.</>} />
    <PlanCards action={p => p.price ? (p.name === user.plan ? <Button variant="ghost" full disabled>Current plan</Button> : <Button variant={p.name === "BASIC" ? "primary" : "ghost"} full onClick={() => setSel(p)}>Choose {p.name}</Button>) : null} />
    {sel && <Pay plan={sel} onDone={() => setSel(null)} />}
    <div className="row"><Card><h3>🎁 Gift code</h3><div style={{ display: "flex", gap: 8, margin: "12px 0 0" }}><input value={code} onChange={e => setCode(e.target.value)} placeholder="ABCD2345" /><Button onClick={redeem} variant="blue">Redeem</Button></div></Card>
      <Card><h3>👥 Invite friends</h3><p style={{ margin: "6px 0 10px", fontSize: ".9rem" }}>You get +5 chats, +2 images and +1 PDF for every friend who joins.</p><div style={{ display: "flex", gap: 8 }}><input readOnly value={link} onFocus={e => e.target.select()} /><Button variant="ghost" onClick={() => { navigator.clipboard?.writeText(link); toast("Link copied"); }}>Copy</Button></div><p style={{ fontSize: ".85rem", marginTop: 8 }}>Friends invited: <b>{user.referrals}</b></p></Card></div>
    <p style={{ fontSize: ".8rem" }}>{cfg.plans.length ? `Limits shown per plan: ${cfg.plans.map(p => `${p.name} ${planLine(p.limits.chat.n)} chats/${p.limits.chat.per}`).join(" · ")}` : ""}</p></>;
}
export function AccountPage() {
  const { user, setUser, cfg, toast } = useApp(); const [f, setF] = useState(() => ({ name: user?.name || "", email: user?.email || "", school: user?.school || "", level_type: user?.level_type || "olevel", grade: user?.grade || "" })); const [help, setHelp] = useState(""); const [ok, setOk] = useState(false);
  const lv = cfg.levels.find(l => l.key === f.level_type); useEffect(() => { if (lv && !lv.grades.includes(f.grade)) setF(x => ({ ...x, grade: lv.grades[0] })); }, [lv, f.grade]);
  if (!user) return null;
  const save = async () => { try { setUser((await api<{ user: User }>("/api/me", { method: "PUT", body: f })).user); setOk(true); } catch (e) { toast((e as ApiError).message, "err"); } };
  return <><PageHead title="Account" sub="Your profile and support." />
    <Card>{ok && <Alert kind="ok">Saved ✅</Alert>}<div className="row"><Field label="Name"><input value={f.name} onChange={e => setF({ ...f, name: e.target.value })} /></Field><Field label="Email"><input value={f.email} onChange={e => setF({ ...f, email: e.target.value })} /></Field></div>
      <div className="row"><Field label="Level"><Select value={f.level_type} onChange={v => setF({ ...f, level_type: v })} options={cfg.levels.map(l => ({ value: l.key, label: l.label }))} /></Field><Field label="Grade / Form"><Select value={f.grade} onChange={v => setF({ ...f, grade: v })} options={lv?.grades ?? []} /></Field></div>
      <SchoolInput value={f.school} onChange={v => setF({ ...f, school: v })} /><Button onClick={save}>Save changes</Button><p style={{ fontSize: ".85rem", marginTop: 14 }}>Number: {user.phone} · Uploads approved: {user.uploads_approved}</p></Card>
    <Card><h3>Contact support</h3><Field label="How can we help?"><textarea rows={3} value={help} onChange={e => setHelp(e.target.value)} /></Field><Button variant="blue" onClick={async () => { try { const d = await api<{ ref: number }>("/api/support", { body: { text: help } }); toast(`Sent. Ref #${d.ref}`); setHelp(""); } catch (e) { toast((e as ApiError).message, "err"); } }}>Send</Button></Card></>;
}
