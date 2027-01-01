"""Saturday afternoon exact protected single-hour plans. No implicit station alterations."""
import datetime as dt, json, hashlib, sys, re, urllib.request, ast, unicodedata
from zoneinfo import ZoneInfo
sys.path.insert(0,".")
import scripts.lokalnachrichten_slot as r
from scripts.gradual_chart_rotation import BAD, PARTY, is_christmas_track, POLICY, HITS
M=json.load(open('radio/saturday-afternoon-20270102.json',encoding='utf-8')); TARGET=dt.date(2027,1,2)
assert M['mode'] in ('dry-run','classify-and-clone','verify-clones','bind') and M['first_air_date']==str(TARGET)
assert len(M['hours'])==6 and {x['hour'] for x in M['hours']}==set(range(14,20))
assert len({x['title'] for x in M['hours']})==6
SPOT=20838651;NEWS=1; r.DRY=True
BIND={(134,2,555683),(136,4,555467)};SOURCEIDS={p for s,d,p in BIND};
BLOCK=set(POLICY['blockedIds'])|{17376917,10476130,19986501,4565146}; EXCLUDE={('oliviadean','manineed'),('markforster','wirsindgross'),('ninachuba','wildberrylillet')}
def norm(s):return re.sub(r'[^a-z0-9]','',unicodedata.normalize('NFKD',str(s or '').lower()).encode('ascii','ignore').decode())
def key(x):return norm(x['artist']),norm(x['title'])
def canonical(s):return [(e['slot'],int(e['duration']),e['playlist_id']) for e in s['entries']]
def digest(seq):return hashlib.sha256(json.dumps(seq,separators=(',',':')).encode()).hexdigest()
def active_ids():
 with urllib.request.urlopen(urllib.request.Request('https://api.laut.fm/station/powerradio',headers={'User-Agent':'POWER RADIO next-day planning'}),timeout=10) as f:j=json.load(f)
 ids={j.get('current_playlist',{}).get('id'),j.get('next_playlist',{}).get('id')};assert all(type(x) is int for x in ids);return ids
def eventset(es):return set(map(r.event_key,es))
def target_start(h):return dt.datetime.combine(TARGET,dt.time(h),tzinfo=r.BERLIN).astimezone(r.UTC)
weekly=r.api('/schedule');events=r.events();before=canonical(weekly)
assert set(x for x in before if x[0]<140 and x[0]+x[1]>134)==BIND and weekly['base_playlist_id'] not in SOURCEIDS
for pid,title in [(555683,'Re!Mix'),(555467,'Die TwentyTen Radio Show (Live)')]:
 p=r.api('/playlists/'+str(pid));assert p['title']==title and not r.order(p)
def safe_window(ids):
 n=dt.datetime.now(r.BERLIN);assert n.astimezone(r.UTC)<target_start(14)-dt.timedelta(minutes=20) and n.date() in (TARGET-dt.timedelta(days=1),TARGET)
 assert r.api('/schedule')==weekly and eventset(r.events())==eventset(events),'Concurrent schedule or events changed'
 assert not active_ids()&ids,'Current or next protected'
 slot=n.weekday()*24+n.hour
 for s,d,p in before:
  if p in ids:assert not(s<=slot<s+d or n.minute>=50 and s==(slot+1)%168)
 u=n.astimezone(r.UTC)
 for e in events:
  a=r.event_when(e['start_at']);b=a+dt.timedelta(hours=int(e['duration']));assert not(a<target_start(20) and target_start(14)<b),'Conflicting dated event'
  assert not(e['playlist_id'] in ids and (a<=u<b or u<=a<=u+dt.timedelta(minutes=10)))
cues={c['id']:c for c in M['cues']};assert all(type(x) is int and x>0 for x in cues) and len(cues) in range(6,13)
def check_cue(c):
 t=r.track(c['id']);assert t['artist']=='POWER RADIO' and t['own'] is True and t['private'] is True and t['title']==c['title'] and t['duration']==c['duration']
 assert r.when(c['created_start'])<=r.when(t['created_at'])<=r.when(c['created_end'])
 assert (t['type'] in ('jingle','moderation') and t.get('album')==M['cue_album'])
 if M['mode'] in ('verify-clones','bind'):assert t['type']=='moderation'
 return t
