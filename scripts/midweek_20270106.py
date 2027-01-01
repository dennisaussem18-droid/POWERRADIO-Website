"""Guarded exact 06/07 January Wednesday Midweek and Thursday night plan.
No station mutation in dry-run. Clone mode detached only. Bind separately.
Music IDs refer only to existing authorized laut.fm metadata, no audio downloads.
"""
import json,datetime as dt,hashlib,sys,re,ast,urllib.request
from zoneinfo import ZoneInfo
import lokalnachrichten_slot as r
BERLIN=ZoneInfo('Europe/Berlin');DATE=dt.date(2027,1,6);SPOT=20838651
M=json.load(open('radio/midweek-20270106.json',encoding='utf-8'))
assert M['schema']==1 and M['date']==str(DATE) and M['mode'] in ('dry-run','classify-and-clone','adjust-dry','adjust-detached','verify-clones','bind')
assert M['theme']=='Songs, die jeder mitsingen kann'
assert M['old']['id']==555406 and M['old']['slot']==70 and M['old']['hours']==8
assert {h['slot'] for h in M['hours']}==set(range(70,78)) and len(M['hours'])==8
assert len(M['sources'])==18 and len(M['cues'])==2
assert [h['title'] for h in M['hours']]==[f'POWER RADIO – Midweek Mix – Mittwoch – {i} Uhr' for i in (22,23)]+[f'Gemischt in die Nacht – Donnerstag – {i:02d} Uhr' for i in range(6)]
r.DRY=True
# Bounded transport recovery only for idempotent GET on transient reset/timeout.
# Never reissue a POST/PATCH; existing ambiguous-write guard independently reads back.
import time, socket, urllib.error
_original_api=r.api
def resilient_api(path,method='GET',obj=None):
    if method!='GET':return _original_api(path,method,obj)
    for attempt in range(3):
        try:return _original_api(path,method,obj)
        except (urllib.error.URLError,ConnectionResetError,TimeoutError,socket.timeout) as exc:
            if isinstance(exc,urllib.error.HTTPError):raise
            reason=exc.reason if isinstance(exc,urllib.error.URLError) else exc
            if not isinstance(reason,(ConnectionResetError,TimeoutError,socket.timeout)):raise
            if attempt==2:raise
            time.sleep(2 if attempt==0 else 5)
r.api=resilient_api
def digest(seq):return hashlib.sha256(json.dumps(seq,separators=(',',':')).encode()).hexdigest()
def canonical(s):return [(e['slot'],int(e['duration']),e['playlist_id']) for e in s['entries']]
def eventset(es):return set(map(r.event_key,es))
def now():return dt.datetime.now(dt.timezone.utc)
START=dt.datetime.combine(DATE,dt.time(22),BERLIN).astimezone(dt.timezone.utc)
END=START+dt.timedelta(hours=8)
weekly=r.api('/schedule'); events=r.events(); before=canonical(weekly)
target=(70,8,555406)
assert [e for e in before if e[0]<78 and e[0]+e[1]>70]==[target], 'Exact target binding not present'
assert weekly['base_playlist_id']!=555406
def active_ids():
    with urllib.request.urlopen(urllib.request.Request('https://api.laut.fm/station/powerradio',headers={'User-Agent':'POWER RADIO Midweek planning'}),timeout=10) as f:j=json.load(f)
    ids={j.get('current_playlist',{}).get('id'),j.get('next_playlist',{}).get('id')}
    assert all(type(x) is int for x in ids),'Current and next not verified'
    return ids
def safe(ids):
    n=now();assert dt.datetime(2027,1,1,tzinfo=dt.timezone.utc)<=n<START-dt.timedelta(minutes=20)
    assert r.api('/schedule')==weekly and eventset(r.events())==eventset(events),'Concurrent schedule changed'
    assert not active_ids()&ids,'Current or next protected'
    for e in events:
        start=r.event_when(e['start_at']);end=start+dt.timedelta(hours=int(e['duration']))
        assert not(start<END and START<end),'Existing dated event overlaps target'
        assert not(e['playlist_id'] in ids and (start<=n<end or n<=start<=n+dt.timedelta(minutes=10))),'Active/imminent event protected'
