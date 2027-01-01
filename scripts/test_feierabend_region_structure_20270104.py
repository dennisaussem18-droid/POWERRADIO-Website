"""Offline structure fixture for future Feierabend regional clone.
Uses frozen, previously authenticated metadata and hypothetical cue durations.
No station API calls, no credentials, no live or shared manifest changes.
"""
import datetime as dt,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import scripts.lokalnachrichten_slot as r
import scripts.prepare_feierabend_monday_20270104 as b
r.DRY=True
ROOT=Path(__file__).resolve().parents[1]
a=json.loads((ROOT/"radio/feierabend-monday-audit-20270104.json").read_text(encoding="utf-8"))
title="POWER RADIO – Feierabend – Montag";prefix="POWER RADIO – Feierabend"
assert prefix in r.REGULAR and next(x for x in r.REGULAR if title.startswith(x))==prefix
assert not any(x in title.lower() for x in r.SPECIAL)
assert r.dated_title_options(prefix,dt.date(2027,1,4),19)[0]=="POWER RADIO – Feierabend · 04.01.2027 · 19 Uhr"
for p in a["hypothetical_plans"]:
    seq=p["sequence"]
    meta={x["id"]:dict(x,type="song") for x in p["songs"]}
    meta[1]={"type":"news","duration":p["news_duration"]}
    meta[20838651]={"type":"jingle","duration":p["spot_duration"]}
    for i,d in enumerate(p["hypothetical_cue_durations"],1):
        meta[-i]={"type":"moderation","duration":d,"title":b.CUE_TITLES[i-1],"artist":"POWER RADIO","own":True,"private":True}
    assert len(seq)==len(set(seq)) and seq[0]==1 and seq.count(20838651)==1
    assert 3500<=sum(float(meta[x]["duration"]) for x in seq)<=3510
    assert [x for x in seq if x in (-1,-2,-3,-4)]==[-1,-2,-3,-4]
    app_seq,app_offsets=b.app_plan(seq,meta)
    assert app_seq==seq and app_offsets==[p["spot_offset"]]
    for seconds in (109,114):
        q,off,duration,index=r.insert(seq,meta,-20270104,seconds)
        assert off==p["regional_offset"] and abs(off-1800)<=100 and 3600<=duration<=3624
        assert meta[seq[index-1]]["type"]==meta[seq[index]]["type"]=="song"
        assert q.count(-20270104)==1 and [x for x in q if x!=-20270104]==seq
        print("FEIERABEND_STRUCTURE_PASS",json.dumps({"hypothetical_cues":p["hypothetical_cue_durations"],"regional_duration":seconds,"base":p["total"],"total":duration,"regional_offset":off,"app_offset":app_offsets[0],"insert_index":index},ensure_ascii=False),flush=True)
print("OFFLINE_FIXTURE_PASS exact whitelist prefix and both generic automation paths; no station access or writes; actual bound structure still requires live readback",flush=True)
