"""Maintain Dennis's private app teaser once per own-program hour.

Only station 1687; don't touch live relays, currently playing playlists,
expired seasonal events, or source tracks. Dry run by default.
"""
import datetime as dt, json, math, sys, time, urllib.request
from zoneinfo import ZoneInfo
import lokalnachrichten_slot as r
TID=20838651
TITLE="POWER RADIO App – Dein Lieblingsradio immer dabei"
BERLIN=ZoneInfo("Europe/Berlin")
APPLY="--apply" in sys.argv
r.DRY=True

def public_current():
    req=urllib.request.Request("https://api.laut.fm/station/powerradio",headers={"User-Agent":"POWER-RADIO hour planning"})
    with urllib.request.urlopen(req,timeout=10) as f: j=json.load(f)
    p=j.get("current_playlist") or {}
    assert type(p.get("id")) is int,"Current playlist not verified"
    return p["id"]

def expand(s):
    x=[s.get("base_playlist_id")]*168
    for e in s.get("entries",[]):
        for i in range(e["slot"],e["slot"]+int(e["duration"])):
            assert 0<=i<168
            x[i]=e["playlist_id"]
    return x

def protective(schedule, events):
    now=dt.datetime.now(BERLIN)
    hour=now.weekday()*24+now.hour
    ids={public_current(),schedule[hour]}
    if now.minute>=50: ids.add(schedule[(hour+1)%168])
    utc=now.astimezone(dt.timezone.utc)
    for e in events:
        start=r.event_when(e["start_at"])
        until=start+dt.timedelta(hours=int(e["duration"]))
        if start<=utc<until or utc<=start<=utc+dt.timedelta(minutes=10):
            ids.add(e["playlist_id"])
    return ids

