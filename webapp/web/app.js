"use strict";
const $=s=>document.querySelector(s);
let TOKEN=localStorage.getItem("sag_token")||"";
let busy=false, pollTimer=null, currentRun=null, statusEl=null, toolsEl=null, errEl=null;
let pendingFiles=[];
let attachChips=[];

// ---------- markdown ----------
function esc(s){return (s||"").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;");}
function md(src){
  let s=esc(src);
  s=s.replace(/```(\w*)\n?([\s\S]*?)```/g,(m,l,c)=>"<pre><code>"+c+"</code></pre>");
  s=s.replace(/(^|\n)###\s+(.+)/g,'$1<h3>$2</h3>');
  s=s.replace(/(^|\n)##\s+(.+)/g,'$1<h2>$2</h2>');
  s=s.replace(/(^|\n)#\s+(.+)/g,'$1<h1>$2</h1>');
  s=s.replace(/`([^`\n]+)`/g,'<code>$1</code>');
  s=s.replace(/\*\*([^*\n]+)\*\*/g,'<b>$1</b>');
  s=s.replace(/(https?:\/\/[^\s<)"\]]+)/g,'<a href="$1" target="_blank" rel="noopener">$1</a>');
  s=s.replace(/\n{2,}/g,"<br><br>").replace(/\n/g,"<br>");
  return s;
}
function renderBubble(el,txt){ el.innerHTML = md(txt); }

// ---------- dom ----------
function scrollBottom(){ const l=$("#log"); l.scrollTop=l.scrollHeight; }
function lastAiBubble(){
  const b=document.querySelector("#msgs .msg.ai:last-child .bubble");
  return b;
}
function ensureAiMsg(){
  if(lastAiBubble()) return lastAiBubble();
  const m=document.createElement("div"); m.className="msg ai";
  m.innerHTML='<div class="av">S</div>';
  const b=document.createElement("div"); b.className="bubble"; b.style.minWidth="0";
  m.appendChild(b); $("#msgs").appendChild(m);
  $("#empty").classList.remove("show");
  return b;
}
function addMsg(role,text,files){
  const div=document.createElement("div");
  div.className="msg "+(role==="user"?"user":"ai");
  const av=document.createElement("div"); av.className="av";
  av.textContent = role==="user"?"":"S";
  const bub=document.createElement("div"); bub.className="bubble";
  if(role==="user"){
    if(text){ const p=document.createElement("div"); p.style.whiteSpace="pre-wrap"; p.textContent=text; bub.appendChild(p); }
    (files||[]).forEach(f=>{
      const fl=document.createElement("span"); fl.className="fileline";
      fl.textContent="📎 "+f.name; bub.appendChild(fl);
      if(f.image){ const im=document.createElement("img"); im.className="upimg"; im.src=f.url; bub.appendChild(im); }
    });
  } else {
    renderBubble(bub,text||"");
  }
  div.appendChild(av); div.appendChild(bub);
  $("#msgs").appendChild(div);
  $("#empty").classList.remove("show");
  scrollBottom();
  return bub;
}

// ---------- api ----------
async function api(path,opts={}){
  opts.headers=Object.assign({},opts.headers);
  if(TOKEN) opts.headers["Authorization"]="Bearer "+TOKEN;
  const r=await fetch(path,opts);
  if(r.status===401){ TOKEN=""; localStorage.removeItem("sag_token"); showAuth(); throw new Error("auth"); }
  const j=await r.json().catch(()=>({}));
  if(!r.ok) throw new Error(j.error||("HTTP "+r.status));
  return j;
}

// ---------- auth ----------
function showAuth(){
  $("#auth").classList.add("show");
  $("#autherr").textContent="";
}
function hideAuth(){ $("#auth").classList.remove("show"); }
async function bootAuth(){
  let st;
  try{ st=await api("/api/public"); }
  catch(e){ if(e.message==="auth"||!TOKEN){ showAuth(); } return; }
  if(st.pin_set){
    if(TOKEN){ hideAuth(); start(); }
    else { showAuth(); setAuthMode(true); }
  } else { showAuth(); setAuthMode(false); }
}
function setAuthMode(login){
  $("#auth-title").textContent = login?"Enter your PIN":"Create your PIN";
  $("#auth-sub").textContent = login?"Sign in to open your chat":"First time — pick a 4–8 digit PIN you'll use on every device";
  $("#authnote").style.display = login?"none":"block";
  $("#authnote").textContent = login?"":"This PIN is stored only on this machine. Keep it safe — there's no reset.";
  $("#authbtn").textContent = login?"Unlock":"Set PIN & enter";
}
async function doAuth(){
  const pin=$("#pin").value.trim();
  $("#autherr").textContent="";
  try{
    let st;
    try{ st=await api("/api/public"); }catch(e){ st={pin_set:true}; }
    if(st.pin_set){
      const j=await api("/api/login",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({pin})});
      TOKEN=j.token; localStorage.setItem("sag_token",TOKEN);
      hideAuth(); start();
    } else {
      await api("/api/setup",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({pin})});
      const j=await api("/api/login",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({pin})});
      TOKEN=j.token; localStorage.setItem("sag_token",TOKEN);
      hideAuth(); start();
    }
  }catch(e){ if(e.message!=="auth") $("#autherr").textContent=e.message; }
}
$("#authbtn").onclick=doAuth;
$("#pin").addEventListener("keydown",e=>{ if(e.key==="Enter") doAuth(); });

// ---------- chat ----------
async function start(){
  await loadHistory();
  if(!$("#msgs").children.length) $("#empty").classList.add("show");
}
async function loadHistory(){
  const st=await api("/api/public");
  $("#msgs").innerHTML="";
  (st.chat||[]).forEach(m=>addMsg(m.role,m.content));
}
function setBusy(on){
  busy=on;
  $("#send").style.display=on?"none":"grid";
  $("#stopbtn").style.display=on?"grid":"none";
  $("#sub").textContent = on?"working…":"agent that ships";
}
function setStatus(txt){
  const b=ensureAiMsg();
  if(!statusEl){
    statusEl=document.createElement("div"); statusEl.className="status";
    statusEl.innerHTML='<div class="spin"></div><span></span>';
    b.appendChild(statusEl);
  }
  statusEl.querySelector("span").textContent=txt;
  scrollBottom();
}
function addTool(txt){
  const b=ensureAiMsg();
  if(!toolsEl){ toolsEl=document.createElement("div"); toolsEl.className="tools"; b.appendChild(toolsEl); }
  const c=document.createElement("span"); c.className="toolchip"; c.textContent=txt;
  toolsEl.appendChild(c); scrollBottom();
}
function clearTransient(){
  if(statusEl){ statusEl.remove(); statusEl=null; }
  if(toolsEl){ toolsEl.remove(); toolsEl=null; }
}
async function send(){
  const text=$("#input").value.trim();
  if(!text && !pendingFiles.length) return;
  if(busy) return;
  // upload pending files first
  let fileNotes=[];
  for(const f of pendingFiles){
    const fd=new FormData(); fd.append("file",f);
    const j=await api("/api/upload",{method:"POST",body:fd}).catch(e=>({error:e.message}));
    if(j.path) fileNotes.push(j.path);
  }
  const msgText = text || "Here's a file I attached.";
  addMsg("user",msgText,pendingFiles.map(f=>({name:f.name,image:f.type.startsWith("image/"),url:f.type.startsWith("image/")?URL.createObjectURL(f):null})));
  pendingFiles=[]; renderAttach();
  $("#input").value=""; autoGrow();
  setBusy(true);
  setStatus("Thinking…");
  try{
    const body={message:msgText};
    if(fileNotes.length) body.files=fileNotes;
    const j=await api("/api/chat",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
    currentRun=j.run_id;
    pollRun();
  }catch(e){
    clearTransient();
    if(e.message!=="auth") addMsg("ai","⚠️ "+e.message);
    setBusy(false);
  }
}
async function pollRun(){
  let guard=0;
  try{
    const j=await api("/api/run/"+currentRun);
    // apply events
    for(const ev of j.events||[]){
      if(ev.kind==="progress"){ setStatus(ev.data.text||"Working…"); addTool(ev.data.text||"tool"); }
      if(ev.kind==="result"){
        const b=ensureAiMsg();
        clearTransient();
        renderBubble(b, ev.data.reply);
        setBusy(false);
        currentRun=null;
        return;
      }
      if(ev.kind==="error"){
        clearTransient();
        const b=ensureAiMsg();
        const d=document.createElement("div"); d.className="errline"; d.textContent="⚠️ "+ev.data.text;
        b.appendChild(d);
        addMsg("ai","⚠️ something went wrong: "+ev.data.text);
        setBusy(false);
        currentRun=null;
        return;
      }
    }
    if(j.done){
      if(j.error){ clearTransient(); addMsg("ai","⚠️ "+j.error); }
      setBusy(false); currentRun=null;
    } else if(++guard<3000){
      pollTimer=setTimeout(pollRun,800);
    } else {
      clearTransient();
      addMsg("ai","⚠️ still running — results will appear here shortly.");
      setBusy(false); currentRun=null;
    }
  }catch(e){
    if(e.message==="auth"){ setBusy(false); currentRun=null; return; }
    if(++guard<3000) pollTimer=setTimeout(pollRun,2000);
    else { clearTransient(); setBusy(false); currentRun=null; }
  }
}
async function stop(){
  try{ await api("/api/stop",{method:"POST"}); }catch(e){}
}
async function newChat(){
  if(busy) return;
  try{ await api("/api/reset",{method:"POST"}); }catch(e){}
  $("#msgs").innerHTML="";
  $("#empty").classList.add("show");
}
async function logout(){
  try{ await api("/api/logout",{method:"POST"}); }catch(e){}
  TOKEN=""; localStorage.removeItem("sag_token");
  showAuth();
}

// ---------- attachments ----------
function renderAttach(){
  const row=$("#attachrow");
  row.querySelectorAll(".chip").forEach(c=>c.remove());
  pendingFiles.forEach((f,i)=>{
    const c=document.createElement("span"); c.className="fileline chip";
    c.textContent="📎 "+f.name+" ×";
    c.onclick=()=>{ pendingFiles.splice(i,1); renderAttach(); };
    row.appendChild(c);
  });
}
function addFiles(list){
  Array.from(list).forEach(f=>pendingFiles.push(f));
  renderAttach();
}
function autoGrow(){
  const t=$("#input"); t.style.height="auto";
  t.style.height=Math.min(t.scrollHeight,160)+"px";
}

// ---------- wire up ----------
$("#send").onclick=send;
$("#stopbtn").onclick=stop;
$("#newchat").onclick=newChat;
$("#logout").onclick=logout;
$("#attachbtn").onclick=()=>$("#filein").click();
$("#filein").onchange=e=>{ addFiles(e.target.files); e.target.value=""; };
$("#input").addEventListener("input",autoGrow);
$("#input").addEventListener("keydown",e=>{
  if(e.key==="Enter"&&!e.shiftKey){ e.preventDefault(); send(); }
});
// starter suggestions
const SUGG=["What can you do?","Build me a small web app","Summarise this: ","Write a Python script that"];
SUGG.forEach(s=>{
  const sp=document.createElement("span"); sp.textContent=s;
  sp.onclick=()=>{ $("#input").value=s; $("#input").focus(); };
  $("#sugg").appendChild(sp);
});
// service worker
if("serviceWorker" in navigator) window.addEventListener("load",()=>navigator.serviceWorker.register("/sw.js"));

bootAuth();
