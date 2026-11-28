import test from 'node:test';
import assert from 'node:assert/strict';
import { normalizeSong, songKey, mergeHistory, restoreFavorites, serializeFavorites, filterFavorites, mediaDetails } from '../radio-library-data.js';
const station='powerradio';
const first={type:'song',title:'Enjoy the Silence',artist:{name:'Depeche Mode'},started_at:'2026-11-28T21:00:00Z'};

test('API metadata supports nested and string artists, but excludes non-music and placeholders',()=>{
  assert.equal(normalizeSong(first,station).artist,'Depeche Mode');
  assert.equal(normalizeSong({...first,artist:'Depeche Mode'},station).key,normalizeSong(first,station).key);
  for(const type of ['news','jingle','ad'])assert.equal(normalizeSong({...first,type},station),null);
  assert.equal(normalizeSong({type:'song',title:'Weinachtswunder Werbung',artist:{name:'Wdr2'}},station),null);
  assert.equal(normalizeSong({title:''},station),null);
  assert.equal(normalizeSong(first,'untrusted-station'),null);
});

test('one saved song is shared across stations and casing, without losing different versions',()=>{
  assert.equal(songKey(' DEPECHE  MODE ','Enjoy the Silence'),songKey('depeche mode','enjoy the silence'));
  assert.notEqual(songKey('Depeche Mode','Enjoy the Silence'),songKey('Depeche Mode','Enjoy the Silence (Live)'));
});

test('history removes duplicate broadcasts but keeps a repeated song at another time',()=>{
  const repeat={...first,started_at:'2026-11-28T22:00:00Z'};
  const result=mergeHistory([first,first,{...first,type:'jingle'}],repeat,station);
  assert.equal(result.length,2);
  assert.equal(result[0].startedAt,'2026-11-28T22:00:00.000Z');
});

test('saved tracks survive serialization and malformed or foreign records are rejected',()=>{
  const song={...normalizeSong(first,station),savedAt:'2026-11-28T23:00:00.000Z'};
  const restored=restoreFavorites(serializeFavorites([song]));
  assert.equal(restored.length,1);assert.equal(restored[0].title,first.title);assert.equal(restored[0].savedAt,song.savedAt);
  assert.deepEqual(restoreFavorites('{broken'),[]);
  assert.deepEqual(restoreFavorites('{"version":99,"items":[]}'),[]);
  assert.equal(restoreFavorites(serializeFavorites([song,song,{title:'bad',station:'evil'}])).length,1);
});

test('search matches title or artist with Unicode and ignores casing',()=>{
  const song=normalizeSong(first,station);
  assert.equal(filterFavorites([song],'SILENCE').length,1);
  assert.equal(filterFavorites([song],'depeche').length,1);
  assert.equal(filterFavorites([song],'unknown').length,0);
});

test('lock-screen metadata uses the correct station, real song and safe live fallback',()=>{
  const details=mediaDetails(first,'powerradio-pop','https://example.test/logo.png');
  assert.equal(details.title,first.title);assert.equal(details.artist,'Depeche Mode');assert.equal(details.album,'POWER RADIO POP · Live');
  assert.equal(mediaDetails(null,station,'https://example.test/logo.png').title,'Livestream');
  assert.equal(mediaDetails({title:'News',artist:'laut.fm',type:'news'},station,'https://example.test/logo.png').title,'News');
});
