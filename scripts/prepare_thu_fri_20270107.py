"""Own Thu/Fri FORMAT bases: exact authenticated dry-run, private cue classification
and detached playlist preparation only. NO schedule mutation in this script."""
import datetime as dt, json, os, sys, re, hashlib, urllib.request
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import scripts.lokalnachrichten_slot as r
from scripts.gradual_chart_rotation import POLICY,key,BAD,is_christmas_track
r.DRY=True
PATH="radio/thu-fri-primary-20270107.json"
M=json.load(open(PATH))
P=M["plans"]
KEYS=["Thu21","Thu22","Fri12","Fri13","Fri14","Fri15","Fri16","Fri17","Fri20","Fri21","Fri22"]
NEWS=1;SPOT=20838651
BAD_IDS=set(POLICY["blockedIds"])|{17376917,10476130,19429974,2235144,19986501,4565146}
def ck(c,m):r.ensure(c,m)
def dg(x):return hashlib.sha256(json.dumps(x,separators=(",",":")).encode()).hexdigest()
def get_active():
    req=urllib.request.Request("https://api.laut.fm/station/powerradio",headers={"Accept":"application/json","User-Agent":"POWER RADIO future detached plan"})
    with urllib.request.urlopen(req,timeout=15) as result:x=json.load(result)
    ids={x.get("current_playlist",{}).get("id"),x.get("next_playlist",{}).get("id")}
    ck(all(type(t) is int for t in ids),"Cannot verify current/next via public station")
    return ids
def target_slot(k):return (72 if k.startswith("Thu") else 96)+int(k[3:])
def scope_weekly():
    return {93:555462,94:555462,108:555541,109:555541,**{110+i:562951+i for i in range(9)}}
def guard(full=True):
    w=r.api("/schedule");es=r.events();now=dt.datetime.now(r.BERLIN)
    ck(now.date()>=dt.date(2027,1,1) and now<dt.datetime(2027,1,7,20,50,tzinfo=r.BERLIN),"Too late or wrong date for first air")
    slots={}
    for e in w["entries"]:
        for s in range(e["slot"],e["slot"]+int(e["duration"])):
            ck(s not in slots,"Overlapping weekly schedule")
            slots[s]=e["playlist_id"]
    ck(all(slots.get(k)==v for k,v in scope_weekly().items()),"Old exact Thu/Fri slot assignment changed; do not overwrite")
    if full:
        for e in M["source_weekly"]:
            p=r.api("/playlists/"+str(e["id"]))
            ck(p.get("title")==e["title"] and r.order(p)==e["order"] and p.get("shuffled")==e["shuffled"],"Original source content/title changed "+str(e["id"]))
    wins=[(dt.datetime(2027,1,7,21,tzinfo=r.BERLIN),dt.datetime(2027,1,7,23,tzinfo=r.BERLIN)),
          (dt.datetime(2027,1,8,12,tzinfo=r.BERLIN),dt.datetime(2027,1,8,18,tzinfo=r.BERLIN)),
          (dt.datetime(2027,1,8,20,tzinfo=r.BERLIN),dt.datetime(2027,1,8,23,tzinfo=r.BERLIN))]
    ck(not any(r.event_when(e["start_at"])<b and a<r.event_when(e["start_at"])+dt.timedelta(hours=int(e["duration"])) for e in es for a,b in wins),"Dated target overlap")
    cat=r.api("/playlists");active=get_active()
    targets={k:sorted({x["id"] for x in r.records(cat) if x.get("title")==P[k]["title"] and type(x.get("id")) is int}) for k in KEYS}
    used=set(slots.values())|{e["playlist_id"] for e in es}|{w.get("base_playlist_id")}|active
    ck(all(len(ids)<=1 and not(set(ids)&used) for ids in targets.values()),"Duplicate/attached/active target detected")
    if full: print("SCOPE_GUARD",json.dumps({"time":now.isoformat(),"current_next":sorted(active),"targets":targets,"slots":scope_weekly(),"no_overlap":True}),flush=True)
    return w,es,targets
