import { useState } from "react";
import { BRAND } from "../lib/brand";

export const Logo = ({ light }: { light?: boolean }) => (
  <a className={`logo ${light ? "light" : ""}`} href="/"><img src="/img/logo.png" alt="" width={36} height={36} /><span>Fundo <b>AI</b></span></a>
);
/** the brand mascot (from the Fundo AI 2.0 poster) on a soft glowing disc */
export function Mascot({ size = 380, float = true }: { size?: number; float?: boolean }) {
  return (
    <div className="mascot" style={{ width: size, height: size * 1.1 }}>
      <div className="mascot-disc" />
      <img src="/img/mascot.png" alt="Fundo AI robot mascot waving" className={float ? "float-y" : ""} width={size} height={size * 1.29} style={{ width: "88%" }} />
    </div>
  );
}
export const WhatsAppPhone = () => (
  <div className="phone" aria-hidden="true">
    <div className="phone-top"><span className="av">F</span><div><b>{BRAND.name}</b><small>online</small></div></div>
    <div className="phone-body">
      <div className="b me">Make a ZIMSEC Geography project on soil erosion</div>
      <div className="b ai">On it! 📄 Writing all 6 stages with a poster…<div className="file"><i>PDF</i> Geography-Project.pdf</div></div>
      <div className="b me">Mock exam: Maths Paper 1, algebra</div>
      <div className="b ai">Built from <b>real past papers</b> ✅ + marking scheme<div className="file"><i>PDF</i> Maths-Exam.pdf</div></div>
    </div>
  </div>
);

/** Exam-board badges. Drop official transparent PNGs at /img/partners/zimsec.png and cambridge.png (web/client/public/partners/) and they replace the lettered fallback automatically. */
function PartnerBadge({ src, name, sub, cls }: { src: string; name: string; sub: string; cls: string }) {
  const [img, setImg] = useState(true);
  return <div className={`partner ${cls}`}>{img ? <img src={src} alt={`${name} logo`} referrerPolicy="no-referrer" loading="eager" onError={() => setImg(false)} onLoad={e => { if (!(e.currentTarget as HTMLImageElement).naturalWidth) setImg(false); }} /> : <span className="crest">{name[0]}</span>}<div><span className="wm">{name}</span><small>{sub}</small></div></div>;
}
export const Partners = ({ className = "" }: { className?: string }) => <div className={`partners ${className}`}><PartnerBadge src="https://mrfranko-cdn.hf.space/media/zimsec.jpeg" name="ZIMSEC" sub="Zimbabwe syllabus" cls="z" /><PartnerBadge src="https://mrfranko-cdn.hf.space/media/cambridge.png" name="Cambridge" sub="IGCSE · O & A Level" cls="c" /></div>;

const CHAT: { me?: boolean; t: React.ReactNode; file?: string }[] = [
  { me: true, t: "Hi Fundo! I have Maths Paper 2 on Monday 😬" },
  { t: <>Hi 👋 I'm <b>Fundo AI</b>. Want a <b>mock exam</b> from real ZIMSEC &amp; Cambridge past papers?</> },
  { me: true, t: "Yes please, algebra and graphs" },
  { t: <>Done ✅ 20 marks with a marking scheme.</>, file: "Maths-Mock-Exam.pdf" },
  { me: true, t: "Now revision notes on quadratics" },
  { t: <>Here you go 📘 with worked examples and exam tips.</>, file: "Quadratics-Notes.pdf" },
];
/** big animated WhatsApp chat phone */
export function ChatPhone() {
  return <div className="bigphone" aria-label="Fundo AI WhatsApp chat preview">
    <div className="bp-top"><img className="av" src="/img/logo.png" alt="" /><div><b>{BRAND.name}</b><small>online · replies in seconds</small></div></div>
    <div className="bp-body">
      {CHAT.map((m, i) => <div key={i} className={`b ${m.me ? "me" : "ai"}`} style={{ animationDelay: `${0.6 + i * 1.5}s` }}>{m.t}{m.file && <div className="file"><i>PDF</i>{m.file}</div>}<small>{m.me ? "08:1" + i + " ✓✓" : "08:1" + i}</small></div>)}
      <div className="dots" style={{ animationDelay: `${0.6 + CHAT.length * 1.5}s` }}><i /><i /><i /></div>
    </div>
  </div>;
}
