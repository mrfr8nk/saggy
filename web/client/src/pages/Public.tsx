import { useState, type ReactNode } from "react";
import { BRAND, waLink } from "../lib/brand";
import { useApp } from "../lib/store";
import { usePath } from "../lib/router";
import { Icon } from "../ui/Icon";
import { ChatPhone, Logo, Mascot, Partners, WhatsAppPhone } from "../ui/Brand";
import { Arc, Button, Card, Drawer, Eyebrow, Reveal, ThemeBtn } from "../ui/kit";
import type { PlanInfo } from "../lib/types";

export function PublicLayout({ children }: { children: ReactNode }) {
  const { user } = useApp(); const path = usePath(); const [open, setOpen] = useState(false);
  const L = (to: string, t: string) => <a href={`${to}`} className={path === to ? "on" : ""} onClick={() => setOpen(false)}>{t}</a>;
  return <>
    <header className="nav"><div className="wrap">
      <Logo />
      <nav className="nav-links">{L("/", "Home")}{L("/features", "Features")}{L("/plans", "Plans")}{L("/about", "About")}{L("/help", "Help")}</nav>
      <div className="nav-cta">
        <ThemeBtn />
        {user ? <Button href="/app" size="sm">Open app</Button> : <><a className="btn ghost sm" href="/login">Log in</a><Button href="/signup" size="sm">Get started</Button></>}
        <button className="icon-btn burger menu-btn" onClick={() => setOpen(true)} aria-label="Open menu"><Icon name="menu" /></button>
      </div></div></header>
    <Drawer open={open} onClose={() => setOpen(false)} side="right">
      <div className="drawer-h"><Logo /><button className="icon-btn" onClick={() => setOpen(false)} aria-label="Close menu"><Icon name="close" size={18} /></button></div>
      {([["/", "home", "Home"], ["/features", "bolt", "Features"], ["/plans", "plans", "Plans"], ["/about", "users", "About"], ["/help", "shield", "Help"]] as const).map(([to, ic, t], i) => <a key={to} href={to} style={{ animationDelay: `${60 + i * 50}ms` }} className={`item ${path === to ? "on" : ""}`}><Icon name={ic} size={19} />{t}</a>)}
      <div className="foot">{user ? <Button href="/app" full icon="arrow">Open app</Button> : <><Button href="/signup" full icon="arrow">Get started free</Button><Button href="/login" variant="ghost" full>Log in</Button></>}<Button href={waLink()} variant="green" full icon="whatsapp">Chat on WhatsApp</Button></div>
    </Drawer>
    <div key={path} className="page">{children}</div>
    <Footer />
  </>;
}
function Footer() {
  const { cfg } = useApp();
  return <footer className="footer"><div className="wrap">
    <div className="cols">
      <div><Logo /><p style={{ margin: "14px 0", maxWidth: 320 }}>{BRAND.tagline}. Your all-in-one academic and creative AI assistant for Zimbabwe and beyond.</p><Button href={waLink()} icon="whatsapp" size="sm">Chat on WhatsApp</Button></div>
      <div><h4>Product</h4><ul><li><a href="/features">Features</a></li><li><a href="/plans">Plans</a></li><li><a href="/app/library">Library</a></li><li><a href="/signup">Create account</a></li></ul></div>
      <div><h4>Company</h4><ul><li><a href="/about">About</a></li><li><a href="/help">Help &amp; contact</a></li>{cfg.channel && <li><a href={cfg.channel} target="_blank" rel="noopener noreferrer">WhatsApp channel</a></li>}</ul></div>
      <div><h4>Legal</h4><ul><li><a href="/privacy">Privacy</a></li><li><a href="/terms">Terms</a></li><li><a href="/admin">Admin</a></li></ul></div>
    </div>
    <div className="foot-about"><div><h3>Fundo AI: your pocket tutor for ZIMSEC &amp; Cambridge</h3><p style={{ marginTop: 8 }}>Fundo AI turns any phone into a study partner. Ask questions, build revision notes, sit mock exams from real past papers, finish school projects and browse a growing library of papers and textbooks, from Primary to University. Built in Harare, for learners everywhere.</p>
        <div className="socials"><Button href={waLink()} variant="green" size="sm" icon="whatsapp">WhatsApp</Button><Button href="/signup" variant="ghost" size="sm" icon="arrow">Join free</Button></div></div>
      <div className="foot-pills">{["ZIMSEC", "Cambridge", "Primary", "O Level", "A Level", "University", "Mock exams", "Past papers", "Revision notes", "Projects", "Library", "Voice", "Images", "Code"].map(x => <span key={x}>{x}</span>)}</div></div>
    <div className="base"><span>© {new Date().getFullYear()} Fundo AI · {BRAND.site} · {BRAND.whatsappPretty}</span><span>Created by {cfg.creator} · Co-owner {cfg.partner} · Synapex Developers</span></div>
  </div><div className="foot-word" aria-hidden="true">FUNDO<span> AI</span></div></footer>;
}

