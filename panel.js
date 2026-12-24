// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
const $ = id => document.getElementById(id);
const token = location.hash.slice(1);
const names = ["Right X","Right Y","Left Y","Left X","S1 knob","S2 knob","LS slider","RS slider"];
const keys = ["SH · spring","SF · 2-way","SA ↓","SA ↑","SB ↓","SB ↑","SC ↓","SC ↑","SD ↓","SD ↑","SE ↓","SE ↑","SG ↓","SG ↑",
  "Left trim ←","Left trim →","Left trim ↓","Left trim ↑","Right trim ←","Right trim →","Right trim ↓","Right trim ↑","MENU","PAGE","EXIT","+","−","ENT"];
const options = [["dead","Center deadband",100],["margin","End margin",50],["jitter","Noise threshold",24]];
let phase = "monitor", zeroes = [], spans = [], start = 0, first = null;
let on = 0, off = 0, busy = false, initial = true;
const bit = (n,i) => Boolean(n & (1<<i));
const percent = n => (n>0?"+":"")+(100*n).toFixed(1)+"%";
const say = text => { $("notice").textContent = text; };
const steps = {
  monitor:["Check your controls","Leave the power switch off and your game disarmed. Move a control to see its output.","Calibrate"],
  resting:["1 / 3   Find the resting positions","Release the spring-loaded sticks. Set throttle fully down. Keep still for one second after clicking Capture. Change spring axes in the settings below if needed.","Capture centers"],
  travel:["2 / 3   Measure the stops","Move both sticks around the corners. Turn S1 and S2 all the way both ways, then sweep both side sliders. Pause at each end.","Preview ranges"],
  review:["3 / 3   Verify the output","Check for zero at rest and ±100% at each stop. Fully down should read −100% on the throttle axis. Adjust response below if needed.","Save profile"]
};

$("buttons").innerHTML=keys.map((label,i)=>`<div class="btn" id="b${i}"><small>B${i}</small>${label}</div>`).join("");
$("axes").innerHTML=names.map((label,i)=>`<div class="axis"><span><small class="muted">A${i}</small> ${label}</span>
 <div class="track"><div class="ind" id="bar${i}"></div></div><div class="num" id="n${i}"></div></div>`).join("");
$("ranges").innerHTML=names.map((label,i)=>`<tr><td>A${i} · ${label}</td><td><code id="raw${i}"></code></td>`+
 ["min","center","max"].map((kind,j)=>`<td><input type="number" min="0" max="4095" id="r${i}${j}" aria-label="${label} ${kind}"></td>`).join("")+
 ["centered","invert"].map(k=>`<td><input type="checkbox" id="${k}${i}" aria-label="${label} ${k}"></td>`).join("")+"</tr>").join("");
