"""Guarded Monday Feierabend replacement. Dry by default; exact manifest required.
No source/other playlist edits. Separate create/verify/bind stages; never retries writes.
"""
import ast,datetime as dt,json,os,sys,urllib.request,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import scripts.audit_feierabend_monday_20270104 as a
import scripts.lokalnachrichten_slot as r
from scripts.gradual_chart_rotation import HITS,key
r.DRY=True
SRC=a.SRC; SLOT=a.SLOT;DATE=a.DATE;TARGET=a.TARGET
SOURCE_TITLE="Dein Afterwork (Live)"
NEWS=a.NEWS;SPOT=a.SPOT;ALBUM="POWER RADIO – Feierabend"
CUE_TITLES=["Feierabend – Begrüßung","Feierabend – Schlüssel gesucht","Feierabend – Musikmomente","Feierabend – Ausklang"]
MANIFEST_FIELDS={"schema","mode","local_date","source_id","source_title","target_title","cue_rows","song_ids","sequence","base_duration","spot_offset","regional_offset","playlist_id"}
def ensure(c,m):r.ensure(c,m)
def canonical(s):return [(e["slot"],int(e["duration"]),e["playlist_id"]) for e in s["entries"]]
def eventset(es):return set(map(r.event_key,es))
def now_guard():
    n=dt.datetime.now(r.BERLIN);start=dt.datetime.combine(DATE,dt.time(19),r.BERLIN)
    ensure(dt.date(2027,1,1)<=n.date()<=DATE and n<start-dt.timedelta(minutes=10),"Outside authorized booking window")
    return n,start.astimezone(r.UTC)
def active_ids():
    req=urllib.request.Request("https://api.laut.fm/station/powerradio",headers={"Accept":"application/json","User-Agent":"POWER-RADIO hour planning"})
    with urllib.request.urlopen(req,timeout=15) as result:j=json.load(result)
    ids={j.get("current_playlist",{}).get("id"),j.get("next_playlist",{}).get("id")}
    ensure(all(type(i) is int for i in ids),"Current/next playlist not verified")
    return ids
def exact_target_ids():
    return {p["id"] for p in r.records(r.api("/playlists")) if p.get("title")==TARGET and type(p.get("id")) is int}
def patch_once(path,body,verified):
    r.DRY=False
    try:
        try:r.api(path,"PATCH",body)
        except Exception as e:
            r.DRY=True
            ensure(verified(),"Ambiguous PATCH, manual inspection required; never retry")
        r.DRY=True
        ensure(verified(),"PATCH readback mismatch; no second write")
    finally:r.DRY=True
def check_cue(row,classified):
    ensure(set(row)=={"index","id","title","duration","created_start","created_end"},"Invalid cue row")
    i=row["index"];tid=row["id"]
    ensure(type(i) is int and 1<=i<=4 and type(tid) is int and tid>0 and row["title"]==CUE_TITLES[i-1],"Cue ID/title/index mismatch")
    ensure(isinstance(row["duration"],(int,float)) and 5<=float(row["duration"])<=30,"Unexpected cue duration")
    t=r.track(tid)
    ensure(t["id"]==tid and t.get("artist")=="POWER RADIO" and t.get("own") is True and t.get("private") is True and t.get("title")==row["title"] and abs(float(t["duration"])-float(row["duration"]))<=.01,"Cue metadata mismatch")
    ensure(r.when(row["created_start"])<=r.when(t["created_at"])<=r.when(row["created_end"]),"Cue upload provenance time mismatch")
    ensure((t["type"]=="moderation" and t.get("album")==ALBUM) or (not classified and t["type"]=="jingle" and not t.get("album")),"Cue classification mismatch")
    return t
