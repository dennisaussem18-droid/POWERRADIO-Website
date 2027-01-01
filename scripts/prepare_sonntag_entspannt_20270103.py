"""Sunday 03 Jan 14–21 own audio readback and exact DETACHED preparation only.
This script contains no schedule mutation. Binding needs a separate authorized operation.
"""
import datetime as dt, json, os, sys, re, hashlib, urllib.parse, urllib.request
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import scripts.audit_sonntag_entspannt_20270103 as a
import scripts.lokalnachrichten_slot as r
from scripts.gradual_chart_rotation import key,BAD,PARTY,is_christmas_track
r.DRY=True
SRC=555406;SLOT=158;DATE=dt.date(2027,1,3)
NEWS=1;SPOT=20838651
ALBUM="POWER RADIO Sonntag entspannt – 03.01.2027"
TITLES={h:f"Sonntag entspannt {h} Uhr" for h in range(14,21)}
PLAYLISTS={h:f"POWER RADIO – Sonntag entspannt – {h} Uhr" for h in range(14,21)}
BAD_IDS=set(a.BLOCK)|{19429974,2235144,19986501,4565146}
def ensure(c,m):r.ensure(c,m)
def dg(x):return hashlib.sha256(json.dumps(x,separators=(",",":")).encode()).hexdigest()
def active_ids():
    req=urllib.request.Request("https://api.laut.fm/station/powerradio",headers={"Accept":"application/json","User-Agent":"POWER RADIO Sunday detached plan"})
    with urllib.request.urlopen(req,timeout=15) as result:x=json.load(result)
    ids={x.get("current_playlist",{}).get("id"),x.get("next_playlist",{}).get("id")}
    ensure(all(type(t) is int for t in ids),"Cannot verify current/next playlist")
    return ids
def weekly_uses(w):
    return sorted((e["slot"],int(e["duration"]),e["playlist_id"]) for e in w["entries"] if e["playlist_id"]==SRC)
def guard():
    w,es,src,targets=a.guard()
    ensure(weekly_uses(w)==[(70,8,SRC),(158,7,SRC)],"Sunday and Wednesday shared-source binding unexpectedly changed")
    ensure(src["title"]=="Live Mitschnitte" and len(r.order(src))>=1,"Original shared source missing")
    ids={p for v in targets.values() for p in v}
    ensure(not(ids&active_ids()),"Target active/next")
    start=dt.datetime.combine(DATE,dt.time(14),r.BERLIN).astimezone(r.UTC)
    ensure(dt.datetime.now(r.UTC)<start-dt.timedelta(minutes=5),"Target date too near or past")
    return w,es,src,targets
def validate_rows(m,known):
    ensure(m.get("schema")==1 and m.get("local_date")==str(DATE),"Wrong date/schema")
    start=r.when(m["upload_start"]);end=r.when(m["upload_end"])
    ensure(start<=end and end-start<dt.timedelta(hours=3),"Upload provenance window must be explicit, bounded")
    rows=m["cues"];ensure(isinstance(rows,list) and [x["hour"] for x in rows]==list(range(14,21)),"Require ordered seven exact cues")
    for x in rows:
        ensure(x["title"]==TITLES[x["hour"]] and isinstance(x["local_mp3_duration"],(float,int)) and 7<=x["local_mp3_duration"]<=35,"Cue title/duration mismatch")
        if known:ensure(type(x["id"]) is int and x["id"]>0 and isinstance(x["duration"],(float,int)) and 7<=x["duration"]<=35,"Exact uploaded ID/duration required")
    if known:ensure(len({x["id"] for x in rows})==7,"Duplicate cue ID")
    return rows,start,end
