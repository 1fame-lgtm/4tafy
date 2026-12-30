"""Retrouver sur YouTube LE bon morceau correspondant à un titre Spotify.

Au lieu de prendre le 1er résultat de recherche, on récupère plusieurs candidats et on les note :
titre, artiste, durée (Spotify donne la durée exacte), chaîne officielle (« Artiste - Topic », VEVO),
et on pénalise les versions différentes (remix, live, reprise, sped up, karaoké…) sauf si le titre
Spotify en est une lui-même.
"""
import math
import re
import time
import unicodedata
import urllib.parse
from difflib import SequenceMatcher

try:
    import yt_dlp
except ImportError:
    yt_dlp = None

# mots qui signalent une AUTRE version que l'originale
VARIANTS = [
    "remix", "rmx", "live", "acoustic", "acoustique", "cover", "reprise", "karaoke", "instrumental",
    "sped up", "speed up", "spedup", "slowed", "nightcore", "8d", "reverb", "bass boosted", "boosted",
    "extended", "radio edit", "edit", "mashup", "piano", "guitar", "violin", "1 hour", "10 hours", "1h",
    "reaction", "tutorial", "lesson", "fan made", "fanmade", "tribute", "originally performed", "parody",
    "chipmunk", "lofi", "lo fi", "remastered", "remaster", "demo", "acapella", "a cappella", "concert",
    "version", "vip", "bootleg", "tiktok", "loop", "mix", "type beat", "clean", "dirty", "unplugged", "orchestral",
]
OK_WORDS = ["official audio", "audio officiel", "official music video", "official video", "clip officiel",
            "lyrics", "lyric video", "paroles", "visualizer", "audio"]

UNCERTAIN = 70  # en dessous de ce score, la correspondance est jugée douteuse


def norm(s):
    s = (s or "").replace("œ", "oe").replace("Œ", "oe").replace("æ", "ae").replace("Æ", "ae").replace("’", "'")
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    s = s.replace("&", " and ").replace("$", "s")
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def core_title(title):
    """« Titre (feat. X) - Remastered 2011 » → « titre »."""
    t = re.sub(r"[\(\[][^\)\]]*[\)\]]", " ", title or "")
    t = re.split(r"\s[-–—]\s", t)[0]
    t = re.split(r"\s(feat|ft|featuring)\.?\s", t, flags=re.I)[0]
    return norm(t) or norm(title)


def split_artists(artist):
    parts = re.split(r",|&|\bfeat\.?\b|\bft\.?\b|\bx\b|\bwith\b", artist or "", flags=re.I)
    return [norm(p) for p in parts if norm(p)]


def _contains_word(hay, phrase):
    return re.search(rf"(^| ){re.escape(phrase)}( |$)", hay) is not None


def score(cand, title, artist, duration):
    """Note un candidat (plus c'est haut, mieux c'est). Renvoie (score, écart de durée ou None)."""
    ct = norm(cand.get("title"))
    ch = norm(cand.get("channel") or cand.get("uploader"))
    full = norm(title)
    core = core_title(title)
    artists = split_artists(artist)
    main = artists[0] if artists else ""
    s = 0.0

    # 1) titre : tous les mots du titre doivent être présents
    words = core.split()
    found = sum(1 for w in words if _contains_word(ct, w))
    s += 45 * found / max(1, len(words))
    rest = ct
    for a in artists:
        rest = rest.replace(a, " ")
    s += 10 * SequenceMatcher(None, core, norm(rest)).ratio()

    # 2) artiste (dans le titre de la vidéo ou le nom de la chaîne)
    if main and (main in ct or main in ch):
        s += 20
    elif main:
        s -= 15
    if len(artists) > 1 and any(a in ct or a in ch for a in artists[1:]):
        s += 4

    # 3) chaîne officielle
    if ch.endswith(" topic") and main and main in ch:
        s += 18  # « Artiste - Topic » = audio officiel du label
    elif "vevo" in ch.replace(" ", "") or (main and ch == main):
        s += 8
    if any(w in ct for w in ("official audio", "audio officiel")):
        s += 5

    # 4) autres versions (remix, live, sped up…) : forte pénalité si absentes du titre Spotify
    for v in VARIANTS:
        if _contains_word(ct, v) and not _contains_word(full, v):
            s -= 30
            break

    # 5) durée : le critère le plus fiable
    diff = None
    d = cand.get("duration")
    if duration and d:
        diff = abs(float(d) - float(duration))
        if diff <= 2:
            s += 30
        elif diff <= 5:
            s += 22
        elif diff <= 10:
            s += 10
        elif diff <= 20:
            s -= 5
        elif diff <= 45:
            s -= 25
        else:
            s -= 50

    # 6) popularité (léger départage)
    views = cand.get("view_count") or 0
    s += min(6.0, math.log10(views + 1))
    return round(s, 1), diff


KEEP = 15 * 60       # secondes pendant lesquelles une recherche déjà faite n'est pas redemandée à YouTube
_seen = {}


