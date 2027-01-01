"""POWER RADIO Sunday relaxed, metadata-only authenticated audit and plan. No writes."""
import ast, collections, concurrent.futures, datetime as dt, json, os, random, re, sys, urllib.parse, urllib.request
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import scripts.lokalnachrichten_slot as r
from scripts.gradual_chart_rotation import POLICY,HITS,key,BAD,is_christmas_track,PARTY
r.DRY=True
SRC=555406;NEWS=1;SPOT=20838651;SLOT=158;DATE=dt.date(2027,1,3)
TARGETS=[f"POWER RADIO – Sonntag entspannt – {hour:02d} Uhr" for hour in range(14,21)]
BLOCK=set(POLICY["blockedIds"])|{17376917,10476130,19986501,4565146}
CUES=[
"Schönen Sonntag! Ob du auf dem Sofa liegst, mit dem Hund draußen bist oder einfach mal deine Ruhe brauchst: Bei Power Radio heißt es jetzt Sonntag entspannt. Wir begleiten dich mit vertrauten Songs und neuen Lieblingshits.",
"Noch ein Kaffee? Oder die zweite Runde durchs Wohnzimmer? Lass dir Zeit! Heute geht alles ein bisschen gemütlicher. Und wenn dir ein Lied fehlt: Schick uns deinen Musikwunsch über die Power Radio App. Wir sammeln die Wünsche für die kommende Woche.",
"Manche Lieder brauchen nur ein paar Sekunden, und plötzlich ist man in Gedanken wieder ganz woanders. Genau diese kleinen Erinnerungen machen Musik so besonders. Hier ist Sonntag entspannt, mit vertrauten Klassikern und neuen Songs.",
"Schon wieder ein Stück Sonntag vorbei. Aber keine Eile! Mach dir den Nachmittag so, wie du ihn brauchst. Wenn du nächste Woche einen bestimmten Song bei uns hören möchtest, trag ihn einfach in die Wunschbox der Power Radio App ein.",
"Der Sonntag macht langsam Platz für den Abend. Vielleicht steht das Essen schon auf dem Tisch, vielleicht hörst du uns noch unterwegs. Wir bleiben bei diesem entspannten Mix, damit du das Wochenende ganz ohne Hektik ausklingen lassen kannst.",
"Kennst du das Gefühl, wenn ein Lied einfach genau im richtigen Moment läuft? Manchmal passt es zur Stimmung besser als jedes Wort. Wir machen weiter mit Songs zum Zurücklehnen. Deinen Wunsch für die kommende Woche kannst du in unserer App eintragen.",
"Eine Stunde Sonntag entspannt haben wir noch zusammen. Schön, dass du heute bei uns bist. Nimm dir noch diesen kleinen Moment für dich und deine Lieblingsmusik. Hier ist Power Radio. Wir wünschen dir einen richtig angenehmen Sonntagabend."
]
# Curated individual songs (chart-year evidence, not an asserted original release date).
# Historical chart facts checked 2027-01-01 on the official German year lists.
EXTRA = r"""
1979|1|Peter Maffay|So bist du
1979|4|Blondie|Heart Of Glass
1979|5|Art Garfunkel|Bright Eyes
1979|8|ABBA|Chiquitita
1979|14|Boney M.|El Lute
1979|19|Nick Straker Band|A Walk In The Park
1979|20|Promises|Baby It's You
1979|21|Clout|Save Me
1979|26|Chris Norman & Suzi Quatro|Stumblin' In
1979|28|Bee Gees|Too Much Heaven
1979|33|Frankie Miller|Darlin'
1979|35|Blondie|Sunday Girl
1979|37|Exile|Kiss You All Over
1979|42|Cliff Richard|We Don't Talk Anymore
1979|43|Supertramp|The Logical Song
1979|45|Dr. Hook|When You're In Love With A Beautiful Woman
1985|6|Tina Turner|We Don't Need Another Hero (Thunderdome)
1985|8|Tears For Fears|Shout
1985|14|USA For Africa|We Are The World
1985|16|Foreigner|I Want To Know What Love Is
1985|19|Ashford & Simpson|Solid
1985|21|Madonna|Into The Groove
1985|23|Simple Minds|Don't You (Forget About Me)
1985|24|David Bowie / Pat Metheny Group|This Is Not America
1985|26|Commodores|Nightshift
1985|28|Purple Schulz und Die Neue Heimat|Sehnsucht
1985|29|Depeche Mode|Shake The Disease
1985|30|Kate Bush|Running Up That Hill
1985|32|Kool & The Gang|Cherish
1985|34|Duran Duran|A View To A Kill
1985|39|Marillion|Kayleigh
1985|40|Madonna|Like A Virgin
1985|41|Philip Bailey with Phil Collins|Easy Lover
1985|43|Frankie Goes To Hollywood|The Power Of Love
1985|45|Eurythmics|There Must Be An Angel (Playing With My Heart)
1985|46|a-ha|Take On Me
1985|51|Billy Ocean|European Queen (No More Love On The Run)
1985|60|Bruce Springsteen|I'm On Fire
1995|3|Rednex|Wish You Were Here
1995|4|The Cranberries|Zombie
1995|6|Bryan Adams|Have You Ever Really Loved A Woman?
1995|7|Take That|Back For Good
1995|14|Edwyn Collins|A Girl Like You
1995|15|Die Fantastischen Vier|Sie ist weg
1995|20|Adiemus|Adiemus
1995|23|The Connells|'74-'75
1995|27|Andru Donalds|Mishale
1995|30|Michael Jackson|You Are Not Alone
1995|31|Diana King|Shy Guy
1995|32|East 17|Stay Another Day
1995|38|TLC|Waterfalls
1995|39|Caught In The Act|Love Is Everywhere
1995|43|The Kelly Family|An Angel
1995|48|Michael Jackson|Earth Song
1995|54|Simply Red|Fairground
2004|5|Max|Can't Wait Until Tonight
2004|8|Aventura|Obsesión
2004|11|Juli|Perfekte Welle
2004|13|Anastacia|Sick And Tired
2004|14|Michael Andrews feat. Gary Jules|Mad World
2004|15|Limp Bizkit|Behind Blue Eyes
2004|17|Anastacia|Left Outside Alone
2004|20|Britney Spears|Everytime
2004|21|Yvonne Catterfeld|Du hast mein Herz gebrochen
2004|22|Sarah Connor feat. Natural|Just One Last Dance
2004|23|Jamelia|Superstar
2004|26|Maroon 5|This Love
2004|28|Nelly Furtado|Powerless (Say What You Want)
2004|29|Natasha Bedingfield|These Words
2004|32|Baby Bash|Suga Suga
2004|37|Britney Spears|Toxic
2004|38|Silbermond|Symphonie
2004|39|Sarah Connor|Living To Love You
2004|42|Evanescence|My Immortal
2004|43|Blue|Breathe Easy
2004|44|Rosenstolz|Liebe ist alles
2004|46|Seal|Love's Divine
2004|56|Sarah Connor feat. Naturally 7|Music Is The Key
2004|59|Söhne Mannheims|Vielleicht
2004|63|Silbermond|Durch die Nacht
2012|3|Lykke Li|I Follow Rivers
2012|4|Gotye feat. Kimbra|Somebody That I Used To Know
2012|6|Carly Rae Jepsen|Call Me Maybe
2012|7|Rihanna|Diamonds
2012|11|Alex Clare|Too Close
2012|13|Of Monsters And Men|Little Talks
2012|16|Marteria / Yasha / Miss Platnum|Lila Wolken
2012|17|Adele|Skyfall
2012|19|Cro|Easy
2012|21|Lana Del Rey|Summertime Sadness
2012|25|Fun. feat. Janelle Monáe|We Are Young
2012|28|Christina Perri|Jar Of Hearts
2012|29|Triggerfinger|I Follow Rivers
2012|30|Maroon 5 feat. Wiz Khalifa|Payphone
2012|31|Robbie Williams|Candy
2012|33|Lana Del Rey|Video Games
2012|35|Cro|Du
2012|38|Emeli Sandé|Read All About It (Pt. III)
2012|41|Train|Drive By
2012|43|Lena|Stardust
2012|48|Alicia Keys|Girl On Fire
2012|49|Aura Dione feat. Rock Mafia|Friends
2012|54|Adele|Someone Like You
2012|55|Caligola|Forgive Forget
2023|1|Udo Lindenberg & Apache 207|Komet
2023|2|Miley Cyrus|Flowers
2023|14|Apache 207|Breaking Your Heart
2023|16|David Kushner|Daylight
2023|18|Taylor Swift|Anti-Hero
2023|19|Rema|Calm Down
2023|24|Raye feat. 070 Shake|Escapism.
2023|25|Harry Styles|As It Was
2023|33|Rosa Linn|Snap
2023|35|Ayliva|Weißes Haus
2023|38|P!nk|Trustfall
2023|42|Ayliva|In deinen Armen
2023|53|Tate McRae|Greedy
2023|56|Loreen|Tattoo
2023|60|Post Malone|Chemical
2023|68|Glass Animals|Heat Waves
2023|74|OneRepublic|I Ain't Worried
2023|82|SZA|Kill Bill
2023|87|Ed Sheeran|Shivers
2023|93|Billie Eilish|What Was I Made For?
"""
# Keep the already chart-verified Monday pool, but trim explicitly party-centric tracks for Sunday.
SKIP={"music","bohemianrhapsody","dancewithsomebody","cakebytheocean","cantstopthefeeling","heavycross","hotncold","pokerface","paparazzi","igottafeeling","nobrokeboys","evacuatethedancefloor","releasedme","hed..."}

