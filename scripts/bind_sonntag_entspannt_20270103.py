"""Guarded Sunday schedule bind: dry by default; single explicit PATCH only."""
import ast,datetime as dt,hashlib,json,os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import scripts.prepare_sonntag_entspannt_20270103 as p
import scripts.audit_sonntag_entspannt_20270103 as a
import scripts.lokalnachrichten_slot as r
r.DRY=True
M=json.loads(os.environ["SUNDAY_MANIFEST"])
M["mode"]="verify-detached"
TARGET_IDS={14:565085,15:565086,16:565088,17:565089,18:565090,19:565091,20:565092}
NEW_IDS=set(TARGET_IDS.values());SRC=p.SRC;NEWS=p.NEWS;SPOT=p.SPOT;SLOT=158
def ensure(c,m):r.ensure(c,m)
def canonical(w):return [(e["slot"],int(e["duration"]),e["playlist_id"]) for e in w["entries"]]
def eventset(es):return set(map(r.event_key,es))
def snapshot(w,es,src):
    return p.dg({"base":w["base_playlist_id"],"weekly":canonical(w),"dates":sorted((id,pid,at.isoformat(),d) for id,pid,at,d in eventset(es)),"source":r.order(src)})
def verify_app_guard(actual):
    app=ast.parse(open("scripts/app_teaser_hourly.py",encoding="utf-8").read());ns={"r":r,"TID":SPOT}
    names={"NEW_VORMITTAG_TITLES","DAILY_HOUR_TITLES"}
    nodes=[n for n in app.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id in names for t in n.targets)]
    fixed=next(n for n in app.body if isinstance(n,ast.FunctionDef) and n.name=="valid_fixed_teasers")
    exec(compile(ast.Module(body=nodes+[fixed],type_ignores=[]),"tested_app_functions","exec"),ns)
    ensure(set(p.PLAYLISTS.values())<=ns["DAILY_HOUR_TITLES"],"App exact hour protection missing")
    for h,v in actual.items():
        name=p.PLAYLISTS[h];seq=v["sequence"];meta=r.tracks(seq)
        off=ns["valid_fixed_teasers"](seq,meta,1)
        ensure(off is not None and len(off)==1,"Fixed app teaser invalid")
        ensure(name.startswith(r.REGULAR) and not any(w in name.lower() for w in r.SPECIAL),"Regional REGULAR protection mismatch")
def main():
    apply="--apply" in sys.argv
    w,es,src,targets=p.guard()
    old=canonical(w);base=w["base_playlist_id"];e0=eventset(es);source_order=r.order(src)
    ensure({33363,33364,33365}<={x[0] for x in e0},"Existing dated live news events not all verified")
    ensure(base not in NEW_IDS and len(old)==len(set(old)),"Schedule entries or base unsafe")
    ensure(all(targets[p.PLAYLISTS[h]]==[pid] for h,pid in TARGET_IDS.items()),"Detached identity mismatch")
    ensure(set(x for x in old if x[0]<165 and x[0]+x[1]>158)=={(158,7,SRC)},"Exact Sunday target changed")
    ensure((70,8,SRC) in old and p.weekly_uses(w)==[(70,8,SRC),(158,7,SRC)],"Shared Wednesday source changed")
    rows,start,end=p.validate_rows(M,True);actual=p.exact_plan(M,rows,start,end)
    def recheck_targets():
        for h,pid in TARGET_IDS.items():
            playlist=r.api("/playlists/"+str(pid))
            ensure(playlist["title"]==p.PLAYLISTS[h] and playlist["shuffled"] is False and r.order(playlist)==actual[h]["sequence"],"Exact detached sequence changed")
            ensure(abs(float(playlist["duration"])-actual[h]["total"])<=2,"Exact detached duration changed")
    recheck_targets();verify_app_guard(actual)
    def safe():
        w1,es1,src1,targets1=p.guard()
        ensure(w1==w and eventset(es1)==e0 and r.order(src1)==source_order,"Concurrent weekly/event/source change, stop")
        ensure(all(targets1[p.PLAYLISTS[h]]==[pid] for h,pid in TARGET_IDS.items()),"Target id changed")
        ensure(not NEW_IDS & p.active_ids(),"Target active or next")
    after=[]
    for s,d,pid in old:
        if (s,d,pid)==(158,7,SRC):after.extend((i,1,TARGET_IDS[i-144]) for i in range(158,165))
        else:after.append((s,d,pid))
    ensure(len(after)==len(old)+6 and [e for e in after if e[2] not in NEW_IDS]==[e for e in old if e!=(158,7,SRC)],"Non-target weekly entries altered")
    ensure((70,8,SRC) in after and [x for x in after if x[0]<165 and 158<x[0]+x[1]]==[(i,1,TARGET_IDS[i-144]) for i in range(158,165)],"Wrong weekly scope")
    ensure(all(0<=s<168 and 1<=d<=168-s for s,d,pid in after),"Schedule slot/duration invalid")
    body={"base_playlist_id":base,"entries":[{"slot":s,"duration":d,"playlist_id":pid} for s,d,pid in after]}
    safe();recheck_targets();safe()
    snap=snapshot(w,es,src)
    print("SUNDAY_PREBIND_SNAPSHOT",json.dumps({"sha256":snap,"base":base,"before_entries":len(old),"after_entries":len(after),"dated_events":len(es),"old_binding":[158,7,SRC],"new_bindings":[[i,1,TARGET_IDS[i-144]] for i in range(158,165)],"source_order_sha256":p.dg(source_order),"source_wed":[70,8,SRC]},ensure_ascii=False),flush=True)
    if not apply:
        print("SUNDAY_PREBIND_PASS no station writes",flush=True);return
    ensure(os.environ.get("SUNDAY_EXPECTED_SNAPSHOT")==snap,"Exact fresh prebind snapshot mismatch; re-read and obtain authorization")
    safe()
    def verified():
        q=r.api("/schedule");return canonical(q)==after and q["base_playlist_id"]==base
    p.patch_once("/schedule",body,verified)
    ensure(eventset(r.events())==e0 and r.order(r.api("/playlists/"+str(SRC)))==source_order,"Dated events or shared source changed")
    recheck_targets()
    ensure(verified(),"Final weekly readback mismatch")
    print("SUNDAY_BIND_CONFIRMED",json.dumps({"hours":[[i,1,TARGET_IDS[i-144]] for i in range(158,165)],"removed_source":[158,7,SRC],"shared_wed":[70,8,SRC],"other_entries_unchanged":True,"dated_events_unchanged":True,"base_unchanged":True},ensure_ascii=False),flush=True)
if __name__=="__main__":main()