old=M['old'];oldseq=r.order(r.api('/playlists/555406'))
assert len(oldseq)==old['entries']==383 and digest(oldseq)==old['hash']
def read_sources():
    p=r.api('/playlists/555406')
    assert p['title']==old['title']=='Live Mitschnitte' and p['shuffled'] is False and digest(r.order(p))==old['hash']
    pool=set()
    for item in M['sources']:
        p=r.api('/playlists/'+str(item['id']));seq=r.order(p)
        assert p['title']==item['title'] and p['shuffled'] is False and len(seq)==item['entries'] and digest(seq)==item['hash']
        pool.update(seq)
    return pool
pool=read_sources()
cues={c['id']:c for c in M['cues']}
assert len(cues)==2 and {c['hour'] for c in cues.values()}=={22,23}
def check_cue(c):
    t=r.track(c['id'])
    assert t['id']==c['id'] and t['title']==c['title']==f"Midweek Mix Mittwoch {c['hour']} Uhr" and t['artist']=='POWER RADIO'
    assert t['own'] is True and t['private'] is True and t['duration']==c['duration']
    assert r.when(c['created_start'])<=r.when(t['created_at'])<=r.when(c['created_end'])
    assert t['type'] in ('jingle','moderation') and t.get('album')==M['cue_album']
    if M['mode'] in ('adjust-dry','adjust-detached','verify-clones','bind'):assert t['type']=='moderation'
    return t
for c in cues.values():check_cue(c)
all_ids=list(dict.fromkeys(x for h in M['hours'] for x in h['sequence']))
meta=r.tracks(all_ids)
assert meta[1]['type']=='news' and meta[1]['title']=='Nachrichten & Wetter' and meta[1]['artist']=='laut.fm'
assert 161<=r.seconds(meta[1])<=167,'ID1 outside the observed tested national bulletin range; defer'
print('MIDWEEK_ID1',meta[1]['duration'],flush=True)
spot=meta[SPOT]
assert spot['title']=='POWER RADIO App – Dein Lieblingsradio immer dabei' and spot['duration']==24 and spot['private'] is True and spot['own'] is True and spot['type']=='jingle'
music={a[0]:a for a in M['music']};assert set(music)<=pool
assert len(music)==len(M['music'])
norm=lambda s:re.sub(r'[^\w]+','',s.casefold())
keys=set()
for tid,v in music.items():
    t=meta[tid];assert [tid,t['artist'],t['title'],t['duration'],t['type'],t['own'],t['private'],t.get('album'),t.get('release_year')]==v
    assert t['type']=='song' and t['own'] is False and t['private'] is False
    assert tid not in {19986501,4565146} and not re.search(r'live|remix|christmas|schlager|karneval|radio pankow|weihnacht|karaoke',str(t['title'])+' '+str(t.get('album')),re.I)
    k=(norm(t['artist']),norm(t['title']));assert k not in keys;keys.add(k)
music_used=[]; plans={}
for h in M['hours']:
    slot=h['slot'];seq=h['sequence']
    assert seq[0]==1 and seq.count(1)==seq.count(SPOT)==1 and len(seq)==len(set(seq))
    assert all(x in set(music)|{1,SPOT,19893862,19849290}|set(cues) for x in seq)
    assert all(not r.looks_local_news(meta[x]) for x in seq)
    assert 19896219 not in seq
    expected=[c['id'] for c in cues.values() if c['hour']==slot-48]
    assert [x for x in seq if x in cues]==expected
    for j in (19893862,19849290):
        if j in seq:
            t=meta[j];assert t['type']=='jingle' and t['private'] is True and t['own'] is True
    songs=[x for x in seq if x in music];music_used.extend(songs)
    assert all(norm(meta[a]['artist'])!=norm(meta[b]['artist']) for a,b in zip(songs,songs[1:]))
    total=sum(r.seconds(meta[x]) for x in seq)
    assert 3486<=total<=3510 and 90<=3600-total<=114
    _,off,d,_=r.insert(seq,meta,-999999999,114)
    spot_offset=sum(r.seconds(meta[x]) for x in seq[:seq.index(SPOT)])
    assert abs(off-1800)<=100 and abs(spot_offset-1200)<=900 and d>=3600
    plans[slot]=h
    print('MIDWEEK_HOUR',json.dumps({'slot':slot,'title':h['title'],'duration':total,'reserve':3600-total,'boundary':off,'spot_offset':spot_offset,'songs':len(songs),'hash':digest(seq)},ensure_ascii=False),flush=True)
