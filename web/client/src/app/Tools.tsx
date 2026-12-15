import { useEffect, useRef, useState, type ReactNode } from "react";
import { api, ApiError, blobOf, runJob, saveFile } from "../lib/api";
import { renderMarkdown, stripMd } from "../lib/md";
import { navigate } from "../lib/router";
import { useApp } from "../lib/store";
import type { Job, QuizQ } from "../lib/types";
import { Icon } from "../ui/Icon";
import { Alert, Button, Card, Field, Select, Tabs } from "../ui/kit";
import { PageHead } from "./Shell";

/* ----- background-job runner used by image / project / notebook / mock / voice ----- */
export function JobRunner({ start, label, children }: { start: () => Promise<{ job: string }>; label: string; children?: ReactNode }) {
  const { refresh, toast } = useApp();
  const [busy, setBusy] = useState(false); const [msg, setMsg] = useState(""); const [err, setErr] = useState<ApiError | null>(null); const [job, setJob] = useState<Job | null>(null);
  const [media, setMedia] = useState<{ kind: string; url: string }[]>([]);
  const go = async () => {
    setBusy(true); setErr(null); setJob(null); setMedia([]); setMsg("Starting…");
    try {
      const j = await runJob(start, setMsg);
      const m: { kind: string; url: string }[] = [];
      for (const f of j.files) if (f.kind === "image" || f.kind === "audio") m.push({ kind: f.kind, url: URL.createObjectURL(await blobOf(`/api/jobs/${j.id}/file/${f.index}`)) });
      setMedia(m); setJob(j); refresh().catch(() => {});
    } catch (e) { setErr(e as ApiError); } finally { setBusy(false); }
  };
  return <div style={{ display: "grid", gap: 16 }}>{children}<div><Button onClick={go} loading={busy} size="lg" icon="bolt">{label}</Button></div>
    {busy && <div className="loader"><span className="spin" /><div><b className="shimmer-text">{msg}</b><p style={{ fontSize: ".85rem" }}>Big documents take 1–2 minutes. You can keep this page open.</p></div></div>}
    {err && <Alert>{err.message} {err.limit && <a href="/app/plans" style={{ fontWeight: 800, textDecoration: "underline" }}>See plans</a>}</Alert>}
    {job && <div className="result"><b>✅ Ready!</b>{job.text && <p style={{ color: "var(--ink)" }}>{job.text}</p>}
      {media.map(m => m.kind === "image" ? <img key={m.url} className="shot" src={m.url} alt="Generated" /> : <audio key={m.url} controls autoPlay src={m.url} style={{ width: "100%" }} />)}
      <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>{job.files.map(f => <span key={f.index} style={{ display: "contents" }}>
        <Button size="sm" icon="download" onClick={() => saveFile(`/api/jobs/${job.id}/file/${f.index}?dl=1`, f.name).catch(e => toast(e.message, "err"))}>{f.name}</Button>
        {f.kind === "pdf" && <Button size="sm" variant="ghost" icon="eye" onClick={() => saveFile(`/api/jobs/${job.id}/file/${f.index}`, f.name, true).catch(e => toast(e.message, "err"))}>Preview</Button>}</span>)}</div></div>}
  </div>;
}

/* ----- chat ----- */
interface Msg { role: "user" | "assistant"; content: string; error?: boolean }
let CHAT_MEMORY: Msg[] = [];
let VOICE_TEXT = "";
const Bubble = ({ m, onSpeak }: { m: Msg; onSpeak?: () => void }) => m.role === "user" ? <div className="msg u">{m.content}</div> :
  <div className="msg a" style={m.error ? { color: "var(--danger)" } : undefined}><div dangerouslySetInnerHTML={{ __html: renderMarkdown(m.content) }} />{onSpeak && !m.error && <div className="msg-actions"><button className="chip" onClick={onSpeak}>🔊 Read aloud</button><button className="chip" onClick={() => navigator.clipboard?.writeText(m.content)}>Copy</button></div>}</div>;
