"""Saturday 02 Jan 06–20 only, insert one verified PRIVATE own promo after
the unchanged local-news boundary, no song removal/reorder and NO schedule edits."""
import ast,datetime as dt,json,hashlib,os,sys,urllib.request
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import scripts.lokalnachrichten_slot as r
import scripts.prepare_thu_fri_20270107 as p
r.DRY=True
M=json.load(open("radio/saturday-cross-promos-plan-20270102.json"))
D=dt.date(2027,1,2);NEWS=1;APP=20838651
ROWS=M["planned_hours"];HOURS=list(range(6,20))
IDS=[565058,565059,565060,565061,565062,565063,565064,565065,565075,565076,565077,565078,565079,565080]
ALLOWED={20841408,20841410,20841411,20841414,20841415};HOLD={20841409,20841412,20841413}
def ck(c,m):r.ensure(c,m)
def dg(x):return hashlib.sha256(json.dumps(x,separators=(",",":"),sort_keys=True).encode()).hexdigest()
def eventset(x):return set(map(r.event_key,x))
def week(w):return [(e["slot"],int(e["duration"]),e["playlist_id"]) for e in w["entries"]]
def props():
    src=ast.parse(open("scripts/app_teaser_hourly.py").read());ns={"r":r,"TID":APP}
    names={"NEW_VORMITTAG_TITLES","DAILY_HOUR_TITLES"}
    nodes=[n for n in src.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id in names for t in n.targets)]
    fixed=next(n for n in src.body if isinstance(n,ast.FunctionDef) and n.name=="valid_fixed_teasers")
    exec(compile(ast.Module(body=nodes+[fixed],type_ignores=[]),"tested_app_functions","exec"),ns)
    return ns
def guard():
    now=dt.datetime.now(r.BERLIN)
    ck(dt.datetime(2027,1,1,21,tzinfo=r.BERLIN)<=now<dt.datetime(2027,1,2,5,45,tzinfo=r.BERLIN),"Too early or too close to Saturday")
    w=r.api("/schedule");es=r.events();slots={}
    for s,d,pid in week(w):
        for t in range(s,s+d):
            ck(t not in slots,"Weekly overlap")
            slots[t]=pid
    ck([slots.get(120+h) for h in HOURS]==IDS,"Saturday exact source binding changed")
    for h,pid in zip(HOURS,IDS):ck([e for e in week(w) if e[2]==pid]==[(120+h,1,pid)],"Saturday source used elsewhere or not one-hour")
    current=now.weekday()*24+now.hour; nxt=(current+1)%168;active=p.get_active()
    ck(not set(IDS)&active and current not in range(126,140) and nxt not in range(126,140),"Source active/current-next")
    a=dt.datetime(2027,1,2,6,tzinfo=r.BERLIN);b=dt.datetime(2027,1,2,20,tzinfo=r.BERLIN)
    ck(not any(r.event_when(e["start_at"])<b and a<r.event_when(e["start_at"])+dt.timedelta(hours=int(e["duration"])) for e in es),"Tomorrow already dated event, do not undermine news or specials")
    # Verify still-promoted formats and no unrelated external replacement.
    for q in M["confirmed_next_formats"]:
        ck(slots.get(q["slot"])==q["id"],"Promoted scheduled programme changed")
        v=r.api("/playlists/"+str(q["id"]))
        ck(v["title"]==q["title"] and len(v["entries"])>0,"Promoted programme no longer complete")
    return w,es,active,now
