import { useEffect, useRef, useState } from "react";
import { api, ApiError } from "../lib/api";
import { handoff } from "../lib/handoff";
import { renderMarkdown } from "../lib/md";
import { useApp } from "../lib/store";
import { Icon } from "../ui/Icon";
import { Alert, Button, Card, Field, Select, Tabs } from "../ui/kit";
import { PageHead } from "./Shell";
import { JobRunner } from "./Tools";

interface Mdl { id: string; name: string }
/** live model list from the server (which asks Caimex); empty when the media engine isn't configured */
function useModels(kind: string) {
  const [models, setModels] = useState<Mdl[]>([]); const [err, setErr] = useState("");
  useEffect(() => { let on = true; api<{ models: Mdl[]; error?: string }>(`/api/ai/models?kind=${kind}`).then(d => { if (on) { setModels(d.models); setErr(d.models.length ? "" : d.error || ""); } }).catch(() => {}); return () => { on = false; }; }, [kind]);
  return { models, err };
}
const ModelField = ({ label = "Model", models, value, onChange, auto = "Auto (recommended)" }: { label?: string; models: Mdl[]; value: string; onChange: (v: string) => void; auto?: string }) =>
  <Field label={label}><Select value={value} onChange={onChange} options={[{ value: "", label: auto }, ...models.map(m => ({ value: m.id, label: m.name }))]} /></Field>;

/** file picker with live preview (and a microphone recorder for audio) */
function FilePick({ accept, onFile, file, record = false, label }: { accept: string; onFile: (f: File | null) => void; file: File | null; record?: boolean; label: string }) {
  const [rec, setRec] = useState<MediaRecorder | null>(null); const [url, setUrl] = useState("");
  useEffect(() => { if (!file) { setUrl(""); return; } const u = URL.createObjectURL(file); setUrl(u); return () => URL.revokeObjectURL(u); }, [file]);
  const start = async () => {
    try {
      const st = await navigator.mediaDevices.getUserMedia({ audio: true }); const mr = new MediaRecorder(st); const parts: Blob[] = [];
      mr.ondataavailable = e => parts.push(e.data); mr.onstop = () => { st.getTracks().forEach(t => t.stop()); const type = mr.mimeType || "audio/webm"; onFile(new File(parts, `recording.${type.includes("mp4") ? "m4a" : "webm"}`, { type })); setRec(null); };
      mr.start(); setRec(mr);
    } catch { alert("Microphone access was blocked. Allow it in your browser, or upload a file instead."); }
  };
  return <Field label={label}><div style={{ display: "grid", gap: 10 }}>
    <div style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center" }}>
      <input type="file" accept={accept} onChange={e => onFile(e.target.files?.[0] ?? null)} style={{ flex: 1, minWidth: 200 }} />
      {record && (rec ? <Button variant="danger" size="sm" icon="stop" onClick={() => rec.stop()}>Stop recording</Button> : <Button variant="ghost" size="sm" icon="mic" onClick={start}>Record</Button>)}</div>
    {file && url && (file.type.startsWith("image/") ? <img src={url} alt="Selected" className="shot" style={{ maxHeight: 240, justifySelf: "start" }} /> : <audio controls src={url} style={{ width: "100%" }} />)}</div></Field>;
}
const NotReady = ({ err }: { err: string }) => err ? <Alert kind="info">{/CAIMEX|switched on/.test(err) ? "The premium media engine is not enabled yet. Images and voice use the built-in engine; the other tools need it switched on by the admin." : err}</Alert> : null;
const form = (o: Record<string, string | File | null | undefined>) => { const f = new FormData(); for (const [k, v] of Object.entries(o)) if (v) f.append(k, v); return f; };

