"""Insert only the approved private AI-disclosure trailer in future in-service playlists."""
import datetime as dt, json, os, sys, hashlib
import lokalnachrichten_slot as r
TID=20843513
TITLE='Neu: Regionalnachrichten, Wetter und Verkehr'
DRY=os.environ.get('PROMO_MODE','dry')=='dry'
assert os.environ.get('PROMO_MODE') in ('dry','apply')
r.DRY=DRY
now=dt.datetime.now(r.UTC)
assert r.when('2027-01-02T06:35:00+01:00') <= now < r.when('2027-01-02T07:00:00+01:00'), 'One-time rollout window expired'
def protected(w,es):
    present=dt.datetime.now(r.BERLIN)
    hourly=present.replace(minute=0,second=0,microsecond=0)
    out={w['base_playlist_id']}
    for diff in (-1,0,1):
        t=hourly+dt.timedelta(hours=diff)
        n=t.weekday()*24+t.hour
        out.update(e['playlist_id'] for e in w['entries'] if e['slot']<=n<e['slot']+e['duration'])
        u=t.astimezone(r.UTC)
        out.update(e['playlist_id'] for e in es if r.event_when(e['start_at'])<u+dt.timedelta(hours=1) and u<r.event_when(e['start_at'])+dt.timedelta(hours=int(e['duration'])))
    return out
def event_keys(es): return set(map(r.event_key,es))
def key(seq): return hashlib.sha256(json.dumps(seq,separators=(',',':')).encode()).hexdigest()
t=r.track(TID)
assert t['title']==TITLE and t['artist']=='POWER RADIO' and t['own'] is True and t['private'] is True and t['type']=='moderation' and t['duration']==21
w=r.api('/schedule')
assert w['station_id']==1687
es=r.events()
protect=protected(w,es)
# Only current weekly program, not archived/unbound lists. Dated events remain intact;
# hourly editorial automation keeps their future copies in sync.
ids=sorted(set(e['playlist_id'] for e in w['entries']))
plan=[]; deferred=[]; done=[]
for pid in ids:
    if pid in protect:
        deferred.append([pid,'current/near future/base'])
        continue
    p=r.api('/playlists/'+str(pid)); title=p['title']; seq=r.order(p)
    low=title.lower()
    if 'krimi' in low or 'hörspiel' in low or 'live' in low or 'mitschnitte' in low or 'archiv' in low or 'top 20' in low or 'top20' in low:
        deferred.append([pid,title,'protected format']);continue
    if not (title.startswith(r.REGULAR) or 'saturday night mix' in low or 'best of music' in low or 'sunday feeling' in low):
        deferred.append([pid,title,'unrecognized format']);continue
    if TID in seq:
        done.append([pid,title,seq.count(TID)]);continue
    if p.get('shuffled') not in (False,0) or not seq:
        deferred.append([pid,title,'shuffled or empty']);continue
    meta=r.tracks(list(dict.fromkeys(seq)))
    elapsed=0; positions=[]
    for i,tid in enumerate(seq):
        elapsed+=r.seconds(meta[tid])
        # Do not place beside a moderation/news/jingle, or at the very end.
        if i+1<len(seq) and meta[tid].get('type')=='song' and meta[seq[i+1]].get('type')=='song':
            positions.append((elapsed,i+1))
    # For long sequential blocks, include once per completed hour, after :38.
    total=sum(r.seconds(meta[x]) for x in seq)
    hours=max(1,int((total+120)//3600))
    indices=[]
    for hour in range(hours):
        eligible=[(at,i) for at,i in positions if hour*3600+2280<=at<=hour*3600+3060]
        if eligible: indices.append(min(eligible,key=lambda a:abs(a[0]-(hour*3600+2520)))[1])
    if not indices:
        deferred.append([pid,title,'no safe song transition']);continue
    desired=seq[:]
    for i in reversed(indices): desired.insert(i,TID)
    assert [x for x in desired if x!=TID]==seq and desired.count(TID)==len(indices)
    assert not r.looks_local_news(t)
    plan.append((pid,title,seq,desired,indices))
    print('PLAN',json.dumps({'id':pid,'title':title,'count':len(indices),'from':key(seq),'to':key(desired)},ensure_ascii=False),flush=True)
print('DEFERRED',json.dumps(deferred,ensure_ascii=False),flush=True)
print('ALREADY',json.dumps(done,ensure_ascii=False),flush=True)
print('PLAN_TOTAL',len(plan),sum(len(x[4]) for x in plan),flush=True)
assert r.api('/schedule')==w and event_keys(r.events())==event_keys(es),'Schedule changed during plan'
# Require exact dry-run IDs/title/source order/count; recompute safe song boundaries from live durations.
fingerprint=hashlib.sha256(json.dumps([(a,b,key(c),len(e)) for a,b,c,d,e in plan],ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
print('PLAN_HASH',fingerprint,flush=True)
if DRY:
    print('DRY_RUN_PASS',flush=True);sys.exit(0)
assert fingerprint==os.environ.get('APPROVED_PLAN_HASH'), ('Plan changed',fingerprint)
for pid,title,old,desired,indices in plan:
    assert dt.datetime.now(r.UTC)<r.when('2027-01-02T06:59:30+01:00'), 'Stop before next hour'
    assert r.api('/schedule')==w and event_keys(r.events())==event_keys(es),'Schedule changed'
    assert pid not in protected(w,es),'Near-current playlist'
    p=r.api('/playlists/'+str(pid))
    assert p['title']==title and r.order(p)==old and p.get('shuffled') in (False,0),'Playlist changed'
    r.api('/playlists/'+str(pid),'PATCH',{'entries':desired})
    assert r.order(r.api('/playlists/'+str(pid)))==desired,'Readback mismatch'
    print('CONFIRMED',pid,len(indices),title,flush=True)
assert r.api('/schedule')==w and event_keys(r.events())==event_keys(es),'Schedule changed'
print('ROLLOUT_PASS',len(plan),sum(len(x[4]) for x in plan),flush=True)
