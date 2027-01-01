// Use only the loopback fixtures from test_hosts and test_proxmox.
import assert from "node:assert/strict";
const {launch} = await import(process.env.E2E_BROWSER);
const {BASE, PVE, HOSTS, CAP} = process.env;
assert.match(BASE, /^http:\/\/127\.0\.0\.1:\d+$/);
for (const port of [PVE, HOSTS]) assert.match(port, /^\d{1,5}$/);
const browser = await launch();
try {
  for (const width of [360,390,1366]) for (const theme of ["light","dark"]) {
    const p = await browser.newPage({viewport:{width,height:width===360?800:width===390?844:768},
      hasTouch:width<600,serviceWorkers:"block",reducedMotion:"reduce"});
    p.setDefaultTimeout(7500);
    const errors = [];
    p.on("pageerror", e => errors.push(e.message));
    await p.addInitScript(t=>localStorage.setItem("study-theme",t),theme);
    const shot = async (label, selector="#machine-add") => {
      await p.evaluate(()=>document.fonts.ready);
      await p.waitForTimeout(200);
      const target = p.locator(selector).first();
      const clipped = await target.evaluate(x=>[...x.querySelectorAll("button,label,h2,h3,strong,code")].filter(y=>y.clientWidth && y.scrollWidth>y.clientWidth+2).map(y=>y.textContent.slice(0,40)));
      if (CAP) await target.screenshot({path:CAP+"/"+width+"-"+theme+"-"+label+".png"});
      assert.deepEqual(clipped,[],label);
      assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),label);
    };
    const click = css => width<600?p.tap(css):p.click(css);
    assert.ok((await p.request.post(BASE+"/api/login",{data:{token:"fixture-only-password"}})).ok());
    const machine = {id:"holder",name:"Linux",user:"study",host:"192.0.2.10",port:22,seen:true,caps:["files","root","systemd"],software:[]};
    let added;
    await p.route("**/api/machines",async r=>{
      const body = r.request().postDataJSON();
      if (!body) {
        const response = await r.fetch(), data = await response.json();
        return r.fulfill({json:{...data,machines:[machine],proxmox:{connected:false}}});
      }
      if (body.action==="inside") return r.fulfill({json:{inside:Array.from({length:540},(_,i)=>({kind:"oc",name:"shop/pod-"+i+"/app",on:i!==0}))}});
      if (body.action==="scan") return r.fulfill({json:{hostkey:"ssh-ed25519 test",fingerprint:"SHA256:fixture"}});
      if (body.action==="add") { added=body; return r.fulfill({json:{machine}}); }
      return r.abort();
    });
    const target = BASE+"/portable/index.html?view=target";
    await p.goto(target);
    await click("[data-way=platform]");
    await p.selectOption("#px-platform","hyperv");
    await p.locator("#machine-add details").first().evaluate(x=>x.open=true);
    await shot("hyper");
    await p.selectOption("#px-platform","openstack");
    const api = "https://127.0.0.1:"+HOSTS;
    await p.fill("#px-host",api+"/v3");
    await p.fill("#px-nova",api+"/v2.1");
    await p.press("#px-nova","Enter");
    await p.waitForSelector("#px-user");
    await shot("identity");
    await p.fill("#px-user","ana");
    await p.fill("#px-project","lab");
    await p.fill("#px-password","p4ss <&> é");
    await click("#px-enter");
    await click('[data-other="a"]');
    await p.waitForSelector("#machine-host");
    await p.getByRole("button",{name:"2001:db8::1",exact:true}).click();
    assert.equal(await p.inputValue("#machine-host"),"2001:db8::1");
    await p.selectOption("#machine-jump","holder");
    await click("#machine-scan");
    await p.waitForSelector("#machine-key",{state:"attached"});
    await p.locator("#machine-key").evaluate(x=>x.closest("details").open=true);
    await shot("ssh");
    await p.fill("#machine-password","fixture");
    await p.fill("#machine-phrase","fixture");
    await p.fill("#machine-user","second");
    assert.equal(await p.inputValue("#machine-password"),"");
    assert.equal(await p.inputValue("#machine-phrase"),"");
    assert.match(await p.innerText("#machine-password-connect"),/second/);
    await p.setInputFiles("#machine-key",{name:"fixture.pem",mimeType:"text/plain",buffer:Buffer.from("dummy")});
    await p.fill("#machine-phrase","demo");
    await click("#machine-key-connect");
    await p.waitForSelector("#machine-host",{state:"detached"});
    assert.equal(added.jump,"holder");
    assert.equal(added.private,"dummy");
    await click("[data-way=inside]");
    await click("[data-holder]");
    const search = "#roster-in-holder";
    await p.fill(search,"pod-539");
    assert.ok(await p.locator(search).evaluate(x=>x===document.activeElement));
    assert.equal(await p.locator(".roster > .row").count(),1);
    await shot("search",'[data-machine="holder"]');
    await click("[data-way=proxmox]");
    await p.fill("#px-host","https://127.0.0.1:"+PVE);
    await p.press("#px-host","Enter");
    await p.fill("#px-password","bad");
    await click("#px-enter");
    await p.waitForSelector("#machine-add .bad");
    await shot("error");
    await p.fill("#px-password","p4ss word&é");
    await click("#px-enter");
    await p.fill("#px-code","123456");
    await click("#px-enter");
    await p.waitForSelector("#px-setup");
    await shot("proxmox");
    await click('[data-other="200"]');
    await p.waitForSelector("#machine-host");
    assert.equal(await p.inputValue("#machine-host"),"192.0.2.9");
    await click("[data-way=proxmox]");
    await click("#px-setup");
    await p.waitForSelector("#px-find");
    if (process.env.RHCSA) {
      await p.goto(BASE+"/index.html?course=rhcsa");
      await p.waitForSelector('[data-view="lab"]',{state:"attached"});
      await p.evaluate(()=>document.querySelector('[data-view="lab"]').click());
      await p.waitForSelector("#lab-choose");
      if (await p.locator("details#lab-choose:not([open])").count()) await click("#lab-choose summary");
      await shot("rhcsa","#lab-choose");
      await click("#lab-choose-save");
      await p.waitForSelector(".vm-card");
      await shot("lab",".vm-card");
      await p.goBack();
    }
    assert.deepEqual(errors,[]);
    console.log("OK",width,theme);
    await p.close();
  }
} finally { await browser.close(); }
