"""One-off Friday 01.01.2027 Vormittag regional news; no recurring changes.
Single two-hour dated event, no multi-POST partial binding risk.
Default dry only. Explicit manifest and --book are BOTH required to mutate.
"""
import datetime as dt, json, os, sys, urllib.request
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import scripts.audit_vormittag_news_20270101 as a
import scripts.lokalnachrichten_slot as r
TITLE="POWER RADIO – Der Vormittag mit Alex · 01.01.2027 · 10–12 Uhr"
SOURCE_SEQUENCE=[20838663,5973880,10707705,20838667,19506336,1707615,20838668,19465777,20838651,19986501,20838669,3423193,3774867,20838682,4565146,3425446,20838683,10067285,12499789,20838684,2275065,4808269,2578616,20838685,2525482,11520220,20838686,17594769,6001753,20838687,20359835,20838651,15841405,20838661,9642186,6352745,20838662,5346641,3858230,20838664,20236427,1324827,20838666,5162246,777929,195219]
START=a.local_slot(10)
END=a.local_slot(12)
FIELDS={"schema","mode","local_date","track_id","expected_source_id","checked_at","expires_at","source_urls"}

def ensure(c,m): r.ensure(c,m)
def before_cutoff(now=None):
    now=now or dt.datetime.now(r.UTC)
    ensure(now.astimezone(r.BERLIN).date()==a.DAY and now<START-dt.timedelta(minutes=5),"Expired, wrong date or within five minutes of start")
    return now

def actual_manifest(m,now=None):
    now=before_cutoff(now)
    ensure(set(m)==FIELDS and m["schema"]==1 and m["mode"] in ("dry-run","book"),"Invalid manifest")
    ensure(m["local_date"]==str(a.DAY) and type(m["expected_source_id"]) is int and m["expected_source_id"]==a.SRC,"Wrong source/date")
    ensure(type(m["track_id"]) is int and m["track_id"]>1 and m["track_id"] not in SOURCE_SEQUENCE,"Invalid regional ID")
    checked=r.when(m["checked_at"]);expiry=r.when(m["expires_at"])
    ensure(checked<=now and now-checked<=dt.timedelta(minutes=30),"Editorial verification must be recent and not future")
    ensure(0<(expiry-checked).total_seconds()<=7200,"Maximum editorial expiry is 2h")
    urls=m["source_urls"]
    ensure(isinstance(urls,list) and 4<=len(set(urls))<=20 and all(isinstance(s,str) and s.startswith("https://") for s in urls),"At least four distinct HTTPS source URLs required")
    return expiry

def current():
    # Metadata only. Public current_playlist may be null; do not make a write if its identity is unavailable.
    request=urllib.request.Request("https://api.laut.fm/station/powerradio",headers={"Accept":"application/json","User-Agent":"POWER-RADIO hour planning"})
    with urllib.request.urlopen(request,timeout=15) as result:
        obj=json.load(result).get("current_playlist")
    ensure(isinstance(obj,dict),"Public current-playlist identity unavailable")
    print("PUBLIC_CURRENT_PLAYLIST",json.dumps(obj,ensure_ascii=False),flush=True)
    identity=obj.get("id",obj.get("playlist_id"))
    title=obj.get("title",obj.get("name"))
    ensure(type(identity) is int or (isinstance(title,str) and title.strip()),"Public current-playlist identity unavailable")
    return identity,title

def targets():
    return {p["id"] for p in r.records(r.api("/playlists")) if p.get("title")==TITLE and type(p.get("id")) is int}
def overlaps(es):
    return [e for e in es if r.event_when(e["start_at"])<END and START<r.event_when(e["start_at"])+dt.timedelta(hours=int(e["duration"]))]
def binding(e,pid):
    return e["playlist_id"]==pid and r.event_when(e["start_at"])==START and int(e["duration"])==2
def keys(es):
    return set(map(r.event_key,es))
def target_meta(pid,desired,duration):
    p=r.api("/playlists/"+str(pid))
    ensure(p["title"]==TITLE and p.get("shuffled") in (False,0) and r.order(p)==desired,"Target title/shuffle/order mismatch")
    ensure(abs(float(p["duration"])-duration)<=2,"Target reported duration differs from measured sequence")
    return p

