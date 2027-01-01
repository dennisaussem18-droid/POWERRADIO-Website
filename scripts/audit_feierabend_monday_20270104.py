"""Strict read-only Feierabend Monday 19:00 audit. No station writes."""
import datetime as dt, json, os, re, random, urllib.parse, urllib.request, concurrent.futures, collections, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import scripts.lokalnachrichten_slot as r
from scripts.gradual_chart_rotation import POLICY,HITS,key,BAD,is_christmas_track,PARTY
r.DRY=True
SRC=555466; NEWS=1;SPOT=20838651; SLOT=19;DATE=dt.date(2027,1,4)
TARGET="POWER RADIO – Feierabend – Montag"
BLOCK=set(POLICY["blockedIds"])|{17376917,10476130,19986501,4565146}
CUES=[
"Feierabend! Schön, dass du da bist. Ob du noch unterwegs bist, gerade die Schuhe ausziehst oder längst die Füße hochlegst: Jetzt lassen wir den Tag einfach ausklingen. Mit Power Radio und einem Mix, bei dem bestimmt etwas für dich dabei ist.",
"Kennst du das? Man kommt nach Hause, legt die Schlüssel irgendwo hin, und eine Stunde später weiß keiner mehr, wo sie liegen. Heute darf die To-do-Liste liegen bleiben. Mach's dir gemütlich, wir haben noch ein paar richtig gute Songs für dich.",
"Ein Lied kann einen manchmal sofort an einen ganz bestimmten Moment erinnern. Eine Autofahrt, einen Sommerabend oder einen Menschen. Genau dafür mag ich diesen Mix aus neuen und vertrauten Hits. Vielleicht ist dein eigener Soundtrack ja auch gleich dabei.",
"So langsam wird's richtig gemütlich. Egal, ob du jetzt kochst, noch eine Runde mit dem Hund gehst oder einfach mal nichts machst: Schön, dass du uns dabei laufen lässt. Wir bleiben bei guter Musik, hier auf Power Radio."
]
# Exact chart-evidenced songs selected by editorial judgement, no excessive dance or party programming.
ALLOW_ARTISTS={
"abba","hotchocolate","johnmiles","eltonjohnkikidee","queen","johnfarnham","whitneyhouston","madonna","beeg ees".replace(" ",""),"rickastley","starship","bangles","u2","arethafranklingeorgemichael","genesis","johnnyhatesjazz","black","depechemode","blondie","backstreetboys","liquido","tlc","jenniferlopez","shaniatwain","texas","cher","echt","sixpencenonethericher","lennykravitz","emilia","cassandra steenfeatadeltawil".replace(" ",""),"mandodiao","razorlight","silbermond","gossip","katyperry","peterfox","beyonce","thekillers","sportfreundestiller","ichich","amymacdonald","pink","kingsofleon","onerepublic","rag nboneman".replace(" ",""),"justintimberlake","justinbieber","markforster","lukasgraham","shawnmendes","coldplay","maxgiesinger","dnce","eff","glasperlenspiel","zaralarsson","thestrumbellas","wincentweiss","oliviadean","tempercity","ravynlenae","taylorswift","brunomars","harrystyles","teddyswims","arianagrande","sombr","as he".replace(" ","")}
BAD_TITLE={"music","bohemianrhapsody","withorwithoutyou","bad","sober","strongenough","myloveisyourlove"} # avoid overlong/too downbeat, not permanent blacklist
def ensure(c,m):r.ensure(c,m)
def active():
    req=urllib.request.Request("https://api.laut.fm/station/powerradio",headers={"Accept":"application/json","User-Agent":"POWER-RADIO hour planning"})
    with urllib.request.urlopen(req,timeout=15) as result:obj=json.load(result).get("current_playlist")
    ensure(isinstance(obj,dict) and type(obj.get("id")) is int,"Current playlist not verified")
    return obj["id"],obj.get("name")
