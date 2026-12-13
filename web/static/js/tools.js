/* Fundo AI web — student app: dashboard, chat, study tools, library, plans, account */
"use strict";
const NAVI = [["", "home", "Dashboard"], ["chat", "chat", "Chat"], ["project", "project", "Project PDF"], ["notebook", "notebook", "AI Notebook"], ["mock", "mock", "Mock exams"], ["quiz", "quiz", "Flash quiz"],
  ["library", "library", "Library"], ["image", "image", "Images"], ["voice", "voice", "Voice"], ["plans", "plans", "Plans"], ["account", "account", "Account"]];
function shell(cur, title, sub, body) {
  const u = S.user;
  $("#app").innerHTML = nav("#/app") + `<div class="wrap shell"><aside class="glass side"><div class="me"><b>${esc(u.name || "Student")}</b>${esc(u.level_label || "")} ${esc(u.grade || "")}<br><span style="color:var(--royal);font-weight:700">${u.plan}</span>${u.expires ? " · until " + esc(u.expires) : ""}</div>
${NAVI.map(n => `<a href="#/app${n[0] ? "/" + n[0] : ""}" class="${cur === n[0] ? "on" : ""}">${ico(n[1])}${n[2]}</a>`).join("")}<a href="#" id="lo">${ico("out")}Log out</a></aside>
<main class="glass panel"><h2>${title}</h2><p class="sub">${sub || ""}</p>${body}</main></div>`;
  $("#lo").onclick = e => { e.preventDefault(); logout(); };
}
async function refreshMe() { try { S.user = (await api("/api/me")).user; } catch (e) {} }
const meter = (k, label) => { const x = S.user.usage[k]; if (S.user.unlimited || x.limit == null) return `<div class="stat"><span>${label}</span><span>Unlimited</span></div><div class="bar"><i style="width:100%"></i></div>`;
  const used = Math.max(0, x.limit - x.left); return `<div class="stat"><span>${label}</span><span>${x.left.toLocaleString()} left ${x.per === "day" ? "today" : "this month"}</span></div><div class="bar"><i style="width:${Math.min(100, used / x.limit * 100)}%"></i></div>`; };
const opts = (arr, sel) => arr.map(a => `<option ${a === sel ? "selected" : ""}>${esc(a)}</option>`).join("");

/* background job runner: polls until done, shows spinner + result */
async function runJob(start, box, btn) {
  btn && (btn.disabled = true);
  box.innerHTML = `<div class="loader"><div class="spin"></div><div><b id="jp">Starting…</b><br><small style="color:var(--muted)">Big documents take 1–2 minutes. You can keep this page open.</small></div></div>`;
  try {
    const { job } = await start();
    for (let i = 0; i < 400; i++) {
      await new Promise(r => setTimeout(r, 2200));
      const j = await api("/api/jobs/" + job); const p = $("#jp"); if (p) p.textContent = j.progress;
      if (j.status === "error") throw new Error(j.error + " Nothing was counted against your limit.");
      if (j.status === "done") {
        await refreshMe();
        box.innerHTML = `<div class="result"><b>✅ Ready!</b>${j.text ? `<p style="margin:6px 0 12px">${esc(j.text)}</p>` : ""}<div id="files" style="display:flex;gap:10px;flex-wrap:wrap;margin-top:10px"></div></div>`;
        const fx = $("#files");
        for (const f of j.files) {
          const url = `/api/jobs/${job}/file/${f.index}`;
          if (f.kind === "image") { const b = await fetchBlob(url); fx.insertAdjacentHTML("beforebegin", `<img class="shot" src="${URL.createObjectURL(b)}" alt="">`); }
          if (f.kind === "audio") { const b = await fetchBlob(url); fx.insertAdjacentHTML("beforebegin", `<audio controls autoplay src="${URL.createObjectURL(b)}" style="width:100%"></audio>`); }
          const a = document.createElement("button"); a.className = "btn cta sm"; a.innerHTML = ico("download", "") .replace("<svg", '<svg width="16" height="16" fill="none" stroke="currentColor" stroke-width="2"') + " " + esc(f.name);
          a.onclick = () => saveFile(url + "?dl=1", f.name).catch(e => toast(e.message)); fx.appendChild(a);
          if (f.kind === "pdf") { const v = document.createElement("button"); v.className = "btn ghost sm"; v.textContent = "Preview"; v.onclick = () => saveFile(url, f.name, true).catch(e => toast(e.message)); fx.appendChild(v); }
        }
        btn && (btn.disabled = false); return;
      }
    }
    throw new Error("This is taking too long. Please try again.");
  } catch (e) {
    box.innerHTML = `<div class="err" style="margin-top:16px">${esc(e.message)}${e.data && e.data.limit ? ' <a href="#/app/plans"><b>See plans</b></a>' : ""}</div>`; btn && (btn.disabled = false);
  }
}