for c in cues.values():check_cue(c)
ids=list(dict.fromkeys(x for h in M['hours'] for x in h['sequence']));meta=r.tracks(ids)
assert meta[NEWS]['type']=='news' and meta[SPOT]['type']=='jingle' and meta[SPOT]['own'] is True and meta[SPOT]['private'] is True and meta[SPOT]['duration']==24
songs={};songkeys=set();plans={};used_cues=[]
for h in M['hours']:
 hour=h['hour'];slot=120+hour;seq=h['sequence'];assert len(seq)==len(set(seq)) and seq[0]==NEWS and seq.count(NEWS)==seq.count(SPOT)==1
 songmeta={x['id']:x for x in h['songs']};assert set(songmeta)=={x for x in seq if meta[x]['type']=='song'}
 assert not set(songmeta)&set(songs) and not {key(x) for x in songmeta.values()}&songkeys
 assert not set(songmeta)&BLOCK
 for tid,x in songmeta.items():
  t=meta[tid];assert t['type']=='song' and t['own'] is False and t['private'] is False and key(t)==key(x) and key(t) not in EXCLUDE
  assert all(t.get(k)==x.get(k) for k in ('artist','title','duration','album','genre','version')) and not BAD.search(' '.join(str(t.get(k) or '') for k in ('artist','title','album','genre','version'))) and not PARTY.search(' '.join(str(t.get(k) or '') for k in ('artist','title','album','genre','version'))) and not is_christmas_track(t)
  assert 1970<=x['year']<=2026 and 1<=x['rank']<=100 and (x['source']==f'https://www.offiziellecharts.de/charts/single-jahr/for-date-{x["year"]}' or (key(x) in HITS and HITS[key(x)]['source']==x['source']=='https://www.offiziellecharts.de/charts/single'))
 songkeys|={key(x) for x in songmeta.values()};songs.update(songmeta)
 hc=[x for x in seq if x in cues];assert len(hc) in (1,2) and set(hc)==set(h['cue_ids']);used_cues+=hc
 assert all(x in {NEWS,SPOT}|set(hc) or x in songmeta for x in seq)
 assert all(not r.looks_local_news(meta[x]) for x in seq)
 seqsongs=[songmeta[x] for x in seq if x in songmeta];eras=[v['year']<2000 for v in seqsongs];assert abs(sum(eras)-(len(eras)-sum(eras)))<=1 and len({key(v)[0] for v in seqsongs})==len(seqsongs)
 assert not any(len(set(eras[i:i+5]))==1 for i in range(len(eras)-4))
 total=sum(r.seconds(meta[x]) for x in seq);assert 3485<=total<=3525
 desired,at,withnews,index=r.insert(seq,meta,-999999999,115);assert abs(at-1800)<=100 and withnews>=3600 and desired[index]==-999999999
 spotoffset=sum(r.seconds(meta[x]) for x in seq[:seq.index(SPOT)]);assert abs(spotoffset-1200)<=210
 plans[slot]={'sequence':seq,'duration':total,'reserve':3600-total,'offset':at,'spot_offset':spotoffset,'title':h['title']}
 print('SAT_AFTER_HOUR',json.dumps({'slot':slot,'title':h['title'],'duration':total,'reserve':3600-total,'boundary':at,'spot_offset':spotoffset,'hash':digest(seq),'song_count':len(songmeta),'cue_ids':hc}),flush=True)
assert len(used_cues)==len(set(used_cues)) and set(used_cues)==set(cues)
# Recheck ACTUAL Saturday morning/vormittag song titles, not a stale draft.
earlier_ids=[]
for slot in range(126,134):
 e=[x for x in before if x[0]<=slot<x[0]+x[1]]
 assert len(e)==1 and e[0][0]==slot and e[0][1]==1
 earlier_ids.extend(r.order(r.api('/playlists/'+str(e[0][2]))))
early_meta=r.tracks(list(dict.fromkeys(earlier_ids)))
early_song_keys={key(q) for q in early_meta.values() if q.get('type')=='song'}
assert not songkeys&early_song_keys,'Unexpected same-day song repetition'
print('SAT_AFTER_NO_DAY_REPEATS',json.dumps({'earlier_unique_song_keys':len(early_song_keys),'afternoon_unique_song_keys':len(songkeys),'repeats':0}),flush=True)
safe_window(SOURCEIDS)
if M['mode']=='dry-run':print('SAT_AFTER_DRY_RUN_PASS; no station writes');raise SystemExit(0)
# The production phases below require separate root authorization and explicit manifest mode.
def patch_once(path,body,verified):
 r.DRY=False
 try:
  try:r.api(path,'PATCH',body)
  except Exception:
   r.DRY=True;assert verified(),'Ambiguous write; inspect, do not retry'
  r.DRY=True;assert verified()
 finally:r.DRY=True
