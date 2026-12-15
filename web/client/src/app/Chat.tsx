import { useEffect, useMemo, useRef, useState } from "react";
import { api, ApiError, blobOf, runJob } from "../lib/api";
import { renderMarkdown } from "../lib/md";
import { useApp } from "../lib/store";
import { Icon } from "../ui/Icon";
import { Button, Drawer, Tabs } from "../ui/kit";
import { PageHead } from "./Shell";

type Mode = "fast" | "smart" | "deep";
interface Att { id: string; name: string; kind: string; thumb?: string }
interface Msg { role: "user" | "assistant"; content: string; error?: boolean; atts?: Att[]; images?: string[]; audio?: string }
interface Conv { id: string; title: string; updated: number; msgs: Msg[]; attIds: string[]; mode: Mode }

const KEY = "fundo_chats_v1";
const load = (): Conv[] => { try { return JSON.parse(localStorage.getItem(KEY) || "[]"); } catch { return []; } };
const persist = (cs: Conv[]) => { try { localStorage.setItem(KEY, JSON.stringify(cs.slice(0, 30).map(c => ({ ...c, msgs: c.msgs.map(m => ({ ...m, images: undefined, audio: undefined, atts: m.atts?.map(a => ({ ...a, thumb: undefined })) })) })))); } catch { /* storage full or blocked */ } };
const newConv = (mode: Mode = "smart"): Conv => ({ id: Math.random().toString(36).slice(2, 10), title: "New chat", updated: Date.now(), msgs: [], attIds: [], mode });
const MODES: { id: Mode; label: string; hint: string }[] = [{ id: "fast", label: "Fast", hint: "Quick answers" }, { id: "smart", label: "Smart", hint: "Balanced (default)" }, { id: "deep", label: "Deep", hint: "Careful step-by-step reasoning" }];
const STARTERS = ["Explain Newton's laws simply", "Solve 2x² − 5x + 2 = 0 step by step", "Summarise photosynthesis for Form 2", "Make a 7-day study plan for my exams", "Write a Python program to add two numbers"];
const ACCEPT = "image/*,.pdf,.docx,.txt,.md,.csv,.json,.py,.js,.ts,.html,.css,.java,.c,.cpp,.sql,.xml,.yml,.tex";

