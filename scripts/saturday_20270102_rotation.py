"""Date-targeted Saturday 2 Jan 2027 programming. Only authorized metadata + own cue IDs."""
import datetime as dt,json,hashlib,sys,re,urllib.request,ast
from zoneinfo import ZoneInfo
import lokalnachrichten_slot as r
BERLIN=ZoneInfo('Europe/Berlin');SPOT=20838651;TODAY=dt.date(2027,1,1);TARGET=dt.date(2027,1,2)
M=json.load(open('radio/saturday-20270102-rotation.json',encoding='utf-8'))
assert M['schema']==1 and M['mode'] in ('dry-run','classify-and-clone','verify-clones','bind')
assert M['date']==str(TARGET)
assert len(M['sources'])==5 and len(M['hours'])==8 and len(M['cues'])==8
assert {h['slot'] for h in M['hours']}==set(range(126,134))
assert len({h['title'] for h in M['hours']})==8
r.DRY=True

def canonical(s):
    return [(e['slot'],int(e['duration']),e['playlist_id']) for e in s['entries']]

def digest(seq):
    return hashlib.sha256(json.dumps(seq,separators=(',',':')).encode()).hexdigest()

def active_ids():
    with urllib.request.urlopen(urllib.request.Request('https://api.laut.fm/station/powerradio',headers={'User-Agent':'POWER RADIO next-day planning'}),timeout=10) as f:j=json.load(f)
    ids={j.get('current_playlist',{}).get('id'),j.get('next_playlist',{}).get('id')}
    assert all(type(x) is int for x in ids),'Current and next playlist not verified'
    return ids

def eventset(es):return set(map(r.event_key,es))
def target_start(h):return dt.datetime.combine(TARGET,dt.time(h),tzinfo=BERLIN).astimezone(dt.timezone.utc)
weekly=r.api('/schedule');events=r.events();before=canonical(weekly)
if M['mode']=='bind':assert digest(before)==M['expected_weekly_hash'],'Weekly baseline changed after separate prebind audit; hold'
target_bindings={(s['slot'],s['hours'],s['id']) for s in M['sources']}
sourceids={s['id'] for s in M['sources']}
assert len(target_bindings)==5 and set(e for e in before if e[2] in sourceids)==target_bindings
assert len([e for e in before if e in target_bindings])==5 and sum(s['hours'] for s in M['sources'])==8
assert weekly['base_playlist_id'] not in sourceids

def safe_window(ids):
    n=dt.datetime.now(BERLIN)
    assert n.astimezone(dt.timezone.utc)<target_start(6)-dt.timedelta(minutes=20),'Too close to next-day first show'
    assert n.date() in (TODAY,TARGET)
    w=r.api('/schedule'); es=r.events()
    assert w==weekly and eventset(es)==eventset(events),'Concurrent schedule/event change'
    assert not active_ids()&ids,'Current or next playlist protected'
    slot=n.weekday()*24+n.hour
    for s,d,p in canonical(w):
        if p in ids:
            assert not (s<=slot<s+d or n.minute>=50 and s==(slot+1)%168),'Imminent/active slot protected'
    u=n.astimezone(dt.timezone.utc)
    for e in es:
        start=r.event_when(e['start_at']); end=start+dt.timedelta(hours=int(e['duration']))
        assert not(start<target_start(14) and target_start(6)<end),'Conflicting pre-existing Saturday dated binding; unchanged'
        assert not(e['playlist_id'] in ids and (start<=u<end or u<=start<=u+dt.timedelta(minutes=10))),'Dated event protected'

def norm(s):return re.sub(r'[^\w]+','',str(s).casefold())
def key(t):return norm(t['artist']),norm(t['title'])
def artist(t):return norm(re.split(r'\s+(?:feat\.?|ft\.?)\s+',t['artist'],flags=re.I)[0])

cues={c['id']:c for c in M['cues']}
assert len(cues)==8 and all(c['id']>0 for c in cues.values())
def check_cue(c):
    t=r.track(c['id'])
    assert t['id']==c['id'] and t['artist']=='POWER RADIO' and t['own'] is True and t['private'] is True and t['title']==c['title'] and t['duration']==c['duration']
    assert r.when(c['created_start'])<=r.when(t['created_at'])<=r.when(c['created_end'])
    assert (t['type']=='jingle' and not t.get('album')) or (t['type']=='moderation' and t.get('album')==M['cue_album'])
    if M['mode'] in ('verify-clones','bind'): assert t['type']=='moderation'
    return t
