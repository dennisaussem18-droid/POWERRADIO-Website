"""Exact one-off 21h bulletin, one acknowledged adjacent-song swap in detached dated hour only."""
import datetime as dt, json, hashlib, sys
import lokalnachrichten_slot as r
M=json.load(open('radio/localnews-20270101-21h-adjacent.json',encoding='utf-8'))
assert set(M)=={'schema','mode','local_date','local_hour','track_id','expected_source_id','expected_source_title','checked_at','expires_at','source_urls','source_hash','swap_pos','swap_ids'}
assert M['schema']==1 and M['mode'] in ('dry-run','book')
r.DRY=True
assert M['local_date']=='2027-01-01' and M['local_hour']==21 and M['track_id']==20840703 and M['expected_source_id']==562958
assert M['expected_source_title']=='POWER RADIO – Friday Dance Classics 2026-12-25 Stunde 8 – 51779068366'
assert M['source_hash']=='e7561c4b28bf9ff1a60d4503b33f4de3191bbe753f8b18e1da5e91fea8b5b764'
assert M['swap_pos']==11 and M['swap_ids']==[3633151,155365]
date=dt.date.fromisoformat(M['local_date']);slot=dt.datetime.combine(date,dt.time(21),r.BERLIN).astimezone(r.UTC)
checked=r.when(M['checked_at']);expiry=r.when(M['expires_at']);now=dt.datetime.now(r.UTC)
assert date==now.astimezone(r.BERLIN).date() and now<slot-dt.timedelta(minutes=4) and slot<now+dt.timedelta(hours=3)
assert checked<=now+dt.timedelta(minutes=1) and now-checked<=dt.timedelta(minutes=30) and 0<(expiry-checked).total_seconds()<=7200
assert 4<=len(set(M['source_urls']))<=20 and all(isinstance(s,str) and s.startswith('https://') for s in M['source_urls'])
sourceid=M['expected_source_id']; newsid=M['track_id']
weekly=r.api('/schedule'); es=r.events()
assert [(e['slot'],int(e['duration']),e['playlist_id']) for e in weekly['entries'] if e['slot']<=117<e['slot']+int(e['duration'])]==[(117,1,sourceid)]
p=r.api('/playlists/'+str(sourceid));seq=r.order(p);meta=r.tracks(seq)
assert p['title']==M['expected_source_title'] and p['shuffled'] is False
assert hashlib.sha256(json.dumps(seq,separators=(',',':')).encode()).hexdigest()==M['source_hash']
assert seq[0]==1 and seq.count(1)==1 and seq.count(20838651)==1 and len(seq)==len(set(seq))
assert not any(r.looks_local_news(meta[x]) for x in seq)
t=r.track(newsid);r.own_news(t,date);assert t['duration']==114
i=M['swap_pos'];assert seq[i:i+2]==M['swap_ids'] and all(meta[x]['type']=='song' for x in seq[i:i+2])
alt=seq.copy();alt[i],alt[i+1]=alt[i+1],alt[i]
assert sorted(alt)==sorted(seq) and all(alt[j]==x for j,x in enumerate(seq) if j not in (i,i+1))
assert all(alt[j]==x for j,x in enumerate(seq) if meta[x]['type']!='song')
desired,elapsed,total,index=r.insert(alt,meta,newsid,r.seconds(t))
assert len(desired)==len(seq)+1 and desired.count(newsid)==1 and [x for x in desired if x!=newsid]==alt
assert abs(elapsed-1800)<=100 and total>=3600 and index==12
assert alt[index-1]==155365 and alt[index]==3633151
spot_offset=sum(r.seconds(meta[x]) for x in alt[:alt.index(20838651)])
assert spot_offset==sum(r.seconds(meta[x]) for x in seq[:seq.index(20838651)])
estimate=slot+dt.timedelta(seconds=elapsed)
assert estimate+dt.timedelta(seconds=r.seconds(t)+120)<=expiry
title,legacy=r.dated_title_options('POWER RADIO – Friday Dance Classics',date,21)
pids={q['id']:q['title'] for q in r.records(r.api('/playlists')) if type(q.get('id')) is int and q.get('title') in (title,legacy)}
assert len(pids)<=1
pid=next(iter(pids)) if pids else None
overlaps=[e for e in es if r.event_when(e['start_at'])<slot+dt.timedelta(hours=1) and slot<r.event_when(e['start_at'])+dt.timedelta(hours=int(e['duration']))]
assert not overlaps,'Existing dated target event, stop (never double book)'
if pid is not None:
    assert pid!=sourceid and pid!=weekly['base_playlist_id'] and all(e['playlist_id']!=pid for e in weekly['entries']) and all(e['playlist_id']!=pid for e in es)
    q=r.api('/playlists/'+str(pid));assert q['title']==pids[pid] and q['shuffled'] is False
    old=r.order(q);assert old in ([],desired),'Existing detached target differs; no overwrite'
