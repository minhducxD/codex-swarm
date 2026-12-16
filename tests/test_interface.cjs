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

async function checkOverview(browser,url){
  const page=await browser.newPage({viewport:{width:390,height:820}});
  const errors=[];
  page.on("pageerror",e=>errors.push(e.message));
  page.on("request",r=>{if(r.method()!=="GET")errors.push("Unexpected "+r.method()+" in Overview");});
  page.setDefaultTimeout(7500);
  const channels=[{name:"main",topic:"All hands",members:["lead","reader"]},
    {name:"checks",topic:"Examples <b>only</b>",members:["reader","helper"]}];
  const overview={
    counts:{queued:0,reserved:1,reported:1,closed:0},channels,finished:false,
    members:{
      reader:{role:"captain",parent:"lead",channel:"checks",phase:"blocked",
        note:"Need <i>originals</i>",updated:1700000000,workspace:"hidden-folder/example"},
      helper:{role:"verifier",parent:"reader",channel:"checks",phase:"reported",note:"",updated:1700000001,workspace:"isolated"}
    },
    alerts:[{kind:"blocked",member:"reader",detail:"Missing <b>source</b>",action:"Ask for page 2"}],
    reviews:[{author:"reader",verifier:"helper",status:"pending",evidence:""},
      {author:"helper",verifier:"lead",status:"fix",evidence:"Check <i>dates</i>"}]
  };
  const snapshot={
    goal:"Verify the examples",mode:"balanced",occupied:2,slots:4,cursor:4,sources:[],overview,
    tasks:[{name:"reader",state:"reserved",bound:true,brief:"Compare samples"},
      {name:"helper",state:"reported",bound:true,brief:"Review examples"}],
    events:[
      {id:1,sender:"lead",recipient:"all",text:"Main announcement"},
      {id:2,sender:"reader",recipient:"helper",text:"Direct question"},
      {id:3,sender:"reader",recipient:"all",channel:"checks",text:"Check sample"},
      {id:4,sender:"helper",recipient:"all",channel:"checks",text:"Check dates"}
    ]
  };
  const tab=name=>page.locator('[data-tab="'+name+'"]').click();
  const picker=page.getByRole("combobox",{name:"Filter posts by channel"});
  const posts=()=>page.locator("#posts .post-body").allTextContents();
  const panel=page.locator("#overview");
  const handoffs=panel.locator(".handoff");
  const handoffTitle=panel.getByRole("heading",{name:"Handoffs"});
  const signal=page.locator("#alertSignal");
  try{
    await page.route("**/state",route=>route.fulfill({json:snapshot}));
    await page.goto(url);
    await signal.waitFor();
    assert.equal(await signal.textContent(),"1 active alert");
    assert.equal(await page.locator("#board").isVisible(),true);
    await picker.selectOption("main");
    assert.deepEqual(await posts(),["Main announcement"]);
    await page.locator("#who").selectOption("reader");
    await page.locator("#q").fill("dates");
    await tab("overview");
    assert.equal(await handoffTitle.count(),0);
    assert.deepEqual(await panel.locator(".stat strong").allTextContents(),["0","1","1","0"]);
    assert.match(await panel.innerText(),/Ask for page 2/);
    assert.match(await panel.textContent(),/Examples <b>only<\/b>/);
    assert.match(await panel.innerText(),/2 posts/);
    assert.deepEqual(await panel.locator(".verdict").allTextContents(),["pending","fix"]);
    assert.match(await panel.textContent(),/Check <i>dates<\/i>/);
    assert.equal(await panel.locator("b,i,a").count(),0);
    await panel.getByRole("button",{name:"#checks"}).click();
    assert.deepEqual(await posts(),["Check dates","Check sample"]);
    assert.deepEqual(await page.locator("#posts .tiny").allTextContents(),["#checks","#checks"]);
    await page.locator("#who").selectOption("reader");
    assert.deepEqual(await posts(),["Check sample"]);
    await page.locator("#q").fill("unknown");
    assert.deepEqual(await posts(),[]);
    await page.locator("#q").fill("");
    await page.locator("#follow").click();
    snapshot.cursor=6;
    snapshot.events.push({id:5,sender:"reader",recipient:"all",text:"Elsewhere"},
      {id:6,sender:"reader",recipient:"all",channel:"checks",text:"Sample confirmed"});
    await page.getByText("Show 1 new post",{exact:true}).waitFor();
    assert.equal(await picker.inputValue(),"checks");
    await page.locator("#newPosts").click();
    assert.deepEqual(await posts(),["Sample confirmed","Check sample"]);
    await tab("overview");
    await panel.locator(".alertItem .handle").click();
    const card=page.locator(".member:has([aria-expanded=true])");
    for(const label of ["captain","#checks","blocked","Reports to Lead","Need <i>originals</i>","Updated ","Workspace assigned"])
      assert.ok((await card.textContent()).includes(label),label);
    assert.equal(await card.locator("i,a").count(),0);
    assert.ok(!(await card.textContent()).includes("hidden-folder"));
    await card.getByText("Show posts").click();
    assert.equal(await picker.inputValue(),"");
    assert.ok((await posts()).includes("Direct question"));
    await tab("members");
    await page.locator("#memberQ").fill("verifier");
    assert.equal(await page.locator("#memberCount").innerText(),"1 of 3");
    await page.locator("#roster .personrow").click();
    assert.match(await card.innerText(),/Isolated workspace/);
    await tab("overview");
    overview.alerts=[];
    overview.reviews=[{author:"reader",verifier:"helper",status:"pass",evidence:"Verified both examples"}];
    function finish(){
      overview.finished=true;
      overview.counts={queued:0,reserved:0,reported:0,closed:snapshot.tasks.length};
      for(const task of snapshot.tasks)task.state="closed";
      snapshot.occupied=0;
    }
    finish();
    await panel.getByText("Finished").waitFor();
    assert.equal(await signal.isVisible(),false);
    assert.equal(await panel.locator(".verdict").textContent(),"pass");
    assert.equal(await panel.locator(".closed strong").textContent(),"2");

    // A new assignment needs several reports, including ones from closed desks.
    const history=Array.from({length:9},(_,i)=>({author:"source"+i,recipient:"editor",
      need:"Source "+i,status:"accepted",event:i+10,evidence:"Cited example "+i}));
    const waiting={author:"dates",recipient:"editor",need:"Check <b>dates</b> "+"x".repeat(160),
      status:"waiting",event:null,evidence:null};
    const ready={author:"reader",recipient:"editor",need:"Original samples",status:"ready",event:20,evidence:null};
    snapshot.tasks.push(...history.map(h=>({name:h.author,state:"closed",brief:h.need})),
      {name:"dates",state:"reserved",bound:true,brief:"Verify dates"},
      {name:"editor",state:"reserved",bound:true,brief:"Combine reports"});
    snapshot.occupied=2;
    overview.finished=false;
    overview.counts={queued:0,reserved:2,reported:0,closed:11};
    overview.handoffs=[history[0],waiting,ready,...history.slice(1)];
    await handoffTitle.waitFor();
    assert.equal(await panel.getByText("2 of 11 pending").isVisible(),true);
    assert.equal(await handoffs.count(),5);
    assert.deepEqual(await handoffs.locator(".handoffStatus").allTextContents(),
      ["Waiting","Ready","Accepted","Accepted","Accepted"]);
    assert.deepEqual(await handoffs.first().locator(".handle").allTextContents(),["dates","editor"]);
    assert.equal(await handoffs.first().locator("p").textContent(),waiting.need);
    assert.equal(await handoffs.first().locator(".caption").textContent(),"dates owes a report.");
    assert.match(await handoffs.nth(1).innerText(),/editor needs to use report #20 and acknowledge it/);
    assert.equal(await handoffs.locator("b").count(),0);
    const next=panel.getByRole("button",{name:"Next handoffs"});
    const previous=panel.getByRole("button",{name:"Previous handoffs"});
    assert.ok(await previous.isDisabled());
    await next.click();
    await next.click();
    assert.ok(await next.isDisabled());
    assert.equal(await handoffs.count(),1);
    assert.match(await handoffs.innerText(),/Cited example 8/);
    await previous.click();
    await previous.click();
    for(const name of ["editor","reader"]){
      await handoffs.nth(1).getByRole("button",{name,exact:true}).click();
      assert.equal(await card.locator(".memberName").textContent(),name);
      assert.equal(await card.getByText("Find desk",{exact:true}).count(),name==="reader"?0:1);
      assert.equal(await page.locator('#seats [data-index="1"]').count(),0);
      await tab("overview");
    }
    Object.assign(waiting,{status:"accepted",event:21,evidence:"Corrected both dates"});
    Object.assign(ready,{status:"accepted",evidence:"Used <i>both</i> in "+"y".repeat(180)});
    finish();
    await panel.getByText("0 of 11 pending").waitFor();
    const receipt=panel.getByRole("article",{name:"reader to editor"});
    assert.equal(await receipt.locator(".handoffStatus").textContent(),"Accepted");
    assert.equal(await receipt.locator(".caption").textContent(),"editor accepted report #20 · "+ready.evidence);
    assert.equal(await handoffs.locator("i").count(),0);
    assert.equal(await page.locator("#seats .desk").count(),1);
    for(const width of [320,375,430,540,980,1140,1380]){
      await page.setViewportSize({width,height:880});
      for(const view of ["overview","board","members"]){
        await tab(view);
        assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth),
          view+" overflow at "+width);
      }
    }
    await page.locator("#source").selectOption("small");
    assert.equal(await page.locator("#channel").isVisible(),false);
    await tab("overview");
    assert.deepEqual(await panel.locator(".stat strong").allTextContents(),["0","4","1","0"]);
    assert.equal(await handoffTitle.count(),0);
    assert.equal(await panel.locator(".verdict").count(),0);
    assert.equal(await panel.locator(".channelJump").count(),0);
    assert.deepEqual(errors,[]);
  }finally{
    await page.close();
  }
  console.log("PASS · live overview, paged handoffs, receipts, closed history, alert signal, reviews, channels, follow, roster, safe text, seven widths");
}

