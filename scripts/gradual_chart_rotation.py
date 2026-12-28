"""Plan-only gradual chart-hit refresh for POWER RADIO.
This module does not perform I/O or change the station. Caller supplies metadata
from GET APIs. A plan must be independently revalidated before any later edit.
"""
import json
import re
import unicodedata
from collections import Counter
from datetime import date
from pathlib import Path

from scripts.christmas_music_filter import is_christmas_track

ROOT = Path(__file__).resolve().parents[1]
POLICY = json.loads((ROOT / "radio/gradual-chart-policy.json").read_text(encoding="utf-8"))
BAD = re.compile(r"schlager|karneval|volksmusik|ballermann|fasching|fastnacht|après|schnappi|crazy frog|chipmunks|karaoke|tribute|cover version|sped up|slowed|instrumental|\bremix\b|\blive\b|\bunplugged\b|extended version", re.I)
PARTY = re.compile(r"party|hardstyle|hardcore|techno|metal|trance|ballermann|club mix", re.I)
BLOCK = set(POLICY["blockedIds"])

def norm(s):
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", str(s or "").lower()).encode("ascii","ignore").decode())

def key(x):
    return norm(x.get("artist")), norm(x.get("title"))

def evidence():
    index = {}
    for h in POLICY["knownHits"] + POLICY["currentWeekly"]:
        assert isinstance(h["year"], int) and 1970 <= h["year"] <= date.today().year
        assert isinstance(h["rank"], int) and 1 <= h["rank"] <= 100
        assert h["source"] in ("https://www.offiziellecharts.de/charts/single-jahr/for-date-"+str(h["year"]), "https://www.offiziellecharts.de/charts/single")
        index.setdefault(key(h), h)
    for h in POLICY["currentWeekly"]:
        # Current chart evidence is retained separately from historic rank.
        index.setdefault(key(h), h)
    return index

HITS = evidence()
MELLOW = {norm(x) for x in POLICY["mellowAllowArtists"]}
PROTECTED = {(norm(a),norm(t)) for a,t in POLICY["protectedFamiliar"]}
REVIEWED = {(norm(a),norm(t)) for a,t in POLICY["reviewedReplace"]}
WEAK_VERSION = re.compile(r"\bremix\b|\(live|\[live|\blive at\b|\blive version\b|karaoke|tribute|cover version|sped up|slowed|schnappi|crazy frog|schlager|karneval|christmas|weihnacht",re.I)

def clean_new(x, mood):
    description = " ".join(str(x.get(k) or "") for k in ("artist","title","album","genre"))
    if (not isinstance(x.get("id"), int) or x["id"] in BLOCK or
        x.get("type") != "song" or x.get("private") is not False or
        x.get("own") is True or not isinstance(x.get("duration"), (int,float)) or
        not 120 <= x["duration"] <= 420 or not all(key(x)) or key(x) not in HITS or
        HITS[key(x)]["year"] < 1990 or BAD.search(description) or is_christmas_track(x)):
        return False
    if key(x) == (norm("Nina Chuba"),norm("Wildberry Lillet")):
        return False
    if mood == "mellow" and (norm(x["artist"]) not in MELLOW or PARTY.search(description)):
        return False
    return True

def candidates_from_metadata(rows, mood="general"):
    chosen = {}
    priority = {x:i for i,x in enumerate(POLICY["priorityVerifiedIds"])}
    for x in rows:
        if not clean_new(x,mood):
            continue
        k = key(x)
        pref = (priority.get(x["id"],9999), not bool(x.get("album")), not bool(x.get("genre")), x["id"])
        if k not in chosen or pref < chosen[k][0]:
            chosen[k] = (pref,x)
    return [v[1] for v in chosen.values()]

def certified_modern(x):
    return x.get("type")=="song" and key(x) in HITS and HITS[key(x)]["year"]>=1990

def eligible_old(x):
    # A track labelled song can still be an owned interview, jingle, or news item.
    return (x.get("type")=="song" and x.get("private") is False and x.get("own") is not True
            and isinstance(x.get("duration"),(int,float)) and key(x) not in HITS and key(x) not in PROTECTED
            and (key(x) in REVIEWED or WEAK_VERSION.search(' '.join(str(x.get(k) or '') for k in ('artist','title','album','genre'))) or is_christmas_track(x)))

def eligible_show(title):
    if title == "Rotation": return "general"
    if title.startswith("Der Morgen bei PowerRadio – "): return "general"
    if re.match(r"^Der Tag [–-] Stunde \d+ ",title): return "general"
    if title.startswith("Gemischt in die Nacht – Radiohits Stunde "): return "mellow"
    if title.startswith("POWER RADIO – Best of Music"): return "general"
    if title.startswith("POWER RADIO – Weekend Kickstart "): return "mellow"
    if title.startswith("POWER RADIO – Sunday Feeling "): return "mellow"
    return None

