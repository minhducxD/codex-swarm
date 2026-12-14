// Optional Playwright check. All assignments, model names and thread IDs are test fixtures.
"use strict";
const {chromium}=require("playwright");
const assert=require("node:assert/strict");
const path=require("node:path");
const {pathToFileURL}=require("node:url");
const fs=require("node:fs");
const {execFileSync}=require("node:child_process");
const os=require("node:os");

async function checkOffline(browser,script){
  const panel=path.resolve(path.dirname(script),"..","panel","index.html");
  for(const [fragment,workers] of [["#demo",23],["#small",5]]){
    const page=await browser.newPage({offline:true,viewport:{width:412,height:820}});
    try{
      const errors=[];
      page.on("pageerror",e=>errors.push(e.message));
      page.on("requestfailed",r=>errors.push(path.basename(r.url())));
      page.on("request",r=>{
        if(!r.url().startsWith("file:")||r.method()!=="GET")errors.push("Unexpected network request");
      });
      await page.goto(pathToFileURL(panel).href+fragment);
      await page.getByText("Simulation",{exact:true}).waitFor({timeout:7500});
      await page.getByRole("button",{name:/^Members/}).click();
      assert.equal(Number(await page.locator("#count").textContent()),workers+1);
      await page.evaluate(()=>document.fonts.ready.then(()=>true));
      assert.deepEqual(errors,[]);
    }finally{
      await page.close();
    }
  }
  console.log("PASS · offline demo with 5 and 23 simulated workers");
}

async function run(){
  const script=process.env.SWARM_TEST_SCRIPT||path.join(__dirname,"..","swarm","scripts","board.py");
  const scratch=fs.mkdtempSync(path.join(os.tmpdir(),"swarm-member-test-"));
  const env={...process.env,PYTHONUTF8:"1",SWARM_STATE_DIR:scratch};
  const python=process.env.SWARM_TEST_PYTHON||(process.platform==="win32"?"python":"python3");
  function cli(...args){
    return JSON.parse(execFileSync(python,["-B",script,...args],{cwd:scratch,env,encoding:"utf8"}));
  }
  let browser, live;
  try{
    live=cli("start","--goal","Check the workshop notes","--model","gpt-6.3-astra","--effort","max");
    const cmd=(...args)=>cli("--board",live.board,...args);
    cmd("queue","reader","Compare two annotations","--scope","student examples");
    cmd("reserve","reader","--effort","high");
    cmd("bind","reader","test-reader","--model","gpt-5.4-mini","--effort","medium");
    cmd("source","reader","Draft, page 3");
    cmd("source","reader","Draft, page 3","--finding","Only one sample");
    cmd("queue","helper","Inspect section 2");
    browser=await chromium.launch({channel:process.env.SWARM_TEST_CHANNEL||undefined,headless:true});
    await checkOffline(browser,script);
    const page=await browser.newPage({viewport:{width:412,height:820}});
    page.setDefaultTimeout(7500);
    const errors=[];
    page.on("pageerror",e=>errors.push(e.message));
    const button=(name)=>page.getByRole("button",{name,exact:true});
    const field=page.locator(".instruction");
    const expectText=(str)=>page.getByText(str,{exact:true}).first().waitFor({state:"visible"});
    const select=(name)=>page.getByRole("group",{name:"Agent desks"}).getByRole("button",{name:new RegExp("^"+name+" ·")}).click();
    const noOverflow=async()=>assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth),true);
    await page.goto(live.panel.url);
    await select("reader");
    await expectText("GPT-6.3 Astra");
    await expectText("Max");
    await expectText("GPT-5.4 Mini");
    await expectText("Reported by host");
    await expectText("Medium");
    await expectText("Requested effort · high");
    await expectText("Model unavailable");
    await page.getByText("Sources (1)",{exact:true}).click();
    await expectText("Only one sample");
    const note="Include both examples · <i>literal text</i>";
    await field.fill(note);
    cmd("post","lead","all","Check the dates");
    await page.waitForTimeout(3400);
    assert.equal(await field.inputValue(),note);
    assert.equal(await field.evaluate(n=>n===document.activeElement),true);
    await button("Send").click();
    await expectText("Message · Pending");
    assert.equal(await page.locator(".requestLine i").count(),0);
    const inbox=()=>cmd("read","reader").controls||[];
    assert.equal(inbox()[0].text,note);
    cmd("ack","reader",String(inbox()[0].id),"Checking both");
    await expectText("reader · Checking both");
    await button("Pause").click();
    await expectText("Pause · Pending");
    cmd("ack","reader",String(inbox()[0].id),"Holding");
    await expectText("Paused");
    await button("Resume").click();
    await expectText("Resume · Pending");
    cmd("ack","reader",String(inbox()[0].id),"Continuing");
    await expectText("Resume · Acknowledged");
    await button("Stop").click();
    await button("Cancel").click();
    assert.equal(inbox().length,0);
    await button("Stop").click();
    await button("Confirm stop").click();
    await expectText("Stop · Pending");
    assert.equal(cmd("status").occupied,1);
    cmd("close","reader","test-reader","Test ended");
    await expectText("Follow up with Lead");
    await field.fill("Please inspect the conclusion");
    await button("Send to Lead").click();
    await expectText("Follow-up · Pending");
    assert.equal(cmd("read","lead").controls[0].action,"followup");
    assert.equal(cmd("status").occupied,0);
    await noOverflow();
    await page.getByRole("searchbox",{name:"Find a member, model or effort"}).fill("5.4-mini");
    await expectText("1 of 3");
    cmd("profile","lead","--model","claude-opus-test","--effort","high");
    await page.getByRole("searchbox",{name:"Find a member, model or effort"}).fill("claude-opus-test");
    await expectText("claude-opus-test");
    await expectText("1 of 3");
    const saved=cmd("status");
    await page.locator("#source").selectOption("large");
    await page.locator("#roomIndex").selectOption("2");
    await page.getByRole("group",{name:"Agent desks"}).getByRole("button").nth(1).click();
    await expectText("Simulation only");
    await field.fill("Practice text");
    await button("Send").click();
    await expectText("Message · Acknowledged");
    await button("Pause").click();
    await expectText("Paused");
    await button("Resume").click();
    await expectText("Resume · Acknowledged");
    for(const width of [320,390,600,1024,1380]){
      await page.setViewportSize({width,height:880});
      await noOverflow();
    }
    await page.locator("#source").selectOption("real");
    await expectText("Board connected");
    assert.deepEqual(cmd("status"),saved);
    assert.deepEqual(errors,[]);
    console.log("PASS · profile search, unknown and mismatched settings, scope, sources, draft, safe text, message, ack, pause/resume, stop confirmation, follow-up, demo isolation in room 3, five widths");
  }finally{
    if(browser)await browser.close();
    if(live?.panel?.pid){
      try{process.kill(live.panel.pid);}
      catch(err){if(err.code!=="ESRCH")throw err;}
    }
    // A Windows viewer can still hold its working directory briefly after termination.
    await fs.promises.rm(scratch,{recursive:true,force:true,maxRetries:10,retryDelay:100});
  }
}
run().catch(err=>{console.error(err);process.exitCode=1;});
