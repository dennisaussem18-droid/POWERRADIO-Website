
"""Read-only regression for exact Thursday/Friday protection expansion and actual existing schedule."""
import ast,hashlib,json,sys,subprocess
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import scripts.lokalnachrichten_slot as r
r.DRY=True
ROOT=Path(__file__).resolve().parents[1]
SPOT=20838651
ADD=[f"POWER RADIO – Europa Hits – Donnerstag – {h} Uhr" for h in (21,22)]+[f"POWER RADIO – Der Tag – Freitag – {h} Uhr" for h in range(12,18)]+[f"POWER RADIO – Friday Night – Freitag – {h} Uhr" for h in (20,21,22)]
PREFIX=("POWER RADIO – Europa Hits","POWER RADIO – Friday Night")
SUN=[{"hour":14,"slot":158,"id":565085,"title":"POWER RADIO – Sonntag entspannt – 14 Uhr","sequence":[1,20841058,140868,190076,307846,1592652,20838651,88920,144991,146452,19527134,87059,13383654,204083,91182,1098124,146460,1597140],"hash":"fb57c7cfef4f75da73a8dca18a3598e87c13000db0a93cf6ea231bc9d47f9c1e","spot":1158,"regional":1803,"base":3498},{"hour":15,"slot":159,"id":565086,"title":"POWER RADIO – Sonntag entspannt – 15 Uhr","sequence":[1,20841060,886848,209850,11464226,135627,20046745,20838651,577659,15713482,1273453,100593,160285,14791106,91276,310696,1895614,7549622],"hash":"d7e95f885ddf49f6abfa26213e0796de663a2de77261701120c991a6f16f4d53","spot":1258,"regional":1792,"base":3508},{"hour":16,"slot":160,"id":565088,"title":"POWER RADIO – Sonntag entspannt – 16 Uhr","sequence":[1,20841059,19817014,893934,34433,87795,20838651,90568,869114,16641124,114724,1751325,133534,94328,18038439,103241,160390,2139045],"hash":"dea9d36d678a96d9360a414be6f4ed445cb60c8392cc13ec70138b259719a692","spot":1174,"regional":1796,"base":3502},{"hour":17,"slot":161,"id":565089,"title":"POWER RADIO – Sonntag entspannt – 17 Uhr","sequence":[1,20841061,93071,1114208,19428901,205903,20838651,108069,15112394,15713502,224532,88238,20531881,181246,1892030,87550,14889333,15074848],"hash":"cad2eeadbc493bac25e0b3aed7f3d9321e4a34935508c5959febc7beba6cd88c","spot":1202,"regional":1797,"base":3500},{"hour":18,"slot":162,"id":565090,"title":"POWER RADIO – Sonntag entspannt – 18 Uhr","sequence":[1,20841062,99875,142584,14559401,100572,15599890,20838651,284885,754770,99702,721345,133020,835826,850633,1878197,2564927,141468],"hash":"3ee3b6ec49cc4f6317b2b627aef4bb77f72f38509d36ae9ea6fc1874919de2ce","spot":1201,"regional":1818,"base":3504},{"hour":19,"slot":163,"id":565091,"title":"POWER RADIO – Sonntag entspannt – 19 Uhr","sequence":[1,20841064,224588,243238,276745,2061516,20838651,100494,2226061,3732583,81750,7253,2745513,1707849,13368103,181824,20089658,655874],"hash":"ecc6649138c7a08335dd3795a0918f9743d34973f629d71f52cf2219c1618cd6","spot":1171,"regional":1800,"base":3504},{"hour":20,"slot":164,"id":565092,"title":"POWER RADIO – Sonntag entspannt – 20 Uhr","sequence":[1,20841063,15575045,111195,85547,268076,1096390,20838651,237147,1905724,287230,34625,529689,1719169,2015953,2262785,84409,20224069],"hash":"b5fcea940d164975865f762c0db27da7bac1c8ad0ae45ffe3d3f0d0efc3204b4","spot":1269,"regional":1784,"base":3501}]
def digest(x):return hashlib.sha256(json.dumps(x,separators=(",",":")).encode()).hexdigest()
def old(commit,path):return subprocess.check_output(["git","show",commit+"^:"+path],cwd=ROOT).decode("utf-8")
def literal(tree,name):
    x=next(x for x in tree.body if isinstance(x,ast.Assign) and any(isinstance(t,ast.Name) and t.id==name for t in x.targets))
    return ast.literal_eval(x.value)