for c in cues.values():check_cue(c)
spot=r.track(SPOT)
assert spot['own'] is True and spot['private'] is True and spot['type']=='jingle' and spot['duration']==24 and spot['title']=='POWER RADIO App – Dein Lieblingsradio immer dabei'
source_seqs={};old_music={'morning':[],'vormittag':[]}
for s in M['sources']:
    p=r.api('/playlists/'+str(s['id']));seq=r.order(p)
    assert p['title']==s['title'] and p['shuffled'] is False and digest(seq)==s['hash'] and len(seq)==s['entries']
    source_seqs[s['id']]=seq
    meta=r.tracks(list(dict.fromkeys(seq)))
    old_music[s['show']].extend(x for x in seq if meta[x]['type']=='song')
assert all(len(v)==62 and len(set(v))==62 for v in old_music.values())
blocked={19986501,4565146,611662,3546162,20685110,14243294,15341324}
# The fifteen explicitly identified morning exclusions and ten exact daytime swaps are fixed.
assert len(M['shows']['morning']['removed'])==15 and len(M['shows']['morning']['added'])==11
assert len(M['shows']['vormittag']['removed'])==10 and len(M['shows']['vormittag']['added'])==10
allseq=[x for h in M['hours'] for x in h['sequence']]
ids=list(dict.fromkeys(allseq))
meta=r.tracks(ids)
assert meta[1]['type']=='news'
assert all(c['id'] in ids for c in cues.values())
extra_allow=set(M['evergreen_ids'])
assert extra_allow<={20839794,20839793,20839792,20839791,20839790,20839789,20839788,20839787,20839826,20839782,20839786,20839783,20839781,20839780}
for x in extra_allow:
    t=meta[x];assert t['own'] is True and t['private'] is True and t['type']=='moderation' and t['artist']=='POWER RADIO' and t['title'].startswith('Neue Stimme Vormittag 2027-01-01 ')
