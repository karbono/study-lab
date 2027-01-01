// Loaded before either reader. Never copy exception text, URLs or the user agent.
(() => {
  "use strict";
  const request = window.fetch.bind(window), key = "study-report-buffer";
  const views = "academy plan path lessons scenarios practice recall mock find notes weak sessions reference settings help create labs target coverage practise exams credits ai backup updates reports inbox home drills exam progress route search overview today chapters mocks howto sander ex200 lab".split(" ");
  const messages = { Error:"Script failed", TypeError:"Invalid type", SyntaxError:"Invalid syntax",
    ReferenceError:"Unknown reference", RangeError:"Invalid range", Promise:"Unhandled rejection",
    API:"Server error", Network:"Incomplete response", Blank:"Empty screen", Grade:"Disputed grade" };
  const names = /^(app|academy|coach|flow|living|grade|session|survey|logic|study-features|finder|machines|backup|ai|updates|modules|places|pwa|appearance|takeaway)\.js$/;
  let pending = [], timer, busy = false, config = {}, writing = false;
  const sent = new Set();
  function stored() {
    try {
      const saved = JSON.parse(localStorage.getItem(key));
      return Array.isArray(saved) ? saved.filter(x=>x?.report && /^[a-f0-9]{32}$/.test(x.event)).slice(-24) : [];
    } catch { return []; }
  }
  pending = stored();
  const t = (en,es) => document.documentElement.lang === "es" ? es : en;
  function persist() {
    // Another tab writes here too: what it noted stays.
    const other = stored().filter(x=>!sent.has(x.event) && !pending.some(y=>y.event===x.event));
    try { localStorage.setItem(key,JSON.stringify([...other,...pending].slice(-24))); } catch {}
  }
  function forget() {
    // Also the one on its way: if that try fails, it is not kept or sent again.
    for (const x of [...stored(),...pending]) sent.add(x.event);
    pending = [];
  }
  function clear() {
    forget();
    try { localStorage.removeItem(key); } catch {}
  }
  // Cleared in another tab: here too.
  addEventListener("storage",e=>{ if (e.key===key && !e.newValue) forget(); });
  async function api(action, data = {}, inbox = false) {
    const response = await request("/api/reports"+(inbox?"/inbox":""), {method:"POST",redirect:"error",
      headers:{"Content-Type":"application/json"},body:JSON.stringify({action,...data}),
      signal:window.AbortSignal?.timeout?.(6000)});
    if (!response.ok) throw Object.assign(new Error(),{status:response.status});
    return response.json();
  }
  function schedule(ms) {
    if (!timer && pending.length) timer = setTimeout(flush,ms);
  }
  async function flush() {
    clearTimeout(timer);
    timer = null;
    if (busy || !pending.length) return;
    if (navigator.onLine === false) { persist(); return; }
    busy = true;
    const item = pending[0];
    item.sealed = true;
    try {
      await api("record",item);
      sent.add(item.event);
      pending = pending.filter(x => x !== item);
      persist();
      schedule(300);
    } catch (e) {
      // A stale schema must not block everything that came after it.
      if ([400,413].includes(e.status)) {
        sent.add(item.event);
        pending = pending.filter(x => x !== item);
        persist();
      }
      schedule(30000);
    }
    finally { busy = false; }
  }
  function device() {
    const ua = navigator.userAgent;
    const system = /Android/.test(ua)?"Android":/iPhone|iPad/.test(ua)?"iOS":/Windows/.test(ua)?"Windows":
      /Macintosh/.test(ua)?"macOS":/Linux/.test(ua)?"Linux":"Other";
    const m = /Edg\/(\d{1,4})/.exec(ua) || /(Chrome|Firefox)\/(\d{1,4})/.exec(ua) || /Version\/(\d{1,4}).*Safari/.exec(ua);
    const browser = !m?"Other":m[2]?m[1]+" "+m[2]:(m[0].startsWith("Edg")?"Edge ":"Safari ")+m[1];
    const page = document.body?.dataset.page || new URL(location.href).searchParams.get("view") || "academy";
    return {system,browser,screen:screen.width+"x"+screen.height,language:t("en","es"),
      theme:document.documentElement.dataset.theme==="light"?"light":"dark",view:views.includes(page)?page:"unknown"};
  }
  function trace(error) {
    const frames = [];
    for (const line of String(error?.stack||"").slice(0,4096).split("\n").slice(0,16)) {
      const match = /(https?:\/\/[^\s()]+):(\d{1,6}):\d+\)?$/.exec(line);
      if (!match) continue;
      let url;
      try { url = new URL(match[1]); } catch { continue; }
      const file = url.pathname.split("/").pop();
      if (url.origin===location.origin && names.test(file) && ["/"+file,"/portable/"+file].includes(url.pathname))
        frames.push(file+":"+match[2]);
    }
    return frames.slice(0,5);
  }
  function record(type,error,extra={}) {
    if (writing) return;
    writing = true;
    try {
      const report = {...device(),type,message:messages[type],stack:trace(error),...extra};
      const grant = config.grant || "";
      const same = pending.find(x => !x.sealed && x.grant===grant && Object.keys(report).every(k =>
        JSON.stringify(x.report[k])===JSON.stringify(report[k])));
      if (same) {
        same.report.count = Math.min(99999,same.report.count+1);
        same.report.date = Math.floor(Date.now()/1000);
      }
      else {
        const event = Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,"0")).join("");
        pending.push({event,grant,report:{...report,count:1,date:Math.floor(Date.now()/1000)}});
        pending = pending.slice(-24);
      }
      schedule(1200);
      if (!same || !(same.report.count%50)) persist();
      return true;
    } catch { return false; }
    finally { writing = false; }
  }
  addEventListener("error",e=>{
    try {
      const name = e.error?.name;
      if (e.error || e.message || e.target?.tagName==="SCRIPT") {
        const source = e.error?.stack ? e.error : {stack:(e.filename||"")+":"+e.lineno+":0"};
        record(["TypeError","SyntaxError","RangeError","ReferenceError"].includes(name)?name:"Error",source);
      }
    } catch {}
  },true);
  addEventListener("unhandledrejection",e=>record("Promise",e.reason));
  addEventListener("online",flush);
  addEventListener("pagehide",()=>{ if (pending.length) persist(); });
  schedule(1500);
  window.fetch = async (...args) => {
    let own = false;
    try {
      const u = new URL(args[0]?.url||args[0],location.href);
      own = u.origin===location.origin && u.pathname.startsWith("/api/") && !u.pathname.startsWith("/api/reports");
    } catch {}
    if (!own) return request(...args);
    try {
      const r = await request(...args);
      if (r.status>=500) record("API");
      else if (r.ok) {
        // Observe consumption without cloning or buffering large API responses.
        for (const method of ["json","text","blob","arrayBuffer"]) {
          const read = r[method]?.bind(r);
          if (read) try {
            r[method] = async (...a) => {
              try { return await read(...a); }
              catch (e) { if (!["AbortError","TimeoutError"].includes(e?.name) && navigator.onLine!==false) record("Network"); throw e; }
            };
          } catch {}
        }
      }
      return r;
    } catch (e) { if (!["AbortError","TimeoutError"].includes(e?.name) && navigator.onLine!==false) record("Network"); throw e; }
  };

  function node(tag,cls,...children) {
    const n = document.createElement(tag);
    n.className = cls;
    n.append(...children);
    return n;
  }
  const p = text => node("p","muted",text);
  const row = (...items) => node("div","row",...items);
  const problem = () => t("Could not save. Try again.","No se pudo guardar. Inténtalo otra vez.");
  function button(label,run,cls="btn quiet") {
    const b = node("button",cls,label);
    b.type = "button";
    b.onclick = async () => {
      b.disabled = true;
      try { await run(b); }
      catch { b.textContent = problem(); b.disabled = false; }
    };
    return b;
  }
  function detail(label,content) {
    const pre = node("pre","",JSON.stringify(content,null,2));
    pre.style.cssText = "white-space:pre-wrap;overflow-wrap:anywhere;max-height:24rem;overflow:auto";
    return node("details","",node("summary","",label),pre);
  }
  function choice(refresh,ask=false) {
    const text = t("If something fails, an automatic notice tells us what failed, on which screen and with which browser. Never your material, answers or keys.",
      "Si algo falla, se envía solo el aviso: qué falló, en qué pantalla y con qué navegador. Nunca tu material, tus respuestas ni tus claves.");
    const choose = async yes => {
      config = await api("choose",{yes});
      try { localStorage.removeItem("study-unfair"); } catch {}
      await refresh();
    };
    const example = {installation:t("Random per installation","Aleatorio por instalación"),event:t("Random per notice","Aleatorio por aviso"),
      report:{...device(),version:config.version,type:"TypeError",message:messages.TypeError,stack:["app.js:42"],count:1,date:Math.floor(Date.now()/1000)}};
    const actions = row();
    if (!config.grant) actions.append(button(ask?t("Yes, send","Sí, enviar"):t("Yes, send notices","Sí, enviar avisos"),()=>choose(true),"btn primary"));
    if (ask || config.grant) actions.append(button(ask?t("No, thanks","No, gracias"):t("Stop sending","Dejar de enviar"),()=>choose(false)));
    return node("section","card stack-sm",node("strong","",ask?t("Help improve Study Lab?","¿Ayudas a mejorar Study Lab?"):config.grant?t("Sending is on","Envío activado"):t("Sending is off","Envío desactivado")),
      p(text),detail(t("See exactly what is sent","Ver exactamente qué se envía"),example),actions);
  }
  function unfair(verdict,item,answer) {
    if (!["wrong","almost","unsure"].includes(verdict)) return document.createDocumentFragment();
    return button(t("This is unfair","Esto no es justo"),b=>{
      const enabled = !!config.grant;
      const note = enabled?t("Send the question, reference answer and your answer?","¿Enviar la pregunta, la respuesta de referencia y lo que escribiste?"):
        t("Save the question, reference answer and your answer only on this device?","¿Guardar la pregunta, la respuesta de referencia y lo que escribiste solo en este equipo?");
      const flag = "study-unfair";
      const policy = config.grant || "local";
      let known = false;
      try { known = localStorage.getItem(flag)===policy; } catch {}
      if (!known && !confirm(note)) { b.disabled=false; return; }
      try { localStorage.setItem(flag,policy); } catch {}
      const clean = x => Array.from(String(x??"").replace(/[<>\x00-\x08\x0b-\x1f]/g,c=>c==="<"?"‹":c===">"?"›":" ")).slice(0,850).join("");
      if (!record("Grade",null,{question:clean(item.task||item.question),reference:clean(item.answer),answer:clean(answer)})) throw Error();
      b.textContent = enabled?t("Queued","En cola"):t("Saved locally","Guardado en el equipo");
    });
  }
  function download(rows) {
    const a = node("a","");
    a.download = "study-reports.json";
    a.href = URL.createObjectURL(new Blob([JSON.stringify(rows,null,2)],{type:"application/json"}));
    a.click();
    setTimeout(()=>URL.revokeObjectURL(a.href),1000);
  }
  function title(r) {
    const label = {Grade:t("Disputed grade","Corrección en duda"),Blank:t("Empty screen","Pantalla vacía"),
      API:t("Server error","Error del servidor"),Network:t("Interrupted connection","Conexión interrumpida")}[r.type]
      || (r.browser==="Server"?t("Operation failed","Operación fallida"):t("Reader error","Error del lector"));
    const where = {
      academy:t("Academy","Academia"), plan:t("Plan","Plan"), today:t("Today","Hoy"),
      path:t("Topics","Temas"), practice:t("Exercises","Ejercicios"), recall:t("Review","Repaso"),
      mock:t("Mock exam","Simulacro"), exam:t("Exam","Examen"), create:t("Create a course","Crear un curso"),
      machines:t("Machines","Máquinas"), target:t("Machines","Máquinas"), backup:t("Private copy","Copia privada"),
      ai:t("Your AI","Tu IA"), settings:t("Settings","Ajustes"), help:t("Help","Ayuda"),
      labs:t("Labs","Laboratorios"), reports:t("Error reports","Avisos de fallos")
    }[r.view];
    return [label,where,r.count+" "+t("total","en total")].filter(Boolean).join(" · ");
  }
  function page(inbox=false) {
    const root = node("div","stack");
    const reload = async () => {
      try { await render(); }
      catch {
        root.replaceChildren(p(t("Could not load notices.","No se pudieron cargar los avisos.")),
          button(t("Retry","Reintentar"),reload));
      }
    };
    const render = async () => {
      const result = await api("list",{},inbox);
      const rows = inbox?result:result.rows;
      const next = document.createDocumentFragment();
      if (!inbox) {
        config = result;
        next.append(config.configured?choice(render):node("section","card",p(t("Notices stay on this device.","Los avisos se quedan en este equipo."))));
      }
      const actions = row(button(inbox?t("Download all","Descargar todo"):t("Download report","Descargar informe"),b=>{download(rows);b.disabled=false;},"btn primary"));
      if (!inbox) actions.append(button(t("Delete","Borrar"),async b=>{
        if (!confirm(t("Delete saved and queued notices?","¿Borrar los avisos guardados y en cola?"))) { b.disabled=false; return; }
        clear(); await api("clear"); await reload();
      }));
      next.append(actions);
      if (rows.some(x=>(inbox?x.report:x).type==="Grade"))
        next.append(p(t("The file includes disputed questions and answers.","El archivo incluye las preguntas y respuestas de las correcciones en duda.")));
      if (!rows.length) next.append(p(t("No notices yet.","Todavía no hay avisos.")));
      const groups = new Map();
      for (const entry of [...rows].reverse()) {
        const k = inbox?entry.key:entry;
        if (!groups.has(k)) groups.set(k,[]);
        groups.get(k).push(entry);
      }
      for (const [k,group] of groups) {
        const first=group[0], r=inbox?first.report:first;
        const count=group.reduce((n,x)=>n+(inbox?x.report:x).count,0);
        const date=new Date(1000*(inbox?first.received:r.date)).toLocaleString(t("en","es"));
        const card=node("section","card stack-sm",node("h3","",title({...r,count})),p(t("Last seen · ","Última vez · ")+date));
        if (inbox) {
          const values = field => [...new Set(group.map(x=>x.report[field]))].join(", ");
          card.append(p(t("Devices","Equipos")+" · "+new Set(group.map(x=>x.installation)).size),
            p(t("Versions","Versiones")+" · "+values("version")),p(t("Systems","Sistemas")+" · "+values("system")),
            group.every(x=>x.resolved)?p(t("Resolved","Resuelto")):row(button(t("Mark resolved","Marcar como resuelto"),async()=>{
              await api("resolve",{key:k},true);
              await reload();
            })));
        }
        card.append(detail(t("Technical details","Detalle técnico"),inbox?group:r));
        next.append(card);
      }
      root.replaceChildren(next);
    };
    render().catch(e=>root.replaceChildren(p(inbox && e.status===404?t("This installation does not receive notices.","Esta instalación no recibe avisos."):t("Could not load notices.","No se pudieron cargar los avisos."))));
    return root;
  }
  async function ready() {
    const main = document.querySelector("main");
    const useful = () => main?.childElementCount && !document.documentElement.classList.contains("opening");
    if (!useful()) record("Blank");
    // A later navigation can also leave the reader empty. Observe only its direct children.
    let blank;
    if (main && window.MutationObserver) new MutationObserver(()=>{
      clearTimeout(blank);
      if (!main.childElementCount) blank = setTimeout(()=>{ if (!main.childElementCount) record("Blank"); },10000);
    }).observe(main,{childList:true});
    config = await api("status");
    if (config.inbox) document.querySelectorAll(".reports-inbox").forEach(n=>n.hidden=false);
    // Over the page and only at the entrance, so nothing that is being read moves.
    if (config.configured && !config.asked && document.body?.dataset.page==="academy") {
      const banner = choice(()=>banner.remove(),true);
      banner.classList.add("notice-ask");
      document.body.append(banner);
    }
  }
  window.StudyReports = {page,unfair,inbox:()=>!!config.inbox};
  addEventListener("DOMContentLoaded",()=>{
    let tries=0;
    const check = () => {
      if (++tries<20 && (!document.querySelector("main")?.childElementCount || document.documentElement.classList.contains("opening"))) return setTimeout(check,500);
      ready().catch(()=>{});
    };
    setTimeout(check,1200);
  });
})();
