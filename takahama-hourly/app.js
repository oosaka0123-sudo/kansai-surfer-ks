(()=>{"use strict";
const menuButton=document.querySelector(".menu-button");
const siteMenu=document.querySelector("#site-menu");
function setMenu(open){
  if(!menuButton||!siteMenu)return;
  menuButton.setAttribute("aria-expanded",String(open));
  menuButton.setAttribute("aria-label",open?"メニューを閉じる":"メニューを開く");
  siteMenu.hidden=!open;
}
menuButton?.addEventListener("click",()=>setMenu(menuButton.getAttribute("aria-expanded")!=="true"));
siteMenu?.querySelectorAll("a").forEach(link=>link.addEventListener("click",()=>setMenu(false)));
document.addEventListener("keydown",event=>{if(event.key==="Escape")setMenu(false)});
document.addEventListener("click",event=>{
  if(siteMenu&&!siteMenu.hidden&&!siteMenu.contains(event.target)&&!menuButton?.contains(event.target))setMenu(false);
});
const root=document.querySelector("[data-forecast]");if(!root)return;
const title=document.querySelector("#forecast-title"),panel=root.querySelector("#panel-forecast");
const grid=root.querySelector("[data-grid]");
const scroll=root.querySelector("[data-scroll]"),chartScroll=root.querySelector("[data-chart-scroll]"),chartInner=root.querySelector("[data-chart-inner]"),chart=root.querySelector("[data-chart]");
const chartEmpty=root.querySelector("[data-chart-empty]"),state=root.querySelector("[data-state]");
const compactTest=root.dataset.compactTest==="1";
let compactDay=0,compactSelected=null,compactClockDate=null,compactPreserveScroll=false;
const waveLabel=root.querySelector("[data-wave-label]"),notice=document.querySelector("[data-forecast-note]");
const observationBox=root.querySelector("[data-observation]");

let source={};
const tzFmt=new Intl.DateTimeFormat("en-US",{timeZone:"Asia/Tokyo",year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",hourCycle:"h23"});
const getJst=d=>{const p={};for(const x of tzFmt.formatToParts(d))p[x.type]=x.value;return p;};
const dateKey=d=>{const p=getJst(d);return`${p.year}-${p.month}-${p.day}`;};
const pad=v=>String(v).padStart(2,"0");
const numeric=v=>v===null||v===undefined||v===""?NaN:Number(v);
const escapeHtml=value=>String(value).replace(/[&<>"']/g,ch=>({"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[ch]));
const cssPx=(name,fallback)=>{const v=parseFloat(getComputedStyle(root).getPropertyValue(name));return Number.isFinite(v)&&v>0?v:fallback;};
const getColWidth=()=>cssPx("--col",96);
const getLabelWidth=()=>cssPx("--label",96);
let scrollOwner=null,scrollOwnerTimer=0;
function markScrollOwner(el){
  scrollOwner=el;
  clearTimeout(scrollOwnerTimer);
}
function bindScrollSync(from,to){
  if(!from||!to)return;
  ["pointerdown","touchstart","wheel"].forEach(type=>from.addEventListener(type,()=>markScrollOwner(from),{passive:true}));
  from.addEventListener("scroll",()=>{
    if(scrollOwner&&scrollOwner!==from)return;
    markScrollOwner(from);
    if(Math.abs(to.scrollLeft-from.scrollLeft)>.5)to.scrollLeft=from.scrollLeft;
    clearTimeout(scrollOwnerTimer);
    scrollOwnerTimer=setTimeout(()=>{if(scrollOwner===from)scrollOwner=null;},180);
  },{passive:true});
}
if(!compactTest){bindScrollSync(scroll,chartScroll);bindScrollSync(chartScroll,scroll);}
function requestedSpot(){
  const requested=new URLSearchParams(location.search).get("spot");
  return requested&&/^[a-z0-9_-]+$/.test(requested)?requested:(root.dataset.defaultSpot||"takahama");
}
async function loadSource(){
  if(window.KANTO_FORECAST_DATA&&typeof window.KANTO_FORECAST_DATA==="object")return window.KANTO_FORECAST_DATA;
  const base=root.dataset.dataBase;
  const url=base?`${base}${requestedSpot()}.json`:root.dataset.src;if(!url)return{};
  try{const response=await fetch(url,{cache:"no-store"});if(!response.ok)throw new Error(String(response.status));return await response.json()}
  catch(error){console.warn("Forecast payload unavailable",error);return{}}
}
function hourlySlots(){const supplied=Array.isArray(source.hourly)?source.hourly:[];if(supplied.length)return supplied;
  const now=new Date(),start=Math.floor(now.getHours()/2)*2;return Array.from({length:10},(_,i)=>{const d=new Date(now);d.setHours(start+i*2,0,0,0);return{time:d.toISOString(),placeholder:true}})}
const getSlots=hourlySlots;
function slotDate(slot){
  const raw=slot.time;if(!raw)return null;
  const d=new Date(raw);return Number.isNaN(d.getTime())?null:d;
}
function currentIndex(slots){
  if(!slots.length)return-1;const now=Date.now();let best=-1,delta=Infinity;  slots.forEach((s,i)=>{const d=slotDate(s);if(!d)return;const diff=Math.abs(d.getTime()-now);if(diff<delta){delta=diff;best=i}});return best;
}
const fmt=(value,digits=1)=>Number.isFinite(numeric(value))?numeric(value).toFixed(digits):"--";
function fmtTime(slot){
  const d=slotDate(slot);if(!d)return"--";
  const p=getJst(d);
  return `${p.hour}時`;
}
function weather(slot){
  const label=String(slot.weather_label||slot.weather||"--");
  const v=label.toLowerCase();
  let icon="•";
  if(/雷|thunder/.test(v))icon="⛈️";
  else if(/雪|snow|sleet/.test(v))icon="🌨️";
  else if(/霧|fog|mist/.test(v))icon="🌫️";
  else if(/小雨|霧雨|drizzle|light rain/.test(v))icon="🌦️";
  else if(/雨|rain|shower/.test(v))icon="🌧️";
  else if(/曇|くもり|cloud|overcast/.test(v))icon="☁️";
  else if(/晴|clear|sunny/.test(v))icon="☀️";
  return{icon,label};
}
function wave(slot){const v=slot.wave_height_m??slot.model_wave_height_m??slot.wave?.height_m;return{main:fmt(v),sub:Number.isFinite(numeric(v))?"m":""}}
function period(slot){const v=slot.period_s??slot.swell?.period_s;return{main:fmt(v),sub:Number.isFinite(numeric(v))?"秒":""}}
function wind(slot){const v=slot.wind_speed_ms??slot.wind?.speed_ms;return{main:fmt(v),sub:Number.isFinite(numeric(v))?"m/s":"",direction:slot.wind_direction_label??slot.wind?.direction_label??""}}
function addCell(fragment,className,html,current=false,ariaCurrent=false){
  const div=document.createElement("div");div.className=`cell ${className}${current?" current":""}`;div.innerHTML=html;
  if(ariaCurrent)div.setAttribute("aria-current","time");fragment.appendChild(div);
}
function connectionLabel(){
  if(source.pending_sources?.length)return"予報取得中（取得済みデータを表示）";
  if(source.status==="model_plus_verified_observation")return"モデル＋検証済み実波";
  if(source.status==="model_only")return"モデル予報";
  if(source.status==="model_unavailable")return"波・風データ取得不可（潮位・降水量は取得分を表示）";
  return getSlots().some(s=>!s.placeholder)?"公開データ接続":"データ未接続";
}

// 鵠沼限定の時間別UI試験。元データのない時刻は生成しない。
function compactSlots(){
  const target=dateKey(new Date(Date.now()+compactDay*86400000));
  // A fixed 04:00–20:00 axis is needed to show today's historical tide.
  // Missing past meteorological forecasts are explicit blanks, never fabricated data.
  const available=getSlots().filter(s=>{
    const d=slotDate(s);
    if(!d||s.placeholder||dateKey(d)!==target)return false;
    const hour=Number(getJst(d).hour);
    return hour>=4&&hour<=20;
  });
  const byHour=new Map(available.map(s=>[Number(getJst(slotDate(s)).hour),s]));
  return Array.from({length:17},(_,i)=>{
    const hour=i+4;
    return byHour.get(hour)||{time:target+"T"+pad(hour)+":00:00+09:00",tide_only:true};
  });
}
const compass16=["北","北北東","北東","東北東","東","東南東","南東","南南東","南","南南西","南西","西南西","西","西北西","北西","北北西"];
function compactArrow(dir){
  const i=compass16.indexOf(String(dir||""));
  if(i<0)return'<span class="compact-missing">—</span>';
  return '<span class="compact-arrow" style="transform:rotate('+((i*22.5)-180)+'deg)" aria-hidden="true">↑</span><small class="compact-direction">'+escapeHtml(dir)+'</small>';
}
function compactWeather(slot){
  if(slot.tide_only)return "";
  const w=weather(slot),d=slotDate(slot),hour=d?Number(getJst(d).hour):12;
  return w.icon==="☀️"&&(hour>=18||hour<6)?"🌙":w.icon;
}
// Conventional tide names follow the lunisolar day, not the measured tide range.
// Chinese lunisolar Intl calendar is used as a locally calculated approximation;
// unsupported calendars show no name instead of guessing.
function tideCycleForDate(target){
  try{
    const lunar=new Intl.DateTimeFormat("en-US-u-ca-chinese",{timeZone:"Asia/Tokyo",day:"numeric"})
      .formatToParts(new Date(target+"T12:00:00+09:00"));
    const day=Number(lunar.find(p=>p.type==="day")?.value);
    if(!Number.isInteger(day)||day<1||day>30)return "—";
    if([29,30,1,2,14,15,16,17].includes(day))return "大潮";
    if([7,8,9,22,23,24].includes(day))return "小潮";
    if([10,25].includes(day))return "長潮";
    if([11,26].includes(day))return "若潮";
    return "中潮";
  }catch{return "—";}
}
function renderCompactGrid(){
  const slots=compactSlots(),first=compactSelected===null;
  const selected=slots.length?(first?(compactDay===0?Math.max(0,currentIndex(slots)):0):Math.min(Math.max(0,compactSelected),slots.length-1)):-1;
  const prevLeft=scroll.scrollLeft;
  grid.style.setProperty("--columns",slots.length||1);grid.replaceChildren();
  root.querySelectorAll("[data-compact-day]").forEach(b=>{
    const active=Number(b.dataset.compactDay)===compactDay;
    b.classList.toggle("is-active",active);b.setAttribute("aria-pressed",String(active));
  });
  if(!slots.length){
    grid.innerHTML='<div class="compact-no-data">この日の時間別予報は未取得です</div>';
    renderCompactChart([],selected);chartEmpty.hidden=false;chartEmpty.textContent=source.pending_sources?.includes("model")?"波・風の予報を取得中…":"この日のデータはありません";
    state.textContent=connectionLabel();renderCompactExtras([],selected);return;
  }
  const rows=[
    {label:"時刻",unit:"",html:s=>escapeHtml(fmtTime(s))},
    {label:"波高",unit:"m",html:s=>escapeHtml(chartWave(s)?.value.toFixed(1)??"--")},
    {label:"周期",unit:"秒",html:s=>escapeHtml(period(s).main)},
    {label:"風速",unit:"m/s",html:s=>escapeHtml(chartWind(s)?.value.toFixed(1)??"--")},
    {label:"風向",unit:"",html:s=>compactArrow(s.wind_direction_label??s.wind?.direction_label)},

  ];
  const frag=document.createDocumentFragment();
  rows.forEach((row,ri)=>{
    addCell(frag,"label",escapeHtml(row.label)+(row.unit?'<small>'+escapeHtml(row.unit)+'</small>':""));
    slots.forEach((slot,i)=>{
      const div=document.createElement("div");
      div.className="cell value compact-value"+(selected===i?" current":"");
      div.dataset.compactIndex=String(i);div.innerHTML=row.html(slot);
      if(ri===0&&selected===i)div.setAttribute("aria-current","time");frag.appendChild(div);
    });
  });
  grid.appendChild(frag);
  renderCompactChart(slots,selected);renderCompactExtras(slots,selected);state.textContent=connectionLabel();
  const targetLeft=compactPreserveScroll?prevLeft:first ? (compactDay===0 ? Math.max(0,(selected-2)*getColWidth()) : 0) : prevLeft;
  requestAnimationFrame(()=>syncCompactScroll(targetLeft));
}
// The axis caps constrain geometry only. Keep the original numeric text for readers.
const WAVE_CAP_M=3,WIND_CAP_MS=15,OVER_WAVE_COLOR="#EF4444",OVER_WIND_COLOR="#EF4444";
function chartMeasure(raw){
  const label=typeof raw==="string"?raw.trim():typeof raw==="number"?String(raw):"";
  if(!/^[+]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?$/i.test(label))return null;
  const value=Number(label);
  return Number.isFinite(value)&&value>=0?{value,label}:null;
}
const chartWave=s=>chartMeasure(s.wave_height_m??s.model_wave_height_m??s.wave?.height_m);
const chartWind=s=>chartMeasure(s.wind_speed_ms??s.wind?.speed_ms);
function renderCompactChart(slots,selected){renderFixedWaveWind(slots,selected,true);}
function renderFixedWaveWind(slots,selected,compact){
  const ns="http://www.w3.org/2000/svg";
  const add=(parent,tag,attrs,content)=>{
    const el=document.createElementNS(ns,tag);
    for(const [k,v] of Object.entries(attrs))el.setAttribute(k,String(v));
    if(content!==undefined)el.textContent=content;
    parent.appendChild(el);return el;
  };
  const wave=slots.map(chartWave),wind=slots.map(chartWind);
  chart.replaceChildren();
  chartEmpty.hidden=wave.some(Boolean)||wind.some(Boolean);
  if(!chartEmpty.hidden)chartEmpty.textContent=source.pending_sources?.includes("model")?"波・風の予報を取得中…":"波・風の予報を取得できません（欠損値は補完しません）";
  const col=getColWidth(),label=getLabelWidth();
  const width=Math.max(label+slots.length*col,chartScroll.clientWidth||320);
  const height=compact?190:240,top=compact?42:28,bottom=compact?184:228,usable=bottom-top;
  chart.setAttribute("viewBox","0 0 "+width+" "+height);
  chart.setAttribute("width",String(width));chart.setAttribute("height",String(height));
  if(chartInner)chartInner.style.width=width+"px";
  const x=i=>label+i*col+col/2;
  const y=(v,cap)=>bottom-usable*Math.min(v/cap,1);
  const draw=(tag,attrs,content)=>add(chart,tag,attrs,content);

  const wrap=chartScroll.parentElement;
  let axis=wrap.querySelector("[data-fixed-wave-wind-axis]");
  if(!axis){
    axis=add(wrap,"svg",{"data-fixed-wave-wind-axis":"","aria-hidden":"true",preserveAspectRatio:"none"});
    Object.assign(axis.style,{position:"absolute",top:"0",left:"0",pointerEvents:"none",zIndex:"1",display:"block"});
    const original=chart.getAttribute("aria-label")||"波高と風速";
    chart.setAttribute("aria-label",original+"。波高0〜3m、風速0〜15m/s。赤い棒は3m超過、赤い風速点は15m/s超過");
  }
  axis.replaceChildren();
  axis.setAttribute("viewBox","0 0 "+label+" "+height);
  axis.style.width=label+"px";
  // Match the SVG drawing surface; the wrapper border can reduce its percentage height.
  axis.style.height=(chart.getBoundingClientRect().height||height)+"px";
  add(axis,"rect",{width:label,height,fill:"#082331"});
  add(axis,"line",{x1:label-1,x2:label-1,y1:top,y2:bottom,stroke:"#8fb5c4",opacity:".4"});
  const tick=(str,xt,yt,fill,size)=>add(axis,"text",{x:xt,y:yt,"text-anchor":"middle","dominant-baseline":"middle","font-size":size,fill,"font-family":"system-ui,sans-serif"},str);
  const waveColumn=label*.24,windColumn=label*.72;
  tick("m",waveColumn,top-12,"#9aeaff",9);
  tick("m/s",windColumn,top-12,"#ffc08a",9);
  if(selected>=0){
    draw("rect",{x:label+selected*col,y:0,width:col,height,fill:"#f45d43",opacity:".12"});
    draw("line",{x1:x(selected),x2:x(selected),y1:35,y2:bottom,stroke:"#f4efe6","stroke-dasharray":"3 6",opacity:".7"});
  }
  for(let i=0;i<slots.length;i++){
    draw("line",{x1:x(i),x2:x(i),y1:top,y2:bottom,stroke:"#8fb5c4",opacity:".14"});
    if(compact)draw("text",{x:x(i),y:24,"text-anchor":"middle","font-size":16},compactWeather(slots[i]));
  }
  for(let i=0;i<=6;i++){
    const w=i/2,yt=y(w,WAVE_CAP_M);
    tick(w.toFixed(1),waveColumn,yt,"#9aeaff",10);
    tick(String(i*2.5),windColumn,yt,"#ffc08a",10);
    draw("line",{x1:label,x2:width,y1:yt,y2:yt,stroke:"#8fb5c4",opacity:".23","stroke-dasharray":"3 5"});
  }
  wave.forEach((sample,i)=>{
    if(!sample)return;
    const {value,label:text}=sample,barW=Math.min(col-6,29),yt=y(value,WAVE_CAP_M);
    const past=compact&&compactDay===0&&slotDate(slots[i])?.getTime()<Date.now();
    const fill=value>WAVE_CAP_M?OVER_WAVE_COLOR:i===selected?"#22bddd":"#0b8ca3";
    const bar=draw("rect",{x:x(i)-barW/2,y:yt,width:barW,height:bottom-yt,rx:2,fill,opacity:value>WAVE_CAP_M?"1":past?".46":".92","data-wave-value":text});
    add(bar,"title",{},text+"m");
  });
  let run=[];
  const flush=()=>{if(run.length>1)draw("polyline",{points:run.join(" "),fill:"none",stroke:"#f67a3a","stroke-width":3,"stroke-linejoin":"round","stroke-linecap":"round", "data-wind-line":""});run=[];};
  wind.forEach((sample,i)=>{if(!sample){flush();return;}run.push(x(i)+","+y(sample.value,WIND_CAP_MS));});
  flush();
  wind.forEach((sample,i)=>{
    if(i>0&&sample&&wind[i-1]&&sample.value>WIND_CAP_MS&&wind[i-1].value>WIND_CAP_MS)
      draw("line",{x1:x(i-1),x2:x(i),y1:top,y2:top,stroke:OVER_WIND_COLOR,"stroke-width":3,"stroke-linecap":"round"});
  });
  wind.forEach((sample,i)=>{
    if(!sample)return;
    const dot=draw("circle",{cx:x(i),cy:y(sample.value,WIND_CAP_MS),r:i===selected?4:2,fill:sample.value>WIND_CAP_MS?OVER_WIND_COLOR:"#f67a3a",stroke:i===selected?"#fff":"none","stroke-width":1.5,"data-wind-value":sample.label});
    add(dot,"title",{},sample.label+"m/s");
    if(compact&&i===selected)
      draw("text",{x:x(i),y:Math.max(38,y(sample.value,WIND_CAP_MS)-10),"text-anchor":"middle","font-size":11,"font-weight":"bold",fill:sample.value>WIND_CAP_MS?OVER_WIND_COLOR:"#fcebcf","pointer-events":"none"},sample.value.toFixed(1)+"m/s");
  });
}

function compactSvgAdd(svg,tag,attributes,content){
  const el=document.createElementNS("http://www.w3.org/2000/svg",tag);
  Object.entries(attributes).forEach(([key,value])=>el.setAttribute(key,String(value)));
  if(content!==undefined)el.textContent=content;
  svg.appendChild(el);
  return el;
}
// One shared time axis for JMA tide (cm) and Open-Meteo rain (mm) / rain probability (%).
// JMA hourly astronomical levels and meteorological rain have DIFFERENT vertical scales.
function renderCompactExtras(slots,selected){
  const svg=root.querySelector("[data-rain-chart]");
  const info=root.querySelector("[data-rain-info]");
  const tideInfo=root.querySelector("[data-tide-info]");
  const tidePhase=root.querySelector("[data-tide-phase]");
  const inner=root.querySelector("[data-rain-inner]");
  const table=root.querySelector("[data-tide-rain-grid]");
  if(!svg||!info||!tideInfo||!inner||!table)return;
  const target=dateKey(new Date(Date.now()+compactDay*86400000));
  const tide=Array.isArray(source.tide?.days)?source.tide.days.find(item=>item.date===target):null;
  const hours=slots.map(slot=>{const d=slotDate(slot);return d?Number(getJst(d).hour):-1;});
  const rain=slots.map(slot=>chartMeasure(slot.precipitation_1h_mm)?.value??NaN);
  const chance=slots.map(slot=>numeric(slot.precipitation_probability_pct));
  const levels=hours.map(h=>h>=0&&h<=23&&Array.isArray(tide?.hourly_cm)?numeric(tide.hourly_cm[h]):NaN);
  const completeDay=Array.isArray(tide?.hourly_cm)&&tide.hourly_cm.length===24&&tide.hourly_cm.every(v=>Number.isFinite(numeric(v)));
  if(tidePhase)tidePhase.textContent="潮回り： "+tideCycleForDate(target);
  const highs=Array.isArray(tide?.high)?tide.high:[];
  const lows=Array.isArray(tide?.low)?tide.low:[];
  const events=items=>items.map(e=>e.time+" "+e.height_cm+"cm").join("・");
  tideInfo.textContent=(Number(target.slice(5,7))+"月"+Number(target.slice(8,10))+"日")+"　満潮 "+(events(highs)||"—")+"　干潮 "+(events(lows)||"—")+
    (!completeDay?(levels.some(Number.isFinite)||(Array.isArray(tide?.hourly_cm)&&tide.hourly_cm.some(v=>Number.isFinite(numeric(v))))?"　潮位データ一部欠損":"　潮位データ未取得"):"");
  const numericRain=rain.filter(Number.isFinite);
  const availableRain=numericRain.length===slots.length&&slots.length>0;
  const total=numericRain.reduce((a,b)=>a+b,0);
  info.textContent=availableRain?"表示範囲合計 "+total.toFixed(1)+"mm":
    (numericRain.length?"取得済み分合計 "+total.toFixed(1)+"mm（"+numericRain.length+"/"+slots.length+"時間）":"降水データ未取得");
  const col=getColWidth(),label=getLabelWidth();
  const width=Math.max(label+slots.length*col,chartScroll.clientWidth||320);
  inner.style.width=width+"px";
  svg.replaceChildren();svg.setAttribute("viewBox","0 0 "+width+" 200");
  svg.setAttribute("width",String(width));svg.setAttribute("height","200");
  table.replaceChildren();table.style.setProperty("--columns",slots.length||1);
  table.style.width=width+"px";
  const fmtNumber=(v,digits)=>Number.isFinite(v)?v.toFixed(digits):"—";
  const rows=[
    {title:"時刻",unit:"",render:(_,i)=>fmtTime(slots[i])},
    {title:"潮位",unit:"cm",render:(_,i)=>fmtNumber(levels[i],0)},
    {title:"降水",unit:"mm",render:(_,i)=>fmtNumber(rain[i],1)},
    {title:"確率",unit:"%",render:(_,i)=>Number.isFinite(chance[i])&&chance[i]>=0&&chance[i]<=100?Math.round(chance[i]).toString():"—"},
    {title:"気温",unit:"℃",render:(_,i)=>fmtNumber(numeric(slots[i].temperature_c),1)}
  ];
  for(const row of rows){
    const tag=document.createElement("div");tag.className="tide-rain-cell tide-rain-label";
    tag.textContent=row.title;
    if(row.unit){const u=document.createElement("small");u.textContent=row.unit;tag.appendChild(u);}
    table.appendChild(tag);
    for(let i=0;i<slots.length;i++){
      const cell=document.createElement("div");
      cell.className="tide-rain-cell tide-rain-value"+(selected===i?" current":"");
      cell.dataset.compactIndex=String(i);
      if(row.title==="時刻"){
        const hour=document.createElement("span");
        hour.className="tide-rain-time";hour.textContent=row.render(slots[i],i);
        const icon=document.createElement("span");
        icon.className="tide-rain-weather";icon.textContent=compactWeather(slots[i]);
        icon.setAttribute("aria-label",slots[i].tide_only?"天気予報データなし":(weather(slots[i]).label||"天気"));
        cell.classList.add("tide-rain-time-cell");
        cell.append(hour,icon);
      }else{
        cell.textContent=row.render(slots[i],i);
      }
      table.appendChild(cell);
    }
  }
  const x=i=>label+col*i+col/2;
  // Highlight an identical hour column in all three views.
  if(selected>=0&&selected<slots.length){
    compactSvgAdd(svg,"rect",{x:label+selected*col,y:0,width:col,height:200,fill:"#f45d43",opacity:".12"});
    compactSvgAdd(svg,"line",{x1:x(selected),x2:x(selected),y1:32,y2:184,stroke:"#f4efe6","stroke-dasharray":"3 6",opacity:".73"});
  }
  // Weather icons now sit below the hour in the table directly beneath this graph.
  for(let i=0;i<slots.length;i++){
    compactSvgAdd(svg,"line",{x1:x(i),x2:x(i),y1:42,y2:184,stroke:"#8fb5c4",opacity:".11"});
  }
  const bottom=182,top=45,height=bottom-top;
  const dayLevels=Array.isArray(tide?.hourly_cm)?tide.hourly_cm.map(numeric):[];
  const allTideLevels=dayLevels.concat(levels,highs.map(e=>numeric(e.height_cm)),lows.map(e=>numeric(e.height_cm))).filter(Number.isFinite);
  const minTide=allTideLevels.length?Math.min(...allTideLevels)-8:0;
  const maxTide=allTideLevels.length?Math.max(...allTideLevels)+8:150;
  const range=Math.max(10,maxTide-minTide);
  const yTide=v=>bottom-(v-minTide)/range*height;
  let tideWrap=svg.closest("[data-tide-axis-wrap]");
  if(!tideWrap){
    const rs=svg.closest("[data-rain-scroll]");
    tideWrap=document.createElement("div");
    tideWrap.setAttribute("data-tide-axis-wrap","");
    tideWrap.style.position="relative";
    rs.before(tideWrap);tideWrap.appendChild(rs);
  }
  let tideAxis=tideWrap.querySelector("[data-fixed-tide-axis]");
  if(!tideAxis){
    tideAxis=compactSvgAdd(tideWrap,"svg",{"data-fixed-tide-axis":"","aria-hidden":"true",preserveAspectRatio:"none"});
    Object.assign(tideAxis.style,{position:"absolute",top:"0",left:"0",pointerEvents:"none",zIndex:"2",display:"block"});
  }
  tideAxis.replaceChildren();
  tideAxis.setAttribute("viewBox","0 0 "+label+" 200");
  tideAxis.style.width=label+"px";
  tideAxis.style.height=(svg.getBoundingClientRect().height||200)+"px";
  compactSvgAdd(tideAxis,"rect",{width:label,height:200,fill:"#082331"});
  compactSvgAdd(tideAxis,"text",{x:label-4,y:top-12,"text-anchor":"end","font-size":"9",fill:"#89b7c6"},"cm");
  for(let i=0;i<3;i++){
    const value=minTide+range*i/2,y=yTide(value);
    compactSvgAdd(svg,"line",{x1:label,x2:width,y1:y,y2:y,stroke:"#8fb5c4",opacity:".18","stroke-dasharray":"3 5"});
    compactSvgAdd(tideAxis,"text",{x:label-4,y:y+3,"text-anchor":"end","font-size":"9",fill:"#89b7c6"},Math.round(value));
  }
  const hasTide=levels.every(Number.isFinite)&&levels.length>0;
  if(hasTide){
    const points=levels.map((value,i)=>x(i)+","+yTide(value));
    compactSvgAdd(svg,"path",{d:"M"+x(0)+" "+bottom+" L"+points.join(" L")+" L"+x(levels.length-1)+" "+bottom+" Z",fill:"#37b6cc",opacity:".10"});
  }
  // Bars use an independent rainfall-mm scale; they do not share the tide-cm y-axis.
  const maxRain=Math.max(1,...numericRain);
  rain.forEach((value,i)=>{
    if(!Number.isFinite(value)||value<0)return;
    const bh=Math.max(0,(value/maxRain)*86);
    if(bh<=0)return;
    const bw=Math.min(col-10,28);
    compactSvgAdd(svg,"rect",{x:x(i)-bw/2,y:bottom-bh,width:bw,height:bh,rx:2,fill:"#479be4",opacity:".86"});
  });
  if(!hasTide){
    // Draw only known contiguous samples; never bridge a missing hour.
    let run=[];
    const flush=()=>{
      if(run.length>1)compactSvgAdd(svg,"polyline",{points:run.map(i=>x(i)+","+yTide(levels[i])).join(" "),fill:"none",stroke:"#53d0df","stroke-width":3,"stroke-linejoin":"round","stroke-linecap":"round","data-tide-partial":""});
      else if(run.length===1)compactSvgAdd(svg,"circle",{cx:x(run[0]),cy:yTide(levels[run[0]]),r:2.5,fill:"#53d0df","data-tide-partial":""});
      run=[];
    };
    levels.forEach((v,i)=>{if(Number.isFinite(v))run.push(i);else flush();});
    flush();
  }
  if(hasTide){
    const points=levels.map((v,i)=>[x(i),yTide(v)]);
    const now=new Date(),jstNow=getJst(now);
    const nowHour=Number(jstNow.hour)+now.getUTCMinutes()/60+now.getUTCSeconds()/3600;
    const todayOnAxis=dateKey(now)===target;
    const first=hours[0],last=hours[hours.length-1];
    const drawLine=(coords,past)=>{
      if(coords.length<2)return;
      compactSvgAdd(svg,"polyline",{
        points:coords.map(p=>p.join(",")).join(" "),fill:"none",stroke:"#53d0df",
        "stroke-width":"3","stroke-linejoin":"round","stroke-linecap":"round",
        opacity:past?".38":"1"
      });
    };
    if(!todayOnAxis||nowHour<=first)drawLine(points,false);
    else if(nowHour>=last)drawLine(points,true);
    else{
      const index=Math.floor(nowHour-first),fraction=nowHour-hours[index];
      const middle=[x(index)+fraction*col,yTide(levels[index]+(levels[index+1]-levels[index])*fraction)];
      drawLine(points.slice(0,index+1).concat([middle]),true);
      drawLine([middle].concat(points.slice(index+1)),false);
    }
    for(const [kind,items] of [["満潮",highs],["干潮",lows]]){
      for(const event of items){
        const hh=String(event.time||"").split(":").map(Number),eventHour=hh[0]+hh[1]/60;
        const value=numeric(event.height_cm);
        if(!Number.isFinite(eventHour)||!Number.isFinite(value)||eventHour<first||eventHour>last)continue;
        const eventX=label+(eventHour-first+.5)*col,y=yTide(value);
        const labelY=y<76?y+15:y-18;
        const fill=kind==="満潮"?"#f7bb86":"#f4dc9d";
        compactSvgAdd(svg,"circle",{cx:eventX,cy:y,r:3.8,fill:kind==="満潮"?"#f6aa65":"#f4dc9d",stroke:"#082331","stroke-width":1});
        compactSvgAdd(svg,"text",{x:eventX,y:labelY,"text-anchor":"middle","font-size":"10",fill:fill},kind);
        compactSvgAdd(svg,"text",{x:eventX,y:labelY+10,"text-anchor":"middle","font-size":"8.5",fill:fill},String(event.time));
      }
    }
    // Pulse follows current JST time, interpolated from JMA's hourly astronomical tide.
    // No current marker is plotted outside the 04:00–20:00 displayed interval.
    if(todayOnAxis&&nowHour>=first&&nowHour<=last){
      const index=Math.min(levels.length-2,Math.max(0,Math.floor(nowHour-first)));
      const fraction=nowHour-hours[index],eventX=x(index)+fraction*col;
      const levelNow=levels[index]+(levels[index+1]-levels[index])*fraction;
      const eventY=yTide(levelNow),pillX=Math.max(label+1,Math.min(width-84,eventX-42));
      const pillY=eventY<=80?eventY+13:eventY-36;
      compactSvgAdd(svg,"line",{x1:eventX,x2:eventX,y1:38,y2:bottom,stroke:"#ff6951",opacity:".36","stroke-dasharray":"3 5"});
      compactSvgAdd(svg,"circle",{cx:eventX,cy:eventY,r:11,fill:"#ff4937",class:"tide-now-pulse"});
      compactSvgAdd(svg,"circle",{cx:eventX,cy:eventY,r:5.5,fill:"#f43827",stroke:"#fff","stroke-width":"2.6",class:"tide-now-dot"});
      compactSvgAdd(svg,"rect",{x:pillX,y:pillY,width:84,height:22,rx:4,fill:"#ffdf97"});
      compactSvgAdd(svg,"text",{x:pillX+42,y:pillY+14,"text-anchor":"middle","font-size":"10","font-weight":"700",fill:"#0a2937"},"現在 "+pad(jstNow.hour)+":"+pad(now.getUTCMinutes()));
    }
  }
  if(selected>=0&&selected<slots.length){
    const tx=Math.max(label+2,Math.min(width-125,x(selected)-62));
    const tideText=Number.isFinite(levels[selected])?fmtNumber(levels[selected],0)+"cm":"—";
    const rainText=Number.isFinite(rain[selected])?fmtNumber(rain[selected],1)+"mm":"—";
    compactSvgAdd(svg,"rect",{x:tx,y:5,width:58,height:24,rx:5,fill:"#5bd0e1"});
    compactSvgAdd(svg,"text",{x:tx+29,y:21,"text-anchor":"middle","font-size":"11","font-weight":"700",fill:"#062a37"},tideText);
    compactSvgAdd(svg,"rect",{x:tx+62,y:5,width:62,height:24,rx:5,fill:"#77b8f3"});
    compactSvgAdd(svg,"text",{x:tx+93,y:21,"text-anchor":"middle","font-size":"11","font-weight":"700",fill:"#062a37"},rainText);
    if(Number.isFinite(levels[selected]))compactSvgAdd(svg,"circle",{cx:x(selected),cy:yTide(levels[selected]),r:4.3,fill:"#36d0e5",stroke:"#fff","stroke-width":1.6});
  }
}

// Three views share precisely the same hour/column origin: wave, table, and rain.
const rainScroll=compactTest?root.querySelector("[data-rain-scroll]"):null;
let compactSyncTarget=0;
const compactScrollable=el=>el&&el.clientWidth>0&&el.getClientRects().length>0&&el.scrollWidth-el.clientWidth>.5;
function syncCompactScroll(requested){
  if(!compactTest)return;
  const views=[scroll,chartScroll,rainScroll].filter(compactScrollable);
  if(!views.length)return;
  const maximum=Math.min(...views.map(el=>Math.max(0,el.scrollWidth-el.clientWidth)));
  const safe=Math.max(0,Math.min(Number(requested)||0,maximum));
  compactSyncTarget=safe;
  for(const el of views)if(Math.abs(el.scrollLeft-safe)>.5)el.scrollLeft=safe;
}
if(compactTest){
  for(const el of [scroll,chartScroll,rainScroll].filter(Boolean)){
    el.addEventListener("scroll",()=>{if(compactScrollable(el)&&Math.abs(el.scrollLeft-compactSyncTarget)>.5)syncCompactScroll(el.scrollLeft);},{passive:true});
    el.addEventListener("keydown",event=>{
      if(event.target!==el||!["ArrowLeft","ArrowRight","Home","End"].includes(event.key)||event.altKey||event.ctrlKey||event.metaKey)return;
      const slots=compactSlots();if(!slots.length)return;event.preventDefault();
      const current=compactSelected===null?(compactDay===0?Math.max(0,currentIndex(slots)):0):compactSelected;
      compactSelected=event.key==="Home"?0:event.key==="End"?slots.length-1:Math.max(0,Math.min(slots.length-1,current+(event.key==="ArrowRight"?1:-1)));
      renderGrid();requestAnimationFrame(()=>syncCompactScroll(Math.max(0,(compactSelected-2)*getColWidth())));
    });
  }
  root.querySelectorAll("[data-compact-day]").forEach(b=>b.addEventListener("click",()=>{
    compactDay=Number(b.dataset.compactDay);compactSelected=null;
    syncCompactScroll(0);renderGrid();
  }));
  grid.addEventListener("click",event=>{
    const cell=event.target.closest("[data-compact-index]");if(!cell)return;
    compactSelected=Number(cell.dataset.compactIndex);renderGrid();
  });
  if(rainScroll)rainScroll.addEventListener("click",event=>{
    const bounds=rainScroll.querySelector("[data-rain-chart]").getBoundingClientRect();
    const index=Math.floor((event.clientX-bounds.left-getLabelWidth())/getColWidth());
    if(index>=0&&index<compactSlots().length){compactSelected=index;renderGrid();}
  });
  chart.addEventListener("click",event=>{
    if(event.clientX<chartScroll.getBoundingClientRect().left+getLabelWidth())return;
    const left=event.clientX-chart.getBoundingClientRect().left;
    const index=Math.floor((left-getLabelWidth())/getColWidth());
    if(index>=0&&index<compactSlots().length){compactSelected=index;renderGrid();}
  });
}

function renderGrid(){
  if(compactTest){renderCompactGrid();return;}
  const slots=getSlots(),nowIndex=currentIndex(slots);grid.style.setProperty("--columns",slots.length);grid.replaceChildren();
  const waveName=source.wave_metric_label||"モデル波高";
  const rows=[{label:"時刻",unit:"",render:s=>({main:fmtTime(s),sub:""})},{label:"天気",unit:"",render:s=>{const w=weather(s);return{main:w.icon,sub:w.label,weather:true}}},{label:waveName,unit:"m",render:wave},{label:"周期",unit:"秒",render:period},{label:"風",unit:"m/s",render:wind}];
  const fragment=document.createDocumentFragment();  rows.forEach((row,rowIndex)=>{addCell(fragment,"label",`${escapeHtml(row.label)}${row.unit?`<small>${escapeHtml(row.unit)}</small>`:""}`);slots.forEach((slot,index)=>{const value=row.render(slot),direction=value.direction?`<span class="wind-arrow">${escapeHtml(value.direction)}</span>`:"";addCell(fragment,"value",`${direction}<span${value.weather?` class="weather-icon" aria-hidden="true"`:""}>${escapeHtml(value.main)}</span>${value.sub?`<span class="sub${value.weather?" weather-text":""}">${escapeHtml(value.sub)}</span>`:""}`,index===nowIndex,rowIndex===0&&index===nowIndex)})});
  grid.appendChild(fragment);
  requestAnimationFrame(()=>{if(nowIndex>=0){const col=parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--col"))||96;scroll.scrollLeft=Math.max(0,(nowIndex-1)*col)}});
  renderChart(slots);state.textContent=connectionLabel();
}
function renderChart(slots){renderFixedWaveWind(slots,-1,false);}
function renderObservation(){
  const list=Array.isArray(source.verified_observations)?[...source.verified_observations].sort((a,b)=>String(b.observed_at||"").localeCompare(String(a.observed_at||""))):[];
  if(!observationBox||!list.length){if(observationBox)observationBox.hidden=true;return}
  const latest=list[0],when=latest.observed_at?new Date(latest.observed_at):null;
  const parts=[latest.wave_size_label||"サイズ記録なし"];
  if(latest.wind_direction_label)parts.push(`風 ${latest.wind_direction_label}${Number.isFinite(numeric(latest.wind_speed_ms))?` ${fmt(latest.wind_speed_ms)}m/s`:""}`);  if(Number.isFinite(numeric(latest.source_count)))parts.push(`独立ソース ${latest.source_count}件`);
  const heading=document.createElement("strong");heading.textContent="検証済み実波";
  const detail=document.createElement("span");detail.textContent=`${when&&!Number.isNaN(when.getTime())?when.toLocaleString("ja-JP",{timeZone:"Asia/Tokyo",month:"numeric",day:"numeric",hour:"2-digit",minute:"2-digit"})+" / ":""}${parts.join(" / ")}`;
  observationBox.replaceChildren(heading,detail);observationBox.hidden=false;
}
// 10日間の波・風予報。payload.daily（バックエンド集約済み）を描画するだけで、値の生成・補完はしない。
const dailyRoot=document.querySelector("[data-daily]");
const DAILY_DAYS=10,WEEKDAYS=["日","月","火","水","木","金","土"];
const DIR_LABELS=["北","北東","東","南東","南","南西","西","北西"],DIR_ARROWS=["↑","↗","→","↘","↓","↙","←","↖"];
const finiteOrNull=v=>typeof v==="number"&&Number.isFinite(v)?v:null;
const fixed1=v=>(Math.round(v*10+1e-9)/10).toFixed(1);
function dailyIcon(code){if(code===null)return"—";if(code<=1)return"☀️";if(code===2)return"🌤️";if(code===3)return"☁️";if(code<=48)return"🌫️";if(code<=57)return"🌦️";if(code<=67)return"🌧️";if(code<=77)return"🌨️";if(code<=82)return"🌧️";if(code<=86)return"🌨️";if(code>=95)return"⛈️";return"☁️";}
function dailyTrack(kind,value,max,text){
  if(value===null)return'<div class="daily-track"><span class="daily-val">—</span></div>';
  const pct=max>0?Math.min(100,Math.max(0,100*value/max)):0;
  return`<div class="daily-track"><span class="daily-fill daily-${kind}" style="--daily-fill:${pct.toFixed(1)}%"></span><span class="daily-val">${escapeHtml(text)}</span></div>`;
}
function dailyJudgmentHtml(judgment){
  const status=judgment&&typeof judgment.status==="string"?judgment.status:"pending";
  const label=judgment&&typeof judgment.label==="string"?judgment.label:"検証中";
  const emoji=judgment&&typeof judgment.emoji==="string"?judgment.emoji:"";
  const stars=judgment&&Number.isInteger(judgment.stars)&&judgment.stars>=1&&judgment.stars<=5?judgment.stars:null;
  if(status!=="provisional"||stars===null)return '<span class="daily-judge-label">検証中</span>';
  const starText="★".repeat(stars)+"☆".repeat(5-stars);
  return '<span class="daily-judge-label">'+(emoji?escapeHtml(emoji)+" ":"")+escapeHtml(label)+'</span><span class="daily-stars" aria-label="'+stars+'つ星">'+starText+'</span>';
}
function renderDaily(){
  if(!dailyRoot)return;
  const body=dailyRoot.querySelector("[data-daily-body]"),updated=dailyRoot.querySelector("[data-daily-updated]");
  const daily=source.daily&&typeof source.daily==="object"?source.daily:null;
  const rows=daily&&Array.isArray(daily.rows)?daily.rows.slice(0,DAILY_DAYS):[];
  if(!rows.length){body.innerHTML='<tr><td colspan="6" class="daily-empty">データ取得不可</td></tr>';updated.textContent="データ取得不可";return}
  const today=dateKey(new Date());
  const view=rows.map(r=>({date:String(r.date||""),weekday:Number.isInteger(r.weekday)&&r.weekday>=0&&r.weekday<=6?r.weekday:null,min:finiteOrNull(r.model_wave_height_min_m),max:finiteOrNull(r.model_wave_height_max_m),wind:finiteOrNull(r.wind_speed_mean_ms),label:typeof r.wind_direction_label==="string"?r.wind_direction_label:null,code:Number.isInteger(r.weather_code)?r.weather_code:null,weather:typeof r.weather_label==="string"?r.weather_label:"",judgment:r.judgment&&typeof r.judgment==="object"?r.judgment:{status:"pending",label:"検証中",emoji:null,stars:null}}));
  const maxWave=Math.max(0,...view.map(r=>r.max??0)),maxWind=Math.max(0,...view.map(r=>r.wind??0));
  body.innerHTML=view.map(r=>{
    const m=/^(\d{4})-(\d{2})-(\d{2})$/.exec(r.date),dateText=m?`${parseInt(m[2],10)}/${parseInt(m[3],10)}`:"—";
    const week=r.weekday===null?"":`(${WEEKDAYS[r.weekday]})`,weekCls=r.weekday===6?"daily-sat":r.weekday===0?"daily-sun":"";
    const wave=r.min!==null&&r.max!==null?`${fixed1(r.min)}-${fixed1(r.max)}m`:"—";
    const wind=r.wind!==null?`${fixed1(r.wind)}m/s`:"—",sector=r.label===null?-1:DIR_LABELS.indexOf(r.label);
    const dir=sector<0?"—":`<span class="daily-arrow" aria-hidden="true">${DIR_ARROWS[sector]}</span>${escapeHtml(r.label)}`;
    const isToday=r.date===today;
    return`<tr${isToday?' class="is-today" aria-current="date"':""}><td class="daily-date">${dateText} <span class="${weekCls}">${week}</span></td>`+
      `<td class="daily-weather"${r.weather?` title="${escapeHtml(r.weather)}" aria-label="${escapeHtml(r.weather)}"`:' aria-label="天気データなし"'}>${dailyIcon(r.code)}</td>`+
      `<td>${dailyTrack("wave",r.max===null||r.min===null?null:r.max,maxWave,wave)}</td>`+
      `<td>${dailyTrack("wind",r.wind,maxWind,wind)}</td>`+
      `<td><span class="daily-dir">${dir}</span></td>`+
      `<td><span class="daily-judgment">${dailyJudgmentHtml(r.judgment)}</span></td></tr>`;
  }).join("");
  const stamp=daily.source_generated_at?new Date(daily.source_generated_at):null;
  const stale=!view.some(r=>r.date===today);
  updated.textContent=(stamp&&!Number.isNaN(stamp.getTime())?`更新：${stamp.toLocaleString("ja-JP",{timeZone:"Asia/Tokyo",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit"})} JST`:"更新時刻不明")+(stale?"（データ更新が遅れています。今日の行が含まれていません）":"");
  updated.classList.toggle("is-stale",stale);
  if(source.spot?.name){const spotLabel=dailyRoot.querySelector("[data-daily-spot]");if(spotLabel)spotLabel.textContent=source.spot.name;dailyRoot.querySelector("table")?.setAttribute("aria-label",`${source.spot.name} 10日間の波と風の予報`)}
}
function selectMode(){title.textContent="波・風";renderGrid()}
panel.setAttribute("aria-busy","true");
selectMode();
state.textContent="読み込み中";
loadSource().then(data=>{
  source=window.KANTO_FORECAST_DATA||data||{};
  if(waveLabel)waveLabel.textContent="波高(m)";
  renderObservation();
  const spotName=document.querySelector("[data-spot-name]");if(spotName&&source.spot?.name)spotName.textContent=source.spot.name;
  panel.setAttribute("aria-busy","false");
  selectMode();renderDaily();
  function applySource(next){
    if(!next||typeof next!=="object"||source===next)return;
    source=next;
    if(waveLabel)waveLabel.textContent="波高(m)";
    compactPreserveScroll=true;
    try{renderObservation();renderGrid();renderDaily();}finally{compactPreserveScroll=false;}
  }
  window.ksHourlySourceChanged=applySource;
  applySource(window.KANTO_FORECAST_DATA);
  // Keep the pulsing current-time marker aligned to the clock without a page reload.
  let lastReload=Date.now(),reloading=false;
  async function refreshData(){
    if(reloading||typeof window.ksRefreshHourlyForecast!=="function")return;
    reloading=true;
    try{
      const next=await window.ksRefreshHourlyForecast();
      if(next&&typeof next==="object"){applySource(next);lastReload=Date.now();}
    }catch(e){console.warn("Hourly refresh failed",e);}
    finally{reloading=false;}
  }
  if(compactTest)compactClockDate=dateKey(new Date());setInterval(()=>{
    const nowDate=dateKey(new Date());
    const changed=compactClockDate!==null&&compactClockDate!==nowDate;
    compactClockDate=nowDate;
    if(changed)compactSelected=null;
    if(changed||Date.now()-lastReload>=15*60000)void refreshData();
    if(compactDay!==0&&!changed)return;
    compactPreserveScroll=!changed;
    try{renderGrid();}finally{compactPreserveScroll=false;}
  },60000);
  document.addEventListener("visibilitychange",()=>{if(!document.hidden&&(dateKey(new Date())!==compactClockDate||Date.now()-lastReload>=15*60000))void refreshData();});
});
})();