for name in old_music:
    g=M['shows'][name];removed=set(g['removed']);added={x['id']:x for x in g['added']}
    assert removed<=set(old_music[name]) and not set(added)&set(old_music[name])
    assert len(removed)==len(g['removed']) and len(added)==len(g['added'])
    seq=[x for h in M['hours'] if h['show']==name for x in h['sequence'] if meta[x]['type']=='song']
    assert len(seq)==len(set(seq)) and len({key(meta[x]) for x in seq})==len(seq)
    assert set(seq)==(set(old_music[name])-removed)|set(added)
    assert not blocked&set(seq)
    for x,e in added.items():
        t=meta[x]
        assert t['artist']==e['artist'] and t['title']==e['title'] and t['duration']==e['duration'] and t['type']=='song'
        assert t.get('album')==e['album'] and t.get('release_year')==e['release_year']
        assert t['own'] is False and t['private'] is False and e['source'].startswith('https://www.offiziellecharts.de/charts/')
        assert 1970<=e['original_year']<=2026
        joined=' '.join(str(t.get(k) or '') for k in ('title','album','genre','version'))
        assert not re.search(r'\b(?:live|unplugged|karaoke|cover version|christmas|xmas|weihnacht\w*|schlager|volksmusik|ballermann|karneval|fasching|fastnacht|remix|sped up|slowed)\b',joined,re.I),'Unsuitable new version'
    years={int(k):v for k,v in g['original_years'].items()}
    assert set(years)==set(seq)
    assert {v//10*10 for v in years.values()}=={1970,1980,1990,2000,2010,2020}
    assert all(1970<=y<=2027 for y in years.values())
    old=sum(years[x]<2000 for x in seq);assert abs(old-(len(seq)-old))<=8
    assert all(artist(meta[a])!=artist(meta[b]) for a,b in zip(seq,seq[1:]))
    run=0;last=None
    for x in seq:
        v=years[x]<2000;run=run+1 if v==last else 1;last=v;assert run<=4
    print('SAT_MUSIC_AUDIT',json.dumps({'show':name,'removed':len(removed),'added':len(added),'songs':len(seq),'older':old,'newer':len(seq)-old,'decades':sorted({y//10*10 for y in years.values()})}),flush=True)
plans={}
for h in M['hours']:
    seq=h['sequence'];assert len(seq)==len(set(seq)) and seq[0]==1 and seq.count(1)==1 and seq.count(SPOT)==1
    assert sum(x in cues for x in seq)==1 and h['cue_id'] in seq
    assert h['cue_id']==M['cues'][h['slot']-126]['id']
    assert all(x in {1,SPOT,19893862,19849290}|set(cues)|extra_allow or meta[x]['type']=='song' for x in seq)
    assert 19896219 not in seq
    assert all(not r.looks_local_news(meta[x]) for x in seq)
    if h['show']=='morning':assert seq.count(19893862)==1 and seq.count(19849290)==1
    else:assert 19893862 not in seq and 19849290 not in seq
    total=sum(r.seconds(meta[x]) for x in seq)
    # National bulletin length may vary: verify actual station metadata at every phase, not stale estimate.
    assert 3460<=total<=3510 and 90<=3600-total<=140
    desired,at,withnews,index=r.insert(seq,meta,-999999999,113)
    assert abs(at-1800)<=100 and withnews>=3600 and desired[index]==-999999999
    spotoffset=sum(r.seconds(meta[x]) for x in seq[:seq.index(SPOT)])
    assert abs(spotoffset-1200)<=900
    plans[h['slot']]={'sequence':seq,'duration':total,'reserve':3600-total,'offset':at,'spot_offset':spotoffset,'title':h['title']}
    print('SAT_HOUR_PLAN',json.dumps({'slot':h['slot'],'title':h['title'],'duration':total,'reserve':3600-total,'boundary':at,'spot_offset':spotoffset,'hash':digest(seq),'song_count':sum(meta[x]['type']=='song' for x in seq),'new_cue':h['cue_id']}),flush=True)

def recheck_sources():
    assert all(r.order(r.api('/playlists/'+str(pid)))==seq for pid,seq in source_seqs.items())
safe_window(sourceids);recheck_sources()
if M['mode']=='dry-run':
    print('SAT_DRY_RUN_PASS 8 protected single-hour plans; no station writes',flush=True)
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
    for c in cues.values():
        safe_window(sourceids);t=check_cue(c)
        if t['type']=='jingle':
            tid=t['id'];patch_once('/tracks/'+str(tid),{'id':tid,'title':t['title'],'album':M['cue_album'],'artist':'POWER RADIO','type':'moderation','private':True},lambda:check_cue(c)['type']=='moderation')
        assert check_cue(c)['type']=='moderation'
    for slot,p in plans.items():
        safe_window(sourceids);recheck_sources()
        hits={q['id'] for q in r.records(r.api('/playlists')) if q.get('title')==p['title'] and type(q.get('id')) is int}
        assert len(hits)<=1
        if not hits:
            r.DRY=False
            try:r.api('/playlists','POST',{'title':p['title'],'description':'Samstag 2. Januar: bekannte Alt-Neu-Hits, neue Hauptstimme, volle Stunde laut.fm, App-Teaser, freie Nachrichtenreserve.','shuffled':False,'color':'#E6A23C' if slot<130 else '#F59E0B'})
            finally:r.DRY=True
            hits={q['id'] for q in r.records(r.api('/playlists')) if q.get('title')==p['title'] and type(q.get('id')) is int}
            assert len(hits)==1,'Clone create ambiguous; stop'
        clone=hits.pop()
        assert clone not in sourceids and clone not in {e[2] for e in before} and clone!=weekly['base_playlist_id'] and all(e['playlist_id']!=clone for e in events)
        safe_window(sourceids|{clone})
        c=r.api('/playlists/'+str(clone));assert c['title']==p['title'] and c['shuffled'] is False
        if not r.order(c):
            patch_once('/playlists/'+str(clone),{'entries':p['sequence']},lambda:r.order(r.api('/playlists/'+str(clone)))==p['sequence'])
        c=r.api('/playlists/'+str(clone))
        assert r.order(c)==p['sequence']
        # API playlist aggregate may use differing current bulletin length; validate actual entry metadata.
        current=r.tracks(list(dict.fromkeys(p['sequence'])))
        d=sum(r.seconds(current[x]) for x in p['sequence'])
        assert 3460<=d<=3510
        print('SAT_DETACHED_READY',json.dumps({'slot':slot,'clone':clone,'hash':digest(p['sequence']),'duration':d}),flush=True)
    safe_window(sourceids);recheck_sources()
    print('SAT_CLONE_STAGE_PASS; no schedule write',flush=True)
    raise SystemExit(0)

assert set(M['clones'])=={str(p) for p in plans}
clones={int(k):v for k,v in M['clones'].items()}
assert all(type(v) is int for v in clones.values()) and len(set(clones.values()))==8
def recheck_clones():
    for slot,clone in clones.items():
        p=plans[slot];c=r.api('/playlists/'+str(clone))
        assert c['title']==p['title'] and c['shuffled'] is False and r.order(c)==p['sequence']
        assert clone not in {e[2] for e in before} and clone!=weekly['base_playlist_id'] and all(e['playlist_id']!=clone for e in events)
# Real production teaser verification from exact patched source functions.
app=ast.parse(open('scripts/app_teaser_hourly.py',encoding='utf-8').read())
ns={'r':r,'TID':SPOT}
names={'NEW_VORMITTAG_TITLES','DAILY_HOUR_TITLES'}
nodes=[n for n in app.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id in names for t in n.targets)]
fixed=next(n for n in app.body if isinstance(n,ast.FunctionDef) and n.name=='valid_fixed_teasers')
exec(compile(ast.Module(body=nodes+[fixed],type_ignores=[]),'tested_app_functions','exec'),ns)
assert {p['title'] for p in plans.values()}<=ns['DAILY_HOUR_TITLES']
guard=next(n for n in ast.walk(app) if isinstance(n,ast.If) and 'title not in DAILY_HOUR_TITLES' in ast.unparse(n.test))
pred=compile(ast.Expression(guard.test),'app_teaser_title_guard','eval')
assert all(not eval(pred,{'title':p['title'],'NEW_VORMITTAG_TITLES':ns['NEW_VORMITTAG_TITLES'],'DAILY_HOUR_TITLES':ns['DAILY_HOUR_TITLES']}) for p in plans.values())
assert eval(pred,{'title':'POWER RADIO – Der Vormittag Unbekannt','NEW_VORMITTAG_TITLES':ns['NEW_VORMITTAG_TITLES'],'DAILY_HOUR_TITLES':ns['DAILY_HOUR_TITLES']})
for slot,clone in clones.items():
    p=plans[slot];seq=r.order(r.api('/playlists/'+str(clone))); mt=r.tracks(list(dict.fromkeys(seq)))
    offsets=ns['valid_fixed_teasers'](seq,mt,1)
    assert offsets is not None and len(offsets)==1
    assert ns['valid_fixed_teasers'](seq,mt,2) is None
print('SAT_APP_TEASER_TEST_PASS 8 exact names and existing spot positions',flush=True)
safe_window(sourceids|set(clones.values()));recheck_sources();recheck_clones()
print('SAT_PROTECTED_SNAPSHOT',json.dumps({'weekly_hash':digest(before),'bindings':len(before),'base':weekly['base_playlist_id'],'current_next':sorted(active_ids()),'thu_fri_and_sat_afternoon':[[s,d,p] for s,d,p in before if 72<=s<120 or 134<=s<144],'dated_events':[[x['id'],x['playlist_id'],x['start_at'],x['duration']] for x in events if r.event_when(x['start_at'])>=dt.datetime.now(dt.timezone.utc)-dt.timedelta(hours=3)]},ensure_ascii=False),flush=True)
if M['mode']=='verify-clones':
    print('SAT_PREBIND_VERIFY_PASS; no schedule write',flush=True);raise SystemExit(0)
assert M['mode']=='bind'
# Only replace actual five original bindings; preserve every unrelated entry, replace four-hour Vormittag with four independent one-hour slots.
after=[]
for s,d,p in before:
    if (s,d,p) in target_bindings:
        after.extend((i,1,clones[i]) for i in range(s,s+d))
    else:after.append((s,d,p))
assert len(after)==len(before)+3
assert [e for e in after if e[2] not in set(clones.values())]==[e for e in before if e not in target_bindings]
assert {(s,d) for s,d,p in after if p in set(clones.values())}=={(s,1) for s in range(126,134)}
body={'base_playlist_id':weekly['base_playlist_id'],'entries':[{'slot':s,'duration':d,'playlist_id':p} for s,d,p in after]}
def binding_verified():
    q=r.api('/schedule');return canonical(q)==after and q['base_playlist_id']==weekly['base_playlist_id']
patch_once('/schedule',body,binding_verified)
assert eventset(r.events())==eventset(events)
recheck_sources()
for slot,clone in clones.items():assert r.order(r.api('/playlists/'+str(clone)))==plans[slot]['sequence']
print('SAT_BIND_CONFIRMED',json.dumps({'hours':[[s,clones[s]] for s in range(126,134)],'removed_sources':list(target_bindings),'new_cues':list(cues),'source_unchanged':True,'events_unchanged':True,'other_bindings_unchanged':True},ensure_ascii=False),flush=True)
