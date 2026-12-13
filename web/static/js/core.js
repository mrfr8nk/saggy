/* Fundo AI web — core: api, helpers, icons, mascot, router */
"use strict";
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const S = { token: null, admin: null, user: null, cfg: null };
try { S.token = localStorage.getItem("fundo_token"); S.admin = sessionStorage.getItem("fundo_admin"); } catch (e) {}
const store = (k, v, sess) => { try { (sess ? sessionStorage : localStorage)[v == null ? "removeItem" : "setItem"](k, v); } catch (e) {} };

async function api(path, { method = "GET", body, form, admin } = {}) {
  const h = {}; const tok = admin ? S.admin : S.token;
  if (tok) h.Authorization = "Bearer " + tok;
  let payload;
  if (form) payload = form; else if (body !== undefined) { h["Content-Type"] = "application/json"; payload = JSON.stringify(body); }
  let r;
  try { r = await fetch(path, { method, headers: h, body: payload }); } catch (e) { throw new Error("No connection. Check your internet and try again."); }
  let d = {}; try { d = await r.json(); } catch (e) {}
  if (r.status === 401 && !path.includes("/auth/") && !path.includes("/admin/login")) { if (admin) { S.admin = null; store("fundo_admin", null, true); location.hash = "#/admin"; } else logout(true); }
  if (!r.ok) { const e = new Error(d.error || "Something went wrong (" + r.status + ")."); e.data = d; e.status = r.status; throw e; }
  return d;
}
async function fetchBlob(url) {
  const r = await fetch(url, { headers: { Authorization: "Bearer " + S.token } });
  if (!r.ok) { let d = {}; try { d = await r.json(); } catch (e) {} throw new Error(d.error || "Download failed."); }
  return r.blob();
}
async function saveFile(url, name, open) {
  const b = await fetchBlob(url), u = URL.createObjectURL(b);
  if (open) { window.open(u, "_blank"); return; }
  const a = document.createElement("a"); a.href = u; a.download = name; document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(u), 60000);
}
function toast(msg) { const t = document.createElement("div"); t.className = "toast"; t.textContent = msg; document.body.appendChild(t); setTimeout(() => t.remove(), 3600); }
function logout(expired) { S.token = null; S.user = null; store("fundo_token", null); location.hash = "#/login"; if (expired) toast("Please log in again."); }
function md(text) {
  let h = text || "";
  try { // protect maths from markdown first
    const keep = []; h = h.replace(/\$\$[\s\S]+?\$\$|\\\[[\s\S]+?\\\]|\\\([\s\S]+?\\\)|\$[^\n$]+?\$/g, m => { keep.push(m); return "@@M" + (keep.length - 1) + "@@"; });
    h = DOMPurify.sanitize(marked.parse(h, { breaks: true }));
    return h.replace(/@@M(\d+)@@/g, (_, i) => esc(keep[+i]));
  } catch (e) { return esc(h).replace(/\n/g, "<br>"); }
}
let _tsTry = 0;
function typeset(el) { try { if (window.renderMathInElement) renderMathInElement(el, { delimiters: [{ left: "$$", right: "$$", display: true }, { left: "\\[", right: "\\]", display: true }, { left: "\\(", right: "\\)", display: false }, { left: "$", right: "$", display: false }], throwOnError: false }); else if (_tsTry++ < 20) setTimeout(() => typeset(el), 600); } catch (e) {} }

