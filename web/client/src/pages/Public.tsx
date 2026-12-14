import { useState, type ReactNode } from "react";
import { BRAND, waLink } from "../lib/brand";
import { useApp } from "../lib/store";
import { usePath } from "../lib/router";
import { Icon } from "../ui/Icon";
import { Logo } from "../ui/Brand";
import { Button, Card, Eyebrow, Reveal } from "../ui/kit";
import type { PlanInfo } from "../lib/types";

export function PublicLayout({ children }: { children: ReactNode }) {
  const { user, theme, toggleTheme } = useApp(); const path = usePath(); const [open, setOpen] = useState(false);
  const L = (to: string, t: string) => <a href={`#${to}`} className={path === to ? "on" : ""} onClick={() => setOpen(false)}>{t}</a>;
  return <>
    <header className="nav"><div className="wrap">
      <Logo />
      <nav className={`nav-links ${open ? "open" : ""}`}>{L("/", "Home")}{L("/features", "Features")}{L("/plans", "Plans")}{L("/about", "About")}{L("/help", "Help")}</nav>
      <div className="nav-cta">
        <button className="icon-btn" onClick={toggleTheme} aria-label="Toggle dark mode"><Icon name={theme === "dark" ? "sun" : "moon"} size={18} /></button>
        {user ? <Button href="#/app" size="sm">Open app</Button> : <><a className="btn ghost sm" href="#/login">Log in</a><Button href="#/signup" size="sm">Get started</Button></>}
        <button className="icon-btn burger" onClick={() => setOpen(!open)} aria-label="Menu"><Icon name={open ? "close" : "menu"} /></button>
      </div></div></header>
    {children}
    <Footer />
  </>;
}
function Footer() {
  const { cfg } = useApp();
  return <footer className="footer"><div className="wrap">
    <div className="cols">
      <div>
        <Logo />
        <p className="brand-blurb">{BRAND.tagline}. Your all-in-one academic and creative AI assistant for Zimbabwe and beyond — on the web and on WhatsApp.</p>
        <div className="trust"><Icon name="star" size={15} style={{ color: "var(--coral-d)" }} /><span><b>4.6</b> · loved by learners</span></div>
        <div style={{ marginTop: 14 }}><Button href={waLink()} icon="whatsapp" size="sm">Chat on WhatsApp</Button></div>
      </div>
      <div><h4>Product</h4><ul><li><a href="#/features">Features</a></li><li><a href="#/plans">Plans</a></li><li><a href="#/app/library">Library</a></li><li><a href="#/signup">Create account</a></li></ul></div>
      <div><h4>Company</h4><ul><li><a href="#/about">About</a></li><li><a href="#/help">Help &amp; contact</a></li>{cfg.channel && <li><a href={cfg.channel} target="_blank" rel="noopener noreferrer">WhatsApp channel</a></li>}</ul></div>
      <div><h4>Legal</h4><ul><li><a href="#/privacy">Privacy</a></li><li><a href="#/terms">Terms</a></li><li><a href="#/admin">Admin</a></li></ul></div>
    </div>
    <div className="bottom">
      <span>© {new Date().getFullYear()} Fundo AI · {BRAND.site} · {BRAND.whatsappPretty}</span>
      <span>Created by {cfg.creator} · Co-owner {cfg.partner} · Synapex Developers</span>
    </div>
  </div></footer>;
}

/* ---------- data ---------- */
const MARQUEE = ["ZIMSEC", "Cambridge", "Primary", "O Level", "A Level", "University", "Past papers", "Mock exams", "School-based projects", "Revision notes", "Flash quizzes", "Websites & bots"];
const FEATURES: [string, string, string, string][] = [
  ["chat", "t1", "AI tutor chat", "Step-by-step answers in every subject, with proper maths. English, Shona and Ndebele."],
  ["project", "t2", "ZIMSEC projects", "All 6 stages of a school-based project, written for your level, with a poster."],
  ["notebook", "t4", "Revision notes", "Exam-focused notes as a clean PDF on any topic in seconds."],
  ["mock", "t3", "Mock exams", "Built from real past-paper questions, with a marking scheme."],
  ["quiz", "t5", "Flash quizzes", "Test yourself and see why each answer is right."],
  ["library", "t6", "Study library", "Syllabuses, past papers and textbooks, Primary to A Level."],
];
export const planLine = (n: number | null) => (n == null ? "Unlimited" : n.toLocaleString());