for(const [k,label,limit] of options){
  $("sliders").insertAdjacentHTML("beforeend",`<label>${label} <output id="${k}val"></output>
   <input type="range" min="0" max="${limit}" id="${k}"></label>`);
  $(k).oninput=()=>$(k+"val").textContent=k==="jitter"?$(k).value+" counts":(+$(k).value/10).toFixed(1)+"%";
}
function fill(cfg) {
  cfg.ranges.forEach((row,i)=>{
    row.forEach((v,j)=>$("r"+i+j).value=v);
    for(const k of ["centered","invert"])$(k+i).checked=bit(cfg[k],i);
  });
  for (const [k] of options) {$(k).value=cfg[k];$(k).oninput();}
}
function read() {
  const cfg = {centered:0,invert:0,ranges:[]};
  names.forEach((_,i)=>{
    cfg.ranges.push([0,1,2].map(j=>$("r"+i+j).valueAsNumber));
    for(const k of ["centered","invert"])if($(k+i).checked)cfg[k]|=1<<i;
  });
  for(const [k] of options)cfg[k]=+$(k).value;
  return cfg;
}
function step(key) {
  phase=key;
  [$("step").textContent,$("guide").textContent,$("next").textContent]=steps[key];
  $("cancel").hidden=key==="monitor";
  $("axisTip").textContent=key==="travel"?"Blue bars show the raw span seen in this pass.":"Values include your current calibration.";
  for(const id of ["save","preview","import","revert"])$(id).disabled=key==="resting" || key==="travel";
  say("");
}
async function request(path,data) {
  const reply=await fetch("/"+path,{method:"POST",headers:{"X-Local-Session":token},
    body:data?JSON.stringify(data):"",signal:AbortSignal.timeout(3000)});
  const s=await reply.json();
  if(!reply.ok)throw Error(s.error || "Reopen the panel from the command line.");
  return s;
}
let last = null, listening = null, timer;
function identify(message) {
  clearTimeout(timer);
  listening=null;
  $("identity").textContent=message;
  $("listen").textContent="Listen";
}
$("listen").onclick=()=>{
  if(listening)return identify("Canceled. Listen again whenever you’re ready.");
  if(!last)return identify("Wait for a live reading, then try again.");
  listening=last;
  $("listen").textContent="Cancel";
  $("identity").textContent="Press a key, flip a switch to an end, or move one axis a quarter of its travel.";
  timer=setTimeout(()=>identify("No change detected. Try again with one deliberate movement."),10000);
};
function identifyChange(s) {
  last=s;
  if(!listening)return;
  const i=keys.findIndex((_,i)=>bit(s.buttons & ~listening.buttons,i));
  listening.buttons=s.buttons;
  if(i>=0)return identify(keys[i]+" · B"+i+" · Button "+(i+1)+" in games that count from 1");
  const a=s.output.findIndex((v,i)=>Math.abs(v-listening.output[i])>=800);
  if(a>=0)identify(names[a]+" · A"+a+" · Axis "+(a+1)+" in games that count from 1");
}
function render(s) {
  identifyChange(s);
  if(initial){fill(s.profile);initial=false;}
  $("status").classList.remove("lost");
  $("status").textContent="X9D Plus connected";
  $("next").disabled=busy || !!start;
  $("saveState").textContent=s.unsaved?"Preview active · Save to keep it after unplugging.":"Local profile · Changes run in RAM.";
  const values=s.output.map(v=>v/2047-1);
  function gimbal(name,key,x,y){
    $(name).style.left=(values[x]+1)*50+"%";
    $(name).style.top=(1-values[y])*50+"%";
    $(key).textContent=percent(values[x])+" / "+percent(values[y]);
  }
  gimbal("left","lv",3,2);gimbal("right","rv",0,1);
  on|=s.buttons;off|=~s.buttons;
  let count=0;
  keys.forEach((key,i)=>{
    const done=bit(on & off,i);
    if(done)count++;
    const el=$("b"+i);
    el.classList.toggle("done",done);el.classList.toggle("active",bit(s.buttons,i));
  });
  $("coverage").textContent=count+" / 28 checked";
  let complete=0;
  values.forEach((v,i)=>{
    $("raw"+i).textContent=s.raw[i];
    let left=Math.min(50,(v+1)*50),width=Math.abs(v*50);
    const indicator=$("bar"+i);
    if(phase==="travel"){
      const span=spans[i];
      span[0]=Math.min(span[0],s.raw[i]);
      span[1]=Math.max(span[1],s.raw[i]);
      const range=span[1]-span[0];
      if(range>=2200)complete++;
      left=span[0]/40.95;width=range/40.95;
      $("n"+i).textContent=range>=2200?"✓ "+range:range;
    }else $("n"+i).textContent=percent(v);
    indicator.style.background=phase==="travel"?"var(--blue)":"var(--green)";
    indicator.style.left=left+"%";indicator.style.width=width+"%";
  });
  $("travel").textContent=phase==="travel"?complete+" / 8 swept":"8 AXES";
  if(start && phase==="resting"){
    zeroes.push(s.raw);
    if(performance.now()-start>=1000)finishCenter();
  }
}
function finishCenter(){
  start=0;
  $("next").disabled=false;
  $("next").textContent=steps.resting[2];
  if(zeroes.length<12)return say("Too few readings. Keep this window in focus and repeat.");
  const cfg=read();
  const med=[];
  for(let i=0;i<8;i++){
    const a=zeroes.map(r=>r[i]).sort((a,b)=>a-b);
    if(bit(cfg.centered,i) && a.at(-1)-a[0]>80)return say(names[i]+" moved. Release the spring sticks and capture again.");
    med.push(a[Math.floor(a.length/2)]);
  }
  first=med;
  spans=med.map(x=>[x,x]);
  step("travel");
}
async function apply(action,cfg) {
  const s=await request(action,cfg);
  fill(s.profile);
  render(s);
}
function action(id,fn){
  $(id).onclick=async()=>{
    if(busy)return;
    busy=true;say("");
    try{await fn();}catch(e){say(e.message);}
    finally{busy=false;}
  };
}
action("next",async()=>{
  if(phase==="monitor")return step("resting");
  if(phase==="resting"){zeroes=[];start=performance.now();$("next").textContent="Measuring…";$("next").disabled=true;return;}
  if(phase==="travel"){
    const cfg=read();
    const missing=names.filter((_,i)=>spans[i][1]-spans[i][0]<2200);
    if(missing.length)return say("Still need both stops on "+missing.join(", ")+".");
    cfg.ranges=spans.map(([lo,hi],i)=>{
      const mid=bit(cfg.centered,i)?first[i]:Math.round((lo+hi)/2);
      if(Math.min(mid-lo,hi-mid)<600)throw Error(names[i]+" needs a centered capture. Check the Spring setting and restart.");
      return [lo,mid,hi];
    });
    await apply("preview",cfg);step("review");return;
  }
  await apply("save",read());step("monitor");say("Profile saved. It will be applied at the next start.");
});
action("cancel",async()=>{start=0;await apply("revert");step("monitor");});
action("preview",async()=>{await apply("preview",read());say("Preview applied. Verify both stops before saving.");});
action("revert",async()=>{await apply("revert");step("monitor");});
action("save",async()=>{await apply("save",read());step("monitor");say("Profile saved.");});
$("clear").onclick=()=>{on=0;off=0;};
$("export").onclick=()=>{
  const link=document.createElement("a");
  link.download="taranis-profile.json";
  link.href=URL.createObjectURL(new Blob([JSON.stringify(read(),null,2)],{type:"application/json"}));
  link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000);
};
$("import").onclick=()=>$("file").click();
$("file").onchange=async e=>{
  const file=e.target.files[0];if(!file)return;
  try{
    if(file.size>4096)throw Error("Profile too large.");
    await apply("preview",JSON.parse(await file.text()));
    say("Imported as a preview. Check the output and save when ready.");
  }catch(err){say(err.message);}
  e.target.value="";
};
// Calibration feature requests share the USB device with real-time joystick
// reports. An inactive calibration tab must never keep requesting them.
const observing=()=>!document.hidden && document.hasFocus();
function suspend(){
  last=null;
  if(listening)identify("Listen canceled. Return to this tab to try again.");
  if(start){
    start=0;zeroes=[];
    $("next").textContent=steps.resting[2];
    say("Capture interrupted. Keep this tab focused and capture centers again.");
  }
  $("next").disabled=true;
  $("status").textContent="Paused · focus this tab to resume";
}
window.addEventListener("blur",suspend);
document.addEventListener("visibilitychange",()=>{if(document.hidden)suspend();});
async function loop(){
  try{
    if(!observing()){suspend();return;}
    if(!busy){
      const s=await request("state");
      if(!busy && observing())render(s);
    }
  }catch(e){
    if(!observing())return;
    last=null;
    if(listening)identify("Connection lost. Reopen calibration.");
    $("status").textContent="Disconnected · reopen calibration";
    $("status").classList.add("lost");
    $("next").disabled=true;
    start=0;
  }finally{setTimeout(loop,!observing()?250:$("status").classList.contains("lost")?650:30);}
}
loop();