/* icons (stroke) */
const IC = {
  chat: '<path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.4A8 8 0 1 1 21 12z"/>', image: '<rect x="3" y="4" width="18" height="16" rx="3"/><circle cx="9" cy="10" r="2"/><path d="m21 16-5-5-9 9"/>',
  project: '<path d="M6 3h9l4 4v14H6z"/><path d="M14 3v5h5M9 13h7M9 17h5"/>', notebook: '<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M9 7h6M9 11h6M9 15h4"/>',
  mock: '<path d="m3 9 9-5 9 5-9 5z"/><path d="M7 11.5V16c3 2.4 7 2.4 10 0v-4.5"/>', quiz: '<circle cx="12" cy="12" r="9"/><path d="M9.5 9.5a2.5 2.5 0 1 1 3.6 2.2c-.7.4-1.1.9-1.1 1.8M12 17h.01"/>',
  library: '<path d="M4 4h5v16H4zM10 4h5v16h-5z"/><path d="m16 6 4 1-3.5 13-4-1"/>', voice: '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/>',
  plans: '<path d="m12 3 2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z"/>', account: '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 3.6-6 8-6s8 2 8 6"/>',
  home: '<path d="m3 11 9-8 9 8v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/>', admin: '<path d="M12 3 4 6v6c0 5 3.4 8 8 9 4.6-1 8-4 8-9V6z"/><path d="m9 12 2 2 4-4"/>',
  download: '<path d="M12 4v11m0 0-4-4m4 4 4-4M5 20h14"/>', upload: '<path d="M12 16V5m0 0-4 4m4-4 4 4M5 20h14"/>', book: '<path d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2z"/><path d="M4 19V5"/>',
  pencil: '<path d="m4 20 1-4L16 5l3 3L8 19z"/><path d="m14 7 3 3"/>', atom: '<circle cx="12" cy="12" r="1.6"/><ellipse cx="12" cy="12" rx="9" ry="3.6"/><ellipse cx="12" cy="12" rx="9" ry="3.6" transform="rotate(60 12 12)"/><ellipse cx="12" cy="12" rx="9" ry="3.6" transform="rotate(120 12 12)"/>',
  bolt: '<path d="M13 2 4 14h7l-1 8 9-12h-7z"/>', gift: '<rect x="3" y="8" width="18" height="4"/><path d="M5 12v9h14v-9M12 8v13M12 8c-2-4-6-3-5 0 .6 1.6 5 0 5 0zm0 0c2-4 6-3 5 0-.6 1.6-5 0-5 0z"/>',
  send: '<path d="m4 12 16-8-6 17-3-7z"/>', shield: '<path d="M12 3 4 6v6c0 5 3.4 8 8 9 4.6-1 8-4 8-9V6z"/>', globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18"/>', cap: '<path d="m3 9 9-5 9 5-9 5z"/><path d="M7 11.5V16c3 2.4 7 2.4 10 0v-4.5"/>',
  out: '<path d="M10 4H5v16h5M15 8l4 4-4 4M19 12H9"/>', check: '<path d="m5 12 5 5 9-10"/>'
};
const ico = (n, cls = "") => `<svg viewBox="0 0 24 24" class="${cls}" aria-hidden="true">${IC[n] || ""}</svg>`;
const tile = (n, c = "c1") => `<div class="ico ${c}">${ico(n)}</div>`;

