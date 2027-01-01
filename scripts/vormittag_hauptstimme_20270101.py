"""Exact, guarded Vormittag migration. No music fetch; only metadata and station-user authorized tracks."""
import datetime as dt, json, hashlib, sys, re, urllib.request
from zoneinfo import ZoneInfo
import lokalnachrichten_slot as r
BERLIN=ZoneInfo('Europe/Berlin')
SPOT=20838651
M=json.load(open('radio/vormittag-hauptstimme-20270101.json',encoding='utf-8'))
assert M['schema']==1 and M['mode'] in ('dry-run','classify-and-clone','verify-clones','bind')
assert M['date']=='2027-01-01'
assert len(M['mapping'])==14 and len(M['sources'])==7
assert [x['index'] for x in M['mapping']]==list(range(1,15))
assert all(type(x['new_id']) is int and type(x['new_duration']) is int for x in M['mapping'])
old={x['old_id']:x for x in M['mapping']}
new={x['new_id']:x for x in M['mapping']}
assert len(old)==len(new)==14 and not set(old)&set(new)
assert len({x['id'] for x in M['sources']})==7
r.DRY=True

def canonical(s):
    return [(e['slot'],int(e['duration']),e['playlist_id']) for e in s['entries']]

def digest(seq):
    return hashlib.sha256(json.dumps(seq,separators=(',',':')).encode()).hexdigest()

def active_ids():
    with urllib.request.urlopen(urllib.request.Request('https://api.laut.fm/station/powerradio',headers={'User-Agent':'POWER RADIO voice migration'}),timeout=10) as f:j=json.load(f)
    ids={j.get('current_playlist',{}).get('id'),j.get('next_playlist',{}).get('id')}
    assert all(type(x) is int for x in ids),'Current and next playlist not verified'
    return ids

def eventset(es):
    return set(map(r.event_key,es))

weekly=r.api('/schedule')
events=r.events()
before=canonical(weekly)
target_bindings={(s['slot'],s['hours'],s['id']) for s in M['sources']}
assert len(target_bindings)==7 and set(e for e in before if e[2] in {s['id'] for s in M['sources']})==target_bindings
assert len([e for e in before if e in target_bindings])==7
assert sum(s['hours'] for s in M['sources'])==26
assert weekly['base_playlist_id'] not in {s['id'] for s in M['sources']}
now=dt.datetime.now(BERLIN)
assert now.date()==dt.date(2027,1,1)
sourceids={s['id'] for s in M['sources']}
assert not any(e['playlist_id'] in sourceids for e in events if r.event_when(e['start_at'])+dt.timedelta(hours=int(e['duration']))>dt.datetime.now(dt.timezone.utc))
def safe_window(ids):
    n=dt.datetime.now(BERLIN)
    assert n.date()==dt.date(2027,1,1)
    w=r.api('/schedule'); es=r.events()
    assert w==weekly and eventset(es)==eventset(events),'Concurrent schedule change'
    assert not active_ids()&ids,'Current or next playlist protected'
    slot=n.weekday()*24+n.hour
    for s,d,p in canonical(w):
        if p in ids:
            assert not (s<=slot<s+d or n.minute>=50 and s==(slot+1)%168),'Imminent/active slot protected'
    for e in es:
        start=r.event_when(e['start_at']); end=start+dt.timedelta(hours=int(e['duration']))
        u=n.astimezone(dt.timezone.utc)
        assert not(e['playlist_id'] in ids and (start<=u<end or u<=start<=u+dt.timedelta(minutes=10))),'Dated event protected'

def check_voice(row,old_voice):
    ident=row['old_id'] if old_voice else row['new_id']
    t=r.track(ident)
    assert t['id']==ident and t['artist']=='POWER RADIO' and t['own'] is True and t['private'] is True
    assert t['duration']==row['old_duration' if old_voice else 'new_duration']
    if old_voice:
        assert t['title']==f"Alex Vormittag 2027-01-01 {row['index']:02d}" and t['type']=='moderation'
    else:
        assert t['title']==f"Neue Stimme Vormittag 2027-01-01 {row['index']:02d}"
        assert r.when(row['created_start'])<=r.when(t['created_at'])<=r.when(row['created_end'])
        assert (t['type']=='jingle' and not t.get('album')) or (t['type']=='moderation' and t.get('album')==M['new_album'])
        if M['mode'] in ('verify-clones','bind'):assert t['type']=='moderation'
    return t

for row in M['mapping']:
    check_voice(row,True)
    check_voice(row,False)