async function checkRoomClosure(browser,url){
  const page=await browser.newPage({viewport:{width:390,height:820}});
  page.setDefaultTimeout(8500);
  const errors=[];
  page.on("pageerror",e=>errors.push(e.message));
  const tasks=Array.from({length:11},(_,i)=>({name:"worker"+(i+1),brief:"Part "+(i+1),
    state:i===1?"reported":"reserved",bound:true}));
  const state={goal:"Room changes",mode:"ultra",slots:null,occupied:11,cursor:1,tasks,
    events:[{id:1,sender:"worker1",recipient:"lead",kind:"post",text:"Original note"}],
    sources:[{owner:"worker1",ref:"Original source",finding:"Kept"}]};
  const desks=page.locator("#seats .desk");
  const tab=name=>page.locator('[data-tab="'+name+'"]').click();
  const ids=()=>desks.evaluateAll(nodes=>nodes.map(n=>n.dataset.index));
  try{
    await page.route("**/state",route=>route.fulfill({json:state}));
    await page.goto(url);
    await page.locator('#roomIndex').selectOption("2");
    await desks.nth(1).click();
    assert.deepEqual(await ids(),["0","11"]);
    tasks[0].state="closed";state.occupied--;
    await page.locator("#roomIndex option").nth(2).waitFor({state:"detached"});
    assert.equal(await page.locator("#roomIndex").inputValue(),"1");
    assert.deepEqual(await ids(),["0","7","8","9","10","11"]);
    assert.equal(await page.locator("#seats .selected").getAttribute("data-index"),"11");
    assert.equal(await page.locator("#count").textContent(),"11");
    assert.equal(await page.locator("#memberCount").textContent(),"11 of 12");
    assert.equal(await page.locator('[data-member="1"]').count(),0);
    await page.locator("#archiveToggle").click();
    assert.equal(await page.locator("#memberCount").textContent(),"12 of 12");
    await page.locator('[data-member="1"] .personrow').click();
    assert.equal(await page.getByText("Find desk",{exact:true}).count(),0);
    assert.equal(await page.locator("#roomIndex").inputValue(),"1");
    await page.locator("#archiveToggle").click();
    await page.locator("#backRoom").click();
    assert.deepEqual(await ids(),["0","2","3","4","5","6"]);
    assert.match(await desks.nth(1).getAttribute("title"),/Reported/);
    await tab("shared");
    assert.equal(await page.locator("#commons .roomJump").count(),0);
    await page.locator("#commons .handle").click();
    await page.getByText("Follow up with Lead",{exact:true}).waitFor();
    await page.locator('[data-member="1"] .personrow').click();
    assert.equal(await page.locator('[data-member="1"]').count(),0);
    for(const task of tasks)task.state="closed";
    state.occupied=0;
    await desks.nth(1).waitFor({state:"detached"});
    assert.deepEqual(await ids(),["0"]);
    assert.equal(await page.locator("#roomIndex option").count(),1);
    assert.equal(await page.locator("#count").textContent(),"1");
    assert.match(await page.locator("#note").innerText(),/All workers closed/);
    assert.equal(await page.locator("#roster .personrow").count(),1);
    assert.deepEqual(errors,[]);
  }finally{await page.close();}
  console.log("PASS · live desk removal, compact rooms, stable selection, reported worker, archive and lead-only room");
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
    cmd("queue","helper","Inspect section 2","--role","verifier");
    cmd("review","helper","reader","assign","independent check");
    browser=await chromium.launch({channel:process.env.SWARM_TEST_CHANNEL||undefined,headless:true});
    await checkOffline(browser,script);
    await checkOverview(browser,live.panel.url);
    await checkRoomClosure(browser,live.panel.url);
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
    await page.locator('[data-tab="overview"]').click();
    await expectText("1 open thread · 1 peak open · 0 awaiting launch");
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
    assert.equal(await page.locator('#seats [data-index="1"]').count(),0);
    assert.equal(await button("Find desk").count(),0);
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
    cmd("reserve","helper","--effort","high");
    cmd("bind","helper","test-helper");
    cmd("review","helper","reader","fix","missing evidence");
    cmd("rework","reader","approved in this fixture","--resume-stopped");
    cmd("reserve","reader","--effort","medium");
    cmd("bind","reader","test-replacement");
    await page.reload();
    await select("reader");
    assert.equal(await button("Find desk").count(),1);
    await button("Pause").click();
    await expectText("Pause · Pending");
    assert.equal(inbox()[0].action,"pause");
    console.log("PASS · replacement worker accepts fresh controls after an authorized restart");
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
