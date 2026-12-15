import { useEffect, useMemo, useState, type ReactNode } from "react";
import { Icon } from "../ui/Icon";
import { Logo } from "../ui/Brand";
import { Arc, ArcTitle, Button, Drawer, Modal, PageSkeleton, ThemeBtn } from "../ui/kit";
import { navigate, usePath } from "../lib/router";
import { useApp } from "../lib/store";
import { waLink } from "../lib/brand";

export const NAV: { group: string; items: [string, string, string, string][] }[] = [
  { group: "", items: [["/app", "home", "Dashboard", "overview home"]] },
  { group: "Study", items: [["/app/chat", "chat", "Chat", "ask tutor ai"], ["/app/notebook", "notebook", "AI Notebook", "revision notes pdf"], ["/app/project", "project", "Project PDF", "zimsec school based project"], ["/app/mock", "mock", "Mock exams", "exam past paper marking scheme"], ["/app/quiz", "quiz", "Flash quiz", "test questions"], ["/app/library", "library", "Library", "papers books syllabus textbooks"]] },
  { group: "Create", items: [["/app/image", "image", "Image studio", "generate edit understand poster diagram flyer"], ["/app/voice", "voice", "Audio studio", "read aloud tts transcribe music dub speech call"]] },
  { group: "Account", items: [["/app/plans", "plans", "Plans & payments", "upgrade pay ecocash gift referral"], ["/app/account", "user", "Account", "profile settings school"]] },
];
const TABS = ["/app", "/app/chat", "/app/library", "/app/mock", "/app/account"];