def guard():
    now=dt.datetime.now(r.BERLIN)
    start=dt.datetime.combine(DATE,dt.time(19),r.BERLIN).astimezone(r.UTC)
    ensure(now.astimezone(r.UTC)<start-dt.timedelta(minutes=5) and now.date()>=dt.date(2027,1,1),"Wrong date or too near")
    weekly=r.api("/schedule");events=r.events()
    matches=[e for e in weekly["entries"] if e["slot"]<=SLOT<e["slot"]+int(e["duration"])]
    ensure(len(matches)==1 and matches[0]["playlist_id"]==SRC and matches[0]["slot"]==SLOT and int(matches[0]["duration"])==1,"Monday slot no longer exact external Afterwork source; do not overwrite")
    src=r.api("/playlists/"+str(SRC))
    ensure("afterwork" in src["title"].lower() and "live" in src["title"].lower(),"Unexpected original title")
    overlaps=[e for e in events if r.event_when(e["start_at"])<start+dt.timedelta(hours=1) and start<r.event_when(e["start_at"])+dt.timedelta(hours=int(e["duration"]))]
    ensure(not overlaps,"Dated event overlaps Monday target")
    current=active()
    ensure(current[0]!=SRC,"External source currently playing; do not change")
    targets={p["id"] for p in r.records(r.api("/playlists")) if p.get("title")==TARGET and type(p.get("id")) is int}
    ensure(len(targets)<=1,"Duplicate exact-title target playlists")
    if targets:
        pid=next(iter(targets))
        ensure(pid!=SRC and pid!=weekly.get("base_playlist_id") and all(e["playlist_id"]!=pid for e in weekly["entries"]) and all(e["playlist_id"]!=pid for e in events) and current[0]!=pid,"Exact-title target already used")
    print("SOURCE_GUARD",json.dumps({"time":now.isoformat(),"source_id":SRC,"source_title":src["title"],"weekly_match":matches[0],"target_date":str(DATE),"current":current,"target_ids":list(targets),"no_overlaps":True},ensure_ascii=False),flush=True)
    return weekly,events,src
def clean(x):
    k=key(x);d=" ".join(str(x.get(k2) or "") for k2 in ("artist","title","album","genre"))
    return (x.get("type")=="song" and x.get("own") is not True and x.get("private") is False
      and x.get("id") not in BLOCK and 145<=float(x.get("duration",0))<=360 and k in HITS
      and k[0] in ALLOW_ARTISTS and k[1] not in BAD_TITLE and not BAD.search(d) and not PARTY.search(d) and not is_christmas_track(x))
def query(item):
    k,h=item
    q=urllib.parse.urlencode(dict(artist=h["artist"],title=h["title"],type="song"))
    try:return [x for x in r.records(r.api("/tracks?"+q)) if isinstance(x.get("id"),int) and key(x)==k and clean(x)]
    except Exception as e:
        print("QUERY_FAILED",h["artist"],h["title"],type(e).__name__,flush=True);return []
def year(x):return HITS[key(x)]["year"]
def slim(x):
    h=HITS[key(x)]
    return dict(id=x["id"],artist=x["artist"],title=x["title"],duration=x["duration"],year=h["year"],rank=h["rank"],source=h["source"],type=x["type"])
