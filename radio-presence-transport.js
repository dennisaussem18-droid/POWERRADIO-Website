import {config} from './radio-presence-config.js';
export async function connect(){
 const {initializeApp,deleteApp}=await import('https://www.gstatic.com/firebasejs/11.10.0/firebase-app.js');
 const D=await import('https://www.gstatic.com/firebasejs/11.10.0/firebase-database.js');
 const app=initializeApp(config,'presence-'+crypto.randomUUID());
 const db=D.getDatabase(app);
 const r=id=>D.ref(db,'radioPresenceV1/sessions/'+id);
 let closed=false;
 return {
 listen(fn){return D.onValue(D.ref(db,'.info/connected'),s=>fn(s.val()===true));},
 arm(id){return D.onDisconnect(r(id)).remove();},
 write(id,state){if(closed)return Promise.reject(Error('closed'));return D.set(r(id),{...state,last:D.serverTimestamp()});},
 async close(id){
   if(closed)return;closed=true;
   // Disconnect cleanup is already armed. A successful explicit delete is faster.
   let t;
   try{await Promise.race([D.remove(r(id)),new Promise(resolve=>{t=setTimeout(resolve,700)})])}catch{}finally{clearTimeout(t);D.goOffline(db);await deleteApp(app);}
 }
 };
}