function CommandPalette({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [q, setQ] = useState(""); const [i, setI] = useState(0);
  const all = useMemo(() => NAV.flatMap(g => g.items), []);
  const res = all.filter(x => (x[2] + " " + x[3]).toLowerCase().includes(q.toLowerCase()));
  useEffect(() => { setI(0); }, [q]); useEffect(() => { if (open) setQ(""); }, [open]);
  const go = (to: string) => { onClose(); navigate(to); };
  return <Modal open={open} onClose={onClose} title="Jump to…">
    <input autoFocus placeholder="Search tools, e.g. mock exam, library, pay…" value={q} onChange={e => setQ(e.target.value)}
      onKeyDown={e => { if (e.key === "ArrowDown") { e.preventDefault(); setI(Math.min(i + 1, res.length - 1)); } if (e.key === "ArrowUp") { e.preventDefault(); setI(Math.max(i - 1, 0)); } if (e.key === "Enter" && res[i]) go(res[i][0]); }} />
    <div className="list" style={{ marginTop: 12 }}>{res.map((r, n) => <button key={r[0]} className="li" style={{ cursor: "pointer", textAlign: "left", borderColor: n === i ? "var(--cobalt)" : undefined }} onClick={() => go(r[0])}><Icon name={r[1]} /><span className="t">{r[2]}</span><Icon name="chevron" size={16} /></button>)}{res.length === 0 && <p>Nothing matches “{q}”.</p>}</div>
  </Modal>;
}

export function Shell({ children }: { children: ReactNode }) {
  const { user, signOut, notices, unread, markSeen } = useApp(); const [dr, setDr] = useState(false); const [bell, setBell] = useState(false); const [busy, setBusy] = useState(true); const path = usePath(); const [k, setK] = useState(false); const [menu, setMenu] = useState(false);
  useEffect(() => { const f = (e: KeyboardEvent) => { if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setK(x => !x); } }; window.addEventListener("keydown", f); return () => window.removeEventListener("keydown", f); }, []);
  useEffect(() => { setMenu(false); setDr(false); setBusy(true); const t = setTimeout(() => setBusy(false), 320); return () => clearTimeout(t); }, [path]);
  if (!user) return null;
  const chatsLeft = user.usage.chat.left;
  return <div className="app">
    <aside className="side"><Logo />
      {NAV.map(g => <div key={g.group}>{g.group && <h5>{g.group}</h5>}{g.items.map(([to, ic, label]) => <a key={to} href={`${to}`} className={`item ${path === to ? "on" : ""}`}><Icon name={ic} size={19} />{label}</a>)}</div>)}
      <div className="plan-box"><b>{user.plan} plan</b><p>{user.expires ? `Active until ${user.expires}` : "Upgrade for more chats, PDFs and exams."}</p>{user.plan === "FREE" ? <Button href="/app/plans" size="sm" full>Upgrade</Button> : <Button href="/app/plans" size="sm" variant="ghost" full>Manage</Button>}</div>
    </aside>
    <div className="main">
      <div className="topbar">
        <button className="icon-btn menu-btn" onClick={() => setDr(true)} aria-label="Open menu"><Icon name="menu" /></button>
        <button className="cmdk" onClick={() => setK(true)} aria-label="Search tools"><Icon name="search" size={17} /><span className="cmdk-t">Search tools…</span><kbd>Ctrl K</kbd></button>
        <div className="top-r">
          <span className="usage-pill" title="Chats left"><Icon name="bolt" size={15} />{user.unlimited || chatsLeft == null ? "Unlimited" : chatsLeft}<span className="hide-m"> chats left</span></span>
          <button className="icon-btn bell" onClick={() => { setBell(true); markSeen(); }} aria-label="Notices"><Icon name="bell" size={18} />{unread > 0 && <span className="badge">{unread}</span>}</button><ThemeBtn />
          <div style={{ position: "relative" }}><button className="avatar" onClick={() => setMenu(!menu)} aria-label="Account menu">{(user.name || "S")[0].toUpperCase()}</button>
            {menu && <div className="modal" style={{ position: "absolute", right: 0, top: 48, width: 230, padding: 10 }}><div style={{ padding: "6px 10px 10px" }}><b>{user.name}</b><p style={{ fontSize: ".8rem" }}>{user.phone}</p></div>
              <a className="li" href="/app/account" style={{ marginBottom: 6 }}><Icon name="user" size={16} />Account</a><a className="li" href={waLink()} target="_blank" rel="noopener noreferrer" style={{ marginBottom: 6 }}><Icon name="whatsapp" size={16} />Open WhatsApp</a>
              <button className="li" style={{ width: "100%", cursor: "pointer" }} onClick={signOut}><Icon name="out" size={16} />Log out</button></div>}</div>
        </div>
      </div>
      <main className="content" key={path}>{busy ? <PageSkeleton /> : <div className="page" style={{ display: "grid", gap: 22 }}>{children}</div>}</main>
    </div>
    <nav className="tabbar">{NAV.flatMap(g => g.items).filter(x => TABS.includes(x[0])).map(([to, ic, label]) => <a key={to} href={`${to}`} className={path === to ? "on" : ""}><Icon name={ic} size={21} />{label.split(" ")[0]}</a>)}</nav>
    <CommandPalette open={k} onClose={() => setK(false)} />
    <Drawer open={dr} onClose={() => setDr(false)}>
      <div className="drawer-h"><Logo /><button className="icon-btn" onClick={() => setDr(false)} aria-label="Close"><Icon name="close" size={18} /></button></div>
      {NAV.map(g => <div key={g.group}>{g.group && <h5>{g.group}</h5>}{g.items.map(([to, ic, label], i) => <a key={to} href={to} style={{ animationDelay: `${60 + i * 40}ms` }} className={`item ${path === to ? "on" : ""}`}><Icon name={ic} size={19} />{label}</a>)}</div>)}
      <div className="foot"><div className="plan-box" style={{ marginTop: 0 }}><b>{user.plan} plan</b><p>{user.expires ? `Active until ${user.expires}` : "Upgrade for more chats, PDFs and exams."}</p><Button href="/app/plans" size="sm" full>{user.plan === "FREE" ? "Upgrade" : "Manage"}</Button></div>
        <div style={{ display: "flex", gap: 10, alignItems: "center", justifyContent: "space-between" }}><ThemeBtn /><Button variant="ghost" size="sm" icon="out" onClick={signOut}>Log out</Button></div></div>
    </Drawer>
    <Modal open={bell} onClose={() => setBell(false)} title="Notices">{notices.length === 0 ? <p>No notices right now.</p> : [...notices].reverse().map(n => <div className="notice" key={n.ts} style={{ marginBottom: 10 }}><span>📢</span><div><b>Fundo AI team</b><p style={{ color: "var(--ink)" }}>{n.text}</p><small style={{ color: "var(--faint)" }}>{new Date(n.ts * 1000).toLocaleString()}</small></div></div>)}</Modal>
  </div>;
}
export const PageHead = ({ title, sub, children }: { title: ReactNode; sub?: ReactNode; children?: ReactNode }) => <div className="page-h"><h1>{typeof title === "string" ? <ArcTitle t={title} /> : title}</h1>{sub && <p>{sub}</p>}{children}</div>;

