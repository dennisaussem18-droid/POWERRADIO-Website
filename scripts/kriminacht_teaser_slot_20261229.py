"""One-off 29 Dec 2026 specific teaser overlays; never changes weekly or live sources."""
import datetime as dt
import json
import sys
import lokalnachrichten_slot as r

DATE=dt.date(2026,12,29)
TITLE="POWER RADIO Krimi-Nacht – Teaser 29.12.2026"
ALBUM="Krimi-Nacht 29.12.2026"
SOURCES={14:562785,16:562787,18:562789,20:562791,22:557245}
CASES=json.loads("[{\"hour\":14,\"source_id\":562785,\"source_title\":\"Der Tag – Stunde 06 – R0008-51765799436-1\",\"source_order\":[1,19896219,3220498,116196,91171,19893862,955828,147046,146017,1182056,6001098,133010,6527526,19849290,1306968,11783461,34725,16545320],\"teaser_index\":5},{\"hour\":16,\"source_id\":562787,\"source_title\":\"Der Tag – Stunde 08 – R0008-51765799436-1\",\"source_order\":[1,19896219,271398,1524830,153694,19893862,1178589,2590066,12267915,125968,19356971,225146,4276665,19849290,4221665,134757,2674134,396149,865794],\"teaser_index\":5},{\"hour\":18,\"source_id\":562789,\"source_title\":\"Der Tag – Stunde 10 – R0008-51765799436-1\",\"source_order\":[1,19896219,17068917,269134,10406835,19893862,3815254,113977,792042,203388,233584,12593546,19079017,19849290,1445898,4133590,3804657,112966,3583600],\"teaser_index\":7},{\"hour\":20,\"source_id\":562791,\"source_title\":\"Der Tag – Stunde 12 – R0008-51765799436-1\",\"source_order\":[1,19896219,1096376,1807728,1526641,19893862,19527134,867446,86888,19079018,307158,2426240,307860,19849290,593434,1127394,2455569,15495562,10099332],\"teaser_index\":5},{\"hour\":22,\"source_id\":557245,\"source_title\":\"Gemischt in die Nacht – Radiohits Stunde 16 – 20261128-1147 – Werbung 556578\",\"source_order\":[1,19896219,8257120,10962232,96889,2935,19893862,103240,631932,90221,100831,1066546,8616501,83371,129554,19849290,150379,171832],\"teaser_index\":5}]")
DESC="Einmalige POWER RADIO Krimi-Nacht-Vorschau, 29.12.2026"

def ensure(c,m): r.ensure(c,m)
def ek(es):return set(map(r.event_key,es))
def now():return dt.datetime.now(r.UTC)
def slot_time(h):return dt.datetime.combine(DATE,dt.time(h),r.BERLIN).astimezone(r.UTC)
def slot_events(es,slot):
    return [e for e in es if r.event_when(e["start_at"])<slot+dt.timedelta(hours=1) and slot<r.event_when(e["start_at"])+dt.timedelta(hours=int(e["duration"]))]
def target_title(case):
    return ("Der Tag" if case["hour"]<22 else "Gemischt in die Nacht")+f" · 29.12.2026 · {case['hour']:02d} Uhr"
def snapshot(case,weekly,teaser):
    h=case["hour"]; sid=SOURCES[h]
    ensure(sid==case["source_id"],"Unexpected source id")
    w=[x for x in weekly["entries"] if x["slot"]<=DATE.weekday()*24+h<x["slot"]+x["duration"]]
    ensure(len(w)==1 and w[0]["playlist_id"]==sid and int(w[0]["duration"])==1,"Unexpected weekly slot")
    p=r.api("/playlists/"+str(sid)); seq=r.order(p); meta=r.tracks(seq)
    ensure(p["title"]==case["source_title"] and p.get("shuffled") in (False,0) and seq==case["source_order"] and seq[0]==1 and seq.count(1)==1 and len(seq)==len(set(seq)),"Source changed or not sequential")
    ensure(meta[1].get("type")=="news" and not any(r.looks_local_news(meta[x]) for x in seq),"Source news metadata mismatch")
    tid=teaser["id"]; i=case["teaser_index"]
    ensure(tid not in seq and meta[seq[i-1]].get("type")=="song","Invalid teaser boundary")
    elapsed=sum(r.seconds(meta[x]) for x in seq[:i])
    ensure(abs(elapsed-900)<=120,"Teaser too far from quarter hour")
    new=seq[:i]+[tid]+seq[i:]
    meta[tid]=teaser
    ensure(sum(r.seconds(meta[x]) for x in new)>=3600 and [x for x in new if x!=tid]==seq,"Original list not preserved")
    return seq,meta,new,elapsed

