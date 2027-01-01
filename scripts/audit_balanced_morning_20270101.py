"""Read-only balanced morning audit, 2027-01-01. No station writes."""
import datetime as dt, json, os, re, random, urllib.parse, urllib.request, concurrent.futures, collections, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import scripts.lokalnachrichten_slot as r
from scripts.gradual_chart_rotation import POLICY,HITS,key,BAD,is_christmas_track,PARTY
r.DRY=True
NEWS=1
SPOT=20838651
BLOCK=set(POLICY["blockedIds"])|{17376917,10476130}
PIDS={"weekday":[564124,564125,564126,564127],"sat":[557353,557354,557355,557356],"sun":[557363,557364,557365,557366]}
def clean(x):
    desc=" ".join(str(x.get(k) or "") for k in ("artist","title","album","genre"))
    return (x.get("type")=="song" and x.get("own") is not True and x.get("private") is False
      and x.get("id") not in BLOCK and 120<=float(x.get("duration",0))<=420 and key(x) in HITS
      and not BAD.search(desc) and not is_christmas_track(x) and key(x)!=("ninachuba","wildberrylillet"))
def stale_ad(x):
    return bool(re.search(r"regiosnack|weihnachtswunder|adventskalender|weihnachtswerbung",str(x.get("artist"))+" "+str(x.get("title")),re.I) and x.get("own") is True)
def year(x): return HITS[key(x)]["year"]
def century(x): return year(x)<2000
def slim(x):
    return {k:x.get(k) for k in ("id","artist","title","type","private","own","album","genre","duration","release_year","year")}
def query(k_h):
    k,h=k_h
    q=urllib.parse.urlencode(dict(artist=h["artist"],title=h["title"],type="song"))
    try:
        return [x for x in r.records(r.api("/tracks?"+q)) if isinstance(x.get("id"),int) and key(x)==k and clean(x)]
    except Exception as e:
        print("QUERY_FAILED",h["artist"],h["title"],type(e).__name__,flush=True)
        return []
weekly=r.api("/schedule"); events=r.events()
playlists={pid:r.api("/playlists/"+str(pid)) for rows in PIDS.values() for pid in rows}
allids=sorted(set(x for p in playlists.values() for x in r.order(p))|{NEWS,SPOT})
meta=r.tracks(allids)
assert meta[NEWS]["type"]=="news" and meta[SPOT]["type"]=="jingle" and meta[SPOT]["own"] is True and meta[SPOT]["private"] is True
for mode,pids in PIDS.items():
    for hour,pid in zip(range(6,10),pids):
        p=playlists[pid]
        assert p["shuffled"] is False
        ms=[meta[t] for t in r.order(p)]
        songs=[x for x in ms if x.get("type")=="song" and x.get("own") is not True and x.get("private") is False]
        print("MORNING_AUDIT",json.dumps(dict(group=mode,hour=hour,id=pid,title=p["title"],duration=p["duration"],songs=len(songs),known=sum(key(x) in HITS for x in songs),known_old=sum(key(x) in HITS and century(x) for x in songs),known_new=sum(key(x) in HITS and not century(x) for x in songs),entries=r.order(p),word_tracks=[slim(x) for x in ms if x not in songs]),ensure_ascii=False),flush=True)
# Chart-evidenced existing exact matches plus read-only exact search.
candidates=[x for x in meta.values() if clean(x)]
with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
    for rows in ex.map(query,HITS.items()):candidates.extend(rows)
ids=sorted({x["id"] for x in candidates})
poolrows=list(r.tracks(ids).values())
pool={}
for x in poolrows:
    if not clean(x):continue
    k=key(x); best=pool.get(k)
    if not best or (not bool(x.get("album")),not bool(x.get("genre")),x["id"])<(not bool(best.get("album")),not bool(best.get("genre")),best["id"]):pool[k]=x
