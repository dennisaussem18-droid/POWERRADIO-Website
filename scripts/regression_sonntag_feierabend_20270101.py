"""Read-only regression for the exact Sonntag entspannt and Montag Feierabend integration."""
import ast, hashlib, json, subprocess, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import scripts.lokalnachrichten_slot as r
r.DRY=True
ROOT=Path(__file__).resolve().parents[1]
SPOT=20838651
ADD=[f"POWER RADIO – Sonntag entspannt – {hour:02d} Uhr" for hour in range(14,21)]+["POWER RADIO – Feierabend – Montag"]
def old_blob(sha):return subprocess.check_output(["git","cat-file","-p",sha],cwd=ROOT).decode("utf-8")
def verify_only_app():
    old=old_blob("42f229982f8adc495865d25c67561181da6a649a")
    cur=(ROOT/"scripts/app_teaser_hourly.py").read_text(encoding="utf-8")
    lines=old.split("\n");idx=next(i for i,s in enumerate(lines) if s.startswith("DAILY_HOUR_TITLES="))
    lines[idx]=lines[idx][:-1]+","+",".join(json.dumps(t,ensure_ascii=False) for t in ADD)+"}"
    assert "\n".join(lines)==cur,"Unexpected app script change"
    old_ast=ast.parse(old);new_ast=ast.parse(cur)
    def titles(tree):
        a=next(x for x in tree.body if isinstance(x,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="DAILY_HOUR_TITLES" for t in x.targets))
        return ast.literal_eval(a.value)
    before=titles(old_ast);after=titles(new_ast)
    assert before<=after and after-before==set(ADD) and len(after)==len(before)+8
    fn=next(x for x in new_ast.body if isinstance(x,ast.FunctionDef) and x.name=="valid_fixed_teasers")
    ns={"r":r,"TID":SPOT}
    exec(compile(ast.Module(body=[fn],type_ignores=[]),"pure_fixed_teaser_regression","exec"),ns)
    print("APP_EXACT_EXTENSION",json.dumps({"old":len(before),"new":len(after),"added":ADD},ensure_ascii=False),flush=True)
    return after,ns["valid_fixed_teasers"]
def verify_only_local():
    old=old_blob("980c8c02b0b2d2b97e15c9f4d6caf92ef3c4585d")
    cur=(ROOT/"scripts/lokalnachrichten_slot.py").read_text(encoding="utf-8")
    lines=old.split("\n");idx=next(i for i,s in enumerate(lines) if s.startswith("REGULAR="))
    lines[idx]=lines[idx][:-1]+',"POWER RADIO – Sonntag entspannt")'
    assert "\n".join(lines)==cur,"Unexpected regional script change"
    old_ast=ast.parse(old)
    def literal(tree,name):
        a=next(x for x in tree.body if isinstance(x,ast.Assign) and any(isinstance(t,ast.Name) and t.id==name for t in x.targets))
        return ast.literal_eval(a.value)
    assert r.REGULAR==literal(old_ast,"REGULAR")+("POWER RADIO – Sonntag entspannt",)
    assert r.SPECIAL==literal(old_ast,"SPECIAL"),"SPECIAL exclusions changed"
    def regular(title):return title.startswith(r.REGULAR) and not any(x in title.lower() for x in r.SPECIAL)
    assert all(regular(t) for t in ADD)
    for t in ["Live Mitschnitte","Euro Top 40","Top 20 Countdown","POWER RADIO – Sonntag entspannt – live","POWER RADIO – Sonntag entspannt – Spezial Weihnachtsabend","POWER RADIO – Sonntag entspannt – Lokalnachrichten 03.01.2027"]:
        assert not regular(t),"Special incorrectly eligible "+t
    r.self_test()
    print("REGIONAL_EXACT_EXTENSION REGULAR +1 SPECIAL unchanged; prior self-tests pass",flush=True)
    return regular
def digest(seq):return hashlib.sha256(json.dumps(seq,separators=(",",":")).encode()).hexdigest()
def sat_bindings(weekly):return [(e["slot"],int(e["duration"]),e["playlist_id"]) for e in weekly["entries"] if e["slot"]<134 and 126<e["slot"]+int(e["duration"])]
def main():
    daily,fixed=verify_only_app()
    regular=verify_only_local()
    weekly=r.api("/schedule")
    expected=[(s,1,565058+(s-126)) for s in range(126,134)]
    assert sorted(sat_bindings(weekly))==expected,"Saturday 06-14 binding mismatch"
    m=json.loads((ROOT/"radio/saturday-20270102-rotation.json").read_text(encoding="utf-8"))
    assert m["date"]=="2027-01-02" and m["mode"]=="bind"
    old_sources={}
    for s in m["sources"]:
        p=r.api("/playlists/"+str(s["id"]));seq=r.order(p)
        assert p["title"]==s["title"] and len(seq)==s["entries"] and digest(seq)==s["hash"],"Old source changed: "+str(s["id"])
        old_sources[s["id"]]=seq
    current={}
    for h in m["hours"]:
        slot=h["slot"];pid=565058+(slot-126)
        p=r.api("/playlists/"+str(pid));seq=r.order(p)
        assert p["title"]==h["title"] and p.get("shuffled") in (False,0) and seq==h["sequence"],"Saturday exact playlist changed"
        assert p["title"] in daily and regular(p["title"]),"New change broke previous eligibility"
        meta=r.tracks(seq)
        assert meta[1]["type"]=="news" and seq[0]==1 and seq.count(1)==1 and seq.count(SPOT)==1
        assert meta[SPOT]["own"] is True and meta[SPOT]["private"] is True and meta[SPOT]["type"]=="jingle"
        assert fixed(seq,meta,1)==[round(h["app_spot_offset"])],"Saturday teaser location changed"
        _,at,total,index=r.insert(seq,meta,-999999,120)
        assert abs(at-h["expected_news_boundary"])<=0.01 and abs(at-1800)<=100 and total>=3600,"Regional boundary changed"
        current[pid]=seq
        print("SATURDAY_EXISTING_INTACT",json.dumps({"slot":slot,"id":pid,"title":p["title"],"sha256":digest(seq),"spot_offset":fixed(seq,meta,1)[0],"regional_boundary":at},ensure_ascii=False),flush=True)
    assert sorted(sat_bindings(r.api("/schedule")))==expected,"Saturday bindings changed during test"
    assert all(r.order(r.api("/playlists/"+str(pid)))==seq for pid,seq in current.items()),"Saturday clone changed during test"
    assert all(r.order(r.api("/playlists/"+str(pid)))==seq for pid,seq in old_sources.items()),"Old Saturday source changed during test"
    print("READ_ONLY_REGRESSION_PASS 8 bound Saturday morning hours + 5 old source playlists intact; no station writes",flush=True)
if __name__=="__main__":main()
