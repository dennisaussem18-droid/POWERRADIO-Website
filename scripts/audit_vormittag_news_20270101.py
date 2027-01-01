"""Date-scoped read-only plan for Friday 2027-01-01 Vormittag 10-12.
No station writes. Each plan keeps all original Alex moderation order and
remaining song order; only complete songs may be removed for broadcast fit.
"""
import datetime as dt, json, os, re, sys, itertools
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import scripts.lokalnachrichten_slot as r
from scripts.gradual_chart_rotation import key
r.DRY=True
DAY=dt.date(2027,1,1)
SRC=564881
NEWS=1
SPOT=20838651
REGION=-20270101 # hypothetical only
MAX_OVER=50
MAX_SPOT=180
MAX_LOCAL=100
def sec(x): return float(x["duration"])
def is_song(x): return x.get("type")=="song" and x.get("own") is not True and x.get("private") is False
def local_slot(h): return dt.datetime.combine(DAY,dt.time(h),r.BERLIN).astimezone(r.UTC)
def pack(seq,meta,regional_duration,spot_id=SPOT,regional_id=REGION):
    """Choose one spot and local placement at complete song boundaries."""
    durations={k:sec(t) for k,t in meta.items()}
    durations[regional_id]=regional_duration
    prefix=[NEWS]+list(seq)
    elapsed=0; spots=[]
    for i,x in enumerate(prefix[:-1],1):
        elapsed+=durations[x]
        if is_song(meta[x]) and abs(elapsed-1200)<=MAX_SPOT:spots.append((i,elapsed))
    best=None
    for i,spstart in spots:
        withspot=prefix[:i]+[spot_id]+prefix[i:]
        elapsed=0
        for j,x in enumerate(withspot[:-1],1):
            elapsed+=durations[x]
            if j<=i+1 or not is_song(meta[x]) or abs(elapsed-1800)>MAX_LOCAL:continue
            if elapsed-spstart-durations[spot_id]<180:continue
            out=withspot[:j]+[regional_id]+withspot[j:]
            # Prefer exact :30 time, then approx :20 teaser.
            score=(abs(elapsed-1800),abs(spstart-1200))
            if best is None or score<best[0]:best=(score,out,spstart,elapsed)
    return best
def candidates(segment,meta,regional_duration,regional_id):
    """Remove only complete songs, preserving all other tracks and their order."""
    fixed=sec(meta[NEWS])+sec(meta[SPOT])+regional_duration
    base=fixed+sum(sec(meta[t]) for t in segment)
    # No final moderation truncation even with positive overrun.
    idx=[i for i,x in enumerate(segment) if is_song(meta[x])]
    if not idx:return []
    res=[]
    for n in range(min(4,len(idx))+1):
        for removed_indices in itertools.combinations(idx,n):
            total=base-sum(sec(meta[segment[i]]) for i in removed_indices)
            if not 3600<=total<=3600+MAX_OVER:continue
            chosen=[t for i,t in enumerate(segment) if i not in removed_indices]
            if not chosen or not is_song(meta[chosen[-1]]):continue
            mods=sum(meta[x].get("type")=="moderation" for x in chosen)
            # Meaningful balance; no all-talk clustering in one hour.
            if not 5<=mods<=9:continue
            if sum(is_song(meta[x]) for x in chosen)<10:continue
            p=pack(chosen,meta,regional_duration,regional_id=regional_id)
            if p is None:continue
            score,out,spstart,locstart=p
            res.append(dict(sequence=out,source_kept=chosen,removed=[segment[i] for i in removed_indices],duration=total,spot_offset=spstart,regional_offset=locstart,mod_count=mods,song_count=sum(is_song(meta[x]) for x in chosen)))
    return res
