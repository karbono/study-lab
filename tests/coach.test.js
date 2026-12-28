"use strict";
const test = require("node:test"), assert = require("node:assert/strict"), fs = require("node:fs");
// The shared edition has no RHCSA course.
const full = fs.existsSync(__dirname+"/../courses/rhcsa/data/recall.json"), L = full && require("../core/web/logic.js");
function corpus() {
  const packs = JSON.parse(require("node:child_process").execFileSync(process.env.PYTHON || "python3", ["-c", `
import sys,json
from pathlib import Path
sys.path[:0]=["core","core/ai","core/importer"]
import importer,synthesis
rows=[]
def add(p):
    rows.extend(dict(x,lang=p["lang"]) for k in ("cards","exercises") for x in p.get(k,[]))
    if p.get("synthesis"):
        units,labs=synthesis.synthesize(p["synthesis"],p["lang"])
        rows.extend(dict(x,lang=p["lang"]) for u in units for x in u.get("cards",[]) if x.get("answer"))
        rows.extend(dict(x,lang=p["lang"]) for x in labs if x.get("solution"))
for path in sorted(Path("courses").glob("*/pack.json")):
    add(json.loads(path.read_text()))
for path in sorted(Path("examples").glob("*/course.json")):
    name=path.parent.name
    add(importer.draft(Path("examples"),dict(folder=name,id=name)))
print(json.dumps(rows))
`], {encoding:"utf8",maxBuffer:8000000}));
  const shape = list => list.map(x => ({lang:"en", ...x,
    answer:x.answer || x.solution,question:x.question || x.task || [x.title,x.statement,...x.tasks].filter(Boolean).join(" ")}));
  if (!full) return shape(packs);
  const data = Object.fromEntries(["recall","challenges","tickets"].map(k => [k,require("../courses/rhcsa/data/"+k+".json")]));
  const native = L.recallDeck(data).map(c => ({question:c.front,answer:c.cmd || c.back,kind:c.cmd?"command":"text",topic:c.topic}));
  const labs = ["labs","scenarios"].flatMap(k=>require("../courses/rhcsa/data/"+k+".json"));
  const cases = require("../courses/rhcsa/data/terminal.json").flatMap(set=>set.cases.map(q=>({...q,answer:q.options[q.answer]})));
  return shape([...packs,...native,...L.variantDrills(42),...labs,...cases]);
}
const coach = require("../core/web/coach.js");
test("Every course and imported example has distinct, grounded, progressive hints", () => {
  const seen = new Map(), dump = [], issues = [];
  const norm = s => s.replace(/\x60/g,"").replace(/\s+/g," ").trim().toLowerCase();
  const tokens = s => norm(s).match(/[\p{L}\d_]+/gu)?.filter(w=>w.length>1 && !/^(?:the|and|for|con|del|los|una|las|you|de|to|is|it|la|en|el|or|on|of|in|an|as|at|es|un|no|que|this|your|from|____)$/.test(w)) || [];
  const items = corpus();
  for (const item of items) {
    const {question:q,answer:a,lang} = item, steps = coach.steps(item,lang);
    const own = new Set(tokens([q,a,item.title,item.why].filter(Boolean).join(" ")));
    dump.push([q,...steps.map((s,i)=>i+1+". "+s)].join("\n"));
    assert.equal(steps.pop(),a.trim());
    assert.ok(steps.length && steps.length<=3,q);
    assert.ok(coach.explain(item,lang).includes(a.trim()));
    // The first step of a command says in words what it does, so the names may only come next.
    const order = steps.some(s=>/^(?:La herramienta es|The tool is) /.test(s)), about = order ? [steps.join("\n")] : steps;
    for (const s of about) if (!tokens(s).some(w=>own.has(w))) issues.push(["unrelated",q,s]);
    for (const s of steps) {
      if (norm(s).includes(norm(a))) issues.push(["leak",q,s]);
      // Two exercises on the same tool may share a step. Two about different things may not.
      const tool = order ? /`(?:sudo )?([\w.-]+)/.exec(steps.find(s=>/^(?:La herramienta es|The tool is) /.test(s)))[1] : q;
      if (seen.has(s) && seen.get(s)!==tool) issues.push(["duplicate",q,s]);
      seen.set(s,tool);
    }
  }
  if (process.env.COACH_DUMP) fs.writeFileSync(process.env.COACH_DUMP,dump.join("\n\n"));
  assert.deepEqual(issues,[]);
});
test("OpenShift hints, scoped options and review use the reference",()=>{
  const item = {question:"Show the study-ocp ConfigMap as YAML in project study-ocp.",answer:"oc get configmap study-ocp -n study-ocp -o yaml"};
  const steps = coach.steps(item,"es");
  assert.equal(steps.length,4);
  assert.match(steps[0],/solo consultas.*study-ocp.*proyecto.*formato/);
  assert.match(steps[2],/oc get ____ study-ocp -n ____ -o ____/);
  assert.match(coach.explain(item,"es"),/espacio de nombres/);
  for (const [answer,why] of [["ssh -p 22 ana@host",/puerto remoto/],["docker run -p 8080:80 nginx",/puerto del equipo/],["chmod 640 a",/rw- r-- ---/]]) assert.match(coach.explain({answer},"es"),why);
  const reason = require("../core/web/grade.js").grade("oc get configmap study-ocp",item,"es").reason;
  assert.ok(coach.review("oc get configmap study-ocp",item,"es").startsWith(reason+"\n"));
});
test("A lab points the way without giving its lines",()=>{
  const item = {title:"Swap",statement:"Add swap.",tasks:["Create it.","Record it."],hints:[],solution:"sudo mkswap /srv/swap\nsudo swapon /srv/swap\necho '/srv/swap swap swap defaults 0 0' | sudo tee -a /etc/fstab",question:"Swap. Create it."};
  const steps = coach.steps({...item,answer:item.solution},"es").slice(0,-1);
  assert.match(steps.join("\n"),/El camino:\n1\. /);
  for (const line of item.solution.split("\n")) assert.ok(!steps.join("\n").includes(line));
});

test("an option is not a resource name, and a lab without title or answer still gets help",() => {
  const text = coach.explain({question:"List the pods",answer:"oc get pods -n demo",kind:"command"},"en");
  assert.doesNotMatch(text,/-n. · Resource name/);
  assert.ok(coach.steps({question:"Install the web server",solution:"dnf install -y httpd"},"en").length>1);
  assert.match(coach.explain({question:"Why?",answer:"Because of the cache.",ideas:["cache","memory"],kind:"text"},"en"),/cache, memory/);
});