print("POOL",len(pool),"decades",dict(collections.Counter(year(x)//10*10 for x in pool.values())),flush=True)
# User wants balanced old/new, alternating broad era and diverse decades within
# those halves. Select exact-duration one-hour lists from the verified pool,
# preserve station-owned word tracks and news, reshuffle songs at track boundaries.
def plan_hour(p, hour, group, used, seed):
    oldseq=r.order(p); old=[meta[x] for x in oldseq]
    real_songs=[x for x in old if x.get("type")=="song" and x.get("own") is not True and x.get("private") is False]
    word=[]; gaps=[]; song_index=0
    for x in old:
        if x in real_songs:
            song_index+=1
        elif x["id"]!=SPOT and not stale_ad(x):
            if r.looks_local_news(x):
                raise RuntimeError("Dated local news; must be checked separately")
            word.append(x);gaps.append(song_index)
    assert old[0]["id"]==NEWS and word[0]["id"]==NEWS and sum(x["id"]==NEWS for x in word)==1
    song_count=len(real_songs); assert 8<=song_count<=20
    fixed=sum(float(x["duration"]) for x in word)+float(meta[SPOT]["duration"])
    available=[x for x in pool.values() if key(x) not in used]
    if group!="weekday":
        # Conservative: preserve the weekend's existing songs as much as possible and
        # only add softer artists already reviewed for the station. No louder EDM.
        mellow={re.sub(r"[^a-z0-9]","",a.lower()) for a in POLICY["mellowAllowArtists"]}
        origkeys={key(x) for x in real_songs}
        available=[x for x in available if (key(x) in origkeys or key(x)[0] in mellow) and not PARTY.search(" ".join(str(x.get(k) or "") for k in ("artist","title","album","genre")))]
    by={d:[x for x in available if year(x)//10*10==d] for d in (1970,1980,1990,2000,2010,2020)}
    oldkeys={key(x) for x in real_songs}
    rng=random.Random(seed)
    best=None
    for count in (song_count,song_count-1,song_count+1,song_count-2,song_count+2):
        if not 8<=count<=20:continue
        nold=count//2; nnew=count-nold
        n_by={}
        for ds,n in [((1970,1980,1990),nold),((2000,2010,2020),nnew)]:
            if n<3:continue
            base=n//3; rest=n%3
            # 2020s receive first extra in newer half; 90s in older half.
            for d in ds:n_by[d]=base+int(d in ds[3-rest:] if rest else False)
        if any(len(by[d])<n for d,n in n_by.items()):continue
        for _ in range(2600):
            chosen=[]
            for d,n in n_by.items():
                # weighted preference for familiar existing songs where they fit.
                ranks=sorted(by[d],key=lambda x:rng.random()**(1.0/(3 if key(x) in oldkeys else 1)),reverse=True)
                chosen.extend(ranks[:n])
            a=[key(x)[0] for x in chosen]
            if len(a)!=len(set(a)):continue
            total=fixed+sum(float(x["duration"]) for x in chosen)
            if not 3600<=total<=3690:continue
            retained=sum(key(x) in oldkeys for x in chosen)
            quality=(abs(total-3620)+1.5*(len(chosen)-retained),abs(count-song_count),-retained)
            if best is None or quality<best[0]:best=(quality,chosen,total,retained)
        if best and best[0][0]<30 and count==song_count:break
    if not best:return None
    _,chosen,total,retained=best
    olds=[x for x in chosen if century(x)]; news=[x for x in chosen if not century(x)]
    rng.shuffle(olds);rng.shuffle(news)
    mixed=[]
    while olds or news:
        for lst in (news,olds):
            if lst:mixed.append(lst.pop())
    if [key(x) for x in mixed]==[key(x) for x in real_songs]:raise RuntimeError("Unchanged sequence")
    # Keep word items in their original relative order, mapping original song
    # boundaries to the new count proportionately; news always first.
    at=collections.defaultdict(list)
    for x,gap in zip(word,gaps):at[round(gap*len(mixed)/song_count)].append(x)
    seq=[]
    for i in range(len(mixed)+1):
        seq.extend(at[i])
        if i<len(mixed):seq.append(mixed[i])
    elapsed=0; positions=[]
    for i,x in enumerate(seq[:-1],1):
        elapsed+=float(x["duration"])
        if x in mixed and 600<=elapsed<=2100:positions.append((abs(elapsed-1200),i,elapsed))
    if not positions:raise RuntimeError("No complete-track teaser boundary")
    _,index,offset=min(positions)
    seq.insert(index,meta[SPOT])
    assert seq[0]["id"]==NEWS and sum(x["id"]==SPOT for x in seq)==1
    assert len({key(x) for x in mixed})==len(mixed) and not ({key(x) for x in mixed}&used)
    assert [x["id"] for x in seq if x not in mixed and x["id"]!=SPOT]==[x["id"] for x in word]
    assert 3600<=sum(float(x["duration"]) for x in seq)<=3690
    return dict(group=group,hour=hour,source_id=p["id"],source_title=p["title"],old_entries=oldseq,new_entries=[x["id"] for x in seq],duration=total,old_count=len(olds),new_count=len(news),decades=dict(collections.Counter(year(x)//10*10 for x in mixed)),retained=retained,removed=len(real_songs)-retained,added=len(mixed)-retained,spot_offset_seconds=offset,song_evidence=[dict(id=x["id"],artist=x["artist"],title=x["title"],duration=x["duration"],chart_year=year(x),rank=HITS[key(x)]["rank"],source=HITS[key(x)]["source"]) for x in mixed],fixed_ids=[x["id"] for x in word])
for group,pids in PIDS.items():
    used=set()
    # Weekday first plan the immediately available 08–10, then 06–08.
    order=[2,3,0,1] if group=="weekday" else list(range(4))
    for j in order:
        pid=pids[j]; hour=j+6
        try: out=plan_hour(playlists[pid],hour,group,used,270101*10+hour)
        except Exception as e:
            print("NO_PLAN",group,hour,type(e).__name__,str(e),flush=True);continue
        if not out:
            print("NO_PLAN",group,hour,"No verified exact-duration balanced candidate",flush=True);continue
        used|={key(x) for x in out["song_evidence"]}
        # Count eras from the songs, independent of mutated shuffle buffers.
        out["old_count"]=sum(x["chart_year"]<2000 for x in out["song_evidence"])
        out["new_count"]=len(out["song_evidence"])-out["old_count"]
        if group=="weekday":
            slot=4*24+hour
            assert any(e["slot"]<=slot<e["slot"]+int(e["duration"]) and e["playlist_id"]==pid for e in weekly["entries"])
            now=dt.datetime.now(r.BERLIN)
            start=dt.datetime.combine(now.date(),dt.time(hour),r.BERLIN).astimezone(r.UTC)
            out["date"]=str(now.date());out["future_today"]=(now.astimezone(r.UTC)+dt.timedelta(minutes=5)<start)
            out["overlapping_dated_events"]=[dict(id=e["id"],playlist_id=e["playlist_id"],start_at=e["start_at"],duration=e["duration"]) for e in events if r.event_when(e["start_at"])<start+dt.timedelta(hours=1) and start<r.event_when(e["start_at"])+dt.timedelta(hours=int(e["duration"]))]
        print("MORNING_PLAN",json.dumps(out,ensure_ascii=False),flush=True)
print("READ_ONLY_DONE",flush=True)