/* ======================================================= IMAGES */
export function ImagePage() {
  const [tab, setTab] = useState<"gen" | "edit" | "see">("gen"); const { models, err } = useModels("image"); const { toast } = useApp();
  const [prompt, setPrompt] = useState(""); const [model, setModel] = useState(""); const [size, setSize] = useState(""); const [n, setN] = useState("1");
  const [src, setSrc] = useState<File | null>(null); const [mask, setMask] = useState<File | null>(null); const [refs, setRefs] = useState<File[]>([]);
  const [ask, setAsk] = useState(""); const [answer, setAnswer] = useState(""); const [busy, setBusy] = useState(false);
  const analyse = async () => {
    if (!src) return toast("Choose an image first.", "err"); setBusy(true); setAnswer("");
    try { const d = await api<{ text: string }>("/api/ai/images/understand", { form: form({ image: src, question: ask }) }); setAnswer(d.text); } catch (e) { toast((e as ApiError).message, "err"); } finally { setBusy(false); }
  };
  return <><PageHead title="Image studio" sub="Create images, edit your own pictures, or have Fundo AI explain a photo of your homework." />
    <Card><div style={{ marginBottom: 16 }}><Tabs value={tab} onChange={setTab} items={[{ id: "gen", label: "Create" }, { id: "edit", label: "Edit" }, { id: "see", label: "Understand" }]} /></div>
      {tab === "gen" && <JobRunner label="Create image" start={() => api("/api/ai/images/generate", { body: { prompt, model, size, n: Number(n) } })}>
        <Field label="Describe the image"><textarea rows={3} value={prompt} onChange={e => setPrompt(e.target.value)} placeholder="A clear labelled diagram of the water cycle for Form 2 Geography, bright colours" /></Field>
        <NotReady err={err} />
        <div className="row"><ModelField models={models} value={model} onChange={setModel} /><Field label="Size"><Select value={size} onChange={setSize} options={[{ value: "", label: "Default" }, { value: "1024x1024", label: "Square 1024" }, { value: "1536x1024", label: "Landscape" }, { value: "1024x1536", label: "Portrait" }]} /></Field></div>
        <Field label="How many?"><Select value={n} onChange={setN} options={["1", "2", "3", "4"]} /></Field></JobRunner>}
      {tab === "edit" && <JobRunner label="Edit image" start={() => { if (!src) throw new ApiError("Choose the image to edit.", 400); const f = form({ prompt, model, size, image: src, mask }); refs.slice(0, 3).forEach((r, i) => f.append(`ref${i}`, r)); return api("/api/ai/images/edit", { form: f }); }}>
        <FilePick label="Picture to edit" accept="image/png,image/jpeg,image/webp" file={src} onFile={setSrc} />
        <Field label="What should change?"><textarea rows={2} value={prompt} onChange={e => setPrompt(e.target.value)} placeholder="Remove the background and make it a clean white poster" /></Field>
        <NotReady err={err} />
        <div className="row"><ModelField models={models} value={model} onChange={setModel} auto="Choose a model that supports edits" /><Field label="Size"><Select value={size} onChange={setSize} options={[{ value: "", label: "Same as source" }, { value: "1024x1024", label: "Square 1024" }, { value: "1536x1024", label: "Landscape" }, { value: "1024x1536", label: "Portrait" }]} /></Field></div>
        <details><summary style={{ cursor: "pointer", fontWeight: 650 }}>Optional: mask and reference pictures</summary><div style={{ display: "grid", gap: 10, marginTop: 10 }}>
          <FilePick label="Mask (PNG, opaque areas are repainted)" accept="image/png" file={mask} onFile={setMask} />
          <Field label="Reference images (up to 3)"><input type="file" multiple accept="image/png,image/jpeg,image/webp" onChange={e => setRefs((Array.from(e.target.files ?? []) as File[]).slice(0, 3))} /></Field></div></details></JobRunner>}
      {tab === "see" && <div style={{ display: "grid", gap: 16 }}>
        <FilePick label="Photo, diagram, question paper or notes" accept="image/png,image/jpeg,image/webp,image/gif" file={src} onFile={setSrc} />
        <Field label="What do you want to know? (optional)"><input value={ask} onChange={e => setAsk(e.target.value)} placeholder="Solve question 3 step by step" /></Field>
        <div><Button onClick={analyse} loading={busy} size="lg" icon="eye">Analyse image</Button></div>
        {busy && <div className="loader"><span className="spin" /><b className="shimmer-text">Reading your image…</b></div>}
        {answer && <div className="result"><div dangerouslySetInnerHTML={{ __html: renderMarkdown(answer) }} /></div>}</div>}
    </Card></>;
}