def target(case,weekly,es):
    s=slot_time(case["hour"]); title=target_title(case)
    titles={p["id"]:p["title"] for p in r.records(r.api("/playlists")) if p.get("title")==title and type(p.get("id")) is int}
    ensure(len(titles)<=1,"Duplicate title")
    pid=next(iter(titles)) if titles else None
    overlaps=slot_events(es,s)
    ensure(len(overlaps)<=1 and all(e["playlist_id"]==pid and r.event_when(e["start_at"])==s and int(e["duration"])==1 for e in overlaps),"Conflicting existing dated event")
    if pid is None:
        ensure(not overlaps,"Unknown event")
        return None,None,[]
    ensure(pid!=weekly["base_playlist_id"] and all(e["playlist_id"]!=pid for e in weekly["entries"]) and all(e in overlaps for e in es if e["playlist_id"]==pid),"Unsafe target reference")
    q=r.api("/playlists/"+str(pid))
    ensure(q.get("title")==title and q.get("description")==DESC and q.get("shuffled") in (False,0),"Target not exact own teaser copy")
    return pid,overlaps[0] if overlaps else None,r.order(q)

def verify_same(case,weekly,es,seq):
    ensure(now()<slot_time(case["hour"])-dt.timedelta(minutes=4),"Slot now too close")
    ensure(r.api("/schedule")==weekly and ek(r.events())==ek(es) and r.order(r.api("/playlists/"+str(case["source_id"])))==seq,"Concurrent schedule/source change")

def prepare(case,weekly,es,teaser):
    seq,meta,want,elapsed=snapshot(case,weekly,teaser)
    pid,event,old=target(case,weekly,es)
    ensure(old in ([],want) and (not event or old==want),"Target differs; don't overwrite")
    if old==[]:ensure(not event,"Scheduled empty target")
    # Prove a safe later local-news insertion without choosing a bulletin prematurely.
    insert,offset,total,index=r.insert(want,meta,-1,125)
    ensure(insert.count(-1)==1 and [x for x in insert if x!=-1]==want,"Combined dry-run did not preserve teaser")
    print("TEASER PLAN",json.dumps({"hour":case["hour"],"source":case["source_id"],"playlist":pid,"event":event["id"] if event else None,"teaser_at":str((slot_time(case["hour"])+dt.timedelta(seconds=elapsed)).astimezone(r.BERLIN)),"hypothetical_local_at":str((slot_time(case["hour"])+dt.timedelta(seconds=offset)).astimezone(r.BERLIN)),"teaser_order":want,"teaser_duration":sum(r.seconds(meta[x]) for x in want),"combined_test_duration":total},ensure_ascii=False),flush=True)
    return seq,meta,want,pid,event,old,elapsed

def book_teasers(weekly,es,teaser,dry):
    # Preflight all five before any playlist mutation.
    for case in CASES:
        verify_same(case,weekly,es,case["source_order"])
        prepare(case,weekly,es,teaser)
    if dry:
        ensure(r.api("/schedule")==weekly and ek(r.events())==ek(es),"Concurrent change during dry-run")
        print("ALL FIVE DRY RUN PASS",flush=True);return
    for case in CASES:
        seq,meta,want,pid,event,old,elapsed=prepare(case,weekly,es,teaser)
        verify_same(case,weekly,es,seq)
        if pid is None:
            r.api("/playlists","POST",{"title":target_title(case),"description":DESC,"color":"#28505e","shuffled":False})
            pid,event,old=target(case,weekly,es)
            ensure(pid is not None and not event and old==[],"Creation not unique")
        verify_same(case,weekly,es,seq)
        ensure(r.order(r.api("/playlists/"+str(pid)))==old,"Target changed in flight")
        if old!=want:r.api("/playlists/"+str(pid),"PATCH",{"entries":want})
        ensure(r.order(r.api("/playlists/"+str(pid)))==want,"Exact target not verified")
        verify_same(case,weekly,es,seq)
        if event is None:
            s=slot_time(case["hour"])
            r.api("/schedule/events","POST",{"id":0,"playlist_id":pid,"start_at":s.strftime("%Y-%m-%d %H:%M"),"duration":1})
        fresh=r.events(); m=slot_events(fresh,slot_time(case["hour"]))
        ensure(len(m)==1 and m[0]["playlist_id"]==pid and r.event_when(m[0]["start_at"])==slot_time(case["hour"]) and int(m[0]["duration"])==1,"Exact event not verified")
        ensure(ek(fresh)==ek(es)|{r.event_key(m[0])},"Unexpected event change")
        es=fresh
        verify_same(case,weekly,es,seq)
        ensure(r.order(r.api("/playlists/"+str(pid)))==want,"Final target not verified")
        print("TEASER BOOKED",case["hour"],m[0]["id"],pid,"TRACK",teaser["id"],flush=True)

