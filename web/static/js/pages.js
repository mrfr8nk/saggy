/* Fundo AI web — public pages: landing, auth, info pages, shared nav/footer */
"use strict";
function nav(active) {
  const li = (h, t) => `<a href="${h}" class="${active === h ? "on" : ""}">${t}</a>`;
  return `<header class="nav"><div class="in"><a class="brand" href="#/"><img src="/img/logo.png" alt="">Fundo AI</a>
<button class="burger" aria-label="Menu" onclick="$('.nav nav').classList.toggle('open')">☰</button>
<nav>${li("#/", "Home")}${li("#/features", "Features")}${li("#/plans", "Plans")}${li("#/about", "About")}${li("#/help", "Help")}
${S.token ? `<a class="btn cta sm" href="#/app">Open app</a>` : `<a href="#/login">Log in</a><a class="btn cta sm" href="#/signup">Get started free</a>`}</nav></div></header>`;
}
function footer() {
  const c = S.cfg || {};
  return `<footer><div class="wrap"><div class="cols"><div><div class="brand" style="margin-bottom:10px"><img src="/img/logo.png" alt="">Fundo AI</div><p>${esc(c.tagline || "Learn • Innovate • Excel")}. Your smart academic companion for Zimbabwe and beyond.</p></div>
<div><h4>Product</h4><ul><li><a href="#/features">Features</a></li><li><a href="#/plans">Plans</a></li><li><a href="#/app/library">Library</a></li></ul></div>
<div><h4>Company</h4><ul><li><a href="#/about">About</a></li><li><a href="#/help">Help &amp; contact</a></li><li><a href="${esc(c.channel || "#")}" target="_blank" rel="noopener">WhatsApp channel</a></li></ul></div>
<div><h4>Legal</h4><ul><li><a href="#/privacy">Privacy</a></li><li><a href="#/terms">Terms</a></li><li><a href="#/admin">Admin</a></li></ul></div></div>
<p style="margin-top:28px;font-size:.86rem;opacity:.85">© ${new Date().getFullYear()} Fundo AI · Created by ${esc(c.creator || "Darrell Mucheri")} · Co-owner ${esc(c.partner || "Crejinai Makanyisa")} · Synapex Developers</p></div></footer>`;
}
const page = (active, body) => { $("#app").innerHTML = nav(active) + body + footer(); };

const FEATURES = [
  ["chat", "c1", "AI tutor chat", "Step-by-step help in every subject, with maths rendered beautifully. English, Shona and Ndebele."],
  ["project", "c2", "ZIMSEC project PDFs", "A full 6-stage school-based project, level-appropriate, with a poster, ready to print."],
  ["notebook", "c4", "AI Notebook", "Exam-focused revision notes as a polished PDF in seconds."],
  ["mock", "c3", "Mock exams", "Papers built from real past-paper questions in our bank, plus a marking scheme."],
  ["quiz", "c5", "Flash quizzes", "Test yourself on any topic and see explanations straight away."],
  ["library", "c6", "Study library", "Syllabuses, past papers, marking schemes and textbooks from Primary to A Level."],
  ["image", "c1", "Image generation", "Describe a diagram or poster and get it drawn for you."],
  ["voice", "c2", "Voice replies", "Have answers read out loud. Great for revision on the go."],
];
function featureCards() { return FEATURES.map(f => `<div class="glass card hover reveal">${tile(f[0], f[1])}<h3>${f[2]}</h3><p style="margin-top:6px">${f[3]}</p></div>`).join(""); }
function planFmt(n) { return n == null ? "Unlimited" : n.toLocaleString(); }
function planCards(cta) {
  return (S.cfg.plans || []).map(p => { const l = p.limits, pop = p.name === "BASIC";
    return `<div class="glass card plan reveal ${pop ? "pop" : ""}">${pop ? '<span class="badge">MOST POPULAR</span>' : ""}<h3>${p.name}</h3>
<div class="price">${p.price ? "$" + p.price : "Free"}<small>${p.price ? " /month" : ""}</small></div>
<ul><li>${planFmt(l.chat.n)} chats / ${l.chat.per}</li><li>${planFmt(l.image.n)} images / ${l.image.per}</li><li>${planFmt(l.pdf.n)} PDFs / ${l.pdf.per}</li><li>${planFmt(l.mock.n)} mock exams / ${l.mock.per}</li><li>${planFmt(l.voice.n)} voice replies / ${l.voice.per}</li>${p.credits ? `<li>${p.credits.toLocaleString()} credits</li>` : ""}${p.builder ? "<li>App builder &amp; live previews</li>" : ""}</ul>
${cta(p)}</div>`; }).join("");
}