/* ---------- hero (liquid glass, phone mock, arc underline) ---------- */
function PhoneMock() {
  return <div className="phone float-y" aria-hidden>
    <div className="phone-body">
      <div className="phone-top"><span className="avatar">F</span><b>Fundo</b><span className="live">● online</span></div>
      <div className="msgs">
        <div className="msg in">Explain photosynthesis in simple terms 🌱</div>
        <div className="msg out">Plants turn sunlight + water + CO₂ into glucose and oxygen. The glucose is food; the oxygen goes into the air we breathe. 🌍</div>
        <div className="msg in">
          <div style={{ display: "flex", alignItems: "center", gap: 6, flexWrap: "wrap" }}>Revision notes — Biology · Grade 7
            <i style={{ display: "inline-flex", alignItems: "center", gap: 4, padding: 4, background: "var(--surface2)", border: "1px solid var(--line)", borderRadius: 8, fontSize: ".58rem" }}>📄 Biology.pdf</i>
            <i style={{ display: "inline-flex", alignItems: "center", gap: 4, padding: 4, background: "var(--surface2)", border: "1px solid var(--line)", borderRadius: 8, fontSize: ".58rem" }}>✏️ mock</i>
          </div>
        </div>
        <div className="msg out typing"><i /><i /><i /></div>
      </div>
      <div className="composer"><div className="field">Ask anything…</div><div className="send"><Icon name="send" size={16} /></div></div>
    </div>
  </div>;
}
function Hero() {
  const { cfg } = useApp();
  return <section className="hero"><div className="hero-bg" />
    <div className="wrap">
      <Reveal><div className="badge"><span className="dot" /><span>Free · ZIMSEC-ready · No ads</span></div></Reveal>
      <Reveal delay={80}><h1>Study, create<br />and <span className="arc draw">build</span> smarter.</h1></Reveal>
      <Reveal delay={140}><p className="lead">Your all-in-one academic and creative AI assistant for Zimbabwe — revision notes, mock exams, ZIMSEC projects, images, websites and more. On the web and on WhatsApp.</p></Reveal>
      <Reveal delay={200}><div className="hero-cta">
        <Button href={cfg.signupUrl || "#/signup"} size="lg" icon="arrow">Get started free</Button>
        <Button href={waLink()} variant="coral" size="lg" icon="whatsapp">Chat on WhatsApp</Button>
      </div></Reveal>
      <Reveal delay={240}><div className="hero-meta">
        <span><b>25</b> chats / day free</span><span><b>26</b> subjects</span><span><b>Primary → A Level</b></span><span><b>EcoCash</b> from $1</span>
      </div></Reveal>
      <Reveal delay={300}><div className="hero-art"><PhoneMock /></div></Reveal>
    </div>
  </section>;
}
function Bento() {
  return <section className="sec"><div className="wrap">
    <Reveal><div className="sec-head"><Eyebrow>Everything in one place</Eyebrow><h2>One assistant. <span className="arc coral">Every tool you need.</span></h2><p>Study tools to learn faster and creative tools to build anything, all powered by the same engine as Fundo AI on WhatsApp.</p></div></Reveal>
    <div className="bento">
      <Reveal className="b4"><Card hover style={{ height: "100%" }}><div className="ic t1"><Icon name="chat" /></div><h3 className="big">AI tutor that shows its working</h3><p>Ask anything. Get clear steps, checked answers and notation that looks like your textbook.</p>
        <div className="qa"><b>You</b>Solve 2x² − 5x + 2 = 0<br /><b style={{ marginTop: 8 }}>Fundo AI</b>Factorise: (2x − 1)(x − 2) = 0, so x = ½ or x = 2 ✅</div></Card></Reveal>
      <Reveal className="b2" delay={80}><Card hover style={{ height: "100%" }}><div className="ic t2"><Icon name="project" /></div><h3>Full ZIMSEC projects</h3><p>6 stages, level-appropriate, with a poster. Ready to print.</p>
        <div className="mini-ui">{["Stage 1: Problem statement", "Stage 3: Research", "Stage 6: Evaluation"].map(s => <div className="row-l" key={s}><i><Icon name="check" size={12} /></i>{s}</div>)}</div></Card></Reveal>
      {FEATURES.slice(2).map((f, i) => <Reveal className="b3" key={f[2]} delay={i * 60}><Card hover style={{ height: "100%" }}><div className={`ic ${f[1]}`}><Icon name={f[0]} /></div><h3>{f[2]}</h3><p>{f[3]}</p></Card></Reveal>)}
      <Reveal className="b3"><Card hover style={{ height: "100%" }}><div className="ic t1"><Icon name="code" /></div><h3>Build websites, bots &amp; dashboards</h3><p>Describe it and Fundo AI writes working code. Perfect for school IT projects and portfolios.</p></Card></Reveal>
      <Reveal className="b3" delay={60}><Card hover style={{ height: "100%" }}><div className="ic t3"><Icon name="image" /></div><h3>Images, posters &amp; diagrams</h3><p>Flyers, diagrams and illustrations from a single description. Plus voice notes that explain topics out loud.</p></Card></Reveal>
    </div></div></section>;
}
function Stats() {
  return <section className="sec tight"><div className="wrap"><Reveal><div className="stats">
    <div className="stat"><b>25+</b><span>Subjects covered</span></div>
    <div className="stat"><b>6</b><span>Project stages</span></div>
    <div className="stat"><b>25</b><span>Free chats daily</span></div>
    <div className="stat"><b>$1</b><span>Plans from</span></div>
  </div></Reveal></div></section>;
}