def ensure(c,m):r.ensure(c,m)
def target_events(es):
    start=dt.datetime.combine(DATE,dt.time(14),r.BERLIN).astimezone(r.UTC)
    end=start+dt.timedelta(hours=7)
    return [e for e in es if r.event_when(e["start_at"])<end and start<r.event_when(e["start_at"])+dt.timedelta(hours=int(e["duration"]))]
def target_entries(weekly):
    return [e for e in weekly["entries"] if e["slot"]<SLOT+7 and SLOT<e["slot"]+int(e["duration"])]
def guard():
    weekly=r.api("/schedule");events=r.events();m=target_entries(weekly)
    ensure(len(m)==1 and m[0]["playlist_id"]==SRC and m[0]["slot"]==SLOT and int(m[0]["duration"])==7,"Sunday slot no longer exact Live Mitschnitte 14-21")
    src=r.api("/playlists/"+str(SRC))
    ensure(src["title"]=="Live Mitschnitte" and len(r.order(src))>=1,"Sunday source title/content changed")
    overlaps=target_events(events)
    ensure(not overlaps,"Dated event overlaps Sunday 14-21; stop")
    cat=r.api("/playlists")
    targets={name:sorted({p["id"] for p in r.records(cat) if p.get("title")==name and type(p.get("id")) is int}) for name in TARGETS}
    ensure(all(len(ids)<=1 for ids in targets.values()),"Duplicate exact target title")
    ids=set(v for a in targets.values() for v in a)
    ensure(all(e["playlist_id"] not in ids for e in weekly["entries"]) and all(e["playlist_id"] not in ids for e in events) and weekly.get("base_playlist_id") not in ids,"Target already bound; exact read-only audit must hold")
    print("SUNDAY_SOURCE_GUARD",json.dumps({"time":dt.datetime.now(r.BERLIN).isoformat(),"source_id":SRC,"source_title":src["title"],"source_entries":len(r.order(src)),"weekly_match":m[0],"target_date":str(DATE),"target_ids":targets,"overlap_count":len(overlaps),"source_used_elsewhere":[e for e in weekly["entries"] if e["playlist_id"]==SRC and e not in m]},ensure_ascii=False),flush=True)
    return weekly,events,src,targets