spot=r.track(SPOT)
assert spot['own'] is True and spot['private'] is True and spot['type']=='jingle' and spot['duration']==24 and spot['title']=='POWER RADIO App – Dein Lieblingsradio immer dabei'
plans={}
for s in M['sources']:
    pid=s['id']; p=r.api('/playlists/'+str(pid)); seq=r.order(p)
    assert p['title']==s['title'] and p['shuffled'] is False and p['duration']==s['duration']
    assert len(seq)==s['entries'] and digest(seq)==s['hash']
    assert [[i,t] for i,t in enumerate(seq) if t in old]==s['mod_positions']
    assert len(s['mod_positions'])==14 and {t for i,t in s['mod_positions']}==set(old)
    assert [i for i,t in enumerate(seq) if t==SPOT]==s['spot_positions'] and len(s['spot_positions'])==s['hours']
    assert not any(t in new for t in seq)
    meta=r.tracks(list(dict.fromkeys(seq)))
    assert all(meta[x]['type']=='song' for x in seq if x not in old and x!=SPOT),'Unexpected additional voice/news; hold'
    desire=[old[x]['new_id'] if x in old else x for x in seq]
    assert len(desire)==len(seq) and all(desire[i]==x for i,x in enumerate(seq) if x not in old)
    assert [i for i,t in enumerate(desire) if t==SPOT]==s['spot_positions']
    durations=[old[x]['new_duration'] if x in old else meta[x]['duration'] for x in seq]
    original=sum(meta[x]['duration'] for x in seq)
    dur=sum(durations); cap=s['hours']*3600
    assert abs(original-s['duration'])<=2
    assert cap-121<=dur<cap and abs(dur-original)<=60
    offsets=[sum(durations[:i]) for i in s['spot_positions']]
    assert all(abs(offset-(1200+k*3600))<=900 for k,offset in enumerate(offsets))
    plans[pid]={'s':s,'seq':seq,'desired':desire,'duration':dur,'offsets':offsets}
    print('VOICE_DRY_PLAN',json.dumps({'source':pid,'slot':s['slot'],'hours':s['hours'],'old_hash':digest(seq),'new_hash':digest(desire),'duration':dur,'delta':dur-original,'teaser_offsets':offsets,'mods':14}),flush=True)
assert sum(len(p['s']['mod_positions']) for p in plans.values())==98
def recheck_sources():
    assert all(r.order(r.api('/playlists/'+str(pid)))==p['seq'] for pid,p in plans.items())
safe_window(sourceids);recheck_sources()
if M['mode']=='dry-run':
    print('VOICE_DRY_RUN_PASS seven bindings/26h/98 voice replacements/26 teasers; no writes',flush=True)
    raise SystemExit(0)

def patch_once(path,body,verified):
    r.DRY=False
    try:
        try:r.api(path,'PATCH',body)
        except Exception:
            r.DRY=True
            assert verified(),'Ambiguous write: inspect manually, never retry'
        r.DRY=True
        assert verified()
    finally:r.DRY=True

if M['mode']=='classify-and-clone':
    for row in M['mapping']:
        safe_window(sourceids);t=check_voice(row,False)
        if t['type']=='jingle':
            tid=t['id']; patch_once('/tracks/'+str(tid),{'id':tid,'title':t['title'],'album':M['new_album'],'artist':'POWER RADIO','type':'moderation','private':True},lambda:check_voice(row,False)['type']=='moderation')
        assert check_voice(row,False)['type']=='moderation'
    # Never make or mutate source playlists. Existing exact clone is accepted only if detached and exact.
    for pid,p in plans.items():
        safe_window(sourceids);recheck_sources()
        s=p['s'];title=s['new_title']
        hits={q['id'] for q in r.records(r.api('/playlists')) if q.get('title')==title and type(q.get('id')) is int}
        assert len(hits)<=1
        if not hits:
            r.DRY=False
            try:r.api('/playlists','POST',{'title':title,'description':f"{s['hours']} Stunden mit unserer neuen Radio-Hauptstimme; App-Teaser einmal pro Stunde.",'shuffled':False,'color':'#F59E0B'})
            finally:r.DRY=True
            hits={q['id'] for q in r.records(r.api('/playlists')) if q.get('title')==title and type(q.get('id')) is int}
            assert len(hits)==1,'Clone create ambiguous; stop'
        clone=hits.pop()
        assert clone not in sourceids and clone not in {e[2] for e in before} and clone!=weekly['base_playlist_id'] and all(e['playlist_id']!=clone for e in events)
        safe_window(sourceids|{clone})
        c=r.api('/playlists/'+str(clone))
        assert c['title']==title and c['shuffled'] is False
        if not r.order(c):
            patch_once('/playlists/'+str(clone),{'entries':p['desired']},lambda:r.order(r.api('/playlists/'+str(clone)))==p['desired'])
        c=r.api('/playlists/'+str(clone))
        assert r.order(c)==p['desired'] and abs(c['duration']-p['duration'])<=2
        print('VOICE_DETACHED_READY',json.dumps({'source':pid,'clone':clone,'new_hash':digest(p['desired']),'duration':c['duration']}),flush=True)
    safe_window(sourceids);recheck_sources()
    print('VOICE_CLONE_STAGE_PASS; no schedule write',flush=True)
    raise SystemExit(0)