def plan(seq, meta, spot, max_hours, long_recordings=False):
    """Align at complete song boundaries around :20 in each hour, not news."""
    seq=[x for x in seq if x!=TID]
    duration=sum(r.seconds(meta[x]) for x in seq)
    n=max_hours
    if long_recordings:
        n=max(max_hours,int((duration+2400)//3600))
    n=max(1,min(n,int((duration+2400)//3600)))
    if n==0: return None
    target_positions=[]
    candidates=[]
    elapsed=0
    for i, tid in enumerate(seq[:-1],1):
        m=meta[tid]; elapsed+=r.seconds(m)
        if m.get("type")=="song" or (m.get("type")=="moderation" and r.seconds(m)>=45):
            # No interruption: after a complete track, avoid immediately before news.
            if meta[seq[i]].get("type")!="news":
                candidates.append((elapsed,i))
    if not candidates: return None
    for k in range(n):
        target=1200+3600*k-spot*k
        options=[(t,i) for t,i in candidates if i not in target_positions and (not target_positions or i>target_positions[-1])]
        if not options: return None
        t,i=min(options,key=lambda row:abs(row[0]-target))
        if abs(t-target)>900: return None
        target_positions.append(i)
    desired=[]
    for i,tid in enumerate(seq,1):
        desired.append(tid)
        if i in target_positions: desired.append(TID)
    offsets=[];t=0
    for tid in desired:
        if tid==TID:
            offsets.append(round(t));t+=spot
        else:t+=r.seconds(meta[tid])
    assert [x for x in desired if x!=TID]==seq
    assert len(offsets)==n and all(abs(t-(1200+k*3600))<=900 for k,t in enumerate(offsets))
    return desired,offsets

# Keep exact Hauptstimme clones eligible and hold their verified positions.
NEW_VORMITTAG_TITLES={f"POWER RADIO – Der Vormittag – Hauptstimme – {day} – 2027" for day in ("Montag","Dienstag","Mittwoch","Donnerstag","Freitag","Samstag","Sonntag")}

DAILY_HOUR_TITLES={"POWER RADIO – Weekend Kickstart – 2027-01-02 – Stunde 1","POWER RADIO – Weekend Kickstart – 2027-01-02 – Stunde 2","POWER RADIO – Weekend Kickstart – 2027-01-02 – Stunde 3","POWER RADIO – Weekend Kickstart – 2027-01-02 – Stunde 4","POWER RADIO – Der Vormittag – Hauptstimme – Samstag – Stunde 1 – 2027-01-02","POWER RADIO – Der Vormittag – Hauptstimme – Samstag – Stunde 2 – 2027-01-02","POWER RADIO – Der Vormittag – Hauptstimme – Samstag – Stunde 3 – 2027-01-02","POWER RADIO – Der Vormittag – Hauptstimme – Samstag – Stunde 4 – 2027-01-02","POWER RADIO – Die Zeitreise – Samstag – Stunde 1","POWER RADIO – Die Zeitreise – Samstag – Stunde 2","POWER RADIO – Samstag – Stunde 1","POWER RADIO – Samstag – Stunde 2","POWER RADIO – Samstag – Stunde 3","POWER RADIO – Samstag – Stunde 4","POWER RADIO – Sonntag entspannt – 14 Uhr","POWER RADIO – Sonntag entspannt – 15 Uhr","POWER RADIO – Sonntag entspannt – 16 Uhr","POWER RADIO – Sonntag entspannt – 17 Uhr","POWER RADIO – Sonntag entspannt – 18 Uhr","POWER RADIO – Sonntag entspannt – 19 Uhr","POWER RADIO – Sonntag entspannt – 20 Uhr","POWER RADIO – Feierabend – Montag","POWER RADIO – Europa Hits – Donnerstag – 21 Uhr","POWER RADIO – Europa Hits – Donnerstag – 22 Uhr","POWER RADIO – Der Tag – Freitag – 12 Uhr","POWER RADIO – Der Tag – Freitag – 13 Uhr","POWER RADIO – Der Tag – Freitag – 14 Uhr","POWER RADIO – Der Tag – Freitag – 15 Uhr","POWER RADIO – Der Tag – Freitag – 16 Uhr","POWER RADIO – Der Tag – Freitag – 17 Uhr","POWER RADIO – Friday Night – Freitag – 20 Uhr","POWER RADIO – Friday Night – Freitag – 21 Uhr","POWER RADIO – Friday Night – Freitag – 22 Uhr","POWER RADIO – Midweek Mix – Mittwoch – 22 Uhr","POWER RADIO – Midweek Mix – Mittwoch – 23 Uhr","Gemischt in die Nacht – Donnerstag – 00 Uhr","Gemischt in die Nacht – Donnerstag – 01 Uhr","Gemischt in die Nacht – Donnerstag – 02 Uhr","Gemischt in die Nacht – Donnerstag – 03 Uhr","Gemischt in die Nacht – Donnerstag – 04 Uhr","Gemischt in die Nacht – Donnerstag – 05 Uhr"}

def valid_fixed_teasers(seq,meta,hours):
    offsets=[]
    t=0
    for tid in seq:
        if tid==TID: offsets.append(round(t))
        t+=r.seconds(meta[tid])
    return offsets if len(offsets)==hours and all(abs(x-(1200+k*3600))<=900 for k,x in enumerate(offsets)) else None

spot=r.track(TID)
assert spot.get("own") is True and spot.get("private") is True and spot.get("type")=="jingle" and spot.get("title")==TITLE and spot.get("duration")==24
weekly=r.api("/schedule"); events=r.events(); calendar=expand(weekly)
protected=protective(calendar,events)
hours={}
for i,pid in enumerate(calendar):
    if pid is None:continue
    count=1
    while i+count<len(calendar) and calendar[i+count]==pid and count<24:count+=1
    hours[pid]=max(hours.get(pid,0),count)
utc=dt.datetime.now(dt.timezone.utc)
for e in events:
    s=r.event_when(e["start_at"])
    if utc<=s<=utc+dt.timedelta(days=7):
        hours[e["playlist_id"]]=max(hours.get(e["playlist_id"],0),int(e["duration"]))
catalog={p["id"]:p for p in r.records(r.api("/playlists")) if isinstance(p.get("id"),int) and p.get("title")}
done=[]; skipped=[]
for pid,n in sorted(hours.items()):
    title=catalog.get(pid,{}).get("title","")
    # Keep all historical seasonal or archived editions unchanged, and let the
    # separate Alex-only Vormittag rebuild add the teaser to those new lists.
    if not title or any(x in title.lower() for x in ("archiv","silvester","weihnachten","jahresrückblick")):
        skipped.append((pid,"seasonal/or unknown"));continue
    if "vormittag" in title.lower() and "alex" not in title.lower() and title not in NEW_VORMITTAG_TITLES and title not in DAILY_HOUR_TITLES:
        skipped.append((pid,"Vormittag separate verified rebuild"));continue
    if pid in protected:
        skipped.append((pid,"protected current"));continue
    p=r.api("/playlists/"+str(pid))
    seq=r.order(p)
    if not seq:
        skipped.append((pid,"live/empty"));continue
    if p.get("shuffled") is not False:
        skipped.append((pid,"shuffle requires separate planning"));continue
    meta=r.tracks(list(dict.fromkeys(seq)))
    base=[t for t in seq if t!=TID]
    if not base:
        skipped.append((pid,"no programme"));continue
    fixed=valid_fixed_teasers(seq,meta,n) if title in NEW_VORMITTAG_TITLES or title in DAILY_HOUR_TITLES else None
    result=(seq,fixed) if fixed is not None else plan(seq,meta,24,n,long_recordings="live mitschnitte" in title.lower())
    if not result:
        skipped.append((pid,"no safe complete-track boundary"));continue
    desired,offset=result
    if APPLY and desired!=seq:
        # Re-read current, nominal and event protection immediately before every write.
        a=r.api("/schedule");es=r.events()
        if pid in protective(expand(a),es) or expand(a)!=calendar or set(map(r.event_key,es))!=set(map(r.event_key,events)):
            skipped.append((pid,"schedule/current changed; no write"));continue
        if r.order(r.api("/playlists/"+str(pid)))!=seq:
            skipped.append((pid,"playlist changed; no write"));continue
        r.DRY=False
        try:r.api("/playlists/"+str(pid),"PATCH",{"entries":desired})
        except Exception:
            # Never blindly retry a write; verify actual result.
            actual=r.order(r.api("/playlists/"+str(pid)))
            if actual!=desired: raise
        finally:r.DRY=True
        actual=r.order(r.api("/playlists/"+str(pid)))
        assert actual==desired, f"Playlist {pid} order changed unexpectedly; stop"
    done.append({"id":pid,"title":title,"count":len(offset),"offsets":offset,"change":desired!=seq})
    print("APP_HOUR",json.dumps(done[-1],ensure_ascii=False),flush=True)
assert r.api("/schedule")==weekly and set(map(r.event_key,r.events()))==set(map(r.event_key,events)),"Schedule changed concurrently"
print("APP_HOURLY_SUMMARY",json.dumps({"mode":"apply" if APPLY else "dry-run","ready":len(done),"skipped":skipped},ensure_ascii=False),flush=True)
