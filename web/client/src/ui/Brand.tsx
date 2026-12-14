import { BRAND } from "../lib/brand";

export const Logo = ({ light }: { light?: boolean }) => (
  <a className={`logo ${light ? "light" : ""}`} href="#/"><img src="/img/logo.png" alt="" width={34} height={34} /><span>Fundo <b>AI</b></span></a>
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