def clean(x,evidence):
    k=key(x);d=" ".join(str(x.get(k2) or "") for k2 in ("artist","title","album","genre"))
    return (x.get("type")=="song" and x.get("own") is not True and x.get("private") is False
      and x.get("id") not in BLOCK and 145<=float(x.get("duration",0))<=360 and k in evidence
      and k[1] not in SKIP and not BAD.search(d) and not PARTY.search(d) and not is_christmas_track(x))
def read_evidence():
    # The earlier Monday audit records the exact chart source and exact catalog ID.
    q=json.loads((Path(__file__).resolve().parents[1]/"radio/feierabend-monday-audit-20270104.json").read_text(encoding="utf-8"))
    rows=q["catalog_pool"];evidence={}
    for x in rows:
        k=key(x)
        if k[1] not in SKIP: evidence[k]=dict(artist=x["artist"],title=x["title"],year=x["year"],rank=x["rank"],source=x["source"])
    for line in EXTRA.strip().splitlines():
        y,rank,a,t=line.split("|"); y=int(y); h=dict(artist=a,title=t,year=y,rank=int(rank),source=f"https://www.offiziellecharts.de/charts/single-jahr/for-date-{y}")
        evidence.setdefault(key(h),h)
    return rows,evidence
def query(h,evidence):
    q=urllib.parse.urlencode(dict(artist=h["artist"],title=h["title"],type="song"));k=key(h)
    try:return [x for x in r.records(r.api("/tracks?"+q)) if isinstance(x.get("id"),int) and key(x)==k and clean(x,evidence)]
    except Exception as e:
        print("QUERY_FAILED",h["artist"],h["title"],type(e).__name__,flush=True);return []