def exact_append(before,after,var,added,close):
    lines=before.split("\n");idx=next(i for i,s in enumerate(lines) if s.startswith(var+"="))
    lines[idx]=lines[idx][:-1]+","+",".join(json.dumps(t,ensure_ascii=False) for t in added)+close
    assert "\n".join(lines)==after,"Unexpected script changes outside "+var
app_path="scripts/app_teaser_hourly.py"
app_old=old("01cceead481d9d4e220008ae7b21776341e5db78",app_path);app_new=(ROOT/app_path).read_text(encoding="utf-8")
exact_append(app_old,app_new,"DAILY_HOUR_TITLES",ADD,"}")
app_ast=ast.parse(app_new);prev=literal(ast.parse(app_old),"DAILY_HOUR_TITLES");daily=literal(app_ast,"DAILY_HOUR_TITLES")
assert len(prev)==22 and len(daily)==33 and daily-prev==set(ADD) and prev<=daily
fn=next(x for x in app_ast.body if isinstance(x,ast.FunctionDef) and x.name=="valid_fixed_teasers");ns={"r":r,"TID":SPOT}
exec(compile(ast.Module(body=[fn],type_ignores=[]),"pure_app_fixed_regression","exec"),ns);fixed=ns["valid_fixed_teasers"]
print("APP_EXACT_EXTENSION",json.dumps({"before":len(prev),"after":len(daily),"added":ADD},ensure_ascii=False),flush=True)
reg_path="scripts/lokalnachrichten_slot.py"
old_reg=old("6c2b479f22b182d11ccca696235e3ba508fdc9de",reg_path);new_reg=(ROOT/reg_path).read_text(encoding="utf-8")
exact_append(old_reg,new_reg,"REGULAR",PREFIX,")")
assert r.REGULAR==literal(ast.parse(old_reg),"REGULAR")+PREFIX and r.SPECIAL==literal(ast.parse(old_reg),"SPECIAL")
def regular(t):return t.startswith(r.REGULAR) and not any(x in t.lower() for x in r.SPECIAL)
assert all(regular(t) for t in ADD)
for t in ["Live Mitschnitte","Euro Top 40","Top 20 Countdown","POWER RADIO – Europa Hits – live","POWER RADIO – Friday Night – Spezial Weihnachtsabend","POWER RADIO – Friday Night – Lokalnachrichten 03.01.2027","POWER RADIO – Friday Night Mix-Abend","POWER RADIO – Sonntag entspannt – live"]:
    assert not regular(t),"Special incorrectly eligible "+t
r.self_test()
print("REGIONAL_EXACT_EXTENSION",json.dumps({"added":PREFIX,"special_unchanged":True},ensure_ascii=False),flush=True)
w=r.api("/schedule");events=r.events();original={}
m=json.loads((ROOT/"radio/saturday-20270102-rotation.json").read_text(encoding="utf-8"))
af=json.loads((ROOT/"radio/saturday-afternoon-20270102.json").read_text(encoding="utf-8"))
assert m["mode"]=="bind" and af["mode"]=="bind"
for src in m["sources"]:
    pp=r.api("/playlists/"+str(src["id"]));seq=r.order(pp)
    assert pp["title"]==src["title"] and len(seq)==src["entries"] and digest(seq)==src["hash"]
    original[src["id"]]=seq
for src in af["source_bindings"]:
    pp=r.api("/playlists/"+str(src["playlist_id"]));seq=r.order(pp)
    assert pp["title"]==src["title"] and not seq
    original[src["playlist_id"]]=seq