export function ChatPage() {
  const { user, refresh, toast } = useApp(); const [msgs, setMsgs] = useState<Msg[]>(CHAT_MEMORY); const [text, setText] = useState(""); const [busy, setBusy] = useState(false); const end = useRef<HTMLDivElement>(null);
  const hello: Msg = { role: "assistant", content: `Hi ${(user?.name || "there").split(" ")[0]}! I'm **Fundo AI**. Ask me anything, from homework to websites. 🚀` };
  const view = msgs.length ? msgs : [hello];
  useEffect(() => { CHAT_MEMORY = msgs; end.current?.scrollIntoView({ behavior: "smooth" }); }, [msgs, busy]);
  const send = async (t = text) => {
    t = t.trim(); if (!t || busy) return; setText(""); const next: Msg[] = [...msgs, { role: "user", content: t }]; setMsgs(next); setBusy(true);
    try { const d = await api<{ reply: string; notice: string }>("/api/chat", { body: { messages: next.filter(m => !m.error).slice(-14) } }); setMsgs([...next, { role: "assistant", content: d.reply }]); if (d.notice) toast(d.notice); refresh().catch(() => {}); }
    catch (e) { setMsgs([...next, { role: "assistant", content: (e as ApiError).message, error: true }]); }
    setBusy(false);
  };
  return <><PageHead title="Chat with Fundo AI" sub="Ask any question. Maths is shown with proper notation." />
    <div className="chat"><div className="msgs">{view.map((m, i) => <Bubble key={i} m={m} onSpeak={m.role === "assistant" && i > 0 ? () => { VOICE_TEXT = m.content; navigate("/app/voice"); } : undefined} />)}
      {busy && <div className="msg a think"><span className="orb" /><span className="shimmer-text">Fundo AI is thinking…</span></div>}<div ref={end} /></div>
      {msgs.length === 0 && <div className="chips" style={{ marginBottom: 10 }}>{["Explain Newton's laws simply", "Solve 2x² − 5x + 2 = 0", "Summarise photosynthesis for Form 2", "Tips for ZIMSEC Maths Paper 2"].map(c => <button key={c} className="chip" onClick={() => send(c)}>{c}</button>)}</div>}
      <div className="composer"><textarea rows={1} value={text} placeholder="Message Fundo AI…" onChange={e => setText(e.target.value)} onKeyDown={e => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } }} /><Button onClick={() => send()} disabled={busy} icon="send">Send</Button></div></div></>;
}

/* ----- simple generators ----- */
export function ImagePage() {
  const [p, setP] = useState("");
  return <><PageHead title="Generate images" sub="Describe a diagram, poster, flyer or illustration." />
    <Card><JobRunner label="Generate" start={() => api("/api/image", { body: { prompt: p } })}><Field label="What should I draw?"><textarea rows={3} value={p} onChange={e => setP(e.target.value)} placeholder="A colourful diagram of the water cycle for Grade 5" /></Field></JobRunner></Card></>;
}
export function ProjectPage() {
  const { user, cfg } = useApp(); const [s, setS] = useState(""); const [t, setT] = useState(""); const grades = (cfg.levels.find(l => l.key === user?.level_type) ?? cfg.levels[1])?.grades ?? []; const [g, setG] = useState(user?.grade || "");
  return <><PageHead title="ZIMSEC project PDF" sub="A full school-based project in 6 stages, written for your level, with a poster." />
    <Card><JobRunner label="Create project PDF" start={() => api("/api/project", { body: { subject: s, topic: t, grade: g } })}>
      <div className="row"><Field label="Subject"><input value={s} onChange={e => setS(e.target.value)} placeholder="Geography, Agriculture, Maths…" /></Field><Field label="Topic (optional)"><input value={t} onChange={e => setT(e.target.value)} placeholder="Soil erosion in my community" /></Field></div>
      <Field label="Grade / Form"><Select value={g} onChange={setG} options={grades} /></Field></JobRunner></Card></>;
}
export function NotebookPage() {
  const [s, setS] = useState(""); const [t, setT] = useState(""); const [b, setB] = useState("ZIMSEC");
  return <><PageHead title="AI Notebook" sub="Exam-focused revision notes as a PDF with worked examples and exam tips." />
    <Card><JobRunner label="Create notes" start={() => api("/api/notebook", { body: { subject: s, topic: t, board: b } })}>
      <div className="row"><Field label="Subject"><input value={s} onChange={e => setS(e.target.value)} placeholder="Physics" /></Field><Field label="Topic"><input value={t} onChange={e => setT(e.target.value)} placeholder="Electric circuits" /></Field></div>
      <Field label="Exam board"><Select value={b} onChange={setB} options={["ZIMSEC", "Cambridge"]} /></Field></JobRunner></Card></>;
}
export function VoicePage() {
  const [t, setT] = useState(() => { const v = stripMd(VOICE_TEXT); VOICE_TEXT = ""; return v; });
  return <><PageHead title="Voice reply" sub="Paste any text (or an answer from chat) and Fundo AI reads it out." />
    <Card><JobRunner label="Read it to me" start={() => api("/api/speak", { body: { text: t } })}><Field label="Text to read"><textarea rows={6} value={t} onChange={e => setT(e.target.value)} placeholder="Paste text here…" /></Field></JobRunner></Card></>;
}