def slim(x,evidence):
    h=evidence[key(x)]
    return dict(id=x["id"],artist=x["artist"],title=x["title"],duration=x["duration"],year=h["year"],year_kind="documented chart year; not claimed release year",rank=h["rank"],source=h["source"],type=x["type"])
def catalog():
    old,evidence=read_evidence()
    rows=[x for x in r.tracks([x["id"] for x in old]).values() if clean(x,evidence)]
    missing=[v for k,v in evidence.items() if k not in {key(x) for x in rows}]
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
        for hits in ex.map(lambda h:query(h,evidence),missing):rows.extend(hits)
    ids=sorted({x["id"] for x in rows})
    pool={}
    for x in r.tracks(ids).values():
        if not clean(x,evidence):continue
        k=key(x);old=pool.get(k)
        if old is None or (not bool(x.get("album")),not bool(x.get("genre")),x["id"])<(not bool(old.get("album")),not bool(old.get("genre")),old["id"]):pool[k]=x
    out=[slim(x,evidence) for x in pool.values()]
    print("SUNDAY_POOL",json.dumps(out,ensure_ascii=False),flush=True)
    print("SUNDAY_POOL_COUNTS",json.dumps(dict(total=len(out),old=sum(x["year"]<2000 for x in out),new=sum(x["year"]>=2000 for x in out),decades=dict(collections.Counter((x["year"]//10)*10 for x in out))),ensure_ascii=False),flush=True)
    return out
def pure_app_plan(seq,meta,spot):
    tree=ast.parse(Path(__file__).with_name("app_teaser_hourly.py").read_text(encoding="utf-8"))
    fn=next(x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name=="plan")
    ns={"r":r,"TID":SPOT};exec(compile(ast.Module(body=[fn],type_ignores=[]),"pure_app_plan","exec"),ns)
    return ns["plan"](seq,meta,float(spot["duration"]),1)
def plan_hour(pool,news,spot,cue,slot,seed,previous=()):
    rng=random.Random(seed)
    old=[x for x in pool if x["year"]<2000];new=[x for x in pool if x["year"]>=2000]
    fixed=float(news["duration"])+float(spot["duration"])+float(cue)
    best=None
    for cnt in (15,16,14,17,13,18):
        for oldn in (cnt//2,(cnt+1)//2,max(5,cnt//2-1)):
            newn=cnt-oldn
            if len(old)<oldn or len(new)<newn:continue
            for z in range(8500):
                a=rng.sample(old,oldn);b=rng.sample(new,newn);chosen=a+b
                total=fixed+sum(float(x["duration"]) for x in chosen)
                if not 3491<=total<=3510:continue
                if len({key(x)[0] for x in chosen})!=len(chosen):continue
                decades=collections.Counter((x["year"]//10)*10 for x in chosen)
                if len(decades)<5 or decades.get(2020,0)<1 or decades.get(2010,0)<1 or decades.get(1990,0)<1:continue
                rng.shuffle(a);rng.shuffle(b);mixed=[]
                first=b if rng.random()<.5 else a;other=a if first is b else b
                while first or other:
                    for L in (first,other):
                        n=2 if len(L)>=2 and rng.random()<.35 else 1
                        mixed.extend([L.pop() for _ in range(min(n,len(L)))])
                if any(all((x["year"]<2000)==(mixed[i]["year"]<2000) for x in mixed[i:i+5]) for i in range(len(mixed)-4)):continue
                if set(key(x)[0] for x in mixed[:2])&set(previous):continue
                cid=-slot
                seq=[NEWS,cid]+[x["id"] for x in mixed];meta={x["id"]:x for x in mixed}
                meta.update({NEWS:news,SPOT:spot,cid:dict(duration=cue,type="moderation")})
                # Pure station teaser algorithm chooses nearest complete-track boundary.
                des,offsets=pure_app_plan(seq,meta,spot)
                if len(offsets)!=1 or abs(offsets[0]-1200)>180:continue
                j=des.index(SPOT)
                if j<3 or j+1>=len(des) or meta[des[j-1]]["type"]!="song" or meta[des[j+1]]["type"]!="song":continue
                try:desired,roff,tot,ri=r.insert(des,meta,-999999,109)
                except RuntimeError:continue
                if abs(roff-1800)>100 or meta[des[ri-1]]["type"]!="song" or meta[des[ri]]["type"]!="song":continue
                score=(abs(roff-1800),abs(offsets[0]-1200),abs(total-3500),abs(oldn-newn),-len(decades))
                p=dict(hour=slot,title=TARGETS[slot-14],sequence=des,base_duration=total,reserve=3600-total,spot_offset=offsets[0],regional_offset=roff,regional_index=ri,regional_previous=des[ri-1],regional_next=des[ri],old_count=oldn,new_count=newn,decades=dict(decades),songs=mixed,hypothetical_cue_duration=cue)
                if best is None or score<best[0]:best=(score,p)
                if best and best[0][0]<=25 and best[0][1]<=60:break
            if best and best[0][0]<=25:break
        if best and best[0][0]<=25:break
    return best[1] if best else None
def plan_all(pool,news,spot,cuedurs):
    for seed in range(12):
        remain=list(pool);out=[];previous=[]
        for hour,cue in zip(range(14,21),cuedurs):
            p=plan_hour(remain,news,spot,cue,hour,20270103+seed*1000+hour,previous)
            if p is None:break
            out.append(p);used={x["id"] for x in p["songs"]}
            remain=[x for x in remain if x["id"] not in used]
            previous=[key(x)[0] for x in p["songs"][-2:]]
        if len(out)==7:return out
    return None
def main():
    weekly,events,src,targets=guard()
    meta=r.tracks([NEWS,SPOT])
    ensure(meta[NEWS]["type"]=="news" and meta[SPOT]["type"]=="jingle" and meta[SPOT]["own"] is True and meta[SPOT]["private"] is True,"News/spot identity mismatch")
    print("SUNDAY_NEWS_SPOT",json.dumps({"news":{x:meta[NEWS].get(x) for x in ("id","title","duration","type")},"spot":{x:meta[SPOT].get(x) for x in ("id","title","duration","type","private","own")}},ensure_ascii=False),flush=True)
    pool=catalog()
    ensure(len(pool)>=98,"Catalog pool too small for seven distinct hours")
    p=plan_all(pool,meta[NEWS],meta[SPOT],[15,17,14,16,16,19,15])
    ensure(p is not None,"No safe seven-hour plan with estimated cues; retain verified pool for exact measured-duration pass")
    assert len({x["id"] for h in p for x in h["songs"]})==sum(len(h["songs"]) for h in p)
    print("SUNDAY_HYPOTHETICAL_PLANS",json.dumps(p,ensure_ascii=False),flush=True)
    print("SUNDAY_CUES",json.dumps([{"hour":14+i,"canonical":x,"spoken_input":x.replace("Power Radio","Power Reidio")} for i,x in enumerate(CUES)],ensure_ascii=False),flush=True)
    now_w=r.api("/schedule");now_es=r.events()
    ensure(target_entries(now_w)==target_entries(weekly) and target_events(now_es)==target_events(events) and r.api("/playlists/"+str(SRC))==src,"Sunday source/target changed concurrently")
    print("SUNDAY_READ_ONLY_PASS no station writes",flush=True)
if __name__=="__main__":main()