/* ======================================================= AUDIO */
const LANGS = ["Shona", "Ndebele", "English", "French", "Portuguese", "Swahili", "Zulu", "Afrikaans", "Spanish", "Arabic", "Chinese"];
export function AudioPage() {
  const [tab, setTab] = useState<"tts" | "stt" | "music" | "dub" | "call">("tts"); const { toast } = useApp();
  const tts = useModels("tts"), stt = useModels("stt"), mus = useModels("music");
  const [text, setText] = useState(() => { const v = handoff.voiceText; handoff.voiceText = ""; return v; });
  const [tm, setTm] = useState(""); const [voice, setVoice] = useState(""); const [voices, setVoices] = useState<{ id: string; name: string; language: string }[]>([]);
  const [lang, setLang] = useState(""); const [ins, setIns] = useState("");
  useEffect(() => { setVoice(""); const m = tm || tts.models[0]?.id; if (!m) { setVoices([]); return; } api<{ voices: typeof voices }>(`/api/ai/voices?model=${encodeURIComponent(m)}`).then(d => setVoices(d.voices)).catch(() => setVoices([])); }, [tm, tts.models]);
  const [file, setFile] = useState<File | null>(null); const [sm, setSm] = useState(""); const [slang, setSlang] = useState(""); const [out, setOut] = useState(""); const [busy, setBusy] = useState(false);
  const [mp, setMp] = useState(""); const [lyr, setLyr] = useState(""); const [inst, setInst] = useState(true); const [mm, setMm] = useState(""); const [fmt, setFmt] = useState("mp3"); const [imgs, setImgs] = useState<string[]>([]);
  const [target, setTarget] = useState("Shona"); const [crit, setCrit] = useState(""); const [call, setCall] = useState<Record<string, any> | null>(null);
  const pickImgs = async (fl: FileList | null) => { const arr = Array.from(fl ?? []).slice(0, 10); setImgs(await Promise.all(arr.map(f => new Promise<string>(r => { const fr = new FileReader(); fr.onload = () => r(String(fr.result)); fr.readAsDataURL(f); })))); };
  const run = async (path: string, f: FormData, after: (d: any) => void) => { setBusy(true); try { after(await api(path, { form: f })); } catch (e) { toast((e as ApiError).message, "err"); } finally { setBusy(false); } };
  const down = (t: string, name: string) => { const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([t], { type: "text/plain" })); a.download = name; a.click(); };
  const reqFile = () => { if (!file) throw new ApiError("Choose or record an audio file first.", 400); return file; };
  return <><PageHead title="Audio studio" sub="Read text aloud, transcribe lessons, make music, dub speech into Shona or Ndebele, and analyse calls." />
    <Card><div style={{ marginBottom: 16, overflowX: "auto" }}><Tabs value={tab} onChange={t => { setTab(t); setOut(""); setCall(null); }} items={[{ id: "tts", label: "Text to speech" }, { id: "stt", label: "Transcribe" }, { id: "music", label: "Music" }, { id: "dub", label: "Dub" }, { id: "call", label: "Call analysis" }]} /></div>
      {tab === "tts" && <JobRunner label="Read it to me" start={() => api("/api/ai/audio/speech", { body: { text, model: tm || "auto-tts", voice, language: lang, instructions: ins } })}>
        <Field label="Text to read"><textarea rows={6} value={text} onChange={e => setText(e.target.value)} placeholder="Paste notes or an answer from chat…" /></Field>
        <NotReady err={tts.err} />
        <div className="row"><ModelField models={tts.models} value={tm} onChange={setTm} auto="Auto voice engine" /><Field label="Voice"><Select value={voice} onChange={setVoice} options={[{ value: "", label: "Default" }, ...voices.map(v => ({ value: v.id, label: v.language ? `${v.name} · ${v.language}` : v.name }))]} /></Field></div>
        <div className="row"><Field label="Language (optional)"><input value={lang} onChange={e => setLang(e.target.value)} placeholder="en, sn, nd…" /></Field><Field label="Delivery (optional)"><input value={ins} onChange={e => setIns(e.target.value)} placeholder="Calm, slow, like a teacher" /></Field></div></JobRunner>}
      {tab === "stt" && <div style={{ display: "grid", gap: 16 }}>
        <FilePick label="Lesson, voice note or interview" accept="audio/*,video/mp4,video/webm" record file={file} onFile={setFile} /><NotReady err={stt.err} />
        <div className="row"><ModelField models={stt.models} value={sm} onChange={setSm} auto="Auto transcription" /><Field label="Language hint (optional)"><input value={slang} onChange={e => setSlang(e.target.value)} placeholder="en, sn…" /></Field></div>
        <div><Button size="lg" icon="mic" loading={busy} onClick={() => { try { run("/api/ai/audio/transcriptions", form({ file: reqFile(), model: sm || "auto-stt", language: slang }), d => setOut(d.text)); } catch (e) { toast((e as ApiError).message, "err"); } }}>Transcribe</Button></div>
        {busy && <div className="loader"><span className="spin" /><b className="shimmer-text">Listening…</b></div>}
        {out && <div className="result"><b>Transcript (you can edit it)</b><textarea rows={8} value={out} onChange={e => setOut(e.target.value)} />
          <div style={{ display: "flex", gap: 10 }}><Button size="sm" icon="copy" onClick={() => navigator.clipboard.writeText(out).then(() => toast("Copied"))}>Copy</Button><Button size="sm" variant="ghost" icon="download" onClick={() => down(out, "transcript.txt")}>Download .txt</Button></div></div>}</div>}
      {tab === "music" && <JobRunner label="Create track" start={() => api("/api/ai/audio/music", { body: { prompt: mp, lyrics: lyr, instrumental: inst, model: mm || "lyria-3.5", format: fmt, images: imgs } })}>
        <Field label="Describe the track"><textarea rows={3} value={mp} onChange={e => setMp(e.target.value)} placeholder="Upbeat afrobeat study jingle with marimba and horns" /></Field><NotReady err={mus.err} />
        <Field label="Lyrics (optional)"><textarea rows={3} value={lyr} onChange={e => setLyr(e.target.value)} placeholder="Leave empty to let the AI write them" /></Field>
        <div className="row"><ModelField models={mus.models} value={mm} onChange={setMm} auto="Default (lyria-3.5)" /><Field label="Format"><Select value={fmt} onChange={setFmt} options={["mp3", "wav"]} /></Field></div>
        <label style={{ display: "flex", gap: 10, alignItems: "center" }}><input type="checkbox" checked={inst} onChange={e => setInst(e.target.checked)} style={{ width: 20 }} /> Instrumental only (no vocals)</label>
        <Field label="Reference images (up to 10, optional)"><input type="file" multiple accept="image/*" onChange={e => pickImgs(e.target.files)} /></Field></JobRunner>}
      {tab === "dub" && <JobRunner label="Dub audio" start={() => { const f = form({ file: reqFile(), target_language: target }); return api("/api/ai/audio/dub", { form: f }); }}>
        <FilePick label="Speech to translate" accept="audio/*,video/mp4,video/webm" record file={file} onFile={setFile} />
        <Field label="Translate into"><Select value={target} onChange={setTarget} options={LANGS} /></Field>
        <Alert kind="info">The translated text appears below the player. Shona and Ndebele depend on what the voice model supports.</Alert></JobRunner>}
      {tab === "call" && <div style={{ display: "grid", gap: 16 }}>
        <FilePick label="Call recording" accept="audio/*,video/mp4,video/webm" record file={file} onFile={setFile} />
        <Field label="QA checks (one per line, optional)"><textarea rows={4} value={crit} onChange={e => setCrit(e.target.value)} placeholder={"Greeted the customer\nConfirmed the account number"} /></Field>
        <div><Button size="lg" icon="bolt" loading={busy} onClick={() => { try { run("/api/ai/audio/call-analysis", form({ file: reqFile(), criteria: crit }), d => setCall(d.result)); } catch (e) { toast((e as ApiError).message, "err"); } }}>Analyse call</Button></div>
        {busy && <div className="loader"><span className="spin" /><b className="shimmer-text">Analysing the call…</b></div>}
        {call && <CallResult r={call} />}</div>}
    </Card></>;
}

function CallResult({ r }: { r: Record<string, any> }) {
  const { summary, qa_overall, transcript, ...rest } = r;
  return <div className="result">
    {qa_overall !== undefined && <div className="kpi" style={{ justifySelf: "start" }}><b>{typeof qa_overall === "number" ? qa_overall : String(qa_overall)}</b><span>Overall quality score</span></div>}
    {summary && <div><b>Summary</b><p style={{ color: "var(--ink)" }}>{String(summary)}</p></div>}
    {transcript && <details><summary style={{ cursor: "pointer", fontWeight: 650 }}>Transcript</summary><p style={{ whiteSpace: "pre-wrap", color: "var(--ink)" }}>{typeof transcript === "string" ? transcript : JSON.stringify(transcript, null, 2)}</p></details>}
    {Object.keys(rest).length > 0 && <details open><summary style={{ cursor: "pointer", fontWeight: 650 }}>Details</summary><pre style={{ whiteSpace: "pre-wrap", fontSize: ".82rem", overflow: "auto" }}>{JSON.stringify(rest, null, 2)}</pre></details>}
  </div>;
}