def verify_track(x,h,mp3dur,start,end,classified=False,exact=None):
    ensure(type(x.get("id")) is int and x.get("artist")=="POWER RADIO" and x.get("title")==TITLES[h] and x.get("own") is True and x.get("private") is True,"Cue metadata mismatch")
    ensure(start<=r.when(x["created_at"])<=end,"Cue upload outside explicit provenance window")
    ensure(abs(float(x["duration"])-float(mp3dur))<=1.5,"Duration differs from verified MP3")
    if exact is not None:ensure(abs(float(x["duration"])-float(exact))<=.01,"Authenticated cue duration changed")
    if classified:ensure(x.get("type")=="moderation" and x.get("album")==ALBUM,"Classified cue type or album mismatch")
    else:ensure((x.get("type")=="moderation" and x.get("album")==ALBUM) or (x.get("type")=="jingle" and (not x.get("album") or x.get("album")==ALBUM)),"Unexpected cue classification/album")
    return x
def readback(m):
    rows,start,end=validate_rows(m,False);w,es,src,targets=guard();out=[]
    for row in rows:
        h=row["hour"];matches={}
        for typ in ("jingle","moderation"):
            query=urllib.parse.urlencode({"artist":"POWER RADIO","title":TITLES[h],"type":typ})
            for x in r.records(r.api("/tracks?"+query)):
                if x.get("title")==TITLES[h] and x.get("artist")=="POWER RADIO" and x.get("own") is True and x.get("private") is True and type(x.get("id")) is int:
                    # Only the actual upload window can identify this generation.
                    if x.get("created_at") and start<=r.when(x["created_at"])<=end:matches[x["id"]]=x
        if row.get("observed_id") is not None:
            ensure(type(row["observed_id"]) is int and row["observed_id"] in matches,"Observed upload ID not present in exact search")
        ensure(len(matches)==1,"Exact private cue missing/ambiguous; never reupload automatically "+str(h))
        x=verify_track(r.track(next(iter(matches))),h,row["local_mp3_duration"],start,end)
        out.append(dict(hour=h,id=x["id"],title=x["title"],duration=float(x["duration"]),local_mp3_duration=row["local_mp3_duration"],created_at=x["created_at"],type=x["type"],album=x.get("album"),own=x["own"],private=x["private"]))
    ensure(len({x["id"] for x in out})==7,"Duplicate uploaded cue")
    guard()
    print("SUNDAY_CUE_READBACK",json.dumps(out,ensure_ascii=False),flush=True)
    print("SUNDAY_CUE_READ_ONLY_PASS no station writes",flush=True)
