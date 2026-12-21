"""Paroles pour le mode Karaoké : LRCLIB (synchronisées, base libre et ouverte), sinon Genius (texte seul).

- récupère les paroles du titre (cache : ~/4tafy/lyrics/<id>.json) : titre nettoyé (« (Studio) », « - Ultra
  Slowed »…), plusieurs recherches LRCLIB de plus en plus larges (toujours le même son et le même artiste), puis
  Genius ; une version Studio reprend les paroles de son original ;
- découpe chaque ligne en MOTS avec leur moment : exact si les paroles sont au format LRC « enrichi »
  (<mm:ss.xx> devant chaque mot), sinon estimé (répartition selon la longueur des mots, sans déborder sur les
  silences entre deux phrases) ;
- version accélérée / ralentie (sped up, slowed, nightcore…) : les temps sont mis à l'échelle de la durée du son ;
- ajoute des lignes « • • • » pendant les longues pauses instrumentales (et l'intro).
"""
import json
import re
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from difflib import SequenceMatcher
from html.parser import HTMLParser

from .config import DATA_DIR

CACHE_DIR = DATA_DIR / "lyrics"
UA = "4tafy/1.0 (lecteur de musique open source)"
BROWSER = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 "
           "Safari/537.36")   # Genius refuse les clients qui ne ressemblent pas à un navigateur
SPEED_WORDS = re.compile(r"sped\s*up|speed\s*up|spedup|slowed|nightcore|daycore|\bslow\b|\bfast\b", re.I)
_STAMP = re.compile(r"\[(\d+):(\d+(?:[.:]\d+)?)\]")
_WORD = re.compile(r"<(\d+):(\d+(?:[.:]\d+)?)>")
DOTS = "•  •  •"


class Line:
    __slots__ = ("start", "end", "text", "words", "dots")

    def __init__(self, start, end, text, words, dots=False):
        self.start, self.end, self.text, self.words, self.dots = start, end, text, words, dots

    def __repr__(self):
        return f"Line({self.start:.2f}-{self.end:.2f} {self.text!r})"


# --------------------------------------------------------------------------- récupération
_PAREN = re.compile(r"\s*[\(\[][^\)\]]*(feat|ft\.|remaster|version|edit|mix|live|official|audio|video|lyrics|sped|"
                    r"speed|slowed|nightcore|reverb|8d|bass|boost|studio|visuali[sz]er|clip|clean|explicit)"
                    r"[^\)\]]*[\)\]]", re.I)
_TAIL = re.compile(r"\s[-–|]\s(?:\d{4}\s)?(?:[a-z]+\s)?(remaster|live|version|edit|sped|speed|slowed|nightcore|reverb|"
                   r"super|ultra|8d|bass)", re.I)
_ARTIST_SPLIT = re.compile(r",|&| feat\.? | ft\.? | x | with ", re.I)


def clean(title):
    """« J'suis QLF (8D 21 %) (Studio) », « FUNK OSCURO - Ultra Slowed », « Titre feat. X » → le vrai titre."""
    t = _PAREN.sub("", title or "")
    t = _TAIL.split(t)[0]
    t = re.sub(r"^\s*song\s*:\s*-?\s*", "", t, flags=re.I)          # « Song: -Overlook »
    t = re.split(r"\s(?:feat|ft|featuring)\.?\s", t, flags=re.I)[0]  # « Titre feat. X » sans parenthèses
    return t.strip(" -–|") or (title or "").strip()


def _n(s):
    """Comparaison souple : sans accents, sans ponctuation, en minuscules."""
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def _same_title(a, b):
    """Même titre (à la ponctuation / aux accents près) ; « pursuit » ≠ « Pursuit of Infinity »."""
    a, b = _n(clean(a)), _n(clean(b))
    if not (a and b):
        return False
    short, long_ = sorted((a, b), key=len)
    return a == b or SequenceMatcher(None, a, b).ratio() >= 0.82 or \
        (len(short) >= 4 and short in long_ and len(short) >= 0.6 * len(long_))


