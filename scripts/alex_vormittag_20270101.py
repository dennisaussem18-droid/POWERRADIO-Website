"""Verified Alex-only Vormittag replacement; preserve existing music order and all other slots."""
import datetime as dt, json, sys, re, urllib.request
from zoneinfo import ZoneInfo
import lokalnachrichten_slot as r
BERLIN=ZoneInfo("Europe/Berlin")
APPLY="--apply" in sys.argv
SOURCE={0:558214,1:558428,2:558682,3:558820,4:558995,5:557736,6:557981}
SPOT=20838651
r.DRY=True

def expand(s):
    out=[None]*168
    for e in s['entries']:
        for i in range(e['slot'],e['slot']+int(e['duration'])):
            assert 0<=i<168 and out[i] is None
            out[i]=e['playlist_id']
    return out

def identity(t):
    return (re.sub(r'[^\w]+','',str(t['artist']).casefold()),re.sub(r'[^\w]+','',str(t['title']).casefold()))

def candidates_fit(items,cap):
    # Maximize duration without overshooting; for equal sum prefer fewer additional tracks.
    if cap<0:return None
    dp={0:[]}
    for t in items:
        d=int(t['duration'])
        for a,b in list(dp.items()):
            v=a+d
            if v<=cap and (v not in dp or len(b)+1<len(dp[v])):
                dp[v]=b+[t]
    best=max(dp)
    return best,dp[best]

def choose_music(original,pool,cap):
    seen={identity(x) for x in original}
    candidates=[t for t in pool if identity(t) not in seen]
    base=sum(int(t['duration']) for t in original)
    options=[]
    if base<=cap:
        fit=candidates_fit(candidates,cap-base)
        options.append((cap-base-fit[0],0,len(fit[1]),original+fit[1]))
    # If existing run fits poorly, remove only one song and use verified existing catalog.
    if not options or options[0][0]>90:
        for i,t in enumerate(original):
            kept=original[:i]+original[i+1:]
            gap=cap-base+int(t['duration'])
            if gap<0:continue
            fit=candidates_fit(candidates,gap)
            options.append((gap-fit[0],1,len(fit[1]),kept+fit[1]))
    assert options
    good=[o for o in options if o[0]<=90]
    best=min(good,key=lambda o:(o[1],o[2],o[0])) if good else min(options,key=lambda o:(o[0],o[1],o[2]))
    assert best[0]<=120
    return best

def place(songs,mods,hours):
    out=[]
    for i,m in enumerate(mods):
        a=i*len(songs)//len(mods)
        b=(i+1)*len(songs)//len(mods)
        out.extend([m,*songs[a:b]])
    base=out.copy()
    # Find a complete song boundary near minute 20; not beside a moderation if avoidable.
    for h in range(hours):
        elapsed=0; positions=[]
        for i,t in enumerate(out[:-1]):
            elapsed+=t['duration']
            if t['type']=='song':
                next_type=out[i+1]['type']
                if abs(elapsed-(1200+3600*h))<=900:
                    positions.append((next_type!='song',abs(elapsed-(1200+3600*h)),i+1,elapsed))
        assert positions
        _,_,idx,elapsed=min(positions)
        out.insert(idx,spot)
    assert [t for t in out if t['id']!=SPOT]==base
    assert sum(t['id']==SPOT for t in out)==hours
    return out

now=dt.datetime.now(BERLIN)
assert now.date()==dt.date(2027,1,1) and now.hour<10,"Do not change an on-air edition"
weekly=r.api('/schedule')
old=expand(weekly)
events=r.events()
for day,pid in SOURCE.items():
    hours=2 if day==4 else 4
    assert old[day*24+10:day*24+10+hours]==[pid]*hours, "Unexpected source, no schedule change"