def add_news(weekly,es,teaser,cfg,dry):
    required={"hour","track_id","expected_event_id","expected_playlist_id","checked_at","expires_at","source_urls","replace_track_id"}
    ensure(set(cfg)==required and cfg["hour"] in SOURCES,"Bad news config")
    h=cfg["hour"]; case=next(c for c in CASES if c["hour"]==h); slot=slot_time(h)
    check=r.when(cfg["checked_at"]); expiry=r.when(cfg["expires_at"]); current=now()
    ensure(current<slot-dt.timedelta(minutes=4) and slot<current+dt.timedelta(hours=3) and check<=current+dt.timedelta(minutes=1) and current-check<=dt.timedelta(minutes=30) and 0<(expiry-check).total_seconds()<=7200,"News freshness constraints")
    urls=cfg["source_urls"]; ensure(isinstance(urls,list) and 4<=len(set(urls))<=20 and all(isinstance(s,str) and s.startswith("https://") for s in urls),"Explicit source URLs")
    seq,meta,with_teaser,elapsed=snapshot(case,weekly,teaser)
    nid=cfg["track_id"]; news=r.track(nid); r.own_news(news,DATE)
    pid,event,old=target(case,weekly,es)
    ensure(pid==cfg["expected_playlist_id"] and event and event["id"]==cfg["expected_event_id"],"Not the explicitly confirmed dated teaser slot")
    desired,offset,total,index=r.insert(with_teaser,meta,nid,r.seconds(news))
    ensure((slot+dt.timedelta(seconds=offset+r.seconds(news)+120))<=expiry,"News expires before end")
    ensure([x for x in desired if x not in (nid,teaser["id"])]==seq and desired.count(teaser["id"])==1 and desired.count(nid)==1,"Combined exact original integrity")
    if old!=with_teaser and old!=desired:
        prev=cfg["replace_track_id"]
        ensure(type(prev) is int and prev!=nid and old.count(prev)==1 and [x for x in old if x!=prev]==with_teaser,"Existing target contains unexpected content")
        r.own_news(r.track(prev),DATE)
    else:
        ensure(cfg["replace_track_id"] is None or old==desired,"Unexpected previous-news declaration")
    verify_same(case,weekly,es,seq)
    ensure(r.order(r.api("/playlists/"+str(pid)))==old,"Target changed")
    print("COMBINED PLAN",h,event["id"],pid,"TRACK",nid,"TEASER",teaser["id"],"LOCAL START",str((slot+dt.timedelta(seconds=offset)).astimezone(r.BERLIN)),"TOTAL",total,json.dumps(desired),flush=True)
    if dry:
        print("COMBINED DRY RUN PASS",flush=True);return
    if old!=desired:r.api("/playlists/"+str(pid),"PATCH",{"entries":desired})
    ensure(r.order(r.api("/playlists/"+str(pid)))==desired,"Exact combined order not verified")
    verify_same(case,weekly,es,seq)
    print("CONFIRMED COMBINED LOCAL NEWS",event["id"],"PLAYLIST",pid,"TRACK",nid,"TEASER",teaser["id"],"ESTIMATED START",str((slot+dt.timedelta(seconds=offset)).astimezone(r.BERLIN)),flush=True)

def main(cfg):
    mode=cfg["mode"]; ensure(mode in ("dry-run","book-teaser","dry-news","book-news"),"Unknown mode")
    dry=mode.startswith("dry"); r.DRY=dry
    ensure(now().astimezone(r.BERLIN).date()==DATE,"Only 29.12.2026")
    teaser=r.track(cfg["teaser_id"])
    ensure(teaser.get("id")==cfg["teaser_id"] and teaser.get("title")==TITLE and teaser.get("artist")=="POWER RADIO" and teaser.get("album")==ALBUM and teaser.get("own") is True and teaser.get("private") is True and teaser.get("type")=="moderation" and 21<=r.seconds(teaser)<=24,"Exact own private teaser not verified")
    weekly=r.api("/schedule");es=r.events()
    if mode in ("dry-run","book-teaser"):
        ensure(set(cfg)=={"mode","teaser_id"},"Unexpected manifest fields")
        book_teasers(weekly,es,teaser,dry)
    else:
        ensure(set(cfg)=={"mode","teaser_id","news"},"Unexpected news manifest fields")
        add_news(weekly,es,teaser,cfg["news"],dry)
if __name__=="__main__":
    with open("radio/kriminacht-teaser-20261229.json",encoding="utf-8") as f: main(json.load(f))