/* original 3D-style robot mascot (SVG gradients + gloss) */
function robot(size = 300, mood = "happy") {
  const id = "r" + Math.random().toString(36).slice(2, 7);
  const mouth = mood === "think" ? '<path d="M128 150h24" stroke="#00C8F0" stroke-width="5" stroke-linecap="round"/>' : '<path d="M124 146c9 12 23 12 32 0" fill="none" stroke="#00C8F0" stroke-width="5" stroke-linecap="round"/>';
  return `<svg class="robot" width="${size}" height="${size}" viewBox="0 0 280 300" role="img" aria-label="Fundo AI robot mascot">
<defs>
<radialGradient id="${id}b" cx="32%" cy="25%" r="85%"><stop offset="0" stop-color="#fff"/><stop offset=".55" stop-color="#E6F4FF"/><stop offset="1" stop-color="#9CC4F5"/></radialGradient>
<radialGradient id="${id}f" cx="50%" cy="30%" r="80%"><stop offset="0" stop-color="#27407F"/><stop offset="1" stop-color="#0A1330"/></radialGradient>
<linearGradient id="${id}c" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#00C8F0"/><stop offset="1" stop-color="#2E6BFF"/></linearGradient>
<linearGradient id="${id}g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#5BE9A8"/><stop offset="1" stop-color="#0FA968"/></linearGradient>
<radialGradient id="${id}s" cx="50%" cy="50%" r="50%"><stop offset="0" stop-color="#101B40" stop-opacity=".28"/><stop offset="1" stop-color="#101B40" stop-opacity="0"/></radialGradient>
</defs>
<ellipse cx="140" cy="285" rx="82" ry="11" fill="url(#${id}s)"/>
<line x1="140" y1="38" x2="140" y2="14" stroke="#9CC4F5" stroke-width="6" stroke-linecap="round"/><circle cx="140" cy="12" r="9" fill="url(#${id}g)"/><circle cx="137" cy="9" r="3" fill="#fff" opacity=".8"/>
<rect x="30" y="140" width="22" height="46" rx="11" fill="url(#${id}b)" transform="rotate(14 41 163)"/><rect x="228" y="140" width="22" height="46" rx="11" fill="url(#${id}b)" transform="rotate(-14 239 163)"/>
<path d="M82 196c0-14 26-22 58-22s58 8 58 22v50c0 16-26 28-58 28s-58-12-58-28z" fill="url(#${id}b)"/>
<path d="M92 202c10-8 30-12 48-12" stroke="#fff" stroke-width="6" stroke-linecap="round" opacity=".8" fill="none"/>
<circle cx="140" cy="228" r="20" fill="url(#${id}c)"/><path d="M133 238v-20h14M133 227h11" stroke="#fff" stroke-width="5" stroke-linecap="round" stroke-linejoin="round" fill="none"/>
<rect x="46" y="36" width="188" height="140" rx="62" fill="url(#${id}b)"/>
<ellipse cx="96" cy="58" rx="40" ry="13" fill="#fff" opacity=".85" transform="rotate(-14 96 58)"/>
<rect x="64" y="64" width="152" height="94" rx="44" fill="url(#${id}f)"/>
<rect x="64" y="64" width="152" height="94" rx="44" fill="none" stroke="#fff" stroke-opacity=".25" stroke-width="2"/>
<ellipse cx="108" cy="104" rx="14" ry="${mood === "think" ? 9 : 17}" fill="#00C8F0"/><ellipse cx="172" cy="104" rx="14" ry="${mood === "think" ? 9 : 17}" fill="#00C8F0"/>
<circle cx="103" cy="97" r="5" fill="#fff"/><circle cx="167" cy="97" r="5" fill="#fff"/>
<ellipse cx="86" cy="132" rx="10" ry="6" fill="#16C47F" opacity=".45"/><ellipse cx="194" cy="132" rx="10" ry="6" fill="#16C47F" opacity=".45"/>
${mouth}
<rect x="26" y="82" width="22" height="50" rx="11" fill="url(#${id}c)"/><rect x="232" y="82" width="22" height="50" rx="11" fill="url(#${id}c)"/>
</svg>`;
}
const floaters = () => `
<div class="float" style="top:2%;left:6%;background:linear-gradient(135deg,#FFE29A,#FFB347);animation-delay:-1s"><svg viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${IC.book}</svg></div>
<div class="float" style="top:8%;right:4%;background:linear-gradient(135deg,#7BE9FF,#2E6BFF);animation-delay:-3s"><svg viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${IC.atom}</svg></div>
<div class="float" style="bottom:12%;left:2%;background:linear-gradient(135deg,#7BF0BF,#0FA968);animation-delay:-5s"><svg viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${IC.pencil}</svg></div>
<div class="float" style="bottom:6%;right:8%;background:linear-gradient(135deg,#D3B8FF,#6B3FE0);animation-delay:-2s"><svg viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${IC.cap}</svg></div>`;
const decos = () => `<svg class="deco" style="left:3%;top:620px" width="70" height="70" viewBox="0 0 24 24" fill="none" stroke="#00C8F0" stroke-width="1.5">${IC.atom}</svg><svg class="deco" style="right:4%;top:980px;animation-delay:-4s" width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="#16C47F" stroke-width="1.5">${IC.book}</svg>`;

/* router */
const routes = []; const route = (re, fn, opts = {}) => { const src = String(re); if (src.includes('\\/app')) opts.auth = true; if (src.includes('admin\\/')) opts.admin = true; routes.push({ re, fn, ...opts }); };
async function render() {
  const h = location.hash.replace(/^#/, "") || "/"; $("#app").classList.remove("x");
  window.scrollTo(0, 0);
  for (const r of routes) {
    const m = h.match(r.re); if (!m) continue;
    if (r.auth && !S.token) { location.hash = "#/login"; return; }
    if (r.auth && !S.user) { try { const d = await api("/api/me"); S.user = d.user; S.notices = d.notices; } catch (e) { return; } }
    if (r.admin && !S.admin) { location.hash = "#/admin"; return; }
    await r.fn(m); observe(); return;
  }
  location.hash = "#/";
}
function observe() { const io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } }), { threshold: .12 }); $$(".reveal").forEach(e => io.observe(e)); }
async function init() {
  try { S.cfg = await api("/api/config"); } catch (e) { S.cfg = { name: "Fundo AI", plans: [], levels: [] }; }
  window.addEventListener("hashchange", render); render();
}
document.addEventListener("DOMContentLoaded", () => setTimeout(init, 0));