/* ----- mock exams ----- */
interface ExOpts { boards: string[]; levels: Record<string, string[]> }
export function MockPage() {
  const [mode, setMode] = useState<"guided" | "free">("guided"); const [o, setO] = useState<ExOpts>({ boards: ["ZIMSEC"], levels: { ZIMSEC: ["O-Level"] } });
  const [board, setBoard] = useState("ZIMSEC"); const [level, setLevel] = useState(""); const [subjects, setSubjects] = useState<string[]>([]); const [banked, setBanked] = useState<Record<string, number>>({});
  const [subject, setSubject] = useState(""); const [papers, setPapers] = useState<string[]>([]); const [paper, setPaper] = useState(""); const [topics, setTopics] = useState(""); const [marks, setMarks] = useState(""); const [req, setReq] = useState("");
  useEffect(() => { api<ExOpts>("/api/exams/options").then(d => { setO(d); setBoard(d.boards[0]); }).catch(() => {}); }, []);
  useEffect(() => { const l = o.levels[board] ?? []; setLevel(l[0] ?? ""); }, [board, o]);
  useEffect(() => { if (!level) return; api<{ subjects: string[]; banked: Record<string, number> }>(`/api/exams/options?board=${board}&level=${level}`).then(d => { setSubjects(d.subjects); setBanked(d.banked || {}); setSubject(d.subjects[0] ?? ""); }).catch(() => {}); }, [board, level]);
  useEffect(() => { if (!subject) return; api<{ papers: { name: string }[] }>(`/api/exams/papers?board=${board}&level=${level}&subject=${encodeURIComponent(subject)}`).then(d => { setPapers(d.papers.map(p => p.name)); setPaper(d.papers[0]?.name ?? ""); }).catch(() => setPapers([])); }, [subject, board, level]);
  return <><PageHead title="Mock exams" sub="Built from real past-paper questions in our bank (AI fills any gap), with a marking scheme." />
    <Card><div style={{ marginBottom: 16 }}><Tabs value={mode} onChange={setMode} items={[{ id: "guided", label: "Guided" }, { id: "free", label: "Describe it" }]} /></div>
      {mode === "guided" ? <JobRunner label="Build exam + marking scheme" start={() => api("/api/mock", { body: { board, level, subject, paper, topics, marks: Number(marks) || 0 } })}>
        <div className="row"><Field label="Board"><Select value={board} onChange={setBoard} options={o.boards} /></Field><Field label="Level"><Select value={level} onChange={setLevel} options={o.levels[board] ?? []} /></Field></div>
        <div className="row"><Field label="Subject"><Select value={subject} onChange={setSubject} options={subjects.map(s => ({ value: s, label: banked[s] ? `${s} ✅ ${banked[s]} real Qs` : s }))} /></Field><Field label="Paper"><Select value={paper} onChange={setPaper} options={papers.length ? papers : ["Paper 1"]} /></Field></div>
        <div className="row"><Field label="Topics (optional, comma separated)"><input value={topics} onChange={e => setTopics(e.target.value)} placeholder="algebra, graphs" /></Field><Field label="Total marks (optional)"><input type="number" min={10} max={100} value={marks} onChange={e => setMarks(e.target.value)} /></Field></div></JobRunner>
        : <JobRunner label="Build it" start={() => api("/api/mock", { body: { request: req } })}><Field label="Tell me what you want"><textarea rows={3} value={req} onChange={e => setReq(e.target.value)} placeholder="Maths paper 1 on algebra and graphs, 50 marks" /></Field></JobRunner>}</Card></>;
}

/* ----- quiz ----- */
export function QuizPage() {
  const { refresh } = useApp(); const [s, setS] = useState(""); const [t, setT] = useState(""); const [qs, setQs] = useState<QuizQ[]>([]); const [pick, setPick] = useState<Record<number, number>>({}); const [busy, setBusy] = useState(false); const [err, setErr] = useState("");
  const start = async () => { setBusy(true); setErr(""); setQs([]); setPick({}); try { setQs((await api<{ questions: QuizQ[] }>("/api/quiz", { body: { subject: s, topic: t, n: 5 } })).questions); refresh().catch(() => {}); } catch (e) { setErr((e as ApiError).message); } setBusy(false); };
  const score = qs.filter((q, i) => pick[i] === q.answer).length, done = Object.keys(pick).length === qs.length && qs.length > 0;
  const html = (x: string) => ({ __html: renderMarkdown(x) });
  return <><PageHead title="Flash quiz" sub="Five quick questions with explanations." />
    <Card><div className="row"><Field label="Subject"><input value={s} onChange={e => setS(e.target.value)} placeholder="Biology" /></Field><Field label="Topic (optional)"><input value={t} onChange={e => setT(e.target.value)} placeholder="Cell structure" /></Field></div><Button onClick={start} loading={busy} size="lg" icon="bolt">Start quiz</Button>{err && <Alert>{err}</Alert>}</Card>
    {qs.map((q, i) => <div className="quiz-q" key={i}><b dangerouslySetInnerHTML={html(`${i + 1}. ${q.question}`)} />
      {q.options.map((o, j) => <button key={j} className={`opt ${pick[i] !== undefined ? (j === q.answer ? "good" : pick[i] === j ? "bad" : "") : ""}`} disabled={pick[i] !== undefined} onClick={() => setPick({ ...pick, [i]: j })} dangerouslySetInnerHTML={html(o)} />)}
      {pick[i] !== undefined && <p style={{ marginTop: 10, fontSize: ".9rem" }} dangerouslySetInnerHTML={html(q.explanation)} />}</div>)}
    {done && <div className="result"><b style={{ fontSize: "1.2rem" }}>Score: {score}/{qs.length} {score === qs.length ? "🏆 Perfect!" : score >= 3 ? "👏 Nice work!" : "💪 Keep practising!"}</b></div>}</>;
}