def check_rows(stage,meta=None):
    ck([x["hour"] for x in ROWS]==HOURS and [x["pid"] for x in ROWS]==IDS and all(x["guard"] for x in ROWS),"Exact 14-hour plan invalid")
    expected={t["id"]:t for t in M["metadata"]}
    allids=sorted({t for h in ROWS for t in h["new"]})
    if meta is None:meta=r.tracks(allids)
    ck(meta[NEWS]["type"]=="news" and meta[NEWS]["title"]=="Nachrichten & Wetter" and meta[APP]["type"]=="jingle" and meta[APP]["own"] is True and meta[APP]["private"] is True and r.seconds(meta[APP])==24,"News/app identity invalid")
    # ID1 dynamic; actual current duration replaces metadata from earlier audit. All other exact metadata must match.
    for tid in allids:
        a=meta[tid];b=expected[tid]
        ck(a["type"]==b["type"] and a["title"]==b["title"] and a["artist"]==b["artist"] and a["own"]==b["own"] and a["private"]==b["private"],"Track identity drift "+str(tid))
        if tid!=NEWS:ck(abs(r.seconds(a)-float(b["duration"]))<.01,"Track duration drift "+str(tid))
    for q in M["promo_catalog"]:
        if q["id"] in ALLOWED:
            a=meta[q["id"]];ck(a["title"]==q["title"] and a["artist"]=="POWER RADIO" and a["album"]==q["album"] and a["own"] is True and a["private"] is True and a["type"]=="jingle" and a["created_at"]==q["created_at"],"Promo exact classified upload changed")
    fun=props()
    out=[]
    for h in ROWS:
        pid=h["pid"];old=h["old"];new=h["new"];tid=h["promo"]["id"];q=r.api("/playlists/"+str(pid))
        ck(q["title"]==h["title"] and q["shuffled"] is False and h["title"].startswith(r.REGULAR) and not any(w in h["title"].lower() for w in r.SPECIAL),"Source identity or regional protection changed")
        ck(h["title"] in fun["DAILY_HOUR_TITLES"] or h["title"] in fun["NEW_VORMITTAG_TITLES"],"Fixed app source protection absent")
        expect=new if stage=="verify" else old
        ck(r.order(q)==expect,"Exact source order changed "+str(pid))
        ck(tid in ALLOWED and not set(old)&(ALLOWED|HOLD) and new.count(tid)==1 and [x for x in new if x!=tid]==old and len(new)==len(set(new)),"Promo duplicate or song/voice order altered")
        ck(not (h["hour"]>=14 and tid==20841415),"Same programme promo forbidden")
        ck(old[0]==new[0]==NEWS and old.count(NEWS)==new.count(NEWS)==1 and old.count(APP)==new.count(APP)==1,"Fixed news/app not exactly one")
        j=new.index(tid);ck(0<j<len(new)-1 and meta[new[j-1]]["type"]=="song" and meta[new[j+1]]["type"]=="song","Promo not between complete songs")
        off=sum(r.seconds(meta[t]) for t in new[:j])
        ck(2250<=off<=2850,"Promo outside safe after-regional music window")
        o130,oat,ot,oi=r.insert(old,meta,-999999,130);n130,nat,nt,ni=r.insert(new,meta,-999999,130)
        _,oa2,ot2,_=r.insert(old,meta,-999999,150);_,na2,nt2,_=r.insert(new,meta,-999999,150)
        ck(oi==ni and oat==nat==oa2==na2 and old[oi-1]==new[ni-1] and old[oi]==new[ni] and j>ni,"Original regional boundary shifted")
        a=fun["valid_fixed_teasers"](old,meta,1);b=fun["valid_fixed_teasers"](new,meta,1)
        ck(a is not None and b==a and len(a)==1,"App placement shifted")
        baseold=ot-130;basenew=nt-130
        ck(abs((basenew-baseold)-r.seconds(meta[tid]))<.01 and baseold>=3480 and basenew<=3525 and 75<=3600-basenew<=120 and nt<=3660 and nt2<=3680,"Combined duration unsuitable; no automatic removal")
        # No guarantee exact on-air second; local 130–150 seconds shifts later promo by actual live news duration.
        row=dict(hour=h["hour"],playlist_id=pid,title=q["title"],promo_id=tid,promo_title=h["promo"]["title"],promo_duration=r.seconds(meta[tid]),insert_index=j,complete_previous=new[j-1],complete_next=new[j+1],base_offset=off,projected_promo_with_130=off+130,projected_promo_with_150=off+150,old_base=baseold,new_base=basenew,reserve=3600-basenew,regional_offset=nat,regional_previous=new[ni-1],regional_next=new[ni],app_offset=a[0],combined130=nt,combined150=nt2,old_sha=dg(old),new_sha=dg(new))
        out.append(row);print("SAT_PROMO_EXACT",json.dumps(row,ensure_ascii=False),flush=True)
    return out,meta
def main():
    mode=sys.argv[1];ck(mode in ("dry-run","apply","verify"),"Unknown mode")
    w,es,active,now=guard();events=eventset(es);actual,meta=check_rows("verify" if mode=="verify" else "dry-run")
    def safe():
        w1=r.api("/schedule");es1=r.events();n=dt.datetime.now(r.BERLIN)
        ck(w1==w and eventset(es1)==events and not set(IDS)&p.get_active() and n<dt.datetime(2027,1,2,5,45,tzinfo=r.BERLIN),"Concurrent schedule/events/current-next change; stop")
    safe()
    s=dg({"weekly":week(w),"base":w["base_playlist_id"],"events":sorted((id,pid,at.isoformat(),d) for id,pid,at,d in events),"actual":actual})
    print("SAT_PROMO_SNAPSHOT",json.dumps({"sha256":s,"mode":mode,"checked_at":now.isoformat(),"news_duration":meta[NEWS]["duration"],"active_next":sorted(active),"events":len(es),"rows":actual},ensure_ascii=False),flush=True)
    if mode=="dry-run":print("SAT_PROMO_DRY_PASS no writes",flush=True);return
    if mode=="verify":safe();print("SAT_PROMO_INDEPENDENT_14_PASS no further writes",flush=True);return
    ck("--apply" in sys.argv and os.environ.get("PROMO_EXPECTED_SNAPSHOT")==s,"Fresh exact snapshot authorization mismatch")
    for h in ROWS:
        safe();pid=h["pid"];old=h["old"];new=h["new"];q=r.api("/playlists/"+str(pid))
        ck(q["title"]==h["title"] and r.order(q)==old and q["shuffled"] is False,"Source order changed; no retry "+str(pid))
        r.DRY=False
        try:
            try:r.api("/playlists/"+str(pid),"PATCH",{"entries":new})
            except Exception:print("Uncertain PATCH; exact readback only "+str(pid),flush=True)
        finally:r.DRY=True
        ck(r.order(r.api("/playlists/"+str(pid)))==new,"Exact playlist readback failed; stop, never reinsert")
        print("SAT_PROMO_APPLIED",json.dumps({"hour":h["hour"],"pid":pid,"promo_id":h["promo"]["id"],"sequence_sha256":dg(new)}),flush=True)
    safe();check_rows("verify");safe()
    print("SAT_PROMO_14_APPLIED_AND_VERIFIED schedule/events unchanged",flush=True)
if __name__=="__main__":main()
