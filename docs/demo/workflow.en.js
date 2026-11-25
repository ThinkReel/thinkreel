/*!
 * SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
 * Copyright (c) 2026 ThinkReel
 */

// 原创确定性动态图形；播放器与导出影片共用同一时间轴。
// Original deterministic motion graphics. The player and exported film share a timeline.
(() => {
  "use strict";
  const canvas = document.getElementById("film"), ctx = canvas.getContext("2d");
  const scenes = [
    {id:"intro", name:"Introduction", title:"From thought to film.", subtitle:"A story you direct. A workflow you can inspect.",
      voice:"A clockmaker keeps a light burning for his daughter at sea. Follow this fictional story through ThinkReel, from an idea to a reviewable production workflow.",
      rows:[["THE LAST LIGHT","A father, a storm, a way home."],["CREATIVE CONTROL","You choose the story and approve the plan."],["WORKFLOW DEMO","Original animation. No paid model run."]]},
    {id:"brief", name:"Idea", title:"Start with the story you want to tell.", subtitle:"Story, style, timing and budget become a structured brief.",
      voice:"Describe your story, visual style, episode length and budget. Choose English or Chinese for creative content, separately from the interface and subtitle language.",
      rows:[["STORY","Repair the lamp. Bring his daughter home."],["FORMAT","2 episodes / 10 seconds / 5-second shots"],["STYLE & BUDGET","Warm gold, rainy blue / CNY 50"],["LANGUAGES","English story / English subtitles"]]},
    {id:"scripts", name:"Scripts", title:"One story. Three possible directions.", subtitle:"Generate candidates, review independently, then choose.",
      voice:"Compare three script directions. Independent reviews examine appeal, watchability and craft. Request changes, inspect the new version, then choose the story you want to produce.",
      rows:[["A / THE WAIT","A quiet portrait of a father's hope."],["B / THE REPAIR","A broken clock becomes a guiding light."],["C / THE RETURN","A pocket watch brings the story full circle."],["YOUR CHECKPOINT","Choose a script before production continues."]]},
    {id:"assets", name:"References", title:"Define the people and their world.", subtitle:"Approve references before expanding angles and framing.",
      voice:"Review character, setting and theme references. Approve the clockmaker, workshop and lamp. Variants extend camera angles while preserving the same visual anchors.",
      rows:[["CHARACTER","Clockmaker / gray coat / worn hands"],["SETTING","Wooden workbench / rain at the window"],["THEME","Golden lamp / blue night / turning gears"],["VARIANTS","Front close-up / side view / wide frame"]]},
    {id:"storyboard", name:"Storyboard", title:"Turn the script into shootable moments.", subtitle:"Actions, camera, narration and references for every shot.",
      voice:"Review the storyboard before video generation. Each shot carries an action, camera movement, narration and visual references. Check the whole episode, then approve it.",
      rows:[["EPISODE 1 / SHOT 1","The lamp flickers as the storm arrives."],["EPISODE 1 / SHOT 2","The clockmaker opens his treasured clock."],["EPISODE 2 / SHOT 1","Gears turn. The lamp glows again."],["EPISODE 2 / SHOT 2","His daughter returns with a pocket watch."]]},
    {id:"prompts", name:"Prompts", title:"Compile the approved visual plan.", subtitle:"Keep confirmed actions and references in the execution prompt.",
      voice:"Compile confirmed shots into video prompts. Bind approved references, preserve start and end states, and check that the selected model can execute the planned scene.",
      rows:[["START STATE","A dark lamp. An open clock on the bench."],["ACTION","Lift the gear, fit it, turn the handle."],["END STATE","A warm light reaches the rain outside."],["CAMERA","Slow push-in / consistent character reference"]]},
    {id:"voice", name:"Audio", title:"Measure the voice. Plan the picture.", subtitle:"Narration and subtitles share the same timing source.",
      voice:"Generate narration and measure its duration before composing the film. Plan picture beats around the audio window. Keep narration and subtitles on the same timeline.",
      rows:[["NARRATION","He gave the clock one final purpose."],["MEASURE","Check actual audio against the shot window."],["PICTURE BEATS","Hands / gears / a light in the rain"],["SUBTITLES","Chinese, English, bilingual or none"]]},
    {id:"quality", name:"Review", title:"Inspect problems before spending on video.", subtitle:"Locate the shot, revise the plan, review the result.",
      voice:"Preflight checks identify timing, reference and continuity problems. Targeted repairs revise affected shots and review the result. Unresolved issues stay visible for your decision.",
      rows:[["ISSUE","A gear changes hands between adjacent shots."],["REPAIR","Keep the prop and hand position consistent."],["REVIEW","Check every requested correction."],["PRESERVE","Original dialogue, timing and completed clips"]]},
    {id:"generate", name:"Generation", title:"Every shot has its own production job.", subtitle:"Track submissions, reserved costs and saved results.",
      voice:"Submit video jobs per shot. ThinkReel records remote task identifiers, reserved costs and progress. Completed clips become available while other shots are still processing.",
      rows:[["SHOT 01","Saved / available to preview"],["SHOT 02","Generating / remote task recorded"],["SHOT 03","Queued / waiting for capacity"],["BUDGET","Estimated costs reserved before requests"]]},
    {id:"recovery", name:"Recovery", title:"An interruption does not erase the plan.", subtitle:"Query original jobs and reuse completed assets.",
      voice:"After an interruption, query the original task before retrying. Reuse saved clips. Unknown submissions require verification, and another paid generation requires explicit authorization.",
      rows:[["FIRST","Query the existing provider task."],["IF COMPLETE","Archive the result and reuse the clip."],["IF UNKNOWN","Verify the submission before proceeding."],["PAID RETRY","Explicit confirmation before another request"]]},
    {id:"edit", name:"Composition", title:"Picture, voice and subtitles come together.", subtitle:"Local FFmpeg composition and independent episode delivery.",
      voice:"Compose clips, narration and subtitles with local FFmpeg. Choose subtitle language, normalize audio and preview each episode. Model output quality still depends on your selected providers.",
      rows:[["PICTURE","Approved clips in storyboard order"],["AUDIO","Narration / ambience / optional music"],["SUBTITLES","English captions on a shared timeline"],["EXPORT","Episode MP4 and SRT files"]]},
    {id:"delivery", name:"Delivery", title:"You direct the story. Keep the work.", subtitle:"Creative checkpoints, inspectable progress, recoverable delivery.",
      voice:"From stories to short films and episodic videos, you keep the creative choices. ThinkReel connects the production steps, preserves progress and prepares the work for delivery.",
      rows:[["CREATIVE CHOICES","Script / references / storyboard"],["PRODUCTION","Inspect progress and recover existing jobs."],["DELIVERY","Preview and download each episode."],["TRY IT","Run the English offline studio example."]]},
  ].map((scene, index) => ({ ...scene, index, start: index * 10, seconds: 10 }));
  const duration = 120, W = 1600, H = 900;
  const C = {bg:"#090e0c", panel:"#142016", line:"#35452e", ink:"#edf2e8", muted:"#94a08b", lime:"#c2f45d", gold:"#dfbb77"};
  const clamp = (n, a=0, b=1) => Math.max(a, Math.min(b,n));
  function box(x,y,w,h,color=C.panel,border=C.line) {
    ctx.beginPath(); ctx.roundRect(x,y,w,h,9); ctx.fillStyle=color; ctx.fill();
    if (border) { ctx.strokeStyle=border; ctx.lineWidth=1; ctx.stroke(); }
  }
  function text(value,x,y,size=22,color=C.ink,weight=400,maxWidth) {
    ctx.font=`${weight} ${size}px Georgia, serif`; ctx.fillStyle=color;
    ctx.textAlign="left"; ctx.fillText(value,x,y,maxWidth);
  }
  function wrapped(value,x,y,width,size=23,color=C.ink) {
    ctx.font=`400 ${size}px Georgia, serif`;
    let current="", line=0;
    for (const word of value.split(" ")) {
      const next=current ? current+" "+word : word;
      if (ctx.measureText(next).width>width && current) { text(current,x,y+line*34,size,color); current=word; line++; }
      else current=next;
    }
    if (current) text(current,x,y+line*34,size,color);
  }
  function lamp(x,y,scale,time,lit=true) {
    ctx.save(); ctx.translate(x,y); ctx.scale(scale,scale);
    if (lit) {
      const glow=ctx.createRadialGradient(0,0,10,0,0,180);
      glow.addColorStop(0,"#efbf5d88"); glow.addColorStop(1,"#efbf5d00");
      ctx.fillStyle=glow; ctx.fillRect(-180,-180,360,360);
    }
    box(-52,-72,104,142,lit?"#c09544":"#263238","#cbac68");
    box(-41,-57,82,110,lit?"#efd184":"#1c2629",null);
    ctx.strokeStyle="#9a7f51"; ctx.lineWidth=6;
    ctx.beginPath(); ctx.arc(0,-85,25,Math.PI,0); ctx.stroke();
    box(-65,70,130,12,"#ae8b54",null);
    ctx.fillStyle=lit?"#fff3bd":"#40534a";
    ctx.beginPath(); ctx.ellipse(0,22,10+Math.sin(time*3),27,0,0,Math.PI*2); ctx.fill();
    ctx.restore();
  }
  function workshop(x,y,w,h,time,shot=0) {
    box(x,y,w,h,"#16221f","#56704e");
    ctx.save(); ctx.beginPath(); ctx.rect(x,y,w,h); ctx.clip();
    box(x+w*.53,y+h*.06,w*.4,h*.64,"#243c48","#576f70");
    ctx.strokeStyle="#a3bbc455"; ctx.lineWidth=1;
    for(let i=0;i<24;i++) {
      const xx=x+w*.53+(i*23)% (w*.39), yy=y+h*.06+((i*31+time*55)%(h*.6));
      ctx.beginPath(); ctx.moveTo(xx,yy); ctx.lineTo(xx-5,yy+14); ctx.stroke();
    }
    box(x+w*.08,y+h*.72,w*.85,h*.06,"#665241",null);
    lamp(x+w*.76,y+h*.49,w/500,time,shot!==1);
    // 原创几何钟表匠剪影，未使用生成的人物样本。
    // An original geometric clockmaker silhouette, rather than a generated character sample.
    ctx.fillStyle="#c6b79b"; ctx.beginPath(); ctx.arc(x+w*.28,y+h*.31,w*.055,0,Math.PI*2); ctx.fill();
    box(x+w*.19,y+h*.38,w*.18,h*.34,"#53615a",null);
    ctx.strokeStyle="#c6b79b"; ctx.lineWidth=w*.025;
    ctx.beginPath(); ctx.moveTo(x+w*.30,y+h*.48); ctx.lineTo(x+w*.47,y+h*.65); ctx.stroke();
    ctx.save(); ctx.translate(x+w*.5,y+h*.67); ctx.rotate(time*.4);
    ctx.strokeStyle=C.gold; ctx.lineWidth=2; ctx.beginPath(); ctx.arc(0,0,w*.045,0,Math.PI*2); ctx.stroke();
    for(let i=0;i<8;i++){ctx.rotate(Math.PI/4);ctx.fillStyle=C.gold;ctx.fillRect(w*.038,-3,w*.016,6);}
    ctx.restore(); ctx.restore();
  }
  function render(time) {
    time=clamp(time,0,duration-.001);
    const scene=scenes[Math.floor(time/10)], local=time-scene.start;
    ctx.setTransform(canvas.width/W,0,0,canvas.height/H,0,0);
    ctx.fillStyle=C.bg; ctx.fillRect(0,0,W,H);
    const gradient=ctx.createLinearGradient(0,0,W,H);
    gradient.addColorStop(0,"#172417"); gradient.addColorStop(1,"#090e0c");
    ctx.fillStyle=gradient;ctx.fillRect(0,0,W,H);
    text("✦ ThinkReel",64,57,28,C.lime,600);
    text("FROM THOUGHT TO FILM",320,54,14,C.muted);
    text("ILLUSTRATIVE WORKFLOW / ENGLISH",1120,54,14,C.muted);
    text(`${String(scene.index+1).padStart(2,"0")} / ${scene.name.toUpperCase()}`,64,122,17,C.lime);
    text(scene.title,64,190,46,C.ink,600,1470);
    text(scene.subtitle,64,235,23,C.muted,400,1460);
    box(64,278,706,444);
    scene.rows.forEach(([label,value],i) => {
      ctx.save();ctx.globalAlpha=clamp((local-.25-i*.3)/.7);
      const y=321+i*97; text(label,89,y,15,C.lime,600);
      wrapped(value,89,y+36,652,23);
      ctx.restore();
    });
    if(["storyboard","generate","assets"].includes(scene.id)) {
      for(let i=0;i<4;i++){
        const x=803+(i%2)*369,y=278+Math.floor(i/2)*222;
        workshop(x,y,347,159,local,i);
        text(scene.id==="assets"?["Clockmaker","Workshop","The lamp","Angle variant"][i]:`SHOT ${String(i+1).padStart(2,"0")} / 5s`,x+5,y+192,17,C.ink);
      }
    } else {
      workshop(803,278,731,348,local,scene.index<5?1:2);
      text("THE LAST LIGHT",826,674,22,C.gold,600);
      text("Original illustrative animation / fictional story",826,710,18,C.muted);
    }
    if(scene.id==="voice"||scene.id==="edit") {
      for(let i=0;i<80;i++){
        const height=15+25*Math.abs(Math.sin(i*.74));
        ctx.fillStyle=i/80<local/10?C.lime:"#57634b";
        ctx.fillRect(817+i*8.7,595-height/2,3,height);
      }
    }
    const sentences=scene.voice.match(/[^.!?]+[.!?]?/g)||[scene.voice];
    const caption=sentences[Math.min(sentences.length-1,Math.floor(local/10*sentences.length))].trim();
    box(64,750,1472,61,"#080d0b",null);
    text(caption,88,787,21,C.ink,400,1420);
    box(64,836,1472,3,"#34422a",null);
    box(64,836,Math.max(1,1472*time/duration),3,C.lime,null);
    scenes.forEach((s,i)=>text(s.name,64+i*123,872,13,i===scene.index?C.lime:C.muted,400,114));
    return {scene:scene.id,time};
  }
  window.ThinkReelFilm={duration,scenes,render};
  window.renderFrame=render;
  const recording=new URLSearchParams(location.search).has("render");
  const audio=new Audio("./soundtrack.en.m4a"); audio.preload=recording?"none":"auto";
  const play=document.getElementById("play"),start=document.getElementById("start"),
    seek=document.getElementById("seek"),clock=document.getElementById("clock"),label=document.getElementById("chapter-label");
  let time=0,playing=false,silent=false,last=0;
  const format=t=>`${String(Math.floor(t/60)).padStart(2,"0")}:${String(Math.floor(t%60)).padStart(2,"0")}`;
  const buttons=scenes.map(s=>{
    const b=document.createElement("button");b.textContent=`${String(s.index+1).padStart(2,"0")} ${s.name}`;
    b.setAttribute("aria-label",`Jump to ${s.name}`);b.onclick=()=>jump(s.start);
    document.getElementById("chapters").appendChild(b);return b;
  });
  function sync(){
    const scene=scenes[Math.min(11,Math.floor(time/10))];seek.value=time;
    clock.textContent=`${format(time)} / ${format(duration)}`;
    label.textContent=`${String(scene.index+1).padStart(2,"0")} / ${scene.name}`;
    buttons.forEach((b,i)=>b.classList.toggle("active",i===scene.index));
    play.textContent=playing?"Ⅱ":"▶";play.setAttribute("aria-label",playing?"Pause":"Play");
  }
  function jump(t){time=clamp(t,0,duration);audio.currentTime=time;start.classList.add("hidden");render(time);sync();}
  async function toggle(){
    if(time>=duration)jump(0);playing=!playing;start.classList.add("hidden");
    if(playing){audio.currentTime=time;audio.muted=silent;try{await audio.play();}catch{
      // 没有音频时仍可播放画面。
      // Visual playback is available without audio.
    }}
    else audio.pause();last=performance.now();sync();
  }
  play.onclick=toggle;start.onclick=toggle;
  document.getElementById("restart").onclick=()=>{jump(0);if(!playing)toggle();};
  seek.oninput=()=>jump(Number(seek.value));
  document.getElementById("sound").onclick=()=>{
    silent=!silent;audio.muted=silent;
    const button=document.getElementById("sound");button.textContent=silent?"Sound off":"Sound on";
    button.setAttribute("aria-label",silent?"Unmute":"Mute");
  };
  document.getElementById("fullscreen").onclick=()=>{
    if(document.fullscreenElement)document.exitFullscreen();
    else document.querySelector(".screen").requestFullscreen?.();
  };
  document.addEventListener("keydown",event=>{
    if(event.target instanceof HTMLInputElement)return;
    if(event.code==="Space"){event.preventDefault();toggle();}
    if(event.code==="ArrowRight"){event.preventDefault();jump(time+5);}
    if(event.code==="ArrowLeft"){event.preventDefault();jump(time-5);}
  });
  function tick(now){
    if(playing){
      time=audio.readyState>=2&&!audio.paused?Math.min(duration,audio.currentTime):Math.min(duration,time+Math.min(.1,(now-last)/1000));
      if(time>=duration){playing=false;audio.pause();}
      render(time);sync();
    }
    last=now;requestAnimationFrame(tick);
  }
  render(0);sync();
  if(recording)start.classList.add("hidden");else requestAnimationFrame(tick);
})();