const AUD: Record<string, { title: string; pts: string[]; subj: string[] }> = {
  Primary: { title: "Grade 1 to 7", pts: ["Simple explanations in plain language", "Quizzes, notes and library resources for each grade", "English, Shona and Ndebele"], subj: ["Mathematics", "English", "Shona", "Science & Tech", "Social Studies", "Heritage"] },
  "O Level": { title: "Form 1 to 4", pts: ["Mock exams from real ZIMSEC & Cambridge past papers", "Full school-based projects with a poster", "26 subjects with syllabus and marking schemes"], subj: ["Mathematics", "English", "Combined Science", "Biology", "Chemistry", "Physics", "Geography", "Agricultural Science"] },
  "A Level": { title: "Form 5 & 6", pts: ["Deep explanations for harder subjects", "Exam technique and past-paper practice", "Project support for the final year"], subj: ["Further Maths", "Biology", "Chemistry", "Physics", "Economics", "History"] },
  University: { title: "Degree level", pts: ["Explain hard concepts step by step", "Draft, outline and reference-check assignments", "Code, data and research help"], subj: ["Engineering", "Computer Science", "Medicine", "Law", "Business", "Education"] },
};
function Audience() {
  const [k, setK] = useState("O Level"); const a = AUD[k];
  return <section className="sec" style={{ background: "var(--bg2)" }}><div className="wrap">
    <Reveal><div className="sec-head"><Eyebrow>Made for every level</Eyebrow><h2>Pick your level, <span className="arc">we handle the rest</span></h2>
      <div className="seg">{Object.keys(AUD).map(x => <button key={x} className={k === x ? "on" : ""} onClick={() => setK(x)}>{x}</button>)}</div></div></Reveal>
    <Reveal><div className="aud"><div>
      <h2 style={{ fontSize: "2rem" }}>{k}: {a.title}</h2>
      <ul>{a.pts.map(p => <li key={p}><Icon name="check" size={18} /><span>{p}</span></li>)}</ul>
      <div className="subj">{a.subj.map(s => <span key={s}>{s}</span>)}</div>
      <div style={{ marginTop: 22 }}><Button href="#/signup" icon="arrow">Start learning</Button></div>
    </div>
      <div className="aud-card"><b>{a.subj.length}+</b><div>subjects at this level</div><div style={{ marginTop: 8, opacity: .8 }}>{a.subj.slice(0, 4).join(" · ")}</div></div>
    </div></Reveal>
  </div></section>;
}
function Steps() {
  const S: [string, string][] = [
    ["Create your account", "Sign up free on the web or send “weblink” on WhatsApp. No card needed to start."],
    ["Pick your level & subject", "Primary, O Level, A Level or University. Tell the AI what you're working on."],
    ["Learn, create, build", "Get answers, notes, mocks, projects, images or code. Download, share and print."],
  ];
  return <section className="sec"><div className="wrap">
    <Reveal><div className="sec-head"><Eyebrow>How it works</Eyebrow><h2>From signup to <span className="arc coral">results</span> in minutes</h2></div></Reveal>
    <div className="steps">{S.map((s, i) => <Reveal key={i} delay={i * 90}><div className="step"><h3>{s[0]}</h3><p>{s[1]}</p></div></Reveal>)}</div>
  </div></section>;
}
export function PlanCards({ action }: { action: (p: PlanInfo) => ReactNode }) {
  const { cfg } = useApp(); const plans = cfg.plans;
  if (!plans.length) return <div className="alert info">Plans aren't configured yet.</div>;
  return <div className="plans">{plans.map(p =>
    <Reveal key={p._id}><div className={`plan ${p.price ? "feat" : ""}`}>{p.price ? <span className="tag">Popular</span> : null}
      <div className="name">{p.name}</div><div className="price">{p.price ? `$${p.price}` : "Free"}<small>{p.price ? " / month" : " · start here"}</small></div>
      <p style={{ color: "var(--muted)", fontSize: ".92rem" }}>{p.desc}</p>
      <ul>{p.limits && (<>
        <li><Icon name="check" size={16} /><span>{planLine(p.limits.chat.n)} chats / {p.limits.chat.per}</span></li>
        <li><Icon name="check" size={16} /><span>{planLine(p.limits.img.n)} images / {p.limits.img.per}</span></li>
        <li><Icon name="check" size={16} /><span>{planLine(p.limits.pdf.n)} PDFs / {p.limits.pdf.per}</span></li>
      </>)}{p.perks && p.perks.map(x => <li key={x}><Icon name="check" size={16} /><span>{x}</span></li>)}</ul>
      {action(p)}
    </div></Reveal>)}</div>;
}

