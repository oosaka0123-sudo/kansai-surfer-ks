/* Copied from the existing ks10 section: isonoura.html and eight other spot pages. Keep in sync; not the current ranking calculation. */
const SPOTS=[{"id":"isonoura","name":"磯ノ浦","cfg":{"LAT":34.18,"LNG":135.05,"OFFSHORE_START":340,"OFFSHORE_END":60,"SWELL_BEST_MIN":150,"SWELL_BEST_MAX":240,"ONSHORE_BOOST":true,"WIND_TOLERANCE":1.3}},{"id":"kounohama","name":"国府の浜","cfg":{"LAT":34.34,"LNG":136.92,"OFFSHORE_START":240,"OFFSHORE_END":300,"SWELL_BEST_MIN":60,"SWELL_BEST_MAX":150}},{"id":"ikumi","name":"生見","cfg":{"LAT":33.5,"LNG":134.3,"OFFSHORE_START":240,"OFFSHORE_END":300,"SWELL_BEST_MIN":60,"SWELL_BEST_MAX":150}},{"id":"komatsu","name":"小松海岸","cfg":{"LAT":34.095,"LNG":134.601,"OFFSHORE_START":270,"OFFSHORE_END":340,"SWELL_BEST_MIN":90,"SWELL_BEST_MAX":135}},{"id":"irago","name":"伊良湖ロングビーチ","cfg":{"LAT":34.61329,"LNG":137.213273,"OFFSHORE_START":320,"OFFSHORE_END":50,"SWELL_BEST_MIN":120,"SWELL_BEST_MAX":200}},{"id":"shizunami","name":"静波","cfg":{"LAT":34.726,"LNG":138.218,"OFFSHORE_START":280,"OFFSHORE_END":60,"SWELL_BEST_MIN":90,"SWELL_BEST_MAX":200}},{"id":"hamadutu","name":"浜詰","cfg":{"LAT":35.6652,"LNG":134.966082,"OFFSHORE_START":120,"OFFSHORE_END":200,"SWELL_BEST_MIN":280,"SWELL_BEST_MAX":360}},{"id":"takahama","name":"高浜","cfg":{"LAT":35.49133,"LNG":135.55782,"OFFSHORE_START":120,"OFFSHORE_END":200,"SWELL_BEST_MIN":270,"SWELL_BEST_MAX":360}},{"id":"hakuto","name":"白兎","cfg":{"LAT":35.52737,"LNG":134.11674,"OFFSHORE_START":120,"OFFSHORE_END":200,"SWELL_BEST_MIN":270,"SWELL_BEST_MAX":360}}];
function beachCalculator(SPOT_CONFIG){
function getSpotConfig(){
        try { if (typeof SPOT_CONFIG !== 'undefined') return SPOT_CONFIG; } catch(e) {}
        return null;
      }

    function isOffshore(deg) {
        const cfg = getSpotConfig(); if (!cfg || deg == null || isNaN(deg)) return false;
        const start = cfg.OFFSHORE_START, end = cfg.OFFSHORE_END;
        if (start > end) return deg >= start || deg <= end;
        return deg >= start && deg <= end;
      }

    function isOnshore(deg) {
        const cfg = getSpotConfig(); if (!cfg || deg == null || isNaN(deg)) return false;
        const start = cfg.OFFSHORE_START, end = cfg.OFFSHORE_END;
        let offshoreCenter = start > end ? ((start + end + 360) / 2) % 360 : (start + end) / 2;
        const onshoreCenter = (offshoreCenter + 180) % 360;
        let diff = Math.abs(deg - onshoreCenter); if (diff > 180) diff = 360 - diff;
        return diff <= 60;
      }

    function swellDirScore(dir) {
        const cfg = getSpotConfig(); if (!cfg || dir == null) return 0.7;
        const min = cfg.SWELL_BEST_MIN, max = cfg.SWELL_BEST_MAX;
        if (dir >= min && dir <= max) return 1.0;
        if (dir >= min - 30 && dir <= max + 30) return 0.7;
        return 0.4;
      }

    function calcScore(h, p, ws, wd, sd) {
        const cfg = getSpotConfig();
        if (h == null || h < 0.2) return 0.5;
        if (h < 0.3) return Math.min(1.5, h * 4);
        let sizeScore;
        if (h < 0.4) sizeScore = 1.5;
        else if (h < 0.6) sizeScore = 2.5;
        else if (h < 1.0) sizeScore = 4.0;
        else if (h < 1.5) sizeScore = 5.0;
        else if (h < 2.0) sizeScore = 4.5;
        else if (h < 2.5) sizeScore = 3.5;
        else sizeScore = 2.5;
        let periodScore = 1.0;
        if (p != null) {
          if (p < 5) periodScore = 0.3;
          else if (p < 7) periodScore = 0.8;
          else if (p < 9) periodScore = 1.3;
          else if (p < 11) periodScore = 1.7;
          else periodScore = 2.0;
        }
        let windMult; const ws_ = ws != null ? ws : 5;
        const windTol = (cfg && cfg.WIND_TOLERANCE) ? cfg.WIND_TOLERANCE : 1.0;
        const onshoreBoost = (cfg && cfg.ONSHORE_BOOST) ? 1.0 : 0;
        if (ws_ < 1.5) windMult = 1.0;
        else if (isOffshore(wd)) {
          if (ws_ < 4 * windTol) windMult = 1.0;
          else if (ws_ < 7 * windTol) windMult = 0.95;
          else if (ws_ < 10 * windTol) windMult = 0.85;
          else windMult = 0.7;
        } else if (isOnshore(wd)) {
          if (ws_ < 3 * windTol) windMult = 0.85 + 0.1 * onshoreBoost;
          else if (ws_ < 5 * windTol) windMult = 0.65 + 0.15 * onshoreBoost;
          else if (ws_ < 8 * windTol) windMult = 0.5 + 0.1 * onshoreBoost;
          else windMult = 0.35 + 0.1 * onshoreBoost;
        } else {
          if (ws_ < 3 * windTol) windMult = 0.95;
          else if (ws_ < 6 * windTol) windMult = 0.85;
          else if (ws_ < 9 * windTol) windMult = 0.7;
          else windMult = 0.55;
        }
        let periodBonus = 0;
        if (cfg && cfg.ONSHORE_BOOST && p != null && p >= 5 && p < 8) periodBonus = 0.5;
        return Math.min(10, Math.max(0, (sizeScore + periodScore + periodBonus) * windMult * swellDirScore(sd)));
      }

    function scoreToStars(score) {
        let stars = 1; if (score >= 2.5) stars = 2; if (score >= 4.0) stars = 3; if (score >= 5.5) stars = 4; if (score >= 7.0) stars = 5;
        return '★'.repeat(stars) + '☆'.repeat(5 - stars);
      }

    function getVerdict(score, waveH) {
        if (waveH == null) return { emoji: '❓', text: 'データ取得中', action: 'action-meh' };
        if (waveH < 0.25) return { emoji: '😴', text: '諦めよ', action: 'action-no' };
        if (score >= 7.0) return { emoji: '🔥', text: '完全GO', action: 'action-go' };
        if (score >= 5.5) return { emoji: '✨', text: '行くべし', action: 'action-go' };
        if (score >= 4.0) return { emoji: '👍', text: 'アリ', action: 'action-ok' };
        if (score >= 2.5) return { emoji: '🤔', text: '微妙', action: 'action-meh' };
        return { emoji: '😴', text: '諦めよ', action: 'action-no' };
      }
    function finite(v){return typeof v==='number'&&Number.isFinite(v)?v:null;}
    function dateJST(){return new Date(Date.now()+9*3600000).toISOString().slice(0,10);}
    function plusDate(date,n){var d=new Date(date+'T00:00:00Z');d.setUTCDate(d.getUTCDate()+n);return d.toISOString().slice(0,10);}
    function dateLabel(date){var d=new Date(date+'T00:00:00Z'),w=d.getUTCDay(),week='('+days[w]+')';return {text:(d.getUTCMonth()+1)+'/'+d.getUTCDate(),week:week,cls:w===6?'ks10-sat':w===0?'ks10-sun':''};}
    function icon(code){if(code===null)return '—';if(code===0)return '☀️';if(code<=2)return '🌤️';if(code===3)return '☁️';if(code<=48)return '🌫️';if(code<=57)return '🌦️';if(code<=67)return '🌧️';if(code<=77)return '🌨️';if(code<=82)return '🌧️';if(code<=86)return '🌨️';if(code>=95)return '⛈️';return '☁️';}
    function dailyMap(x){var out=new Map(),d=x&&x.daily;if(d&&Array.isArray(d.time))d.time.forEach(function(t,i){out.set(t,i);});return out;}
    function hourlyMap(x){var m=new Map(),h=x&&x.hourly;if(!h||!Array.isArray(h.time))return m;h.time.forEach(function(t,i){if(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(t))m.set(t,i);});return m;}
    function rowsOf(marine,weather){
      var m=marine&&marine.hourly||{},w=weather&&weather.hourly||{},mi=hourlyMap(marine),wi=hourlyMap(weather),start=dateJST(),rows=[];
      for(var d=0;d<10;d++){
        var date=plusDate(start,d),waves=[],winds=[],scores=[],scoreWaves=[],sumX=0,sumY=0,angleWeight=0,weatherAt11=null;
        for(var hour=5;hour<=17;hour++){
          var time=date+'T'+String(hour).padStart(2,'0')+':00',a=mi.get(time),b=wi.get(time);
          var height=null,period=null,waveDir=null,windSpeed=null,windDir=null;
          if(a!==undefined){
            var beach=window.ksIsonouraBeachWave.estimate(m,a);
            height=beach.height; period=beach.period; waveDir=beach.direction;
            if(height!==null)waves.push(height);
          }
          if(b!==undefined){
            windSpeed=finite(w.wind_speed_10m&&w.wind_speed_10m[b]);
            windDir=finite(w.wind_direction_10m&&w.wind_direction_10m[b]);
            if(windSpeed!==null&&windSpeed>=0)winds.push(windSpeed);
            if(windSpeed!==null&&windSpeed>=0&&windDir!==null){
              var rad=windDir*Math.PI/180;sumX+=Math.sin(rad)*windSpeed;sumY+=Math.cos(rad)*windSpeed;angleWeight+=windSpeed;
            }
            if(hour===11)weatherAt11=finite(w.weather_code&&w.weather_code[b]);
          }
          if(height!==null&&(height===0||(period!==null&&waveDir!==null))&&windSpeed!==null&&windSpeed>=0&&windDir!==null){
            scores.push(calcScore(height,period,windSpeed,windDir,waveDir));scoreWaves.push(height);
          }
        }
        var waveMin=waves.length?Math.min.apply(null,waves):null,waveMax=waves.length?Math.max.apply(null,waves):null;
        var speed=winds.length?winds.reduce(function(s,v){return s+v;},0)/winds.length:null;
        var direction=angleWeight>0&&Math.hypot(sumX,sumY)>0.01?(Math.atan2(sumX,sumY)*180/Math.PI+360)%360:null;
        var judgment=null;
        if(scores.length>=7){
          scores.sort(function(a,b){return a-b;});
          var n=scores.length,score=n%2?scores[(n-1)/2]:(scores[n/2-1]+scores[n/2])/2;
          var sortedWaves=scoreWaves.slice().sort(function(a,b){return a-b;});
          var wn=sortedWaves.length;
      var medianWave=wn%2?sortedWaves[(wn-1)/2]:(sortedWaves[wn/2-1]+sortedWaves[wn/2])/2;
      // Match the existing flat-wave verdict to the daily star rating.
      if(medianWave<0.25)score=Math.min(score,2.49);
          judgment={result:getVerdict(score,medianWave),stars:scoreToStars(score),score:score};
        }
        rows.push({date:date,min:waveMin,max:waveMax,speed:speed,dir:direction,code:weatherAt11,judgment:judgment});
      }
      return rows;
    }
    
return {rowsOf,icon};
}
function offshoreCalculator(SPOT_CONFIG){
function getSpotConfig(){
        try { if (typeof SPOT_CONFIG !== 'undefined') return SPOT_CONFIG; } catch(e) {}
        return null;
      }
    
    function isOffshore(deg) {
        const cfg = getSpotConfig(); if (!cfg || deg == null || isNaN(deg)) return false;
        const start = cfg.OFFSHORE_START, end = cfg.OFFSHORE_END;
        if (start > end) return deg >= start || deg <= end;
        return deg >= start && deg <= end;
      }
    
    function isOnshore(deg) {
        const cfg = getSpotConfig(); if (!cfg || deg == null || isNaN(deg)) return false;
        const start = cfg.OFFSHORE_START, end = cfg.OFFSHORE_END;
        let offshoreCenter = start > end ? ((start + end + 360) / 2) % 360 : (start + end) / 2;
        const onshoreCenter = (offshoreCenter + 180) % 360;
        let diff = Math.abs(deg - onshoreCenter); if (diff > 180) diff = 360 - diff;
        return diff <= 60;
      }
    
    function swellDirScore(dir) {
        const cfg = getSpotConfig(); if (!cfg || dir == null) return 0.7;
        const min = cfg.SWELL_BEST_MIN, max = cfg.SWELL_BEST_MAX;
        if (dir >= min && dir <= max) return 1.0;
        if (dir >= min - 30 && dir <= max + 30) return 0.7;
        return 0.4;
      }
    
    function calcScore(h, p, ws, wd, sd) {
        const cfg = getSpotConfig();
        if (h == null || h < 0.2) return 0.5;
        if (h < 0.3) return Math.min(1.5, h * 4);
        let sizeScore;
        if (h < 0.4) sizeScore = 1.5;
        else if (h < 0.6) sizeScore = 2.5;
        else if (h < 1.0) sizeScore = 4.0;
        else if (h < 1.5) sizeScore = 5.0;
        else if (h < 2.0) sizeScore = 4.5;
        else if (h < 2.5) sizeScore = 3.5;
        else sizeScore = 2.5;
        let periodScore = 1.0;
        if (p != null) {
          if (p < 5) periodScore = 0.3;
          else if (p < 7) periodScore = 0.8;
          else if (p < 9) periodScore = 1.3;
          else if (p < 11) periodScore = 1.7;
          else periodScore = 2.0;
        }
        let windMult; const ws_ = ws != null ? ws : 5;
        const windTol = (cfg && cfg.WIND_TOLERANCE) ? cfg.WIND_TOLERANCE : 1.0;
        const onshoreBoost = (cfg && cfg.ONSHORE_BOOST) ? 1.0 : 0;
        if (ws_ < 1.5) windMult = 1.0;
        else if (isOffshore(wd)) {
          if (ws_ < 4 * windTol) windMult = 1.0;
          else if (ws_ < 7 * windTol) windMult = 0.95;
          else if (ws_ < 10 * windTol) windMult = 0.85;
          else windMult = 0.7;
        } else if (isOnshore(wd)) {
          if (ws_ < 3 * windTol) windMult = 0.85 + 0.1 * onshoreBoost;
          else if (ws_ < 5 * windTol) windMult = 0.65 + 0.15 * onshoreBoost;
          else if (ws_ < 8 * windTol) windMult = 0.5 + 0.1 * onshoreBoost;
          else windMult = 0.35 + 0.1 * onshoreBoost;
        } else {
          if (ws_ < 3 * windTol) windMult = 0.95;
          else if (ws_ < 6 * windTol) windMult = 0.85;
          else if (ws_ < 9 * windTol) windMult = 0.7;
          else windMult = 0.55;
        }
        let periodBonus = 0;
        if (cfg && cfg.ONSHORE_BOOST && p != null && p >= 5 && p < 8) periodBonus = 0.5;
        return Math.min(10, Math.max(0, (sizeScore + periodScore + periodBonus) * windMult * swellDirScore(sd)));
      }
    
    function scoreToStars(score) {
        let stars = 1; if (score >= 2.5) stars = 2; if (score >= 4.0) stars = 3; if (score >= 5.5) stars = 4; if (score >= 7.0) stars = 5;
        return '★'.repeat(stars) + '☆'.repeat(5 - stars);
      }
    
    function getVerdict(score, waveH) {
        if (waveH == null) return { emoji: '❓', text: 'データ取得中', action: 'action-meh' };
        if (waveH < 0.25) return { emoji: '😴', text: '諦めよ', action: 'action-no' };
        if (score >= 7.0) return { emoji: '🔥', text: '完全GO', action: 'action-go' };
        if (score >= 5.5) return { emoji: '✨', text: '行くべし', action: 'action-go' };
        if (score >= 4.0) return { emoji: '👍', text: 'アリ', action: 'action-ok' };
        if (score >= 2.5) return { emoji: '🤔', text: '微妙', action: 'action-meh' };
        return { emoji: '😴', text: '諦めよ', action: 'action-no' };
      }
    function finite(v){return typeof v==='number'&&Number.isFinite(v)?v:null;}
    function dateJST(){return new Date(Date.now()+9*3600000).toISOString().slice(0,10);}
    function plusDate(date,n){var d=new Date(date+'T00:00:00Z');d.setUTCDate(d.getUTCDate()+n);return d.toISOString().slice(0,10);}
    function dateLabel(date){var d=new Date(date+'T00:00:00Z'),w=d.getUTCDay(),week='('+days[w]+')';return {text:(d.getUTCMonth()+1)+'/'+d.getUTCDate(),week:week,cls:w===6?'ks10-sat':w===0?'ks10-sun':''};}
    function icon(code){if(code===null)return '—';if(code===0)return '☀️';if(code<=2)return '🌤️';if(code===3)return '☁️';if(code<=48)return '🌫️';if(code<=57)return '🌦️';if(code<=67)return '🌧️';if(code<=77)return '🌨️';if(code<=82)return '🌧️';if(code<=86)return '🌨️';if(code>=95)return '⛈️';return '☁️';}
    function dailyMap(x){var out=new Map(),d=x&&x.daily;if(d&&Array.isArray(d.time))d.time.forEach(function(t,i){out.set(t,i);});return out;}
    function hourlyMap(x){var m=new Map(),h=x&&x.hourly;if(!h||!Array.isArray(h.time))return m;h.time.forEach(function(t,i){if(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(t))m.set(t,i);});return m;}
    function rowsOf(marine,weather){
  var m=marine&&marine.hourly||{},w=weather&&weather.hourly||{},mi=hourlyMap(marine),wi=hourlyMap(weather),start=dateJST(),rows=[];
  for(var d=0;d<10;d++){
    var date=plusDate(start,d),waves=[],winds=[],scores=[],scoredWaves=[],sumX=0,sumY=0,weight=0,weatherAt11=null;
    for(var hour=5;hour<=17;hour++){
      var stamp=date+'T'+String(hour).padStart(2,'0')+':00',a=mi.get(stamp),b=wi.get(stamp);
      var wave=null,period=null,waveDir=null,wind=null,windDir=null;
      if(a!==undefined){
        wave=finite(m.wave_height&&m.wave_height[a]);
        if(wave!==null&&wave>=0)waves.push(wave);
        period=finite(m.wave_period&&m.wave_period[a]);
        waveDir=finite(m.wave_direction&&m.wave_direction[a]);
      }
      if(b!==undefined){
        wind=finite(w.wind_speed_10m&&w.wind_speed_10m[b]);
        windDir=finite(w.wind_direction_10m&&w.wind_direction_10m[b]);
        if(wind!==null&&wind>=0)winds.push(wind);
        if(wind!==null&&wind>=0&&windDir!==null){var rad=windDir*Math.PI/180;sumX+=Math.sin(rad)*wind;sumY+=Math.cos(rad)*wind;weight+=wind;}
        if(hour===11)weatherAt11=finite(w.weather_code&&w.weather_code[b]);
      }
      // Total ocean wave height is paired only with same-hour total wave period/direction and wind.
      if(wave!==null&&wave>=0&&(wave===0||(period!==null&&waveDir!==null))&&wind!==null&&wind>=0&&windDir!==null){
        scores.push(calcScore(wave,period,wind,windDir,waveDir));scoredWaves.push(wave);
      }
    }
    var waveMin=waves.length?Math.min.apply(null,waves):null,waveMax=waves.length?Math.max.apply(null,waves):null;
    var speed=winds.length?winds.reduce(function(s,v){return s+v;},0)/winds.length:null;
    var direction=weight>0&&Math.hypot(sumX,sumY)>0.01?(Math.atan2(sumX,sumY)*180/Math.PI+360)%360:null;
    var judgment=null;
    if(scores.length>=7){
      scores.sort(function(a,b){return a-b;});
      var n=scores.length,score=n%2?scores[(n-1)/2]:(scores[n/2-1]+scores[n/2])/2;
      scoredWaves.sort(function(a,b){return a-b;});
      var wn=scoredWaves.length;
      var representativeWave=wn%2?scoredWaves[(wn-1)/2]:(scoredWaves[wn/2-1]+scoredWaves[wn/2])/2;
      // Match the existing flat-wave verdict to the daily star rating.
      if(representativeWave<0.25)score=Math.min(score,2.49);
      judgment={result:getVerdict(score,representativeWave),stars:scoreToStars(score),score:score};
    }
    rows.push({date:date,min:waveMin,max:waveMax,speed:speed,dir:direction,code:weatherAt11,judgment:judgment});
  }
  return rows;
}
        
return {rowsOf,icon};
}