pp=r.api("/playlists/555406");seq=r.order(pp)
assert pp["title"]=="Live Mitschnitte" and digest(seq)=="9a17c3cd3cf2332e3583969c8fa9d4966c5ca3c20ec2fb03c7b79c1789277ae0"
original[555406]=seq
canonical=lambda q:[(e["slot"],int(e["duration"]),e["playlist_id"]) for e in q["entries"]]
before=canonical(w);assert [x for x in before if x[2]==555406]==[(70,8,555406)]
plans=[]
for h in m["hours"]:plans.append(dict(slot=h["slot"],id=565058+h["slot"]-126,title=h["title"],sequence=h["sequence"],spot=h["app_spot_offset"],regional=h["expected_news_boundary"],base=h["expected_duration"]))
for h in af["hours"]:plans.append(dict(slot=120+h["hour"],id=af["clones"][str(120+h["hour"])],title=h["title"],sequence=h["sequence"],spot=h["spot_offset"],regional=h["regional_offset"],base=h["base_duration"]))
plans+=SUN
assert len(plans)==21 and len({h["id"] for h in plans})==21
expected=[(h["slot"],1,h["id"]) for h in plans]
assert sorted(e for e in before if e[0]<140 and 126<e[0]+e[1])==sorted(expected[:14])
assert sorted(e for e in before if e[0]<165 and 158<e[0]+e[1])==sorted(expected[14:])
# Monday protected entry also remains present/eligible.
mon=[e for e in before if e[0]<20 and 19<e[0]+e[1]]
assert mon==[(19,1,565066)]
mp=r.api("/playlists/565066");assert mp["title"]=="POWER RADIO – Feierabend – Montag" and mp["title"] in daily and regular(mp["title"])
actual={}
for h in plans:
    pp=r.api("/playlists/"+str(h["id"]));seq=r.order(pp)
    assert pp["title"]==h["title"] and pp["shuffled"] is False and seq==h["sequence"]
    if h.get("hash"):assert digest(seq)==h["hash"]
    assert pp["title"] in daily and regular(pp["title"])
    meta=r.tracks(seq)
    assert seq[0]==1 and seq.count(1)==1 and meta[1]["type"]=="news" and seq.count(SPOT)==1
    assert meta[SPOT]["type"]=="jingle" and meta[SPOT]["own"] is True and meta[SPOT]["private"] is True
    spot=sum(r.seconds(meta[t]) for t in seq[:seq.index(SPOT)])
    assert fixed(seq,meta,1)==[round(spot)] and abs(spot-1200)<=210
    base=sum(r.seconds(meta[t]) for t in seq)
    _,at,total,index=r.insert(seq,meta,-999999,140)
    assert abs(at-1800)<=100 and meta[seq[index-1]]["type"]=="song" and total>=3600
    ensure_drift=base-h["base"]
    assert abs(ensure_drift)<=30,"Unexpected metadata duration change"
    # The standard full-hour bulletin duration is dynamic; expected offsets shift only by its measured duration difference.
    assert abs(spot-h["spot"]-ensure_drift)<=2 and abs(at-h["regional"]-ensure_drift)<=2,"Fixed protected boundary changed beyond standard news duration"
    actual[h["id"]]=seq
    print("BOUND_HOUR_INTACT",json.dumps({"slot":h["slot"],"id":h["id"],"title":h["title"],"sha256":digest(seq),"standard_news_seconds":meta[1]["duration"],"base":base,"spot_offset":spot,"regional_boundary":at,"reserve":3600-base,"dynamic_offset_delta":ensure_drift},ensure_ascii=False),flush=True)
assert r.api("/schedule")==w and set(map(r.event_key,r.events()))==set(map(r.event_key,events))
assert all(r.order(r.api("/playlists/"+str(pid)))==seq for pid,seq in actual.items())
assert all(r.order(r.api("/playlists/"+str(pid)))==seq for pid,seq in original.items())
print("THU_FRI_READ_ONLY_REGRESSION_PASS",json.dumps({"existing_saturday":14,"existing_sunday":7,"original_sources":len(original),"monday_preserved":565066,"app_titles":33,"special_unchanged":True,"schedule_and_events_unchanged":True,"no_station_writes":True}),flush=True)