# mots trop courants dans les noms d'artistes pour prouver que c'est le même (« MC X » ≠ « MC Y »)
_WEAK = {"mc", "dj", "lil", "the", "los", "las", "les", "del", "and", "big", "young", "yung", "feat", "ft", "official",
         "music", "band", "crew", "gang", "fra", "remix"}


def _same_artist(ours, theirs):
    """Un de nos artistes se retrouve dans le leur (« LGZ_03 » ≈ « LGZ (FRA) », « h6itam » dans « h6itam & X »),
    sans se contenter d'un mot banal comme « MC » ou « DJ »."""
    theirs = _n(theirs)
    their_words = {w for w in theirs.split() if len(w) >= 3 and w not in _WEAK}
    for a in ours:
        a = _n(a)
        if not a:
            continue
        if (len(a) >= 3 and a in theirs) or (len(theirs) >= 3 and theirs in a):
            return True
        if {w for w in a.split() if len(w) >= 3 and w not in _WEAK} & their_words:
            return True
    return False


def _get_json(url, ua=UA):
    req = urllib.request.Request(url, headers={"User-Agent": ua})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))


def _good(d):
    text = (d or {}).get("syncedLyrics") or (d or {}).get("plainLyrics") or ""
    return bool(d) and (d.get("instrumental") or (len(text) > 80 and len(text.splitlines()) >= 4))


def _lrclib(artists, title, duration, speed, errors):
    """LRCLIB : recherche exacte, puis de plus en plus large (sans jamais garder un autre son)."""
    main, name = artists[0] if artists else "", clean(title)
    cands = []

    def ask(path, params):
        try:
            r = _get_json(f"https://lrclib.net/api/{path}?" + urllib.parse.urlencode(params))
            cands.extend(r if isinstance(r, list) else [r])
        except urllib.error.HTTPError as e:
            if e.code != 404:   # 404 = LRCLIB n'a pas ce titre exact
                errors.append(e)
        except Exception as e:
            errors.append(e)

    def best():
        ok = [d for d in cands if _good(d) and _same_title(d.get("trackName", ""), name)
              and (not artists or _same_artist(artists, d.get("artistName", "")))]
        ref = 0 if speed else (duration or 0)
        ok.sort(key=lambda d: (not d.get("syncedLyrics") and not d.get("instrumental"),
                               abs((d.get("duration") or 0) - ref) if ref else 0))
        return ok[0] if ok else None

    q = {"artist_name": main, "track_name": name}
    if duration and not speed:
        q["duration"] = int(round(duration))
    ask("get", q)
    ask("search", {"track_name": name, "artist_name": main})
    b = best()
    if b and (b.get("syncedLyrics") or b.get("instrumental")):
        return b
    ask("search", {"q": f"{main} {name}"})
    b = best()
    if b and (b.get("syncedLyrics") or b.get("instrumental")):
        return b
    ask("search", {"q": name})              # titre seul : l'artiste doit quand même correspondre (voir best)
    return best()


class _GeniusLyrics(HTMLParser):
    """Texte des blocs de paroles d'une page Genius (les blocs peuvent contenir d'autres balises)."""

    def __init__(self):
        super().__init__()
        self.depth, self.skip, self.out = 0, 0, []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if self.depth:
            if tag == "div":
                self.depth += 1
                if a.get("data-exclude-from-selection") == "true" and not self.skip:
                    self.skip = self.depth
            elif tag == "br":
                self.out.append("\n")
        elif tag == "div" and a.get("data-lyrics-container") == "true":
            self.depth = 1
            if self.out:
                self.out.append("\n")

    def handle_startendtag(self, tag, attrs):
        if self.depth and tag == "br":
            self.out.append("\n")

    def handle_endtag(self, tag):
        if self.depth and tag == "div":
            if self.skip == self.depth:
                self.skip = 0
            self.depth -= 1

    def handle_data(self, data):
        if self.depth and not self.skip:
            self.out.append(data)


