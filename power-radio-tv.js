import {initializeApp,getApps,getApp} from 'https://www.gstatic.com/firebasejs/11.10.0/firebase-app.js';
import {getFirestore,collection,onSnapshot,query,where} from 'https://www.gstatic.com/firebasejs/11.10.0/firebase-firestore.js';
const cfg={apiKey:'AIzaSyBE6tRuluvkrClC3GfR1rV9HbZCYshY5RU',authDomain:'power-radio-ccac6.firebaseapp.com',projectId:'power-radio-ccac6',appId:'1:152541059221:web:eaf366af3ba47a20ac639c'};
const app=getApps().find(x=>x.name==='power-radio-tv')||initializeApp(cfg,'power-radio-tv');
const db=getFirestore(app),stage=document.getElementById('prTvStage'),status=document.getElementById('prTvStatus');
let ads=[],idx=0,timer=null,live=false;const video=document.getElementById('prTvVideo'),radioBtn=document.getElementById('prTvRadio');
const radioAudio=document.getElementById('audio');
const updateRadioButton=()=>{radioBtn.textContent=radioAudio&&!radioAudio.paused?'Radioton pausieren':'Radioton einschalten'};
radioBtn.addEventListener('click',()=>{document.getElementById('play')?.click();setTimeout(updateRadioButton,250)});
radioAudio?.addEventListener('play',updateRadioButton);radioAudio?.addEventListener('pause',updateRadioButton);updateRadioButton();
function setLive(value){live=value;stage.hidden=value;video.style.opacity=value?'1':'0';video.style.pointerEvents=value?'auto':'none';if(value){clearTimeout(timer);status.textContent='🔴 LIVE aus dem Foodtruck · Twitch-Bild ohne Ton';}else show()}
function initTwitch(){if(!window.Twitch?.Player){setTimeout(initTwitch,1000);return}const player=new Twitch.Player('prTvVideo',{channel:'dennis8731',width:'100%',height:'100%',parent:[location.hostname],autoplay:true,muted:true});player.addEventListener(Twitch.Player.ONLINE,()=>{player.setMuted(true);setLive(true);try{player.play()}catch(e){console.warn('Twitch autoplay unavailable',e)}});player.addEventListener(Twitch.Player.OFFLINE,()=>setLive(false));player.addEventListener(Twitch.Player.READY,()=>{player.setMuted(true);});}
video.style.opacity='0';video.style.pointerEvents='none';initTwitch();
const safeUrl=u=>{try{const v=new URL(u);return v.protocol==='https:'?v.href:null}catch{return null}};
function show(){if(live)return;clearTimeout(timer);stage.replaceChildren();if(!ads.length){const msg=document.createElement('div');msg.className='pr-tv-empty';msg.textContent='📺 POWER RADIO TV · Hier erscheinen bald Werbung, Vereine und Events.';stage.append(msg);status.textContent='Derzeit keine Werbespots aktiv';return}
idx%=ads.length;const a=ads[idx],slide=document.createElement('div');slide.className='pr-tv-slide';
const url=safeUrl(a.imageUrl);if(url){const img=document.createElement('img');img.src=url;img.alt=a.title||'Werbemotiv';img.loading='lazy';slide.append(img)}
const overlay=document.createElement('div');overlay.className='pr-tv-overlay';const title=document.createElement('strong');title.textContent=a.title||'POWER RADIO TV';overlay.append(title);if(a.description){const p=document.createElement('p');p.textContent=a.description;overlay.append(p)}slide.append(overlay);stage.append(slide);
status.textContent=(idx+1)+' / '+ads.length+' · '+(a.category||'Werbung');timer=setTimeout(()=>{idx=(idx+1)%ads.length;show()},Math.max(5,Math.min(60,Number(a.seconds)||10))*1000)}
onSnapshot(query(collection(db,'tvAds'),where('active','==',true)),snap=>{const now=Date.now();ads=snap.docs.map(d=>({id:d.id,...d.data()})).filter(a=>safeUrl(a.imageUrl)&&(!a.startDate||a.startDate<=new Date(now).toISOString().slice(0,10))&&(!a.endDate||a.endDate>=new Date(now).toISOString().slice(0,10))).sort((a,b)=>(a.order||0)-(b.order||0));idx=0;show()},()=>{ads=[];show();if(!live)status.textContent='TV-Werbung derzeit nicht abrufbar'});

