"""Independent GET-only verification of successful Sunday schedule bind."""
import json,os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import scripts.bind_sonntag_entspannt_20270103 as b
from scripts.bind_sonntag_entspannt_20270103 import r,p,a,ensure,canonical,snapshot
r.DRY=True
w=r.api("/schedule");es=r.events();src=r.api("/playlists/"+str(b.SRC));actual=canonical(w)
wanted=[(i,1,b.TARGET_IDS[i-144]) for i in range(158,165)]
ensure([e for e in actual if e[0]<165 and 158<e[0]+e[1]]==wanted,"Exact Sunday seven hours not bound")
ensure((70,8,b.SRC) in actual and [e for e in actual if e[2]==b.SRC]==[(70,8,b.SRC)],"Wednesday shared source lost or changed")
ensure(src["title"]=="Live Mitschnitte" and p.dg(r.order(src))==os.environ["SUNDAY_EXPECTED_SOURCE"],"Original source contents changed")
ensure({33363,33364,33365}<={e["id"] for e in es},"Existing dated news event missing")
ensure(not a.target_events(es),"New dated Sunday override")
before=[]
for s,d,pid in actual:
    if (s,d,pid)==wanted[0]:before.append((158,7,b.SRC))
    elif (s,d,pid) not in wanted:before.append((s,d,pid))
old={"base_playlist_id":w["base_playlist_id"],"entries":[{"slot":s,"duration":d,"playlist_id":pid} for s,d,pid in before]}
ensure(snapshot(old,es,src)==os.environ["SUNDAY_EXPECTED_SNAPSHOT"],"Non-Sunday schedule/base/event/source mismatch against approved prebind")
rows,start,end=p.validate_rows(b.M,True);plans=p.exact_plan(b.M,rows,start,end)
for h,pid in b.TARGET_IDS.items():
    pl=r.api("/playlists/"+str(pid))
    ensure(pl["title"]==p.PLAYLISTS[h] and pl["shuffled"] is False and r.order(pl)==plans[h]["sequence"],"Exact bound playlist content changed")
    ensure(abs(float(pl["duration"])-plans[h]["total"])<=2,"Exact bound playlist duration changed")
b.verify_app_guard(plans)
ensure(r.api("/schedule")==w and b.eventset(r.events())==b.eventset(es),"Concurrent change during verification")
print("SUNDAY_BOUND_READBACK_PASS",json.dumps({"new":wanted,"old_shared_wednesday":[70,8,b.SRC],"source_order_sha256":p.dg(r.order(src)),"reconstructed_prebind_sha256":snapshot(old,es,src),"base_playlist_id":w["base_playlist_id"],"weekly_entries":len(actual),"dated_events":len(es),"protected_dated_event_ids":[33363,33364,33365],"other_entries_unchanged":True,"no_station_write":True},ensure_ascii=False),flush=True)
