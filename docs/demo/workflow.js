/*!
 * SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
 * Copyright (c) 2026 ThinkReel
 */

/*
 * 确定性的动态图形：交互影片与 MP4 共用同一时间轴。
 * Deterministic motion graphics: one timeline powers the interactive film and MP4.
 */
(() => {
  "use strict";
  const canvas = document.getElementById("film"), ctx = canvas.getContext("2d");
  const C = {ink:"#090e0c",panel:"#111a14",line:"#2c3b2d",lime:"#c2f45d",white:"#edf2e8",muted:"#8c9a86",dim:"#566551",gold:"#dfc193",red:"#f09a80",blue:"#9ebed5"};
  const scenes = [
    {id:"intro",name:"开场",seconds:7,title:"从一个念头，到一部作品。",subtitle:"ThinkReel · 短剧与视频制作工作室",voice:"一个念头，如何变成一部作品？用黄仁勋重回英伟达的故事演绎，走一遍 ThinkReel 的完整制作流程。"},
    {id:"brief",name:"创意",seconds:9,title:"你说想法，系统理解制作要求。",subtitle:"故事方向、时长、比例、风格和预算，一起进入制作项目。",voice:"输入故事方向，选择时长、画幅、风格和预算。创作对话理解需求，制作项目承接每一个步骤。"},
    {id:"scripts",name:"剧本",seconds:11,title:"同一个故事，三种讲法。",subtitle:"生成候选 → 独立审稿 → 自动修订 → 由你选定方向",voice:"系统生成三个剧本方案，独立评估吸引力、观赏性和创作质量。你可以提出修改，再选择最想讲的版本。"},
    {id:"assets",name:"素材",seconds:10,title:"先确定人物和世界。",subtitle:"角色、场景、比喻与主题参考；确认后生成不同景别的变体。",voice:"从剧本挖掘角色、场景与主题参考。确认人物设定后生成角度变体，让后续镜头共享同一套视觉依据。"},
    {id:"storyboard",name:"分镜",seconds:12,title:"把故事，拆成能拍的镜头。",subtitle:"每个镜头都有动作、运镜、起止状态、声音计划和参考素材。",voice:"六个镜头，组成一分钟的案例故事。系统安排画面、运镜、旁白和起止状态，检查跨镜头衔接，再交给你确认。"},
    {id:"prompts",name:"执行稿",seconds:8,title:"从分镜，到可执行的画面指令。",subtitle:"统一人物设定，匹配视频模型能力；修复后的动作和衔接继续保留。",voice:"系统把确认分镜编译成执行提示词，绑定人物参考，检查模型能力，保持动作和衔接的一致。"},
    {id:"voice",name:"声音",seconds:10,title:"声音先实测，画面再对齐。",subtitle:"旁白与字幕同源；原生对白与后期配音按项目方案处理。",voice:"先生成并实测配音，再安排画面节拍。旁白和字幕使用同一时间轴，避免成片后才发现声音超出镜头。"},
    {id:"quality",name:"自动质检",seconds:14,title:"发现问题，进入自动修复闭环。",subtitle:"定位镜头 → 按方向修改 → 独立复查 → 通过后继续制作",voice:"如果人物从门口跳到主位，系统定位对应镜头，自动修复动作链。复查通过后继续制作，已有配音和完成片段保留。格式异常也有恢复处理。"},
    {id:"generate",name:"视频生成",seconds:10,title:"每个镜头，都有自己的制作任务。",subtitle:"分镜逐镜提交与查询；预算预留、并发控制和进度持久化。",voice:"各个镜头进入视频生成任务。系统记录预算、提交状态和进度，通过的镜头继续制作，完成片段及时保存。"},
    {id:"recovery",name:"任务恢复",seconds:9,title:"中断以后，从断点继续。",subtitle:"先查询原任务，保留已完成结果；重新付费生成需要明确确认。",voice:"遇到中断，先查询原任务，再恢复已有结果。不会把未知提交当成失败盲目重发，已完成的镜头可以直接复用。"},
    {id:"edit",name:"合成",seconds:10,title:"画面、声音、字幕，成为一部作品。",subtitle:"逐镜合成 · 中文 / 英文 / 双语字幕 · 音画同步 · 本地预览",voice:"把镜头、配音和字幕按时间轴合成，支持中文、英文和双语字幕。每一集都能独立预览和交付。"},
    {id:"delivery",name:"交付",seconds:10,title:"你决定故事，系统推进制作。",subtitle:"从创作选择，到自动执行与可恢复交付。",voice:"短剧，解说视频，微电影，或系列作品。由你决定关键创作方向，ThinkReel 负责把制作步骤接起来，推进到成片。"}
  ];
  let cursor=0;
  scenes.forEach((s,i)=>{s.start=cursor;s.index=i;cursor+=s.seconds;});
  const DURATION=cursor, W=1600,H=900;
  const clamp=(n,a=0,b=1)=>Math.max(a,Math.min(b,n));
  const ease=n=>1-Math.pow(1-clamp(n),3);
  const smooth=n=>{n=clamp(n);return n*n*(3-2*n);};
  const stage=(t,start,len=.7)=>ease((t-start)/len);
  const lerp=(a,b,t)=>a+(b-a)*t;
  const sans="\"PingFang SC\", \"Microsoft YaHei\", sans-serif";
  function font(size=24,weight=400,family=sans){ctx.font=`${weight} ${size}px ${family}`;}
  function text(str,x,y,size=24,color=C.white,weight=400,align="left"){
    ctx.fillStyle=color;font(size,weight);ctx.textAlign=align;ctx.textBaseline="alphabetic";ctx.fillText(str,x,y);
  }
  function lines(str,x,y,width,size=23,color=C.muted,lineHeight=36){
    let line="",yy=y;for(const c of str){font(size);if(ctx.measureText(line+c).width>width){text(line,x,yy,size,color);line=c;yy+=lineHeight;}else line+=c;}
    if(line)text(line,x,yy,size,color);return yy;
  }
  function rect(x,y,w,h,fill,r=0,stroke){
    ctx.beginPath();ctx.roundRect(x,y,w,h,r);if(fill){ctx.fillStyle=fill;ctx.fill();}
    if(stroke){ctx.strokeStyle=stroke;ctx.lineWidth=1;ctx.stroke();}
  }
  function line(x1,y1,x2,y2,color=C.line,width=1){
    ctx.beginPath();ctx.moveTo(x1,y1);ctx.lineTo(x2,y2);ctx.strokeStyle=color;ctx.lineWidth=width;ctx.stroke();
  }
  function dot(x,y,r,color){ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.fillStyle=color;ctx.fill();}
  function pill(str,x,y,color=C.lime,size=15,fill="#1b2b18"){
    font(size,500);const w=ctx.measureText(str).width+26;rect(x,y-21,w,30,fill,15);
    text(str,x+13,y,size,color,500);return w;
  }
  function arrow(x,y,len=40,color=C.lime){
    line(x,y,x+len,y,color,2);line(x+len-7,y-5,x+len,y,color,2);line(x+len-7,y+5,x+len,y,color,2);
  }
  function reveal(a,fn,dy=26){if(a<=0)return;ctx.save();ctx.globalAlpha=clamp(a);ctx.translate(0,(1-a)*dy);fn();ctx.restore();}
  function check(x,y,color=C.lime,size=12){line(x-size*.7,y,x-size*.2,y+size*.5,color,2.5);line(x-size*.2,y+size*.5,x+size*.8,y-size*.65,color,2.5);}
  function badge(x,y,number,label,active){dot(x,y,17,active?"#2f4522":"#18241a");text(number,x,y+5,14,active?C.lime:C.dim,600,"center");text(label,x+30,y+5,17,active?C.white:C.dim);}
  function glow(x,y,r=200,alpha=.16){
    const g=ctx.createRadialGradient(x,y,0,x,y,r);g.addColorStop(0,`rgba(169,222,82,${alpha})`);g.addColorStop(1,"rgba(169,222,82,0)");
    ctx.fillStyle=g;ctx.fillRect(x-r,y-r,2*r,2*r);
  }
  function background(time,scene){
    ctx.fillStyle=C.ink;ctx.fillRect(0,0,W,H);
    const g=ctx.createLinearGradient(0,0,W,H);g.addColorStop(0,"#111c14");g.addColorStop(.65,"#0a100d");g.addColorStop(1,"#142011");ctx.fillStyle=g;ctx.fillRect(0,0,W,H);
    ctx.save();ctx.globalAlpha=.25;
    for(let x=0;x<W;x+=64)line(x,0,x,H,"#2b3b28",.5);
    for(let y=0;y<H;y+=64)line(0,y,W,y,"#2b3b28",.5);ctx.restore();
    glow(1260,250,470,.08);
    for(let i=0;i<28;i++){const x=(i*197.7+time*(3+i%4))%W;const y=(i*113.3+Math.sin(time*.2+i)*20)%H;dot(x,y,i%3===0?1.5:1,"#405331");}
    text("✦",64,56,28,C.lime);text("ThinkReel",99,55,27,C.white,600);
    text("FROM THOUGHT TO FILM",292,53,11,C.muted,500);
    text("制作流程动画演绎",1535,52,13,C.muted,400,"right");
    line(64,78,1536,78,"#35422e");
    if(scene.id!=="intro"&&scene.id!=="delivery"){
      text(`${String(scene.index).padStart(2,"0")} / ${scene.name}`,64,128,14,C.lime,500);
      text(scene.title,64,190,44,C.white,600);
      text(scene.subtitle,66,230,19,C.muted);
    }
  }
  function footer(time,scene){
    const names=["创意","剧本","素材","分镜","声音","质检","视频","恢复","合成","交付"];
    const map=[-1,0,1,2,3,3,4,5,6,7,8,9],active=map[scene.index];
    line(64,829,1536,829,C.line);
    const progress=clamp(time/DURATION);
    rect(64,828,1472*progress,2,C.lime);
    names.forEach((n,i)=>{const x=68+i*115;dot(x,857,3,i<=active?C.lime:C.dim);text(n,x+13,862,13,i===active?C.lime:C.dim,500);});
    text(`${String(scene.index+1).padStart(2,"0")} / 12`,1535,862,13,C.muted,500,"right");
    // 字幕属于影片内容，因此导出视频在静音播放时仍可阅读。
    // Subtitles are part of the film, so the exported video remains readable muted.
    const elapsed=time-scene.start,words=scene.voice.match(/[^。！？]+[。！？]?/g)||[scene.voice];
    const slot=Math.min(words.length-1,Math.floor(elapsed/scene.seconds*words.length));
    const subtitle=words[slot]||"";
    font(20);const sw=Math.min(1450,ctx.measureText(subtitle).width+48);
    rect((W-sw)/2,772,sw,39,"#080d0be8",3);
    text(subtitle,W/2,798,20,C.white,400,"center");
  }
  function jacketPerson(x,y,scale=1,accent=C.lime){
    ctx.save();ctx.translate(x,y);ctx.scale(scale,scale);
    // 原创几何插画：黑色皮夹克、眼镜、灰白相间的头发。
    // Original geometric illustration: black leather jacket, glasses, salt-and-pepper hair.
    glow(0,15,125,.11);
    ctx.fillStyle="#17221c";ctx.beginPath();ctx.moveTo(-87,128);ctx.lineTo(-66,55);ctx.quadraticCurveTo(-34,33,-16,39);ctx.lineTo(17,39);ctx.quadraticCurveTo(50,36,70,56);ctx.lineTo(88,128);ctx.closePath();ctx.fill();
    ctx.strokeStyle="#63715c";ctx.lineWidth=2;ctx.stroke();
    ctx.fillStyle="#c6ac8c";ctx.beginPath();ctx.ellipse(0,0,37,46,0,0,Math.PI*2);ctx.fill();
    ctx.fillStyle="#bbc2b1";ctx.beginPath();ctx.moveTo(-37,-8);ctx.quadraticCurveTo(-46,-40,-21,-49);ctx.lineTo(-17,-27);ctx.lineTo(-28,-8);ctx.closePath();ctx.fill();
    ctx.beginPath();ctx.moveTo(36,-8);ctx.quadraticCurveTo(45,-43,22,-48);ctx.lineTo(18,-27);ctx.lineTo(28,-8);ctx.closePath();ctx.fill();
    rect(-33,-12,27,18,"#21281f",4,"#ccd0ba");rect(5,-12,27,18,"#21281f",4,"#ccd0ba");line(-6,-5,5,-5,"#d1d3ba",2);line(-34,-6,-39,-10,"#ccd0ba",2);line(32,-6,38,-10,"#ccd0ba",2);
    line(-11,24,11,24,"#7b6150",2);
    ctx.fillStyle="#26362b";ctx.beginPath();ctx.moveTo(-19,43);ctx.lineTo(0,80);ctx.lineTo(20,42);ctx.closePath();ctx.fill();
    line(0,77,0,126,"#99a58f",1.5);line(-50,54,-26,88,"#5a6851",2);line(51,54,26,88,"#5a6851",2);
    line(-56,94,-27,94,accent,2);ctx.restore();
  }
  function room(x,y,w,h,mode=0,t=0){
    ctx.save();rect(x,y,w,h,"#101913",6,"#33482f");ctx.beginPath();ctx.roundRect(x,y,w,h,6);ctx.clip();
    const vanx=x+w*.55,vany=y+h*.42;
    for(let i=0;i<6;i++)line(x+i*w/5,y,vanx,vany,"#31462f");
    line(x,y+h*.2,x+w,y+h*.2,"#435841",2);
    for(let i=0;i<4;i++){const lx=x+w*.12+i*w*.23;line(lx,y+h*.09,lx+w*.10,y+h*.09,i<t%5?C.lime:"#4b6145",2);}
    rect(x+w*.7,y+h*.15,w*.21,h*.5,"#233421",2,"#5b7345");
    rect(x+w*.722,y+h*.17,w*.166,h*.45,"#101d13");
    ctx.fillStyle="#26372a";ctx.beginPath();ctx.moveTo(x+w*.20,y+h*.75);ctx.lineTo(vanx-w*.14,vany+h*.11);ctx.lineTo(vanx+w*.11,vany+h*.11);ctx.lineTo(x+w*.91,y+h*.75);ctx.closePath();ctx.fill();ctx.strokeStyle="#5b7050";ctx.stroke();
    rect(vanx-w*.08,vany-h*.06,w*.12,h*.29,"#1c2920",8,"#647359");
    if(mode===0){font(w*.045,500);text("CEO",vanx-w*.02,vany+h*.07,w*.045,C.gold,500,"center");}
    if(mode===1){rect(x+w*.06,y+h*.46,w*.20,h*.30,"#223125",4,"#60744d");text("表态",x+w*.16,y+h*.6,w*.05,C.lime,500,"center");}
    if(mode===2){
      for(let i=0;i<5;i++){const px=x+w*.15+i*w*.145;rect(px,y+h*.54,w*.10,h*.10,i<Math.floor(t*2)%6?"#bedc75":"#506047",2);text("同意",px+w*.05,y+h*.61,w*.033,"#141e12",500,"center");}
    }
    if(mode>=3){
      const f=clamp(t/2),hx=lerp(x+w*.81,vanx,t<2?f:1),hy=y+h*.49;
      jacketPerson(hx,hy,w*.0023);
    }
    ctx.fillStyle="rgba(7,12,8,.3)";ctx.fillRect(x,y+h*.8,w,h*.2);
    ctx.restore();
  }
  function court(x,y,w,h,t=0){
    rect(x,y,w,h,"#1b2113",6,"#59613c");line(x+w*.07,y+h*.72,x+w*.94,y+h*.72,"#a09e68",2);
    ctx.beginPath();ctx.ellipse(x+w*.5,y+h*.72,w*.18,h*.12,0,Math.PI,0);ctx.strokeStyle="#a09e68";ctx.stroke();
    line(x+w*.66,y+h*.16,x+w*.66,y+h*.40,C.gold,3);rect(x+w*.56,y+h*.12,w*.2,h*.12,"#313c24",2,"#a3b16e");
    const ballx=x+w*.43+Math.sin(clamp(t/3)*Math.PI)*w*.16,bally=y+h*.61-Math.sin(clamp(t/3)*Math.PI)*h*.35;
    dot(ballx,bally,w*.045,C.gold);line(ballx-w*.04,bally,ballx+w*.04,bally,"#695d3b",1.5);
    pill("篮球比喻",x+15,y+30,C.gold,11,"#342e1c");
  }
  function miniShot(x,y,w,h,i,t=0){
    if(i===2||i===5)court(x,y,w,h,t);else room(x,y,w,h,i===3?2:i===4?3:i===1?1:0,t);
  }
  function panel(x,y,w,h,title,eyebrow){
    rect(x,y,w,h,C.panel,10,C.line);if(eyebrow)text(eyebrow,x+24,y+29,11,C.dim,500);
    if(title)text(title,x+24,y+62,25,C.white,500);
  }
  function outlineIcon(x,y,type,size=32,color=C.lime){
    ctx.save();ctx.translate(x,y);ctx.strokeStyle=color;ctx.lineWidth=2;
    if(type==="film"){rect(-size/2,-size*.4,size,size*.8,null,3,color);for(let i=0;i<4;i++){rect(-size/2+3,-size*.31+i*size*.19,4,4,color);rect(size/2-7,-size*.31+i*size*.19,4,4,color);}}
    else if(type==="doc"){rect(-size*.33,-size*.44,size*.66,size*.88,null,2,color);for(let i=0;i<3;i++)line(-size*.18,-size*.18+i*size*.18,size*.18,-size*.18+i*size*.18,color);}
    else if(type==="wave"){for(let i=0;i<7;i++)line(-size*.45+i*size*.15,-(i%2?size*.35:size*.15),-size*.45+i*size*.15,(i%2?size*.35:size*.15),color);}
    else{ctx.beginPath();ctx.arc(0,0,size*.45,0,Math.PI*2);ctx.stroke();check(0,0,color,size*.3);}ctx.restore();
  }
  function intro(t){
    reveal(stage(t,.1,1),()=>{
      pill("PRODUCT FILM / 01",68,146,C.lime,13);text("从一个念头，",64,261,66,C.white,600);text("到一部作品。",64,348,66,C.lime,600);
      text("ThinkReel",68,411,27,C.white,500);text("短剧与视频制作工作室",68,457,22,C.muted);
      text("黄仁勋重回英伟达",68,548,30,C.white,500);pill("演示案例 · 故事演绎",68,591,C.gold,14,"#30291b");
    });
    reveal(stage(t,.3,1.3),()=>{
      const px=1050,py=414;glow(px,py,360,.2);
      for(let i=0;i<3;i++){ctx.save();ctx.translate(px+25*i,py+10*i);ctx.rotate(-.13+i*.055);rect(-200,-247,395,444,"#142014",9,"#536843");ctx.restore();}
      room(870,219,424,362,3,t*.4);jacketPerson(1086,413,1.35);
      rect(889,559,388,44,"#c2f45d",3);text("从故事方向 · 到制作交付",1083,588,19,"#101a0c",500,"center");
      outlineIcon(1424,296,"film",52);outlineIcon(795,459,"doc",43);outlineIcon(1359,627,"wave",46);
      const p=clamp(t/6);ctx.setLineDash([5,7]);line(811,455,860,435,"#526d41");line(1297,374,1410,318,"#526d41");line(1180,608,1330,626,"#526d41");ctx.setLineDash([]);
      const ly=660;line(790,ly,1430,ly,"#445b36",2);dot(790+640*p,ly,6,C.lime);
      text("IDEA",790,697,12,C.dim,500);text("FILM",1430,697,12,C.lime,500,"right");
    });
  }
  function brief(t){
    reveal(stage(t,.1),()=>{
      panel(65,275,677,430,"创作对话","01 / YOUR IDEA");
      const request="帮我做一个「黄仁勋重回英伟达」的热血视频。用篮球解说做比喻，突出反转和回归。";
      rect(94,363,617,154,"#22331c",8,"#536d35");const shown=request.slice(0,Math.floor(t*26));
      lines(shown,117,400,566,25,C.white,39);
      const options=[["时长","60 秒"],["画幅","9:16"],["风格","热血解说"],["预算","示例 ¥100"]];
      options.forEach(([k,v],i)=>reveal(stage(t,2+i*.35),()=>{const x=96+i*152;text(k,x,562,14,C.dim);text(v,x,598,20,C.lime,500);}));
      pill("✦ 创建制作项目",96,667,C.ink,19,C.lime);
    });
    reveal(stage(t,1),()=>{
      arrow(768,484,48);
      panel(844,275,690,430,"制作项目","02 / STRUCTURED BRIEF");
      const entries=[["案例","黄仁勋重回英伟达"],["核心方向","董事会事实层 × 篮球比喻层"],["故事节奏","离开 → 反转 → 回归 → 余韵"],["声音方案","后期旁白 + 环境声 + 字幕"]];
      entries.forEach(([k,v],i)=>reveal(stage(t,1.8+i*.5),()=>{const yy=386+i*64;text(k,870,yy,17,C.dim);text(v,996,yy,22,C.white,500);line(870,yy+23,1507,yy+23,C.line);}));
      pill("需求已整理 · 等待创作",870,672);
    });
  }
  function scripts(t){
    const names=["董事会回归","篮球逆转","纪录观察"],descs=["人物关系与关键选择","解说节奏与视觉反转","多方视角与事实边界"],titles=["“主位，为什么空着？”","“最后一攻，他回来了。”","“回归之后，故事仍在继续。”"];
    names.forEach((name,i)=>reveal(stage(t,.2+i*.3),()=>{
      const x=65+i*497,selected=i===1&&t>4.6;
      rect(x,283,478,337,selected?"#21331a":C.panel,10,selected?C.lime:C.line);
      text(`方案 ${String.fromCharCode(65+i)}`,x+24,323,15,selected?C.lime:C.muted);
      text(name,x+24,377,33,C.white,500);lines(titles[i],x+24,429,413,23,C.gold,34);text(descs[i],x+24,512,18,C.muted);
      text(selected?"✓ 选定这个方向":"查看剧本 · 提出修改",x+24,581,18,selected?C.lime:C.dim,500);
      if(selected)rect(x+22,609,433,3,C.lime);
    }));
    reveal(stage(t,2),()=>{
      panel(65,644,1472,92,"","");
      const labels=["吸引力","观赏性","创作质量"];
      labels.forEach((label,i)=>{const x=90+i*360;outlineIcon(x+16,689,"check",25);text(label,x+46,682,19,C.white);text(t>3.8?"独立审稿与修订":"审稿中…",x+46,711,13,C.muted);});
      reveal(stage(t,6),()=>pill("你的选择 → 制作继续",1240,696,C.ink,16,C.lime));
    });
  }
  function assets(t){
    reveal(stage(t,.1),()=>{
      panel(65,284,355,444,"人物参考","CHARACTER / 固定设定");
      jacketPerson(241,484,1.12);text("黑皮衣 · 眼镜 · 灰白头发",91,633,18,C.white);pill("确认人物设定",92,687);
    });
    const cards=[["董事会","SCENE"],["篮球场","METAPHOR"],["冷暖对比","THEME"]];
    cards.forEach(([name,kind],i)=>reveal(stage(t,.6+i*.3),()=>{
      const x=450+i*366;panel(x,284,340,227,name,kind);
      if(i===1)court(x+24,370,292,117,t*.5);else room(x+24,370,292,117,i===2?3:0,t);
    }));
    reveal(stage(t,2),()=>{
      text("确认后生成变体",457,558,20,C.white,500);text("已有参考复用，景别与角度扩展",457,592,16,C.muted);
      const labels=["近景正面","中景侧面","远景全身"];
      labels.forEach((label,i)=>{const x=457+i*357;rect(x,616,335,106,"#172519",7,C.line);jacketPerson(x+58,664,.35);text(label,x+119,665,20,C.white);reveal(stage(t,3+i*.6),()=>{check(x+297,668);});});
    });
  }
  function storyboard(t){
    const names=["空主位","各方表态","反转一刻","全票表决","回到主位","余韵"],
      captions=["事件进入画面","人物 / 资料 / 信息","篮球比喻","道具动作可见","完整入场动作","调查仍在继续"];
    names.forEach((name,i)=>reveal(stage(t,.2+i*.25),()=>{
      const x=65+i*246;miniShot(x,289,230,174,i,t*.5);
      text(`0${i+1}`,x+8,499,15,C.lime,500);text(name,x+41,499,21,C.white,500);text(captions[i],x+8,532,15,C.muted);
      text(`${i*10}—${(i+1)*10}s`,x+8,572,14,C.dim,500);
    }));
    reveal(stage(t,2.1),()=>{
      panel(65,604,1472,139,"","");
      const active=Math.floor(clamp((t-2)/8)*5),x=91+active*239;
      rect(x,621,225,100,"#23351b",6,"#78934f");text("当前镜头",x+14,646,13,C.lime);
      text(names[active],x+14,678,23,C.white,500);text("10 秒",x+14,706,14,C.muted);
      if(active<5){arrow(x+228,672,25);}
      const xx=active<3?910:120;text("逐镜记录",xx,640,16,C.dim);
      text("起始状态 → 关键动作 → 结束状态",xx,679,24,C.white,500);
      text("声音时间窗 / 人物参考 / 运镜 / 相邻衔接",xx,714,16,C.muted);
    });
  }
  function prompts(t){
    reveal(stage(t,.1),()=>{
      room(66,284,570,355,3,t*.5);text("镜头 05 / 回到主位",92,680,21,C.white,500);
      text("确认过的起止状态与人物设定",92,718,16,C.muted);
      arrow(671,469,54);
    });
    reveal(stage(t,.6),()=>{
      panel(759,284,777,444,"画面执行稿","STORYBOARD → VIDEO PROMPT");
      const items=[["人物参考","绑定确认的角色与变体"],["起始","门外虚焦，人物准备入画"],["动作","走到主位 → 扶椅背 → 拉椅坐下"],["结束","人物坐定，调查文件可见"],["声音","不生成旁白，保留约定环境声"]];
      items.forEach(([k,v],i)=>reveal(stage(t,1+i*.45),()=>{const y=393+i*57;text(k,785,y,16,C.lime);text(v,901,y,21,C.white);line(785,y+20,1507,y+20,C.line);}));
      reveal(stage(t,4),()=>pill("模型能力与参考容量检查",787,697,C.ink,17,C.lime));
    });
  }
  function waveform(x,y,w,h,progress=1,color=C.lime,seed=0){
    for(let i=0;i<Math.floor(w/7);i++){const hh=h*(.1+.8*Math.abs(Math.sin(i*.63+seed)*Math.sin(i*.18+1)));rect(x+i*7,y-hh/2,3,hh,i*7/w<=progress?color:"#34422e",1);}
  }
  function voice(t){
    reveal(stage(t,.1),()=>{
      panel(65,284,1472,444,"镜头 03 / 旁白与画面同步","VOICE BEFORE VIDEO");
      text("“他想回。被拒绝。绝杀——吹掉。”",95,403,31,C.white,500);
      const x=310,y=481,w=1157;waveform(x,y,w,80,clamp(t/5),C.lime,2);
      text("实测配音",95,487,19,C.muted);text("现有音频的有声时间窗",95,552,17,C.muted);
      line(x,551,x+w,551,"#66824b",2);
      const beats=[["回归表态",0,.34],["拒绝",.34,.62],["吹掉",.62,1]];
      beats.forEach(([label,a,b],i)=>reveal(stage(t,1.5+i*.6),()=>{rect(x+w*a+2,576,w*(b-a)-4,57,"#2a3d1e",4,"#607847");text(label,x+w*(a+b)/2,612,19,C.white,500,"center");}));
      text("画面节拍",95,610,19,C.muted);text("字幕同源",95,690,19,C.muted);
      reveal(stage(t,4),()=>{text("保留原文与声音计划",310,690,21,C.lime,500);text("逐句时间为计划估算，完整音频时长实测",730,690,16,C.muted);});
      const playx=x+w*clamp((t-1)/7);line(playx,438,playx,642,"#ddebbe",2);dot(playx,433,4,C.white);
    });
  }
  function quality(t){
    const fixed=t>7,verified=t>10.5;
    reveal(stage(t,.1),()=>{
      panel(65,284,800,444,verified?"复查通过，制作继续":fixed?"分镜已自动修改":"镜头 05 → 06 / 发现衔接冲突","QUALITY → REPAIR → REVIEW");
      const state=fixed?"门外 → 入画 → 走到主位 → 坐下":"门外                  主位旁";
      room(92,389,363,233,0,t);
      jacketPerson(fixed?lerp(394,284,clamp((t-7)/2)):394,498,.5);
      room(476,389,363,233,0,t);jacketPerson(661,498,.5);
      if(!fixed){arrow(429,491,67,C.red);text("缺少移动过程",92,664,27,C.red,500);}
      else{check(103,658);text("完整动作链已补足",130,664,27,C.lime,500);}
      text(state,92,704,20,C.muted);
    });
    const stages=["定位镜头与问题","生成定向修复","应用有效修改","独立逐项复查","继续下一阶段"];
    stages.forEach((label,i)=>reveal(stage(t,.6+i*.2),()=>{
      const yy=321+i*80,done=t>[1.6,4,7,10.5,11.3][i];
      badge(941,yy,String(i+1),label,done);
      if(i<4)line(941,yy+20,941,yy+60,done?"#668e3f":C.line,2);
      if(done)check(1491,yy);
    }));
    reveal(stage(t,8.4),()=>{pill("原配音保留",944,738);pill("已完成片段保留",1122,738);});
    if(verified){const a=stage(t,10.5);reveal(a,()=>{rect(889,668,647,48,C.lime,5);text("✓ 自动复查通过 · 开始生成视频",1212,701,22,"#17220f",600,"center");});}
  }
  function generate(t){
    const statuses=["已保存","已保存","生成中","生成中","等待空位","待生成"];
    for(let i=0;i<6;i++)reveal(stage(t,.1+i*.2),()=>{
      const x=65+(i%3)*496,y=284+Math.floor(i/3)*222,ready=t>2+i*.85;
      rect(x,y,477,207,C.panel,7,ready?"#5a7937":C.line);
      miniShot(x+16,y+16,179,129,i,t*.4);
      text(`镜头 0${i+1}`,x+220,y+46,21,C.white,500);
      text(ready?"已完成并保存":statuses[i],x+220,y+85,17,ready?C.lime:C.muted);
      text(`任务 / SHOT 0${i+1}`,x+220,y+126,12,C.dim,500);
      const p=ready?1:clamp((t-i*.5)/7);rect(x+17,y+169,444,3,"#32412b");rect(x+17,y+169,444*p,3,C.lime);
      if(ready)check(x+438,y+51);
    });
    reveal(stage(t,2),()=>{pill("预算预留",83,747);pill("并发控制",276,747);pill("断点持久化",469,747);text("通过的镜头继续推进，已有结果及时保存。",776,747,17,C.muted);});
  }
  function recovery(t){
    reveal(stage(t,.1),()=>{
      text("一次提交，多次查询。",65,340,39,C.white,500);
      text("已记录 task_id，继续查询原任务",67,389,22,C.muted);
      const steps=["任务已提交","查询暂时中断","恢复查询","原结果归档"];
      steps.forEach((label,i)=>{const x=100+i*380,active=t>i*1.3+.5;
        outlineIcon(x+40,498,i===1?"wave":i===3?"check":"film",56,active?i===1?C.gold:C.lime:C.dim);
        text(label,x+40,575,24,active?C.white:C.dim,500,"center");
        if(i<3)arrow(x+106,497,214,active?"#759548":C.line);
      });
      reveal(stage(t,3.5),()=>{rect(65,637,1472,98,"#1b2a19",7,"#536c3e");
        text("保留完成片段",90,677,23,C.lime,500);text("未知提交不盲目重发",530,677,23,C.white,500);
        text("重新付费生成需明确确认",1078,677,22,C.gold,500);
        text("本地记录让恢复有依据，也让成本可追踪。",90,713,16,C.muted);
      });
    });
  }
  function edit(t){
    reveal(stage(t,.1),()=>{
      const x=66,y=285;panel(x,y,1094,444,"第 1 集 / 合成时间轴","EDIT & EXPORT");
      const xx=x+133,ww=932;
      text("画面",x+24,y+122,18,C.muted);for(let i=0;i<6;i++){miniShot(xx+i*155,y+77,148,105,i,t*.5);text(`0${i+1}`,xx+i*155+8,y+202,13,C.dim,500);}
      text("配音",x+24,y+258,18,C.muted);rect(xx,y+222,ww,66,"#1e2d19",3);waveform(xx+9,y+254,ww-17,45,1,C.lime,4);
      text("环境声",x+24,y+335,18,C.muted);rect(xx,y+311,ww,40,"#20291d",3);waveform(xx+9,y+332,ww-17,22,1,C.gold,3);
      text("字幕",x+24,y+392,18,C.muted);const captions=["主位空了","各方表态","反转","全票","回归","余韵"];
      captions.forEach((cap,i)=>{rect(xx+i*155,y+373,148,36,"#2d3b27",2);text(cap,xx+i*155+74,y+398,15,C.white,400,"center");});
      const playhead=xx+ww*clamp(t/9);line(playhead,y+69,playhead,y+416,C.white,2);dot(playhead,y+62,5,C.white);
    });
    reveal(stage(t,.5),()=>{
      rect(1195,283,341,447,"#1d291c",13,"#6e8056");room(1212,301,307,380,3,t*.5);
      rect(1229,604,271,47,"#09110df0",4);text("最后一攻，他回来了。",1364,635,21,C.white,500,"center");
      text("9:16 · 成片预览",1364,710,16,C.lime,500,"center");
      pill("中文 / 英文 / 双语",1250,749,C.muted,13);
    });
  }
  function delivery(t){
    reveal(stage(t,.2,1),()=>{
      pill("FROM THOUGHT TO FILM",66,143,C.lime,13);
      text("你决定故事，",64,251,63,C.white,600);text("系统推进制作。",64,337,63,C.lime,600);
      text("ThinkReel",67,414,31,C.white,600);
      lines("创作选择 · 自动质检 · 模型执行\n断点恢复 · 声音字幕 · 分集交付".replace("\n","  "),68,480,750,23,C.muted,41);
      const types=["短剧","解说视频","微电影","系列作品"];
      types.forEach((name,i)=>reveal(stage(t,1.5+i*.2),()=>pill(name,68+i*169,596,C.white,20,"#22351c")));
      text("一套工作室，把制作链路接起来。",68,690,24,C.white,500);
    });
    reveal(stage(t,.7,1.3),()=>{
      ctx.save();ctx.translate(1154,444);ctx.rotate(-.05);rect(-204,-249,408,491,"#142013",17,"#5f7b44");
      room(-185,-229,370,413,3,t*.5);jacketPerson(17,-4,1.2);rect(-172,128,343,47,"#c2f45d",4);
      text("黄仁勋重回英伟达",0,160,24,"#14200d",600,"center");text("演示案例 · 故事演绎",0,212,15,C.muted,500,"center");ctx.restore();
      reveal(stage(t,3),()=>{dot(1409,295,32,C.lime);check(1409,296,"#15210d",18);});
      text("PREVIEW · EXPORT · DELIVER",1155,741,13,C.dim,500,"center");
    });
  }
  const draw={intro,brief,scripts,assets,storyboard,prompts,voice,quality,generate,recovery,edit,delivery};
  function render(time){
    time=clamp(time,0,DURATION-.001);
    const scene=scenes.find(s=>time<s.start+s.seconds)||scenes.at(-1),local=time-scene.start;
    ctx.setTransform(canvas.width/W,0,0,canvas.height/H,0,0);
    ctx.globalAlpha=1;ctx.clearRect(0,0,W,H);background(time,scene);
    const fade=Math.min(stage(local,0,.55),smooth((scene.seconds-local)/.42));
    ctx.save();ctx.globalAlpha=fade;draw[scene.id](local);ctx.restore();
    footer(time,scene);return {scene:scene.id,time};
  }
  window.ThinkReelFilm={duration:DURATION,scenes,render};
  window.renderFrame=render;
  const recording=new URLSearchParams(location.search).has("render");
  let playing=false,time=0,last=0,silent=false;
  const audio=new Audio("./soundtrack.m4a");audio.preload=recording?"none":"auto";
  const playButton=document.getElementById("play"),start=document.getElementById("start"),
    seek=document.getElementById("seek"),clock=document.getElementById("clock"),label=document.getElementById("chapter-label");
  const buttons=scenes.map(s=>{const b=document.createElement("button");b.innerHTML=`<em>${String(s.index+1).padStart(2,"0")}</em>${s.name}`;
    b.setAttribute("aria-label",`跳转到${s.name}`);b.onclick=()=>jump(s.start+.5);document.getElementById("chapters").appendChild(b);return b;});
  function format(t){return `${String(Math.floor(t/60)).padStart(2,"0")}:${String(Math.floor(t%60)).padStart(2,"0")}`;}
  function sync(){const s=scenes.find(s=>time<s.start+s.seconds)||scenes.at(-1);seek.value=time;clock.textContent=`${format(time)} / ${format(DURATION)}`;
    label.textContent=`${String(s.index+1).padStart(2,"0")} / ${s.name}`;buttons.forEach((b,i)=>b.classList.toggle("active",i===s.index));}
  async function toggle(){
    if(time>=DURATION-.03)jump(0);playing=!playing;
    playButton.textContent=playing?"Ⅱ":"▶";playButton.setAttribute("aria-label",playing?"暂停":"播放");
    start.classList.add("hidden");
    if(playing){audio.currentTime=time;audio.muted=silent;try{await audio.play();}catch{
      // 没有本地音频时仍可静音播放。
      // Silent playback remains functional without local audio.
    }}
    else audio.pause();last=performance.now();
  }
  function jump(t){time=clamp(t,0,DURATION);audio.currentTime=time;start.classList.add("hidden");render(time);sync();}
  playButton.onclick=toggle;start.onclick=toggle;
  document.getElementById("restart").onclick=()=>{jump(0);if(!playing)toggle();};
  seek.oninput=()=>jump(Number(seek.value));
  document.getElementById("sound").onclick=()=>{silent=!silent;audio.muted=silent;const control=document.getElementById("sound");control.textContent=`声音 ${silent?"关":"开"}`;control.setAttribute("aria-label",silent?"开启声音":"关闭声音");};
  document.getElementById("fullscreen").onclick=()=>{const el=document.querySelector(".screen");if(document.fullscreenElement)document.exitFullscreen();else el.requestFullscreen?.();};
  document.addEventListener("keydown",event=>{if(event.target instanceof HTMLInputElement)return;
    if(event.code==="Space"){event.preventDefault();toggle();}
    if(event.code==="ArrowRight"){event.preventDefault();jump(time+5);}
    if(event.code==="ArrowLeft"){event.preventDefault();jump(time-5);}
  });
  function tick(now){if(playing){const dt=Math.min(.1,(now-last)/1000);
    time=audio.readyState>=2&&!audio.paused?Math.min(DURATION,audio.currentTime):Math.min(DURATION,time+dt);
    if(time>=DURATION-.01){playing=false;audio.pause();playButton.textContent="▶";playButton.setAttribute("aria-label","播放");}
    render(time);sync();
  }last=now;requestAnimationFrame(tick);}
  render(0);sync();if(recording)start.classList.add("hidden");else requestAnimationFrame(tick);
})();