def _genius(artists, title):
    """Genius (paroles non synchronisées) : très complet, y compris rap français et funk brésilien."""
    name = clean(title)
    q = f"{artists[0] if artists else ''} {name}".strip()
    r = _get_json("https://genius.com/api/search/song?" + urllib.parse.urlencode({"q": q, "per_page": 5}), BROWSER)
    hits = [h["result"] for sec in r.get("response", {}).get("sections", []) for h in sec.get("hits", [])]
    hit = next((h for h in hits if _same_title(h.get("title", ""), name)
                and (not artists or _same_artist(artists, h.get("artist_names") or
                                                 (h.get("primary_artist") or {}).get("name", "")))), None)
    if not hit:
        return None
    req = urllib.request.Request(hit["url"], headers={"User-Agent": BROWSER})
    with urllib.request.urlopen(req, timeout=15) as resp:
        page = resp.read().decode("utf-8", "replace")
    p = _GeniusLyrics()
    p.feed(page)
    lines = [ln.strip() for ln in "".join(p.out).splitlines()]
    lines = [ln for ln in lines if ln and not (ln.startswith("[") and ln.endswith("]"))]   # [Refrain], [Intro]…
    if not lines:
        if re.search(r"This song is an instrumental", page, re.I):
            return {"instrumental": True, "source": "genius", "trackName": hit.get("title", ""),
                    "artistName": hit.get("artist_names", "")}
        return None
    return {"plainLyrics": "\n".join(lines), "source": "genius", "trackName": hit.get("title", ""),
            "artistName": hit.get("artist_names", ""), "url": hit["url"]}


def fetch(artist, title, duration, strict=False):
    """Meilleures paroles trouvées : LRCLIB (synchronisées, plusieurs recherches de plus en plus larges), sinon
    Genius (texte seul). strict : si aucun service n'a pu être joint, lève l'erreur (au lieu de « pas de paroles »)."""
    artists = [a.strip() for a in _ARTIST_SPLIT.split(artist or "") if a.strip()]
    speed = bool(SPEED_WORDS.search(title or ""))
    errors = []
    found = _lrclib(artists, title, duration, speed, errors)
    if found and (found.get("syncedLyrics") or found.get("instrumental")):
        return found
    genius_error = None
    try:
        g = _genius(artists, title)
    except Exception as e:
        genius_error = e
        g = None
    if found:                                   # texte LRCLIB : gardé, sauf si Genius en a nettement plus
        if g and len(g.get("plainLyrics", "")) > 1.5 * len(found.get("plainLyrics", "")):
            return g
        return found
    if g:
        return g
    # rien trouvé, mais un service n'a pas répondu : ce n'est pas « pas de paroles » (on réessaiera plus tard)
    if strict and (genius_error is not None or len(errors) >= 3):
        raise genius_error or errors[-1]
    return None


def _from_original(track, lib):
    """Version Studio (8D, slowed…) d'un son de la bibliothèque : on reprend les paroles de l'original
    (les temps sont mis à l'échelle de la durée)."""
    if lib is None or not (track.get("source") == "studio" or "studio" in (track.get("title") or "").lower()):
        return None
    name = _n(clean(track.get("title")))
    artists = [a.strip() for a in _ARTIST_SPLIT.split(track.get("artist") or "") if a.strip()]
    for t in lib.all_tracks():
        if t["id"] == track["id"] or t.get("source") == "studio" or _n(clean(t.get("title"))) != name:
            continue
        if artists and not _same_artist(artists, t.get("artist") or ""):
            continue
        f = CACHE_DIR / f"{t['id']}.json"
        if f.exists():
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
            except ValueError:
                continue
            if d.get("syncedLyrics") or d.get("plainLyrics") or d.get("instrumental"):
                d = dict(d)
                d.pop("_offset", None)
                d["_rescale"] = True
                d["duration"] = d.get("duration") or t.get("duration") or 0
                d["_from"] = t["id"]
                return d
    return None


def load(track, force=False, strict=False, lib=None):
    """Paroles du titre (cache, sinon internet). Renvoie {} si rien. Appelé dans un thread.
    lib : la bibliothèque, pour reprendre les paroles de l'original d'une version Studio.
    strict : erreur réseau levée (voir fetch)."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    f = CACHE_DIR / f"{track['id']}.json"
    if f.exists() and not force:
        try:
            return json.loads(f.read_text(encoding="utf-8"))
        except ValueError:
            pass
    d = None if force else _from_original(track, lib)
    if not d:
        q = track.get("query") or {}
        d = fetch(q.get("artist") or track["artist"], q.get("title") or track["title"], track.get("duration"),
                  strict) or {}
    if d.get("syncedLyrics") or d.get("plainLyrics") or d.get("instrumental"):
        f.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    return d


# --------------------------------------------------------------------------- analyse
def _secs(m, s):
    return int(m) * 60 + float(s.replace(":", "."))


def _split_words(text):
    """« Je t'aime  fort » → ["Je ", "t'aime ", "fort"] (l'espace reste collé au mot)."""
    return re.findall(r"\S+\s*", text)