spot=r.track(SPOT)
assert spot['private'] is True and spot['own'] is True and spot['type']=='jingle' and spot['duration']==24 and spot['title']=='POWER RADIO App – Dein Lieblingsradio immer dabei'
# Only verified private tracks from the named original voice batch.
m_ids=json.load(open('radio/alex-vormittag-20270101-tracks.json',encoding='utf-8'))
assert len(m_ids)>=14 and len(set(m_ids))==len(m_ids)
mods=[r.track(tid) for tid in m_ids]
assert all(t['artist']=='POWER RADIO' and t['title']==f'Alex Vormittag 2027-01-01 {i:02d}' and t['type']=='moderation' and t['private'] is True and t['own'] is True and 12<=t['duration']<=60 for i,t in enumerate(mods,1))
songs={}
sources={}
all_pool={}
for day,pid in SOURCE.items():
    p=r.api('/playlists/'+str(pid)); seq=r.order(p);sources[pid]=seq
    assert p['title'].startswith('POWER RADIO – Der Vormittag') and p['shuffled'] is False
    mt=r.tracks(list(dict.fromkeys(seq)))
    assert all(t['type'] in ('song','moderation') for t in mt.values())
    originals=[mt[x] for x in seq if mt[x]['type']=='song']
    assert len({identity(t) for t in originals})==len(originals)
    songs[day]=originals
    for t in originals:
        if 100<=t['duration']<=480 and t['id'] not in {14243294,15341324,3546162,611662} and not any(g in str(t.get('genre','')).casefold() for g in ('schlager','volksmusik','ballermann','karneval','fasching','fastnacht')) and identity(t)!=('ninachuba','wildberrylillet') and not re.search(r'\b(?:live|unplugged|weihnacht|christmas|karaoke|cover version)\b',str(t.get('title',''))+' '+str(t.get('album','')),re.I):
            all_pool.setdefault(identity(t),t)
import random, concurrent.futures, urllib.parse
from collections import Counter
chart=json.load(open('radio/gradual-chart-policy.json',encoding='utf-8'))
extra=[
 ('The Weeknd','Blinding Lights',2020),('Tones And I','Dance Monkey',2020),('Topic feat. A7S','Breaking Me',2020),('Jawsh 685 & Jason Derulo','Savage Love (Laxed - Siren Beat)',2020),
 ('Miley Cyrus','Flowers',2023),('Udo Lindenberg & Apache 207','Komet',2023),('David Guetta & Bebe Rexha',"I'm Good (Blue)",2023),('Peter Fox feat. Inéz','Zukunft Pink',2023),
 ('Benson Boone','Beautiful Things',2024),('Artemas','I Like The Way You Kiss Me',2024),('Cyril',"Stumblin’ In",2024),('Tate McRae','Greedy',2024),('Ofenbach feat. Norma Jean Martine','Overdrive',2024),
 ('ROSÉ & Bruno Mars','APT.',2025),('Zartmann','Tau mich auf',2025),('Alex Warren','Ordinary',2025),('Gracie Abrams',"That's So True",2025),('Lola Young','Messy',2025),('Linkin Park','The Emptiness Machine',2025),
 ('Jamie Miller','Babydoll',2026),('Tate McRae','Housewife',2026),('Temper City','Self Aware',2026)]
def norm(s):return re.sub(r'[^\w]+','',str(s).casefold())
def key(t):return norm(t['artist']),norm(t['title'])
def artist(t):return norm(re.split(r'\s+(?:feat\.?|ft\.?)\s+',t['artist'],flags=re.I)[0])
BLOCK=set(chart['blockedIds'])|{14243294,15341324,3546162,611662,20685110,17376917,10476130}
def valid(t):
    if not (t.get('type')=='song' and type(t.get('id')) is int and t['id'] not in BLOCK and 100<=t.get('duration',0)<=480 and t.get('artist') and t.get('title')):return False
    if key(t)==('ninachuba','wildberrylillet'):return False
    v=' '.join(str(t.get(k,'') or '') for k in ('title','album','genre','version'))
    return not re.search(r'\b(?:live|unplugged|in concert|karaoke|tribute|cover version|sped up|slowed|christmas|xmas|weihnacht\w*|schlager|volksmusik|ballermann|karneval|fasching|fastnacht)\b',v,re.I)
evidence={key(t):t for t in chart['knownHits']}
for a,b,y in extra:
    evidence.setdefault((norm(a),norm(b)),dict(artist=a,title=b,year=y,source='https://www.offiziellecharts.de/charts/single' if y==2026 else f'https://www.offiziellecharts.de/charts/single-jahr/for-date-{y}'))
existing={}
for tt in songs.values():
    for t in tt:
        if valid(t):existing.setdefault(key(t),t)