const FAQ: [string, string][] = [
  ["Is Fundo AI free?", "Yes. The free plan gives you 25 chats, 3 images and 1 PDF every day. Paid plans add more and cost from $1 a month."],
  ["I already use Fundo AI on WhatsApp. Is it the same account?", "Yes. Send “weblink” to the bot on WhatsApp, then enter the 6-digit code when you sign up. Your plan and credits carry over."],
  ["How do I pay?", "Pay with EcoCash through Paynow, or send the money yourself and upload a screenshot. Payments are usually credited within a few minutes."],
  ["What subjects and exams do you cover?", "Primary, O Level and A Level ZIMSEC and Cambridge subjects, plus university help. Revision notes, mocks, projects, quizzes and a full study library."],
  ["Can I share it with my class or school?", "Plans are personal. We're happy to talk to schools and teachers about a group arrangement — message us on WhatsApp."],
  ["Is there a dark mode?", "Yes. The little moon / sun button in the top bar switches the whole site between light and dark."],
];
export function Faq() {
  return <div className="faq">{FAQ.map(f => <details key={f[0]}><summary>{f[0]}</summary><p>{f[1]}</p></details>)}</div>;
}
function CtaBand() {
  const { cfg } = useApp();
  return <section className="sec"><div className="wrap"><div className="cta-band">
    <Reveal><h2>Ready to study smarter?</h2><p>Join for free in under a minute. No card, no ads, ZIMSEC-ready from day one.</p>
    <div className="hero-cta" style={{ marginBottom: 0 }}><Button href={cfg.signupUrl || "#/signup"} size="lg">Create your account</Button><Button href={waLink()} variant="soft" size="lg" icon="whatsapp">Talk to us on WhatsApp</Button></div></Reveal>
  </div></div></section>;
}