export function ChatPage() {
  const { user, toast, refresh } = useApp();
  const [convs, setConvs] = useState<Conv[]>(() => { const l = load(); return l.length ? l : [newConv()]; });
  const [cid, setCid] = useState(() => convs[0].id);
  const [text, setText] = useState(""); const [busy, setBusy] = useState(false); const [imgMode, setImgMode] = useState(false);
  const [pending, setPending] = useState<Att[]>([]); const [up, setUp] = useState(0); const [hist, setHist] = useState(false); const [drag, setDrag] = useState(false);
  const end = useRef<HTMLDivElement>(null); const ctl = useRef<AbortController | null>(null); const ta = useRef<HTMLTextAreaElement>(null);
  const conv = convs.find(c => c.id === cid) ?? convs[0];
  const first = (user?.name || "there").split(" ")[0];
  useEffect(() => { persist(convs); }, [convs]);
  useEffect(() => { end.current?.scrollIntoView({ behavior: "smooth", block: "end" }); }, [conv.msgs.length, busy]);
  useEffect(() => { const t = ta.current; if (t) { t.style.height = "auto"; t.style.height = Math.min(t.scrollHeight, 160) + "px"; } }, [text]);
  const patch = (id: string, f: (c: Conv) => Conv) => setConvs(cs => cs.map(c => c.id === id ? f(c) : c));

  const upload = async (files: FileList | File[] | null) => {
    const list = Array.from(files ?? []).slice(0, 4 - pending.length); if (!list.length) return;
    setUp(n => n + list.length);
    for (const f of list) {
      try {
        const fd = new FormData(); fd.append("file", f);
        const d = await api<{ id: string; name: string; kind: string }>("/api/chat/attach", { form: fd });
        setPending(p => [...p, { ...d, thumb: f.type.startsWith("image/") ? URL.createObjectURL(f) : undefined }]);
      } catch (e) { toast((e as ApiError).message, "err"); }
      setUp(n => n - 1);
    }
  };
  const onPaste = (e: { clipboardData: DataTransfer; preventDefault(): void }) => { const fs = Array.from(e.clipboardData.files) as File[]; if (fs.length) { e.preventDefault(); upload(fs); } };

  const ask = async (id: string, msgs: Msg[], mode: Mode, attIds: string[]) => {
    setBusy(true); const ac = new AbortController(); ctl.current = ac;
    try {
      const d = await api<{ reply: string; notice: string }>("/api/chat", { body: { messages: msgs.filter(m => !m.error).slice(-14).map(m => ({ role: m.role, content: m.content })), mode, attachments: attIds.slice(-4) }, signal: ac.signal });
      patch(id, c => ({ ...c, msgs: [...msgs, { role: "assistant", content: d.reply }], updated: Date.now() }));
      if (d.notice) toast(d.notice); refresh().catch(() => {});
    } catch (e) { const er = e as ApiError; if (!er.data?.aborted) patch(id, c => ({ ...c, msgs: [...msgs, { role: "assistant", content: er.message, error: true }] })); }
    setBusy(false); ctl.current = null;
  };
  const makeImage = async (id: string, msgs: Msg[], prompt: string) => {
    setBusy(true);
    try {
      const j = await runJob(() => api("/api/ai/images/generate", { body: { prompt } }), () => {});
      const urls: string[] = []; for (const f of j.files) urls.push(URL.createObjectURL(await blobOf(`/api/jobs/${j.id}/file/${f.index}`)));
      patch(id, c => ({ ...c, msgs: [...msgs, { role: "assistant", content: "Here you go 🎨", images: urls }] })); refresh().catch(() => {});
    } catch (e) { patch(id, c => ({ ...c, msgs: [...msgs, { role: "assistant", content: (e as ApiError).message, error: true }] })); }
    setBusy(false);
  };
  const send = (t = text) => {
    t = t.trim(); if ((!t && !pending.length) || busy || up) return;
    const atts = pending; const msg: Msg = { role: "user", content: t || "Please look at the attached file.", atts: atts.length ? atts : undefined };
    const next = [...conv.msgs, msg]; const ids = [...conv.attIds, ...atts.map(a => a.id)];
    patch(conv.id, c => ({ ...c, msgs: next, attIds: ids, title: c.msgs.length ? c.title : (t || atts[0]?.name || "New chat").slice(0, 44), updated: Date.now() }));
    setText(""); setPending([]);
    imgMode ? makeImage(conv.id, next, msg.content) : ask(conv.id, next, conv.mode, ids);
  };
  const regenerate = () => { if (busy) return; const msgs = conv.msgs.slice(0, -1); if (!msgs.length || msgs[msgs.length - 1].role !== "user") return; patch(conv.id, c => ({ ...c, msgs })); ask(conv.id, msgs, conv.mode, conv.attIds); };
  const editLast = () => { const i = [...conv.msgs].map(m => m.role).lastIndexOf("user"); if (i < 0 || busy) return; setText(conv.msgs[i].content); patch(conv.id, c => ({ ...c, msgs: c.msgs.slice(0, i) })); ta.current?.focus(); };
  const speak = async (i: number) => {
    const m = conv.msgs[i]; try {
      const plain = m.content.replace(/[*#`$_>|]/g, " ").slice(0, 3500);
      const j = await runJob(() => api("/api/ai/audio/speech", { body: { text: plain } }), () => {});
      const url = URL.createObjectURL(await blobOf(`/api/jobs/${j.id}/file/0`)); patch(conv.id, c => ({ ...c, msgs: c.msgs.map((x, k) => k === i ? { ...x, audio: url } : x) })); refresh().catch(() => {});
    } catch (e) { toast((e as ApiError).message, "err"); }
  };
  const newChat = () => { const c = newConv(conv.mode); setConvs(cs => [c, ...cs]); setCid(c.id); setHist(false); setPending([]); };
  const del = (id: string) => { setConvs(cs => { const r = cs.filter(c => c.id !== id); return r.length ? r : [newConv()]; }); if (id === cid) setCid(convs.find(c => c.id !== id)?.id ?? ""); };
  useEffect(() => { if (!convs.find(c => c.id === cid)) setCid(convs[0].id); }, [convs, cid]);
  const sorted = useMemo(() => [...convs].sort((a, b) => b.updated - a.updated), [convs]);
  const hello = `Hi ${first}! I'm **Fundo AI**. Ask me anything, attach a photo, PDF or notes, or switch on 🎨 to create images.`;
  const view: Msg[] = conv.msgs.length ? conv.msgs : [{ role: "assistant", content: hello }];

  const List = <div style={{ display: "grid", gap: 6 }}>{sorted.map(c => <div key={c.id} className={`conv ${c.id === conv.id ? "on" : ""}`}><button onClick={() => { setCid(c.id); setHist(false); }}>{c.title}</button><button aria-label="Delete chat" onClick={() => del(c.id)}><Icon name="trash" size={15} /></button></div>)}</div>;
  return <><PageHead title="Chat with Fundo AI" sub="Ask anything. Attach files, create images, read answers aloud. Maths is shown with proper notation." />
    <div className="chat-wrap">
      <aside className="chat-side glass"><Button full icon="plus" onClick={newChat}>New chat</Button><h5>History</h5>{List}</aside>
      <div className={`chat ${drag ? "drag" : ""}`} onDragOver={e => { e.preventDefault(); setDrag(true); }} onDragLeave={() => setDrag(false)} onDrop={e => { e.preventDefault(); setDrag(false); upload(e.dataTransfer.files); }}>
        <div className="chat-bar"><button className="icon-btn menu-btn2" onClick={() => setHist(true)} aria-label="History"><Icon name="history" size={18} /></button>
          <Tabs value={conv.mode} onChange={m => patch(conv.id, c => ({ ...c, mode: m }))} items={MODES.map(m => ({ id: m.id, label: m.label }))} />
          <span className="hint">{MODES.find(m => m.id === conv.mode)?.hint}</span><Button size="sm" variant="ghost" icon="plus" onClick={newChat}>New</Button></div>
        <div className="msgs">{view.map((m, i) => <div key={i} className={`msg ${m.role === "user" ? "u" : "a"}`} style={m.error ? { color: "var(--danger)" } : undefined}>
          {m.atts && <div className="att-row">{m.atts.map(a => <span key={a.id} className="att-chip">{a.thumb ? <img src={a.thumb} alt="" /> : <Icon name="file" size={15} />}{a.name}</span>)}</div>}
          {m.role === "user" ? m.content : <div dangerouslySetInnerHTML={{ __html: renderMarkdown(m.content) }} />}
          {m.images?.map(u => <a key={u} href={u} download="fundo-image.png"><img className="shot" src={u} alt="Generated" style={{ marginTop: 10, maxHeight: 360 }} /></a>)}
          {m.audio && <audio controls autoPlay src={m.audio} style={{ width: "100%", marginTop: 10 }} />}
          {m.role === "assistant" && conv.msgs.length > 0 && !m.error && <div className="msg-actions">
            <button className="mini" onClick={() => navigator.clipboard.writeText(m.content).then(() => toast("Copied"))}><Icon name="copy" size={14} />Copy</button>
            <button className="mini" onClick={() => speak(i)}><Icon name="speaker" size={14} />Listen</button>
            {i === conv.msgs.length - 1 && <button className="mini" onClick={regenerate}><Icon name="refresh" size={14} />Retry</button>}</div>}
          {m.role === "user" && i === conv.msgs.length - 2 + (busy ? 1 : 0) && !busy && <div className="msg-actions"><button className="mini" onClick={editLast}><Icon name="edit" size={14} />Edit</button></div>}
        </div>)}
          {busy && <div className="msg a think"><span className="orb" /><span className="shimmer-text">{imgMode ? "Creating your image…" : "Fundo AI is thinking…"}</span><button className="mini" onClick={() => { ctl.current?.abort(); setBusy(false); }}><Icon name="stop" size={13} />Stop</button></div>}<div ref={end} /></div>
        {conv.msgs.length === 0 && <div className="chips" style={{ margin: "0 0 10px" }}>{STARTERS.map(s => <button key={s} className="chip" onClick={() => send(s)}>{s}</button>)}</div>}
        {(pending.length > 0 || up > 0) && <div className="att-row" style={{ marginBottom: 8 }}>{pending.map(a => <span key={a.id} className="att-chip">{a.thumb ? <img src={a.thumb} alt="" /> : <Icon name="file" size={15} />}{a.name}<button aria-label="Remove" onClick={() => setPending(p => p.filter(x => x.id !== a.id))}>×</button></span>)}{up > 0 && <span className="att-chip"><span className="spin sm" style={{ borderColor: "rgba(47,91,255,.25)", borderTopColor: "var(--cobalt)" }} /> Uploading…</span>}</div>}
        <div className="composer">
          <label className="icon-btn" title="Attach files" style={{ cursor: "pointer", flex: "none" }}><Icon name="clip" size={18} /><input type="file" multiple accept={ACCEPT} hidden onChange={e => { upload(e.target.files); e.target.value = ""; }} /></label>
          <button className={`icon-btn ${imgMode ? "on" : ""}`} style={{ flex: "none" }} title="Create an image instead of text" aria-pressed={imgMode} onClick={() => setImgMode(!imgMode)}><Icon name="wand" size={18} /></button>
          <textarea ref={ta} rows={1} value={text} placeholder={imgMode ? "Describe the image to create…" : "Message Fundo AI…"} onChange={e => setText(e.target.value)} onPaste={onPaste} onKeyDown={e => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } }} />
          <Button onClick={() => send()} loading={busy} disabled={up > 0} icon="send" aria-label="Send">Send</Button></div>
        {drag && <div className="drop-ov">Drop files to attach</div>}
      </div></div>
    <Drawer open={hist} onClose={() => setHist(false)}><div className="drawer-h"><b style={{ fontFamily: "var(--display)", fontSize: "1.2rem" }}>Chats</b><button className="icon-btn" onClick={() => setHist(false)} aria-label="Close"><Icon name="close" size={18} /></button></div><Button full icon="plus" onClick={newChat}>New chat</Button><div style={{ marginTop: 12 }}>{List}</div></Drawer></>;
}
