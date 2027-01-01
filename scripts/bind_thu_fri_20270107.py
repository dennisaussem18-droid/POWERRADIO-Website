"""Two-stage exact weekly binding. PREBIND is read-only. APPLY requires a fresh
snapshot digest AND root-authorized stage. No dated events, no chart slot, no
playlist source content, no current/next hour are changed."""
import ast,datetime as dt,json,os,sys,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import scripts.prepare_thu_fri_20270107 as p
import scripts.lokalnachrichten_slot as r
r.DRY=True
IDS=json.loads(os.environ["THUFRI_DETACHED_IDS"])
A=["Thu21","Thu22","Fri12","Fri13","Fri14","Fri15","Fri16","Fri17"];B=["Fri20","Fri21","Fri22"]
def ck(c,m):r.ensure(c,m)
def canonical(w):return [(e["slot"],int(e["duration"]),e["playlist_id"]) for e in w["entries"]]
def eventset(es):return set(map(r.event_key,es))
def expand(rows):
    out={}
    for s,d,pid in rows:
        ck(0<=s<168 and 1<=d<=168-s,"Weekly entry invalid")
        for t in range(s,s+d):
            ck(t not in out,"Overlapping weekly entry")
            out[t]=pid
    return out
def source_orders():
    out={}
    for e in p.M["source_weekly"]:
        v=r.api("/playlists/"+str(e["id"]))
        ck(v["title"]==e["title"] and r.order(v)==e["order"] and v.get("shuffled")==e["shuffled"],"Original source metadata/order changed "+str(e["id"]))
        out[e["id"]]=r.order(v)
    return out
def verify_app(actual):
    app=ast.parse(open("scripts/app_teaser_hourly.py",encoding="utf-8").read());ns={"r":r,"TID":p.SPOT}
    names={"NEW_VORMITTAG_TITLES","DAILY_HOUR_TITLES"}
    nodes=[n for n in app.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id in names for t in n.targets)]
    fixed=next(n for n in app.body if isinstance(n,ast.FunctionDef) and n.name=="valid_fixed_teasers")
    exec(compile(ast.Module(body=nodes+[fixed],type_ignores=[]),"tested_app_functions","exec"),ns)
    ck({x["title"] for x in actual.values()}<=ns["DAILY_HOUR_TITLES"],"App exact hour protection missing")
    for x in actual.values():
        seq=x["sequence"];meta=r.tracks(seq)
        off=ns["valid_fixed_teasers"](seq,meta,1)
        ck(off is not None and len(off)==1,"Fixed app teaser mismatch")
        ck(x["title"].startswith(r.REGULAR) and not any(w in x["title"].lower() for w in r.SPECIAL),"Regional REGULAR protection mismatch")
