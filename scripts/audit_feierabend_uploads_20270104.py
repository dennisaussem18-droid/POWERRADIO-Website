"""Read-only exact metadata discovery for four just uploaded private own Feierabend cues."""
import datetime as dt,json,os,sys,urllib.parse
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import scripts.lokalnachrichten_slot as r
import scripts.prepare_feierabend_monday_20270104 as b
import scripts.plan_feierabend_actual_20270104 as p
r.DRY=True
expected_durations=[13.632,11.712,12.672,10.104]
def main():
    rows=[]
    for i,title in enumerate(b.CUE_TITLES,1):
        q=urllib.parse.urlencode(dict(artist="POWER RADIO",title=title))
        candidates={x["id"]:x for x in r.records(r.api("/tracks?"+q)) if type(x.get("id")) is int and x.get("artist")=="POWER RADIO" and x.get("title")==title and "duration" in x}
        assert len(candidates)==1,f"Exact upload title not unique: {title} ({len(candidates)})"
        tid=next(iter(candidates));t=r.track(tid)
        assert t["id"]==tid and t["artist"]=="POWER RADIO" and t["title"]==title and t["own"] is True and t["private"] is True
        assert t["type"]=="jingle" and not t.get("album"),"Unexpected upload classification"
        assert abs(float(t["duration"])-expected_durations[i-1])<=1,"Encoded vs API duration differs"
        created=r.when(t["created_at"])
        assert r.when("2027-01-01T17:44:00Z")<=created<=r.when("2027-01-01T17:50:00Z"),"Track not from exact observed upload window"
        row={"index":i,"id":tid,"title":title,"duration":t["duration"],"created_start":created.isoformat(),"created_end":created.isoformat()}
        rows.append(row)
        print("FEIERABEND_UPLOAD_VERIFIED",json.dumps({**row,"own":t["own"],"private":t["private"],"type":t["type"],"album":t.get("album")},ensure_ascii=False),flush=True)
    assert len({r["id"] for r in rows})==4
    print("FEIERABEND_CUE_ROWS",json.dumps(rows,ensure_ascii=False),flush=True)
    os.environ["FEIERABEND_CUE_ROWS"]=json.dumps(rows,ensure_ascii=False)
    p.main()
if __name__=="__main__":main()
