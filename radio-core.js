// Display-only labels: never modify raw API objects, schedule IDs, playback or timing.
function radioDisplayTrackTitle(song){
  const title=String(song?.title||song?.name||"");
  const artist=typeof song?.artist==="string"?song.artist:song?.artist?.name;
  if(song?.type==="moderation"&&artist==="POWER RADIO"&&/^Lokalnachrichten \d{2}\.\d{2}\.\d{4} [–—-] Alex \d{2}:\d{2}$/.test(title))return "Lokalnachrichten aus der Region";
  return title;
}
function radioDisplayShowName(value){
  const name=String(value||"Nicht verfügbar").trim();
  const patterns=[
    [/^Der Tag\s+[–—-]\s+Stunde\s+\d+\s+[–—-]\s+R\d{4}-\d+-\d+$/,"Der Tag"],
    [/^Der Morgen bei PowerRadio\s+[–—-]\s+Rotation\s+\d+\s+[–—-]\s+Stunde\s+\d+\s+[–—-]\s+\d+$/,"Der Morgen"],
    [/^POWER RADIO\s+[–—-]\s+Der Vormittag\s+\d{4}-\d{2}-\d{2}\s+\(Redaktion \d+(?:\s+[–—-]\s+geprüfte Aufnahmeauswahl)?\)$/,"Der Vormittag"],
    [/^Gemischt in die Nacht\s+[–—-]\s+Radiohits Stunde\s+\d+\s+[–—-]\s+\d{8}-\d+\s+[–—-]\s+Werbung\s+\d+$/,"Gemischt in die Nacht"],
    [/^POWER RADIO\s+[–—-]\s+Friday Dance Classics\s+\d{4}-\d{2}-\d{2}\s+Stunde\s+\d+\s+[–—-]\s+\d+$/,"Friday Dance Classics"],
    [/^POWER RADIO\s+[–—-]\s+Weekend Kickstart\s+\d{4}-\d{2}-\d{2}\s+[–—-]\s+Stunde\s+\d+\s+[–—-]\s+\d+$/,"Weekend Kickstart"],
    [/^POWER RADIO\s+[–—-]\s+Sunday Feeling\s+\d{4}-\d{2}-\d{2}\s+[–—-]\s+Stunde\s+\d+\s+[–—-]\s+\d+$/,"Sunday Feeling"],
    [/^POWER RADIO\s+[–—-]\s+Best of Music\s+[–—-]\s+Werbung\s+\d+$/,"Best of Music"],
    [/^Saturday Night Mix\s+[–—-]\s+\d{4}-\d{2}-\d{2}\s+[–—-]\s+Stunde\s+\d+$/,"Saturday Night Mix"]
  ];
  for(const [pattern,label] of patterns)if(pattern.test(name))return label;
  const dated=name.match(/^(?:(?:POWER RADIO\s+[–—-]\s+)?)(Der Tag|Der Morgen|Der Vormittag|Gemischt in die Nacht|Friday Dance Classics|Weekend Kickstart|Sunday Feeling|Wochenendmorgen)\s+(?:[–—-]\s+Lokalnachrichten\s+\d{2}\.\d{2}\.\d{4}\s+\d{2}\s+Uhr|·\s+\d{2}\.\d{2}\.\d{4}\s+·\s+\d{2}\s+Uhr)$/);
  return dated?dated[1]:name;
}

window.powerRadioSongs=Object.create(null);function publishRadioSong(station,song){window.powerRadioSongs[station]=song;window.dispatchEvent(new CustomEvent('power-radio:song',{detail:{station,song}}))}