def main():
    stage=sys.argv[1];apply="--apply" in sys.argv
    ck(stage in ("A","B") and set(IDS)==set(p.KEYS) and len(set(IDS.values()))==11 and all(type(x) is int for x in IDS.values()),"Stage/exact detached IDs invalid")
    K=A if stage=="A" else B;changed={p.target_slot(k) for k in K};new={IDS[k] for k in K}
    oldscope=p.scope_weekly()
    expected=dict(oldscope)
    if stage=="B":
        expected.update({p.target_slot(k):IDS[k] for k in A})
    w=r.api("/schedule");es=r.events();base=w["base_playlist_id"];old=canonical(w);slots=expand(old);events=eventset(es)
    ck(all(slots.get(k)==v for k,v in expected.items()),"Exact source/previous stage assignments changed")
    oldids={slots[s] for s in changed}
    ck(all(i not in set(slots.values()) and i!=base for i in new),"Target already referenced")
    ck(not any(s<115 and s+d>114 and pid!=562955 or s<116 and s+d>115 and pid!=562956 for s,d,pid in old if s>=114 and s<=115),"Chart old slot guard")
    ck(slots.get(114)==562955 and slots.get(115)==562956,"Fri18–20 chart guard")
    sources=source_orders();actual,_=p.actual_plan(True);verify_app(actual)
    def target_check():
        for k in p.KEYS:
            pid=IDS[k];v=r.api("/playlists/"+str(pid))
            ck(v["title"]==actual[k]["title"] and v["shuffled"] is False and r.order(v)==actual[k]["sequence"] and abs(float(v["duration"])-actual[k]["total"])<=2,"Exact prepared playlist content changed "+k)
    def active_guard():
        now=dt.datetime.now(r.BERLIN)
        ck(now>=dt.datetime(2027,1,1,23,10,tzinfo=r.BERLIN) if stage=="B" else now>=dt.datetime(2027,1,1,20,tzinfo=r.BERLIN),"Stage cannot run before tonight's protected hour")
        ck(now<dt.datetime(2027,1,7,20,50,tzinfo=r.BERLIN),"First-air deadline too near")
        current=now.weekday()*24+now.hour; nxt=(current+1)%168
        ck(not changed&{current,nxt},"Current/next WEEKLY slot within binding scope")
        ids=p.get_active();ck(not ids&(new|oldids),"Current/next playlist within target/source set")
        return now,sorted(ids)
    wins=[(dt.datetime(2027,1,7,21,tzinfo=r.BERLIN),dt.datetime(2027,1,7,23,tzinfo=r.BERLIN)),(dt.datetime(2027,1,8,12,tzinfo=r.BERLIN),dt.datetime(2027,1,8,18,tzinfo=r.BERLIN))] if stage=="A" else [(dt.datetime(2027,1,8,20,tzinfo=r.BERLIN),dt.datetime(2027,1,8,23,tzinfo=r.BERLIN))]
    ck(not any(r.event_when(e["start_at"])<b and a<r.event_when(e["start_at"])+dt.timedelta(hours=int(e["duration"])) for e in es for a,b in wins),"Dated target overlap")
    ck(not ({e["playlist_id"] for e in es}&new),"Target already dated")
    target_check()
    def safe():
        w1=r.api("/schedule");es1=r.events()
        ck(w1==w and eventset(es1)==events,"Concurrent schedule/events changed")
        active_guard()
    after=[];inserted=set()
    for s,d,pid in old:
        cover=set(range(s,s+d))
        if not cover&changed:after.append((s,d,pid));continue
        ck(cover<=changed,"Never split across an unapproved slot")
        for t in range(s,s+d):
            k=next(k for k in K if p.target_slot(k)==t);after.append((t,1,IDS[k]));inserted.add(t)
    ck(inserted==changed,"Incomplete weekly scope")
    afterslots=expand(after)
    ck({k:v for k,v in slots.items() if k not in changed}=={k:v for k,v in afterslots.items() if k not in changed},"Other weekly entries changed")
    ck(all(afterslots[p.target_slot(k)]==IDS[k] for k in K) and afterslots[114]==562955 and afterslots[115]==562956,"Exact target/chart guard")
    safe();target_check();safe();now,active=active_guard()
    snap=p.dg({"stage":stage,"base":base,"weekly":old,"dates":sorted((id,pid,at.isoformat(),d) for id,pid,at,d in events),"sourceorders":sources,"target_ids":IDS,"target_sequence_sha":{k:x["hash"] for k,x in actual.items()},"after":after})
    print("THUFRI_PREBIND_SNAPSHOT",json.dumps({"stage":stage,"sha256":snap,"checked_at":now.isoformat(),"base":base,"before_entries":old,"after_entries":after,"date_events_count":len(es),"active_next":active,"changed_slots":sorted(changed),"target_ids":{k:IDS[k] for k in K},"other_entries_unchanged":True,"chart_18_20_unchanged":True},ensure_ascii=False),flush=True)
    if not apply:
        print("THUFRI_PREBIND_PASS no station writes",flush=True);return
    ck(os.environ.get("THUFRI_EXPECTED_SNAPSHOT")==snap,"Fresh exact prebind snapshot mismatch; re-read and obtain root clearance")
    safe()
    body={"base_playlist_id":base,"entries":[{"slot":s,"duration":d,"playlist_id":pid} for s,d,pid in after]}
    def verified():
        o=r.api("/schedule");return canonical(o)==after and o["base_playlist_id"]==base
    p.patch_once("/schedule",body,verified)
    ck(verified() and eventset(r.events())==events and source_orders()==sources,"Post-bind weekly/event/source verification failed")
    target_check()
    print("THUFRI_BIND_CONFIRMED",json.dumps({"stage":stage,"hours":[[p.target_slot(k),1,IDS[k]] for k in K],"other_entries_unchanged":True,"dated_events_unchanged":True,"base_unchanged":True,"chart_18_20_unchanged":True,"verified":True},ensure_ascii=False),flush=True)
if __name__=="__main__":main()
