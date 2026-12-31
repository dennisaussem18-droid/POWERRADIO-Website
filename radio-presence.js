import {createSession,getState} from './radio-presence-core.js?v=20261231-live2';
const audio=document.getElementById('audio'),section=document.getElementById('radioPresenceConsent'),toggle=document.getElementById('radioPresenceToggle'),status=document.getElementById('radioPresenceStatus');
if(audio&&section&&toggle&&status){
 const badge=document.getElementById('radioPresenceBadge');
 let watchdog=null;
 function display(message){
   status.textContent=message.startsWith('Aktiv')?'Aktiv – App-Sitzung bestätigt. Als Hörer zählst du erst, sobald du Radio abspielst.':message;
   if(badge){const active=message.startsWith('Aktiv'),off=message.startsWith('Ausgeschaltet'),waiting=message.includes('verbunden …');badge.textContent=active?'● Aktiv':off?'Aus':waiting?'Verbindet …':'⚠ Verbindung prüfen';badge.style.color=active?'#97eac6':off?'inherit':'#ffd78b';}
 }
 function watch(ms){clearTimeout(watchdog);watchdog=setTimeout(()=>{if(session.active())display('Noch keine bestätigte Übertragung. Prüfe Internetverbindung oder Datenschutzblocker. Wir versuchen es weiter; Radio läuft normal.')},ms);}
 toggle.checked=false; display('Ausgeschaltet.');
 let playing=!audio.paused && audio.readyState>=3;
 const session=createSession({
   connect:async()=>(await import('./radio-presence-transport.js')).connect(),
   state:()=>getState(audio,!document.hidden,playing),
   status:message=>{clearTimeout(watchdog);display(message);if(!session.active())toggle.checked=false;else if(message.startsWith('Aktiv'))watch(45000);else if(message.includes('verbunden …'))watch(15000);}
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
 toggle.addEventListener('change',()=>{if(toggle.checked)void session.start();else void session.stop()});
 window.addEventListener('pagehide',()=>{toggle.checked=false;void session.stop()});
 section.hidden=false;
}
