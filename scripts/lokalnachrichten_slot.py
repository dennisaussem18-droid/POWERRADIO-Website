"""Date-scoped POWER RADIO regional news placement; dry-run is read only."""
import datetime as dt
import json
import math
import os
import re
import sys
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

UTC=dt.timezone.utc
BERLIN=ZoneInfo("Europe/Berlin")
STATION=1687
NEWS=1
MANIFEST="radio/lokalnachrichten-next.json"
MAX_DEVIATION=100
OWN_TITLE=re.compile(r"^Lokalnachrichten (\d{2}\.\d{2}\.\d{4}) [–-] Alex \d{2}:\d{2}$")
PRETTY_NEWS_TITLE="Lokalnachrichten aus der Region"
REGULAR=("POWER RADIO – Friday Dance Classics", "POWER RADIO – Weekend Kickstart", "POWER RADIO – Sunday Feeling", "Gemischt in die Nacht", "POWER RADIO – Der Morgen", "POWER RADIO – Der Vormittag", "POWER RADIO – Der Tag", "POWER RADIO – Feierabend", "Der Tag", "Der Morgen", "Der Vormittag", "Wochenendmorgen", "POWER RADIO – Wochenendmorgen","POWER RADIO – Die Zeitreise","POWER RADIO – Samstag","POWER RADIO – Sonntag entspannt","POWER RADIO – Europa Hits","POWER RADIO – Friday Night","POWER RADIO – Midweek Mix","Saturday Night Mix –","POWER RADIO – Best of Music")
SPECIAL=("krimi","hörspiel","special","sonder","jahresrückblick","weihnacht","quiz","countdown","mix-abend","live","mitschnitte","lokalnachrichten","heimat")

def ensure(condition,message):
    if not condition: raise RuntimeError(message)

def when(s):
    v=dt.datetime.fromisoformat(s.replace("Z","+00:00"))
    ensure(v.tzinfo is not None,"Manifest timezone missing")
    return v.astimezone(UTC)

def event_when(s):
    v=dt.datetime.fromisoformat(s.replace("Z","+00:00"))
    return v.replace(tzinfo=UTC) if v.tzinfo is None else v.astimezone(UTC)

def event_key(e):
    return (e["id"],e["playlist_id"],event_when(e["start_at"]),int(e["duration"]))

def order(p):
    return [e["track_id"] for e in p["entries"]]

def records(x):
    if isinstance(x,dict):
        yield x
        for v in x.values(): yield from records(v)
    elif isinstance(x,list):
        for v in x: yield from records(v)