/* dashboard */
route(/^\/app$/, () => {
  const u = S.user; const notes = (S.notices || []).slice(-2).reverse();
  const T = [["chat", "c1", "Chat with Fundo AI", "Ask anything"], ["project", "c2", "Project PDF", "ZIMSEC school-based"], ["notebook", "c4", "AI Notebook", "Revision notes"], ["mock", "c3", "Mock exam", "Real past-paper questions"],
    ["quiz", "c5", "Flash quiz", "Test yourself"], ["library", "c6", "Library", "Papers & books"], ["image", "c1", "Generate image", "Describe it"], ["voice", "c2", "Voice reply", "Hear it read out"]];
  shell("", `Hi ${esc((u.name || "there").split(" ")[0])} 👋`, "What would you like to do today?", `
${notes.map(n => `<div class="ok">📢 ${esc(n.text)}</div>`).join("")}
<div style="display:grid;grid-template-columns:1.4fr 1fr;gap:16px" class="dash"><div class="tools">${T.map(t => `<a class="glass card hover tool" href="#/app/${t[0]}">${tile(t[0], t[1])}<h3>${t[2]}</h3><p>${t[3]}</p></a>`).join("")}</div>
<div class="glass card" style="align-self:start"><h3>Your plan: ${u.plan}</h3>${meter("chat", "Chats")}${meter("image", "Images")}${meter("pdf", "PDFs")}${meter("mock", "Mock exams")}
<p style="margin-top:14px;font-size:.88rem">🎁 Bonus: ${u.bonus.chats} chats · ${u.bonus.images} images · ${u.bonus.pdfs} PDFs${u.credits ? ` · 💳 ${u.credits.toLocaleString()} credits` : ""}</p>
${u.plan === "FREE" ? `<a class="btn cta sm" style="margin-top:12px" href="#/app/plans">Upgrade</a>` : ""}</div></div>
<style>@media(max-width:1000px){.dash{grid-template-columns:1fr!important}}</style>`);
});

/* chat */
const CHAT = []; 
route(/^\/app\/chat$/, () => {
  shell("chat", "Chat with Fundo AI", "Ask any question. Maths is shown with proper notation.", `<div class="chat"><div class="msgs" id="msgs"></div>
<div class="chips" id="chips">${["Explain Newton's laws simply", "Solve 2x² − 5x + 2 = 0", "Summarise photosynthesis for Form 2", "Tips for ZIMSEC Maths Paper 2"].map(c => `<span class="chip">${c}</span>`).join("")}</div>
<div class="composer"><textarea id="q" rows="1" placeholder="Type your question…"></textarea><button class="btn cta" id="send">${ico("send", "").replace("<svg", '<svg width="18" height="18" fill="none" stroke="currentColor" stroke-width="2"')}</button></div></div>`);
  const box = $("#msgs"), add = (role, text) => { const d = document.createElement("div"); d.className = "msg " + (role === "user" ? "u" : "a"); d.innerHTML = role === "user" ? esc(text).replace(/\n/g, "<br>") : md(text); box.appendChild(d); typeset(d); box.scrollTop = box.scrollHeight; return d; };
  if (!CHAT.length) CHAT.push({ role: "assistant", content: `Hi ${(S.user.name || "").split(" ")[0] || "there"}! I'm Fundo AI. Ask me anything, or pick a tool from the menu. 🚀` });
  CHAT.forEach(m => add(m.role, m.content));
  const go = async () => { const q = $("#q"), t = q.value.trim(); if (!t) return; q.value = ""; CHAT.push({ role: "user", content: t }); add("user", t);
    const w = document.createElement("div"); w.className = "msg a"; w.innerHTML = '<span class="typing"><i></i><i></i><i></i></span>'; box.appendChild(w); box.scrollTop = box.scrollHeight; $("#send").disabled = true;
    try { const d = await api("/api/chat", { method: "POST", body: { messages: CHAT.slice(-14) } }); w.remove(); CHAT.push({ role: "assistant", content: d.reply }); const m = add("assistant", d.reply);
      const a = document.createElement("div"); a.style.cssText = "margin-top:8px"; a.innerHTML = `<button class="chip">🔊 Read aloud</button>`; a.firstChild.onclick = () => { location.hash = "#/app/voice"; VOICE_TEXT = d.reply; }; m.appendChild(a);
      if (d.notice) toast(d.notice); refreshMe(); }
    catch (e) { w.className = "msg a"; w.innerHTML = `<span style="color:#b42318">${esc(e.message)}</span>${e.data && e.data.limit ? ' <a href="#/app/plans"><b>Upgrade</b></a>' : ""}`; CHAT.pop(); }
    $("#send").disabled = false; };
  $("#send").onclick = go; $("#q").onkeydown = e => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); go(); } };
  $$("#chips .chip").forEach(c => c.onclick = () => { $("#q").value = c.textContent; go(); });
});

