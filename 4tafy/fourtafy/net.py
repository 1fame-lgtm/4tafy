"""Réseau : certificats HTTPS fiables sur tous les PC (Windows 10 compris).

Erreur typique : « CERTIFICATE_VERIFY_FAILED … unable to get local issuer certificate ».
Causes fréquentes :
- Windows 10 ne télécharge certains certificats racine qu'au moment où un programme Microsoft en a besoin ;
  Python lit le magasin de Windows sans déclencher ce téléchargement → la racine « manque » ;
- Python installé sans ses certificats ;
- un antivirus / proxy qui inspecte le HTTPS avec son propre certificat (installé seulement dans Windows).

Solution, par ordre de préférence (la vérification reste TOUJOURS activée) :
1. truststore (Python ≥ 3.10) : fait vérifier par Windows lui-même, qui télécharge les racines manquantes ;
2. sinon : magasin de Windows + liste à jour de certifi, réunis dans un même contexte ;
3. si certifi / truststore manquent : installés en arrière-plan, puis appliqués aussitôt.
"""
import ssl
import sys

_done = False
mode = "système"   # pour l'affichage / le diagnostic


def _union_context():
    """Contexte qui accepte les autorités du magasin Windows ET celles de certifi."""
    ctx = ssl.create_default_context()      # magasin de Windows (antivirus, proxy d'entreprise…)
    try:
        import certifi
        ctx.load_verify_locations(cafile=certifi.where())
        return ctx, True
    except Exception:
        return ctx, False


def _apply_union():
    global mode
    ctx, has_certifi = _union_context()
    ssl._create_default_https_context = lambda *a, **k: ctx
    mode = "Windows + certifi" if has_certifi else "Windows"
    return has_certifi


def _try_truststore():
    global mode
    if sys.version_info < (3, 10):
        return False
    try:
        import truststore
        truststore.inject_into_ssl()
        mode = "truststore (Windows)"
        return True
    except Exception:
        return False


def setup_ssl():
    global _done
    if _done:
        return
    _done = True
    if _try_truststore():
        return
    if not _apply_union() or sys.version_info >= (3, 10):
        _install_then_apply()


def _install_then_apply():
    """Installe certifi / truststore en arrière-plan, puis les utilise tout de suite (sans redémarrer)."""
    import importlib
    import subprocess
    import threading

    from .frozen import FROZEN
    if FROZEN:
        return  # version .exe : certifi et truststore sont déjà inclus (et pas de pip)
    pkgs = ["certifi"] + (["truststore"] if sys.version_info >= (3, 10) else [])

    def job():
        try:
            subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", *pkgs],
                           capture_output=True, timeout=300, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except Exception:
            return
        importlib.invalidate_caches()
        if not _try_truststore():
            _apply_union()

    threading.Thread(target=job, daemon=True).start()


def friendly_error(e):
    """Message compréhensible pour les erreurs réseau les plus courantes."""
    text = str(e)
    if "CERTIFICATE_VERIFY_FAILED" in text:
        return ("connexion sécurisée refusée (certificat manquant sur ce PC). 4tafy installe le correctif : "
                "réessaie dans une minute. Sinon, lance : py -m pip install --upgrade certifi truststore")
    if "getaddrinfo" in text or "Name or service not known" in text or "11001" in text:
        return "pas de connexion internet"
    from .ytguard import bot_message, is_bot
    if is_bot(text):
        return bot_message()
    if "rate limit" in text:
        return "GitHub limite les vérifications pour l'instant : réessaie dans une heure"
    if "timed out" in text:
        return "le serveur met trop de temps à répondre"
    return text