def cue_verify(k,x,classified=False):
    p=P[k];c=p["cue"];a=r.when(M["upload_start"]);b=r.when(M["upload_end"])
    ck(x.get("id")==c["id"] and x.get("title")==c["title"] and x.get("artist")=="POWER RADIO" and x.get("album")==c["album"] and x.get("own") is True and x.get("private") is True and a<=r.when(x["created_at"])<=b and abs(float(x["duration"])-float(c["duration"]))<.01 and abs(float(x["duration"])-float(c["local_mp3_duration"]))<=1.5,"Exact uploaded cue mismatch "+k)
    ck(x["type"]=="moderation" if classified else x["type"] in ("jingle","moderation"),"Unexpected cue classification "+k)
    return x
def actual_plan(classified=False):
    ck(set(P)==set(KEYS),"Off-scope format key")
    seqs=[P[k]["sequence"] for k in KEYS];allid=sorted({x for seq in seqs for x in seq});meta=r.tracks(allid)
    ck(meta[NEWS]["type"]=="news" and meta[NEWS].get("title")=="Nachrichten & Wetter" and 30<=r.seconds(meta[NEWS])<=300,"News identity invalid")
    ck(meta[SPOT]["type"]=="jingle" and meta[SPOT]["own"] is True and meta[SPOT]["private"] is True and r.seconds(meta[SPOT])==24,"App spot identity invalid")
    distinct_byday={"Thu":set(),"Fri":set()};out={}
    for k in KEYS:
        p=P[k];seq=p["sequence"];h=int(k[3:]);c=p["cue"];cmeta=cue_verify(k,meta[c["id"]],classified)
        name="Europa Hits" if k.startswith("Thu") else "Der Tag" if h<=17 else "Friday Night"
        expected=f"POWER RADIO – {name} – "+("Donnerstag" if k.startswith("Thu") else "Freitag")+f" – {h} Uhr"
        ck(p["title"]==expected and seq[0]==NEWS and seq[1]==c["id"] and len(seq)==len(set(seq)) and seq.count(SPOT)==1,"Exact title/one-hour order mismatch")
        songs=p["songs"];ids=[x["id"] for x in songs]
        ck(14<=len(songs)<=17 and [x for x in seq if x not in (NEWS,SPOT,c["id"])]==ids,"Exact song ordering mismatch")
        ck(len({key(x)[0] for x in songs})==len(songs),"Repeated artist within hour")
        day=k[:3];ck(not(set(ids)&distinct_byday[day]),"Repeated song ID on same day");distinct_byday[day].update(ids)
        for t in songs:
            x=meta[t["id"]];label=" ".join(str(x.get(y) or "") for y in ("artist","title","album","genre"))
            ck(t["id"] not in BAD_IDS and x["type"]=="song" and x.get("own") is False and x.get("private") is False and x.get("artist")==t["artist"] and x.get("title")==t["title"] and abs(float(x["duration"])-float(t["duration"]))<.01,"Exact song metadata drift "+str(t["id"]))
            ck(not re.search(r"live|karaoke|tribute|cover|remix|extended|acoustic|remaster|instrumental|bootleg|medley|mix version|rework|orchestra|ibiza version|topic edit|rap edit"," ".join(str(x.get(y) or "") for y in ("title","album","genre")),re.I) and not BAD.search(label) and not is_christmas_track(x) and "*" not in x["title"],"Blocked or alternative song version "+str(t["id"]))
        total=sum(r.seconds(meta[t]) for t in seq)
        ck(3498<=total<=3510 and 90<=3600-total<=102,"Actual base duration or news reserve outside safe bounds "+k+" "+str(total))
        spotidx=seq.index(SPOT);soff=sum(r.seconds(meta[t]) for t in seq[:spotidx])
        ck(meta[seq[spotidx-1]]["type"]=="song" and meta[seq[spotidx+1]]["type"]=="song" and abs(soff-1200)<=180,"App spot full-song boundary mismatch")
        des,at,_,idx=r.insert(seq,meta,-999999,109)
        ck(abs(at-1800)<=100 and meta[seq[idx-1]]["type"]=="song" and meta[seq[idx]]["type"]=="song","Regional full-song boundary invalid")
        out[k]=dict(sequence=seq,total=total,spot=soff,regional=at,region_prev=seq[idx-1],region_next=seq[idx],cue_id=c["id"],cue_duration=cmeta["duration"],title=p["title"],hash=dg(seq))
        print("EXACT_HOUR",json.dumps(dict(cue=k,**out[k]),ensure_ascii=False),flush=True)
    return out,meta
