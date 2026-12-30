"""Synchro entre appareils : la logique, sans interface ni réseau (même algorithme dans ios_app/lib/services/sync_core.dart).

Un document par synchro, chiffré avant de quitter l'appareil :
  {"v": 1, "tracks": {clé: son}, "playlists": {id: playlist}}
- son : m [titre, artiste, album] / mt (date), l (aimé) / lt (date), p {appareil: écoutes}, d durée, s source, u lien,
  q (titre d'origine, pour les paroles), a (date d'ajout). Clé : l'identifiant de la source (« Youtube:… »), sinon
  « pc:<id> » ou « ios:<id> » pour un son qui n'existe que sur un appareil ;
- playlist : n nom, x description, k [clés], t (date), del (supprimée), c (création).

Fusion : pour chaque valeur, le changement le plus récent gagne ; une playlist modifiée des deux côtés garde les ajouts
et les retraits de chacun. Une chose ABSENTE n'est jamais prise pour une suppression : seule « del » en est une.
Supprimer un son ne le supprime que sur l'appareil où on le fait (il n'y revient pas tout seul).
"""
import hashlib
import hmac
import json
import re
import secrets
import urllib.parse
import zlib

from .matcher import norm, split_artists

ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"     # sans I, L, O, U : rien à confondre en recopiant
LENGTH = 20                                       # 100 bits de hasard


# ------------------------------------------------------------------ code et chiffrement
def new_code():
    return "".join(secrets.choice(ALPHABET) for _ in range(LENGTH))


def show_code(code):
    return "-".join(code[i:i + 4] for i in range(0, len(code), 4))


def parse_code(text):
    """Code tapé, collé ou scanné (« fourtafy://sync?c=… ») → 20 caractères, ou "" si ce n'en est pas un."""
    s = (text or "").strip()
    if "://" in s:
        u = urllib.parse.urlparse(s)
        if u.scheme != "fourtafy" or u.netloc != "sync":
            return ""
        s = (urllib.parse.parse_qs(u.query).get("c") or [""])[0]
    s = re.sub(r"[\s\-]", "", s).upper().replace("O", "0").replace("I", "1").replace("L", "1")
    return s if len(s) == LENGTH and all(c in ALPHABET for c in s) else ""


def link(code):
    return f"fourtafy://sync?c={code}"