def plan(playlist, meta, pool, limit=4, used_keys=None):
    """Return original/new entry arrays and exact replacements; none on uncertainty."""
    mood = eligible_show(playlist.get("title",""))
    if mood is None or playlist.get("shuffled") is not False:
        return None
    ids = [e["track_id"] for e in playlist["entries"]]
    if not ids or any(t not in meta for t in ids):
        return None
    old = [meta[t] for t in ids]
    # Preserve all intro/jingle/news/owned tracks byte-for-byte at their old positions.
    existing = {key(x) for x in old}
    banned = set(used_keys or ()) | existing
    fresh = [x for x in candidates_from_metadata(pool,mood) if key(x) not in banned and x["id"] not in ids]
    # Existing verified modern hits remain untouched; lower-confidence songs may be
    # swapped progressively, not wholesale. Prefer the actual unmatched oldies.
    def old_priority(i):
        x=old[i]
        m=re.search(r"(19\d{2}|20\d{2})",str(x.get("release_year") or x.get("year") or ""))
        year=int(m.group()) if m else 0
        return (0 if WEAK_VERSION.search(" ".join(str(x.get(k) or "") for k in ("artist","title","genre"))) else 1,
                1 if 1970<=year<1990 else 0, i)
    positions=sorted((i for i,x in enumerate(old) if eligible_old(x)),key=old_priority)
    before=sum(certified_modern(x) for x in old)
    song_count=sum(x.get("type")=="song" and not x.get("own") for x in old)
    if not song_count or before/song_count >= POLICY["targetModernKnownShare"][1]:
        return None
    out=list(ids)
    changes=[]
    net=0
    decades=Counter((HITS[key(x)]["year"]//10)*10 for x in old if certified_modern(x))
    max_delta=POLICY["maxTrackDeltaSeconds"]
    max_net=POLICY["maxNetDeltaSeconds"]
    oldies_removed=0
    for i in positions:
        if len(changes)>=min(limit,POLICY["maxChangesPerPlaylist"]):break
        x=old[i]
        m=re.search(r"(19\d{2}|20\d{2})",str(x.get('release_year') or x.get('year') or ''))
        is_oldie=bool(m and int(m.group())<1990)
        if is_oldie and oldies_removed>=1:continue
        opts=[]
        for y in fresh:
            if key(y) in banned or any(z["new_id"]==y["id"] for z in changes):continue
            delta=y["duration"]-x["duration"]
            if abs(delta)>max_delta or abs(net+delta)>max_net:continue
            h=HITS[key(y)]
            d=(h["year"]//10)*10
            # Diversify chart decades, with current non-seasonal chart priority.
            weekly=any(key(q)==key(y) and 0 <= (date.today()-date.fromisoformat(q['checked'])).days <= 14 for q in POLICY["currentWeekly"])
            opts.append(((decades[d],abs(net+delta),not weekly,abs(delta),h["rank"],y["id"]),y,delta,h))
        if not opts:continue
        _,y,delta,h=min(opts,key=lambda o:o[0])
        out[i]=y["id"]
        banned.add(key(y))
        net+=delta
        oldies_removed+=is_oldie
        decades[(h["year"]//10)*10]+=1
        changes.append(dict(position=i,old_id=x["id"],old_artist=x.get("artist"),old_title=x.get("title"),
                            new_id=y["id"],new_artist=y.get("artist"),new_title=y.get("title"),
                            chart_year=h["year"],chart_rank=h["rank"],chart_source=h["source"],delta_seconds=delta))
    if len(changes)<POLICY["minChanges"]:
        return None
    # Never worsen a block already shorter than one hour; do not make a normal
    # currently >=3600s block shorter than its scheduled hour.
    old_duration=playlist.get("duration")
    # Multi-hour rotation or base never need a one-hour floor if already shorter.
    if not isinstance(old_duration,(int,float)) or (old_duration<3600 and net<0) or (old_duration>=3600 and old_duration+net<3600):
        return None
    changed_positions={c["position"] for c in changes}
    assert len(out)==len(ids) and all(ids[i]==out[i] for i in range(len(ids)) if i not in changed_positions)
    assert all(eligible_old(old[i]) for i in changed_positions)
    assert len({c["new_id"] for c in changes})==len(changes)
    assert abs(net)<=max_net
    return dict(playlist_id=playlist["id"],title=playlist["title"],mood=mood,entry_count=len(ids),
                song_count=song_count,certified_before=before,certified_after=before+len(changes),
                duration_before=old_duration,planned_duration_delta=net,changes=changes,
                old_entries=ids,planned_entries=out,plan_only=True)