def patch_once(path,body,verify):
    r.DRY=False
    try:
        try:r.api(path,"PATCH",body)
        except Exception:print("PATCH outcome uncertain; readback only "+path,flush=True)
    finally:r.DRY=True
    ck(verify(),"Patch exact readback failed; do not retry "+path)
def main():
    mode=sys.argv[1];ck(mode in ("dry-run","classify-create","verify-detached"),"No schedule binding mode")
    weekly,events,targets=guard();actual,meta=actual_plan(mode=="verify-detached")
    def safe():
        w,es,ts=guard(False)
        ck(w==weekly and set(map(r.event_key,es))==set(map(r.event_key,events)),"Schedule or dated events changed during operation")
        return ts
    def verify(k,pid):
        ts=safe();ck(ts[k]==[pid],"Target no longer uniquely detached")
        p=r.api("/playlists/"+str(pid))
        return p.get("title")==P[k]["title"] and not p.get("shuffled") and r.order(p)==actual[k]["sequence"] and abs(float(p["duration"])-actual[k]["total"])<=2
    for k in KEYS:
        ids=targets[k]
        if ids:
            p=r.api("/playlists/"+str(ids[0]));ck(r.order(p) in ([],actual[k]["sequence"]) and not p.get("shuffled"),"Unexpected target content "+k)
        if mode=="verify-detached":ck(len(ids)==1 and verify(k,ids[0]),"Missing detached exact target "+k)
    if mode=="dry-run":
        guard(True);safe();print("THUFRI_DRY_PASS no station writes",flush=True);return
    if mode=="verify-detached":
        print("THUFRI_VERIFY_DETACHED_PASS",json.dumps({k:targets[k][0] for k in KEYS}),flush=True);return
    ck("--apply" in sys.argv,"Explicit detached create flag required")
    for k in KEYS:
        safe();c=cue_verify(k,r.track(P[k]["cue"]["id"]))
        if c["type"]=="jingle":
            tid=c["id"];body={"id":tid,"artist":"POWER RADIO","title":c["title"],"album":c["album"],"type":"moderation","private":True}
            patch_once("/tracks/"+str(tid),body,lambda:cue_verify(k,r.track(tid),True)["type"]=="moderation")
        cue_verify(k,r.track(c["id"]),True)
    created={}
    for k in KEYS:
        ts=safe();ids=ts[k]
        if not ids:
            r.DRY=False
            try:
                try:r.api("/playlists","POST",{"title":P[k]["title"],"description":"Eigenes POWER RADIO Format, bekannte Hits, eigene Moderation, App-Hinweis und regionale Nachrichtenreserve; nächste Ausgabe vor Sendetag aktualisieren.","shuffled":False,"color":"#3f7f80"})
                except Exception:print("POST outcome uncertain; readback only "+k,flush=True)
            finally:r.DRY=True
            ts=safe();ids=ts[k];ck(len(ids)==1,"No unique target creation "+k)
        pid=ids[0];p=r.api("/playlists/"+str(pid));seq=r.order(p)
        ck(not p.get("shuffled") and seq in ([],actual[k]["sequence"]),"Unexpected target content")
        if not seq:patch_once("/playlists/"+str(pid),{"entries":actual[k]["sequence"]},lambda:verify(k,pid))
        ck(verify(k,pid),"Detached playlist exact-order readback failed")
        created[k]=pid;print("THUFRI_DETACHED_HOUR",json.dumps(dict(cue=k,playlist_id=pid,**actual[k]),ensure_ascii=False),flush=True)
    ck(len(set(created.values()))==11 and all(verify(k,pid) for k,pid in created.items()),"Final detached verification failed")
    guard(True);safe();print("THUFRI_DETACHED_CREATED_NO_SCHEDULE_WRITE",json.dumps(created),flush=True)
if __name__=="__main__":main()