const D=document, $=id=>D.getElementById(id), days=['日','月','火','水','木','金','土'], dirs=['北','北東','東','南東','南','南西','西','北西'], arrows=['↓','↙','←','↖','↑','↗','→','↘'];
const dateKeys=()=>Array.from({length:10},(_,i)=>new Date(Date.now()+9*3600000+i*86400000).toISOString().slice(0,10));
const dayLabel=s=>{let d=new Date(s+'T00:00:00Z');return (d.getUTCMonth()+1)+'/'+d.getUTCDate()+' ('+days[d.getUTCDay()]+')'};
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const valid=x=>typeof x==='number'&&Number.isFinite(x)&&x>=0;
const records=new Map(); let dates=dateKeys(), chosen=0, mode='day', busy=false;
function track(value,limit,kind,label){if(!valid(value)||label==='—')return '<span class="empty">—</span>';return '<div class="track"><i class="'+(value>limit?'over':kind)+'" style="width:'+Math.min(100,value/limit*100).toFixed(1)+'%"></i><b>'+esc(label)+'</b></div>'}
function comparisonWaveLimit(){
 return Math.min(3,Math.max(2,...SPOTS.flatMap(s=>dates.map(d=>getRow(s,d)?.max).filter(valid))));
}
function waveText(r){return r&&valid(r.min)&&valid(r.max)?r.min.toFixed(1)+'–'+r.max.toFixed(1):'—'}
function windText(r){return r&&valid(r.speed)?r.speed.toFixed(1):'—'}
function judgment(r){let j=r?.judgment;if(!j)return '<span class="empty">—</span>';return '<span class="verdict '+esc(j.result.action)+'">'+esc(j.result.text)+'</span><span class="stars" aria-label="'+(j.stars.match(/★/g)||[]).length+'">'+esc(j.stars)+'</span>'}
function getRow(spot,date){return records.get(spot.id)?.rows?.find(r=>r.date===date)}
function spotLink(s){return '<a href="/'+s.id+'.html#ks10-forecast">'+esc(s.name)+'</a>'+(s.id==='isonoura'?'<small class="beach">ビーチ推定</small>':'')}
function direction(r){let i=valid(r?.dir)?Math.round(r.dir/45)%8:-1;return i<0?'—':arrows[i]+dirs[i]}
function draw(){
 $('day').setAttribute('aria-pressed',String(mode==='day'));$('all').setAttribute('aria-pressed',String(mode==='all'));
 $('dates').hidden=mode!=='day';$('options').hidden=mode!=='day';
 const dateScroll=$('dates').scrollLeft; const dateMarkup=dates.map((d,i)=>'<button type="button" data-index="'+i+'" aria-pressed="'+(i===chosen)+'" class="'+(new Date(d+'T00:00:00Z').getUTCDay()===0?'sun':new Date(d+'T00:00:00Z').getUTCDay()===6?'sat':'')+'">'+dayLabel(d)+(i===0?'<small>今日</small>':i===1?'<small>明日</small>':'')+'</button>').join('');
 if($('dates').innerHTML!==dateMarkup){$('dates').innerHTML=dateMarkup;$('dates').scrollLeft=dateScroll;}
 $('date-title').textContent=mode==='day'?dayLabel(dates[chosen])+' の波予報':'10日間の予報一覧';
 $('table-wrap').classList.toggle('matrix',mode==='all');
 let list=SPOTS.slice();
 if(mode==='day'){
  const date=dates[chosen],maxWave=comparisonWaveLimit();
  if($('sort').value==='rating')list.sort((a,b)=>(getRow(b,date)?.judgment?.score??-1)-(getRow(a,date)?.judgment?.score??-1));
  $('forecast').innerHTML='<thead><tr><th scope="col">ポイント</th><th scope="col">天気</th><th scope="col">波高<br>(m)<small class="scale-note">MAX '+maxWave.toFixed(1)+'</small></th><th scope="col">風速<br>(m/s)<small class="scale-note">MAX 10</small></th><th scope="col">風向</th><th scope="col">判定</th></tr></thead><tbody>'+list.map(s=>{let r=getRow(s,date);return '<tr><th scope="row">'+spotLink(s)+'</th><td>'+esc(r?offshoreCalculator(s.cfg).icon(r.code):'—')+'</td><td>'+track(r?.max,maxWave,'wave',waveText(r))+'</td><td>'+track(r?.speed,10,'wind',windText(r))+'</td><td>'+direction(r)+'</td><td>'+judgment(r)+'</td></tr>'}).join('')+'</tbody>';
 }else{
  $('forecast').innerHTML='<thead><tr><th scope="col">ポイント</th>'+dates.map(d=>'<th scope="col">'+dayLabel(d)+'</th>').join('')+'</tr></thead><tbody>'+list.map(s=>'<tr><th scope="row">'+spotLink(s)+'</th>'+dates.map(d=>{let r=getRow(s,d);return '<td class="matrix-cell '+esc(r?.judgment?.result.action||'')+'">'+judgment(r)+'<small>'+waveText(r)+(waveText(r)==='—'?'':'m')+'</small><small class="wind-text">'+windText(r)+(windText(r)==='—'?'':'m/s')+'</small></td>'}).join('')+'</tr>').join('')+'</tbody>';
 }
 $('source-detail').innerHTML=SPOTS.map(s=>'<li>'+esc(s.name)+'：'+esc(records.get(s.id)?.status||'取得中')+'</li>').join('');
 const count=SPOTS.filter(s=>records.get(s.id)?.rows?.some(r=>valid(r.max)||valid(r.speed))).length;
 const complete=SPOTS.reduce((n,s)=>n+dates.filter(d=>{let r=getRow(s,d);return valid(r?.min)&&valid(r?.max)&&valid(r?.speed)&&r?.judgment}).length,0);
 $('status').textContent=(busy?'更新中：':'取得済：')+count+'/9地点 ｜ 波・風・判定 '+complete+'/90日分'+(busy?'（長期予報を順次取得）':' ｜ 欠損は「—」');
}
function calculate(s,m,w){return (s.id==='isonoura'?beachCalculator:offshoreCalculator)(s.cfg).rowsOf(m,w)}
function parseStamp(stamp){if(typeof stamp!=='string')return NaN;let t=stamp.replace(' ','T');return Date.parse(/(?:Z|[+-]\d{2}:\d{2})$/i.test(t)?t:t+'+09:00')}
function usable(obj,field){let h=obj?.hourly;return Array.isArray(h?.time)&&Array.isArray(h[field])&&h.time.some((t,i)=>typeof t==='string'&&dates.includes(t.slice(0,10))&&valid(h[field][i]))}
async function json(url,ms=12000){let ctrl=new AbortController(),timer=setTimeout(()=>ctrl.abort(),ms);try{let r=await fetch(url,{cache:'no-store',signal:ctrl.signal});if(!r.ok)throw Error('HTTP '+r.status);return await r.json()}finally{clearTimeout(timer)}}
function covers(candidate,saved,fields){let sh=saved?.hourly,ch=candidate?.hourly;if(!sh?.time)return true;if(!ch?.time)return false;let map=new Map(ch.time.map((t,i)=>[t,i]));return sh.time.every((t,i)=>typeof t!=='string'||!dates.includes(t.slice(0,10))||Number(t.slice(11,13))<5||Number(t.slice(11,13))>17||fields.every(f=>!valid(sh[f]?.[i])||valid(ch[f]?.[map.get(t)])))}
// Match each existing individual page's forecast coordinates; Takahama has a separate marine cell.
const CACHE_MS=30*60*1000;
function forecastUrls(s){
 const coord=(lat,lng)=>'latitude='+lat+'&longitude='+lng+'&timezone=Asia%2FTokyo&forecast_days=10';
 const weatherCoords=coord(s.cfg.LAT,s.cfg.LNG),marineCoords=s.id==='takahama'?coord(35.65,135.45):weatherCoords;
 const marineFields=['wave_height','wave_period','wave_direction'].concat(s.id==='isonoura'?['swell_wave_height','swell_wave_period','swell_wave_direction']:[]);
 const weatherFields=['weather_code','wind_speed_10m','wind_direction_10m'];
 return {marineFields,weatherFields,marine:'https://marine-api.open-meteo.com/v1/marine?'+marineCoords+'&hourly='+marineFields.join(','),weather:'https://api.open-meteo.com/v1/forecast?'+weatherCoords+'&hourly='+weatherFields.join(',')+'&wind_speed_unit=ms'};
}
function cacheKey(s){return 'ks10-v2:'+s.id+':'+dates[0]}
function readLong(s){try{let c=JSON.parse(sessionStorage.getItem(cacheKey(s))||'null');return c&&Number.isFinite(c.at)&&Date.now()-c.at>=0&&Date.now()-c.at<CACHE_MS?c:null}catch{return null}}
function writeLong(s,c){try{sessionStorage.setItem(cacheKey(s),JSON.stringify(c))}catch{}}
function accepted(c,pair,urls){return c&&usable(c.marine,'wave_height')&&usable(c.weather,'wind_speed_10m')&&usable(c.weather,'wind_direction_10m')&&covers(c.marine,pair?.marine,urls.marineFields)&&covers(c.weather,pair?.weather,urls.weatherFields)}
async function saved(s){
 let pair=null,status='サイト保存予報なし／期限切れ';
 try{
  let a=await json('/data/spot_'+s.id+'.json?ks10_cache='+Date.now(),6500),at=parseStamp(a.updated_at),age=Date.now()-at;
  if(a.spot===s.id&&Number.isFinite(age)&&age>=-300000&&age<86400000&&(usable(a.marine,'wave_height')||usable(a.weather,'wind_speed_10m'))){
   pair={marine:a.marine,weather:a.weather,at};status='サイト保存予報 '+a.updated_at+' JST';
  }
 }catch(e){status='サイト保存予報の取得不可'}
 const rows=calculate(s,pair?.marine,pair?.weather);records.set(s.id,{rows,status,pair});draw();
}
async function extend(s,force){
 const rec=records.get(s.id)||{},pair=rec.pair,urls=forecastUrls(s),cached=readLong(s);
 let candidate=null;
 if(!force&&cached&&(!pair||cached.at>=pair.at)&&accepted(cached,pair,urls))candidate=cached;
 if(!candidate){
  const [m,w]=await Promise.allSettled([json(urls.marine),json(urls.weather)]);
  const c={marine:m.status==='fulfilled'?m.value:null,weather:w.status==='fulfilled'?w.value:null,at:Date.now()};
  if(accepted(c,pair,urls)&&(!cached||!accepted(cached,pair,urls)||accepted(c,cached,urls))){candidate=c;writeLong(s,c)}
  else if(cached&&(!pair||cached.at>=pair.at)&&accepted(cached,pair,urls))candidate=cached;
 }
 if(candidate){const rows=calculate(s,candidate.marine,candidate.weather);records.set(s.id,{rows,pair,status:'長期モデル予報 '+new Date(candidate.at).toLocaleString('ja-JP',{timeZone:'Asia/Tokyo'})+' JST'})}
 else records.set(s.id,{...rec,status:(rec.status||'予報取得不可')+'／長期取得不足'});
 draw();
}
async function workers(fn){let next=0;const worker=async()=>{while(next<SPOTS.length){const s=SPOTS[next++];try{await fn(s)}catch(e){const rec=records.get(s.id)||{rows:[]};records.set(s.id,{...rec,status:'取得・計算不可'});draw()}}};await Promise.all([worker(),worker(),worker()])}
async function load(force=false){
 if(busy)return;busy=true;const nextDates=dateKeys();if(nextDates[0]!==dates[0]){chosen=0;records.clear()}dates=nextDates;$('reload').disabled=$('extend').disabled=true;draw();
 try{await workers(saved);await workers(s=>extend(s,force))}
 finally{busy=false;$('reload').disabled=$('extend').disabled=false;draw()}
}
$('dates').addEventListener('click',e=>{const b=e.target.closest('button[data-index]');if(b){chosen=Number(b.dataset.index);draw();$('dates').querySelector('[aria-pressed=true]')?.focus({preventScroll:true})}});
$('day').onclick=()=>{mode='day';draw()};$('all').onclick=()=>{mode='all';draw()};$('sort').onchange=draw;
$('reload').onclick=()=>load(true);$('extend').onclick=()=>load(true);
draw();load(false);