assert len(music_used)==len(set(music_used))==len(music) and set(music_used)==set(music)
safe({555406})
if M['mode']=='dry-run':
    print('MIDWEEK_DRY_PASS; no station writes');sys.exit(0)
def patch_once(path,body,verified):
    r.DRY=False
    try:
        try:r.api(path,'PATCH',body)
        except Exception:
            r.DRY=True
            assert verified(),'Ambiguous write not retried'
        r.DRY=True;assert verified()
    finally:r.DRY=True
def check_detached(pid,h,filled=True):
    assert pid!=555406 and pid!=weekly['base_playlist_id'] and pid not in {e[2] for e in before} and all(e['playlist_id']!=pid for e in events)
    p=r.api('/playlists/'+str(pid));assert p['title']==h['title'] and p['shuffled'] is False
    if filled:assert r.order(p)==h['sequence']
    return r.order(p)
if M['mode'] in ('adjust-dry','adjust-detached'):
    clones={int(k):v for k,v in M['clones'].items()}
    assert clones=={i:565108+i-70 for i in range(70,78)}
    prior_seq={int(k):v for k,v in M['adjustments'].items()}
    assert set(prior_seq)=={70,71,75}
    assert plans[70]['sequence']==[19849290 if x==19893862 else x for x in prior_seq[70]] and prior_seq[70].count(19893862)==1 and 19849290 not in prior_seq[70]
    assert plans[71]['sequence']==prior_seq[71][:1]+[19893862]+prior_seq[71][1:] and 19893862 not in prior_seq[71]
    assert plans[75]['sequence']==prior_seq[75][:1]+[19849290]+prior_seq[75][1:] and 19849290 not in prior_seq[75]
    assert meta[19893862]['duration']==3 and meta[19849290]['duration']==20
    for slot,h in plans.items():
        current=check_detached(clones[slot],h,False)
        assert current==prior_seq.get(slot,h['sequence']),'Detached original or unaffected clone changed'
    safe({555406}|set(clones.values()));read_sources()
    if M['mode']=='adjust-dry':
        print('MIDWEEK_ADJUST_DRY_PASS only three exact detached jingle corrections',flush=True);sys.exit(0)
    for slot in (70,71,75):
        h=plans[slot];pid=clones[slot]
        safe({555406}|set(clones.values()))
        assert check_detached(pid,h,False)==prior_seq[slot]
        patch_once('/playlists/'+str(pid),{'entries':h['sequence']},lambda:r.order(r.api('/playlists/'+str(pid)))==h['sequence'])
        check_detached(pid,h)
        print('MIDWEEK_ADJUSTED',slot,pid,digest(h['sequence']),flush=True)
    for slot,h in plans.items():check_detached(clones[slot],h)
    safe({555406}|set(clones.values()));read_sources()
    print('MIDWEEK_ADJUST_PASS; exact three detached corrections only; no schedule write',flush=True);sys.exit(0)
