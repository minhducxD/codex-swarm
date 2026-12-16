"use strict";
(() => {
const $ = id => document.getElementById(id);
const el = (tag,cls,text) => {
  const n=document.createElement(tag);
  if(cls)n.className=cls;
  if(text!=null)n.textContent=text;
  return n;
};
const button = (name,action,cls) => {
  const n=el("button",cls,name);n.type="button";n.onclick=action;return n;
};
const icons={
  logo:"M3 0h2v2H3zM11 0h2v2h-2zM5 2h6v1h2v2h2v6h-2v2H3v-2H1V5h2V3h2zM4 6v4h8V6zM5 7h1v2H5zM10 7h1v2h-1zM3 14h3v2H3zM10 14h3v2h-3z",
  down:"M3 5h2v2h2v2h2V7h2V5h2v3h-2v2H9v2H7v-2H5V8H3z",
  right:"M5 2h2v2h2v2h2v4H9v2H7v2H5v-3h2V9h2V7H7V5H5z",
  left:"M11 2H9v2H7v2H5v4h2v2h2v2h2v-3H9V9H7V7h2V5h2z",
  arrow:"M9 3h2v2h2v2h2v2h-2v2h-2v2H9v-2h2V9H1V7h10V5H9z",
  overview:"M1 1h6v6H1zM9 1h6v4H9zM1 9h6v6H1zM9 7h6v8H9z",
  board:"M1 2h14v10H7v2H5v1H3v-3H1zM3 4v6h10V4zM5 6h6v2H5z",
  members:"M4 2h4v5H4zM10 4h3v4h-3zM3 8h6v2h2v4H1v-4h2zM11 9h3v1h1v4h-3v-4h-1z",
  graph:"M5 1h6v5H9v1h4v3h2v5h-5v-5h1V9H5v1h1v5H1v-5h2V7h4V6H5z",
  shared:"M2 1h12v2H2zM1 4h14v11H1zM3 6v7h10V6zM6 7h4v2H6z",
  search:"M3 1h6v1h2v2h1v5h-2v2H4v-1H2V8H1V4h1V2h1zM4 3v1H3v4h2v1h4V8h1V4H9V3zM10 10h2v1h2v2h1v2h-2v-1h-2v-2h-1z",
  follow:"M2 7h3v2h2v2h2V9h2V7h3v2h-2v2h-2v2H6v-2H4V9H2zM7 2h2v7H7z",
  pause:"M3 3h4v10H3zM9 3h4v10H9z",
  play:"M4 2h2v1h2v2h2v1h2v1h2v2h-2v1h-2v1H8v2H6v1H4z",
  sun:"M7 0h2v3H7zM7 13h2v3H7zM0 7h3v2H0zM13 7h3v2h-3zM5 4h6v1h1v6h-1v1H5v-1H4V5h1zM2 2h2v2H2zM12 2h2v2h-2zM2 12h2v2H2zM12 12h2v2h-2z",
  moon:"M6 1h4v1H8v2H7v4h2v2h4V9h2v2h-2v2h-2v2H5v-2H3v-2H1V5h2V3h3z"
};
function icon(k) {
  const tag=s=>document.createElementNS("http://www.w3.org/2000/svg",s);
  const svg=tag("svg"),shape=tag("path");
  svg.setAttribute("viewBox","0 0 16 16");svg.setAttribute("aria-hidden","true");
  shape.setAttribute("fill-rule","evenodd");shape.setAttribute("d",icons[k]);
  svg.append(shape);return svg;
}
document.querySelectorAll("[data-icon]").forEach(n=>n.append(icon(n.dataset.icon)));
for(const [id,k] of Object.entries({brand:"logo",backRoom:"left",nextRoom:"right",prev:"left",next:"right",play:"play"}))$(id).append(icon(k));
const exampleJobs=[
  ["Audience","Extract recurring questions from student comments.","high"],
  ["Creators","Find comparable creators and build one shared shortlist.","high"],
  ["Hooks","Compare the opening two seconds of high-performing clips.","xhigh"],
  ["Demand","Map search interest to practical study tasks.","high"],
  ["Review","Look for the same hook in low-performing clips.","max"],
  ["Captions","Compare readability with sound off.","medium"],
  ["Pacing","Measure how long each opening takes to deliver a result.","high"],
  ["Stories","Collect first-person study stories from the sample.","high"],
  ["Language","Check terms that confuse first-year students.","medium"],
  ["Dates","Check the publication window and remove stale examples.","medium"],
  ["Topics","Group technical questions by subject.","high"],
  ["Evidence","Check whether each performance claim has a source.","max"],
  ["Covers","Identify recurring thumbnail layouts.","xhigh"],
  ["Audio","Review speech clarity over background music.","high"],
  ["Replies","Check which topics got follow-up questions.","medium"],
  ["Saves","Review saves per view where creator data is available.","high"],
  ["Length","Compare clips by duration within each topic.","high"],
  ["Access","Check caption overlap with playback controls.","medium"],
  ["Formats","Compare tutorials, skits and walkthroughs.","high"],
  ["Visuals","Check legibility of small code samples.","xhigh"],
  ["Sources","Resolve reposts to the original clips.","high"],
  ["Gaps","Look for popular questions without useful answers.","max"],
  ["Editor","Combine supported ideas into a shortlist.","max"]
];
function demo(big) {
  const tasks=exampleJobs.slice(0,big?23:5).map(([name,brief,requested_effort],i)=>({
    name,brief,requested_effort,bound:true,mode_at_reservation:"ultra",writes:[],
    state:[1,9,13,18,20].includes(i)?"reported":"reserved"
  }));
  const events=[];
  const send=(sender,recipient,text,kind="post")=>events.push({sender,recipient,text,kind,id:events.length+1});
  send("lead","all","Find five Instagram ideas for students learning AI. Use the same 90-day window across all samples.");
  send("lead","Creators","Build one list of comparable accounts. Share the original clips so we can reuse them.");
  send("Demand","Audience","Which student questions should I check against search interest?");
  send("Audience","Demand","Start with checking AI-generated citations and turning lecture notes into practice questions.");
  if(big){
    send("Sources","all","I linked the original uploads in the shared source list. Count each clip once.");
    send("Pacing","Hooks","I’ll measure time to the first useful step. You can focus on what appears in the opening shot.");
    send("Access","Captions","Please include a small-screen example. I’ll check the lower caption safe area.");
    send("Visuals","Covers","The split-screen layout is difficult to read at thumbnail size.");
    send("Dates","lead","Two reposts were outside our sample window. I flagged the original dates.","report");
    send("Audio","lead","The narration is clear on all three sample clips.","report");
    send("Formats","lead","Tutorials and walkthroughs are grouped separately for the comparison.","report");
    send("Evidence","Editor","Use one citation per original clip. Three reposts came from the same account.");
    send("Replies","Topics","Students are asking about hallucinated references. Can you separate that from general writing advice?");
    send("Topics","Replies","Added a separate topic for checking sources.");
    send("Sources","lead","Original uploads are indexed, with the repeat clips marked.","report");
  }
  send("Creators","lead","The creator shortlist is ready. I removed two duplicate accounts and shared the original clips.","report");
  send("Audience","all","The most repeated question was how to check an AI-generated citation before submitting an assignment.");
  send("lead","Demand","Check whether that question also shows up in search. Keep search interest separate from comment volume.");
  send("Hooks","Review","Three top clips open with the finished result. Could you check whether weaker clips use the same opening?");
  if(big)send("Editor","Audience","I found your comment sample in Shared. I’ll reuse it for the shortlist.");
  const sources=[
    {owner:"Audience",ref:"Student questions · comment sample",finding:"Source check requests recur across the sample. Group variations of the same question before ranking ideas."},
    {owner:"Creators",ref:"Creator shortlist · original uploads",finding:"Use the original upload for each clip. Two repeated accounts were excluded."},
    {owner:"Review",ref:"Comparison set · lower-performing clips",finding:null},
    {owner:"Demand",ref:"Search interest · 90 days",finding:null}
  ];
  if(big)sources.unshift({owner:"Sources",ref:"Original clip index · 90 days",finding:"Three reposts point to one original clip. Count the original only."});
  const profiles={lead:{model:"gpt-6.3-astra",effort:"max",source:"demo"}};
  for(const worker of tasks)profiles[worker.name]={model:"gpt-6.3-astra",effort:worker.requested_effort,source:"demo"};
  return {tasks,events,sources,profiles,mode:"ultra",lead:"selected",slots:null,goal:"Instagram content research",cursor:events.length,occupied:tasks.length};
}
const state={source:"",tab:"board",capacity:5,page:0,night:false,paused:matchMedia("(prefers-reduced-motion: reduce)").matches,selected:null,frame:0,follow:true,limit:40,last:0,step:0,playing:null};
let data=null,people=[],seated=[],lookup=new Map(),visible=[],timer=0,recent="",seq=0;
const draw=Studio.drawRoom($("room"));
const who=name=>lookup.get(name);
const display=name=>name==="lead"?(state.source==="real"?"Lead":"Astra"):name==="all"?"Everyone":name==="@panel"?"You":name;
function memberSpecs(member){
  const info=Object.hasOwn(data.profiles||{},member.name)?data.profiles[member.name]:null;
  const raw=info?.model||"";
  const model=raw.replace(/^gpt-(\d+(?:\.\d+)*)(?:-([a-zA-Z]+))?$/i,(_,v,suffix)=>
    "GPT-"+v+(suffix?" "+suffix[0].toUpperCase()+suffix.slice(1):""));
  const known=info?.source==="thread"||info?.source==="demo";
  const mark=known||!info?"":" ("+info.source+")";
  const effort=info?.effort||member.requested_effort||(!member.id&&data.lead==="persistent"?"persistent":"");
  const label=effort==="xhigh"?"Extra high":effort.charAt(0).toUpperCase()+effort.slice(1);
  const modelText=model?model+mark:"Model unavailable";
  const effortText=label?(label+(info?.effort?mark:" (requested)")):"Effort unavailable";
  return {raw,modelText,effortText,effort,summary:modelText+" · "+effortText,
          origin:({thread:"Reported by host",demo:"Simulation",requested:"Requested model",inherited:"Inherited model"})[info?.source]};
}
// IDs preserve avatar colors and history. Only current workers have a room.
const roomCount=()=>Math.max(1,Math.ceil((seated.length-1)/state.capacity));
const roomOf=m=>m?.seat>0?Math.floor((m.seat-1)/state.capacity):null;
const tint=(n,m)=>{n.style.setProperty("--hue",Studio.color(m?.id||0));return n;};
const isDemo=()=>state.source!=="real";
function avatar(m,clickable=true){
  const a=clickable?button("",()=>choose(m.name),"avatar"):el("span","avatar");
  if(clickable)a.setAttribute("aria-label","View "+display(m.name));
  const c=Studio.avatar(m.id);c.setAttribute("aria-hidden","true");a.append(c);
  return tint(a,m);
}
function nameButton(name){
  const m=who(name);
  return m?tint(button(display(name),()=>choose(name),"handle"),m):el("span","to",display(name));
}
function deskView(){
  const n=state.page*state.capacity;
  visible=[seated[0],...seated.slice(n+1,n+1+state.capacity)];
  const rows=Math.max(2,Math.ceil(visible.length/3)), h=Studio.H+51*(rows-2);
  function place(node,k){
    const [x,y]=Studio.seat(k);
    node.style.left=x/Studio.W*100+"%";
    node.style.top=(y-11)/h*100+"%";
    node.style.height=48/h*100+"%";
    return node;
  }
  const nodes=visible.map((m,k)=>{
    const badge=el("span","nameplate");
    badge.append(el("span","dot status-"+m.status),el("span","",display(m.name)));
    const desk=button("",()=>choose(m.name),"desk"+(m.name===state.selected?" selected":""));
    desk.append(badge);desk.dataset.index=m.id;
    desk.title=display(m.name)+" · "+m.label+" · "+m.specs.summary+" · "+m.brief;
    desk.setAttribute("aria-label",desk.title);
    return place(desk,k);
  });
  if(visible.length<rows*3){
    const shared=button("",()=>{tab("shared");$("shared").scrollIntoView({block:"nearest"});},"bulletin");
    shared.setAttribute("aria-label","Open shared work for all rooms");
    shared.append(el("span","nameplate","Shared"));
    nodes.push(place(shared,visible.length));
  }
  $("seats").replaceChildren(...nodes);
  $("roomIndex").replaceChildren(...Array.from({length:roomCount()},(_,i)=>new Option("Room "+(i+1)+" / "+roomCount(),String(i))));
  $("roomIndex").value=String(state.page);
  $("backRoom").disabled=state.page===0;$("nextRoom").disabled=state.page>=roomCount()-1;
  $("capacity").value=String(state.capacity);
  still();
}
function still(){if(visible.length)draw(visible,state.selected,state.frame,state.night);}
function toggleIcon(id,k,label) {
  $(id).replaceChildren(icon(k));$(id).title=label;$(id).setAttribute("aria-label",label);
}
function animateControls(){
  toggleIcon("motion",state.paused?"play":"pause",state.paused?"Resume animation":"Pause animation");
  toggleIcon("light",state.night?"sun":"moon",state.night?"Switch to sunset":"Switch to night");
  still();
}
let inView=true;
new IntersectionObserver(entries=>{inView=entries[0].isIntersecting;}).observe($("room"));
setInterval(()=>{if(!state.paused&&!document.hidden&&inView){state.frame++;still();}},140);
$("motion").onclick=()=>{state.paused=!state.paused;animateControls();};
$("light").onclick=()=>{state.night=!state.night;animateControls();};
function pageAt(p,m=null) {
  if(!data)return;
  state.page=Math.max(0,Math.min(p,roomCount()-1));state.selected=m?.name||null;deskView();
  $("viewport").scrollTop=0;
  if(m) {
    const seat=$("seats").querySelector('[data-index="'+m.id+'"]');
    if(seat)$("viewport").scrollTop=Math.max(0,seat.offsetTop-$("viewport").clientHeight/2);
  }
  if(state.tab==="members")renderRoster();
}
$("backRoom").onclick=()=>pageAt(state.page-1);
$("nextRoom").onclick=()=>pageAt(state.page+1);
$("roomIndex").onchange=e=>pageAt(Number(e.target.value));
$("capacity").onchange=()=>{
  if(!data)return;
  const m=who(state.selected);
  state.capacity=Number($("capacity").value);
  pageAt(roomOf(m)??roomOf(visible[1])??0,m);
};
function choose(name){
  const m=who(name);if(!m)return;
  $("memberQ").value="";
  pageAt(roomOf(m)??state.page,m);
  tab("members");
  const row=$("roster").querySelector('[data-member="'+m.id+'"]');
  if(row)row.scrollIntoView({block:row.offsetHeight>innerHeight*.78?"start":"nearest"});
}
function tab(key){
  state.tab=key;stopReplay();
  for(const b of $("tabs").querySelectorAll("button")){
    const flag=key===b.dataset.tab;
    $(b.dataset.tab).hidden=!flag;
    if(flag)b.setAttribute("aria-current","page");else b.removeAttribute("aria-current");
  }
  renderCurrent();
}
function renderCurrent(){
  if(!data)return;
  if(state.tab==="overview")renderOverview();
  if(state.tab==="board")renderFeed();
  if(state.tab==="members")renderRoster();
  if(state.tab==="shared")renderShared();
  if(state.tab==="graph")renderGraph();
}
$("tabs").querySelectorAll("button").forEach(b=>b.onclick=()=>tab(b.dataset.tab));
// Direct messages without a channel belong only in the unfiltered feed.
const channelOf=e=>e.channel||(e.recipient==="all"?"main":"");
let channels=new Map();
function updateChannels(){
  const picker=$("channel"), selected=picker.value;
  channels=new Map([["main",{name:"main",topic:"Broadcasts to everyone",posts:0}]]);
  for(const c of data.overview?.channels||[])channels.set(c.name,{...c,posts:0});
  for(const event of data.events){
    const name=channelOf(event);
    if(!name)continue;
    if(!channels.has(name))channels.set(name,{name,posts:0});
    channels.get(name).posts++;
  }
  picker.hidden=!data.overview&&channels.size===1&&!data.events.some(e=>e.channel);
  const names=[...channels.keys()];
  if(picker.length!==names.length+1||names.some((name,i)=>picker.options[i+1].value!==name)){
    picker.replaceChildren(new Option("All channels",""),...names.map(name=>new Option("#"+name,name)));
    if(channels.has(selected))picker.value=selected;
  }
}
function openPosts(member,channel){
  $("who").value=member;$("channel").value=channel;$("q").value="";
  state.last=data.cursor;state.limit=40;tab("board");
  $("tabs").scrollIntoView({block:"nearest"});
}
function handoffRow(item){
  const row=el("article","sharedItem handoff"),line=el("div","tagrow");
  const route=el("div","handoffRoute"),author=display(item.author),recipient=display(item.recipient);
  row.setAttribute("aria-label",author+" to "+recipient);
  route.append(nameButton(item.author),icon("arrow"),nameButton(item.recipient));
  const report=typeof item.event==="number"?"report #"+item.event:"the report";
  let label="Waiting",tone="warn",detail=author+" owes a report.";
  if(item.status==="ready"){
    label="Ready";tone="reported";
    detail=recipient+" needs to use "+report+" and acknowledge it.";
  }else if(item.status==="accepted"){
    label="Accepted";tone="ok";
    detail=recipient+" accepted "+report+(item.evidence?" · "+item.evidence:".");
  }
  line.append(route,el("span","right handoffStatus "+tone,label));
  row.append(line,el("p","",item.need),el("div","caption",detail));
  return row;
}
function renderHandoffs(box,items){
  // Keep outstanding work ahead of receipts without reordering the snapshot.
  const pending=[],accepted=[];
  for(const item of items)(item.status==="accepted"?accepted:pending).push(item);
  const ordered=pending.concat(accepted),size=5,pages=Math.ceil(items.length/size);
  const head=el("div","tagrow handoffTitle"),list=el("div");
  head.append(el("h3","sharedTitle","Handoffs"),el("span","caption",pending.length+" of "+items.length+" pending"));
  const previous=button("",()=>show(state.handoffPage-1),"icon");
  const next=button("",()=>show(state.handoffPage+1),"icon");
  const position=el("span","caption");
  if(pages>1){
    previous.append(icon("left"));previous.setAttribute("aria-label","Previous handoffs");
    next.append(icon("right"));next.setAttribute("aria-label","Next handoffs");
    position.setAttribute("aria-live","polite");
    const pager=el("div","handoffPager");
    pager.append(previous,position,next);head.append(pager);
  }
  function show(page){
    state.handoffPage=Math.min(page,pages-1);
    const start=state.handoffPage*size;
    position.textContent=(state.handoffPage+1)+" / "+pages;
    previous.disabled=state.handoffPage===0;
    next.disabled=state.handoffPage===pages-1;
    list.replaceChildren(...ordered.slice(start,start+size).map(handoffRow));
  }
  show(state.handoffPage);
  box.append(head,list);
}
function renderOverview(){
  const box=$("overview"), overview=data.overview;
  const stages=["queued","reserved","reported","closed"];
  const counts=overview?.counts||{};
  const summary=el("div","summary"),header=el("div","titleline");
  const bar=el("div","progress"),stats=el("div","stats");
  bar.setAttribute("aria-hidden","true");
  header.append(el("h3","","Assignments"),el("span","caption",data.tasks.length+" total"));
  if(overview?.finished)header.append(el("span","finished","Finished"));
  for(const stage of stages){
    const count=counts[stage]??data.tasks.filter(t=>t.state===stage).length;
    const stat=el("div","stat "+stage);
    stat.append(el("strong","",count),el("span","caption",stage));
    stats.append(stat);
    if(count){
      const part=el("span",stage);
      part.style.flexGrow=count;bar.append(part);
    }
  }
  summary.append(header,bar,stats);
  const staffing=overview?.staffing;
  if(staffing){
    const peak=staffing.peak_open==null?"":" · "+staffing.peak_open+" peak open";
    summary.append(el("p","caption",staffing.open_threads+(staffing.open_threads===1?" open thread":" open threads")+peak+
      " · "+staffing.unbound_reserved+" awaiting launch"));
    if(staffing.research_ready)summary.append(el("p","caption",
      staffing.research_ready+" research assignments ready to dispatch"));
  }
  box.replaceChildren(summary);
  function heading(label,count){
    const title=el("h3","sharedTitle",label);
    if(count)title.append(el("span","tiny",count));
    box.append(title);
  }
  const alerts=overview?.alerts||[],reviews=overview?.reviews||[];
  if(overview){
    heading("Needs attention",alerts.length);
    if(!alerts.length)box.append(el("p","caption","No current alerts."));
    for(const item of alerts){
      const row=el("article","alertItem"),line=el("div","tagrow");
      line.append(el("span","alertKind",item.kind.replaceAll("_"," ")));
      if(item.member)line.append(nameButton(item.member));
      row.append(line,el("p","",item.detail));
      if(item.action){
        const next=el("p","nextStep");
        next.append(el("strong","","Next · "),item.action);row.append(next);
      }
      box.append(row);
    }
    if(overview.handoffs?.length)renderHandoffs(box,overview.handoffs);
    heading("Reviews",reviews.length);
    if(!reviews.length)box.append(el("p","caption","No reviews requested."));
    for(const review of reviews){
      const row=el("article","sharedItem"),line=el("div","tagrow");
      line.append(el("span","caption","Author"),nameButton(review.author),
        el("span","caption","· Verifier"),nameButton(review.verifier),
        el("span","right verdict "+(review.status==="pass"?"ok":"warn"),review.status));
      row.append(line);
      if(review.evidence)row.append(el("p","",review.evidence));
      box.append(row);
    }
  }else{
    box.append(el("p","caption","This snapshot includes no alert or review data."));
  }
  if($("channel").hidden)return;
  heading("Channels",channels.size);
  for(const c of channels.values()){
    const row=el("article","sharedItem"),line=el("div","tagrow");
    const jump=button("#"+c.name,()=>openPosts("",c.name),"channelJump");
    jump.append(icon("arrow"));
    line.append(jump,el("span","right caption",c.posts+" "+(c.posts===1?"post":"posts")));
    row.append(line);
    if(c.topic)row.append(el("p","",c.topic));
    if(c.members?.length){
      const names=el("div","tagrow");
      for(const name of c.members)names.append(nameButton(name));
      row.append(names);
    }
    box.append(row);
  }
}
function postView(e){
  const n=el("article","post"),h=el("div","post-head"),b=el("div");
  const from=who(e.sender)||people[0];
  const channel=channelOf(e);
  h.append(nameButton(e.sender),icon("arrow"));
  if(e.recipient!=="all"||$("channel").hidden){
    const to=nameButton(e.recipient);to.className="to";h.append(to);
  }
  if(channel&&!$("channel").hidden)h.append(el("span","tiny","#"+channel));
  if(e.kind==="report")h.append(el("span","pin","Report"));
  if(e.kind==="review")h.append(el("span","pin","Review"));
  if(e.kind==="revise")h.append(el("span","pin","Revision"));
  if(e.kind==="request")h.append(el("span","pin","Request"));
  if(e.kind==="ack")h.append(el("span","pin","Reply"));
  h.append(el("span","number","#"+e.id));
  b.append(h,el("p","post-body",e.text));
  n.append(e.kind==="request"?el("span","avatar ownerBadge","You"):avatar(from),b);return n;
}
function has(s,term){return String(s||"").toLowerCase().includes(term.trim().toLowerCase());}
function renderFeed(){
  const q=$("q").value, filter=$("who").value, channel=$("channel").value;
  const rows=data.events.filter(e=>(!channel||channelOf(e)===channel)&&
    (!filter||[e.sender,e.recipient].includes(filter))&&
    has([e.text,e.kind,e.sender,e.recipient,display(e.sender),display(e.recipient)].join(" "),q));
  if(state.follow)state.last=data.cursor;
  const available=rows.filter(e=>e.id<=state.last).reverse();
  const extra=rows.length-available.length;
  $("updates").hidden=extra===0;
  $("newPosts").textContent="Show "+extra+" new "+(extra===1?"post":"posts");
  $("follow").setAttribute("aria-pressed",String(state.follow));
  const feed=$("posts"); feed.replaceChildren(...available.slice(0,state.limit).map(postView));
  if(available.length>state.limit)feed.append(button("Earlier posts",()=>{state.limit+=40;renderFeed();},"chip"));
  if(!available.length)feed.append(el("div","empty",q||filter||channel?"No matching posts.":"No messages yet. Open Shared to check assignments."));
}
$("follow").onclick=()=>{state.follow=!state.follow;renderFeed();};
$("newPosts").onclick=()=>{state.last=data.cursor;renderFeed();};
$("q").oninput=$("who").onchange=$("channel").onchange=()=>{state.limit=40;renderFeed();};
const drafts=new Map(), sending=new Set(), notices=new Map(), retries=new Map(), expandedPanels=new Map();
let stopTarget=null;
function requestHeading(m){
  if(isDemo())return "Practice controls";
  if(m.state==="closed")return "Follow up with Lead";
  return "Message "+display(m.name);
}
function requestLabel(item){
  const action={message:"Message",followup:"Follow-up",pause:"Pause",resume:"Resume",stop:"Stop"}[item.action];
  const progress={acknowledged:"Acknowledged",forwarded:"Pending with Lead",pending:"Pending",closed:"Closed",superseded:"Superseded"}[item.status];
  return action+" · "+progress;
}
function simulate(m,payload){
  const member=m.name, {action,text}=payload;
  const id=++data.cursor;
  const reply={message:"Message received.",followup:"Follow-up received by the lead.",pause:"Paused at a checkpoint.",resume:"Work resumed.",stop:"Stopped."}[action];
  data.controls??=[];
  data.controls.push({member,id,action,text,recipient:member,created:Date.now()/1000,
                      status:action==="stop"?"closed":"acknowledged",reply:"Demo · "+reply});
  data.events.push({id,kind:"request",sender:"@panel",recipient:member,text:action+(text?" · "+text:"")});
  data.events.push({id:++data.cursor,kind:"ack",sender:member,recipient:"@panel",text:"#"+id+" · Demo · "+reply});
  if(action==="stop"){
    const job=data.tasks.find(x=>x.name===member);
    job.state="closed";job.reason="Stopped in simulation.";data.occupied--;
  }
  update(data);
}
async function requestMember(m,action){
  const token=seq,key=m.name,isText=action==="message"||action==="followup";
  const text=isText?(drafts.get(key)||"").trim():"";
  if(sending.has(key)||(!text&&isText))return;
  const version=m.requests.at(-1)?.id||0;
  let payload=retries.get(key);
  if(!payload||payload.version!==version||payload.action!==action||payload.text!==text){
    payload={member:key,action,text,version,nonce:crypto.randomUUID().replaceAll("-","")};
    retries.set(key,payload);
  }
  sending.add(key);stopTarget=null;notices.delete(key);renderRoster();
  try{
    if(isDemo())simulate(m,payload);
    else{
      const response=await fetch("control",{method:"POST",cache:"no-store",credentials:"omit",
        headers:{"Content-Type":"application/json","X-Swarm":"panel"},body:JSON.stringify(payload),
        signal:AbortSignal.timeout(6500)});
      if(token!==seq)return;
      if(!response.ok){
        notices.set(key,response.status===409?"This member changed. Review the latest state and try again.":
          response.status===400?"Check the message. Use up to 2,000 characters of plain text.":
          "Could not send. Check the connection and try again.");
        return;
      }
      const result=await response.json();
      if(token!==seq)return;
      notices.set(key,"Request #"+result.id+" saved.");
    }
    if(isText&&drafts.get(key)?.trim()===text)drafts.delete(key);
    retries.delete(key);
  }catch{
    if(token===seq)notices.set(key,"Delivery unconfirmed. Check the history before retrying.");
  }finally{
    if(token===seq){
      sending.delete(key);
      if(!isDemo()){clearTimeout(timer);await poll(token);}
      if(token===seq&&state.tab==="members")renderRoster();
    }
  }
}
function disclosure(m,key,title,children){
  const box=el("details","disclosure"),id=m.id+"-"+key;
  box.append(el("summary","",title),...children);
  box.open=expandedPanels.get(id)??false;
  box.ontoggle=()=>{if(box.isConnected)expandedPanels.set(id,box.open);};
  return box;
}
function controlBox(m){
  const closed=m.state==="closed",key=m.name,sim=isDemo(),busy=sending.has(key);
  const holding=m.flow?.action==="pause",stopping=!closed&&m.flow?.action==="stop";
  const box=el("section","controlBox"),title=el("div","titleline");
  title.append(el("strong","",stopping?"Stop requested":requestHeading(m)));
  if(sim)title.append(el("span","pin","Simulation only"));
  box.append(title);
  const hint=sim?"Try the controls here. Your real board stays unchanged.":
    stopping?"Waiting for the lead to confirm closure. The worker still occupies a slot.":
    closed?"This worker is closed. Lead can pick up your note on the next board check.":
    !m.id?"Lead reads this board at checkpoints. Use the main chat to get attention immediately.":
    !m.bound?"This message waits for the worker to start.":
    m.state==="reported"?"This worker has reported. Lead can relay your note when it checks the board.":
    "The worker checks requests between steps.";
  if(!stopping){
    const field=el("textarea","instruction");
    field.placeholder=closed?"What should Lead revisit?":"Ask a question or change the direction…";
    field.setAttribute("aria-label",requestHeading(m));field.maxLength=2000;field.rows=2;
    field.value=drafts.get(key)||"";
    const actions=el("div","tagrow");
    const submit=button(busy?"Sending…":closed?"Send to Lead":"Send",()=>requestMember(m,closed?"followup":"message"),"chip send");
    submit.append(icon("arrow"));submit.disabled=busy||!field.value.trim();
    field.oninput=()=>{drafts.set(key,field.value);submit.disabled=busy||!field.value.trim();};
    field.onkeydown=e=>{if((e.ctrlKey||e.metaKey)&&e.key==="Enter"&&!e.isComposing){e.preventDefault();submit.click();}};
    actions.append(submit);
    if(m.id&&m.bound&&!closed){
      const hold=button(holding?"Resume":"Pause",()=>requestMember(m,holding?"resume":"pause"),"chip");
      hold.prepend(icon(holding?"play":"pause"));
      const stop=button("Stop",()=>{stopTarget=key;renderRoster();},"chip stop");
      stop.disabled=hold.disabled=busy;actions.append(hold,stop);
    }
    box.append(field,actions);
    if(stopTarget===key){
      const confirm=el("div","confirmStop");
      confirm.append(el("strong","","Stop "+display(key)+"?"),
        el("div","caption","Lead will close the worker at a checkpoint. Existing changes stay in place."));
      const choices=el("div","tagrow");
      choices.append(button("Cancel",()=>{stopTarget=null;renderRoster();},"chip"),
                     button("Confirm stop",()=>requestMember(m,"stop"),"chip stop"));
      confirm.append(choices);box.append(confirm);
    }
  }
  box.append(el("div","caption",hint));
  if(!sim&&!stopping)box.append(el("div","caption","Visible to the team. If idle, say “Check my swarm requests” in chat."));
  if(notices.has(key)){
    const notice=el("div","receipt",notices.get(key));notice.setAttribute("role","status");box.append(notice);
  }
  const items=m.requests.slice().reverse().map(item=>{
    const line=el("div","requestLine"),head=el("div","tagrow");
    const pending=["pending","forwarded"].includes(item.status);
    head.append(el("strong",pending?"warn":"",requestLabel(item)),
      el("span","number","#"+item.id+" · "+new Date(item.created*1000).toLocaleTimeString([],{hour:"2-digit",minute:"2-digit"})));
    line.append(head);
    if(item.text)line.append(el("p","",item.text));
    if(item.reply)line.append(el("p","reply",display(item.recipient)+" · "+item.reply));
    return line;
  });
  if(items.length)box.append(items[0]);
  if(items.length>1)box.append(disclosure(m,"requests","Earlier requests ("+(items.length-1)+")",items.slice(1)));
  return box;
}
function evidence(m){
  const related=data.events.filter(e=>e.sender===m.name||e.recipient===m.name).reverse();
  const findings=data.sources.filter(s=>s.owner===m.name);
  const result=el("div","memberAudit");
  if(related.length){
    const body=related.slice(0,12).map(e=>{
      const item=el("div","auditLine");
      item.append(el("div","caption","#"+e.id+" · "+display(e.sender)+" → "+display(e.recipient)+" · "+e.kind),el("p","",e.text));
      return item;
    });
    result.append(disclosure(m,"activity",related.length>12?"Recent activity (12 of "+related.length+")":"Activity ("+related.length+")",body));
  }
  if(findings.length)result.append(disclosure(m,"sources","Sources ("+findings.length+")",findings.map(s=>{
    const item=el("div","auditLine");
    item.append(el("strong","",s.ref),el("p","",s.finding||"Finding pending."));return item;
  })));
  return result;
}
function rosterCard(m) {
  const n=el("article","member"),expanded=m.name===state.selected;
  n.dataset.member=m.id;
  const b=button("",()=>{
    if(expanded){state.selected=null;deskView();renderRoster();}
    else choose(m.name);
    const target=$("roster").querySelector('[data-member="'+m.id+'"] button')||$("archiveToggle");
    target?.focus({preventScroll:true});
  },"personrow");
  b.setAttribute("aria-expanded",String(expanded));
  const bio=el("span","bio"),top=el("span","titleline");
  top.append(tint(el("span","memberName",display(m.name)),m));
  if(m.id===0)top.append(el("span","pin","Coordinator"));
  const pending=m.requests.filter(x=>x.status==="pending"||x.status==="forwarded").length;
  if(pending)top.append(el("span","pin warn",pending+" pending"));
  const specs=m.specs,meta=m.meta;
  const line=el("span","memberSpecs");
  line.append(el("span","modelName",specs.modelText),el("span","effortName",specs.effortText));
  line.title=specs.raw?specs.raw+" · "+specs.origin:specs.modelText;
  bio.append(top,line);
  if(meta){
    const info=el("span","memberMeta");
    if(meta.role)info.append(el("span","",meta.role));
    if(meta.channel)info.append(el("span","pin","#"+meta.channel));
    if(meta.phase&&meta.phase!==m.state&&m.status!=="hold"&&m.state!=="closed"){
      const warning=["blocked","quota","paused"].includes(meta.phase);
      info.append(el("span",warning?"warn":"",meta.phase));
    }
    bio.append(info);
  }
  if(!expanded)bio.append(el("span","caption truncate",m.brief));
  const status=el("span","status status-"+m.status);
  status.append(el("span","dot"),m.label);
  b.append(avatar(m,false),bio,status,icon(expanded?"down":"right"));n.append(b);
  if(expanded) {
    const det=el("div"), tags=el("div","tagrow");
    if(specs.raw)tags.append(el("span","tiny","Model · "+specs.raw));
    if(specs.origin)tags.append(el("span","tiny",specs.origin));
    if(specs.effort)tags.append(el("span","tiny","Effort · "+specs.effortText));
    if(m.requested_effort&&m.requested_effort!==specs.effort)
      tags.append(el("span","tiny","Requested effort · "+m.requested_effort));
    if(!m.id&&data.lead==="persistent"&&specs.effort!=="persistent")tags.append(el("span","tiny","Persistent requested"));
    if(roomOf(m)!==null)tags.append(el("span","tiny","Room "+(roomOf(m)+1)));
    if(meta?.parent)tags.append(el("span","tiny","Reports to "+display(meta.parent)));
    if(meta?.workspace)tags.append(el("span","tiny",meta.workspace==="isolated"?"Isolated workspace":"Workspace assigned"));
    if(m.mode_at_reservation)tags.append(el("span","tiny",m.mode_at_reservation));
    det.append(tags,el("p","",m.brief));
    if(meta?.note)det.append(el("p","",meta.note));
    if(meta?.updated>0)det.append(el("span","caption","Updated "+new Date(meta.updated*1000).toLocaleString()));
    if(m.scope)det.append(el("p","latest","Scope · "+m.scope));
    if(m.id)det.append(el("p","latest",m.writes?.length?"Allowed edits · "+m.writes.join(", "):"Read-only assignment"));
    if(m.reason)det.append(el("p","latest","Closed · "+m.reason));
    det.append(controlBox(m),evidence(m));
    const actions=el("div","tagrow");
    actions.append(button("Show posts",()=>openPosts(m.name,""),"chip"));
    if(roomOf(m)!==null)actions.append(button("Find desk",()=>{pageAt(roomOf(m),m);$("sky").parentElement.scrollIntoView({block:"nearest"});},"chip"));
    det.append(actions);n.append(det);
  }
  return n;
}
function renderRoster(){
  const q=$("memberQ").value, group=$("roster");
  const field=group.querySelector("textarea:focus");
  const caret=field?[field.selectionStart,field.selectionEnd,field.scrollTop]:null;
  if(stopTarget!==state.selected)stopTarget=null;
  const matches=people.filter(m=>has([display(m.name),m.brief,m.scope,m.label,m.specs.raw,
    m.specs.summary,m.specs.effort,m.requested_effort,m.meta?.role,m.meta?.parent,
    m.meta?.channel?"#"+m.meta.channel:"",m.meta?.phase,m.meta?.note].join(" "),q));
  const archived=matches.filter(m=>m.state==="closed");
  const selectedArchive=archived.find(m=>m.name===state.selected);
  const showHistory=state.archive||Boolean(q.trim());
  const shown=showHistory?matches.length:seated.length+(selectedArchive?1:0);
  $("memberCount").textContent=shown+" of "+people.length;
  group.replaceChildren();let last=-1;
  for(const m of matches){
    if(m.state==="closed")continue;
    if(m.id&&last!==roomOf(m)){
      last=roomOf(m);
      const h=el("h3","rosterTitle","Room "+(last+1));
      h.append(button("View room",()=>{pageAt(roomOf(m));$("viewport").scrollIntoView({block:"nearest"});},"roomJump"));
      group.append(h);
    }
    group.append(rosterCard(m));
  }
  if(archived.length){
    const header=el("h3","rosterTitle","Closed ("+archived.length+")");
    if(!q.trim()){
      const toggle=button(showHistory?"Hide history":"Show history",()=>{
        if(showHistory&&selectedArchive)state.selected=null;
        state.archive=!showHistory;
        renderRoster();
        $("archiveToggle").focus({preventScroll:true});
      },"roomJump");
      toggle.id="archiveToggle";
      toggle.setAttribute("aria-expanded",String(showHistory));
      header.append(toggle);
    }
    group.append(header);
    if(showHistory)for(const m of archived)group.append(rosterCard(m));
    else if(selectedArchive)group.append(rosterCard(selectedArchive));
  }
  if(!matches.length)group.append(el("div","empty","No matching members."));
  const next=group.querySelector("textarea");
  if(next&&caret&&next.value===field.value){
    next.focus({preventScroll:true});next.setSelectionRange(caret[0],caret[1]);next.scrollTop=caret[2];
  }
}
$("memberQ").oninput=renderRoster;
function renderShared(){
  const k=$("kind").value, q=$("sharedQ").value, box=$("commons");
  box.replaceChildren(el("h3","sharedTitle","Shared across all rooms"));
  const entries=k==="sources"?data.sources:k==="tasks"?data.tasks:data.events.filter(e=>e.recipient==="all").reverse();
  let total=0;
  for(const x of entries){
    const owner=x.owner||x.sender||x.name,m=who(owner);
    if(!has([owner,display(owner),x.ref,x.finding,x.brief,x.scope,x.text,m?.label].join(" "),q))continue;
    total++;
    if(k==="announcements"){box.append(postView(x));continue;}
    const row=el("article","sharedItem"),line=el("div","tagrow");
    line.append(nameButton(owner));
    if(roomOf(m)!==null) line.append(button("Room "+(roomOf(m)+1),()=>choose(owner),"roomJump"));
    const status=k==="tasks"?m.label:x.finding?"Available":"In review";
    line.append(el("span","right tiny",status));
    row.append(line);
    if(k==="sources"){
      row.append(el("h3","",x.ref),el("p","",x.finding||"Claimed by "+display(owner)+". Finding pending."));
    }else{
      row.append(el("p","",x.brief));
      if(x.scope)row.append(el("div","caption","Scope · "+x.scope));
      if(x.writes?.length)row.append(el("div","caption","Edits · "+x.writes.join(", ")));
    }
    box.append(row);
  }
  if(!total)box.append(el("div","empty",q?"No matching shared items.":k==="sources"?"No sources claimed yet.":"No "+k+" yet."));
}
$("kind").onchange=$("sharedQ").oninput=renderShared;
function stopReplay(){clearInterval(state.playing);state.playing=null;toggleIcon("play","play","Play messages");}
function seekTo(n){
  state.step=Math.max(0,Math.min(data.events.length,n));renderGraph();
}
function play(){
  if(state.playing){stopReplay();return;}
  if(state.step>=data.events.length)seekTo(0);
  toggleIcon("play","pause","Pause replay");
  state.playing=setInterval(()=>{
    seekTo(state.step+1);
    if(state.step===data.events.length)stopReplay();
  },1850);
}
$("prev").onclick=()=>{stopReplay();seekTo(state.step-1);};
$("next").onclick=()=>{stopReplay();seekTo(state.step+1);};
$("latest").onclick=()=>{stopReplay();seekTo(data.events.length);};
$("play").onclick=play;
$("seek").oninput=e=>{stopReplay();seekTo(Number(e.target.value));};
function drawEdge(g,a,b,hue,count,hot){
  if(!a||!b||a===b)return;
  const angle=Math.atan2(b.y-a.y,b.x-a.x),dx=Math.cos(angle),dy=Math.sin(angle);
  const x=a.x+dx*22-dy*4,y=a.y+dy*22+dx*4;
  const u=b.x-dx*26-dy*4,v=b.y-dy*26+dx*4;
  g.beginPath();g.strokeStyle=hue;g.globalAlpha=hot?1:.42;g.lineWidth=(hot?2:1)+Math.min(3,Math.log2(count));
  g.moveTo(x,y);g.lineTo(u,v);g.stroke();
  g.beginPath();g.moveTo(u+dx*5,v+dy*5);g.lineTo(u-dx*4-dy*4,v-dy*4+dx*4);
  g.lineTo(u-dx*4+dy*4,v-dy*4-dx*4);g.closePath();g.fillStyle=hue;g.fill();g.globalAlpha=1;
}
function renderGraph(){
  if(state.tab!=="graph"||!data)return;
  const n=data.events.length, seen=data.events.slice(0,state.step), current=seen.at(-1);
  const nodes=$("nodes"), net=$("network"), c=$("edges");
  const w=net.clientWidth,h=net.clientHeight, scale=Math.min(2,window.devicePixelRatio||1);
  c.width=Math.ceil(w*scale);c.height=Math.ceil(h*scale);
  const g=c.getContext("2d");g.scale(scale,scale);nodes.replaceChildren();
  const recentNames=new Set(["lead"]);
  // Keep both endpoints of the selected post, even across room boundaries.
  for(const e of seen.slice().reverse())for(const name of [e.sender,e.recipient]){
    if(recentNames.size<7&&who(name))recentNames.add(name);
  }
  for(const p of seated){if(recentNames.size<7)recentNames.add(p.name);}
  const group=people.filter(p=>recentNames.has(p.name));
  const points=new Map();
  for(const [i,m] of group.entries()){
    const theta=Math.PI*2*(i-1)/Math.max(1,group.length-1)-Math.PI/2;
    const x=i===0?w/2:w/2+.36*w*Math.cos(theta), y=i===0?h/2:h/2+(h/2-36)*Math.sin(theta);
    const hot=current&&(current.sender===m.name||current.recipient===m.name||current.recipient==="all");
    const b=tint(button("",()=>choose(m.name),"node"+(hot?" hot":"")),m);
    const location=!m.id?"Coordinator":roomOf(m)===null?"Closed":"Room "+(roomOf(m)+1);
    b.append(avatar(m,false),el("strong","",display(m.name)));b.title=display(m.name)+" · "+location+" · "+m.specs.summary;
    b.style.left=x+"px";b.style.top=y+"px";nodes.append(b);points.set(m.name,{x,y:y-10});
  }
  const links=new Map();
  for(const e of seen){
    if(!points.has(e.sender))continue;
    for(const dst of e.recipient==="all"?points.keys():[e.recipient]){
      if(!points.has(dst)||dst===e.sender)continue;
      const id=JSON.stringify([e.sender,dst]);
      links.set(id,{a:e.sender,b:dst,n:(links.get(id)?.n||0)+1,hot:current===e});
    }
  }
  for(const line of [...links.values()].sort((p,q)=>Number(p.hot)-Number(q.hot))){
    drawEdge(g,points.get(line.a),points.get(line.b),Studio.color(who(line.a).id),line.n,line.hot);
  }
  $("seek").max=String(n||1);$("seek").value=String(state.step);
  $("prev").disabled=!state.step;$("next").disabled=state.step>=n;
  $("play").disabled=$("seek").disabled=!n;$("latest").disabled=state.step===n;
  const summary=state.step+" / "+n+" posts"+(people.length>group.length?" · "+group.length+" recent members shown across rooms":"");
  $("replay").replaceChildren(el("div","caption",summary),current?postView(current):el("div","empty",n?"Press play to follow the conversation.":"No messages yet."));
}
new ResizeObserver(()=>renderGraph()).observe($("network"));
function indicate(ok=true) {
  const c=$("connection");
  c.className=ok?(isDemo()?"warn":"ok"):"warn";
  c.textContent=!ok?"Disconnected":isDemo()?"Simulation":"Board connected";
  $("error").hidden=ok;
  if(!ok)$("error").textContent="Board unavailable. The last snapshot may be out of date. Ask the lead to reopen the pixel panel if the session expired.";
}
function update(next,reset=false){
  const onLast=!state.playing&&(!data||state.step===data.events.length);
  data=next;
  if(reset||!data.overview?.handoffs?.length)state.handoffPage=0;
  $("capacity").disabled=$("roomIndex").disabled=false;
  $("tabs").querySelectorAll("button").forEach(b=>b.disabled=false);
  const leadActive=data.tasks.some(t=>t.state!=="closed");
  people=[{name:"lead",id:0,status:leadActive?"active":"closed",label:leadActive?"Lead":"Idle",active:leadActive,brief:data.goal},
    ...data.tasks.map((t,i)=>{
      const status=t.state==="reserved"&&t.bound?"active":t.state;
      const label=({active:isDemo()?"Working":"Assigned",reserved:"Reserved",queued:"Queued",reported:"Reported",closed:"Closed"})[status]||t.state;
      return {...t,id:i+1,status,label,active:status==="active"};
    })];
  lookup=new Map(people.map(p=>[p.name,p]));
  seated=people.filter(m=>m.state!=="closed");
  seated.forEach((m,i)=>{m.seat=i;});
  const members=data.overview?.members||{};
  for(const m of people){
    m.specs=memberSpecs(m);m.requests=[];
    if(Object.hasOwn(members,m.name))m.meta=members[m.name];
  }
  for(const record of data.controls||[])who(record.member)?.requests.push(record);
  for(const m of people){
    const flow=m.requests.findLast(x=>["pause","resume","stop"].includes(x.action));
    m.flow=flow&&["pending","acknowledged"].includes(flow.status)?flow:null;
    if(m.state==="closed")continue;
    if(m.flow?.action==="stop")m.label=m.flow.status==="acknowledged"?"Stopping":"Stop requested";
    else if(m.flow?.action==="pause")m.label=m.flow.status==="acknowledged"?"Paused":"Pause requested";
    else if(m.flow?.action==="resume"&&m.flow.status==="pending")m.label="Resume requested";
    else continue;
    m.status="hold";m.active=false;
  }
  const chooseFilter=$("who").value;
  $("who").replaceChildren(new Option("All members",""),...people.map(p=>new Option(display(p.name),p.name)));
  if(who(chooseFilter)&&!reset)$("who").value=chooseFilter;
  updateChannels();
  const signal=$("alertSignal"),alerts=data.overview?.alerts?.length||0;
  signal.hidden=!alerts;
  signal.textContent=alerts?alerts+" active alert"+(alerts===1?"":"s"):"";
  signal.parentElement.title=signal.textContent;
  if(onLast||reset)state.step=data.events.length;
  if(reset)state.last=data.cursor;
  state.page=roomOf(who(state.selected))??Math.min(state.page,roomCount()-1);
  const total=seated.length-1;
  $("count").textContent=String(seated.length);
  $("mode").textContent=data.mode;
  document.title="Swarm · "+(isDemo()?"Demo":data.mode.slice(0,1).toUpperCase()+data.mode.slice(1));
  $("goal").textContent=data.goal;
  const reported=data.tasks.filter(t=>t.state==="reported").length;
  $("occupancy").textContent=isDemo()?people.slice(1).filter(x=>x.active).length+" working · "+reported+" reported":
    total+" worker"+(total===1?"":"s")+" · "+data.occupied+" open"+(data.slots===null?"":" / "+data.slots+" slots");
  $("note").hidden=isDemo()||data.occupied>0;
  $("note").textContent=total?"No open workers on this board.":data.tasks.length?
    "All workers closed. Find their history in Members.":"Waiting for the first assignment.";
  indicate();deskView();renderCurrent();
}
async function poll(token){
  if(token!==seq||isDemo())return;
  const request=++pollId;
  try{
    if(!document.hidden||!data){
      const response=await fetch("state",{cache:"no-store",credentials:"omit",signal:AbortSignal.timeout(6000)});
      if(!response.ok)throw Error("Unavailable");
      const body=await response.text();if(token!==seq||request!==pollId)return;
      if(body!==recent){update(JSON.parse(body),!data);recent=body;}
      indicate();
    }
  }catch{if(token===seq&&request===pollId)indicate(false);}
  if(token===seq&&request===pollId)timer=setTimeout(()=>poll(token),document.hidden?20000:3000);
}
let pollId=0;
function setSource(v){
  clearTimeout(timer);stopReplay();seq++;recent="";
  for(const cache of [drafts,sending,notices,retries,expandedPanels])cache.clear();
  stopTarget=null;
  state.source=v;state.selected=null;state.page=0;state.last=0;state.limit=40;state.follow=true;
  state.capacity=v==="large"?10:5;
  $("source").value=v;
  for(const id of ["q","memberQ","sharedQ"])$(id).value="";
  $("kind").value="sources";$("who").replaceChildren();$("viewport").scrollTop=0;
  data=null;visible=[];people=[];seated=[];state.archive=false;lookup.clear();
  for(const id of ["overview","channel","posts","roster","commons","seats","replay","nodes"])$(id).replaceChildren();
  $("channel").hidden=$("alertSignal").hidden=true;
  $("alertSignal").textContent=$("alertSignal").parentElement.title="";
  $("room").getContext("2d").clearRect(0,0,$("room").width,$("room").height);
  $("mode").textContent="";$("connection").textContent="Connecting";$("note").hidden=true;
  $("occupancy").textContent="";$("goal").textContent="";$("count").textContent="";
  $("roomIndex").replaceChildren(new Option("Room","0"));$("backRoom").disabled=$("nextRoom").disabled=true;
  $("capacity").disabled=$("roomIndex").disabled=true;
  $("tabs").querySelectorAll("button").forEach(b=>b.disabled=true);
  $("error").hidden=true;
  tab("board");
  if(isDemo())update(demo(v==="large"),true);else poll(seq);
}
$("source").onchange=e=>setSource(e.target.value);
animateControls();
setSource(location.hash==="#demo"?"large":location.hash==="#small"?"small":"real");
})();