else:old=[]
def recheck():
    assert dt.datetime.now(r.UTC)<slot-dt.timedelta(minutes=2)
    assert r.api('/schedule')==weekly and set(map(r.event_key,r.events()))==set(map(r.event_key,es))
    assert r.order(r.api('/playlists/'+str(sourceid)))==seq
recheck()
print('ADJACENT_PLAN',json.dumps({'source':sourceid,'swap_ids':M['swap_ids'],'swap_pos0':i,'estimated':estimate.astimezone(r.BERLIN).isoformat(),'expiry':expiry.astimezone(r.BERLIN).isoformat(),'duration':total,'deviation':elapsed-1800,'appspot_offset':spot_offset,'track':newsid,'playlist':pid,'sequence':desired},ensure_ascii=False),flush=True)
if M['mode']=='dry-run':
    print('ADJACENT_DRY_PASS; no station writes',flush=True);raise SystemExit(0)
assert M['mode']=='book';recheck()
if pid is None:
    r.DRY=False
    try:r.api('/playlists','POST',{'title':title,'color':'#28505e','description':'Einmalig geprüfte POWER RADIO Lokalnachrichten, 2027-01-01 21 Uhr; minimaler Songwechsel für :30','shuffled':False})
    finally:r.DRY=True
    hits={q['id'] for q in r.records(r.api('/playlists')) if q.get('title')==title and type(q.get('id')) is int}
    assert len(hits)==1,'Ambiguous create; do not retry'
    pid=hits.pop();assert r.order(r.api('/playlists/'+str(pid)))==[]
assert pid!=sourceid and pid!=weekly['base_playlist_id'] and all(e['playlist_id']!=pid for e in weekly['entries']) and all(e['playlist_id']!=pid for e in es)
recheck()
if old!=desired:
    r.DRY=False
    try:r.api('/playlists/'+str(pid),'PATCH',{'entries':desired})
    finally:r.DRY=True
assert r.order(r.api('/playlists/'+str(pid)))==desired
recheck()
r.DRY=False
try:r.api('/schedule/events','POST',{'id':0,'playlist_id':pid,'start_at':slot.strftime('%Y-%m-%d %H:%M'),'duration':1})
finally:r.DRY=True
fresh=r.events(); event=[e for e in fresh if e['playlist_id']==pid and r.event_when(e['start_at'])==slot and int(e['duration'])==1]
assert len(event)==1 and set(map(r.event_key,fresh))==set(map(r.event_key,es))|{r.event_key(event[0])}
assert r.api('/schedule')==weekly and r.order(r.api('/playlists/'+str(sourceid)))==seq and r.order(r.api('/playlists/'+str(pid)))==desired
print('CONFIRMED DATED LOCAL NEWS',event[0]['id'],'PLAYLIST',pid,'TRACK',newsid,'ESTIMATED START',estimate.astimezone(r.BERLIN).isoformat(),'ONE ADJACENT SONG SWAP ONLY',flush=True)
