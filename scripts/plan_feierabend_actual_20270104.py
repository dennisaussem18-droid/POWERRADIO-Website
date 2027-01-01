"""Actual-duration read-only planner; requires exact own uploaded cue manifest.
Does not upload, classify, create playlists, or bind anything.
"""
import json,os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import scripts.audit_feierabend_monday_20270104 as a
import scripts.prepare_feierabend_monday_20270104 as b
import scripts.lokalnachrichten_slot as r
r.DRY=True
def main():
    cues=json.loads(os.environ["FEIERABEND_CUE_ROWS"])
    assert isinstance(cues,list) and [x["index"] for x in cues]==[1,2,3,4]
    weekly,events,source=a.guard()
    metas={x["id"]:b.check_cue(x,False) for x in cues}
    d=[float(metas[x["id"]]["duration"]) for x in cues]
    q=json.loads((Path(__file__).resolve().parents[1]/"radio/feierabend-monday-audit-20270104.json").read_text(encoding="utf-8"))
    rows=r.tracks([x["id"] for x in q["catalog_pool"]])
    original={x["id"]:x for x in q["catalog_pool"]}
    pool=[]
    for x in rows.values():
        if not a.clean(x) or x['id']==19429974 or a.key(x)==('oliviadean','manineed'):continue
        hp=a.slim(x); old=original[x["id"]]
        assert hp["artist"]==old["artist"] and hp["title"]==old["title"] and hp["year"]==old["year"] and hp["source"]==old["source"],"Catalog identity changed; review"
        pool.append(x)
    news_spot=r.tracks([a.NEWS,a.SPOT])
    target_ids=b.exact_target_ids();assert len(target_ids)<=1
    pid=next(iter(target_ids),None)
    result=None
    # Guard the existing teaser automation independently; avoid choosing a plan
    # which its next run would reposition. Up to 3 deterministic alternatives.
    for seed in (20270104,20270105,20270106):
        p=a.plan(pool,news_spot[a.NEWS],news_spot[a.SPOT],d,target_min=3500,target_max=3510,seed=seed)
        if p is None:continue
        ids=[t["id"] for t in p["songs"]]
        seq=[cues[-t-1]["id"] if t<0 else t for t in p["sequence"]]
        meta={t["id"]:t for t in pool if t["id"] in ids};meta.update(news_spot);meta.update(metas)
        app_desired,app_offsets=b.app_plan(seq,meta)
        if app_desired!=seq:continue
        _,off,total,index=r.insert(seq,meta,-20270104,109)
        if not (abs(off-1800)<=100 and seq[index-1] in ids and seq[index] in ids and off==p["regional_offset"]):continue
        result=(p,ids,seq);break
    assert result is not None,"No exact safe actual-duration plan found"
    p,ids,seq=result
    m={"schema":1,"mode":"dry-run","local_date":str(a.DATE),"source_id":a.SRC,
        "source_title":"Dein Afterwork (Live)","target_title":a.TARGET,"cue_rows":cues,
        "song_ids":ids,"sequence":seq,"base_duration":p["total"],"spot_offset":p["spot_offset"],
        "regional_offset":p["regional_offset"],"playlist_id":pid}
    b.main(m,False)
    print("FEIERABEND_FINAL_MANIFEST",json.dumps(m,ensure_ascii=False),flush=True)
    print("FEIERABEND_FINAL_SONG_EVIDENCE",json.dumps(p["songs"],ensure_ascii=False),flush=True)
    print("ACTUAL_READ_ONLY_PASS",flush=True)
if __name__=="__main__":main()