def _estimate(text):
    """Durée chantée probable d'une ligne (s), d'après sa longueur."""
    return 0.45 + 0.085 * len(text)


def parse(lrc, track_duration=0, lyrics_duration=0, title="", rescale=False):
    """Texte LRC → liste de Line avec les mots minutés. rescale : paroles reprises d'un original (version Studio) :
    les temps suivent la durée du son, comme pour un titre « slowed / sped up »."""
    raw = []
    for row in (lrc or "").splitlines():
        stamps = _STAMP.findall(row)
        if not stamps:
            continue
        body = _STAMP.sub("", row)
        for m, s in stamps:
            raw.append((_secs(m, s), body))
    raw.sort(key=lambda x: x[0])
    scale = 1.0
    if track_duration and lyrics_duration and (rescale or SPEED_WORDS.search(title or "")):
        r = track_duration / lyrics_duration
        if 0.5 < r < 1.9 and abs(r - 1) > 0.03:
            scale = r
    lines = []
    for i, (start, body) in enumerate(raw):
        start *= scale
        nxt = raw[i + 1][0] * scale if i + 1 < len(raw) else None
        stamped = _WORD.findall(body)
        text = re.sub(r"\s+", " ", _WORD.sub("", body)).strip()
        if not text:
            continue  # ligne vide = pause : gérée par les « • • • »
        words = []
        if stamped:  # LRC enrichi : un temps par mot
            parts = re.split(r"<\d+:\d+(?:[.:]\d+)?>", body)[1:]
            times = [_secs(m, s) * scale for m, s in stamped]
            for k, (t0, w) in enumerate(zip(times, parts)):
                w = re.sub(r"\s+", " ", w)
                if not w.strip():
                    continue
                t1 = times[k + 1] if k + 1 < len(times) else None
                words.append([t0, t1, w])
        if words:
            end = words[-1][1]
            if end is None:
                end = min(nxt - 0.1, words[-1][0] + 0.6) if nxt else words[-1][0] + 0.6
                words[-1][1] = end
            text = "".join(w[2] for w in words).strip()
        else:  # temps estimés : la ligne s'étale sur la durée chantée probable
            est = _estimate(text)
            if nxt is None:
                dur = est * 1.2
            else:
                gap = nxt - start
                dur = gap * 0.92
                if dur > est * 1.6:  # long silence après la phrase : on ne l'étale pas dessus
                    dur = est * 1.35
            dur = max(0.35, dur)
            end = start + dur
            pieces = _split_words(text)
            weights = [len(p.strip()) + 1.5 for p in pieces]
            total = sum(weights)
            t = start
            for p, wgt in zip(pieces, weights):
                d = dur * wgt / total
                words.append([t, t + d, p])
                t += d
        lines.append(Line(start, end, text, [tuple(w) for w in words]))
    return _with_pauses(lines)


def _with_pauses(lines):
    """Ajoute « • • • » à l'intro et pendant les longues pauses instrumentales."""
    out = []
    prev_end = 0.0
    for ln in lines:
        gap = ln.start - prev_end
        if gap >= 5.0:
            s, e = prev_end + (0.4 if out else 0.8), ln.start - 0.25
            pieces = _split_words(DOTS)
            step = (e - s) / len(pieces)
            words = [(s + k * step, s + (k + 1) * step, p) for k, p in enumerate(pieces)]
            out.append(Line(s, e, DOTS, words, dots=True))
        out.append(ln)
        prev_end = ln.end
    return out


def plain_lines(text):
    return [Line(0, 0, ln.strip(), []) for ln in (text or "").splitlines() if ln.strip()]