def exact_plan(m,rows,start,end):
    plans=m["plans"];ensure([p["hour"] for p in plans]==list(range(14,21)),"Seven exact hour plans required")
    cue_ids={x["hour"]:x["id"] for x in rows};classified=m["mode"]=="verify-detached"
    cue_meta={row["id"]:verify_track(r.track(row["id"]),row["hour"],row["local_mp3_duration"],start,end,classified,row["duration"]) for row in rows}
    song_ids=[x["id"] for p in plans for x in p["songs"]]
    ensure(len(song_ids)==105 and len(set(song_ids))==105 and not (set(song_ids)&(set(cue_ids.values())|{NEWS,SPOT}|BAD_IDS)),"Song count/ID exclusions")
    meta=r.tracks(song_ids+[NEWS,SPOT]+list(cue_ids.values()))
    ensure(meta[NEWS]["id"]==NEWS and meta[NEWS]["type"]=="news" and meta[NEWS].get("title")=="Nachrichten & Wetter","Full-hour news identity/type changed")
    ensure(isinstance(m.get("news_duration"),(int,float)) and 30<=m["news_duration"]<=300 and abs(float(meta[NEWS]["duration"])-float(m["news_duration"]))<=.01,"Standard news duration changed; authenticated current value "+str(meta[NEWS]["duration"])+", recompute before any writes")
    ensure(meta[SPOT]["type"]=="jingle" and meta[SPOT]["own"] is True and meta[SPOT]["private"] is True and float(meta[SPOT]["duration"])==24,"App spot metadata changed")
    actual={}
    for p in plans:
        h=p["hour"];songs=p["songs"];ensure(len(songs)==15 and p["title"]==PLAYLISTS[h],"Hour title/count mismatch")
        ensure(len({key(x)[0] for x in songs})==15,"Artist repeat within hour")
        for y in songs:
            x=meta[y["id"]];text=" ".join(str(x.get(k) or "") for k in ("artist","title","album","genre"))
            ensure(x.get("type")=="song" and x.get("own") is not True and x.get("private") is False and x.get("artist")==y["artist"] and x.get("title")==y["title"] and abs(float(x["duration"])-float(y["duration"]))<=.01,"Catalog identity changed: "+str(y["id"]))
            ensure(not BAD.search(text) and not PARTY.search(text) and not is_christmas_track(x) and not re.search(r"man i need|wir sind gross",x["title"],re.I) and "*" not in x["title"],"Blocked or unsuitable recording")
            ensure(y["source"].startswith("https://www.offiziellecharts.de/charts/") and 1970<=y["year"]<=2026,"Chart evidence missing")
        old=sum(x["year"]<2000 for x in songs);ensure(6<=old<=8 and len({x["year"]//10 for x in songs})>=5,"Old/new or era balance")
        seq=[cue_ids[h] if t==-h else t for t in p["sequence"]]
        ensure(len(seq)==18 and seq[0]==NEWS and seq[1]==cue_ids[h] and len(set(seq))==18 and seq.count(SPOT)==1,"Exact one-news one-cue one-spot order")
        ensure([t for t in seq if t not in (NEWS,SPOT,cue_ids[h])]==[s["id"] for s in songs],"Song sequence differs from reviewed plan")
        total=sum(r.seconds(meta[t]) for t in seq)
        ensure(3491<=total<=3510 and abs(total-p["base_duration"])<=.01 and 90<=3600-total<=109,"Actual hour duration/reserve mismatch")
        des,offsets=a.pure_app_plan(seq,meta,meta[SPOT])
        ensure(des==seq and len(offsets)==1 and abs(offsets[0]-p["spot_offset"])<=.5 and abs(offsets[0]-1200)<=180,"App teaser location mismatch")
        d,at,t,idx=r.insert(seq,meta,-999999,109)
        ensure(abs(at-p["regional_offset"])<=.01 and abs(at-1800)<=100 and meta[seq[idx-1]]["type"]=="song" and meta[seq[idx]]["type"]=="song","Regional complete-song boundary mismatch")
        actual[h]=dict(sequence=seq,total=total,spot_offset=offsets[0],regional_offset=at,songs=songs)
        print("SUNDAY_EXACT_HOUR",json.dumps({"hour":h,"title":PLAYLISTS[h],"duration":total,"reserve":3600-total,"spot_offset":offsets[0],"regional_offset":at,"sequence_sha256":dg(seq),"song_ids":[x["id"] for x in songs],"cue":cue_ids[h]},ensure_ascii=False),flush=True)
    return actual
def patch_once(path,body,verified):
    r.DRY=False
    try:
        try:r.api(path,"PATCH",body)
        except Exception:print("PATCH outcome uncertain, readback only",path,flush=True)
    finally:r.DRY=True
    ensure(verified(),"Exact PATCH readback mismatch; never retry automatically "+path)
def main(m,apply):
    mode=m.get("mode");ensure(mode in ("readback","dry-run","classify-create","verify-detached"),"No binding mode in this script")
    ensure(apply==(mode=="classify-create"),"Explicit apply only for detached creation")
    if mode=="readback":readback(m);return
    rows,start,end=validate_rows(m,True)
    weekly,events,source,targets=guard()
    ensure(m["source_id"]==SRC and m["source_title"]==source["title"],"Exact original Sunday source identity")
    actual=exact_plan(m,rows,start,end)
    def safe():
        w,es,src,ts=guard()
        # Unrelated concurrent operations may change other weekly entries; shared source and exact Sunday scope may not.
        ensure(weekly_uses(w)==weekly_uses(weekly) and r.order(src)==r.order(source),"Original shared source changed")
        ensure(not a.target_events(es),"Dated target conflict")
        return ts
    def verify_detached(h,pid):
        ts=safe();ensure(ts[PLAYLISTS[h]]==[pid],"Expected exact detached title/ID not verified")
        p=r.api("/playlists/"+str(pid))
        return p["title"]==PLAYLISTS[h] and p.get("shuffled") in (False,0) and r.order(p)==actual[h]["sequence"] and abs(float(p["duration"])-actual[h]["total"])<=2
    for h in range(14,21):
        ids=targets[PLAYLISTS[h]]
        if ids:
            p=r.api("/playlists/"+str(ids[0]));seq=r.order(p)
            ensure(p["title"]==PLAYLISTS[h] and p.get("shuffled") in (False,0) and (not seq or seq==actual[h]["sequence"]),"Unexpected pre-existing detached target")
        if mode=="verify-detached":
            ensure(len(ids)==1 and verify_detached(h,ids[0]),"Detached playlist missing or altered")
    if mode=="dry-run":
        safe();print("SUNDAY_DRY_RUN_PASS no station writes",flush=True);return
    if mode=="verify-detached":
        print("SUNDAY_DETACHED_VERIFY_PASS",json.dumps({h:targets[PLAYLISTS[h]][0] for h in range(14,21)}),flush=True);return
    ensure(mode=="classify-create" and apply,"Detached creation only")
    for row in rows:
        safe();x=verify_track(r.track(row["id"]),row["hour"],row["local_mp3_duration"],start,end,False,row["duration"])
        if x["type"]=="jingle":
            tid=x["id"]
            patch_once("/tracks/"+str(tid),{"id":tid,"title":row["title"],"album":ALBUM,"artist":"POWER RADIO","type":"moderation","private":True},lambda:verify_track(r.track(tid),row["hour"],row["local_mp3_duration"],start,end,True,row["duration"])["type"]=="moderation")
        verify_track(r.track(row["id"]),row["hour"],row["local_mp3_duration"],start,end,True,row["duration"])
    created={}
    for h in range(14,21):
        ts=safe();ids=ts[PLAYLISTS[h]]
        if not ids:
            r.DRY=False
            try:
                try:r.api("/playlists","POST",{"title":PLAYLISTS[h],"description":"Eigener Sonntag entspannt: bekannte zeitlose Pop- und Klassikhits, eigene Moderation, App-Teaser, regionale Nachrichtenreserve; Musikwünsche für die kommende Woche.","shuffled":False,"color":"#3f7f80"})
                except Exception:print("Playlist POST outcome uncertain; readback only",PLAYLISTS[h],flush=True)
            finally:r.DRY=True
            ts=safe();ids=ts[PLAYLISTS[h]];ensure(len(ids)==1,"Exact target creation not uniquely confirmed")
        pid=ids[0];p=r.api("/playlists/"+str(pid));seq=r.order(p)
        ensure(p["title"]==PLAYLISTS[h] and p.get("shuffled") in (False,0) and (not seq or seq==actual[h]["sequence"]),"Target content unexpectedly changed")
        if not seq:patch_once("/playlists/"+str(pid),{"entries":actual[h]["sequence"]},lambda:verify_detached(h,pid))
        ensure(verify_detached(h,pid),"Detached exact order readback failed")
        created[h]=pid
        print("SUNDAY_DETACHED_HOUR",json.dumps({"hour":h,"playlist_id":pid,"duration":actual[h]["total"],"seq_sha256":dg(actual[h]["sequence"])}),flush=True)
    safe();ensure(len(set(created.values()))==7,"Duplicate target ID")
    ensure(all(verify_detached(h,p) for h,p in created.items()),"Final detached verification failed")
    print("SUNDAY_DETACHED_CREATED",json.dumps(created),"NO SCHEDULE WRITE",flush=True)
if __name__=="__main__":
    main(json.loads(os.environ["SUNDAY_MANIFEST"]),"--apply" in sys.argv)
