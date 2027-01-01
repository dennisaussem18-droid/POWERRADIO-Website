"""Recover only the exact existing detached 23h dated clone; event POST once."""
import json,datetime as dt,hashlib,time,socket,urllib.error,urllib.request
import lokalnachrichten_slot as r
r.DRY=True
original=r.api
def safe(path,method='GET',obj=None):
    if method!='GET':return original(path,method,obj)
    for attempt in range(3):
        try:return original(path,method,obj)
        except (urllib.error.URLError,ConnectionResetError,TimeoutError,socket.timeout) as exc:
            if isinstance(exc,urllib.error.HTTPError):raise
            reason=exc.reason if isinstance(exc,urllib.error.URLError) else exc
            if not isinstance(reason,(ConnectionResetError,TimeoutError,socket.timeout)) or attempt==2:raise
            time.sleep(2 if attempt==0 else 5)
r.api=safe
m=json.load(open('radio/localnews-20270101-23h-eventonly.json',encoding='utf-8'))
assert m['mode'] in ('dry-run','book') and m['schema']==1
assert m['local_date']=='2027-01-01' and m['local_hour']==23 and m['track_id']==20840703
assert m['expected_source_id']==557234 and m['expected_target_id']==565141 and m['replace_track_id'] is None
assert len(set(m['source_urls']))>=4 and all(s.startswith('https://') for s in m['source_urls'])
date=dt.date.fromisoformat(m['local_date']);slot=dt.datetime.combine(date,dt.time(23),r.BERLIN).astimezone(r.UTC)
checked=r.when(m['checked_at']);expiry=r.when(m['expires_at'])
def freshness():
    now=dt.datetime.now(r.UTC)
    assert date==now.astimezone(r.BERLIN).date() and now<slot-dt.timedelta(minutes=4) and slot<now+dt.timedelta(hours=3)
    assert checked<=now+dt.timedelta(minutes=1) and now-checked<=dt.timedelta(minutes=30) and 0<(expiry-checked).total_seconds()<=7200
freshness()
w=r.api('/schedule');es=r.events();sourceid=m['expected_source_id'];targetid=m['expected_target_id'];tid=m['track_id']
assert [(e['slot'],int(e['duration']),e['playlist_id']) for e in w['entries'] if e['slot']<=119<e['slot']+e['duration']]==[(119,1,sourceid)]
assert not any(e['playlist_id']==targetid for e in w['entries']) and w['base_playlist_id']!=targetid
assert not any(e['playlist_id']==targetid for e in es)
assert not any(r.event_when(e['start_at'])<slot+dt.timedelta(hours=1) and slot<r.event_when(e['start_at'])+dt.timedelta(hours=int(e['duration'])) for e in es)
source=r.api('/playlists/'+str(sourceid));seq=r.order(source)
digest=lambda seq:hashlib.sha256(json.dumps(seq,separators=(',',':')).encode()).hexdigest()
assert source['title']==m['expected_source_title'] and source['title'].startswith(r.REGULAR) and not any(word in source['title'].lower() for word in r.SPECIAL)
assert source['shuffled'] is False and digest(seq)==m['expected_source_hash'] and seq[0]==1 and seq.count(20838651)==1
meta=r.tracks(seq);t=r.track(tid);r.own_news(t,date)
assert all(not r.looks_local_news(meta[x]) for x in seq)
desired,off,total,i=r.insert(seq,meta,tid,t['duration']);assert desired==m['expected_target_sequence'] and desired.count(tid)==1
estimated=slot+dt.timedelta(seconds=off);assert estimated+dt.timedelta(seconds=t['duration']+120)<=expiry
names=r.dated_title_options('Gemischt in die Nacht',date,23)
assert m['expected_target_title']==names[0]
hits={p['id']:p['title'] for p in r.records(r.api('/playlists')) if type(p.get('id')) is int and p.get('title') in names}
assert hits=={targetid:m['expected_target_title']}
def current_next():
    with urllib.request.urlopen(urllib.request.Request('https://api.laut.fm/station/powerradio',headers={'User-Agent':'POWER RADIO 23h regional booking'}),timeout=10) as f:j=json.load(f)
    ids={j.get('current_playlist',{}).get('id'),j.get('next_playlist',{}).get('id')}
    assert all(type(x) is int for x in ids) and targetid not in ids and j['current_playlist']['id']!=sourceid
    return sorted(ids)
def target_exact():
    p=r.api('/playlists/'+str(targetid));return p['title']==m['expected_target_title'] and p['shuffled'] is False and r.order(p)==desired
def recheck():
    freshness()
    assert r.api('/schedule')==w and set(map(r.event_key,r.events()))==set(map(r.event_key,es))
    assert r.order(r.api('/playlists/'+str(sourceid)))==seq and target_exact()
    return current_next()
active=recheck()
print('EVENT_ONLY_PLAN',json.dumps({'source':sourceid,'target':targetid,'track':tid,'current_next':active,'estimated':estimated.astimezone(r.BERLIN).isoformat(),'sequence_hash':digest(desired),'duration':total,'prior_event_count':len(es),'mode':m['mode']},ensure_ascii=False),flush=True)
if m['mode']=='dry-run':
    print('EVENT_ONLY_DRY_PASS; no station writes');raise SystemExit(0)
assert m['mode']=='book'
recheck()
r.DRY=False
problem=None
try:r.api('/schedule/events','POST',{'id':0,'playlist_id':targetid,'start_at':slot.strftime('%Y-%m-%d %H:%M'),'duration':1})
except Exception as exc:problem=exc
finally:r.DRY=True
fresh=r.events();event=[e for e in fresh if e['playlist_id']==targetid and r.event_when(e['start_at'])==slot and int(e['duration'])==1]
assert len(event)==1,'Event POST not verified; no retry'
assert set(map(r.event_key,fresh))==set(map(r.event_key,es))|{r.event_key(event[0])}
assert r.api('/schedule')==w and r.order(r.api('/playlists/'+str(sourceid)))==seq and target_exact()
print('EVENT_ONLY_CONFIRMED',event[0]['id'],'PLAYLIST',targetid,'TRACK',tid,'ESTIMATED START',estimated.astimezone(r.BERLIN).isoformat(),flush=True)