def app_plan(seq,meta):
    # Execute only pure function definition from existing checked station app-teaser code, no top-level code.
    path=Path(__file__).with_name("app_teaser_hourly.py")
    tree=ast.parse(path.read_text(encoding="utf-8"))
    fn=next(x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name=="plan")
    ns={"r":r,"TID":SPOT}
    exec(compile(ast.Module(body=[fn],type_ignores=[]),"verified_app_teaser_plan","exec"),ns)
    return ns["plan"](seq,meta,float(meta[SPOT]["duration"]),1)
def main(m,apply=False):
    r.DRY=True
    ensure(set(m)==MANIFEST_FIELDS and m["schema"]==1 and m["mode"] in ("dry-run","classify-create","verify-detached","bind"),"Invalid exact manifest")
    ensure(m["source_id"]==SRC and m["source_title"]==SOURCE_TITLE and m["target_title"]==TARGET and m["local_date"]==str(DATE),"Wrong authorized source, target or date")
    ensure(not apply or m["mode"] in ("classify-create","bind"),"Writes require explicit apply mode")
    ensure(apply or m["mode"] in ("dry-run","verify-detached"),"Write mode requires explicit --apply")
    now,start=now_guard()
    weekly=r.api("/schedule");events=r.events();before=canonical(weekly)
    if m['mode']=='bind':ensure({33363,33364}<={e['id'] for e in events},'Confirmed Friday regional events missing from fresh snapshot')
    actual=[e for e in before if e[0]<=SLOT<e[0]+e[1]]
    ensure(actual==[(SLOT,1,SRC)] and weekly["base_playlist_id"]!=SRC,"Authorized external Monday source no longer bound exactly; stop")
    source=r.api("/playlists/"+str(SRC))
    ensure(source["title"]==SOURCE_TITLE and r.order(source)==[] and float(source["duration"])==0,"External source no longer exact empty relay")
    monday_events=[e for e in events if r.event_when(e["start_at"])<start+dt.timedelta(hours=1) and start<r.event_when(e["start_at"])+dt.timedelta(hours=int(e["duration"]))]
    ensure(not monday_events,"Conflicting dated Monday event")
    targets=exact_target_ids();ensure(len(targets)<=1,"Duplicate exact-title target")
    pid=next(iter(targets),None)
    if m["playlist_id"] is not None:ensure(type(m["playlist_id"]) is int and pid==m["playlist_id"],"Expected detached playlist ID mismatch")
    def safe_window(ids):
        n,_=now_guard()
        ensure(r.api("/schedule")==weekly and eventset(r.events())==eventset(events),"Concurrent schedule change; no write")
        ensure(r.api("/playlists/"+str(SRC))==source,"Source changed; no write")
        ensure(not active_ids()&ids,"Current or next playlist protected")
        for s,d,p in before:
            slot=n.weekday()*24+n.hour
            if p in ids:ensure(not(s<=slot<s+d or (n.minute>=50 and s==(slot+1)%168)),"Imminent/active weekly slot protected")
        for e in events:
            x=r.event_when(e["start_at"]);end=x+dt.timedelta(hours=int(e["duration"]));u=n.astimezone(r.UTC)
            if e["playlist_id"] in ids:ensure(not(x<=u<end or u<=x<=u+dt.timedelta(minutes=10)),"Active/next dated event protected")
    def detached(id):
        ensure(type(id) is int and id!=SRC and id!=weekly["base_playlist_id"] and all(e[2]!=id for e in before) and all(e["playlist_id"]!=id for e in events),"Target not detached")
    safe_window({SRC}|targets)
    if pid is not None:detached(pid)
    cues=m["cue_rows"];ensure(isinstance(cues,list) and [x["index"] for x in cues]==[1,2,3,4],"Require exact four cue rows")
    cue_ids=[x["id"] for x in cues]
    song_ids=m["song_ids"];seq=m["sequence"]
    ensure(isinstance(song_ids,list) and 14<=len(song_ids)<=18 and len(set(song_ids))==len(song_ids) and all(type(x) is int for x in song_ids),"Bad song list")
    ensure(len(set(cue_ids))==4 and not set(cue_ids)&(set(song_ids)|{NEWS,SPOT}),"Unexpected duplicate cue")
    ensure(isinstance(seq,list) and len(seq)==len(set(seq)) and seq[0]==NEWS and seq[-1] in song_ids and seq.count(SPOT)==1,"Bad exact order")
    ensure([x for x in seq if x in cue_ids]==cue_ids and [x for x in seq if x in song_ids]==song_ids and set(seq)==set(song_ids)|set(cue_ids)|{NEWS,SPOT},"Exact order mismatch")
    meta=r.tracks(seq)
    ensure(meta[NEWS]["type"]=="news" and meta[SPOT]["type"]=="jingle" and meta[SPOT]["own"] is True and meta[SPOT]["private"] is True and float(meta[SPOT]["duration"])==24,"News/app classification mismatch")
    ensure(all(a.clean(meta[x]) and x!=19429974 and key(meta[x])!=("oliviadean","manineed") for x in song_ids),"Forbidden/unknown/unverified or disputed catalog song")
    ensure(len({key(meta[x]) for x in song_ids})==len(song_ids) and len({key(meta[x])[0] for x in song_ids})==len(song_ids),"Duplicate canonical song/artist")
    years=[HITS[key(meta[x])]["year"] for x in song_ids]
    old=sum(y<2000 for y in years);new=len(years)-old
    ensure(abs(old-new)<=3 and len(set(y//10 for y in years))>=5 and sum(y>=2020 for y in years)>=2 and sum(2010<=y<2020 for y in years)>=2,"Era balance insufficient")
    ensure(not any(all((y<2000)==(years[i]<2000) for y in years[i:i+5]) for i in range(len(years)-4)),"Excessive same-era run")
    classified=m["mode"] in ("verify-detached","bind")
    for row in cues:check_cue(row,classified)
    # Metadata durations only; no music audio is accessed.
    total=sum(float(meta[x]["duration"]) for x in seq)
    spot_offset=sum(float(meta[x]["duration"]) for x in seq[:seq.index(SPOT)])
    ensure(3500<=total<=3510 and abs(total-float(m["base_duration"]))<=.01,"Not 90–100s regional reserve")
    ensure(abs(spot_offset-float(m["spot_offset"]))<=.01 and abs(spot_offset-1200)<=220,"App teaser offset mismatch")
    app_desired,app_offsets=app_plan(seq,meta)
    ensure(app_desired==seq and app_offsets==[round(spot_offset)],"Existing app-teaser automation would move the teaser")
    for local_seconds in (109,114):
        desired,offset,duration,index=r.insert(seq,meta,-20270104,local_seconds)
        ensure(abs(offset-float(m["regional_offset"]))<=.01 and abs(offset-1800)<=100 and 3600<=duration<=3624,"Regional insert mismatch")
        ensure(seq[index-1] in song_ids and seq[index] in song_ids,"Regional boundary not between two complete songs")
    def target_verified(id):
        detached(id)
        p=r.api("/playlists/"+str(id))
        return p["title"]==TARGET and p["shuffled"] is False and r.order(p)==seq and abs(float(p["duration"])-total)<=2
    if pid is not None:
        p=r.api("/playlists/"+str(pid))
        ensure(p["title"]==TARGET and p["shuffled"] is False,"Unexpected detached target title/shuffle")
        ensure(r.order(p)==[] or target_verified(pid),"Existing exact-title target differs; not overriding")
        if m["mode"] in ("verify-detached","bind"):ensure(target_verified(pid),"Target not fully prepared")
    print("FEIERABEND_EXACT_PLAN",json.dumps({"mode":m["mode"],"source_id":SRC,"target_id":pid,"week_slot":SLOT,"first_date":str(DATE),"duration":total,"reserve":3600-total,"spot_offset":spot_offset,"regional_offset":m["regional_offset"],"old_count":old,"new_count":new,"cue_ids":cue_ids,"song_ids":song_ids,"sequence":seq},ensure_ascii=False),flush=True)
    safe_window({SRC}|targets)
    if m["mode"]=="dry-run":
        print("FEIERABEND_DRY_PASS no writes",flush=True);return
    if m["mode"]=="classify-create":
        for row in cues:
            safe_window({SRC}|targets); t=check_cue(row,False)
            if t["type"]=="jingle":
                tid=t["id"]
                patch_once("/tracks/"+str(tid),{"id":tid,"title":row["title"],"album":ALBUM,"artist":"POWER RADIO","type":"moderation","private":True},lambda:check_cue(row,True)["type"]=="moderation")
            check_cue(row,True)
        safe_window({SRC}|targets)
        if pid is None:
            r.DRY=False
            try:
                try:r.api("/playlists","POST",{"title":TARGET,"description":"Eigener Feierabend: bekannte Alt-und-Neu-Musikhits, eigene Moderation, App-Teaser und 90–100 Sekunden Lokalnachrichtenreserve.","shuffled":False,"color":"#f4a261"})
                except Exception:print("POST outcome uncertain; readback only",flush=True)
            finally:r.DRY=True
            hits=exact_target_ids();ensure(len(hits)==1,"Target creation not unique/confirmed")
            pid=hits.pop();targets={pid}
            detached(pid)
        safe_window({SRC,pid})
        p=r.api("/playlists/"+str(pid))
        if not r.order(p):patch_once("/playlists/"+str(pid),{"entries":seq},lambda:target_verified(pid))
        ensure(target_verified(pid),"Target exact order/duration mismatch")
        safe_window({SRC,pid})
        print("FEIERABEND_DETACHED_CREATED",pid,"DURATION",total,"NO SCHEDULE WRITE",flush=True);return
    ensure(pid is not None and m["playlist_id"]==pid and target_verified(pid),"Explicit detached target ID and readback required")
    if m["mode"]=="verify-detached":
        safe_window({SRC,pid});print("FEIERABEND_DETACHED_VERIFY_PASS",pid,"no station writes",flush=True);return
    ensure(m["mode"]=="bind" and apply,"Binding not authorized")
    after=[(s,d,pid) if (s,d,p)==(SLOT,1,SRC) else (s,d,p) for s,d,p in before]
    ensure(sum(x!=y for x,y in zip(before,after))==1 and len(after)==len(before),"Unexpected weekly schedule diff")
    payload={"base_playlist_id":weekly["base_playlist_id"],"entries":[{"slot":s,"duration":d,"playlist_id":p} for s,d,p in after]}
    def binding_ok():
        q=r.api("/schedule");return canonical(q)==after and q["base_playlist_id"]==weekly["base_playlist_id"]
    safe_window({SRC,pid});ensure(target_verified(pid),"Detached target changed before binding")
    patch_once("/schedule",payload,binding_ok)
    ensure(eventset(r.events())==eventset(events),"Dated events changed during write")
    ensure(r.api("/playlists/"+str(SRC))==source,"External source changed")
    target=r.api("/playlists/"+str(pid));ensure(target["title"]==TARGET and target["shuffled"] is False and r.order(target)==seq and abs(float(target["duration"])-total)<=2,"Final target readback mismatch")
    ensure(not active_ids()&{SRC,pid},"Unexpected current/next target after binding")
    print("FEIERABEND_BIND_CONFIRMED",json.dumps({"slot":SLOT,"duration_hours":1,"source":SRC,"playlist":pid,"first_date":str(DATE),"base_duration":total,"spot_offset":spot_offset,"regional_offset":m["regional_offset"],"preserved_event_ids":[33363,33364],"unmodified_other_slots":True},ensure_ascii=False),flush=True)
if __name__=="__main__":
    main(json.loads(os.environ["FEIERABEND_MANIFEST"]),"--apply" in sys.argv)
