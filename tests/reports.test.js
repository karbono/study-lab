const test = require("node:test");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const code = require("node:fs").readFileSync(__dirname+"/../core/web/report.js","utf8");
const secret = "/users/student/key C:\\secret student@example.invalid 203.0.113.8 answer=secret token=abc";
function reader(offline=false) {
  const events={}, calls=[], jobs=new Map(), storage=new Map();
  const context={
    addEventListener:(name,f)=>events[name]=f,
    setTimeout:f=>{jobs.set(f,f);return f;}, clearTimeout:f=>jobs.delete(f),
    crypto:require("node:crypto").webcrypto, URL, screen:{width:360,height:820},
    localStorage:{removeItem:k=>storage.delete(k),getItem:k=>storage.get(k),setItem:(k,v)=>storage.set(k,v)},
    location:new URL("https://localhost/?view=plan&course=private"),
    navigator:{userAgent:"Chrome/133 "+secret,onLine:!offline},
    document:{documentElement:{lang:"es",dataset:{theme:"dark"}},body:{dataset:{}},readyState:"complete",querySelector:()=>null},
    fetch:async (url,options)=>{
      if (url==="/api/reports") {
        calls.push(JSON.parse(options.body));
        if (context.fail) throw Error(secret);
        return {ok:true,json:async()=>({})};
      }
      return url.includes("cut")?{ok:true,json:async()=>{throw Error(secret);}}:{status:503};
    }
  };
  context.window=context;
  vm.runInNewContext(code,context);
  async function run(n=1) {
    for(let i=0;i<n;i++) for(const f of [...jobs.keys()]) { jobs.delete(f); await f(); }
  }
  return {events,calls,context,run,jobs,storage};
}
test("Only known files, fixed messages and views survive an offline burst",async()=>{
  const {events,calls,context,run,storage}=reader(true);
  const error={name:"TypeError",message:secret,stack:secret+"\n at https://localhost/portable/app.js?course=private:24:9\n at https://other.invalid/app.js:33:1"};
  for(let i=0;i<100;i++) events.error({error});
  events.unhandledrejection({reason:{name:secret,stack:secret}});
  await run();
  assert.equal(calls.length,0);
  context.navigator.onLine=true;
  await events.online();
  await run();
  assert.equal(calls.length,2);
  assert.deepEqual(calls[0].report.stack,["app.js:24"]);
  assert.equal(calls[0].report.count,100);
  assert.equal(calls[1].report.type,"Promise");
  for (const word of (secret+" private").split(" ")) assert.ok(!JSON.stringify([calls,...storage.values()]).includes(word));
});
test("Two tabs keep each other's notices, and clearing one clears the other",async()=>{
  const {events,storage}=reader(true), key="study-report-buffer", other={event:"a".repeat(32),grant:"",report:{type:"API"}};
  events.error({error:{name:"TypeError",stack:""}});
  storage.set(key,JSON.stringify([other]));
  events.pagehide();
  assert.deepEqual(JSON.parse(storage.get(key)).map(x=>x.report.type),["API","TypeError"]);
  storage.delete(key);
  events.storage({key,newValue:null});
  events.pagehide();
  assert.equal(storage.get(key),undefined);
  // One that was on its way when the other tab cleared does not come back.
  const cut=reader();
  cut.context.fail=true;
  cut.events.error({error:{name:"TypeError",stack:""}});
  await cut.run();
  assert.equal(cut.calls.length,1);
  cut.storage.delete(key);
  cut.events.storage({key,newValue:null});
  cut.context.fail=false;
  await cut.run(3);
  cut.events.pagehide();
  assert.equal(cut.calls.length,1);
  assert.equal(cut.storage.get(key),undefined);
});
test("Only own API errors are observed, including truncated bodies",async()=>{
  const {context,calls,run}=reader();
  await context.fetch("https://other.invalid/api/ai");
  await context.fetch("/api/ai");
  await assert.rejects((await context.fetch("/api/cut")).json());
  await run(4);
  assert.deepEqual(calls.map(x=>x.report.type),["API","Network"]);
});
test("A broken collector retries a stable event without reporting itself",async()=>{
  const {events,context,calls,run,jobs}=reader();
  context.fail=true;
  events.DOMContentLoaded();
  await run(24);
  assert.equal(jobs.size,1);
  const told=calls.filter(x=>x.action==="record");
  assert.equal(told[0].report.type,"Blank");
  assert.equal(new Set(told.map(x=>x.event)).size,1);
  context.fail=false;
  await run(3);
  assert.equal(jobs.size,0);
});
test("Manual reports require disclosure and never piggyback on an automatic notice",async()=>{
  const {context,calls,run,events}=reader();
  context.document.createElement=()=>({append(){}});
  context.confirm=()=>false;
  const item={question:"My question",answer:"My reference"};
  const complain=()=>context.StudyReports.unfair("wrong",item,"My answer").onclick();
  await complain();
  await run();
  assert.equal(calls.length,0);
  context.confirm=()=>true;
  await complain();
  events.error({error:new Error(secret)});
  await run(3);
  assert.equal(calls[0].grant,"");
  assert.equal(calls[0].report.answer,"My answer");
  assert.equal(calls[0].report.reference,item.answer);
  assert.equal(calls[0].report.question,item.question);
  assert.equal(calls[1].report.answer,undefined);
});