def main(m,book=False,fixture=False):
    r.DRY=True
    expiry=None if fixture else actual_manifest(m)
    ensure(not book or (not fixture and m["mode"]=="book"),"Booking needs explicit actual manifest and --book")
    before_cutoff()
    weekly=r.api("/schedule");es=r.events();source=r.api("/playlists/"+str(a.SRC));seq=r.order(source)
    ensure(seq==SOURCE_SEQUENCE and source.get("shuffled") is False,"Source not the verified Friday show")
    ensure("Vormittag" in source["title"] and "Alex" in source["title"],"Unexpected source title")
    matches=[e for e in weekly["entries"] if any(e["slot"]<=h<e["slot"]+int(e["duration"]) for h in (106,107))]
    ensure(len(matches)==1 and matches[0]["playlist_id"]==a.SRC and matches[0]["slot"]==106 and int(matches[0]["duration"])==2,"Weekly slot not exactly Friday 10–12")
    current_id,current_title=current()
    ensure(current_id!=a.SRC and current_title!=source["title"],"Original show is currently on-air")
    oldtargets=targets()
    ensure(len(oldtargets)<=1,"Duplicate dated playlist title")
    pid=next(iter(oldtargets),None)
    ensure(pid is None or (pid!=a.SRC and pid!=weekly.get("base_playlist_id") and all(e["playlist_id"]!=pid for e in weekly["entries"])),"Dated target belongs to weekly schedule")
    ensure(pid is None or (current_id!=pid and current_title!=TITLE),"Dated target is currently on-air")
    over=overlaps(es)
    ensure(len(over)<=1 and all(binding(e,pid) for e in over),"Conflicting dated event; no writes")
    ensure(pid is None or all(e in over for e in es if e["playlist_id"]==pid),"Dated playlist is bound elsewhere")
    meta=r.tracks(sorted(set(seq)|{a.NEWS}))
    ensure(meta[a.NEWS]["type"]=="news" and meta[a.SPOT]["type"]=="jingle" and meta[a.SPOT]["own"] is True and meta[a.SPOT]["private"] is True,"Original top news/spot classification changed")
    songs=[meta[t] for t in seq if a.is_song(meta[t])]
    mods=[meta[t] for t in seq if meta[t]["type"]=="moderation"]
    ensure(len(songs)==30 and len({a.key(s) for s in songs})==30 and len(mods)==14 and all(s["artist"]=="POWER RADIO" and s["own"] is True and s["private"] is True and s["title"].startswith("Alex Vormittag 2027-01-01") for s in mods),"Original items differ")
    if fixture:
        nid=a.REGION;d=110.
    else:
        nid=m["track_id"];t=r.track(nid);r.own_news(t,a.DAY);d=r.seconds(t);meta[nid]=t
    p=a.plan(seq,meta,d,nid)
    ensure(p is not None,"No safe complete-song plan")
    h1,h2=p["hours"]
    desired=h1["sequence"]+h2["sequence"]
    total=h1["duration"]+h2["duration"]
    shift=h1["duration"]-3600
    ensure(0<=shift<=50 and 7200<=total<=7300,"Midpoint or total duration not safe")
    ensure(abs(h2["regional_offset"]+shift-1800)<=100 and abs(h2["spot_offset"]+shift-1200)<=180,"Second-hour local time/spot would miss global tolerance")
    ends=[START+dt.timedelta(seconds=h1["regional_offset"]+d+120),
          START+dt.timedelta(seconds=h1["duration"]+h2["regional_offset"]+d+120)]
    ensure(fixture or all(e<=expiry for e in ends),"A bulletin could expire before air end including 2m reserve")
    ensure(desired.count(a.NEWS)==desired.count(a.SPOT)==desired.count(nid)==2,"Wrong count of news/spot")
    ensure(desired[0]==desired[len(h1["sequence"]) ]==a.NEWS,"Second full-hour news not at midpoint")
    old=[]
    if pid is not None:
        target=r.api("/playlists/"+str(pid));old=r.order(target)
        ensure(target.get("title")==TITLE and target.get("shuffled") in (False,0),"Unexpected preexisting target")
        ensure(old==desired or (not old and not over),"Preexisting target differs; not touching")
        if old:target_meta(pid,desired,total)
    print("ONE_OFF_PLAN",json.dumps({"source_id":a.SRC,"track_id":nid,"duration":total,"midpoint":h1["duration"],"regional_end_reserves":[x.isoformat() for x in ends],"expiry":expiry.isoformat() if expiry else None,"playlist_id":pid,"event_id":over[0]["id"] if over else None,"plan":p,"combined":desired},ensure_ascii=False),flush=True)
    def baseline():
        before_cutoff()
        ensure(r.api("/schedule")==weekly and keys(r.events())==keys(es) and r.api("/playlists/"+str(a.SRC))==source,"Source/schedule changed concurrently")
        ci,ct=current()
        ensure(ci!=a.SRC and ct!=source["title"] and (pid is None or (ci!=pid and ct!=TITLE)),"Source or destination is currently on-air")
    baseline()
    if not book:
        if pid is not None:ensure(r.order(r.api("/playlists/"+str(pid)))==old,"Unexpected target change")
        print("DRY PASS no station writes",flush=True);return
    # All checks passed with explicit fresh manifest and --book. Only one event POST.
    r.DRY=False
    if pid is None:
        r.api("/playlists","POST",{"title":TITLE,"color":"#28505e","description":"Einmalige Sendung am 01.01.2027; geprüfte Lokalnachrichten 10:30 und 11:30","shuffled":False})
        hits=targets()
        ensure(len(hits)==1,"New target not unique")
        pid=hits.pop()
        ensure(pid!=a.SRC and pid!=weekly.get("base_playlist_id") and all(e["playlist_id"]!=pid for e in weekly["entries"]),"Unexpected new target ID")
        ensure(r.order(r.api("/playlists/"+str(pid)))==[],"New target not empty")
    baseline()
    if old!=desired:
        ensure(not [e for e in r.events() if e["playlist_id"]==pid],"Target already scheduled; do not overwrite")
        r.api("/playlists/"+str(pid),"PATCH",{"entries":desired})
    target_meta(pid,desired,total)
    baseline()
    actual_manifest(m)
    if not over:
        try:
            r.api("/schedule/events","POST",{"id":0,"playlist_id":pid,"start_at":START.strftime("%Y-%m-%d %H:%M"),"duration":2})
        except Exception as exc:
            # Unknown POST outcome must be read back, never blindly retried.
            print("EVENT POST outcome uncertain; readback only",type(exc).__name__,flush=True)
    fresh=r.events();event=[e for e in fresh if binding(e,pid)]
    if len(event)!=1:
        print("NOT CONFIRMED: target",pid,"event matches",len(event),"overlaps",json.dumps(overlaps(fresh),ensure_ascii=False),flush=True)
        raise RuntimeError("Single event not confirmed; no second POST")
    ensure(keys(fresh)==keys(es)|{r.event_key(event[0])},"Unexpected concurrent dated event change")
    ensure(r.api("/schedule")==weekly and r.api("/playlists/"+str(a.SRC))==source,"Final source/weekly schedule integrity failure")
    target_meta(pid,desired,total)
    for h in (10,11):
        slot=a.local_slot(h)
        matches=[e for e in fresh if r.event_when(e["start_at"])<=slot<r.event_when(e["start_at"])+dt.timedelta(hours=int(e["duration"]))]
        ensure(len(matches)==1 and matches[0]["id"]==event[0]["id"] and matches[0]["playlist_id"]==pid,"Hourly binding not exclusive")
    print("CONFIRMED BOTH HOURLY BINDINGS via SINGLE 2H EVENT",event[0]["id"],"PLAYLIST",pid,"TRACK",nid,"PART DURATIONS",h1["duration"],h2["duration"],flush=True)

if __name__=="__main__":
    if "--fixture" in sys.argv:
        ensure("--book" not in sys.argv,"Fixture cannot book")
        main({},False,True)
    else:
        m=json.loads(os.environ["VORMITTAG_NEWS_MANIFEST"])
        main(m,"--book" in sys.argv)