class Keys:
    """Tout vient du code : l'adresse sur le serveur, le droit d'y écrire, et les deux clés que le serveur ignore."""

    def __init__(self, code):
        k = lambda label: hmac.new(code.encode(), b"4tafy-sync/" + label, hashlib.sha256).digest()   # noqa: E731
        self.room = k(b"room").hex()[:40]
        self.token = k(b"token").hex()
        self._enc, self._mac = k(b"enc"), k(b"mac")

    def _stream(self, nonce, data):
        out = bytearray()
        for i in range(0, (len(data) + 31) // 32):
            out += hmac.new(self._enc, nonce + i.to_bytes(8, "big"), hashlib.sha256).digest()
        n = len(data)
        return (int.from_bytes(data, "big") ^ int.from_bytes(out[:n], "big")).to_bytes(n, "big")

    def seal(self, doc):
        nonce = secrets.token_bytes(16)
        body = self._stream(nonce, zlib.compress(json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode(), 9))
        return b"4T1" + nonce + hmac.new(self._mac, nonce + body, hashlib.sha256).digest() + body

    def open(self, blob):
        nonce, tag, body = blob[3:19], blob[19:51], blob[51:]
        if blob[:3] != b"4T1" or not hmac.compare_digest(
                tag, hmac.new(self._mac, nonce + body, hashlib.sha256).digest()):
            raise ValueError("données de synchro illisibles")
        return json.loads(zlib.decompress(self._stream(nonce, body)))


# ------------------------------------------------------------------ fusion
def empty_doc():
    return {"v": 1, "tracks": {}, "playlists": {}}


def new_state(dev):
    """doc : dernier document appliqué ici ; base : dernier document connu du serveur (point de départ des fusions)."""
    return {"dev": dev, "rev": 0, "doc": empty_doc(), "base": empty_doc(), "ids": {}, "pls": {}, "applied": {}, "tried": {}}


def _insert(out, item, order):
    """Range `item` juste après celui qui le précède dans `order` (au début s'il était premier)."""
    for prev in reversed(order[:order.index(item)]):
        if prev in out:
            out.insert(out.index(prev) + 1, item)
            return
    out.insert(0, item)


def merge3(base, ours, theirs):
    """Liste de sons changée des deux côtés depuis `base` : ajouts et retraits des deux, ordre de celui qui a trié."""
    b, o, t = set(base), set(ours), set(theirs)
    keep_ours = [k for k in ours if k in b]
    if keep_ours == [k for k in base if k in o]:           # nous n'avons pas changé l'ordre : le leur
        out = [k for k in theirs if k in o or k not in b]
        for k in ours:
            if k not in b and k not in t:
                _insert(out, k, ours)
    else:
        out = [k for k in ours if k in t or k not in b]
        for k in theirs:
            if k not in b and k not in o:
                _insert(out, k, theirs)
    return out


def _merge_track(a, b):
    r = dict(b)
    for f in ("d", "s", "u", "q"):
        r[f] = b.get(f) or a.get(f)
    r["a"] = min(a.get("a") or b.get("a") or 0, b.get("a") or a.get("a") or 0)
    ka, kb = (a["mt"], "\n".join(a["m"])), (b["mt"], "\n".join(b["m"]))
    r["m"], r["mt"] = (a["m"], a["mt"]) if ka > kb else (b["m"], b["mt"])
    r["l"], r["lt"] = (a["l"], a["lt"]) if (a["lt"], a["l"]) > (b["lt"], b["l"]) else (b["l"], b["lt"])
    r["p"] = {d: max(a["p"].get(d, 0), b["p"].get(d, 0)) for d in sorted({*a["p"], *b["p"]})}
    return r


def _merge_playlist(a, b, base):
    if a == b:
        return b
    new, old = (a, b) if (a["t"], -a["del"]) > (b["t"], -b["del"]) else (b, a)
    if a["del"] or b["del"] or a["k"] == b["k"]:
        return new
    if base and not base["del"] and (a["t"] <= base["t"] or b["t"] <= base["t"]):
        return new                                         # un seul côté a changé
    k = merge3(base["k"] if base and not base["del"] else [], a["k"], b["k"])
    return dict(new, k=k, t=new["t"] + 1)


def merge(ours, theirs, base):
    out = empty_doc()
    for kind, fn in (("tracks", lambda k, a, b: _merge_track(a, b)),
                     ("playlists", lambda k, a, b: _merge_playlist(a, b, base["playlists"].get(k)))):
        a, b = ours[kind], theirs[kind]
        for k in [*b, *(k for k in a if k not in b)]:
            out[kind][k] = fn(k, a[k], b[k]) if k in a and k in b else b.get(k) or a.get(k)
    return out


# ------------------------------------------------------------------ appareil ↔ document
def song_key(title, artist):
    a = split_artists(artist)
    return f"{norm(title)}|{a[0] if a else ''}"


def _meta(t):
    return [t.get("title") or "", t.get("artist") or "", t.get("album") or ""]


def collect(state, remote, tracks, playlists, now, prefix="pc"):
    """Ce qui a changé sur cet appareil depuis la dernière synchro → document à fusionner avec `remote`.
    tracks / playlists : la bibliothèque (sans les découvertes)."""
    doc = json.loads(json.dumps(state["doc"]))
    ids, recs, me = state["ids"], doc["tracks"], state["dev"]
    local = {t["id"]: t for t in tracks}
    rid = {}
    for k, tid in ids.items():
        rid.setdefault(tid, k)
    index = {}                                             # même son connu sous un autre identifiant ailleurs
    for k, r in [*remote["tracks"].items(), *recs.items()]:
        if ids.get(k) not in local:
            index.setdefault(song_key(r["m"][0], r["m"][1]), k)
    for t in tracks:
        k = rid.get(t["id"])
        plays, liked = int(t.get("plays") or 0), 1 if t.get("liked") else 0
        if k is None or k not in recs:
            sid = k or t.get("source_id") or f"{prefix}:{t['id']}"
            if ids.get(sid) in local and ids[sid] != t["id"]:      # deux copies du même son sur cet appareil
                sid = f"{prefix}:{t['id']}"
            r = recs.get(sid) or remote["tracks"].get(sid)
            if r is None:
                near = index.get(song_key(t.get("title"), t.get("artist")))
                c = near and (recs.get(near) or remote["tracks"].get(near))
                if c and ids.get(near) not in local and (not c["d"] or not t.get("duration")
                                                         or abs(c["d"] - t["duration"]) <= 4):
                    sid, r = near, c
            if r is None:
                r = {"m": _meta(t), "mt": 0, "l": 0, "lt": 0, "p": {}, "d": round(float(t.get("duration") or 0), 2),
                     "s": t.get("source") or "", "u": t.get("url") or "", "q": t.get("query") or None,
                     "a": int((t.get("added") or 0) * 1000)}
            r = recs[sid] = dict(r, p=dict(r["p"]))
            ids[sid] = t["id"]
            if liked and not r["l"]:
                r["l"], r["lt"] = 1, max(now, r["lt"] + 1)
            if plays > r["p"].get(me, 0):
                r["p"][me] = plays
            continue
        r = recs[k]
        if liked != r["l"]:
            r["l"], r["lt"] = liked, max(now, r["lt"] + 1)
        if _meta(t) != r["m"]:
            r["m"], r["mt"] = _meta(t), max(now, r["mt"] + 1)
        mine = plays - sum(v for d, v in r["p"].items() if d != me)
        if mine > r["p"].get(me, 0):
            r["p"][me] = mine

    rid = {}
    for k, tid in ids.items():
        rid.setdefault(tid, k)
    pls, applied, dpl = state["pls"], state["applied"], doc["playlists"]
    back = {lid: d for d, lid in pls.items()}
    here = {p["id"] for p in playlists}
    for p in playlists:
        ours = list(dict.fromkeys(rid[t] for t in p["tracks"] if t in rid))
        d = back.get(p["id"])
        name, text = p.get("name") or "", p.get("description") or ""
        if d is None or d not in dpl:
            known = {**dpl, **remote["playlists"]}
            free = lambda i: not known[i]["del"] and pls.get(i) not in here      # noqa: E731
            d = p["id"] if p["id"] in known and free(p["id"]) else \
                next((i for i, r in known.items() if free(i) and norm(r["n"]) == norm(name) and norm(name)), None)
            if d is None:
                d = p["id"] if p["id"] not in known else f"{prefix}-{p['id']}"
                dpl[d] = {"n": name, "x": text, "k": ours, "t": now, "del": 0, "c": int((p.get("created") or 0) * 1000)}
            else:                                          # la même playlist existe déjà ailleurs : on les réunit
                r = dpl[d] = dict(known[d])
                k = merge3([], ours, r["k"])
                if k != r["k"]:
                    r["k"], r["t"] = k, max(now, r["t"] + 1)
            pls[d] = p["id"]
            applied[d] = ours
            continue
        r = dpl[d]
        base = [k for k in applied.get(d, []) if ids.get(k) in local]
        k = merge3(base, ours, r["k"]) if ours != base else r["k"]
        if k != r["k"] or name != r["n"] or text != r["x"]:
            dpl[d] = dict(r, n=name, x=text, k=k, t=max(now, r["t"] + 1))
    for d, lid in list(pls.items()):
        if lid not in here and d in dpl and not dpl[d]["del"]:
            dpl[d] = dict(dpl[d], k=[], t=max(now, dpl[d]["t"] + 1), **{"del": 1})
    return doc


def plan(state, doc, tracks, playlists):
    """Document fusionné → ce que l'appareil doit changer. Met l'état à jour (à enregistrer ensuite).
    {"tracks": {id: champs}, "playlists": [{"doc", "id" (None = à créer), "name", "description", "tracks"}],
     "delete": [ids de playlists], "missing": [(clé, son)] absents d'ici}"""
    local, ids = {t["id"]: t for t in tracks}, state["ids"]
    out = {"tracks": {}, "playlists": [], "delete": [], "missing": []}
    for k, r in doc["tracks"].items():
        t = local.get(ids.get(k))
        if t is None:
            if k not in ids:                               # k connu mais plus là : supprimé ici exprès
                out["missing"].append((k, r))
            continue
        want = {"liked": bool(r["l"]), "plays": sum(r["p"].values()),
                "title": r["m"][0], "artist": r["m"][1], "album": r["m"][2]}
        diff = {f: v for f, v in want.items() if (t.get(f) or type(v)()) != v}
        if diff:
            out["tracks"][t["id"]] = diff
    have = {p["id"]: p for p in playlists}
    for d, r in doc["playlists"].items():
        lid = state["pls"].get(d)
        if r["del"]:
            if lid in have:
                out["delete"].append(lid)
            state["pls"].pop(d, None)
            state["applied"].pop(d, None)
            continue
        keys = [k for k in r["k"] if ids.get(k) in local]
        tids = [ids[k] for k in keys]
        state["applied"][d] = keys
        p = have.get(lid)
        if p is None or p["tracks"] != tids or (p.get("name") or "") != r["n"] or (p.get("description") or "") != r["x"]:
            out["playlists"].append({"doc": d, "id": lid if p else None, "name": r["n"], "description": r["x"],
                                     "tracks": tids})
    state["doc"] = doc
    return out


def fetchable(key, rec):
    """Ce son peut-il être repris d'internet sur un autre appareil ? (sinon il n'existe que sur le sien)"""
    return rec["s"] not in ("local", "studio", "pc") and (rec["u"].startswith("http") or key.startswith("Youtube:"))
