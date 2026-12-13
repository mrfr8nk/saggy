/* Fundo AI web — admin portal (#/admin login, #/admin/…) */
"use strict";
const AD = (p, o = {}) => api("/api/admin" + p, { ...o, admin: true });
const when = t => t ? new Date(t * 1000).toLocaleDateString() : "—";
route(/^\/admin$/, () => {
  if (S.admin) { location.hash = "#/admin/dash"; return; }
  page("", `<div class="wrap"><div class="glass auth"><div style="text-align:center">${robot(100, "think")}</div><h2 style="text-align:center">Admin login</h2><div id="msg" style="margin-top:12px"></div>
<div class="field"><label>Username</label><input id="u" value="admin"></div><div class="field"><label>Password</label><input id="p" type="password"></div><button class="btn cta" style="width:100%" id="go">Log in</button></div></div>`);
  const go = async () => { try { const d = await api("/api/admin/login", { method: "POST", body: { username: $("#u").value, password: $("#p").value } }); S.admin = d.token; store("fundo_admin", d.token, true); location.hash = "#/admin/dash"; } catch (e) { $("#msg").innerHTML = `<div class="err">${esc(e.message)}</div>`; } };
  $("#go").onclick = go; $("#p").onkeydown = e => e.key === "Enter" && go();
});
function adminShell(cur, body) {
  const tabs = [["dash", "Overview"], ["payments", "Payments"], ["uploads", "Uploads"], ["users", "Students"], ["library", "Add to library"], ["requests", "Requests"], ["tools", "Gifts & notices"]];
  $("#app").innerHTML = nav("#/admin") + `<div class="wrap" style="padding:22px 0 40px"><div class="glass card" style="background:linear-gradient(135deg,rgba(31,79,224,.95),rgba(22,60,190,.95));color:#fff;display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin-bottom:16px"><h3 style="color:#fff">Admin portal</h3><div class="tabs" style="margin:0 0 0 auto">${tabs.map(t => `<a class="chip ${cur === t[0] ? "on" : ""}" href="#/admin/${t[0]}">${t[1]}</a>`).join("")}<a class="chip" href="#" id="alo">Log out</a></div></div><div class="glass panel" style="min-height:50vh">${body}</div></div>`;
  $("#alo").onclick = e => { e.preventDefault(); S.admin = null; store("fundo_admin", null, true); location.hash = "#/admin"; };
}
const safe = fn => async (...a) => { try { await fn(...a); } catch (e) { if (e.status !== 401) toast(e.message); } };
route(/^\/admin\/dash$/, safe(async () => {
  const s = await AD("/stats");
  adminShell("dash", `<h2>Overview</h2><div class="kpis" style="margin-top:16px">${[["Students", s.students], ["Active 24h", s.active24h], ["Paid", s.paid], ["Revenue $", s.revenue], ["Proofs waiting", s.proofs], ["Library files", s.library.approved || 0], ["Pending uploads", s.library.pending || 0], ["Question bank", s.questions], ["Open requests", s.requests]].map(k => `<div class="kpi"><b>${k[1]}</b>${k[0]}</div>`).join("")}</div>
<h3>Plans</h3><div class="chips">${Object.entries(s.plans).map(([k, v]) => `<span class="chip">${k}: ${v}</span>`).join("")}</div>
<h3 style="margin-top:18px">System</h3><div class="chips"><span class="chip ${s.mongo ? "on" : ""}">MongoDB mirror: ${s.mongo ? "on" : "off"}</span><span class="chip ${s.unlimited ? "on" : ""}" id="ul">Unlimited for everyone: ${s.unlimited ? "ON" : "off"} (tap to toggle)</span>${s.mongo ? '<span class="chip" id="mp">Pull from Mongo</span><span class="chip" id="mu">Push to Mongo</span>' : ""}</div>`);
  $("#ul").onclick = safe(async () => { await AD("/settings", { method: "POST", body: { unlimited: !s.unlimited } }); render(); });
  if ($("#mp")) { $("#mp").onclick = safe(async () => toast((await AD("/mongo/pull", { method: "POST" })).count + " records pulled")); $("#mu").onclick = safe(async () => toast((await AD("/mongo/push", { method: "POST" })).count + " records queued")); }
}));
route(/^\/admin\/payments$/, safe(async () => {
  const { payments } = await AD("/payments");
  adminShell("payments", `<h2>Payments</h2><div class="tablewrap"><table class="t"><tr><th>#</th><th>Student</th><th>Plan</th><th>$</th><th>Method</th><th>Status</th><th>Proof</th><th></th></tr>${payments.map(p => `<tr><td>${p.id}</td><td>${esc(p.phone)}</td><td>${p.plan}</td><td>${p.amount}</td><td>${p.method}</td><td><b>${p.status}</b></td><td>${p.proof_url ? `<a href="#" data-pr="${p.id}">View</a>` : ""}</td><td>${["proof", "pending"].includes(p.status) ? `<button class="btn cta sm" data-a="approve" data-id="${p.id}">Approve</button> <button class="btn ghost sm" data-a="reject" data-id="${p.id}">Reject</button>` : ""}</td></tr>`).join("")}</table></div>`);
  $$("[data-a]").forEach(b => b.onclick = safe(async () => { await AD("/payments/" + b.dataset.id, { method: "POST", body: { action: b.dataset.a } }); toast("Done"); render(); }));
  $$("[data-pr]").forEach(a => a.onclick = safe(async e => { e.preventDefault(); const r = await fetch("/api/admin/proof/" + a.dataset.pr, { headers: { Authorization: "Bearer " + S.admin } }); window.open(URL.createObjectURL(await r.blob()), "_blank"); }));
}));
route(/^\/admin\/uploads$/, safe(async () => {
  const { items } = await AD("/materials?status=pending");
  adminShell("uploads", `<h2>Pending uploads</h2>${items.length ? `<div class="list" style="margin-top:14px">${items.map(m => `<div class="li"><div class="t">${esc(m.title)}<small>${[m.category, m.level, m.subject, m.year, "by " + m.uploader].filter(Boolean).map(esc).join(" · ")}</small></div><button class="btn cta sm" data-a="approve" data-id="${m.id}">Approve</button><button class="btn ghost sm" data-a="reject" data-id="${m.id}">Reject</button></div>`).join("")}</div>` : "<p>Nothing waiting. 🎉</p>"}`);
  $$("[data-a]").forEach(b => b.onclick = safe(async () => { await AD("/materials/" + b.dataset.id, { method: "POST", body: { action: b.dataset.a } }); render(); }));
}));
route(/^\/admin\/users(\?.*)?$/, safe(async () => {
  const d = await AD("/users" + (location.hash.includes("q=") ? "?q=" + encodeURIComponent(location.hash.split("q=")[1]) : ""));
  adminShell("users", `<h2>Students (${d.total})</h2><div class="field" style="max-width:340px;margin-top:10px"><input id="uq" placeholder="Search name, phone, school (Enter)"></div><div class="tablewrap"><table class="t"><tr><th>Student</th><th>Level</th><th>Plan</th><th>Credits</th><th>Last seen</th><th></th></tr>${d.users.map(u => `<tr><td><b>${esc(u.name || "—")}</b><br><small>${esc(u.phone)} · ${esc(u.school || "")}</small></td><td>${esc(u.level_label || "")} ${esc(u.grade || "")}</td><td>${u.plan}</td><td>${u.credits}</td><td>${when(u.last_active)}</td>
<td><select data-p="${u.phone}"><option value="">Set plan…</option>${S.cfg.plans.map(p => `<option>${p.name}</option>`).join("")}</select> <button class="btn ghost sm" data-b="${u.phone}" data-x="${u.blocked ? "unblock" : "block"}">${u.blocked ? "Unblock" : "Block"}</button></td></tr>`).join("")}</table></div>`);
  $("#uq").onkeydown = e => { if (e.key === "Enter") location.hash = "#/admin/users?q=" + $("#uq").value; };
  $$("[data-p]").forEach(s => s.onchange = safe(async () => { if (s.value) { await AD("/users/" + s.dataset.p, { method: "POST", body: { action: "plan", plan: s.value } }); toast("Plan set"); render(); } }));
  $$("[data-b]").forEach(b => b.onclick = safe(async () => { await AD("/users/" + b.dataset.b, { method: "POST", body: { action: b.dataset.x } }); render(); }));
}));
route(/^\/admin\/library$/, safe(async () => {
  adminShell("library", `<h2>Add a file by link</h2><p style="margin-bottom:14px">Link a file already on the CDN (or any URL). To upload a file itself, use Library → Upload while logged in as the owner number.</p><div id="m"></div>
<div class="row"><div class="field"><label>Type</label><select id="c">${["syllabus", "paper", "marking", "textbook", "notes"].map(c => `<option>${c}</option>`).join("")}</select></div><div class="field"><label>Level</label><select id="l"><option value="primary">Primary</option><option value="olevel" selected>O Level</option><option value="alevel">A Level</option></select></div></div>
<div class="row"><div class="field"><label>Subject</label><input id="s"></div><div class="field"><label>Grade (optional)</label><input id="g"></div></div><div class="row"><div class="field"><label>Year</label><input id="y"></div><div class="field"><label>Paper</label><input id="pp" placeholder="P1"></div></div>
<div class="field"><label>Title</label><input id="t"></div><div class="field"><label>URL</label><input id="u" placeholder="https://mrfranko-cdn.hf.space/…"></div><button class="btn cta" id="go">Add to library</button>`);
  $("#go").onclick = safe(async () => { try { await AD("/materials/add-url", { method: "POST", body: { category: $("#c").value, level: $("#l").value, subject: $("#s").value, grade: $("#g").value, year: $("#y").value, paper: $("#pp").value, title: $("#t").value, url: $("#u").value } }); $("#m").innerHTML = '<div class="ok">Added ✅</div>'; } catch (e) { $("#m").innerHTML = `<div class="err">${esc(e.message)}</div>`; } });
}));
route(/^\/admin\/requests$/, safe(async () => {
  const { requests } = await AD("/requests");
  adminShell("requests", `<h2>Material requests</h2>${requests.length ? `<div class="list" style="margin-top:14px">${requests.map(r => `<div class="li"><div class="t">${esc(r.text)}<small>#${r.id} · ${esc(r.phone)}</small></div><button class="btn cta sm" data-id="${r.id}">Mark done &amp; notify</button></div>`).join("")}</div>` : "<p>No open requests.</p>"}`);
  $$("[data-id]").forEach(b => b.onclick = safe(async () => { await AD(`/requests/${b.dataset.id}/close`, { method: "POST" }); render(); }));
}));
route(/^\/admin\/tools$/, safe(async () => {
  adminShell("tools", `<div class="grid g3"><div class="glass card"><h3>Create gift code</h3><div class="field" style="margin-top:10px"><label>Plan</label><select id="gp">${S.cfg.plans.filter(p => p.price).map(p => `<option>${p.name}</option>`).join("")}</select></div><div class="field"><label>Uses</label><input id="gu" type="number" value="1" min="1"></div><button class="btn cta sm" id="gg">Create</button><p id="gr" style="margin-top:10px;font-weight:800;font-size:1.2rem;color:var(--navy)"></p></div>
<div class="glass card"><h3>Post a notice</h3><div class="field" style="margin-top:10px"><textarea id="an" rows="4" placeholder="Shown on every student's dashboard"></textarea></div><button class="btn blue sm" id="ap">Publish</button></div></div>`);
  $("#gg").onclick = safe(async () => { $("#gr").textContent = (await AD("/gift", { method: "POST", body: { plan: $("#gp").value, uses: +$("#gu").value } })).code; });
  $("#ap").onclick = safe(async () => { await AD("/announce", { method: "POST", body: { text: $("#an").value } }); toast("Published"); $("#an").value = ""; });
}));
