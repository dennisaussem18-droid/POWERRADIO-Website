import {config} from './radio-presence-config.js';
import {summarize,TTL} from './radio-presence-core.js';
import {initializeApp} from 'https://www.gstatic.com/firebasejs/11.10.0/firebase-app.js';
import {getAuth,GoogleAuthProvider,signInWithPopup,signOut,setPersistence,inMemoryPersistence,onAuthStateChanged} from 'https://www.gstatic.com/firebasejs/11.10.0/firebase-auth.js';
import {getDatabase,ref,onValue,remove,goOffline,goOnline} from 'https://www.gstatic.com/firebasejs/11.10.0/firebase-database.js';
const app=initializeApp(config,'presence-admin'),auth=getAuth(app);
await setPersistence(auth,inMemoryPersistence);
const $=id=>document.getElementById(id);
let db=null,offs=[],timer=null,records=null,connected=false,loaded=false,offset=0,run=0;
function reset(){
 ++run;offs.forEach(fn=>fn());offs=[];clearInterval(timer);timer=null;
 records=null;connected=loaded=false;offset=0;
 if(db){goOffline(db);db=null;}
 $('dashboard').hidden=true;$('login').hidden=false;$('logout').hidden=true;
 for(const k of ['active','visible','main','pop'])$(k).textContent='–';
}
function render(){
 if(!connected||!loaded){for(const k of ['active','visible','main','pop'])$(k).textContent='–';$('fresh').textContent='Keine bestätigte Live-Verbindung.';return;}
 const now=Date.now()+offset;const totals=summarize(records,now);
 for(const [k,v]of Object.entries(totals))$(k).textContent=v;
 $('fresh').textContent='Stand '+new Date(now).toLocaleTimeString('de-DE',{timeZone:'Europe/Berlin'})+' Uhr · aktuell';
}
function cleanup(){
 if(!db||!connected||!loaded)return;
 const now=Date.now()+offset;
 for(const [id,r]of Object.entries(records||{})){
  if(/^[0-9a-f]{32}$/.test(id)&&Number.isFinite(r?.last)&&r.last<now-TTL-5000)void remove(ref(db,'radioPresenceV1/sessions/'+id)).catch(()=>{});
 }
}
$('login').addEventListener('click',async()=>{try{await signInWithPopup(auth,new GoogleAuthProvider())}catch{$('status').textContent='Anmeldung fehlgeschlagen.'}});
$('logout').addEventListener('click',()=>signOut(auth));
onAuthStateChanged(auth,user=>{
 reset();if(!user){$('status').textContent='Bitte melde dich mit deinem autorisierten Google-Konto an.';return;}
 if(!user.emailVerified){$('status').textContent='Keine Berechtigung.';void signOut(auth);return;}
 const current=run;
 $('status').textContent='Zugriffsberechtigung und Live-Verbindung werden geprüft …';$('login').hidden=true;$('logout').hidden=false;
 db=getDatabase(app);goOnline(db);
 offs.push(onValue(ref(db,'.info/connected'),s=>{if(current!==run)return;connected=s.val()===true;render()}));
 offs.push(onValue(ref(db,'.info/serverTimeOffset'),s=>{if(current!==run)return;offset=Number(s.val())||0}));
 offs.push(onValue(ref(db,'radioPresenceV1/sessions'),s=>{
  if(current!==run)return;records=s.val()||{};loaded=true;$('dashboard').hidden=false;$('status').textContent='Redaktionszugriff bestätigt.';render();
 },()=>{if(current!==run)return;loaded=false;$('dashboard').hidden=true;$('status').textContent='Kein autorisierter Zugriff oder Datenbank nicht erreichbar.';}));
 timer=setInterval(()=>{render();cleanup()},5000);
});