/* image */
route(/^\/app\/image$/, () => {
  shell("image", "Generate images", "Describe a diagram, poster or illustration.", `<div class="field"><label>What should I draw?</label><textarea id="p" rows="3" placeholder="A colourful diagram of the water cycle for Grade 5"></textarea></div><button class="btn cta" id="go">Generate</button><div id="out"></div>`);
  $("#go").onclick = e => runJob(() => api("/api/image", { method: "POST", body: { prompt: $("#p").value } }), $("#out"), e.target);
});
/* project */
route(/^\/app\/project$/, () => {
  const u = S.user;
  shell("project", "ZIMSEC project PDF", "A full school-based project in 6 stages, written for your level, with a poster.", `<div class="row"><div class="field"><label>Subject</label><input id="s" placeholder="e.g. Geography, Agriculture, Maths"></div><div class="field"><label>Topic (optional)</label><input id="t" placeholder="e.g. Soil erosion in my community"></div></div>
<div class="field" style="max-width:260px"><label>Grade / Form</label><select id="g">${opts(((S.cfg.levels.find(l => l.key === u.level_type) || S.cfg.levels[1]).grades), u.grade)}</select></div><button class="btn cta" id="go">Create project PDF</button><div id="out"></div>`);
  $("#go").onclick = e => runJob(() => api("/api/project", { method: "POST", body: { subject: $("#s").value, topic: $("#t").value, grade: $("#g").value } }), $("#out"), e.target);
});
/* notebook */
route(/^\/app\/notebook$/, () => {
  shell("notebook", "AI Notebook", "Exam-focused revision notes as a PDF with worked examples and exam tips.", `<div class="row"><div class="field"><label>Subject</label><input id="s" placeholder="Physics"></div><div class="field"><label>Topic</label><input id="t" placeholder="Electric circuits"></div></div>
<div class="field" style="max-width:260px"><label>Exam board</label><select id="b"><option>ZIMSEC</option><option>Cambridge</option></select></div><button class="btn cta" id="go">Create notes</button><div id="out"></div>`);
  $("#go").onclick = e => runJob(() => api("/api/notebook", { method: "POST", body: { subject: $("#s").value, topic: $("#t").value, board: $("#b").value } }), $("#out"), e.target);
});
/* mock */
route(/^\/app\/mock$/, async () => {
  shell("mock", "Mock exams", "Built from real past-paper questions in our bank (AI fills any gap), with a marking scheme.", `<div class="tabs"><span class="chip on" id="m1">Guided</span><span class="chip" id="m2">Describe it</span></div><div id="f"></div><div id="out"></div>`);
  const o = await api("/api/exams/options").catch(() => ({ boards: ["ZIMSEC"], levels: { ZIMSEC: ["O-Level"] } })); const f = $("#f");
  const guided = () => { f.innerHTML = `<div class="row"><div class="field"><label>Board</label><select id="b">${opts(o.boards)}</select></div><div class="field"><label>Level</label><select id="l"></select></div></div><div class="row"><div class="field"><label>Subject</label><select id="s"></select></div><div class="field"><label>Paper</label><select id="pp"></select></div></div>
<div class="row"><div class="field"><label>Topics (optional, comma separated)</label><input id="tp" placeholder="algebra, graphs"></div><div class="field"><label>Total marks (optional)</label><input id="mk" type="number" min="10" max="100"></div></div><button class="btn cta" id="go">Build exam + marking scheme</button>`;
    const lv = () => { $("#l").innerHTML = opts(o.levels[$("#b").value] || []); sub(); }, sub = async () => { const d = await api(`/api/exams/options?board=${$("#b").value}&level=${$("#l").value}`).catch(() => ({ subjects: [] })); $("#s").innerHTML = d.subjects.map(s => `<option value="${esc(s)}">${esc(s)}${d.banked && d.banked[s] ? " ✅ " + d.banked[s] + " real Qs" : ""}</option>`).join(""); pp(); },
      pp = async () => { const d = await api(`/api/exams/papers?board=${$("#b").value}&level=${$("#l").value}&subject=${encodeURIComponent($("#s").value)}`).catch(() => ({ papers: [] })); $("#pp").innerHTML = d.papers.map(p => `<option>${esc(p.name)}</option>`).join("") || "<option value=''>Paper 1</option>"; };
    $("#b").onchange = lv; $("#l").onchange = sub; $("#s").onchange = pp; lv();
    $("#go").onclick = e => runJob(() => api("/api/mock", { method: "POST", body: { board: $("#b").value, level: $("#l").value, subject: $("#s").value, paper: $("#pp").value, topics: $("#tp").value, marks: $("#mk").value || 0 } }), $("#out"), e.target); };
  const free = () => { f.innerHTML = `<div class="field"><label>Tell me what you want</label><textarea id="r" rows="3" placeholder="Maths paper 1 on algebra and graphs, 50 marks"></textarea></div><button class="btn cta" id="go">Build it</button>`;
    $("#go").onclick = e => runJob(() => api("/api/mock", { method: "POST", body: { request: $("#r").value } }), $("#out"), e.target); };
  $("#m1").onclick = () => { $("#m1").classList.add("on"); $("#m2").classList.remove("on"); guided(); }; $("#m2").onclick = () => { $("#m2").classList.add("on"); $("#m1").classList.remove("on"); free(); }; guided();
});
/* quiz */
route(/^\/app\/quiz$/, () => {
  shell("quiz", "Flash quiz", "Five quick questions with explanations.", `<div class="row"><div class="field"><label>Subject</label><input id="s" placeholder="Biology"></div><div class="field"><label>Topic (optional)</label><input id="t" placeholder="Cell structure"></div></div><button class="btn cta" id="go">Start quiz</button><div id="out"></div>`);
  $("#go").onclick = async e => { const b = e.target; b.disabled = true; $("#out").innerHTML = `<div class="loader"><div class="spin"></div><b>Preparing your quiz…</b></div>`;
    try { const { questions } = await api("/api/quiz", { method: "POST", body: { subject: $("#s").value, topic: $("#t").value, n: 5 } }); let score = 0, done = 0;
      $("#out").innerHTML = `<div style="margin-top:18px" id="qs">${questions.map((q, i) => `<div class="quiz-q"><b>${i + 1}. ${esc(q.question)}</b>${q.options.map((o, j) => `<button class="opt" data-q="${i}" data-j="${j}">${esc(o)}</button>`).join("")}<p class="ex" hidden style="margin-top:8px;font-size:.9rem"></p></div>`).join("")}<div id="sc"></div></div>`; typeset($("#out"));
      $$(".opt").forEach(o => o.onclick = () => { const i = +o.dataset.q, q = questions[i], card = o.parentElement; if (card.dataset.d) return; card.dataset.d = 1; done++;
        $$(".opt", card).forEach((x, j) => x.classList.add(j === q.answer ? "good" : x === o ? "bad" : "x")); if (+o.dataset.j === q.answer) score++;
        const ex = $(".ex", card); ex.hidden = false; ex.textContent = q.explanation; if (done === questions.length) $("#sc").innerHTML = `<div class="result"><b>Score: ${score}/${questions.length}</b> ${score === questions.length ? "🏆 Perfect!" : score >= 3 ? "👏 Nice work!" : "💪 Keep practising!"}</div>`; });
      refreshMe(); } catch (er) { $("#out").innerHTML = `<div class="err" style="margin-top:16px">${esc(er.message)}</div>`; } b.disabled = false; };
});
/* voice */
let VOICE_TEXT = "";
route(/^\/app\/voice$/, () => {
  shell("voice", "Voice reply", "Paste any text (or an answer from chat) and I'll read it out.", `<div class="field"><label>Text to read</label><textarea id="t" rows="6" placeholder="Paste text here…"></textarea></div><button class="btn cta" id="go">Read it to me</button><div id="out"></div>`);
  $("#t").value = VOICE_TEXT.replace(/[*#$\\]/g, "").slice(0, 1500); VOICE_TEXT = "";
  $("#go").onclick = e => runJob(() => api("/api/speak", { method: "POST", body: { text: $("#t").value } }), $("#out"), e.target);
});

/* library */
const LIB = { cat: "", lvl: "", grade: "", subj: "", meta: null };
route(/^\/app\/library$/, async () => {
  LIB.meta = LIB.meta || await api("/api/library/meta").catch(() => ({ categories: {}, levels: [] }));
  const draw = async () => {
    const m = LIB.meta, lvl = m.levels.find(l => l.key === LIB.lvl);
    const crumbs = `<div class="crumbs"><a data-s="0">Library</a>${LIB.cat ? `<span>›</span><a data-s="1">${esc(m.categories[LIB.cat])}</a>` : ""}${LIB.lvl ? `<span>›</span><a data-s="2">${esc(lvl.label)}</a>` : ""}${LIB.grade ? `<span>›</span><a data-s="3">${esc(LIB.grade)}</a>` : ""}${LIB.subj ? `<span>›</span><b>${esc(LIB.subj)}</b>` : ""}</div>`;
    let body = "";
    if (!LIB.cat) body = `<div class="field"><input id="sq" placeholder="🔎 Search e.g. 2022 maths paper 1"></div><div id="sr"></div><div class="tools">${Object.entries(m.categories).map(([k, v], i) => `<div class="glass card hover tool" data-cat="${k}">${tile(["syllabus", "paper", "marking", "textbook", "notes"].includes(k) ? ["book", "project", "check", "library", "notebook"][["syllabus", "paper", "marking", "textbook", "notes"].indexOf(k)] : "book", "c" + (i % 6 + 1))}<h3>${esc(v)}</h3></div>`).join("")}</div>
<div class="glass card" style="margin-top:18px;display:flex;gap:12px;flex-wrap:wrap;align-items:center;justify-content:space-between"><div><b>Share a resource</b><p style="font-size:.9rem">Upload a paper or notes. Every 3 approved uploads earns bonus credits.</p></div><button class="btn ghost" id="up">${ico("upload", "").replace("<svg", '<svg width="18" height="18" fill="none" stroke="currentColor" stroke-width="2"')} Upload</button></div>`;
    else if (!LIB.lvl) body = `<div class="tools">${m.levels.map((l, i) => `<div class="glass card hover tool" data-lvl="${l.key}">${tile("cap", "c" + (i + 1))}<h3>${esc(l.label)}</h3></div>`).join("")}</div>`;
    else if (!LIB.grade && lvl.grades.length > 2 && !LIB.skip) body = `<div class="chips"><span class="chip on" data-grade="*">All forms / grades</span>${lvl.grades.map(g => `<span class="chip" data-grade="${g}">${g}</span>`).join("")}</div>`;
    else if (!LIB.subj) { const d = await api(`/api/library/subjects?category=${LIB.cat}&level=${LIB.lvl}&grade=${encodeURIComponent(LIB.grade)}`).catch(() => ({ subjects: [] }));
      body = `<p style="margin-bottom:10px">✅ = has files. Pick a subject, or tap one without files to request it.</p><div class="chips">${d.subjects.map(s => `<span class="chip" data-subj="${esc(s.name)}" data-has="${s.has ? 1 : 0}">${s.has ? "✅ " : ""}${esc(s.name)}</span>`).join("")}</div>`; }
    else { const d = await api(`/api/library/list?category=${LIB.cat}&level=${LIB.lvl}&grade=${encodeURIComponent(LIB.grade)}&subject=${encodeURIComponent(LIB.subj)}`).catch(() => ({ items: [] }));
      body = d.items.length ? `<div class="list">${d.items.map((it, i) => resItem(it, i + 1)).join("")}</div>` : `<div class="result" style="background:rgba(0,200,240,.08);border-color:rgba(0,200,240,.3)">No ${esc(LIB.subj)} files yet. <button class="btn blue sm" id="rq">Request it</button></div>`; }
    $("#lib").innerHTML = crumbs + body; wire();
  };
  const resItem = (it, n) => `<div class="li"><div class="n">${n}</div><div class="t">${esc(it.title)}<small>${[it.subject, it.year, it.paper, it.grade].filter(Boolean).map(esc).join(" · ")}</small></div><button class="btn ghost sm" data-v="${it.id}">View</button><button class="btn cta sm" data-d="${it.id}" data-n="${esc(it.title)}">${ico("download", "").replace("<svg", '<svg width="16" height="16" fill="none" stroke="currentColor" stroke-width="2"')}</button></div>`;
  const wire = () => {
    $$("[data-s]").forEach(a => a.onclick = () => { const s = +a.dataset.s; if (s < 3) LIB.subj = ""; if (s < 3) LIB.grade = ""; if (s < 2) LIB.lvl = ""; if (s < 1) LIB.cat = ""; draw(); });
    $$("[data-cat]").forEach(c => c.onclick = () => { LIB.cat = c.dataset.cat; draw(); });
    $$("[data-lvl]").forEach(c => c.onclick = () => { LIB.lvl = c.dataset.lvl; LIB.grade = ""; LIB.skip = false; const l = LIB.meta.levels.find(x => x.key === LIB.lvl); if (l.grades.length <= 2) LIB.skip = true; draw(); });
    $$("[data-grade]").forEach(c => c.onclick = () => { LIB.grade = c.dataset.grade === "*" ? "" : c.dataset.grade; LIB.skip = true; draw(); });
    $$("[data-subj]").forEach(c => c.onclick = async () => { LIB.subj = c.dataset.subj; if (c.dataset.has === "0") { draw(); } else draw(); });
    $$("[data-d]").forEach(b => b.onclick = () => saveFile("/api/library/download/" + b.dataset.d, b.dataset.n + ".pdf").catch(e => toast(e.message)));
    $$("[data-v]").forEach(b => b.onclick = () => saveFile("/api/library/download/" + b.dataset.v + "?view=1", "file", true).catch(e => toast(e.message)));
    const rq = $("#rq"); if (rq) rq.onclick = async () => { try { const d = await api("/api/library/request", { method: "POST", body: { text: `${LIB.cat} / ${LIB.lvl} ${LIB.grade} / ${LIB.subj}` } }); toast(d.message); } catch (e) { toast(e.message); } };
    const sq = $("#sq"); if (sq) { let t; sq.oninput = () => { clearTimeout(t); t = setTimeout(async () => { const q = sq.value.trim(); if (q.length < 2) { $("#sr").innerHTML = ""; return; } const d = await api("/api/library/search?q=" + encodeURIComponent(q)).catch(() => ({ items: [] }));
      $("#sr").innerHTML = d.items.length ? `<div class="list" style="margin-bottom:18px">${d.items.map((it, i) => resItem(it, i + 1)).join("")}</div>` : `<p style="margin-bottom:14px">No match. <a href="#" id="rq2">Request “${esc(q)}”</a></p>`; wire2(); }, 300); }; }
    const up = $("#up"); if (up) up.onclick = uploadDialog;
  };
  const wire2 = () => { $$("#sr [data-d]").forEach(b => b.onclick = () => saveFile("/api/library/download/" + b.dataset.d, b.dataset.n + ".pdf").catch(e => toast(e.message))); $$("#sr [data-v]").forEach(b => b.onclick = () => saveFile("/api/library/download/" + b.dataset.v + "?view=1", "f", true).catch(e => toast(e.message)));
    const r = $("#rq2"); if (r) r.onclick = async e => { e.preventDefault(); try { toast((await api("/api/library/request", { method: "POST", body: { text: $("#sq").value } })).message); } catch (x) { toast(x.message); } }; };
  shell("library", "Study library", "Syllabuses, past papers, marking schemes and textbooks.", `<div id="lib"></div>`); draw();
});
function uploadDialog() {
  const cats = LIB.meta.categories;
  $("#lib").insertAdjacentHTML("afterbegin", `<div class="glass card" id="upf" style="margin-bottom:16px"><h3>Upload a resource</h3><div class="row" style="margin-top:12px"><div class="field"><label>File (PDF, DOCX, image, max 25 MB)</label><input type="file" id="uf"></div><div class="field"><label>Type</label><select id="uc">${Object.entries(cats).map(([k, v]) => `<option value="${k}">${esc(v)}</option>`).join("")}</select></div></div>
<div class="row"><div class="field"><label>Title</label><input id="ut" placeholder="November 2022 P1"></div><div class="field"><label>Subject</label><input id="us"></div></div><div class="row"><div class="field"><label>Level</label><select id="ul"><option value="primary">Primary</option><option value="olevel" selected>O Level</option><option value="alevel">A Level</option></select></div><div class="field"><label>Year</label><input id="uy" maxlength="4"></div></div>
<button class="btn cta" id="ug">Send for review</button> <span id="um"></span></div>`);
  $("#ug").onclick = async () => { const f = $("#uf").files[0]; if (!f) return toast("Choose a file first."); const fd = new FormData(); fd.append("file", f); fd.append("category", $("#uc").value); fd.append("title", $("#ut").value); fd.append("subject", $("#us").value); fd.append("level", $("#ul").value); fd.append("year", $("#uy").value);
    try { const d = await api("/api/library/upload", { method: "POST", form: fd }); $("#um").innerHTML = `<span class="ok" style="display:inline-block">${esc(d.message)}</span>`; } catch (e) { $("#um").innerHTML = `<span class="err" style="display:inline-block">${esc(e.message)}</span>`; } };
}

/* plans / payments */
route(/^\/app\/plans$/, async () => {
  const u = S.user, pc = S.cfg, ms = pc.manual || {};
  shell("plans", "Plans & payments", `You're on <b>${u.plan}</b>${u.expires ? " until " + esc(u.expires) : ""}. Plans last 30 days.`, `<div class="grid g4">${planCards(p => p.price ? (p.name === u.plan ? `<span class="btn ghost" style="pointer-events:none">Current plan</span>` : `<button class="btn ${p.name === "BASIC" ? "cta" : "ghost"}" data-pay="${p.name}">Choose ${p.name}</button>`) : "")}</div>
<div id="payf"></div>
<div class="grid g3" style="margin-top:22px"><div class="glass card"><h3>🎁 Gift code</h3><div class="field" style="margin-top:10px"><input id="gc" placeholder="ABCD2345"></div><button class="btn blue sm" id="rg">Redeem</button></div>
<div class="glass card"><h3>👥 Invite friends</h3><p style="font-size:.9rem;margin:8px 0">Both of you benefit: +5 chats, +2 images and +1 PDF for you per friend.</p><input readonly id="rl" value="${location.origin}/?ref=${esc(u.referral_code)}#/signup"><button class="btn ghost sm" style="margin-top:8px" id="cp">Copy link</button><p style="font-size:.85rem;margin-top:8px">Friends invited: <b>${u.referrals}</b></p></div></div>`);
  $$("[data-pay]").forEach(b => b.onclick = () => payForm(b.dataset.pay)); $("#cp").onclick = () => { $("#rl").select(); try { navigator.clipboard.writeText($("#rl").value); } catch (e) {} toast("Link copied"); };
  $("#rg").onclick = async () => { try { const d = await api("/api/redeem", { method: "POST", body: { code: $("#gc").value } }); S.user = d.user; toast(d.message); render(); } catch (e) { toast(e.message); } };
  function payForm(plan) {
    const price = pc.plans.find(p => p.name === plan).price;
    $("#payf").innerHTML = `<div class="glass card" style="margin-top:22px"><h3>Pay for ${plan} — $${price}</h3><div class="tabs" style="margin-top:12px">${pc.paynow ? '<span class="chip on" id="t1">EcoCash (instant)</span>' : ""}<span class="chip ${pc.paynow ? "" : "on"}" id="t2">Send proof of payment</span></div><div id="pb"></div></div>`; $("#payf").scrollIntoView({ behavior: "smooth" });
    const eco = () => { $("#pb").innerHTML = `<div class="field"><label>EcoCash number</label><input id="en" inputmode="tel" placeholder="0771234567"></div><button class="btn cta" id="pn">Send payment prompt</button><div id="pm"></div>`;
      $("#pn").onclick = async e => { e.target.disabled = true; try { const d = await api("/api/pay/paynow", { method: "POST", body: { plan, ecocash: $("#en").value } }); $("#pm").innerHTML = `<div class="loader"><div class="spin"></div><div>${esc(d.instructions)}<br><small>Waiting for confirmation…</small></div></div>`;
        for (let i = 0; i < 80; i++) { await new Promise(r => setTimeout(r, 4000)); const s = await api("/api/pay/status/" + d.payment); if (s.status === "paid") { S.user = s.user; toast("Payment confirmed! 🎉"); return render(); } if (s.status === "rejected" || s.status === "failed") throw new Error("Payment was not completed."); } }
        catch (er) { $("#pm").innerHTML = `<div class="err" style="margin-top:12px">${esc(er.message)} ${er.data && er.data.fallback_manual ? "Use “Send proof of payment” instead." : ""}</div>`; e.target.disabled = false; } }; };
    const man = () => { $("#pb").innerHTML = `<p style="margin-bottom:12px">Send <b>$${price}</b> by EcoCash${ms.ecocash ? ` to <b>${esc(ms.ecocash)}</b>` : ""}${ms.name ? ` (${esc(ms.name)})` : ""}, then upload the screenshot. An admin approves it and your plan is activated.</p><div class="field"><label>Screenshot (PNG, JPG or PDF)</label><input type="file" id="pf" accept="image/*,.pdf"></div><div class="field"><label>Note (optional)</label><input id="pn2"></div><button class="btn cta" id="ps">Submit proof</button><div id="pm"></div>`;
      $("#ps").onclick = async () => { const f = $("#pf").files[0]; if (!f) return toast("Attach your screenshot."); const fd = new FormData(); fd.append("plan", plan); fd.append("file", f); fd.append("note", $("#pn2").value);
        try { const d = await api("/api/pay/proof", { method: "POST", form: fd }); $("#pm").innerHTML = `<div class="ok" style="margin-top:12px">${esc(d.message)}</div>`; } catch (e) { $("#pm").innerHTML = `<div class="err" style="margin-top:12px">${esc(e.message)}</div>`; } }; };
    if (pc.paynow) { eco(); $("#t1").onclick = () => { $("#t1").classList.add("on"); $("#t2").classList.remove("on"); eco(); }; $("#t2").onclick = () => { $("#t2").classList.add("on"); $("#t1").classList.remove("on"); man(); }; } else man();
  }
});
/* account */
route(/^\/app\/account$/, () => {
  const u = S.user;
  shell("account", "Account", "Your profile and support.", `<div id="m"></div><div class="row"><div class="field"><label>Name</label><input id="n" value="${esc(u.name)}"></div><div class="field"><label>Email</label><input id="e" value="${esc(u.email)}"></div></div>
<div class="row"><div class="field"><label>Level</label><select id="lt">${S.cfg.levels.map(l => `<option value="${l.key}" ${l.key === u.level_type ? "selected" : ""}>${esc(l.label)}</option>`).join("")}</select></div><div class="field"><label>Grade / Form</label><select id="gr"></select></div></div>${schoolBox()}
<button class="btn cta" id="sv">Save changes</button><hr style="border:0;border-top:1px solid var(--line);margin:26px 0"><h3>Contact support</h3><div class="field" style="margin-top:10px"><textarea id="st" rows="3" placeholder="How can we help?"></textarea></div><button class="btn blue sm" id="ss">Send</button>
<p style="margin-top:20px;font-size:.88rem">Phone: ${esc(u.phone)} · Uploads approved: ${u.uploads_approved}</p>`);
  $("#school").value = u.school; wireSchool();
  const fill = () => { const l = S.cfg.levels.find(x => x.key === $("#lt").value); $("#gr").innerHTML = opts(l.grades, u.grade); }; $("#lt").onchange = fill; fill();
  $("#sv").onclick = async () => { try { const d = await api("/api/me", { method: "PUT", body: { name: $("#n").value, email: $("#e").value, school: $("#school").value, level_type: $("#lt").value, grade: $("#gr").value } }); S.user = d.user; $("#m").innerHTML = '<div class="ok">Saved ✅</div>'; } catch (e) { $("#m").innerHTML = `<div class="err">${esc(e.message)}</div>`; } };
  $("#ss").onclick = async () => { try { const d = await api("/api/support", { method: "POST", body: { text: $("#st").value } }); toast("Sent. Ref #" + d.ref); $("#st").value = ""; } catch (e) { toast(e.message); } };
});
["chat", "image", "project", "notebook", "mock", "quiz", "voice", "library", "plans", "account"].forEach(() => {});