def plan(pool,news,spot,cue_durations,target_min=3498,target_max=3510,seed=20270104):
    # A full-song boundary near 19:30 plus 90–102 sec reserve for a typical 109s bulletin.
    # No dated bulletin in the reusable weekly base.
    rng=random.Random(seed)
    old=[x for x in pool if year(x)<2000];new=[x for x in pool if year(x)>=2000]
    fixed=float(news["duration"])+float(spot["duration"])+sum(cue_durations)
    best=None
    for cnt in (16,15,17,14,18):
        for oldn in (cnt//2,(cnt+1)//2,max(5,cnt//2-1)):
            newn=cnt-oldn
            if len(old)<oldn or len(new)<newn:continue
            for z in range(4300):
                a=rng.sample(old,oldn);b=rng.sample(new,newn);chosen=a+b
                if len({key(x)[0] for x in chosen})!=len(chosen):continue
                decades=collections.Counter(year(x)//10*10 for x in chosen)
                if len(decades)<5 or decades.get(2020,0)<2 or decades.get(2010,0)<2:continue
                if not any(year(x)<1980 for x in chosen) or not any(1990<=year(x)<2000 for x in chosen):continue
                total=fixed+sum(float(x["duration"]) for x in chosen)
                if not target_min<=total<=target_max:continue
                # Alternate flexible 1–2-song older/newer blocks, no fanatical rigid alternation.
                rng.shuffle(a);rng.shuffle(b);mixed=[]
                first=b if rng.random()<.7 else a
                other=a if first is b else b
                while first or other:
                    for L in (first,other):
                        n=2 if len(L)>=2 and rng.random()<.35 else 1
                        mixed.extend([L.pop() for _ in range(min(n,len(L)))])
                if any(all((year(x)<2000)==(year(mixed[i])<2000) for x in mixed[i:i+5]) for i in range(len(mixed)-4)):continue
                # Cue 1 after news; cue 2 near 10–16min; cue3 after 30min; cue4 near 46–53.
                # Place only after full music boundaries, use negative cue placeholders.
                for gaps in [(3,9,13),(3,8,12),(4,9,13),(3,8,13),(4,9,12),(4,10,14)]:
                    if max(gaps)>=len(mixed):continue
                    seq=[NEWS,-1];durs={NEWS:float(news["duration"]),SPOT:float(spot["duration"])}
                    durs.update({x["id"]:float(x["duration"]) for x in mixed})
                    durs.update({-(i+1):float(v) for i,v in enumerate(cue_durations)})
                    for i,x in enumerate(mixed,1):
                        seq.append(x["id"])
                        if i in gaps:seq.append(-(gaps.index(i)+2))
                    # Spot near 20min, between songs and not immediately before moderation.
                    elapsed=0;positions=[]
                    songs={x["id"] for x in mixed}
                    for i,t in enumerate(seq[:-1],1):
                        elapsed+=durs[t]
                        if t in songs and seq[i] in songs and abs(elapsed-1200)<=220:positions.append((abs(elapsed-1200),i,elapsed))
                    if not positions:continue
                    _,j,spoff=min(positions)
                    seq.insert(j,SPOT)
                    elapsed=0;region=[]
                    for i,t in enumerate(seq[:-1],1):
                        elapsed+=durs[t]
                        if t in songs and seq[i] in songs and abs(elapsed-1800)<=100:region.append((abs(elapsed-1800),i,elapsed))
                    if not region:continue
                    _,ri,roff=min(region)
                    cue_starts={};elapsed=0
                    for t in seq:
                        if t<0:cue_starts[t]=elapsed
                        elapsed+=durs[t]
                    if not (550<=cue_starts[-2]<=1050 and 1920<=cue_starts[-3]<=2500 and 2700<=cue_starts[-4]<=3220):continue
                    score=(abs(roff-1800),abs(spoff-1200),abs(total-3506),abs(oldn-newn),-len(decades))
                    out=dict(sequence=seq,total=total,reserve=3600-total,spot_offset=spoff,regional_offset=roff,regional_index=ri,regional_previous=seq[ri-1],regional_next=seq[ri],cue_starts=cue_starts,old_count=oldn,new_count=newn,decades=dict(decades),songs=[slim(x) for x in mixed],hypothetical_cue_durations=cue_durations)
                    if best is None or score<best[0]:best=(score,out)
            if best and best[0][0]<=25:break
        if best and best[0][0]<=25:break
    return best[1] if best else None
def main():
    weekly,events,src=guard()
    meta=r.tracks([NEWS,SPOT])
    ensure(meta[NEWS]["type"]=="news" and meta[SPOT]["type"]=="jingle" and meta[SPOT]["own"] is True and meta[SPOT]["private"] is True,"News/spot classification mismatch")
    items=[(k,h) for k,h in HITS.items() if k[0] in ALLOW_ARTISTS and k[1] not in BAD_TITLE]
    candidates=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
        for rows in ex.map(query,items):candidates.extend(rows)
    ids=sorted({x["id"] for x in candidates});ensure(len(ids)>=24,"Catalog candidate pool too small")
    pool={}
    for x in r.tracks(ids).values():
        if not clean(x):continue
        k=key(x);best=pool.get(k)
        if not best or (not bool(x.get("album")),not bool(x.get("genre")),x["id"])<(not bool(best.get("album")),not bool(best.get("genre")),best["id"]):pool[k]=x
    rows=list(pool.values())
    print("FEIERABEND_POOL",json.dumps([slim(x) for x in rows],ensure_ascii=False),flush=True)
    # Independent hypothetical cue duration ranges allow a realistic plan before rendering.
    for d in ([13,13,12,12],[12,12,11,11],[15,15,14,14],[18,18,16,16]):
        out=plan(rows,meta[NEWS],meta[SPOT],d)
        if out:print("FEIERABEND_PLAN",json.dumps(dict(news_duration=meta[NEWS]["duration"],spot_duration=meta[SPOT]["duration"],**out),ensure_ascii=False),flush=True)
        else:print("NO_PLAN",d,flush=True)
    ensure(r.api("/schedule")==weekly and set(map(r.event_key,r.events()))==set(map(r.event_key,events)) and r.api("/playlists/"+str(SRC))==src,"Source or schedule changed concurrently")
    print("READ_ONLY_PASS no station writes",flush=True)
if __name__=="__main__":main()
