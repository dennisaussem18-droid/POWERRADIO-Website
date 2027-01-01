"""Only Jan 1 Berlin to next midnight Jan 2 event; no change to generic guard."""
import datetime as dt,json,hashlib,time,socket,urllib.error,urllib.request
import lokalnachrichten_slot as r
r.DRY=True
original=r.api
def safe_api(path,method='GET',obj=None):
    if method!='GET':return original(path,method,obj)
    for attempt in range(3):
        try:return original(path,method,obj)
        except (urllib.error.URLError,ConnectionResetError,TimeoutError,socket.timeout) as exc:
            if isinstance(exc,urllib.error.HTTPError):raise
            reason=exc.reason if isinstance(exc,urllib.error.URLError) else exc
            if not isinstance(reason,(ConnectionResetError,TimeoutError,socket.timeout)) or attempt==2:raise
            time.sleep(2 if attempt==0 else 5)
r.api=safe_api
M=json.load(open('radio/localnews-20270102-00h-crossmidnight.json',encoding='utf-8'))
assert set(M)=={'schema','mode','local_date','local_hour','track_id','expected_source_id','expected_source_title','expected_source_hash','checked_at','expires_at','source_urls','replace_track_id'}
assert M['schema']==1 and M['mode'] in ('dry-run','book')
assert M['local_date']=='2027-01-02' and M['local_hour']==0 and M['replace_track_id'] is None
DATE=dt.date(2027,1,2);PREVIOUS=dt.date(2027,1,1);SLOT=dt.datetime.combine(DATE,dt.time(0),r.BERLIN).astimezone(r.UTC)
SID=557235;TITLE='Gemischt in die Nacht – Radiohits Stunde 07 – 20261128-1147 – Werbung 556568'
SOURCE_HASH='6ccd926f47e952f517a4417a53fae97c2ecc3be8502d9aafa90b45f657e89144'
assert M['expected_source_id']==SID and M['expected_source_title']==TITLE and M['expected_source_hash']==SOURCE_HASH
TID=M['track_id'];assert type(TID) is int and TID>0 and TID!=20840703
assert len(set(M['source_urls']))>=4 and len(M['source_urls'])<=20 and all(isinstance(s,str) and s.startswith('https://') for s in M['source_urls'])
checked=r.when(M['checked_at']);expiry=r.when(M['expires_at'])
def freshness():
    now=dt.datetime.now(r.UTC)
    assert now.astimezone(r.BERLIN).date()==PREVIOUS and DATE==PREVIOUS+dt.timedelta(days=1)
    assert now<SLOT-dt.timedelta(minutes=4) and SLOT<now+dt.timedelta(hours=3),'Exact upcoming next local midnight only'
    assert checked<=now+dt.timedelta(minutes=1) and now-checked<=dt.timedelta(minutes=30) and 0<(expiry-checked).total_seconds()<=7200,'Current explicit editorial check required'
freshness()
w=r.api('/schedule'); es=r.events(); source=r.api('/playlists/'+str(SID)); seq=r.order(source)
digest=lambda x:hashlib.sha256(json.dumps(x,separators=(',',':')).encode()).hexdigest()
assert [(e['slot'],int(e['duration']),e['playlist_id']) for e in w['entries'] if e['slot']<=120<e['slot']+e['duration']]==[(120,1,SID)]
assert source['title']==TITLE and source['title'].startswith(r.REGULAR) and not any(x in TITLE.lower() for x in r.SPECIAL) and source['shuffled'] is False
assert digest(seq)==SOURCE_HASH and seq[0]==1 and seq.count(1)==1 and seq.count(20838651)==1
meta=r.tracks(seq);t=r.track(TID);r.own_news(t,DATE)
assert all(not r.looks_local_news(meta[x]) for x in seq)
desired,off,total,i=r.insert(seq,meta,TID,t['duration']);assert abs(off-1800)<=100 and total>=3600 and desired.count(TID)==1
estimated=SLOT+dt.timedelta(seconds=off);assert estimated+dt.timedelta(seconds=t['duration']+120)<=expiry
def overlap(e):
    return r.event_when(e['start_at'])<SLOT+dt.timedelta(hours=1) and SLOT<r.event_when(e['start_at'])+dt.timedelta(hours=int(e['duration']))
