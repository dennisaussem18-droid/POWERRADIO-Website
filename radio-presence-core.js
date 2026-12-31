export const TTL=90000, HEARTBEAT=25000;
export function getState(audio,visible,playing){
 let station='none';
 if (playing && !audio.paused && !audio.ended && !audio.seeking && audio.readyState>=2) {
   try {
     const u=new URL(audio.currentSrc||audio.src);
     if(u.hostname==='stream.laut.fm' && /^\/(powerradio|powerradio-pop)\/?$/.test(u.pathname)) station=u.pathname.replace(/^\/|\/$/g,'');
   } catch {}
 }
 return {visible:!!visible,station};
}
export function summarize(records,now=Date.now()){
 const out={active:0,visible:0,main:0,pop:0};
 for(const r of Object.values(records||{})){
   if(!r || !Number.isFinite(r.last) || r.last>now+5000 || now-r.last>=TTL) continue;
   if(typeof r.visible!=='boolean'||!['none','powerradio','powerradio-pop'].includes(r.station))continue;
   out.active++; if(r.visible)out.visible++; if(r.station==='powerradio')out.main++; if(r.station==='powerradio-pop')out.pop++;
 }
 return out;
}
export function createSession({connect,state,status,makeId=()=>Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,'0')).join(''),clock=globalThis}){
 let run=null;
 async function close(r){
   if(!r)return;
   try{r.off?.()}catch{}
   if(r.timer!==null)clock.clearInterval(r.timer);
   // Disconnect immediately; queued server onDisconnect deletes the path even if navigation interrupts removal.
   try{await r.backend?.close(r.id)}catch{}
 }
 function publish(r){
   if(run!==r||!r.ready||r.busy){if(run===r)r.pending=true;return;}
   r.busy=true;r.pending=false;
   (async()=>{try{await r.backend.write(r.id,state());if(run===r)status('Aktiv – nur für diese Sitzung.')}catch{if(run===r)status('Derzeit keine Übertragung. Radio läuft weiter.')}finally{r.busy=false;if(r.pending&&run===r)publish(r)}})();
 }
 async function start(){
   if(run)return;
   const r={id:makeId(),backend:null,timer:null,off:null,ready:false,pending:false,busy:false,epoch:0};
   run=r;status('Statistik wird verbunden …');
   try{
     r.backend=await connect();
     if(run!==r){await close(r);return;}
     r.off=r.backend.listen(async online=>{
       const epoch=++r.epoch;r.ready=false;
       if(run!==r)return;
       if(!online){status('Verbindung zur Statistik unterbrochen.');return;}
       try{await r.backend.arm(r.id);
         if(run!==r||epoch!==r.epoch){if(run!==r)await close(r);return;}
         r.ready=true;publish(r);
       }catch{if(run===r)status('Statistik nicht verfügbar – Radio läuft weiter.')}
     });
     r.timer=clock.setInterval(()=>publish(r),HEARTBEAT);
   }catch{if(run===r){run=null;await close(r);status('Statistik nicht verfügbar – Radio läuft weiter.');}}
 }
 async function stop(){
   const r=run;run=null;status('Ausgeschaltet.');
   await close(r);
 }
 return {start,stop,changed:()=>{if(run)publish(run)},active:()=>!!run};
}
