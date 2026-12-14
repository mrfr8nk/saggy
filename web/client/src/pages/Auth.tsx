import { useEffect, useRef, useState, type FormEvent } from "react";
import { api, ApiError } from "../lib/api";
import { queryParam } from "../lib/router";
import { useApp } from "../lib/store";
import type { User } from "../lib/types";
import { Mascot } from "../ui/Brand";
import { Alert, ArcTitle, Button, Field, Select } from "../ui/kit";
import { PublicLayout } from "./Public";

export function SchoolInput({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  const [list, setList] = useState<string[]>([]); const t = useRef<number>(0); const [open, setOpen] = useState(false);
  useEffect(() => { window.clearTimeout(t.current); if (value.length < 2) { setList([]); return; } t.current = window.setTimeout(async () => { try { setList((await api<{ schools: string[] }>(`/api/schools?q=${encodeURIComponent(value)}`)).schools); } catch { setList([]); } }, 200); }, [value]);
  return <Field label="School (optional)"><input value={value} autoComplete="off" placeholder="Start typing your school…" onFocus={() => setOpen(true)} onChange={e => { onChange(e.target.value); setOpen(true); }} onBlur={() => setTimeout(() => setOpen(false), 150)} />
    {open && list.length > 0 && <div className="sugg">{list.map(s => <button type="button" key={s} onMouseDown={() => { onChange(s); setOpen(false); }}>{s}</button>)}</div>}</Field>;
}
function AuthFrame({ title, sub, children }: { title: string; sub: string; children: React.ReactNode }) {
  return <PublicLayout><div className="auth-wrap"><div className="auth-side"><div style={{ textAlign: "center", maxWidth: 380 }}><Mascot size={300} /><h2 style={{ marginTop: 18 }}>Learn • Create • Build • Excel</h2><p style={{ marginTop: 8 }}>Notes, mock exams, projects and a full study library, all in one place.</p></div></div>
    <div className="auth-form"><div className="auth-box"><h1>{typeof title === "string" ? <ArcTitle t={title} /> : title}</h1><p style={{ marginBottom: 20 }}>{sub}</p>{children}</div></div></div></PublicLayout>;
}
function useSubmit(fn: () => Promise<{ token: string; user: User }>) {
  const { signIn } = useApp(); const [err, setErr] = useState(""); const [busy, setBusy] = useState(false); const [needCode, setNeedCode] = useState(false);
  const go = async (e: FormEvent) => { e.preventDefault(); setBusy(true); setErr(""); try { const d = await fn(); signIn(d.token, d.user); } catch (x) { const a = x as ApiError; setErr(a.message); if (a.data?.need_code) setNeedCode(true); setBusy(false); } };
  return { go, err, busy, needCode };
}
export function Login() {
  const [phone, setPhone] = useState(""); const [pw, setPw] = useState("");
  const s = useSubmit(() => api("/api/auth/login", { body: { phone, password: pw } }));
  return <AuthFrame title="Welcome back" sub="Log in with your WhatsApp number."><form onSubmit={s.go}>
    <Field label="WhatsApp number"><input value={phone} onChange={e => setPhone(e.target.value)} inputMode="tel" placeholder="263771234567" autoComplete="username" required /></Field>
    <Field label="Password"><input type="password" value={pw} onChange={e => setPw(e.target.value)} autoComplete="current-password" required /></Field>
    {s.err && <Alert>{s.err}</Alert>}<Button type="submit" loading={s.busy} full size="lg">Log in</Button>
    <p style={{ marginTop: 16, textAlign: "center" }}><a href="#/reset" style={{ color: "var(--cobalt)", fontWeight: 700 }}>Forgot password?</a> · <a href="#/signup" style={{ color: "var(--cobalt)", fontWeight: 700 }}>Create account</a></p></form></AuthFrame>;
}
export function Reset() {
  const [f, setF] = useState({ phone: "", code: "", password: "" });
  const s = useSubmit(() => api("/api/auth/reset", { body: f }));
  return <AuthFrame title="Reset password" sub="Send “weblink” to Fundo AI on WhatsApp, then enter the code you get."><form onSubmit={s.go}>
    <Field label="WhatsApp number"><input value={f.phone} onChange={e => setF({ ...f, phone: e.target.value })} inputMode="tel" required /></Field>
    <Field label="6-digit code"><input value={f.code} maxLength={6} inputMode="numeric" onChange={e => setF({ ...f, code: e.target.value })} required /></Field>
    <Field label="New password"><input type="password" value={f.password} onChange={e => setF({ ...f, password: e.target.value })} minLength={6} required /></Field>
    {s.err && <Alert>{s.err}</Alert>}<Button type="submit" loading={s.busy} full size="lg">Set new password</Button></form></AuthFrame>;
}
export function Signup() {
  const { cfg } = useApp();
  const [f, setF] = useState({ name: "", phone: "", level_type: "olevel", grade: "", school: "", email: "", password: "", referral: queryParam("ref"), code: "" });
  const lv = cfg.levels.find(l => l.key === f.level_type) ?? cfg.levels[0];
  useEffect(() => { if (lv && !lv.grades.includes(f.grade)) setF(x => ({ ...x, grade: lv.grades[0] })); }, [lv, f.grade]);
  const s = useSubmit(() => api("/api/auth/signup", { body: f }));
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  return <AuthFrame title="Create your account" sub="Free: 25 chats, 3 images and 1 PDF every day."><form onSubmit={s.go}>
    <div className="row"><Field label="Your name"><input value={f.name} onChange={set("name")} autoComplete="name" required /></Field><Field label="WhatsApp number"><input value={f.phone} onChange={set("phone")} inputMode="tel" placeholder="263771234567" required /></Field></div>
    <div className="row"><Field label="Level"><Select value={f.level_type} onChange={v => setF({ ...f, level_type: v, grade: "" })} options={cfg.levels.map(l => ({ value: l.key, label: l.label }))} /></Field><Field label="Grade / Form"><Select value={f.grade} onChange={v => setF({ ...f, grade: v })} options={lv?.grades ?? []} /></Field></div>
    <SchoolInput value={f.school} onChange={v => setF({ ...f, school: v })} />
    <div className="row"><Field label="Email (optional)"><input type="email" value={f.email} onChange={set("email")} /></Field><Field label="Password"><input type="password" value={f.password} onChange={set("password")} minLength={6} autoComplete="new-password" required /></Field></div>
    <div className="row"><Field label="Invite code (optional)"><input value={f.referral} onChange={set("referral")} /></Field>{s.needCode && <Field label="WhatsApp code" hint="Send “weblink” to the bot on WhatsApp"><input value={f.code} onChange={set("code")} maxLength={6} inputMode="numeric" /></Field>}</div>
    {s.err && <Alert>{s.err}</Alert>}<Button type="submit" loading={s.busy} full size="lg">Create account</Button>
    <p style={{ marginTop: 16, textAlign: "center" }}>Already have an account? <a href="#/login" style={{ color: "var(--cobalt)", fontWeight: 700 }}>Log in</a></p></form></AuthFrame>;
}
