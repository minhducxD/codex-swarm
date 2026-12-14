/* Original low-resolution sprite set and room. The room never runs model calls. */
"use strict";
window.Studio = (() => {
  const W = 336, H = 160, ink = "#181632";
  const colors = [
    ["#bb9afa", "#7956bb", "#efe0ff", "#7352ae"],
    ["#73dfbd", "#32989d", "#c4ffde", "#266879"],
    ["#ffab72", "#d16156", "#ffe2a0", "#933f55"],
    ["#fc90b4", "#c9578d", "#ffd8dc", "#8a436f"],
    ["#7fc8ff", "#557ccd", "#bceffe", "#43549e"],
    ["#f7d668", "#db9351", "#fff3b7", "#955a4e"],
    ["#99df78", "#4ca073", "#e8ffaf", "#387566"],
    ["#c1c9ee", "#7886bb", "#f5eeff", "#5a6089"]
  ];
  const palette = i => i ? 1+(i-1)%(colors.length-1) : 0;
  const color = i => colors[palette(i)][0];
  function seat(index) {
    if (index<3) return [[168,62],[60,65],[276,65]][index];
    return [60+(index%3)*108,65+51*Math.floor(index/3)];
  }
  const ctx = c => c.getContext("2d");
  function surface(w, h) {
    const c = document.createElement("canvas");
    c.width = w; c.height = h;
    return c;
  }
  function paint(g) {
    function r(x,y,w,h,c) {
      g.fillStyle=c;
      g.fillRect(Math.round(x),Math.round(y),w,h);
    }
    function box(x,y,w,h,c) {
      r(x+1,y,w-2,h,c); r(x,y+1,w,h-2,c);
    }
    function oval(x,y,a,b,c) {
      for(let k=-b;k<=b;k++){
        const half=Math.round(a*Math.sqrt(1-k*k/(b*b)));
        r(x-half,y+k,half*2+1,1,c);
      }
    }
    function line(x,y,X,Y,c) {
      const n=Math.max(Math.abs(X-x),Math.abs(Y-y),1);
      for(let j=0;j<=n;j++)r(x+(X-x)*j/n,y+(Y-y)*j/n,1,1,c);
    }
    return {r,box,oval,line};
  }
  function face(g, id, blink=false, sleepy=false) {
    const {r,box,line}=paint(g);
    const kind = palette(id), [hue,dim,lit,shade] = colors[kind];
    const metal="#343151";
    // Antennae, steam ears, headphones and other silhouettes.
    if (!kind) {
      r(-6,-7,12,6,ink);
      r(-6,-9,3,4,ink);r(4,-9,3,4,ink);r(-1,-10,3,4,ink);
      r(-5,-7,10,6,"#fcaa4c");r(-5,-8,1,4,"#ffe488");
      r(0,-9,1,5,"#ffe488");r(5,-8,1,4,"#ffe488");
      r(-4,-6,9,2,"#ffdb72");r(-3,-5,1,1,"#ffffdc");r(0,-6,1,2,"#ff9282");
    } else if (kind===1||kind===6) {
      line(0,-2,0,-6,ink);
      box(-6,-8,6,4,ink);r(-5,-7,4,2,"#88cd74");r(-4,-7,2,1,"#dcfa80");
      box(0,-9,6,5,ink);r(1,-8,4,2,"#6bcc88");r(2,-8,2,1,"#d1f077");
      r(0,-6,1,3,"#65af63");
    } else if(kind===2) {
      box(-9,-6,18,9,ink);box(-8,-5,16,8,"#5c435d");r(-6,-5,11,1,"#ffd783");
    } else if(kind===3 || kind===7) {
      for(const f of [-1,1]) {
        const a=f<0?-9:4;
        r(a,-8,5,8,ink);r(a+1,-7,3,6,hue);r(a+2,-6,1,3,lit);
        r(a+(f<0?4:-1),-6,2,4,ink);
      }
    } else {
      line(0,-2,kind===4?4:-4,-7,ink);
      const a=kind===4?4:-4;
      box(a-2,-10,5,5,ink);box(a-1,-9,3,3,hue);r(a-1,-9,2,1,lit);
    }
    box(-9,-3,19,15,ink);r(-7,-4,15,1,ink);
    box(-8,-2,17,13,dim);r(-6,-3,13,1,hue);
    box(-8,-2,17,10,hue);r(-6,-2,11,1,lit);r(-7,-1,3,1,lit);
    r(-8,0,1,4,lit);r(8,0,1,7,dim);
    box(-11,1,4,8,ink);box(8,1,4,8,ink);
    r(-10,2,2,5,kind===2?"#5d5579":dim);r(9,2,2,5,kind===2?"#5d5579":dim);
    r(-10,2,2,2,kind===2?"#ffe4ab":hue);r(9,2,2,2,hue);
    if(kind===2){r(-11,3,1,3,"#ffaa69");r(11,3,1,3,"#ffaa69");}
    box(-6,0,14,10,dim);box(-6,0,14,9,ink);box(-5,1,12,6,"#252743");
    r(-4,1,9,1,metal);r(-5,2,2,1,"#4a4464");
    const eyes=kind===0?"#bafded":lit;
    for(const x of [-3,3]) {
      if (sleepy||blink){r(x,5,3,1,eyes);}
      else {r(x,3,2,3,eyes); r(x,3,1,1,"#fffefa");}
    }
    r(-5,6,2,1,"#ae6083"); r(5,6,2,1,"#ae6083");
    r(0,7,2,1,sleepy?"#c391ec":hue);
    if(kind===4){r(-7,0,16,2,shade);r(-6,-1,16,2,hue);r(6,0,4,1,lit);}
    if(kind===5){r(-6,2,13,1,shade);r(-1,3,1,4,shade);r(1,3,1,4,shade);}
    if(!kind){r(-5,-4,11,1,"#ffce60");r(-3,-4,2,1,"#fff5ab");}
    r(-4,9,8,1,dim);r(-3,9,4,1,hue);
  }
  function avatar(id) {
    const c=surface(30,30),g=ctx(c),{r,box}=paint(g);
    g.translate(14,13);
    box(-8,10,17,10,ink);r(-6,12,13,5,color(id));
    face(g,id);
    return c;
  }
  function scenery(night) {
    const c=surface(W,H),g=ctx(c),{r,box,oval,line}=paint(g);
    let seed=991;
    function rand(n){seed=(1664525*seed+1013904223)>>>0;return Math.floor(seed/(2**32)*n);}
    const sky=night?["#231e54","#342a6e","#493583","#5c4394","#74579c","#935eac","#b87dab"]:
      ["#7f6bc3","#aa80d0","#cf8dc9","#ed97b4","#ffa98f","#ffc37f","#ffe396"];
    const cloud=night?["#635488","#524178","#826194"]:["#ffd2af","#f6a7a3","#ffe0bc"];
    const city=night?["#654d90","#443973","#2e305d","#25244e"]:["#d585a7","#ac6da0","#775888","#514574"];
    // The horizon is quantized to retain crisp edges under nearest-neighbour scaling.
    for(let y=0;y<61;y++){
      const a=Math.min(5,Math.floor(y/8)), f=Math.min(1,(y-a*8)/8);
      r(0,y,W,1,sky[a+(f>=.5?1:0)]);
      if(f>.1 && f<.9){
        for(let x=y%2;x<W;x+=2)if(rand(100)<(f<.5?f:1-f)*72)r(x,y,1,1,sky[a+(f<.5?1:0)]);
      }
    }
    function puff(x,y,w,h) {
      r(x,y,w,2,cloud[1]); r(x+5,y-1,w-9,2,cloud[0]);
      for(let i=0;i<6;i++){
        const a=x+rand(w-8),d=1+rand(h);
        r(a,y-d,7+rand(9),d+1,cloud[0]);r(a+2,y-d-1,6,1,cloud[2]);
      }
      r(x+12,y+3,w/2|0,1,cloud[2]);
    }
    puff(4,24,53,4); puff(60,12,39,4);puff(97,28,38,3); puff(225,21,64,5);puff(283,10,44,5);
    if(night)for(let j=0;j<57;j++)r(rand(W),rand(34),1,1,"#f6deef");
    const sunx=176, suny=night?19:29;
    oval(sunx,suny,23,22,night?"#9894ef21":"#ffd18238");
    oval(sunx,suny,19,18,night?"#aaa4ff28":"#ffcf8077");
    oval(sunx,suny,15,15,night?"#eee3fb":"#fff4b0");
    if(night){oval(sunx+6,suny-4,13,12,"#46377d");}
    else {r(153,32,46,1,"#ffcd8b");r(162,36,47,1,"#ffc17f");r(146,39,52,1,"#ffb280");}
    for(let i=0;i<8;i++)r(7+rand(310),17+rand(14),9+rand(11),1,cloud[0]);
    for(const [x,y] of [[129,16],[119,19],[211,12]]) {
      r(x,y,2,1,city[2]);r(x+2,y+1,1,1,city[2]);r(x+3,y,2,1,city[2]);
    }
    for(let x=0;x<W;x++){
      const y=Math.round(37+Math.sin(x*.096)*3+Math.cos(x*.052)*4+rand(2));
      r(x,y,1,63-y,city[0]);
    }
    for(let l=1;l<=3;l++) {
      for(let x=0;x<W;){
        const w=5+rand(13),roof=29+l*7+rand(12)-(x>140&&x<215?0:rand(14));
        r(x,roof,w,66-roof,city[l]);
        if(rand(2))r(x+2,roof-2,w-4,2,city[l]);
        if(!rand(4))r(x+3,roof-rand(8),1,8,city[l]);
        if(l<3)r(x+(x<sunx?w-2:0),roof,2,66-roof,city[l+1]);
        for(let y=roof+2;y<60;y+=4)for(let p=x+2;p<x+w-1;p+=3) {
          if(rand(5)<2)r(p,y,1+rand(2),2,rand(3)?cloud[1]:"#ffe6a0");
        }
        x+=w+1;
      }
    }
    for(const x of [86,247]){
      const y=x===86?23:17;
      r(x,y,2,40,city[2]);r(x-1,y+4,4,33,city[2]);r(x-3,y+7,8,3,city[2]);
      r(x-2,y+6,6,1,city[2]);r(x-1,y+8,4,1,cloud[1]);r(x,y-3,1,4,city[2]);r(x,y-4,1,1,"#ffd4ab");
    }
    // Window casing, floorboards and reflected light.
    r(0,61,W,11,"#312946");r(0,62,W,2,"#765475");r(0,62,W,1,"#e3938c");
    for(const x of [21,111,222,310]){
      r(x,0,5,62,"#2c2547");r(x,0,1,62,"#715279");r(x+4,0,1,62,"#956180");
      r(x+(x<160?5:-2),0,2,61,"#46395d4d");
    }
    r(0,0,W,3,"#302547");r(0,3,W,1,"#5e4167");
    for(let y=70;y<H;y+=8){
      r(0,y,W,8,[night?"#393351":"#543954",night?"#343150":"#4b3653"][rand(2)]);
      r(0,y,W,1,"#302743");
      for(let x=0;x<W;){
        r(x,y,1,8,"#382c49");x+=21+rand(29);
      }
      for(let x=0;x<24;x++)r(rand(W),y+rand(6)+1,rand(9)+3,1,rand(2)?"#b9738626":"#20163226");
    }
    for(let k=0;k<86;k++){
      for(const [x,w] of [[25,84],[116,106],[227,83]]){
        r(x+Math.round((x-150)*k/355),70+k,w+Math.round(k/7),1,night?"#aa99ee12":"#f691771a");
      }
    }
    function vine(x,y,h){
      r(x,y,1,h,"#1d2b38");
      for(let i=0;i<h;i+=4){
        const side=rand(2);
        r(x+(side?-3:0),y+i,4,2,"#255051");r(x+(side?-3:2),y+i+1,2,2,"#347469");
        r(x+(side?-3:2),y+i,2,1,rand(3)?"#65a074":"#bad675");
      }
    }
    function plant(x,y,big=false){
      const size=big?15:9;
      oval(x,y+1,big?11:7,2,"#211c36");
      for(let k=0;k<9;k++){
        const dx=rand(size+4)-Math.floor((size+4)/2), dy=rand(size)+size-1;
        line(x,y-4, x+dx,y-dy,"#162b39");
        box(x+dx-2,y-dy-1,5,6,"#183244");
        box(x+dx-2,y-dy-2,4,6,rand(3)?"#357268":"#41997b");
        r(x+dx-1,y-dy-2,2,2,rand(2)?"#73c77c":"#a3d880");
      }
      const w=big?8:5;
      box(x-w,y-7,2*w,9,ink);r(x-w+1,y-7,2*w-2,7,"#a75865");
      r(x-w,y-8,w*2,3,"#db806c");r(x-w,y-8,2*w,1,"#ffb48b");r(x-w+1,y-4,2,3,"#ed8e6e");
    }
    for(const x of [0,312]){
      r(x,0,24,97,"#241e3b");r(x,4,23,91,"#382745");
      for(let y=21;y<90;y+=18){
        for(let k=1;k<20;){
          const h=8+rand(8), w=2+rand(4);
          r(x+k,y-h,w,h,["#74528a","#c56676","#39757b","#ac7d68","#5e527b"][rand(5)]);
          r(x+k,y-h+2,w,1,"#ffd79d66");k+=w+1;
        }
        r(x,y,24,4,"#201b38");r(x,y,24,1,"#956075");
      }
    }
    for(const [x,h] of [[4,39],[10,18],[17,27],[23,31],[29,20],[34,11],[41,8],[97,8],[108,12],[114,19],[119,10],[224,8],[230,12],[235,6],[299,9],[305,16],[311,30],[315,20],[320,24],[327,15],[333,29]])vine(x,2,h);
    for(const x of [52,280]){
      r(x,0,1,12,"#231c37");box(x-2,11,5,4,"#312444");box(x-5,14,11,4,"#473056");r(x-6,17,13,2,"#251d3b");
      oval(x,19,8,6,"#ffb26250");r(x-4,18,9,2,"#ffba5a");r(x-2,18,5,3,"#fff4ac");
    }
    plant(17,93,true);plant(321,95,true);plant(97,63);plant(237,63);
    plant(14,157,true);plant(322,158,true);
    // Books and a curled-up cat between the desks.
    for(let y=0;y<3;y++){
      r(213+y,107-y*3,15,3,["#8864a1","#df8f77","#5a9a95"][y]);
      r(215+y,108-y*3,12,1,"#ecd0a4");
    }
    oval(112,150,14,3,"#271d3a");box(103,141,18,8,ink);box(104,142,16,6,"#d47754");r(106,141,11,3,"#ed9568");
    for(let i=0;i<3;i++)r(105+i*3,142,1,2,"#9f5150");
    box(115,139,10,10,ink);r(115,137,3,5,ink);r(122,137,3,5,ink);r(116,139,8,8,"#ffa06b");
    r(116,138,1,3,"#f2985f");r(123,138,1,3,"#f2985f");r(117,143,2,1,ink);r(121,143,2,1,ink);r(119,144,2,1,"#fff4ca");
    r(106,147,12,2,"#ffd2a0");r(106,147,6,2,"#e38156");
    return c;
  }
  function bulletin(g,index) {
    const {r,box,oval}=paint(g);
    const [x,y]=seat(index);
    g.save();g.translate(x,y);
    oval(0,32,34,5,"#211b34ba");
    for(const a of [-23,19]){
      r(a,10,5,22,ink);r(a+1,16,3,14,"#955667");r(a+1,17,1,13,"#d8856e");
      box(a-3,28,11,5,ink);r(a-2,29,9,2,"#bc6964");
    }
    box(-30,-6,60,30,ink);box(-29,-5,58,27,"#9c535b");
    r(-28,-5,56,2,"#ffc683");r(-29,-3,2,24,"#d88264");
    r(-26,-2,52,22,"#683a51");r(-25,-1,50,20,"#af6660");
    for(let i=-24;i<25;i+=5)r(i,1+(i+25)%15,1,2,"#93555c");
    for(const [a,b,w,h,col] of [[-22,2,13,11,"#ffe4a0"],[-6,4,11,10,"#8adfba"],[6,1,12,9,"#e8d4ff"],[12,9,10,8,"#ffd788"],[-16,11,10,6,"#ff9cbf"]]){
      r(a+1,b+1,w,h,"#844755");r(a,b,w,h,col);
      r(a+2,b+3,w-5,1,"#80557099");r(a+2,b+5,w-6,1,"#80557099");
      r(a+Math.floor(w/2)-1,b-1,3,2,"#802c4d");r(a+Math.floor(w/2)-1,b-1,2,1,"#ff616e");
    }
    r(-30,20,60,1,"#f5a974");g.restore();
  }
  function station(g,person,index,t,selected) {
    const {r,box,oval,line}=paint(g);
    const [x,y]=seat(index),id=person?person.id:index;
    const [hue,dim,lit]=colors[palette(id)];
    const asleep=person&&["closed","queued","reserved"].includes(person.state)&&!person.bound&&id!==0;
    const working=person&&person.active;
    const facing=x===60?1:-1;
    g.save();g.translate(x,y);g.scale(facing,1);
    oval(0,33,40,5,"#201a32aa");oval(0,30,33,5,"#272038");
    box(-11,1,23,24,ink);box(-10,2,21,19,"#584265");r(-9,4,2,13,"#855378");
    if(person){
      const bob=(working&&Math.floor((t+id*7)/8)%2)?1:0;
      g.save();g.translate(0,bob);
      box(-8,9,17,13,ink);box(-7,11,15,8,dim);r(-6,12,13,5,hue);r(-2,13,6,5,"#493c66");r(-1,14,3,2,lit);
      face(g,id,(t+id*9)%47<2,asleep||person.state==="closed");g.restore();
      for(const hand of [-7,5]){
        const h=(working&&(t+id+hand/2|0)%3===0)?-1:0;
        box(hand,15+h,6,5,ink);r(hand+1,16+h,4,2,hue);r(hand+1,16+h,3,1,lit);
      }
      if(selected){
        const a=-16+(t>>2)%2;
        r(-4,a,9,2,"#fff5be");r(-2,a+2,5,2,"#fff5be");r(0,a+4,1,1,"#fff5be");
      }
    }
    for(const a of [-30,25]){r(a,22,6,10,ink);r(a+1,24,2,7,"#684560");}
    r(-35,18,70,7,ink);r(-34,18,68,3,"#b56872");r(-34,18,68,1,"#fcab83");r(-33,21,66,2,"#794560");
    r(-13,17,27,3,ink);r(-11,18,22,1,"#9381a5");
    for(let j=0;j<5;j++)r(-9+j*4,18,2,1,person?lit:"#9994af");
    function display(q,flip) {
      g.save();g.translate(q,0);g.scale(flip,1);
      r(-1,13,4,6,ink);r(-5,17,12,2,ink);box(-9,3,21,12,ink);box(-8,4,19,9,"#554667");
      r(-7,5,17,7,person?"#22203d":"#312942");r(-8,4,19,1,"#8c6b8c");
      if(person){
        r(-6,6,1,5,dim);
        for(let j=0;j<3;j++) {
          const width=(id*3+j*5+(working?t>>2:0))%8+3;
          r(-3+j%2*2,6+j*2,width,1,working?[lit,hue,dim][j]:"#76687d");
        }
        r(9,13,1,1,working?"#92ffd8":"#9a83a4");
      }
      g.restore();
    }
    display(22,1);
    if(index===0)display(-22,-1);
    else {
      r(-27,12,8,7,ink);r(-26,13,6,5,person?hue:"#bb9ba5");r(-25,13,4,1,"#614056");
      r(-28,13,2,4,ink);r(-28,14,2,2,"#ffbd97");
      if(person&&working) {
        for(let k=0;k<4;k++)r(-23+Math.round(Math.sin(t/3+k)),10-k-(t>>2)%3,1,1,"#ffe6cdba");
      }
    }
    g.restore();
  }
  function drawRoom(canvas) {
    const g=ctx(canvas);
    let backdrop=null, night=null;
    return (people,selected,time,dark)=>{
      const rows=Math.max(2,Math.ceil(people.length/3)), height=H+(rows-2)*51;
      if(canvas.height!==height)canvas.height=height;
      g.imageSmoothingEnabled=false;
      if(night!==dark){night=dark;backdrop=scenery(dark);}
      g.drawImage(backdrop,0,0, W,109, 0,0,W,109);
      for(let j=0;j<rows-2;j++) {
        const y=109+j*51;
        g.drawImage(backdrop,0,96,W,42,0,y,W,42);
        g.drawImage(backdrop,0,113,W,9,0,y+42,W,9);
      }
      g.drawImage(backdrop,0,109,W,51,0,height-51,W,51);
      for(let k=0;k<rows*3;k++){
        if(k===people.length)bulletin(g,k);
        else station(g,people[k],k,time,people[k]?.name===selected);
      }
      for(let k=0;k<6;k++){
        const x=[73,135,157,203,262,288][k],y=[17,28,10,18,7,31][k];
        if((time+5*k)%29<8){
          g.fillStyle="#fff5bb";g.fillRect(x-1,y,3,1);g.fillRect(x,y-1,1,3);
        }
      }
    };
  }
  return {color,avatar,drawRoom,seat,W,H};
})();