assert M['mode'] in ('verify-clones','bind')
# Bind stage accepts only separately verified exact detached IDs.
assert set(M['clones'])=={str(p) for p in plans}
clones={int(k):v for k,v in M['clones'].items()}
assert all(type(v) is int for v in clones.values()) and len(set(clones.values()))==7
def recheck_clones():
    for src,clone in clones.items():
        p=plans[src]; c=r.api('/playlists/'+str(clone))
        assert c['title']==p['s']['new_title'] and c['shuffled'] is False and r.order(c)==p['desired'] and abs(c['duration']-p['duration'])<=2
        assert clone not in {e[2] for e in before} and clone!=weekly['base_playlist_id'] and all(e['playlist_id']!=clone for e in events)
# Verify actual production App-Teaser code against all detached clones without importing it.
import ast
app=ast.parse(open('scripts/app_teaser_hourly.py',encoding='utf-8').read())
ns={'r':r,'TID':SPOT}
allow=next(n for n in app.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='NEW_VORMITTAG_TITLES' for t in n.targets))
fixed=next(n for n in app.body if isinstance(n,ast.FunctionDef) and n.name=='valid_fixed_teasers')
exec(compile(ast.Module(body=[allow,fixed],type_ignores=[]),'app_teaser_verified_functions','exec'),ns)
assert ns['NEW_VORMITTAG_TITLES']=={p['s']['new_title'] for p in plans.values()}
app_loop=next(n for n in ast.walk(app) if isinstance(n,ast.If) and 'title not in NEW_VORMITTAG_TITLES' in ast.unparse(n.test))
predicate=compile(ast.Expression(app_loop.test),'app_teaser_title_guard','eval')
assert all(not eval(predicate,{'title':p['s']['new_title'],'NEW_VORMITTAG_TITLES':ns['NEW_VORMITTAG_TITLES']}) for p in plans.values())
assert eval(predicate,{'title':'POWER RADIO – Der Vormittag Unbekannt','NEW_VORMITTAG_TITLES':ns['NEW_VORMITTAG_TITLES']})
assert not eval(predicate,{'title':'POWER RADIO – Der Vormittag mit Alex – Montag – 2027','NEW_VORMITTAG_TITLES':ns['NEW_VORMITTAG_TITLES']})
for src,clone in clones.items():
    p=plans[src]; seq=r.order(r.api('/playlists/'+str(clone))); meta=r.tracks(list(dict.fromkeys(seq)))
    assert ns['valid_fixed_teasers'](seq,meta,p['s']['hours'])==p['offsets']
    assert ns['valid_fixed_teasers'](seq,meta,p['s']['hours']+1) is None
print('VOICE_APP_TEASER_TEST_PASS seven exact title allowlist, current offsets unchanged, wrong count and unknown title rejected',flush=True)
recheck_sources();recheck_clones();safe_window(sourceids|set(clones.values()))
if M['mode']=='verify-clones':
    print('VOICE_PREBIND_VERIFY_PASS; no schedule writes',flush=True)
    raise SystemExit(0)
after=[(s,d,clones[p]) if (s,d,p) in target_bindings else (s,d,p) for s,d,p in before]
assert sum(a!=b for a,b in zip(before,after))==7
assert all(a==b for a,b in zip(before,after) if a not in target_bindings)
body={'base_playlist_id':weekly['base_playlist_id'],'entries':[{'slot':s,'duration':d,'playlist_id':p} for s,d,p in after]}
def binding_verified():
    q=r.api('/schedule')
    return canonical(q)==after and q['base_playlist_id']==weekly['base_playlist_id']
patch_once('/schedule',body,binding_verified)
assert eventset(r.events())==eventset(events)
recheck_sources()
for src,clone in clones.items():assert r.order(r.api('/playlists/'+str(clone)))==plans[src]['desired']
print('VOICE_BIND_CONFIRMED',json.dumps({'bindings':[[s,d,p,clones[p]] for s,d,p in before if (s,d,p) in target_bindings],'occurrences':98,'hours':26,'teasers':26}),flush=True)
