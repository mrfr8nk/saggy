import { useCallback, useEffect, useRef, useState } from "react";
import { queryParam } from "../lib/router";
import { api, ApiError, saveFile } from "../lib/api";
import { useApp } from "../lib/store";
import type { Level, Material } from "../lib/types";
import { Icon } from "../ui/Icon";
import { Alert, Button, Card, Empty, Field, Modal, Select, Skeleton } from "../ui/kit";
import { PageHead } from "./Shell";

interface Meta { categories: Record<string, string>; levels: Level[]; counts: Record<string, number> }
const CAT_ICON: Record<string, [string, string]> = { syllabus: ["book", "t1"], paper: ["project", "t2"], marking: ["check", "t3"], textbook: ["library", "t4"], notes: ["notebook", "t5"] };

function Row({ m, n }: { m: Material; n: number }) {
  const { toast } = useApp();
  const dl = (view: boolean) => saveFile(`/api/library/download/${m.id}${view ? "?view=1" : ""}`, `${m.title}.pdf`, view).catch(e => toast((e as ApiError).message, "err"));
  return <div className="li"><div className="n">{n}</div><div className="t">{m.title}<small>{[m.subject, m.year, m.paper, m.grade].filter(Boolean).join(" · ")}</small></div>
    <Button size="sm" variant="ghost" icon="eye" onClick={() => dl(true)}>View</Button><Button size="sm" icon="download" onClick={() => dl(false)} aria-label="Download" /></div>;
}
function Upload({ meta, open, onClose }: { meta: Meta; open: boolean; onClose: () => void }) {
  const { toast } = useApp(); const file = useRef<HTMLInputElement>(null);
  const [f, setF] = useState({ category: "paper", title: "", subject: "", level: "olevel", year: "" }); const [busy, setBusy] = useState(false); const [err, setErr] = useState("");
  const send = async () => { const x = file.current?.files?.[0]; if (!x) { setErr("Choose a file first."); return; } setBusy(true); setErr("");
    const fd = new FormData(); fd.append("file", x); Object.entries(f).forEach(([k, v]) => fd.append(k, v));
    try { toast((await api<{ message: string }>("/api/library/upload", { form: fd })).message); onClose(); } catch (e) { setErr((e as ApiError).message); } setBusy(false); };
  return <Modal open={open} onClose={onClose} title="Share a resource">
    <Field label="File (PDF, DOCX or image, max 25 MB)"><input type="file" ref={file} /></Field>
    <div className="row"><Field label="Type"><Select value={f.category} onChange={v => setF({ ...f, category: v })} options={Object.entries(meta.categories).map(([k, v]) => ({ value: k, label: v }))} /></Field><Field label="Level"><Select value={f.level} onChange={v => setF({ ...f, level: v })} options={meta.levels.map(l => ({ value: l.key, label: l.label }))} /></Field></div>
    <div className="row"><Field label="Title"><input value={f.title} onChange={e => setF({ ...f, title: e.target.value })} placeholder="November 2022 P1" /></Field><Field label="Subject"><input value={f.subject} onChange={e => setF({ ...f, subject: e.target.value })} /></Field></div>
    <Field label="Year"><input value={f.year} maxLength={4} onChange={e => setF({ ...f, year: e.target.value })} /></Field>{err && <Alert>{err}</Alert>}
    <Button onClick={send} loading={busy} full>Send for review</Button><p style={{ fontSize: ".82rem", marginTop: 10 }}>Every 3 approved uploads earns you bonus credits.</p></Modal>;
}
export function LibraryPage() {
  const { toast } = useApp(); const [meta, setMeta] = useState<Meta | null>(null);
  const [cat, setCat] = useState(""); const [lvl, setLvl] = useState(""); const [grade, setGrade] = useState<string | null>(null); const [subj, setSubj] = useState("");
  const [subjects, setSubjects] = useState<{ name: string; has: boolean }[]>([]); const [items, setItems] = useState<Material[] | null>(null);
  const [q, setQ] = useState(""); const [hits, setHits] = useState<Material[] | null>(null); const [up, setUp] = useState(queryParam("upload") === "1");
  useEffect(() => { api<Meta>("/api/library/meta").then(setMeta).catch(e => toast(e.message, "err")); }, [toast]);
  const level = meta?.levels.find(l => l.key === lvl);
  const skipGrade = !!level && level.grades.length <= 2;
  useEffect(() => { if (cat && lvl && (grade !== null || skipGrade) && !subj) api<{ subjects: { name: string; has: boolean }[] }>(`/api/library/subjects?category=${cat}&level=${lvl}&grade=${encodeURIComponent(grade || "")}`).then(d => setSubjects(d.subjects)).catch(() => setSubjects([])); }, [cat, lvl, grade, skipGrade, subj]);
  useEffect(() => { if (!subj) { setItems(null); return; } setItems(null); api<{ items: Material[] }>(`/api/library/list?category=${cat}&level=${lvl}&grade=${encodeURIComponent(grade || "")}&subject=${encodeURIComponent(subj)}`).then(d => setItems(d.items)).catch(() => setItems([])); }, [subj, cat, lvl, grade]);
  useEffect(() => { if (q.trim().length < 2) { setHits(null); return; } const t = setTimeout(() => api<{ items: Material[] }>(`/api/library/search?q=${encodeURIComponent(q)}`).then(d => setHits(d.items)).catch(() => setHits([])), 300); return () => clearTimeout(t); }, [q]);
  const request = useCallback(async (text: string) => { try { toast((await api<{ message: string }>("/api/library/request", { body: { text } })).message); } catch (e) { toast((e as ApiError).message, "err"); } }, [toast]);
  const reset = (to: number) => { if (to < 3) setSubj(""); if (to < 3) setGrade(null); if (to < 2) setLvl(""); if (to < 1) setCat(""); };
  if (!meta) return <><PageHead title="Study library" /><Skeleton h={120} /></>;
  return <><PageHead title="Study library" sub="Syllabuses, past papers, marking schemes and textbooks, Primary to A Level." />
    <div className="crumbs"><button onClick={() => reset(0)}>Library</button>{cat && <><Icon name="chevron" size={14} /><button onClick={() => reset(1)}>{meta.categories[cat]}</button></>}{level && <><Icon name="chevron" size={14} /><button onClick={() => reset(2)}>{level.label}</button></>}{grade && <><Icon name="chevron" size={14} /><button onClick={() => reset(3)}>{grade}</button></>}{subj && <><Icon name="chevron" size={14} /><b>{subj}</b></>}</div>
    {!cat && <>
      <Field label="Search"><input value={q} onChange={e => setQ(e.target.value)} placeholder="🔎 e.g. 2022 maths paper 1" /></Field>
      {hits && (hits.length ? <div className="list">{hits.map((m, i) => <Row key={m.id} m={m} n={i + 1} />)}</div> : <Alert kind="info">No match. <button className="chip" onClick={() => request(q)}>Request “{q}”</button></Alert>)}
      <div className="tool-grid">{Object.entries(meta.categories).map(([k, v]) => <Card hover key={k} className="tool"><div onClick={() => setCat(k)}><div className={`ico ${CAT_ICON[k]?.[1] ?? "t1"}`}><Icon name={CAT_ICON[k]?.[0] ?? "book"} /></div><h3>{v}</h3><p>{meta.counts?.[k] ? `${meta.counts[k]} files` : "Browse"}</p></div></Card>)}</div>
      <Card style={{ display: "flex", gap: 14, alignItems: "center", justifyContent: "space-between", flexWrap: "wrap" }}><div><b>Share a resource</b><p style={{ fontSize: ".9rem" }}>Upload a paper or notes. Every 3 approved uploads earns bonus credits.</p></div><Button variant="soft" icon="upload" onClick={() => setUp(true)}>Upload</Button></Card></>}
    {cat && !lvl && <div className="tool-grid">{meta.levels.map((l, i) => <Card hover key={l.key} className="tool"><div onClick={() => { setLvl(l.key); setGrade(l.grades.length <= 2 ? "" : null); }}><div className={`ico t${i + 1}`}><Icon name="mock" /></div><h3>{l.label}</h3></div></Card>)}</div>}
    {cat && lvl && grade === null && !skipGrade && level && <div className="chips"><button className="chip on" onClick={() => setGrade("")}>All forms / grades</button>{level.grades.map(g => <button key={g} className="chip" onClick={() => setGrade(g)}>{g}</button>)}</div>}
    {cat && lvl && (grade !== null || skipGrade) && !subj && <><p>✅ means there are files. Tap any subject; if it has none yet you can request it.</p><div className="chips">{subjects.map(s => <button key={s.name} className="chip" onClick={() => setSubj(s.name)}>{s.has ? "✅ " : ""}{s.name}</button>)}</div></>}
    {subj && (items === null ? <Skeleton h={180} /> : items.length ? <div className="list">{items.map((m, i) => <Row key={m.id} m={m} n={i + 1} />)}</div> : <Empty icon="library" title={`No ${subj} files yet`}><Button size="sm" onClick={() => request(`${cat} / ${lvl} ${grade || ""} / ${subj}`)}>Request it</Button></Empty>)}
    <Upload meta={meta} open={up} onClose={() => setUp(false)} /></>;
}