assert not any(overlap(e) for e in es),'Target hour already has an event; no duplicate or overwrite'
names=r.dated_title_options('Gemischt in die Nacht',DATE,0)
def matches():
    return {p['id']:p['title'] for p in r.records(r.api('/playlists')) if type(p.get('id')) is int and p.get('title') in names}
hits=matches();assert len(hits)<=1
PID=next(iter(hits)) if hits else None
def active():
    with urllib.request.urlopen(urllib.request.Request('https://api.laut.fm/station/powerradio',headers={'User-Agent':'POWER RADIO midnight regional booking'}),timeout=10) as f:j=json.load(f)
    current=j.get('current_playlist',{}).get('id');nxt=j.get('next_playlist',{}).get('id')
    assert type(current) is int and type(nxt) is int and current!=SID
    if PID:assert PID not in {current,nxt}
    return sorted({current,nxt})
def target_status():
    assert PID and PID!=SID and PID!=w['base_playlist_id'] and not any(e['playlist_id']==PID for e in w['entries']) and not any(e['playlist_id']==PID for e in es)
    p=r.api('/playlists/'+str(PID));assert p['title']==names[0] and p['shuffled'] is False
    return r.order(p)
before=target_status() if PID else []
assert not before or before==desired,'Existing detached target content differs; do not overwrite'
def recheck(expected_order=None):
    freshness()
    assert r.api('/schedule')==w and set(map(r.event_key,r.events()))==set(map(r.event_key,es))
    assert r.order(r.api('/playlists/'+str(SID)))==seq
    if PID and expected_order is not None:assert target_status()==expected_order
    if PID:assert matches()=={PID:names[0]}
    else:assert not matches()
    return active()
active_ids=recheck(before if PID else None)
print('MIDNIGHT_DRY_PLAN',json.dumps({'mode':M['mode'],'source':SID,'source_hash':SOURCE_HASH,'target':PID,'track':TID,'current_next':active_ids,'duration':total,'estimated':estimated.astimezone(r.BERLIN).isoformat(),'sequence_hash':digest(desired),'prior_event_count':len(es),'before_target_entries':len(before)},ensure_ascii=False),flush=True)
if M['mode']=='dry-run':
    print('MIDNIGHT_CROSS_DATE_DRY_PASS; no station mutations');raise SystemExit(0)
assert M['mode']=='book';recheck(before if PID else None)
def mutate_once(path,method,body,readback):
    r.DRY=False
    try:
        try:r.api(path,method,body)
        except Exception:
            r.DRY=True
            assert readback(),'Ambiguous mutation; verify manually; never retry'
        r.DRY=True
        assert readback()
    finally:r.DRY=True
if PID is None:
    mutate_once('/playlists','POST',{'title':names[0],'color':'#28505e','description':'Einmalig geprüfte Regionalnachrichten am 02.01.2027, 00 Uhr','shuffled':False},lambda:len(matches())==1)
    hits=matches();assert len(hits)==1;PID=next(iter(hits));assert target_status()==[]
recheck(before)
if before!=desired:
    assert before==[];mutate_once('/playlists/'+str(PID),'PATCH',{'entries':desired},lambda:target_status()==desired)
recheck(desired)
def eventread():
    fresh=r.events();event=[e for e in fresh if e['playlist_id']==PID and r.event_when(e['start_at'])==SLOT and int(e['duration'])==1]
    return event if len(event)==1 and set(map(r.event_key,fresh))==set(map(r.event_key,es))|{r.event_key(event[0])} else []
mutate_once('/schedule/events','POST',{'id':0,'playlist_id':PID,'start_at':SLOT.strftime('%Y-%m-%d %H:%M'),'duration':1},lambda:bool(eventread()))
event=eventread();assert len(event)==1
assert r.api('/schedule')==w and r.order(r.api('/playlists/'+str(SID)))==seq and target_status()==desired
print('MIDNIGHT_CROSS_DATE_CONFIRMED',event[0]['id'],'PLAYLIST',PID,'TRACK',TID,'ESTIMATED START',estimated.astimezone(r.BERLIN).isoformat(),flush=True)