/* ---------- exported page routes ---------- */
export function Landing() {
  return <PublicLayout><Hero /><div className="marquee" aria-hidden><div className="marquee-t">{[...MARQUEE, ...MARQUEE].map((m, i) => <span key={i}>{m}</span>)}</div></div><Stats /><Bento /><Audience /><Steps /><CtaBand /></PublicLayout>;
}
export function Features() {
  return <PublicLayout><div className="page-hero"><div className="wrap"><Eyebrow>Features</Eyebrow><h1>Everything a <span className="arc">learner</span> needs</h1><p className="lead">Study tools to learn faster. Creative tools to build anything.</p></div></div><Bento /><CtaBand /></PublicLayout>;
}
export function PlansPage() {
  return <PublicLayout><div className="page-hero"><div className="wrap"><Eyebrow>Plans</Eyebrow><h1>Start free, <span className="arc coral">upgrade when ready</span></h1><p className="lead">Every plan lasts 30 days. Pay with EcoCash. Cancel or change anytime.</p></div></div>
    <div className="wrap sec"><PlanCards action={p => <div style={{ display: "grid", gap: 10 }}>{p.price ? <Button href={p.paymentUrl || "#/signup"} full>Choose {p.name}</Button> : <Button href="#/signup" variant="soft" full>Start free</Button>}</div>} /></div>
    <FaqSection /></PublicLayout>;
}
function FaqSection() { return <section className="sec"><div className="wrap"><Reveal><div className="sec-head"><Eyebrow>FAQ</Eyebrow><h2>Questions, <span className="arc">answered</span></h2></div></Reveal><Faq /></div></section>; }
export function About() {
  const { cfg } = useApp();
  return <PublicLayout><div className="page-hero"><div className="wrap"><Eyebrow>About</Eyebrow><h1>Learning that <span className="grad-text">fits</span> Zimbabwe</h1><p className="lead">Fundo AI was built to make world-class study help available to every learner — in the languages and for the exams that matter locally.</p></div></div>
    <div className="wrap sec"><div className="grid cols2">
      <Card className="pad"><div className="ic t1"><Icon name="star" /></div><h3>Local from the start</h3><p>Primary to A Level, ZIMSEC and Cambridge, with Shona and Ndebele. Prices in dollars, payment with EcoCash — the way people actually pay here.</p></Card>
      <Card className="pad"><div className="ic t2"><Icon name="chat" /></div><h3>One brain, two homes</h3><p>The same engine powers the website and the WhatsApp bot, so you can study in your browser and ask questions while you're on the move.</p></Card>
      <Card className="pad"><div className="ic t3"><Icon name="library" /></div><h3>Built for exams</h3><p>Mocks and notes are generated from real past papers and marking schemes, not generic filler. Everything can be downloaded and printed.</p></Card>
      <Card className="pad"><div className="ic t4"><Icon name="code" /></div><h3>Beyond the classroom</h3><p>Images, websites, bots and dashboards from a description — great for IT projects, portfolios and small business ideas.</p></Card>
    </div></div><CtaBand /></PublicLayout>;
}
export function Help() {
  return <PublicLayout><div className="wrap"><div className="page-hero"><Eyebrow>Help</Eyebrow><h1>We've got <span className="arc">you</span></h1><p className="lead">Still stuck? Message us on WhatsApp and a real person will point you the right way.</p>
    <div className="hero-cta" style={{ justifyContent: "flex-start", marginTop: 20 }}><Button href={waLink("I need help")} icon="whatsapp" size="lg">Message us on WhatsApp</Button></div></div>
    <div style={{ marginTop: 40 }}><FaqSection /></div></div></PublicLayout>;
}
export const Privacy = () => <PublicLayout><div className="wrap"><div className="page-hero"><h1>Privacy</h1></div><div className="prose" style={{ padding: "20px 0" }}><p>Fundo AI stores your account, plan and payment details so we can keep your subscription working. We don't sell your data or show ads.</p><p>Chat content is processed to generate the answers you ask for. Past-paper material belongs to its owners and is provided for study only.</p></div></div></PublicLayout>;
export const Terms = () => <PublicLayout><div className="wrap"><div className="page-hero"><h1>Terms of service</h1></div><div className="prose" style={{ padding: "20px 0" }}><p>By using Fundo AI you agree to use it for personal study. The AI makes mistakes — check important facts against your syllabus and teacher.</p><p>Plans last 30 days. Do not abuse, resell or share your account. We may restrict accounts that break these rules.</p></div></div></PublicLayout>;