def plan(seq,meta,regional_duration,regional_id=REGION):
    # Source spot twice. Reposition both without changing relative original songs/mods.
    base=[t for t in seq if t!=SPOT]
    assert len(base)==len(set(base))
    result=None
    # Prefer starts at moderation or natural song boundary (not an interrupted track).
    for split in range(12,len(base)-12):
        if not is_song(meta[base[split-1]]):continue
        if not 5<=sum(meta[t].get("type")=="moderation" for t in base[:split])<=9:continue
        a=candidates(base[:split],meta,regional_duration,regional_id)
        if not a:continue
        b=candidates(base[split:],meta,regional_duration,regional_id)
        if not b:continue
        for l in a:
            for h in b:
                removes=len(l["removed"])+len(h["removed"])
                # No hour starts late by more than 50s; favor exact total first
                # then half-hour, then spot. Removals primary since user asked
                # preservation. No added songs.
                score=(removes,max(l["duration"],h["duration"])-3600,
                  (l["duration"]+h["duration"])-7200,
                  abs(l["regional_offset"]-1800)+abs(h["regional_offset"]-1800),
                  abs(l["spot_offset"]-1200)+abs(h["spot_offset"]-1200))
                if result is None or score<result[0]:result=(score,l,h)
    if result is None:return None
    score,a,b=result
    all_kept=a["source_kept"]+b["source_kept"]
    removed=a["removed"]+b["removed"]
    assert [t for t in base if t not in removed]==all_kept
    assert [t for t in base if meta[t].get("type")=="moderation"]==[t for t in all_kept if meta[t].get("type")=="moderation"]
    assert all(is_song(meta[t]) for t in removed)
    songs=[t for t in all_kept if is_song(meta[t])]
    assert len(songs)==len(set(songs)) and len({key(meta[t]) for t in songs})==len(songs)
    for h in (a,b):
        assert h["sequence"][0]==NEWS and h["sequence"].count(NEWS)==1 and h["sequence"].count(SPOT)==1 and h["sequence"].count(regional_id)==1
        assert h["sequence"][-1] in songs
        assert 3600<=h["duration"]<=3650 and abs(h["regional_offset"]-1800)<=100 and abs(h["spot_offset"]-1200)<=180
    return dict(removals=removed,removed_songs=[{k:meta[t].get(k) for k in ("id","artist","title","duration")} for t in removed],score=score,hours=[dict(local_hour=10,**a),dict(local_hour=11,**b)])
def audit_source():
    now=dt.datetime.now(r.BERLIN)
    assert now.date()==DAY and now.astimezone(r.UTC)<local_slot(10)-dt.timedelta(minutes=5),"Expired or too near"
    weekly=r.api("/schedule");events=r.events();p=r.api("/playlists/"+str(SRC));seq=r.order(p)
    match=[e for e in weekly["entries"] if e["slot"]<=4*24+10<e["slot"]+int(e["duration"])]
    assert len(match)==1 and match[0]["playlist_id"]==SRC and match[0]["slot"]==106 and int(match[0]["duration"])==2,"Unexpected Friday weekly source"
    assert p["shuffled"] is False and "Vormittag" in p["title"] and "Alex" in p["title"]
    assert not [e for e in events if r.event_when(e["start_at"])<local_slot(12) and local_slot(10)<r.event_when(e["start_at"])+dt.timedelta(hours=int(e["duration"]))],"Overlapping dated events"
    assert seq.count(SPOT)==2 and NEWS not in seq and len(seq)==46
    meta=r.tracks(sorted(set(seq)|{NEWS}))
    assert meta[NEWS]["type"]=="news"
    assert meta[SPOT]["type"]=="jingle" and meta[SPOT]["own"] is True and meta[SPOT]["private"] is True
    s=[meta[t] for t in seq if is_song(meta[t])]
    m=[meta[t] for t in seq if meta[t]["type"]=="moderation"]
    assert len(s)==30 and len(m)==14 and all(x.get("artist")=="POWER RADIO" and x.get("own") is True and x.get("private") is True and x["title"].startswith("Alex Vormittag 2027-01-01") for x in m)
    assert len({key(x) for x in s})==30
    print("SOURCE",json.dumps(dict(id=SRC,title=p["title"],duration=p["duration"],sequence=seq,news_duration=sec(meta[NEWS]),spot=sec(meta[SPOT]),tracks=[{k:meta[t].get(k) for k in ("id","artist","title","type","duration","own","private")} for t in seq]),ensure_ascii=False),flush=True)
    return weekly,events,p,seq,meta
def main():
    weekly,events,p,seq,meta=audit_source()
    tid=os.environ.get("VERIFIED_REGIONAL_TRACK_ID","").strip()
    if tid:
        # Optional actual metadata dry-run; never mutate in this script.
        tid=int(tid);assert tid not in seq and tid!=NEWS
        t=r.track(tid);r.own_news(t,DAY);meta[tid]=t
        assert 30<=sec(t)<=150
        tests=[(sec(t),tid)]
    else:
        tests=[(d,REGION) for d in (75,80,85,90,95,100,105,110,115,120,125)]
    ok=0
    for duration,region_id in tests:
        result=plan(seq,meta,duration,region_id)
        if result is None:
            print("NO_PLAN",duration,flush=True)
        else:
            print("VORMITTAG_NEWS_PLAN",json.dumps(dict(regional_duration=duration,region_id=region_id,source_id=SRC,date=str(DAY),**result),ensure_ascii=False),flush=True);ok+=1
    assert ok>0,"No safe complete-song plan"
    assert r.api("/schedule")==weekly and set(map(r.event_key,r.events()))==set(map(r.event_key,events)) and r.order(r.api("/playlists/"+str(SRC)))==seq,"Source or schedule changed concurrently"
    print("READ_ONLY_PASS",ok,"all source and schedule arrays unchanged",flush=True)
if __name__=="__main__":main()