if M['mode']=='classify-and-clone':
 for c in cues.values():
  safe_window(SOURCEIDS);t=check_cue(c)
  if t['type']=='jingle':
   tid=t['id'];patch_once('/tracks/'+str(tid),{'id':tid,'title':t['title'],'album':M['cue_album'],'artist':'POWER RADIO','type':'moderation','private':True},lambda:check_cue(c)['type']=='moderation')
  assert check_cue(c)['type']=='moderation'
 for slot,p in plans.items():
  safe_window(SOURCEIDS)
  hits={q['id'] for q in r.records(r.api('/playlists')) if q.get('title')==p['title'] and type(q.get('id')) is int};assert len(hits)<=1
  if not hits:
   r.DRY=False
   try:r.api('/playlists','POST',{'title':p['title'],'description':'Samstag: bekannte Hits aus mehreren Jahrzehnten. Moderation, laut.fm-Nachrichten, Appspot und freie Regionalnachrichtenreserve.','shuffled':False,'color':'#E6A23C' if slot<136 else '#F59E0B'})
   finally:r.DRY=True
   hits={q['id'] for q in r.records(r.api('/playlists')) if q.get('title')==p['title'] and type(q.get('id')) is int};assert len(hits)==1,'Ambiguous create; stop'
  clone=hits.pop();assert clone not in SOURCEIDS and clone not in {e[2] for e in before} and clone!=weekly['base_playlist_id'] and all(e['playlist_id']!=clone for e in events)
  safe_window(SOURCEIDS|{clone});c=r.api('/playlists/'+str(clone));assert c['title']==p['title'] and c['shuffled'] is False
  if not r.order(c):patch_once('/playlists/'+str(clone),{'entries':p['sequence']},lambda:r.order(r.api('/playlists/'+str(clone)))==p['sequence'])
  assert r.order(r.api('/playlists/'+str(clone)))==p['sequence']
  current=r.tracks(p['sequence']);actual=sum(r.seconds(current[x]) for x in p['sequence']);assert 3485<=actual<=3525
  print('SAT_AFTER_DETACHED',json.dumps({'slot':slot,'clone':clone,'hash':digest(p['sequence']),'duration':actual}),flush=True)
 safe_window(SOURCEIDS);print('SAT_AFTER_CLONE_PASS; no binding');raise SystemExit(0)
assert set(M['clones'])=={str(p) for p in plans};clones={int(k):v for k,v in M['clones'].items()};assert len(set(clones.values()))==6 and all(type(v) is int for v in clones.values())
def recheck_clones():
 for slot,clone in clones.items():
  p=plans[slot];c=r.api('/playlists/'+str(clone));assert c['title']==p['title'] and c['shuffled'] is False and r.order(c)==p['sequence'];assert clone not in {e[2] for e in before} and clone!=weekly['base_playlist_id'] and all(e['playlist_id']!=clone for e in events)
app=ast.parse(open('scripts/app_teaser_hourly.py',encoding='utf-8').read());ns={'r':r,'TID':SPOT};names={'NEW_VORMITTAG_TITLES','DAILY_HOUR_TITLES'};nodes=[n for n in app.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id in names for t in n.targets)];fixed=next(n for n in app.body if isinstance(n,ast.FunctionDef) and n.name=='valid_fixed_teasers');exec(compile(ast.Module(body=nodes+[fixed],type_ignores=[]),'tested_app_functions','exec'),ns)
assert {p['title'] for p in plans.values()}<=ns['DAILY_HOUR_TITLES']
for slot,clone in clones.items():
 p=plans[slot];seq=r.order(r.api('/playlists/'+str(clone)));mt=r.tracks(seq);offsets=ns['valid_fixed_teasers'](seq,mt,1);assert offsets is not None and len(offsets)==1
 assert p['title'].startswith(r.REGULAR) and not any(w in p['title'].lower() for w in r.SPECIAL)
safe_window(SOURCEIDS|set(clones.values()));recheck_clones()
if M['mode']=='verify-clones':print('SAT_AFTER_PREBIND_PASS');raise SystemExit(0)
assert M['mode']=='bind';after=[]
for s,d,p in before:
 if (s,d,p) in BIND:after.extend((i,1,clones[i]) for i in range(s,s+d))
 else:after.append((s,d,p))
assert len(after)==len(before)+4 and [e for e in after if e[2] not in set(clones.values())]==[e for e in before if e not in BIND]
body={'base_playlist_id':weekly['base_playlist_id'],'entries':[{'slot':s,'duration':d,'playlist_id':p} for s,d,p in after]}
def verified():
 q=r.api('/schedule');return canonical(q)==after and q['base_playlist_id']==weekly['base_playlist_id']
patch_once('/schedule',body,verified);assert eventset(r.events())==eventset(events)
for slot,clone in clones.items():assert r.order(r.api('/playlists/'+str(clone)))==plans[slot]['sequence']
print('SAT_AFTER_BIND_CONFIRMED',json.dumps({'hours':sorted(clones.items()),'removed_sources':sorted(BIND),'other_bindings_unchanged':True,'events_unchanged':True}),flush=True)
