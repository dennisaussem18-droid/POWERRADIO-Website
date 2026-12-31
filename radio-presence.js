import {createSession,getState} from './radio-presence-core.js';
const audio=document.getElementById('audio'),section=document.getElementById('radioPresenceConsent'),toggle=document.getElementById('radioPresenceToggle'),status=document.getElementById('radioPresenceStatus');
if(audio&&section&&toggle&&status){
 let playing=!audio.paused && audio.readyState>=3;
 const session=createSession({
   connect:async()=>(await import('./radio-presence-transport.js')).connect(),
   state:()=>getState(audio,!document.hidden,playing),
   status:message=>{status.textContent=message;if(!session.active())toggle.checked=false;}
 });
 for(const evt of ['playing','timeupdate']) audio.addEventListener(evt,()=>{
   const p=!audio.paused && !audio.ended && audio.readyState>=3 && !audio.seeking;
   if(p!==playing){playing=p;session.changed();}
 });
 for(const evt of ['pause','waiting','stalled','ended','error','emptied','seeking','abort'])audio.addEventListener(evt,()=>{
   if(playing){playing=false;session.changed();}
 });
 window.addEventListener('power-radio:stationchange',()=>{playing=false;session.changed()});
 document.addEventListener('visibilitychange',()=>session.changed());
 toggle.addEventListener('change',()=>toggle.checked?session.start():session.stop());
 window.addEventListener('pagehide',()=>{toggle.checked=false;void session.stop()});
 section.hidden=false;
}
