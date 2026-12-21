"""MIXES — des playlists faites pour toi, renouvelées chaque jour, à partir de TA bibliothèque.

- Daily Mix 1 à 6 : chaque mix part d'un de tes artistes les plus écoutés et y ajoute les artistes qui vont avec
  (même son « feat. », mêmes playlists, écoutés les mêmes jours). Les mixes ne se partagent pas d'artiste.
- En boucle : ce que tu écoutes le plus depuis 30 jours (stats.json).
- Souvenirs : tes anciens favoris que tu n'as pas écoutés depuis un moment.
- Jamais écoutés : des sons de ta bibliothèque que tu n'as encore jamais lancés.

Rien n'est téléchargé. Le tirage dépend de la date : les mixes restent les mêmes toute la journée (gardés dans
mixes.json) et changent le lendemain, ou quand le nombre de sons de la bibliothèque change."""
import datetime
import json
import math
import random
from collections import Counter, defaultdict

from .config import DATA_DIR  # noqa: F401
from . import config as _config
from .widgets import artist_names


MAX_DAILY = 6
MIX_LEN = 50          # sons par Daily Mix
SPECIAL_LEN = 30      # sons par mix « Faits pour toi »
MIN_TRACKS = 15       # un Daily Mix a au moins ce nombre de sons
RECENT_DAYS = 30
# teintes des Daily Mix (une par mix, toujours la même pour le même numéro)
HUES = (352, 205, 145, 32, 270, 180)


def _days():
    try:
        d = json.loads((_config.PROFILE_DIR / "stats.json").read_text(encoding="utf-8")).get("days", {})
        return {k: v for k, v in d.items() if isinstance(v, dict)}
    except (OSError, ValueError, AttributeError):
        return {}


def _key(name):
    return " ".join(name.lower().split())


def _recent_seconds(days, today):
    """Secondes d'écoute de chaque son sur les 30 derniers jours."""
    since = (today - datetime.timedelta(days=RECENT_DAYS)).isoformat()
    out = Counter()
    for day, rec in days.items():
        if day >= since:
            out.update({k: v for k, v in rec.items() if isinstance(v, (int, float))})
    return out


def _weight(t, recent):
    """Ce que tu aimes un son : écoutes, like, écoute récente."""
    return 1.0 + 0.5 * (t.get("plays") or 0) + (4.0 if t.get("liked") else 0.0) + recent.get(t["id"], 0) / 120.0


def _interleave(picked, rng):
    """Mélange en évitant deux sons du même artiste à la suite (quand c'est possible)."""
    rng.shuffle(picked)
    out = []
    pool = list(picked)
    while pool:
        last = out[-1][0] if out else None
        i = next((k for k, (a, _t) in enumerate(pool) if a != last), 0)
        out.append(pool.pop(i))
    return [t for _a, t in out]


def _daily(tracks, playlists, days, recent, today):
    names = {}                                   # clé → nom affiché (la graphie la plus fréquente)
    by_artist = defaultdict(list)                # clé → sons où l'artiste apparaît
    spelled = defaultdict(Counter)
    for t in tracks:
        for i, n in enumerate(artist_names(t.get("artist"))):
            k = _key(n)
            spelled[k][n] += 1
            by_artist[k].append(t)
    for k, c in spelled.items():
        names[k] = c.most_common(1)[0][0]
    main_of = {t["id"]: _key((artist_names(t.get("artist")) or [""])[0]) for t in tracks}
    score = Counter()
    for t in tracks:
        k = main_of[t["id"]]
        if k:
            score[k] += _weight(t, recent)

    # proximité entre artistes
    aff = defaultdict(Counter)

    def link(a, b, w):
        if a and b and a != b:
            aff[a][b] += w
            aff[b][a] += w

    for t in tracks:                             # « A feat. B » : très proches
        ks = [_key(n) for n in artist_names(t.get("artist"))]
        for i in range(len(ks)):
            for j in range(i + 1, len(ks)):
                link(ks[i], ks[j], 3.0)
    by_id = {t["id"]: t for t in tracks}
    for pl in playlists:                         # dans les mêmes playlists
        c = Counter(main_of[i] for i in pl.get("tracks", []) if i in by_id and main_of.get(i))
        total = sum(c.values())
        top = c.most_common(15)
        for i in range(len(top)):
            for j in range(i + 1, len(top)):
                link(top[i][0], top[j][0], 10.0 * min(top[i][1], top[j][1]) / max(total, 1))
    for rec in days.values():                    # écoutés les mêmes jours
        c = Counter()
        for tid, s in rec.items():
            if tid in by_id and isinstance(s, (int, float)) and main_of.get(tid):
                c[main_of[tid]] += s
        top = [k for k, s in c.most_common(20) if s >= 60]
        for i in range(len(top)):
            for j in range(i + 1, len(top)):
                link(top[i], top[j], 0.3)

    used, mixes = set(), []
    for seed, _s in score.most_common():
        if len(mixes) >= MAX_DAILY:
            break
        if seed in used:
            continue
        used.add(seed)
        # on ajoute l'artiste le plus proche du groupe (proches des proches compris) jusqu'à ce que les autres
        # artistes pèsent assez à côté de l'artiste de départ
        members, others = [seed], 0
        covered = {t["id"] for t in by_artist[seed]}   # un « feat. » sur un son de l'artiste n'apporte rien de neuf
        while len(members) < 8 and not (others >= 20 and len(members) >= 3):
            near = Counter()
            for a in members:
                for b, w in aff[a].items():
                    if b not in used and b not in members:
                        near[b] += w * (1.0 if a == seed else 0.5)
            if not near:
                break
            other = near.most_common(1)[0][0]
            members.append(other)
            new = [t["id"] for t in by_artist[other] if t["id"] not in covered]
            covered.update(new)
            others += len(new)
        if len(by_artist[seed]) + others < MIN_TRACKS:
            continue
        used.update(members)
        n = len(mixes) + 1
        rng = random.Random(f"{today.isoformat()}-{n}-{seed}")
        # part de chaque artiste : racine du nombre de ses sons (l'artiste principal ne prend pas tout)
        seen, picked = set(), []
        sizes = {a: len(by_artist[a]) for a in members}
        root = sum(math.sqrt(s) for s in sizes.values()) or 1
        for a in members:
            quota = max(3, math.ceil(MIX_LEN * math.sqrt(sizes[a]) / root))
            pool = [t for t in by_artist[a] if t["id"] not in seen]
            # tirage pondéré sans remise : clé u^(1/poids) (les sons aimés sortent plus souvent)
            pool.sort(key=lambda t: rng.random() ** (1.0 / _weight(t, recent)), reverse=True)
            for t in pool[:quota]:
                seen.add(t["id"])
                picked.append((a, t))
        picked = picked[:MIX_LEN]
        face = max(by_artist[seed], key=lambda t: _weight(t, recent))
        per = Counter(a for a, _t in picked)            # artistes affichés : ceux qu'on entend le plus
        per[seed] += 1000
        shown = [names[a] for a, _c in per.most_common(3)]
        mixes.append({
            "key": f"daily{n}", "kind": "daily", "num": n, "name": f"Daily Mix {n}",
            "artists": shown, "more": len(per) > 3, "hue": HUES[(n - 1) % len(HUES)],
            "face": face["id"], "ids": [t["id"] for t in _interleave(picked, rng)],
        })
    return mixes