def lookup(it):
    k,hit=it
    if k in existing:
        t=existing[k]
    else:
        q=urllib.parse.urlencode(dict(artist=hit['artist'],title=hit['title'],type='song'))
        try:
            rows=[t for t in r.records(r.api('/tracks?'+q)) if valid(t) and key(t)==k]
        except Exception:return None
        if not rows:return None
        t=sorted(rows,key=lambda t:(abs(t['duration']-235),t['id']))[0]
    if not valid(t):return None
    t={**t,'chart_year':hit['year']}
    return t
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
    pool=[t for t in ex.map(lookup,evidence.items()) if t is not None]
groups={d:[t for t in pool if t['chart_year']//10*10==d] for d in (1970,1980,1990,2000,2010,2020)}
print('ALEX_VERIFIED_CHART_POOL',json.dumps({d:len(v) for d,v in groups.items()}),flush=True)
assert all(len(g)>=5 for g in groups.values()),'Insufficient verified catalog for each era'
def balanced_music(day,orig,cap):
    rng=random.Random('2027-01-01-vormittag-balance-'+str(day))
    original_ids={x['id'] for x in orig}
    best=None
    # Deliberately new full initial arrangement, six eras and near-equal pre-/post-2000.
    fractions=[.14,.17,.19,.16,.17,.17]
    avg=sum(t['duration'] for t in pool)/len(pool)
    lo=max(21,int(cap/avg)-8)
    hi=min(70,int(cap/avg)+9)
    for n in range(lo,hi+1):
        half=n//2
        old=[max(2,round(half*.28)),max(2,round(half*.34))]
        counts=old+[half-sum(old)]
        new=n-half
        modern=[max(2,round(new*.32)),max(2,round(new*.34))]
        counts+=modern+[new-sum(modern)]
        if any(c>len(groups[d]) or c<2 for d,c in zip(groups,counts)):continue
        for trial in range(1200):
            chosen=[]
            for d,c in zip(groups,counts):
                chosen+=rng.sample(groups[d],c)
            dur=sum(t['duration'] for t in chosen)
            gap=cap-dur
            if gap<0 or gap>120:continue
            # Strong freshness, six balanced decades, near-perfect clock fit.
            retain=sum(t['id'] in original_ids for t in chosen)
            score=(gap>30, -retain, gap)
            if best is None or score<best[0]:best=(score,chosen,gap)
    assert best is not None,'No balanced duration-safe six-era selection'
    _,selected,gap=best
    old=[t for t in selected if t['chart_year']<2000]
    new=[t for t in selected if t['chart_year']>=2000]
    rng.shuffle(old);rng.shuffle(new)
    result=[]
    prev=None
    for i in range(len(selected)):
        bucket=new if i%2==0 else old
        if not bucket:bucket=old or new
        choices=[t for t in bucket if artist(t)!=prev]
        t=rng.choice(choices or bucket);bucket.remove(t);result.append(t);prev=artist(t)
    assert len({key(t) for t in result})==len(result)
    assert all(artist(a)!=artist(b) for a,b in zip(result,result[1:]))
    assert sum(a['chart_year']<2000 and b['chart_year']>=2000 or a['chart_year']>=2000 and b['chart_year']<2000 for a,b in zip(result,result[1:]))>=len(result)-2
    new_ids={x['id'] for x in result}
    counts=Counter(t['chart_year']//10*10 for t in result)
    print('ALEX_BALANCE',json.dumps({'day':day,'eras':dict(counts),'old':sum(v for k,v in counts.items() if k<2000),'new':sum(v for k,v in counts.items() if k>=2000),'tracks':[{'id':t['id'],'artist':t['artist'],'title':t['title'],'year':t['chart_year']} for t in result]},ensure_ascii=False),flush=True)
    return gap,len(original_ids-new_ids),len(new_ids-original_ids),result

plans={}
for day,orig in songs.items():
    hours=2 if day==4 else 4
    # Keep one greeting at the start, vary the ordering of independent evergreen segments.
    turn=day%(len(mods)-1)
    variant=[mods[0],*mods[1+turn:],*mods[1:1+turn]]
    cap=hours*3600-1-hours*24-sum(t['duration'] for t in variant)
    gap,removed,added,selected=balanced_music(day,orig,cap)
    seq=place(selected,variant,hours)
    expected=[t['id'] for t in seq]
    duration=sum(t['duration'] for t in seq)
    assert hours*3600-121<=duration<hours*3600
    assert [t['id'] for t in seq if t['type']=='moderation']==[t['id'] for t in variant]
    assert len(set(t['id'] for t in seq if t['id']!=SPOT))==len(seq)-hours
    title=f'POWER RADIO – Der Vormittag mit Alex – {["Montag","Dienstag","Mittwoch","Donnerstag","Freitag","Samstag","Sonntag"][day]} – 2027'
    plans[day]={'old':SOURCE[day],'title':title,'hours':hours,'duration':duration,'entries':expected,'music':len(selected),'mods':len(variant),'added':added,'removed':removed}
    print('ALEX_SHOW_PLAN',json.dumps({k:v for k,v in plans[day].items() if k!='entries'},ensure_ascii=False),flush=True)

assert all(r.order(r.api('/playlists/'+str(pid)))==seq for pid,seq in sources.items())
assert r.api('/schedule')==weekly and set(map(r.event_key,r.events()))==set(map(r.event_key,events))
if not APPLY:
    print('ALEX_SHOW_DRY_RUN_PASS seven slots, no writes',flush=True)
    raise SystemExit(0)

def still_safe():
    assert dt.datetime.now(BERLIN).date()==dt.date(2027,1,1) and dt.datetime.now(BERLIN).hour<10
    assert r.api('/schedule')==weekly and set(map(r.event_key,r.events()))==set(map(r.event_key,events))
    assert all(r.order(r.api('/playlists/'+str(pid)))==seq for pid,seq in sources.items())
still_safe()
r.DRY=False
new=old.copy()
for day,p in plans.items():
    hits={q['id'] for q in r.records(r.api('/playlists')) if q.get('title')==p['title'] and type(q.get('id')) is int}
    assert len(hits)<=1
    if not hits:
        r.api('/playlists','POST',{'title':p['title'],'description':f"{p['hours']} Stunden mit Alex, Geschichten und Musik; App-Teaser einmal pro Stunde.",'shuffled':False,'color':'#F59E0B'})
        hits={q['id'] for q in r.records(r.api('/playlists')) if q.get('title')==p['title'] and type(q.get('id')) is int}
    assert len(hits)==1
    pid=hits.pop(); actual=r.api('/playlists/'+str(pid))
    assert pid not in old and pid!=weekly['base_playlist_id'] and actual['shuffled'] is False
    assert all(e['playlist_id']!=pid for e in events)
    if not r.order(actual):
        r.api('/playlists/'+str(pid),'PATCH',{'entries':p['entries']})
    else:
        assert r.order(actual)==p['entries'],'Existing target differs; no overwrite'
    actual=r.api('/playlists/'+str(pid))
    assert r.order(actual)==p['entries'] and abs(actual['duration']-p['duration'])<=2
    new[day*24+10:day*24+10+p['hours']]=[pid]*p['hours']
    print('ALEX_SHOW_READY',json.dumps({'day':day,'id':pid,'duration':actual['duration'],'hours':p['hours'],'moderations':p['mods'],'spots':p['hours']}),flush=True)
still_safe()
entries=[]
for i,pid in enumerate(new):
    if pid is None:continue
    if entries and i%24 and entries[-1]['playlist_id']==pid and entries[-1]['slot']+entries[-1]['duration']==i:
        entries[-1]['duration']+=1
    else:entries.append(dict(playlist_id=pid,slot=i,duration=1))
try:
    r.api('/schedule','PATCH',{'base_playlist_id':weekly['base_playlist_id'],'entries':entries})
except Exception:
    assert expand(r.api('/schedule'))==new,'Do not blindly retry schedule change'
confirmed=r.api('/schedule')
assert expand(confirmed)==new and confirmed['base_playlist_id']==weekly['base_playlist_id']
assert all(new[i]==old[i] for i in range(168) if not (10<=i%24<(12 if i//24==4 else 14)))
print('ALEX_SCHEDULE_VERIFIED all seven slots, Friday countdown and rest unchanged',flush=True)