if M['mode']=='classify-and-clone':
    for c in cues.values():
        safe({555406});t=check_cue(c);tid=t['id']
        if t['type']=='jingle':patch_once('/tracks/'+str(tid),{'id':tid,'title':t['title'],'artist':'POWER RADIO','album':M['cue_album'],'type':'moderation','private':True},lambda:check_cue(c)['type']=='moderation')
        assert check_cue(c)['type']=='moderation'
    for slot,h in plans.items():
        safe({555406});read_sources()
        hits={p['id'] for p in r.records(r.api('/playlists')) if p.get('title')==h['title'] and type(p.get('id')) is int}
        assert len(hits)<=1
        if not hits:
            r.DRY=False
            try:r.api('/playlists','POST',{'title':h['title'],'description':'Midweek Mix: Songs, die jeder mitsingen kann' if slot<72 else 'Gemischt in die Nacht; bekannte Hits und frische Nachrichten zur halben Stunde','color':'#5258A6' if slot<72 else '#253D61','shuffled':False})
            finally:r.DRY=True
            hits={p['id'] for p in r.records(r.api('/playlists')) if p.get('title')==h['title'] and type(p.get('id')) is int}
            assert len(hits)==1,'Ambiguous create; never retry'
        clone=hits.pop();seq=check_detached(clone,h,False);safe({555406,clone})
        if not seq:patch_once('/playlists/'+str(clone),{'entries':h['sequence']},lambda:r.order(r.api('/playlists/'+str(clone)))==h['sequence'])
        check_detached(clone,h)
        print('MIDWEEK_DETACHED',slot,clone,digest(h['sequence']),flush=True)
    safe({555406});read_sources();print('MIDWEEK_CLONES_PASS; no schedule write');sys.exit(0)
clones={int(k):v for k,v in M['clones'].items()}
assert set(clones)==set(plans) and len(set(clones.values()))==8
for slot,pid in clones.items():check_detached(pid,plans[slot])
# Production app and news compatibility MUST already exist before prebind.
app=ast.parse(open('scripts/app_teaser_hourly.py',encoding='utf-8').read())
ns={'r':r,'TID':SPOT};names={'NEW_VORMITTAG_TITLES','DAILY_HOUR_TITLES'}
nodes=[n for n in app.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id in names for t in n.targets)]
fixed=next(n for n in app.body if isinstance(n,ast.FunctionDef) and n.name=='valid_fixed_teasers')
exec(compile(ast.Module(body=nodes+[fixed],type_ignores=[]),'tested_app_functions','exec'),ns)
assert {p['title'] for p in plans.values()}<=ns['DAILY_HOUR_TITLES']
for h in plans.values():
    assert h['title'].startswith(r.REGULAR) and not any(w in h['title'].lower() for w in r.SPECIAL)
    assert ns['valid_fixed_teasers'](h['sequence'],meta,1) is not None
    assert ns['valid_fixed_teasers'](h['sequence'],meta,2) is None
safe({555406}|set(clones.values()));read_sources()
print('MIDWEEK_SNAPSHOT',json.dumps({'weekly_hash':digest(before),'bindings':len(before),'base':weekly['base_playlist_id'],'current_next':sorted(active_ids()),'exact_target':target,'event_count':len(events),'event_hash':digest(sorted([e['id'],e['playlist_id'],r.event_when(e['start_at']).isoformat(),int(e['duration'])] for e in events))},ensure_ascii=False),flush=True)
if M['mode']=='verify-clones':print('MIDWEEK_PREBIND_PASS');sys.exit(0)
assert M['mode']=='bind' and M['expected_weekly_hash']==digest(before)
assert M['expected_event_hash']==digest(sorted([e['id'],e['playlist_id'],r.event_when(e['start_at']).isoformat(),int(e['duration'])] for e in events)),'Dated event baseline changed after prebind; stop'
after=[]
for e in before:
    if e==target:after.extend((i,1,clones[i]) for i in range(70,78))
    else:after.append(e)
assert len(after)==len(before)+7
assert [e for e in before if e!=target]==[e for e in after if e[2] not in set(clones.values())]
safe({555406}|set(clones.values()))
body={'base_playlist_id':weekly['base_playlist_id'],'entries':[{'slot':s,'duration':d,'playlist_id':p} for s,d,p in after]}
def verified():
    w=r.api('/schedule');return canonical(w)==after and w['base_playlist_id']==weekly['base_playlist_id']
patch_once('/schedule',body,verified)
assert eventset(r.events())==eventset(events)
read_sources()
for slot,pid in clones.items():assert r.order(r.api('/playlists/'+str(pid)))==plans[slot]['sequence']
print('MIDWEEK_BIND_CONFIRMED',json.dumps({'hours':sorted(clones.items()),'source_unchanged':True,'events_unchanged':True,'other_bindings_unchanged':True},ensure_ascii=False),flush=True)
