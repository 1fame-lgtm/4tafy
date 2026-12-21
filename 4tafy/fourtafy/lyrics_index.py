"""RETROUVER UN SON PAR SES PAROLES : la recherche (barre de gauche) fouille aussi les paroles des sons de la
bibliothèque. Tape une phrase entendue (« j'suis qlf »…) : le son apparaît, avec la ligne trouvée.

Paroles : le même cache que le karaoké (~/4tafy/lyrics/<id>.json). Celles qui manquent sont récupérées tout
doucement en arrière-plan sur LRCLIB (base libre et gratuite), un son à la fois, une seule fois par son.
Les sons sans paroles sur LRCLIB sont notés (_absentes.json) pour ne pas redemander avant RETRY_DAYS jours."""
import bisect
import json
import re
import threading
import time

from . import lyrics as L
from .matcher import norm

ABSENT = L.CACHE_DIR / "_absentes_v2.json"   # v2 (1.11) : nouvelles recherches + Genius → tout est retenté une fois
RETRY_DAYS = 14
START_DELAY = 20     # s après le lancement (l'appli démarre d'abord)
PAUSE = 1.5          # s entre deux sons (LRCLIB est un service gratuit : on reste discret)
MIN_QUERY = 4        # lettres minimum pour chercher dans les paroles
_STAMPS = re.compile(r"\[\d+:\d+(?:[.:]\d+)?\]|<\d+:\d+(?:[.:]\d+)?>")


def _text(entry):
    """Paroles brutes d'une fiche LRCLIB (synchronisées ou non), sans les minutages."""
    raw = entry.get("plainLyrics") or _STAMPS.sub("", entry.get("syncedLyrics") or "")
    return [line.strip() for line in raw.splitlines() if line.strip()]


class LyricsIndex:
    def __init__(self, lib):
        self.lib = lib
        self._docs = {}        # id → (date du fichier, lignes, texte normalisé, début de chaque ligne)
        self._stop = threading.Event()

    # ------------------------------------------------------------------ recherche
    def _doc(self, tid):
        f = L.CACHE_DIR / f"{tid}.json"
        try:
            mtime = f.stat().st_mtime
        except OSError:
            return None
        doc = self._docs.get(tid)
        if doc and doc[0] == mtime:
            return doc
        try:
            lines = _text(json.loads(f.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            return None
        starts, parts, pos = [], [], 0
        for line in lines:
            n = norm(line)
            starts.append(pos)
            parts.append(n)
            pos += len(n) + 1
        doc = (mtime, lines, " ".join(parts), starts)
        self._docs[tid] = doc
        return doc

    def find(self, query):
        """{id du son: ligne de paroles où la phrase apparaît} (accents et ponctuation ignorés)."""
        q = norm(query)
        if len(q) < MIN_QUERY:
            return {}
        hits = {}
        for t in self.lib.all_tracks():
            doc = self._doc(t["id"])
            if not doc:
                continue
            _mtime, lines, text, starts = doc
            at = text.find(q)
            if at >= 0:
                hits[t["id"]] = lines[bisect.bisect_right(starts, at) - 1]
        return hits

    # ------------------------------------------------------------------ paroles manquantes (arrière-plan)
    def start_prefetch(self):
        threading.Thread(target=self._prefetch, name="paroles", daemon=True).start()

    def stop(self):
        self._stop.set()

    def _prefetch(self):
        if self._stop.wait(START_DELAY):
            return
        try:
            absent = json.loads(ABSENT.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            absent = {}
        retry = RETRY_DAYS * 86400
        for t in list(self.lib.all_tracks()):
            if self._stop.is_set():
                return
            if (L.CACHE_DIR / f"{t['id']}.json").exists() or time.time() - absent.get(t["id"], 0) < retry:
                continue
            try:
                found = L.load(t, strict=True, lib=self.lib)
            except (OSError, ValueError):
                return   # pas d'internet / LRCLIB injoignable : on réessaiera au prochain lancement
            if not found:
                absent[t["id"]] = time.time()
                ABSENT.write_text(json.dumps(absent), encoding="utf-8")
            if self._stop.wait(PAUSE):
                return
