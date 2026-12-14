import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { Icon } from "./Icon";
import { useApp } from "../lib/store";
import { navigate } from "../lib/router";

export function Button({ children, variant = "primary", size = "md", loading, icon, href, onClick, disabled, type = "button", full, style }:
  { children?: ReactNode; variant?: "primary" | "ghost" | "blue" | "soft" | "danger" | "green"; size?: "sm" | "md" | "lg"; loading?: boolean; icon?: string; href?: string; onClick?: (e: any) => void; disabled?: boolean; type?: "button" | "submit"; full?: boolean; style?: CSSProperties }) {
  const cls = `btn ${variant} ${size}${full ? " full" : ""}`;
  const inner = <>{loading ? <span className="spin sm" /> : icon ? <Icon name={icon} size={size === "sm" ? 15 : 18} /> : null}{children}</>;
  if (href?.startsWith("#")) return <a className={cls} href={href} style={style}>{inner}</a>;
  if (href) return <a className={cls} href={href} target="_blank" rel="noopener noreferrer" style={style}>{inner}</a>;
  return <button type={type} className={cls} onClick={onClick} disabled={disabled || loading} style={style}>{inner}</button>;
}
export const Card = ({ children, className = "", style, hover }: { children: ReactNode; className?: string; style?: CSSProperties; hover?: boolean }) => <div className={`card ${hover ? "hover" : ""} ${className}`} style={style}>{children}</div>;
export const Eyebrow = ({ children }: { children: ReactNode }) => <span className="eyebrow">{children}</span>;
export const Spinner = () => <span className="spin" role="status" aria-label="Loading" />;
export const Alert = ({ kind = "err", children }: { kind?: "err" | "ok" | "info"; children: ReactNode }) => <div className={`alert ${kind}`} role={kind === "err" ? "alert" : "status"}>{children}</div>;

export function Field({ label, children, hint }: { label: string; children: ReactNode; hint?: string }) {
  return <label className="field"><span>{label}</span>{children}{hint && <small>{hint}</small>}</label>;
}
export function Select({ value, onChange, options, ...r }: { value: string; onChange: (v: string) => void; options: (string | { value: string; label: string })[] } & Record<string, any>) {
  return <select value={value} onChange={e => onChange(e.target.value)} {...r}>{options.map(o => typeof o === "string" ? <option key={o} value={o}>{o}</option> : <option key={o.value} value={o.value}>{o.label}</option>)}</select>;
}
export function Tabs<T extends string>({ value, onChange, items }: { value: T; onChange: (v: T) => void; items: { id: T; label: string }[] }) {
  return <div className="seg" role="tablist">{items.map(i => <button key={i.id} role="tab" aria-selected={value === i.id} className={value === i.id ? "on" : ""} onClick={() => onChange(i.id)}>{i.label}</button>)}</div>;
}
export function Toasts() {
  const { toasts } = useApp();
  return <div className="toasts" aria-live="polite">{toasts.map(t => <div key={t.id} className={`toast ${t.kind}`}><Icon name={t.kind === "err" ? "close" : "check"} size={16} />{t.m}</div>)}</div>;
}
export function Modal({ open, onClose, title, children }: { open: boolean; onClose: () => void; title: string; children: ReactNode }) {
  useEffect(() => { if (!open) return; const f = (e: KeyboardEvent) => e.key === "Escape" && onClose(); window.addEventListener("keydown", f); return () => window.removeEventListener("keydown", f); }, [open, onClose]);
  if (!open) return null;
  return <div className="overlay" onMouseDown={onClose}><div className="modal" role="dialog" aria-modal="true" aria-label={title} onMouseDown={e => e.stopPropagation()}><div className="modal-h"><h3>{title}</h3><button className="icon-btn" onClick={onClose} aria-label="Close"><Icon name="close" /></button></div>{children}</div></div>;
}
/** fades/slides children in when scrolled into view */
export function Reveal({ children, delay = 0, className = "" }: { children: ReactNode; delay?: number; className?: string }) {
  const ref = useRef<HTMLDivElement>(null); const [on, setOn] = useState(false);
  useEffect(() => { const el = ref.current; if (!el) return; const io = new IntersectionObserver(([e]) => { if (e.isIntersecting) { setOn(true); io.disconnect(); } }, { threshold: .12 }); io.observe(el); return () => io.disconnect(); }, []);
  return <div ref={ref} className={`reveal ${on ? "in" : ""} ${className}`} style={{ transitionDelay: `${delay}ms` }}>{children}</div>;
}
/** major-heading highlight: a sun-coloured arc that draws itself in */
export function Arc({ children }: { children: ReactNode }) {
  const ref = useRef<HTMLSpanElement>(null); const [on, setOn] = useState(false);
  useEffect(() => { const el = ref.current; if (!el) return; const io = new IntersectionObserver(([e]) => { if (e.isIntersecting) { setOn(true); io.disconnect(); } }, { threshold: .4 }); io.observe(el); return () => io.disconnect(); }, []);
  return <span ref={ref} className={`arc ${on ? "on" : ""}`}>{children}<svg viewBox="0 0 200 16" preserveAspectRatio="none" aria-hidden="true"><path pathLength="1" d="M3 12 Q100 -3 197 10" /></svg></span>;
}
export function ArcTitle({ t }: { t: string }) { const w = t.trim().split(" "); const last = w.pop()!; return <>{w.join(" ")}{w.length ? " " : ""}<Arc>{last}</Arc></>; }
export const Progress = ({ value }: { value: number }) => <div className="bar"><i style={{ width: `${Math.max(0, Math.min(100, value))}%` }} /></div>;
export const Skeleton = ({ h = 16, w = "100%" }: { h?: number; w?: string }) => <div className="skel" style={{ height: h, width: w }} />;
export const Empty = ({ icon, title, children }: { icon: string; title: string; children?: ReactNode }) => <div className="empty"><div className="empty-i"><Icon name={icon} size={26} /></div><b>{title}</b><p>{children}</p></div>;
export const GoTo = ({ to, children, className }: { to: string; children: ReactNode; className?: string }) => <a href={`#${to}`} className={className} onClick={e => { e.preventDefault(); navigate(to); }}>{children}</a>;
