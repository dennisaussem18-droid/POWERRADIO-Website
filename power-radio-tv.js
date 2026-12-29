// Only the visual Twitch stream changes here. Radio audio remains one separate player.
const stage=document.getElementById('prTvStage'),status=document.getElementById('prTvStatus');
const fallback=document.getElementById('prTvFallback'),video=document.getElementById('prTvVideo'),radioBtn=document.getElementById('prTvRadio');
const radioAudio=document.getElementById('audio');
const shell=document.getElementById('prTvShell'),modeLabel=document.getElementById('prTvModeLabel');
function fitOwnTV(){if(!shell||!fallback)return;const w=shell.clientWidth,h=shell.clientHeight;if(w>0&&h>0)fallback.style.setProperty('--pr-tv-zoom',String(Math.min(w/960,h/540)));}
if(window.ResizeObserver&&shell)new ResizeObserver(fitOwnTV).observe(shell);
window.addEventListener('resize',fitOwnTV);fitOwnTV();
const updateRadioButton=()=>{radioBtn.textContent=radioAudio&&!radioAudio.paused?'Radioton pausieren':'Radioton einschalten'};
radioBtn.addEventListener('click',()=>{document.getElementById('play')?.click();setTimeout(updateRadioButton,250)});
radioAudio?.addEventListener('play',updateRadioButton);radioAudio?.addEventListener('pause',updateRadioButton);updateRadioButton();
let live=false,initAttempts=0;
function showOwnRadioTV(label='Twitch offline · POWER RADIO Liveanzeige'){
  if(live)return;
  stage.hidden=false;
  video.style.opacity='0';video.style.pointerEvents='none';
  if(fallback?.dataset.src&&fallback.getAttribute('src')!==fallback.dataset.src)fallback.src=fallback.dataset.src;
  if(modeLabel)modeLabel.textContent='POWER RADIO TV · Liveanzeige';
  status.textContent=label;fitOwnTV();
}
function setLive(value){
  live=value;
  if(value){
    stage.hidden=true;video.style.opacity='1';video.style.pointerEvents='auto';
    if(fallback)fallback.src='about:blank';
    if(modeLabel)modeLabel.textContent='POWER TV · Twitch';
    status.textContent='🔴 LIVE · Twitch-Bild ohne Ton';
  } else showOwnRadioTV();
}
function initTwitch(){
  if(!window.Twitch?.Player){
    showOwnRadioTV('Twitch derzeit nicht erreichbar · POWER RADIO Liveanzeige');
    if(++initAttempts<30)setTimeout(initTwitch,1000);
    return;
  }
  const player=new Twitch.Player('prTvVideo',{channel:'dennis8731',width:'100%',height:'100%',parent:[location.hostname],autoplay:true,muted:true});
  player.addEventListener(Twitch.Player.ONLINE,()=>{player.setMuted(true);setLive(true);try{player.play()}catch(e){console.warn('Twitch autoplay unavailable',e)}});
  player.addEventListener(Twitch.Player.OFFLINE,()=>setLive(false));
  player.addEventListener(Twitch.Player.READY,()=>{player.setMuted(true);});
}
showOwnRadioTV('POWER RADIO Liveanzeige · Twitch wird geprüft');initTwitch();