const $=id=>document.getElementById(id),audio=$('audio'),base='https://api.laut.fm/station/powerradio';audio.volume=.7;$('volume').oninput=e=>audio.volume=e.target.value/100;
// A live MP3 connection must not be resumed from an old paused buffer.
let liveAnchor=null,liveGeneration=0,liveConnecting=false,lastReconnect=0,driftSamples=0;
function liveUrl(){return "https://stream.laut.fm/"+selectedStation}
function stopLive(){++liveGeneration;liveConnecting=false;liveAnchor=null;driftSamples=0;audio.pause();audio.removeAttribute("src");audio.load()}
async function connectLive(reason="start"){const generation=++liveGeneration;liveConnecting=true;liveAnchor=null;driftSamples=0;lastReconnect=Date.now();audio.pause();audio.src=liveUrl();audio.load();$("playerStatus").textContent=reason==="start"?"Verbinde mit LIVE …":"Synchronisiere LIVE …";try{await audio.play();if(generation===liveGeneration){liveAnchor={wall:performance.now(),media:audio.currentTime};$("playerStatus").textContent="Du hörst live"}}catch{if(generation===liveGeneration)$("playerStatus").textContent="Stream konnte nicht gestartet werden"}finally{if(generation===liveGeneration)liveConnecting=false}}
$('play').onclick=()=>{if(!audio.paused||liveConnecting){stopLive();return}connectLive()};
function player(){const on=!audio.paused;$('play').classList.toggle('is-playing',on);$('play').setAttribute('aria-label',on?'Radio pausieren':'Radio starten');$('playLabel').textContent=on?'Radio pausieren':'Radio starten';$('playerStatus').textContent=on?'Du hörst live':'Bereit zum Abspielen'}
audio.onplay=player;audio.onpause=player;audio.onerror=()=>{if(audio.hasAttribute("src"))$('playerStatus').textContent='Streamfehler'};
window.powerRadioReconnectLive=()=>connectLive("manual");
function checkLiveDrift(){
 if(audio.paused||audio.seeking||liveConnecting||document.hidden||audio.readyState<2||!liveAnchor)return;
 const media=audio.currentTime;
 if(!Number.isFinite(media)||!Number.isFinite(liveAnchor.media)||media<liveAnchor.media)return;
 const wallGap=(performance.now()-liveAnchor.wall)/1000,mediaGap=media-liveAnchor.media;
 // Reconnect only if locally measured playback has lost substantial wall-clock time.
 // A raw MP3 stream does not expose a server wall-clock timestamp for exact sync.
 if(wallGap-mediaGap>30){if(++driftSamples>=2&&Date.now()-lastReconnect>90000)connectLive("drift")}else driftSamples=0;
}
setInterval(checkLiveDrift,5000);
document.addEventListener("visibilitychange",()=>{if(!document.hidden){checkLiveDrift();update();refreshListeners()}});
let selectedStation="powerradio";let requestVersion=0;async function get(path,station="powerradio"){const r=await fetch("https://api.laut.fm/station/"+station+path,{cache:'no-store'});if(!r.ok)throw Error(r.status);return r.json()}
async function update(){const version=++requestVersion;await Promise.all([['powerradio','song'],['powerradio-pop','popSong']].map(([station,songId])=>get('/current_song',station).then(d=>{if(version===requestVersion){$(songId).textContent=[d?.artist?.name||d?.artist,(station==='powerradio'?radioDisplayTrackTitle(d):d?.title||d?.name)].filter(Boolean).join(' – ')||'Titel nicht verfügbar';publishRadioSong(station,d)}}).catch(()=>{if(version===requestVersion){$(songId).textContent='Titel momentan nicht verfügbar';publishRadioSong(station,null)}})))}
let listenerVersion=0, listenerTimestamp=0;
function validListenerCount(raw){const n=typeof raw==='number'?raw:raw?.listeners??raw?.current??raw?.count;return (typeof n==='number'||(typeof n==='string'&&/^\d+$/.test(n)))&&Number.isSafeInteger(Number(n))&&Number(n)>=0?Number(n):null}
async function listenerCount(station){const controller=new AbortController(),timeout=setTimeout(()=>controller.abort(),8000);try{const r=await fetch('https://api.laut.fm/station/'+station+'/listeners',{cache:'no-store',signal:controller.signal});if(!r.ok)throw Error('HTTP '+r.status);return validListenerCount(await r.json())}catch{return null}finally{clearTimeout(timeout)}}
function renderListenerCounts(main,pop){const fmt=n=>n===null?'nicht verfügbar':String(n);
  $('listeners').textContent=main===null?'Hörerzahl momentan nicht verfügbar':main+' Hörer gerade online';
  $('popListeners').textContent=pop===null?'Hörerzahl momentan nicht verfügbar':pop+' Hörer gerade online';
  if($('allListeners')){const complete=main!==null&&pop!==null;$('allListeners').textContent=complete?String(main+pop):'–';const badge=$('allListeners').closest('.header-audience');if(badge){const label=badge.querySelector('small');if(label)label.textContent=complete?'laut.fm · gesamt':'nicht verfügbar';badge.title=(complete?'Gesamthörer laut.fm · alle Empfangswege: '+(main+pop):'Gesamthörer laut.fm derzeit nicht verfügbar')+' · MAIN '+fmt(main)+' · POP '+fmt(pop);}const split=badge?.classList.contains('header-audience-split');for(const [id,n,label] of [['mainListenerLive',main,'POWER RADIO'],['popListenerLive',pop,'POWER RADIO POP']]){const e=$(id);e.textContent=split&&n===null?'–':fmt(n);if(split){e.dataset.unavailable=String(n===null);e.setAttribute('aria-label',label+': '+fmt(n)+(n===null?'':' Hörer'));e.title=label+': '+fmt(n)+(n===null?'':' Hörer')+' · laut.fm';}}$('listenersLiveStamp').textContent=main===null||pop===null?'Gesamtzahl derzeit nicht verfügbar':'Stand '+new Date(listenerTimestamp).toLocaleTimeString('de-DE',{timeZone:'Europe/Berlin',hour:'2-digit',minute:'2-digit',second:'2-digit'})+' Uhr';}
}
async function refreshListeners(){const version=++listenerVersion;if(Date.now()-listenerTimestamp>60000)renderListenerCounts(null,null);const [main,pop]=await Promise.all([listenerCount('powerradio'),listenerCount('powerradio-pop')]);if(version!==listenerVersion)return;listenerTimestamp=Date.now();renderListenerCounts(main,pop)}
const days=['sun','mon','tue','wed','thu','fri','sat'],zone='Europe/Berlin';
function parts(d){return Object.fromEntries(new Intl.DateTimeFormat('en-GB',{timeZone:zone,year:'numeric',month:'2-digit',day:'2-digit',weekday:'short',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).formatToParts(d).map(p=>[p.type,p.value]))}
function berlinStamp(y,m,d,h){const target=Date.UTC(y,m-1,d,h,0);let t=target;for(let i=0;i<4;i++){const p=parts(new Date(t));t+=target-Date.UTC(+p.year,+p.month-1,+p.day,+p.hour,+p.minute)}return t}
function clock(t){return new Intl.DateTimeFormat('de-DE',{timeZone:zone,weekday:'short',hour:'2-digit',minute:'2-digit'}).format(new Date(t))}
const KRIMI_START=Date.parse('2026-12-29T23:00:00+01:00'),KRIMI_END=Date.parse('2026-12-30T01:00:00+01:00');
// Confirmed station-specific, dated schedule only. Never project these two events to a future Tuesday/Wednesday.
function isKrimiName(name){return /(?:^|\b)Krimi[-\s]Nacht(?:\b|$)/i.test(String(name))}
function dateKey(t){const p=parts(new Date(t));return p.year+'-'+p.month+'-'+p.day}
function localTime(t){return new Intl.DateTimeFormat('de-DE',{timeZone:zone,hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).format(new Date(t))}
function programRange(start,end){if(!Number.isFinite(start))return '';
  const day=new Intl.DateTimeFormat('de-DE',{timeZone:zone,weekday:'short',day:'2-digit',month:'2-digit'});
  const head=day.format(new Date(start))+' · '+localTime(start);
  return head+(Number.isFinite(end)?' – '+(dateKey(start)===dateKey(end)?localTime(end):day.format(new Date(end))+' '+localTime(end)):'')+' Uhr';
}
function groupProgramEvents(events){
  const ordered=[...new Map(events.slice().sort((a,b)=>a.t-b.t).map(e=>[e.t,e])).values()];
  const starts=[];
  for(const event of ordered){if(!starts.length||starts.at(-1).name!==event.name)starts.push({...event});}
  return starts.map((event,i)=>({...event,end:starts[i+1]?.t??null}));
}
function withConfirmedSpecial(events,station){
  if(station!=='powerradio')return events;
  // Preserve the actual regular program at 01:00 if public data identifies it.
  const resume=events.filter(e=>e.t<=KRIMI_END&&!isKrimiName(e.name)).at(-1);
  const merged=events.filter(e=>e.t<KRIMI_START||e.t>=KRIMI_END);
  merged.push({t:KRIMI_START,name:'Krimi-Nacht',special:true});
  if(!merged.some(e=>e.t===KRIMI_END))merged.push({t:KRIMI_END,name:resume?.name||'Reguläres Programm'});
  return merged.sort((a,b)=>a.t-b.t);
}
function expand(a,station='powerradio'){
 const out=[],now=Date.now();for(const x of a){
   const day=days.indexOf(String(x.day||'').toLowerCase().slice(0,3)),hour=Number(x.hour);
   if(day<0||!Number.isInteger(hour)||hour<0||hour>23)continue;
   const name=station==='powerradio'?radioDisplayShowName(x.name):String(x.name||'Unbenannte Sendung').replace(/\s*(?:[–—-]\s*)?\d{8}-\d+\b/g,'').trim();
   const explicitDate=String(x.date||x.start_date||x.startDate||'').match(/^\d{4}-\d{2}-\d{2}/)?.[0];
   for(let i=-1;i<9;i++){
     const p=parts(new Date(now+i*86400000));if(days.indexOf(p.weekday.toLowerCase().slice(0,3))!==day)continue;
     const t=berlinStamp(+p.year,+p.month,+p.day,hour);
     if(explicitDate&&dateKey(t)!==explicitDate)continue;
     if(station==='powerradio'&&isKrimiName(name)&&((day===2&&hour===23)||(day===3&&hour===0))&&(t<KRIMI_START||t>=KRIMI_END))continue;
     out.push({t,name});
   }
 }
 return groupProgramEvents(withConfirmedSpecial(out.sort((a,b)=>a.t-b.t),station));
}
function drawSchedule(ev,limited=false){
 const now=Date.now(),current=ev.filter(x=>x.t<=now&&(x.end===null||x.end>now)).at(-1),next=ev.find(x=>x.t>now);
 // With no public regular plan, display only the independently confirmed booking as such.
 const knownCurrent=!limited||current?.special;
 const knownNext=!limited||next?.special;
 $('now').textContent=knownCurrent?(current?.name||'Nicht verfügbar'):'Sendeplan derzeit nicht erreichbar';
 $('nowTime').textContent=knownCurrent&&current?programRange(current.t,current.end):'';
 $('next').textContent=knownNext?(next?.name||'Nicht verfügbar'):'Nächster Programmwechsel nicht verfügbar';
 $('nextTime').textContent=knownNext&&next?programRange(next.t,next.end):'';
 const list=$('shows'),future=ev.filter(x=>x.t>now&&(!limited||x.special)).slice(0,7);
 list.replaceChildren(...future.map(x=>{const li=document.createElement('li'),time=document.createElement('time'),name=document.createElement('strong');time.textContent=programRange(x.t,x.end);name.textContent=x.name;li.append(time,name);return li}));
 if(!list.children.length)list.textContent=limited?'Sendeplan derzeit nicht erreichbar':'Keine kommenden Einträge verfügbar';
}
async function schedule(){try{const d=await get('/schedule'),a=Array.isArray(d)?d:d?.schedule||d?.items;if(!Array.isArray(a))throw Error('Sendeplanformat');drawSchedule(expand(a))}catch{drawSchedule(groupProgramEvents(withConfirmedSpecial([],'powerradio')),true)}}
document.querySelectorAll("[data-station]").forEach(btn=>btn.addEventListener("click",async()=>{const station=btn.dataset.station;if(station===selectedStation)return;selectedStation=station;stopLive();document.querySelectorAll("[data-station]").forEach(b=>b.setAttribute("aria-pressed",String(b===btn)));$("stationHeading").textContent=station==="powerradio-pop"?"POWER RADIO POP":"POWER RADIO";window.dispatchEvent(new CustomEvent("power-radio:stationchange",{detail:{station}}));await connectLive("start")}));const stationPlans=[{station:'powerradio',prefix:'main',events:[],state:'loading'},{station:'powerradio-pop',prefix:'pop',events:[],state:'loading'}];function tickStationPlans(){const now=Date.now();for(const p of stationPlans){const next=p.events.find(x=>x.t>now&&(p.state==='ok'||x.special));$(p.prefix+'Next').textContent=p.state==='loading'?'Lade Sendeplan …':next?next.name:p.state==='ok'?'Kein Wechsel geplant':'Sendeplan nicht verfügbar';const sec=next?Math.max(0,Math.ceil((next.t-now)/1000)):null;$(p.prefix+'Countdown').textContent=sec===null?'--:--:--':[Math.floor(sec/3600),Math.floor(sec/60)%60,sec%60].map(x=>String(x).padStart(2,'0')).join(':')}}async function refreshStationPlans(){await Promise.all(stationPlans.map(async p=>{try{const d=await get('/schedule',p.station),a=Array.isArray(d)?d:d?.schedule||d?.items;if(!Array.isArray(a))throw Error('Sendeplanformat');p.events=expand(a,p.station);p.state='ok'}catch{p.events=groupProgramEvents(withConfirmedSpecial([],p.station));p.state='error'}tickStationPlans()}))}refreshStationPlans();setInterval(refreshStationPlans,60000);setInterval(tickStationPlans,1000);update();refreshListeners();schedule();setInterval(update,10000);setInterval(refreshListeners,30000);setInterval(schedule,60000);

let prItems=[],prIndex=0,prTimer,prBusy=false,prSignature='';const prStage=$('newsTrack');function prShow(i,animate=true){if(!prItems.length||prBusy)return;prBusy=true;clearTimeout(prTimer);const draw=()=>{prIndex=(i+prItems.length)%prItems.length;const e=prItems[prIndex];prStage.closest('.pr-news').classList.toggle('pr-breaking',e.priority==='breaking');const slide=document.createElement('div');slide.className='pr-slide'+(animate?' pr-enter':'');const region=document.createElement('div');region.className='pr-region';region.textContent=(e.priority==='breaking'?'⚠ EILMELDUNG · ':Date.now()-Date.parse(e.published_at)<86400000?'NEU · ':'')+e.region.toUpperCase();const h=document.createElement('h3');h.textContent=e.title;const p=document.createElement('p');p.textContent=e.summary||'';const a=document.createElement('a');a.href=e.url;a.target='_blank';a.rel='noopener noreferrer';a.textContent=(e.source||'Quelle')+(e.published_at?' · '+new Date(e.published_at).toLocaleDateString('de-DE'):'');if(e.weather){region.textContent='☀ POWER WETTER';const grid=document.createElement('div');grid.className='pw-grid';grid.id='pwGrid';const status=document.createElement('small');status.id='pwStatus';status.className='muted';slide.append(region,h,grid,status);window.prWeatherRender?.()}else if(e.welcome){region.textContent='⚡ WILLKOMMEN BEI POWER RADIO';const slogan=document.createElement('strong');slogan.className='pr-welcome-slogan';slogan.textContent='Dein Sound für Jülich, Düren, Langerwehe und Aachen. Dein POWER RADIO.';slide.append(region,h,p,slogan)}else slide.append(region,h,p,a);prStage.replaceChildren(slide);if(e.weather)window.prWeatherRender?.();prStage.classList.remove('pr-flash');void prStage.offsetWidth;if(animate)prStage.classList.add('pr-flash');$('prCount').textContent=(prIndex+1)+' / '+prItems.length;const bar=$('prBar');bar.getAnimations().forEach(x=>x.cancel());bar.animate([{transform:'scaleX(0)'},{transform:'scaleX(1)'}],{duration:20000,fill:'forwards'});prBusy=false;prTimer=setTimeout(()=>prShow(prIndex+1),20000)};if(animate&&prStage.firstElementChild){prStage.firstElementChild.className='pr-slide pr-exit';setTimeout(draw,280)}else draw()}async function loadRegionalNews(){try{const response=await fetch('./regionalnews.json?t='+Date.now(),{cache:'no-store'});if(!response.ok)throw Error('Not ready');const data=await response.json();const items=[];for(const region of ['Langerwehe','Düren','Jülich','Aachen'])for(const e of data.regions?.[region]||[])if(typeof e.title==='string'&&typeof e.url==='string'&&e.url.startsWith('https://'))items.push({...e,region});for(let i=items.length-1;i>=0;i--){const e=items[i];if(Date.now()-Date.parse(e.published_at)>604800000||(e.expires_at&&Date.parse(e.expires_at)<=Date.now()))items.splice(i,1)}items.sort((a,b)=>Number(b.priority==='breaking')-Number(a.priority==='breaking')||String(b.published_at||'').localeCompare(String(a.published_at||'')));items.splice(items[0]?.priority==='breaking'?items.filter(e=>e.priority==='breaking').length:0,0,{region:'POWER RADIO',title:'Schön, dass du da bist! ❤️',summary:'Wir sind noch im Aufbau, haben aber jede Menge POWER und große Ideen! Schau dich in Ruhe um, entdecke unsere beiden Radiosender und genieße gute Musik, aktuelle Regionalnews und vieles mehr.',welcome:true});items.push({region:'POWER WETTER',title:'Das Wetter in deiner Region',weather:true});const sig=JSON.stringify(items);if(sig!==prSignature&&!prBusy){prSignature=sig;prItems=items;if(items.length)prShow(0,false);else{clearTimeout(prTimer);prStage.closest('.pr-news').classList.remove('pr-breaking');prStage.textContent='Zurzeit keine Regionalnachrichten verfügbar';$('prCount').textContent='REGIONAL'}}const updated=new Date(data.updated_at);$('newsUpdated').textContent=data.updated_at&&Number.isFinite(updated.getTime())?'Stand '+updated.toLocaleString('de-DE'):'Automatisch aktualisiert'}catch{if(!prItems.length)prStage.textContent='Regionalnews vorübergehend nicht verfügbar'}}$('prPrev').addEventListener('click',()=>prShow(prIndex-1));$('prNext').addEventListener('click',()=>prShow(prIndex+1));let prTouch=0;prStage.addEventListener('touchstart',e=>prTouch=e.changedTouches[0].clientX,{passive:true});prStage.addEventListener('touchend',e=>{const d=e.changedTouches[0].clientX-prTouch;if(Math.abs(d)>50)prShow(prIndex+(d<0?1:-1))},{passive:true});loadRegionalNews();setInterval(loadRegionalNews,60000);