const MARQUEE: [string, string][] = [["ZIMSEC", "shield"], ["Cambridge", "globe"], ["Primary", "book"], ["O Level", "mock"], ["A Level", "calc"], ["University", "users"], ["Past papers", "file"], ["Mock exams", "quiz"], ["School projects", "project"], ["Revision notes", "notebook"], ["Flash quizzes", "bolt"], ["Websites & bots", "code"], ["Images & posters", "image"], ["Voice replies", "voice"]];
const FEATURES: [string, string, string, string][] = [
  ["chat", "t1", "AI tutor chat", "Step-by-step answers in every subject, with proper maths. English, Shona and Ndebele."],
  ["project", "t2", "ZIMSEC projects", "All 6 stages of a school-based project, written for your level, with a poster."],
  ["notebook", "t4", "Revision notes", "Exam-focused notes as a clean PDF on any topic in seconds."],
  ["mock", "t3", "Mock exams", "Built from real past-paper questions, with a marking scheme."],
  ["quiz", "t5", "Flash quizzes", "Test yourself and see why each answer is right."],
  ["library", "t6", "Study library", "Syllabuses, past papers and textbooks, Primary to A Level."],
];
export const planLine = (n: number | null) => (n == null ? "Unlimited" : n.toLocaleString());

function Hero() {
  const move = (e: { currentTarget: HTMLElement; clientX: number; clientY: number }) => { const r = e.currentTarget.getBoundingClientRect(); e.currentTarget.style.setProperty("--px", String(((e.clientX - r.left) / r.width - .5) * 2)); e.currentTarget.style.setProperty("--py", String(((e.clientY - r.top) / r.height - .5) * 2)); };
  return <section className="hero"><div className="wrap">
    <div className="hero-top">
      <Reveal><Eyebrow>Fundo AI 2.0 · Upgraded. Smarter.</Eyebrow></Reveal>
      <Reveal delay={80}><h1>Study anytime. Create anything. <Arc>Build real.</Arc></h1></Reveal>
      <Reveal delay={160}><p className="lead">Your all-in-one academic and creative AI assistant. Revision notes, mock exams from real past papers, ZIMSEC projects, images, websites and more, on the web and on WhatsApp.</p></Reveal>
      <Reveal delay={240}><div className="hero-cta"><Button href="/signup" size="lg" icon="arrow">Start free</Button><Button href={waLink()} variant="green" size="lg" icon="whatsapp">Chat on WhatsApp</Button></div></Reveal>
      <Reveal delay={300}><div className="hero-meta"><span><Icon name="check" size={16} /> Free plan, no card</span><span><Icon name="check" size={16} /> ZIMSEC &amp; Cambridge</span><span><Icon name="check" size={16} /> Primary to University</span></div></Reveal>
    </div>
    <Reveal delay={200}><div className="hero-stage" onMouseMove={move}>
      <div className="glass glass-panel" />
      <Mascot size={400} />
      <div className="chip-float" style={{ top: "14%", left: "4%" }}><i className="t2"><Icon name="check" size={16} /></i>Mock exam ready</div>
      <div className="chip-float" style={{ top: "34%", right: "6%", animationDelay: "-2s" }}><i className="t4"><Icon name="notebook" size={16} /></i>Revision notes (PDF)</div>
      <div className="chip-float" style={{ bottom: "20%", left: "2%", animationDelay: "-4s" }}><i className="t3"><Icon name="project" size={16} /></i>6-stage project</div>
      <WhatsAppPhone />
      <Partners className="hero-partners" />
    </div></Reveal>
  </div></section>;
}
function Bento() {
  return <section className="sec"><div className="wrap">
    <Reveal><div className="sec-head"><Eyebrow>Everything in one place</Eyebrow><h2>One assistant. Every tool <Arc>you need.</Arc></h2><p>Study tools to learn faster and creative tools to build anything, all powered by the same engine as Fundo AI on WhatsApp.</p></div></Reveal>
    <div className="bento">
      <Reveal className="b4"><Card hover style={{ height: "100%" }}><div className="ico t1"><Icon name="chat" /></div><h3 className="big">AI tutor that shows its working</h3><p>Ask anything. Get clear steps, checked answers and notation that looks like your textbook.</p>
        <div className="qa"><b>You</b>Solve 2x² − 5x + 2 = 0<br /><b style={{ marginTop: 8 }}>Fundo AI</b>Factorise: (2x − 1)(x − 2) = 0, so x = ½ or x = 2 ✅</div></Card></Reveal>
      <Reveal className="b2" delay={80}><Card hover style={{ height: "100%" }}><div className="ico t2"><Icon name="project" /></div><h3>Full ZIMSEC projects</h3><p>6 stages, level-appropriate, with a poster. Ready to print.</p>
        <div className="mini-ui">{["Stage 1: Problem statement", "Stage 3: Research", "Stage 6: Evaluation"].map(s => <div className="row-l" key={s}><i><Icon name="check" size={12} /></i>{s}</div>)}</div></Card></Reveal>
      {FEATURES.slice(2).map((f, i) => <Reveal className="b3" key={f[2]} delay={i * 60}><Card hover style={{ height: "100%" }}><div className={`ico ${f[1]}`}><Icon name={f[0]} /></div><h3>{f[2]}</h3><p>{f[3]}</p></Card></Reveal>)}
      <Reveal className="b3"><Card hover style={{ height: "100%" }}><div className="ico t1"><Icon name="code" /></div><h3>Build websites, bots and dashboards</h3><p>Describe it and Fundo AI writes working code. Perfect for school IT projects and portfolios.</p></Card></Reveal>
      <Reveal className="b3" delay={60}><Card hover style={{ height: "100%" }}><div className="ico t3"><Icon name="image" /></div><h3>Images, posters and diagrams</h3><p>Flyers, diagrams and illustrations from a single description. Plus voice notes that explain topics out loud.</p></Card></Reveal>
    </div></div></section>;
}
const AUD: Record<string, { title: string; pts: string[]; subj: string[] }> = {
  Primary: { title: "Grade 1 to 7", pts: ["Simple explanations in plain language", "Quizzes, notes and library resources for each grade", "English, Shona and Ndebele"], subj: ["Mathematics", "English", "Shona", "Science & Tech", "Social Studies", "Heritage"] },
  "O Level": { title: "Form 1 to 4", pts: ["Mock exams from real ZIMSEC & Cambridge past papers", "Full school-based projects with a poster", "26 subjects with syllabus and marking schemes"], subj: ["Mathematics", "English", "Combined Science", "Geography", "History", "Accounts", "Commerce"] },
  "A Level": { title: "Form 5 to 6", pts: ["Deep worked solutions for Maths, Physics and Chemistry", "Exam-focused revision notebooks", "33 A Level subjects in the library"], subj: ["Pure Maths", "Physics", "Chemistry", "Biology", "Economics", "Literature"] },
  University: { title: "Degree level", pts: ["Explain hard concepts step by step", "Draft, outline and reference-check assignments", "Code, data and research help"], subj: ["Engineering", "Computer Science", "Medicine", "Law", "Business", "Education"] },
};
function Audience() {
  const [k, setK] = useState("O Level"); const a = AUD[k];
  return <section className="sec" style={{ background: "transparent" }}><div className="wrap">
    <Reveal><div className="sec-head"><Eyebrow>Made for every level</Eyebrow><h2>Pick your level, we handle <Arc>the rest</Arc></h2>
      <div className="seg">{Object.keys(AUD).map(x => <button key={x} className={k === x ? "on" : ""} onClick={() => setK(x)}>{x}</button>)}</div></div></Reveal>
    <Reveal><div className="aud"><div><h2 style={{ fontSize: "2rem" }}>{k}: {a.title}</h2><ul>{a.pts.map(p => <li key={p}><Icon name="check" size={18} /><span>{p}</span></li>)}</ul><Button href="/signup" icon="arrow">Start learning</Button></div>
      <div className="aud-card"><h3>Popular subjects</h3><p>Pick any. Fundo AI follows your syllabus.</p><div className="subj">{a.subj.map(s => <span key={s}>{s}</span>)}</div></div></div></Reveal>
  </div></section>;
}
function Stats() {
  const items: [string, string][] = [["5,000+", "Zimbabwean schools searchable"], ["6", "stages in every project PDF"], ["3", "levels: Primary, O and A Level"], ["24/7", "available on web & WhatsApp"]];
  return <section className="sec" style={{ paddingBlock: 50 }}><div className="wrap stats">{items.map((s, i) => <Reveal key={s[1]} delay={i * 70}><Card className="stat"><b className="grad-text">{s[0]}</b><span>{s[1]}</span></Card></Reveal>)}</div></section>;
}
function Steps() {
  return <section className="sec"><div className="wrap"><Reveal><div className="sec-head"><Eyebrow>How it works</Eyebrow><h2>From question to <Arc>top marks</Arc> in 3 steps</h2></div></Reveal>
    <div className="steps">{[["Create your free account", "Use your WhatsApp number, pick your level and your school."], ["Choose a tool", "Chat, make notes, a project or a mock exam, or browse the library."], ["Download and learn", "Get clean PDFs with real maths notation, ready to print or share."]].map((s, i) => <Reveal key={s[0]} delay={i * 90}><Card className="step"><h3>{s[0]}</h3><p style={{ marginTop: 6 }}>{s[1]}</p></Card></Reveal>)}</div></div></section>;
}
export function PlanCards({ action }: { action: (p: PlanInfo) => ReactNode }) {
  const { cfg } = useApp();
  return <div className="plans">{cfg.plans.map(p => <Reveal key={p.name}><Card className={`plan ${p.name === "BASIC" ? "pop" : ""}`} style={{ height: "100%" }}>{p.name === "BASIC" && <span className="pill">MOST POPULAR</span>}
    <h3>{p.name}</h3><div className="price">{p.price ? `$${p.price}` : "Free"}<small>{p.price ? " /month" : ""}</small></div>
    <ul>{(["chat", "image", "pdf", "mock", "voice"] as const).map(f => <li key={f}><Icon name="check" size={15} />{planLine(p.limits[f].n)} {{ chat: "chats", image: "images", pdf: "PDFs", mock: "mock exams", voice: "voice replies" }[f]} / {p.limits[f].per}</li>)}{p.credits > 0 && <li><Icon name="check" size={15} />{p.credits.toLocaleString()} credits</li>}{p.builder && <li><Icon name="check" size={15} />Website &amp; app builder</li>}</ul>
    {action(p)}</Card></Reveal>)}</div>;
}
const FAQ: [string, string][] = [
  ["Is Fundo AI free?", "Yes. The free plan gives you 25 chats, 3 images and 1 PDF every day. Paid plans add more and cost from $1 a month."],
  ["I already use Fundo AI on WhatsApp. Is it the same account?", "Yes. Send “weblink” to the bot on WhatsApp, then enter the 6-digit code when you sign up. Your plan and credits carry over."],
  ["How do I pay?", "Pay with EcoCash through Paynow, or send the money yourself and upload a screenshot. An admin approves it and your plan is activated."],
  ["Which exams does it cover?", "Both ZIMSEC and Cambridge (IGCSE, O Level and A Level), plus Primary and University help."],
  ["Where do the past-paper questions come from?", "From the Fundo AI library and question bank. When the bank has no question for a topic, the AI writes one and marks it clearly."],
  ["Can the AI be wrong?", "Yes. Always check important facts against your syllabus and teacher."],
];
export function Faq() { return <div className="faq">{FAQ.map(f => <details key={f[0]}><summary>{f[0]}</summary><p>{f[1]}</p></details>)}</div>; }
function WhatsAppSection() {
  return <section className="sec"><div className="wrap"><div className="wa">
    <Reveal><div><Eyebrow>Fundo AI on WhatsApp</Eyebrow><h2>Your tutor lives in <Arc>WhatsApp</Arc></h2>
      <p>No app to install. Send a message to <b>{BRAND.whatsappPretty}</b> and get notes, mock exams, projects and answers back in seconds, the same account as the website.</p>
      <ul>{["Ask any question, any subject, any level", "Get PDFs straight into your chat", "Send “weblink” to sign in on the website with the same plan"].map(x => <li key={x}><Icon name="check" size={18} /><span>{x}</span></li>)}</ul>
      <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}><Button href={waLink("Hi Fundo")} variant="green" size="lg" icon="whatsapp">Open WhatsApp chat</Button><Button href="/signup" variant="ghost" size="lg">Use the website</Button></div></div></Reveal>
    <Reveal delay={120}><ChatPhone /></Reveal></div></div></section>;
}
export function ShareBanner({ small = false }: { small?: boolean }) {
  return <div className={`promo ${small ? "sm" : ""}`}><div className="pi"><Icon name="upload" size={small ? 22 : 28} /></div>
    <div><h3>Got notes, past papers or textbooks? Share them.</h3><p style={{ color: "var(--muted)" }}>Upload what you have and help other students. Every 3 approved uploads earns you bonus credits, and your name goes on the resource.</p></div>
    <Button href="/app/library?upload=1" icon="upload">Upload a resource</Button></div>;
}
function ShareSection() { return <section className="sec" style={{ paddingBlock: 30 }}><div className="wrap"><Reveal><ShareBanner /></Reveal></div></section>; }
function CtaBand() {
  return <section className="sec" style={{ paddingTop: 20 }}><div className="wrap"><Reveal><div className="cta-band"><div><h2>Ready to level up your <span style={{ color: "var(--sun)" }}>academic game?</span></h2><p style={{ marginTop: 12 }}>Join free in a minute, or message Fundo AI right now on WhatsApp.</p></div>
    <div className="contact"><Button href="/signup" size="lg" icon="arrow">Create free account</Button><Button href={waLink()} variant="ghost" size="lg" icon="whatsapp">{BRAND.whatsappPretty}</Button><small style={{ opacity: .8 }}>Website: {BRAND.site}</small></div></div></Reveal></div></section>;
}
export function Landing() {
  return <PublicLayout>
    <Hero />
    <div className="marquee"><div className="marquee-t">{[...MARQUEE, ...MARQUEE].map((m, i) => <span key={i}><Icon name={m[1]} size={16} />{m[0]}</span>)}</div></div>
    <Bento /><Audience /><WhatsAppSection /><Steps /><Stats /><ShareSection />
    <section className="sec" id="plans"><div className="wrap"><Reveal><div className="sec-head"><Eyebrow>Plans</Eyebrow><h2>Simple plans, <Arc>student prices</Arc></h2><p>Start free. Upgrade with EcoCash when you need more.</p></div></Reveal>
      <PlanCards action={p => <Button href="/signup" variant={p.name === "BASIC" ? "primary" : "ghost"} full>{p.price ? `Choose ${p.name}` : "Start free"}</Button>} /></div></section>
    <section className="sec" style={{ paddingTop: 0 }}><div className="wrap"><Reveal><div className="sec-head"><Eyebrow>FAQ</Eyebrow><h2>Questions? <Arc>Answered.</Arc></h2></div></Reveal><Faq /></div></section>
    <CtaBand />
  </PublicLayout>;
}
export function Features() {
  return <PublicLayout><div className="wrap"><div className="page-hero"><Eyebrow>Features</Eyebrow><h1>Built for ZIMSEC &amp; <Arc>Cambridge</Arc></h1><p style={{ maxWidth: 560 }}>Study tools to learn faster. Creative tools to build anything.</p></div></div><Bento /><CtaBand /></PublicLayout>;
}
export function PlansPage() {
  const { user } = useApp();
  return <PublicLayout><div className="wrap"><div className="page-hero"><Eyebrow>Plans</Eyebrow><h1>Pick your <Arc>plan</Arc></h1><p>Pay with EcoCash (Paynow) or send a proof-of-payment screenshot for manual approval.</p></div>
    <PlanCards action={p => <Button href={user ? "/app/plans" : "/signup"} variant={p.name === "BASIC" ? "primary" : "ghost"} full>{p.price ? `Choose ${p.name}` : "Start free"}</Button>} /></div><CtaBand /></PublicLayout>;
}
export function About() {
  const { cfg } = useApp();
  return <PublicLayout><div className="wrap"><div className="page-hero"><Eyebrow>About</Eyebrow><h1>Built in <Arc>Harare</Arc>, for learners</h1></div>
    <div className="prose"><Mascot size={260} /><p>Fundo AI is an academic and creative assistant created by <b>{cfg.creator}</b> with co-owner <b>{cfg.partner}</b> at Synapex Developers. It started on WhatsApp and now lives on the web too, with the same plans, limits and library.</p><p>Our goal: make great study help affordable and easy for every Zimbabwean student, from Grade 1 to university.</p></div></div></PublicLayout>;
}
export function Help() { return <PublicLayout><div className="wrap"><div className="page-hero"><Eyebrow>Help</Eyebrow><h1>We've got <Arc>you</Arc></h1><p>Still stuck? <a href={waLink("I need help")} style={{ color: "var(--cobalt)", fontWeight: 700 }}>Message us on WhatsApp</a>.</p></div><Faq /></div></PublicLayout>; }
export const Privacy = () => <PublicLayout><div className="wrap"><div className="page-hero"><h1>Privacy</h1></div><div className="prose"><p>We store the details you give us (name, WhatsApp number, school, level) to run your account, plans and referrals. Passwords are stored hashed. Chats are sent to AI providers to produce answers, so do not share sensitive personal information in chats.</p><p>We never sell your data. Ask support to delete your account at any time.</p></div></div></PublicLayout>;
export const Terms = () => <PublicLayout><div className="wrap"><div className="page-hero"><h1>Terms</h1></div><div className="prose"><p>Fundo AI is a study aid and AI can make mistakes. Check important facts against your syllabus and teacher. Past-paper material belongs to its owners and is provided for study only.</p><p>Plans last 30 days. Do not abuse, resell or share your account. We may restrict accounts that break these rules.</p></div></div></PublicLayout>;