class Blocked(Exception):
    """YouTube demande de ralentir (et l'appelant préfère chercher ailleurs plutôt qu'attendre)."""


def _flat(url, n, wait=True):
    from . import ytguard
    at, known = _seen.get(url, (0, None))
    if known and time.time() - at < KEEP:
        return [dict(c) for c in known]
    opts = {"quiet": True, "no_warnings": True, "extract_flat": "in_playlist", "playlistend": n,
            "skip_download": True, **ytguard.extra_opts()}
    while True:
        if not wait and ytguard.pause_left() > 0:
            raise Blocked()
        ytguard.gate()
        try:
            with yt_dlp.YoutubeDL(opts) as y:
                info = y.extract_info(url, download=False)
            ytguard.request_ok()
            break
        except Exception as e:
            if not ytguard.is_bot(e):
                raise
            ytguard.mark_blocked(e)      # on attend la fin de la pause (dans gate) puis on refait la même recherche
    out = []
    for e in (info or {}).get("entries") or []:
        if e and e.get("id"):
            out.append({"id": e["id"], "title": e.get("title") or "", "channel": e.get("channel") or e.get("uploader"),
                        "duration": e.get("duration"), "view_count": e.get("view_count"),
                        "url": f"https://www.youtube.com/watch?v={e['id']}"})
    _seen[url] = (time.time(), [dict(c) for c in out])
    if len(_seen) > 400:
        for u, _v in sorted(list(_seen.items()), key=lambda x: x[1][0])[:200]:
            _seen.pop(u, None)
    return out


def _details(cand, wait=True):
    """Complète un candidat YouTube Music (chaîne, durée) en lisant sa page."""
    from . import ytguard
    if not wait and ytguard.pause_left() > 0:
        raise Blocked()
    ytguard.gate()
    try:
        with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, "skip_download": True,
                               "extractor_args": ytguard.LIGHT, **ytguard.extra_opts()}) as y:
            ytguard.share_player(y)
            info = y.extract_info(cand["url"], download=False, process=False)
        cand.update(title=info.get("title") or cand["title"], channel=info.get("channel") or info.get("uploader"),
                    duration=info.get("duration"), view_count=info.get("view_count"))
    except Exception as e:
        if ytguard.is_bot(e):
            ytguard.mark_blocked(e)
    return cand


def _searches(title, artist, n, wait):
    """Les recherches sur YouTube, de la plus légère à la plus lourde. Une demande chacune, sauf les pages de YouTube
    Music (5 ou 6 demandes par page) : elles viennent en dernier, une par une."""
    main = (split_artists(artist) or [""])[0]
    yield _flat(f"ytsearch{n}:" + (f"{artist} - {title}" if artist else title), n, wait)
    # 2e recherche plus simple, puis YouTube Music (versions audio officielles)
    yield _flat(f"ytsearch{n}:{main} {core_title(title)} audio", n, wait)
    try:
        songs = _flat("https://music.youtube.com/search?q=" + urllib.parse.quote(f"{main} {title}") + "#songs", 3, wait)
    except Blocked:
        raise
    except Exception:
        return
    want = norm(core_title(title))
    for c in songs:
        if not c["title"] or _contains_word(norm(c["title"]), want):
            yield [c]


def _rank(title, artist, duration, n, wait, steps, stop=False):
    """Candidats triés, après `steps` recherches au plus (stop : dès qu'un candidat convient)."""
    if yt_dlp is None:
        raise RuntimeError("yt-dlp n'est pas installé")
    cands, ranked = {}, []
    for k, found in enumerate(_searches(title, artist, n, wait)):
        for c in found:
            if c["id"] not in cands:
                cands[c["id"]] = _details(c, wait) if k > 1 else c
        for c in cands.values():
            c["score"], c["diff"] = score(c, title, artist, duration)
        ranked = sorted(cands.values(), key=lambda c: c["score"], reverse=True)
        if k + 1 >= steps or (stop and fits(ranked)):
            break
    return ranked


def fits(ranked):
    """Le premier candidat convient-il, sans avoir à chercher plus loin ?"""
    return bool(ranked and ranked[0]["score"] >= UNCERTAIN and (ranked[0]["diff"] is None or ranked[0]["diff"] <= 6))


def find_candidates(title, artist, duration, deep=False, n=10, wait=True):
    """Liste de candidats triés du meilleur au moins bon, avec leur score."""
    return _rank(title, artist, duration, n, wait, 99 if deep else 1)


def best_match(title, artist, duration, wait=True, light=False):
    """Meilleur candidat + indicateur de confiance. Cherche plus loin seulement tant que rien ne convient.
    wait=False : lève Blocked au lieu d'attendre quand YouTube demande une pause. light : sans les recherches lourdes."""
    ranked = _rank(title, artist, duration, 10, wait, 2 if light else 99, stop=True)
    if not ranked:
        return None, False, []
    best = ranked[0]
    sure = best["score"] >= UNCERTAIN and (best["diff"] is None or best["diff"] <= 10)
    return best, sure, ranked