def api(path,method="GET",obj=None):
    if DRY: ensure(method=="GET","Dry-run write blocked")
    req=urllib.request.Request(
        f"https://api.radioadmin.laut.fm/stations/{STATION}"+path,
        method=method,
        data=json.dumps(obj).encode() if obj is not None else None,
        headers={"Authorization":"Bearer "+os.environ["LAUTFM_TOKEN"],
                 "Origin":"LautfmMCP","Accept":"application/json","Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=60) as r:
        raw=r.read()
        return json.loads(raw) if raw else {}

def events(): return api("/schedule/events")["events"]

def track(tid):
    matches=[x for x in records(api("/tracks/"+str(tid))) if x.get("id")==tid and "duration" in x]
    ensure(len(matches)==1,"Track missing/ambiguous")
    return matches[0]

def tracks(seq):
    result={}
    for i in range(0,len(seq),30):
        ids=set(seq[i:i+30])
        for x in records(api("/tracks/"+",".join(map(str,seq[i:i+30])))):
            if x.get("id") in ids and "duration" in x: result[x["id"]]=x
    ensure(set(result)==set(seq),"Missing track metadata")
    return result

def seconds(t):
    d=float(t["duration"])
    ensure(math.isfinite(d) and d>0,"Invalid track duration")
    return d

def looks_local_news(t):
    title=t.get("title","")
    return bool(OWN_TITLE.fullmatch(title) or (title==PRETTY_NEWS_TITLE and t.get("artist")=="POWER RADIO"))

def own_news(t,date):
    title=OWN_TITLE.fullmatch(t.get("title",""))
    album=t.get("album")
    if isinstance(album,dict): album=album.get("name") or album.get("title")
    # Keep old verified editions valid; new on-air title is clean, date remains in the album.
    date_ok=(title and title.group(1)==date.strftime("%d.%m.%Y")) or (
        t.get("title")==PRETTY_NEWS_TITLE and album==f"Lokalnachrichten · {date:%d.%m.%Y}")
    ensure(date_ok and t.get("artist")=="POWER RADIO" and t.get("own") is True and t.get("private") is True and t.get("type")=="moderation" and 30<=seconds(t)<=150,
           "Track not verified dated private Alex regional news")
    return True


def insert(seq,meta,news_id,news_seconds,min_tracks=12):
    ensure(len(seq)>=min_tracks and len(seq)==len(set(seq)) and seq[0]==NEWS and seq.count(NEWS)==1,"Source must be a sequential single-news hour")
    ensure(news_id not in seq and meta[NEWS].get("type")=="news","News source mismatch")
    boundaries=[(sum(seconds(meta[tid]) for tid in seq[:i]),i) for i in range(2,len(seq))
                if meta[seq[i-1]].get("type")=="song"]
    ensure(boundaries,"No safe song boundary")
    elapsed,index=min(boundaries,key=lambda v:abs(v[0]-1800))
    ensure(abs(elapsed-1800)<=MAX_DEVIATION,"No near-half-hour song boundary")
    desired=seq[:index]+[news_id]+seq[index:]
    total=sum(seconds(meta[x]) for x in seq)+news_seconds
    ensure(total>=3450 and desired.count(news_id)==1,"Source grossly too short or duplicate; final hourly music buffer required")
    return desired,elapsed,total,index


# The AutoDJ loops a short hourly list before the following scheduled hour.
# Reserve music at the END; the first/half-hour timings and existing order stay unchanged.
MIN_HOUR_WITH_BUFFER=3750
def buffer_track(weekly, weeklyslot, sourceid, seq, total):
    if total>=MIN_HOUR_WITH_BUFFER:
        return None, None, 0
    nearby={(weeklyslot+i)%168 for i in range(-3,4)}
    close_ids={e["playlist_id"] for e in weekly["entries"] if any(e["slot"]<=s<e["slot"]+int(e["duration"]) for s in nearby)}
    avoid=set(seq)
    for pid in sorted(close_ids-{sourceid}):
        avoid.update(order(api("/playlists/"+str(pid))))
    far=[]
    for d in (1,2,3,4,5,6):
        s=(weeklyslot+d*24)%168
        for e in weekly["entries"]:
            pid=e["playlist_id"]
            if e["slot"]<=s<e["slot"]+int(e["duration"]) and pid not in close_ids and pid not in far and pid!=weekly.get("base_playlist_id"):
                far.append(pid)
    for pid in far:
        p=api("/playlists/"+str(pid))
        title=p["title"]
        if not title.startswith(REGULAR) or any(x in title.lower() for x in SPECIAL) or p.get("shuffled") not in (False,0):
            continue
        ids=[t for t in dict.fromkeys(order(p)) if t not in avoid and t!=NEWS]
        if not ids: continue
        meta=tracks(ids)
        pool=[(seconds(meta[t]),t) for t in ids if meta[t].get("type")=="song" and 140<=seconds(meta[t])<=360 and total+seconds(meta[t])>=MIN_HOUR_WITH_BUFFER]
        if pool:
            duration,tid=min(pool,key=lambda z:(abs(total+z[0]-3800),z[1]))
            ensure(tid in order(api("/playlists/"+str(pid))),"Buffer song no longer in approved weekly source")
            return tid,pid,duration
    raise RuntimeError("No compatible, independently verified music buffer; hold booking")

def self_test():
    m={i:{"duration":285,"type":"song"} for i in range(2,15)}
    m[1]={"duration":158,"type":"news"}
    s=list(range(1,15))
    desired,elapsed,total,index=insert(s,m,200,84)
    ensure(desired[index]==200 and desired[0]==1 and abs(elapsed-1800)<=100 and total>=3600,"Insert test")
    try: insert(s+[1],m,200,84)
    except RuntimeError: pass
    else: raise RuntimeError("Duplicate news test failed")
    d=dt.date(2026,12,28)
    fresh={"artist":"POWER RADIO","title":PRETTY_NEWS_TITLE,"album":"Lokalnachrichten · 28.12.2026","type":"moderation","private":True,"own":True,"duration":84}
    ensure(looks_local_news(fresh) and own_news(fresh,d),"New display title/date test")
    try: own_news(fresh,d+dt.timedelta(days=1))
    except RuntimeError: pass
    else: raise RuntimeError("New-title stale date test failed")
    legacy={**fresh,"title":"Lokalnachrichten 28.12.2026 – Alex 16:30","album":""}
    ensure(own_news(legacy,d),"Legacy title compatibility")
    print("SELF TESTS PASS")

def dated_title_options(program,date,hour):
    return (f"{program} · {date:%d.%m.%Y} · {hour:02d} Uhr",
            f"{program} – Lokalnachrichten {date:%d.%m.%Y} {hour:02d} Uhr")

def main(m):
    global DRY
    required={"schema","mode","local_date","local_hour","track_id","expected_source_id","expected_source_title","checked_at","expires_at","source_urls","replace_track_id"}
    ensure(set(m)==required and m["schema"]==1 and m["mode"] in ("dry-run","book"),"Invalid manifest schema/mode")
    DRY=(m["mode"]=="dry-run")
    for field in ("local_hour","track_id","expected_source_id"):
        ensure(type(m[field]) is int,"Expected integer "+field)
    date=dt.date.fromisoformat(m["local_date"])
    hour=m["local_hour"]
    ensure(0<=hour<=23,"Invalid hour")
    now=dt.datetime.now(UTC)
    slot=dt.datetime.combine(date,dt.time(hour),BERLIN).astimezone(UTC)
    checked=when(m["checked_at"]);expiry=when(m["expires_at"])
    ensure(date in (now.astimezone(BERLIN).date(),now.astimezone(BERLIN).date()+dt.timedelta(days=1)) and now<slot-dt.timedelta(minutes=4) and slot<now+dt.timedelta(hours=3),
           "Only near-future same/next-date hour permitted")
    ensure(checked<=now+dt.timedelta(minutes=1) and now-checked<=dt.timedelta(minutes=30) and 0<(expiry-checked).total_seconds()<=7200,
           "Fresh explicit editorial check and at most two hours validity required")
    ensure(isinstance(m["source_urls"],list) and 4<=len(set(m["source_urls"]))<=20 and all(isinstance(s,str) and s.startswith("https://") for s in m["source_urls"]),
           "Explicit distinct source URLs required")
    sourceid=m["expected_source_id"];newsid=m["track_id"]
    ensure(sourceid>0 and newsid>0 and (m["replace_track_id"] is None or (type(m["replace_track_id"]) is int and m["replace_track_id"]>0)),"Invalid IDs")
    weekly=api("/schedule")
    weeklyslot=date.weekday()*24+hour
    matches=[e for e in weekly["entries"] if e["slot"]<=weeklyslot<e["slot"]+e["duration"]]
    ensure(len(matches)==1 and matches[0]["playlist_id"]==sourceid and int(matches[0]["duration"])==1,"Not an explicitly bound single-hour source")
    source=api("/playlists/"+str(sourceid))
    title=source["title"]
    ensure(title==m["expected_source_title"] and title.startswith(REGULAR) and not any(word in title.lower() for word in SPECIAL) and source.get("shuffled") in (False,0),"Unexpected/special/shuffled source")
    seq=order(source)
    t=track(newsid); own_news(t,date)
    meta=tracks(seq)
    ensure(all(not looks_local_news(meta[x]) for x in seq),"Weekly source already contains dated regional news")
    desired,elapsed,total,index=insert(seq,meta,newsid,seconds(t),min_tracks=6 if title.startswith("Saturday Night Mix –") else 12)
    tail_id,tail_source,tail_seconds=buffer_track(weekly,weeklyslot,sourceid,seq,total)
    if tail_id is not None:
        ensure(tail_id not in desired,"Duplicate tail song")
        desired.append(tail_id);total+=tail_seconds
    ensure(total>=MIN_HOUR_WITH_BUFFER and desired.count(NEWS)==1,"Insufficient end buffer")
    # Allow for variable station overhead and bulletin duration. Do not book if it can expire in flight.
    estimated=slot+dt.timedelta(seconds=elapsed)
    ensure(estimated+dt.timedelta(seconds=seconds(t)+120)<=expiry,"Bulletin would expire before expected end")
    program=next(prefix for prefix in REGULAR if title.startswith(prefix))
    new_title,legacy_title=dated_title_options(program,date,hour)
    catalog=api("/playlists")
    pids={p["id"]:p["title"] for p in records(catalog) if type(p.get("id")) is int and p.get("title") in (new_title,legacy_title)}
    ensure(len(pids)<=1,"Duplicate dated playlist")
    pid=next(iter(pids)) if pids else None
    # Retain exact existing title and ID, even on idempotent retry of older edition.
    playlist_title=pids[pid] if pid is not None else new_title
    es=events()
    overlaps=[e for e in es if event_when(e["start_at"])<slot+dt.timedelta(hours=1) and slot<event_when(e["start_at"])+dt.timedelta(hours=int(e["duration"]))]
    ensure(len(overlaps)<=1 and all(e["playlist_id"]==pid and event_when(e["start_at"])==slot and int(e["duration"])==1 for e in overlaps),"Conflicting dated event; do not overwrite")
    if pid is not None:
        ensure(pid!=sourceid and pid!=weekly.get("base_playlist_id") and all(e["playlist_id"]!=pid for e in weekly["entries"]),"Dated playlist present in weekly schedule")
        ensure(all(e in overlaps for e in es if e["playlist_id"]==pid),"Dated playlist referenced in another event")
        target=api("/playlists/"+str(pid))
        ensure(target.get("title")==playlist_title and target.get("shuffled") in (False,0),"Invalid target")
        old=order(target)
        if old!=desired:
            if old:
                old_id=m["replace_track_id"]
                ensure(old_id is not None and old.count(old_id)==1 and [x for x in old if x!=old_id] in (seq,seq+([tail_id] if tail_id is not None else [])),"Existing playlist not identical to source apart from explicit previous news")
                own_news(track(old_id),date)
            else:
                ensure(not overlaps,"Empty scheduled playlist; stop")
    else:
        old=[]
        ensure(m["replace_track_id"] is None,"Replacement requires existing verified playlist")
    report={"mode":m["mode"],"date":str(date),"hour":hour,"start_utc":slot.isoformat(),"estimated_news_start":estimated.astimezone(BERLIN).isoformat(),"expiry":expiry.isoformat(),"source_id":sourceid,"track_id":newsid,"playlist_id":pid,"event_id":overlaps[0]["id"] if overlaps else None,"sequence":desired,"duration":total,"previous_song":seq[index-1],"next_song":seq[index],"deviation_seconds":elapsed-1800,"end_buffer_track":tail_id,"end_buffer_source":tail_source,"end_buffer_seconds":tail_seconds}
    print("PLAN",json.dumps(report,ensure_ascii=False),flush=True)
    if DRY:
        ensure(api("/schedule")==weekly and set(map(event_key,events()))==set(map(event_key,es)) and order(api("/playlists/"+str(sourceid)))==seq,"Unexpected concurrent change during dry-run")
        if pid is not None: ensure(order(api("/playlists/"+str(pid)))==old,"Target changed in dry-run")
        print("DRY-RUN PASS: no station writes",flush=True)
        return
    ensure(dt.datetime.now(UTC)<slot-dt.timedelta(minutes=3),"Target too close")
    ensure(api("/schedule")==weekly and set(map(event_key,events()))==set(map(event_key,es)) and order(api("/playlists/"+str(sourceid)))==seq,"Concurrent schedule/source edit; hold")
    if pid is None:
        api("/playlists","POST",{"title":playlist_title,"color":"#28505e","description":"Einmalig geprüfte POWER RADIO Lokalnachrichten, "+str(date)+" "+str(hour)+" Uhr","shuffled":False})
        hits={p["id"] for p in records(api("/playlists")) if p.get("title")==playlist_title and type(p.get("id")) is int}
        ensure(len(hits)==1,"Playlist creation not unique")
        pid=hits.pop()
        ensure(order(api("/playlists/"+str(pid)))==[],"New playlist unexpectedly populated")
    else:
        ensure(order(api("/playlists/"+str(pid)))==old,"Target edited concurrently")
    # Guard the specific target only. Never edit a weekly or other dated program.
    ensure(dt.datetime.now(UTC)<slot-dt.timedelta(minutes=2) and api("/schedule")==weekly and set(map(event_key,events()))==set(map(event_key,es)),"Concurrent change or imminent start")
    if old!=desired: api("/playlists/"+str(pid),"PATCH",{"entries":desired})
    ensure(order(api("/playlists/"+str(pid)))==desired,"Exact target order not verified")
    ensure(order(api("/playlists/"+str(sourceid)))==seq and api("/schedule")==weekly and set(map(event_key,events()))==set(map(event_key,es)),"Source/schedule changed; no new event")
    if not overlaps:
        ensure(dt.datetime.now(UTC)<slot-dt.timedelta(minutes=2),"Too late for dated event")
        api("/schedule/events","POST",{"id":0,"playlist_id":pid,"start_at":slot.strftime("%Y-%m-%d %H:%M"),"duration":1})
    fresh=events()
    event=[e for e in fresh if e["playlist_id"]==pid and event_when(e["start_at"])==slot and int(e["duration"])==1]
    ensure(len(event)==1 and set(map(event_key,fresh))==set(map(event_key,es))|{event_key(event[0])},"Event mismatch")
    ensure(api("/schedule")==weekly and order(api("/playlists/"+str(sourceid)))==seq and order(api("/playlists/"+str(pid)))==desired,"Final integrity failed")
    print("CONFIRMED DATED LOCAL NEWS",event[0]["id"],"PLAYLIST",pid,"TRACK",newsid,"ESTIMATED START",estimated.astimezone(BERLIN).isoformat(),flush=True)

def structure_audit(manifest):
    """Use only the known weekly schedule, not a future dated bulletin. Never writes."""
    global DRY
    DRY=True
    ensure(set(manifest) in ({"schema","mode","test_duration","cases"},{"schema","mode","test_duration","cases","legacy_events"}) and manifest["schema"]==1 and manifest["mode"]=="structure-test","Bad structure fixture")
    d=float(manifest["test_duration"])
    ensure(30<=d<=150 and 1<=len(manifest["cases"])<=10,"Bad structure test bounds")
    weekly=api("/schedule"); es=events()
    successes=0
    for case in manifest["cases"]:
        ensure(set(case)=={"weekly_slot","source_id","source_title","expect"},"Unexpected structure fixture field")
        n=case["weekly_slot"]; sourceid=case["source_id"]
        ensure(type(n) is int and 0<=n<168 and type(sourceid) is int,"Bad fixture slot or source")
        result="reject"; reason=""; detail={}
        try:
            matches=[e for e in weekly["entries"] if e["slot"]<=n<e["slot"]+e["duration"]]
            ensure(len(matches)==1 and matches[0]["playlist_id"]==sourceid and int(matches[0]["duration"])==1,"Not an explicitly bound single-hour source")
            source=api("/playlists/"+str(sourceid)); title=source["title"]
            ensure(title==case["source_title"] and title.startswith(REGULAR) and not any(word in title.lower() for word in SPECIAL) and source.get("shuffled") in (False,0),"Unexpected/special/shuffled source")
            seq=order(source);meta=tracks(seq)
            ensure(all(not looks_local_news(meta[x]) for x in seq),"Weekly source already contains dated regional news")
            desired,elapsed,total,index=insert(seq,meta,-1,d,min_tracks=6 if title.startswith("Saturday Night Mix –") else 12)
            result="pass"; detail={"offset_seconds":elapsed,"duration_with_hypothetical_news":total,"previous_song":seq[index-1],"next_song":seq[index]}
            ensure(order(api("/playlists/"+str(sourceid)))==seq,"Source changed during structure audit")
        except RuntimeError as err:
            reason=str(err)
        ensure(result==case["expect"],"Expected "+case["expect"]+" but got "+result+" for "+case["source_title"]+" ("+reason+")")
        successes+=1
        print("STRUCTURE",json.dumps({"source_id":sourceid,"weekly_slot":n,"title":case["source_title"],"result":result,"reason":reason,**detail},ensure_ascii=False),flush=True)
    for item in manifest.get("legacy_events",[]):
        ensure(set(item)=={"program","date","hour","playlist_id","event_id"},"Invalid alias test fixture")
        date=dt.date.fromisoformat(item["date"]);hour=item["hour"]
        slot=dt.datetime.combine(date,dt.time(hour),BERLIN).astimezone(UTC)
        opts=dated_title_options(item["program"],date,hour)
        cats={p["id"]:p["title"] for p in records(api("/playlists")) if type(p.get("id")) is int and p.get("title") in opts}
        ensure(cats=={item["playlist_id"]:opts[1]},"Existing legacy title not unique")
        match=[e for e in es if e["id"]==item["event_id"] and e["playlist_id"]==item["playlist_id"] and event_when(e["start_at"])==slot and int(e["duration"])==1]
        ensure(len(match)==1,"Legacy event not found")
        print("LEGACY EVENT ALIAS VERIFIED",item["event_id"],item["playlist_id"],opts[1],flush=True)
    ensure(api("/schedule")==weekly and set(map(event_key,events()))==set(map(event_key,es)),"Schedule or event changed during structure test")
    print("STRUCTURE TESTS PASS",successes,"hypothetical duration only; no dated bulletin; no station writes",flush=True)

if __name__=="__main__":
    DRY=True
    self_test()
    if "--structure-test" in sys.argv:
        with open("radio/lokalnachrichten-structure-test.json",encoding="utf-8") as f: structure_audit(json.load(f))
    elif "--self-test" not in sys.argv:
        with open(MANIFEST,encoding="utf-8") as f: main(json.load(f))