route(/^\/$/, () => {
  page("#/", `<div class="wrap"><div class="hero"><div><span class="pill"><b></b>Built for Zimbabwean students</span>
<h1>Study smarter with <span class="grad-text">Fundo AI</span></h1>
<p class="lead">Ask anything, generate ZIMSEC project PDFs, revise with AI notebooks, sit mock exams made from real past papers and browse a full study library. All in one friendly place.</p>
<div style="display:flex;gap:12px;flex-wrap:wrap;justify-content:inherit"><a class="btn cta lg" href="#/signup">Start free ${ico("bolt", "")}</a><a class="btn ghost lg" href="#/features">See what it does</a></div>
<p style="margin-top:18px;font-size:.88rem">Free plan: 25 chats, 3 images and 1 PDF every day. No card needed.</p></div>
<div class="hero-art"><div class="disc"></div>${robot(330)}${floaters()}</div></div></div>
<section><div class="wrap"><div class="sec-head reveal"><span class="sec-tag">Everything you need</span><h2>One app. <span class="grad-text">Every study tool.</span></h2><p>The same engine that powers Fundo AI on WhatsApp, now on the web.</p></div><div class="grid g4">${featureCards()}</div></div></section>
<section><div class="wrap"><div class="sec-head reveal"><span class="sec-tag">How it works</span><h2>Three steps to better grades</h2></div>
<div class="grid g3 steps"><div class="glass card reveal"><h3>Create your free account</h3><p>Use your WhatsApp number, pick your level and school.</p></div><div class="glass card reveal"><h3>Pick a tool</h3><p>Chat, make a project, build notes, sit a mock or open the library.</p></div><div class="glass card reveal"><h3>Download and learn</h3><p>Get clean PDFs with proper maths, ready to print or share.</p></div></div></div></section>
<section><div class="wrap"><div class="sec-head reveal"><span class="sec-tag">Plans</span><h2>Simple plans, <span class="grad-text">student prices</span></h2><p>Start free. Upgrade with EcoCash when you need more.</p></div>
<div class="grid g4">${planCards(p => `<a class="btn ${p.name === "BASIC" ? "cta" : "ghost"}" href="#/signup">${p.price ? "Choose " + p.name : "Start free"}</a>`)}</div></div></section>
<section><div class="wrap"><div class="glass card reveal" style="text-align:center;padding:44px 24px;background:linear-gradient(135deg,rgba(0,200,240,.16),rgba(46,107,255,.12))"><h2>Ready to <span class="grad-text">Learn • Innovate • Excel</span>?</h2><p style="margin:10px 0 22px">Join students already studying with Fundo AI.</p><a class="btn cta lg" href="#/signup">Create free account</a></div></div></section>${decos()}`);
});
route(/^\/features$/, () => page("#/features", `<section><div class="wrap"><div class="sec-head"><span class="sec-tag">Features</span><h1>Made for <span class="grad-text">ZIMSEC &amp; Cambridge</span></h1><p>Primary, O Level and A Level, in one place.</p></div><div class="grid g4">${featureCards()}</div>
<div style="text-align:center;margin-top:30px"><a class="btn cta lg" href="#/signup">Try it free</a></div></div></section>`));
route(/^\/plans$/, () => page("#/plans", `<section><div class="wrap"><div class="sec-head"><span class="sec-tag">Plans</span><h1>Pick your <span class="grad-text">plan</span></h1><p>Pay with EcoCash (Paynow) or send a proof-of-payment screenshot for manual approval.</p></div><div class="grid g4">${planCards(p => `<a class="btn ${p.name === "BASIC" ? "cta" : "ghost"}" href="${S.token ? "#/app/plans" : "#/signup"}">${p.price ? "Choose " + p.name : "Start free"}</a>`)}</div></div></section>`));

function info(title, tag, html) { return () => page("", `<section><div class="wrap" style="max-width:820px"><div class="sec-head"><span class="sec-tag">${tag}</span><h1>${title}</h1></div><div class="glass card" style="padding:30px;display:grid;gap:14px">${html}</div></div></section>`); }
route(/^\/about$/, () => page("#/about", `<section><div class="wrap" style="max-width:900px"><div class="sec-head"><span class="sec-tag">About</span><h1>Built in <span class="grad-text">Harare</span>, for learners</h1></div>
<div class="glass card" style="display:grid;grid-template-columns:auto 1fr;gap:26px;align-items:center;padding:30px">${robot(160, "happy")}<div><p style="color:var(--navy)">Fundo AI is an academic companion created by <b>${esc(S.cfg.creator)}</b> with co-owner <b>${esc(S.cfg.partner)}</b> at Synapex Developers. It started on WhatsApp and now lives on the web too, with the same plans, limits and library.</p><p style="margin-top:10px">Our goal: make good study help affordable and easy for every Zimbabwean student, from Grade 1 to Form 6.</p></div></div></div></section>`));
route(/^\/help$/, () => page("#/help", `<section><div class="wrap" style="max-width:820px"><div class="sec-head"><span class="sec-tag">Help</span><h1>Questions? <span class="grad-text">We've got you.</span></h1></div><div class="grid" style="gap:14px">
${[["I already use Fundo AI on WhatsApp. Can I use the same account?", "Yes. Send <b>weblink</b> to the bot on WhatsApp, then enter the 6-digit code when you sign up here. Your plan and credits carry over."], ["I forgot my password.", "Send <b>weblink</b> on WhatsApp, then use “Forgot password” on the log-in page."], ["How do I pay?", "Open Plans in the app. Pay with EcoCash through Paynow, or pay manually and upload a screenshot; an admin approves it."], ["The library file didn't open.", "Files are served from our CDN, which can take a few seconds to wake up. Try again after a moment."], ["Where can I reach support?", "Log in and use Account → Contact support, or message us on WhatsApp."]].map(q => `<details class="glass card"><summary style="font-weight:700;cursor:pointer">${q[0]}</summary><p style="margin-top:10px">${q[1]}</p></details>`).join("")}</div></div></section>`));
route(/^\/contact$/, () => { location.hash = "#/help"; });
route(/^\/privacy$/, info("Privacy", "Legal", "<p>We store the details you give us (name, WhatsApp number, school, level) so we can run your account, plans and referrals. Passwords are stored hashed. Chats are sent to AI providers to produce answers; do not share sensitive personal information in chats.</p><p>We never sell your data. You can ask us to delete your account at any time through support.</p>"));
route(/^\/terms$/, info("Terms", "Legal", "<p>Fundo AI is a study aid. AI can make mistakes, so check important facts against your syllabus and teacher. Past-paper material belongs to its owners and is provided for study only.</p><p>Plans last 30 days. Do not abuse, resell or share your account. We may restrict accounts that break these rules.</p>"));

/* auth */
function schoolBox() {
  return `<div class="field"><label>School (optional)</label><input id="school" autocomplete="off" placeholder="Start typing your school…"><div class="sugg" id="sugg" hidden></div></div>`;
}
function wireSchool() {
  const i = $("#school"), s = $("#sugg"); let t;
  i.addEventListener("input", () => { clearTimeout(t); t = setTimeout(async () => { if (i.value.length < 2) { s.hidden = true; return; }
    const d = await api("/api/schools?q=" + encodeURIComponent(i.value)).catch(() => ({ schools: [] }));
    s.innerHTML = d.schools.map(x => `<div>${esc(x)}</div>`).join(""); s.hidden = !d.schools.length; }, 200); });
  s.addEventListener("click", e => { if (e.target.tagName === "DIV") { i.value = e.target.textContent; s.hidden = true; } });
}
function authDone(d) { S.token = d.token; S.user = d.user; store("fundo_token", d.token); location.hash = "#/app"; }
route(/^\/login$/, () => {
  page("", `<div class="wrap"><div class="glass auth"><div style="text-align:center">${robot(110, "happy")}</div><h2 style="text-align:center">Welcome back</h2><p style="text-align:center;margin-bottom:18px">Log in with your WhatsApp number.</p><div id="msg"></div>
<div class="field"><label>WhatsApp number</label><input id="phone" inputmode="tel" placeholder="263771234567" autocomplete="username"></div>
<div class="field"><label>Password</label><input id="pw" type="password" autocomplete="current-password"></div>
<button class="btn cta" style="width:100%" id="go">Log in</button><p style="margin-top:16px;text-align:center;font-size:.92rem"><a href="#/reset">Forgot password?</a> · <a href="#/signup">Create account</a></p></div></div>`);
  const go = async () => { const b = $("#go"); b.disabled = true; try { authDone(await api("/api/auth/login", { method: "POST", body: { phone: $("#phone").value, password: $("#pw").value } })); } catch (e) { $("#msg").innerHTML = `<div class="err">${esc(e.message)}</div>`; b.disabled = false; } };
  $("#go").onclick = go; $("#pw").onkeydown = e => e.key === "Enter" && go();
});
route(/^\/reset$/, () => {
  page("", `<div class="wrap"><div class="glass auth"><h2>Reset password</h2><p style="margin-bottom:16px">Send <b>weblink</b> to Fundo AI on WhatsApp, then enter the code you receive.</p><div id="msg"></div>
<div class="field"><label>WhatsApp number</label><input id="phone" inputmode="tel"></div><div class="field"><label>6-digit code</label><input id="code" inputmode="numeric" maxlength="6"></div><div class="field"><label>New password</label><input id="pw" type="password"></div>
<button class="btn cta" style="width:100%" id="go">Set new password</button></div></div>`);
  $("#go").onclick = async () => { try { authDone(await api("/api/auth/reset", { method: "POST", body: { phone: $("#phone").value, code: $("#code").value, password: $("#pw").value } })); } catch (e) { $("#msg").innerHTML = `<div class="err">${esc(e.message)}</div>`; } };
});
route(/^\/signup$/, () => {
  const lv = S.cfg.levels || [];
  const ref = new URLSearchParams(location.search).get("ref") || (() => { try { return sessionStorage.getItem("ref") || ""; } catch (e) { return ""; } })();
  page("", `<div class="wrap"><div class="glass auth" style="max-width:560px"><div style="text-align:center">${robot(110, "happy")}</div><h2 style="text-align:center">Create your free account</h2><p style="text-align:center;margin-bottom:18px">25 chats, 3 images and 1 PDF every day. Free.</p><div id="msg"></div>
<div class="row"><div class="field"><label>Your name</label><input id="name" autocomplete="name"></div><div class="field"><label>WhatsApp number</label><input id="phone" inputmode="tel" placeholder="263771234567"></div></div>
<div class="row"><div class="field"><label>Level</label><select id="lt">${lv.map(l => `<option value="${l.key}" ${l.key === "olevel" ? "selected" : ""}>${esc(l.label)}</option>`).join("")}</select></div><div class="field"><label>Grade / Form</label><select id="grade"></select></div></div>
${schoolBox()}<div class="row"><div class="field"><label>Email (optional)</label><input id="email" type="email"></div><div class="field"><label>Password</label><input id="pw" type="password" autocomplete="new-password" placeholder="6+ characters"></div></div>
<div class="row"><div class="field"><label>Invite code (optional)</label><input id="ref" value="${esc(ref)}"></div><div class="field" id="codebox" hidden><label>WhatsApp code</label><input id="code" inputmode="numeric" maxlength="6" placeholder="Send “weblink” on WhatsApp"></div></div>
<button class="btn cta lg" style="width:100%" id="go">Create account</button><p style="margin-top:14px;text-align:center;font-size:.92rem">Already have an account? <a href="#/login">Log in</a></p></div></div>`);
  const fill = () => { const l = lv.find(x => x.key === $("#lt").value); $("#grade").innerHTML = l.grades.map(g => `<option>${g}</option>`).join(""); }; $("#lt").onchange = fill; fill(); wireSchool();
  $("#go").onclick = async () => { const b = $("#go"); b.disabled = true;
    try { authDone(await api("/api/auth/signup", { method: "POST", body: { name: $("#name").value, phone: $("#phone").value, level_type: $("#lt").value, grade: $("#grade").value, school: $("#school").value, email: $("#email").value, password: $("#pw").value, referral: $("#ref").value, code: $("#code").value } })); }
    catch (e) { $("#msg").innerHTML = `<div class="err">${esc(e.message)}</div>`; if (e.data && e.data.need_code) $("#codebox").hidden = false; b.disabled = false; } };
});
