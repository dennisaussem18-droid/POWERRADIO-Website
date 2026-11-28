import test from 'node:test';
import assert from 'node:assert/strict';
import {connectLiveMediaSession} from '../radio-media-session.js';
class Audio extends EventTarget {
  paused=true; error=null;
  async play(){this.paused=false;this.dispatchEvent(new Event('play'));}
  pause(){this.paused=true;this.dispatchEvent(new Event('pause'));}
}
function fixture(){
 const audio=new Audio(),handlers={};let builds=0;
 const session={setActionHandler:(name,fn)=>{handlers[name]=fn;}};
 class Metadata{constructor(details){Object.assign(this,details);builds++;}}
 let details={title:'Enjoy the Silence',artist:'Depeche Mode',album:'POWER RADIO · Live'};
 const media=connectLiveMediaSession(audio,{session,Metadata,getDetails:()=>details});
 return {audio,handlers,session,media,builds:()=>builds,setDetails:x=>{details=x;}};
}
test('the radio claims its media session only once playback starts',async()=>{
 const f=fixture();f.media.update();assert.equal(f.session.metadata,undefined);
 await f.audio.play();assert.equal(f.session.metadata.title,'Enjoy the Silence');assert.equal(f.session.playbackState,'playing');
 f.media.update();assert.equal(f.builds(),1);
});
test('system play, pause and stop handlers control the same audio element',async()=>{
 const f=fixture();await f.handlers.play();assert.equal(f.audio.paused,false);
 f.handlers.pause();assert.equal(f.audio.paused,true);assert.equal(f.session.playbackState,'paused');
 await f.handlers.play();f.handlers.stop();assert.equal(f.audio.paused,true);
 for(const action of ['previoustrack','nexttrack','seekbackward','seekforward','seekto'])assert.equal(f.handlers[action],null);
});
test('a song or station change updates metadata without stale station information',async()=>{
 const f=fixture();await f.audio.play();
 f.setDetails({title:'I Want It That Way',artist:'Backstreet Boys',album:'POWER RADIO POP · Live'});f.media.update();
 assert.equal(f.session.metadata.title,'I Want It That Way');assert.equal(f.session.metadata.album,'POWER RADIO POP · Live');
 f.audio.error={code:2};f.audio.dispatchEvent(new Event('error'));assert.equal(f.session.playbackState,'none');
});
test('unsupported browsers and rejected system playback keep the app usable',async()=>{
 const audio=new Audio();const inert=connectLiveMediaSession(audio,{session:null,getDetails:()=>({})});inert.update();await audio.play();assert.equal(audio.paused,false);
 let notified=false;const handlers={};audio.play=async()=>{throw Error('autoplay blocked');};
 connectLiveMediaSession(audio,{session:{setActionHandler:(a,f)=>{handlers[a]=f;}},getDetails:()=>({}),onPlayError:()=>{notified=true;}});
 await handlers.play();assert.equal(notified,true);
});
