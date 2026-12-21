"""SUIVRE DES ARTISTES : bouton « Suivre » sur la page Artiste.

Les artistes suivis passent en premier dans « Nouvelles sorties » (accueil) et, quand l'un d'eux sort un son APRÈS
que tu l'as suivi, 4tafy te prévient (notification Windows, une seule fois par son).
Réglages : settings["followed"] = [{"name", "since"}], settings["releases_notified"] = clés déjà annoncées."""
import datetime

from .matcher import norm


def followed(settings):
    return [f for f in settings.data.get("followed", []) if isinstance(f, dict) and f.get("name")]


def names(settings):
    return [f["name"] for f in followed(settings)]


def is_followed(settings, name):
    key = norm(name)
    return any(norm(f["name"]) == key for f in followed(settings))


def toggle(settings, name):
    """Suit / ne suit plus cet artiste. Renvoie le nouvel état."""
    key = norm(name)
    cur = followed(settings)
    if any(norm(f["name"]) == key for f in cur):
        settings["followed"] = [f for f in cur if norm(f["name"]) != key]
        state = False
    else:
        settings["followed"] = cur + [{"name": name, "since": datetime.date.today().isoformat()}]
        state = True
    settings.save()
    return state


def new_releases(settings, items):
    """Sorties à annoncer : d'un artiste suivi, sorties depuis qu'on le suit, jamais annoncées. Les marque comme
    annoncées."""
    since = {norm(f["name"]): f.get("since", "") for f in followed(settings)}
    done = set(settings.data.get("releases_notified", []))
    out = []
    for it in items:
        if it["key"] in done:
            continue
        artists = [norm(it.get("for_artist") or ""), norm(it.get("artist") or "")] + \
            [norm(a) for a in (it.get("artist") or "").split(",")]
        start = next((since[a] for a in artists if a in since), None)
        if start is not None and (it.get("released") or "") >= start:
            out.append(it)
    if out:
        settings["releases_notified"] = (list(done) + [it["key"] for it in out])[-400:]
        settings.save()
    return out