def _capped(tracks, n, per_artist=4):
    """Les n premiers sons, au plus per_artist par artiste (un seul artiste ne remplit pas tout le mix)."""
    seen, out = Counter(), []
    for t in tracks:
        a = _key((artist_names(t.get("artist")) or [""])[0])
        if seen[a] < per_artist:
            seen[a] += 1
            out.append(t)
            if len(out) >= n:
                break
    return out


def _specials(tracks, recent, today):
    rng = random.Random(f"{today.isoformat()}-faits-pour-toi")
    out = []
    loop = sorted([t for t in tracks if recent.get(t["id"], 0) >= 60], key=lambda t: recent[t["id"]], reverse=True)
    if len(loop) >= 8:
        out.append({"key": "repeat", "kind": "repeat", "name": "En boucle", "icon": "repeat", "hue": 330,
                    "desc": "Les sons que tu écoutes le plus en ce moment.",
                    "ids": [t["id"] for t in loop[:SPECIAL_LEN]]})
    old = [t for t in tracks if (t.get("plays") or 0) >= 2 and recent.get(t["id"], 0) < 30]
    old.sort(key=lambda t: rng.random() ** (1.0 / _weight(t, recent)), reverse=True)
    old = _capped(old, SPECIAL_LEN)
    if len(old) >= 8:
        out.append({"key": "rewind", "kind": "rewind", "name": "Souvenirs", "icon": "history", "hue": 28,
                    "desc": "Tes anciens favoris, que tu n'as pas écoutés depuis un moment.",
                    "ids": [t["id"] for t in old[:SPECIAL_LEN]]})
    fresh = [t for t in tracks if not t.get("plays")]
    rng.shuffle(fresh)
    fresh = _capped(fresh, SPECIAL_LEN)
    if len(fresh) >= 8:
        out.append({"key": "unplayed", "kind": "unplayed", "name": "Jamais écoutés", "icon": "sparkle", "hue": 190,
                    "desc": "Des sons de ta bibliothèque que tu n'as encore jamais lancés.",
                    "ids": [t["id"] for t in fresh[:SPECIAL_LEN]]})
    return out


def compute(lib, today=None):
    today = today or datetime.date.today()
    tracks = lib.all_tracks()
    days = _days()
    recent = _recent_seconds(days, today)
    return {"date": today.isoformat(), "n": len(tracks),
            "daily": _daily(tracks, lib.playlists, days, recent, today),
            "special": _specials(tracks, recent, today)}


_mem = {}


def get(lib):
    """Les mixes du jour : gardés toute la journée (même après un redémarrage), refaits le lendemain ou quand le
    nombre de sons change. Les sons supprimés entre-temps sont retirés."""
    today = datetime.date.today().isoformat()
    n = len(lib.all_tracks())
    data = _mem.get("data")
    if data is None:
        try:
            data = json.loads((_config.PROFILE_DIR / "mixes.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = None
    if not isinstance(data, dict) or data.get("date") != today or data.get("n") != n:
        data = compute(lib)
        try:
            (_config.PROFILE_DIR / "mixes.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass
    _mem["data"] = data
    for m in data["daily"] + data["special"]:
        m["ids"] = [i for i in m["ids"] if lib.get(i)]
    return data


def find(lib, key):
    data = get(lib)
    return next((m for m in data["daily"] + data["special"] if m["key"] == key), None)


def subtitle(mix):
    """« PNL, Werenoi, Lagui et plus » (Daily Mix) ou la description (autres mixes)."""
    if mix["kind"] != "daily":
        return mix["desc"]
    s = ", ".join(mix["artists"])
    return f"{s} et plus" if mix.get("more") else s


def description(mix):
    if mix["kind"] == "daily":
        return f"{subtitle(mix)}. Renouvelé chaque jour."
    return mix["desc"]
