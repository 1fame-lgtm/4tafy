"""Plugin intégré 4tafy : « ÉCOUTE AVEC MOI » — partage ce que tu écoutes, en synchro, avec les appareils de ton
réseau Wi-Fi (téléphone, autre PC, enceinte avec navigateur…). Ils ouvrent simplement un lien dans leur navigateur.

Sécurité : désactivé par défaut, uniquement sur le réseau local, et protégé par une clé secrète dans le lien."""
import html
import json
import mimetypes
import os
import secrets
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from PySide6.QtCore import QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSpinBox, QVBoxLayout, QWidget

from fourtafy.plugins_builtin._live import live_panel_module

PLUGIN = {
    "id": "ecoute_avec_moi",
    "name": "Écoute avec moi",
    "type": "panel",
    "category": "direct",
    "version": "1.0",
    "author": "4tafy",
    "description": "Partage ta musique en synchro avec ton téléphone ou les appareils de ton Wi-Fi : ils ouvrent un "
                   "lien dans leur navigateur et entendent la même chose que toi, au même moment.",
}

PAGE = """<!doctype html><html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Écoute avec moi — 4tafy</title>
<style>
:root{--bg:%(bg)s;--card:%(card)s;--text:%(text)s;--sub:%(sub)s;--acc:%(acc)s}
*{box-sizing:border-box}body{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;
background:var(--bg);color:var(--text);font-family:-apple-system,Segoe UI,Roboto,sans-serif;padding:16px}
.c{width:100%%;max-width:380px;text-align:center}img{width:100%%;aspect-ratio:1;object-fit:cover;border-radius:18px;
background:var(--card);box-shadow:0 20px 50px #0006}h1{font-size:22px;margin:18px 0 4px}p{color:var(--sub);margin:0}
button{margin-top:22px;border:0;border-radius:99px;padding:14px 34px;font-size:16px;font-weight:600;
background:var(--acc);color:#fff;cursor:pointer}.bar{height:4px;background:var(--card);border-radius:2px;margin-top:18px}
.bar i{display:block;height:100%%;width:0;background:var(--acc);border-radius:2px}small{display:block;margin-top:14px;color:var(--sub)}
</style></head><body><div class="c"><img id="cv" alt=""><h1 id="ti">Connexion…</h1><p id="ar"></p>
<div class="bar"><i id="pg"></i></div><button id="go">▶ Rejoindre l'écoute</button>
<small>Le son suit automatiquement le lecteur 4tafy. Garde cette page ouverte.</small></div>
<audio id="au" preload="auto"></audio><script>
const K=new URLSearchParams(location.search).get('k'),au=document.getElementById('au');let joined=false,cur=null;
document.getElementById('go').onclick=()=>{joined=true;document.getElementById('go').style.display='none';au.play().catch(()=>{});};
async function tick(){try{const s=await (await fetch('/state?k='+K,{cache:'no-store'})).json();
if(!s.id){document.getElementById('ti').textContent='Rien en lecture';document.getElementById('ar').textContent='';au.pause();return;}
if(s.id!==cur){cur=s.id;au.src='/audio/'+s.id+'?k='+K;document.getElementById('cv').src='/cover/'+s.id+'?k='+K;
document.getElementById('ti').textContent=s.title;document.getElementById('ar').textContent=s.artist;document.title=s.title+' — 4tafy';}
const target=s.pos+(s.playing?(Date.now()/1000-s.ts):0);au.volume=Math.min(1,s.vol);
if(s.dur)document.getElementById('pg').style.width=(100*target/s.dur)+'%%';
if(!joined)return;if(Math.abs(au.currentTime-target)>1.2&&au.readyState>0)au.currentTime=target;
if(s.playing&&au.paused)au.play().catch(()=>{});if(!s.playing&&!au.paused)au.pause();}catch(e){}}
setInterval(tick,1000);tick();</script></body></html>"""


def local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.168.1.1", 9))  # aucun paquet n'est envoyé : sert juste à connaître l'interface locale
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def is_private(addr):
    return addr.startswith(("10.", "192.168.", "127.", "169.254.")) or \
        (addr.startswith("172.") and 16 <= int(addr.split(".")[1]) <= 31)


class Handler(BaseHTTPRequestHandler):
    owner = None  # ShareServer

    def log_message(self, *_a):
        pass

    def _deny(self, code=403):
        self.send_response(code)
        self.end_headers()

    def do_GET(self):
        o = self.owner
        if not is_private(self.client_address[0]):
            return self._deny()  # refuse tout ce qui ne vient pas du réseau local
        u = urlparse(self.path)
        if parse_qs(u.query).get("k", [""])[0] != o.key:
            return self._deny()
        parts = u.path.strip("/").split("/")
        if u.path == "/":
            return self._send(200, "text/html; charset=utf-8", o.page.encode("utf-8"))
        if u.path == "/state":
            return self._send(200, "application/json", json.dumps(o.state).encode("utf-8"))
        if len(parts) == 2 and parts[0] in ("audio", "cover") and parts[1] == o.state.get("id"):
            path = o.files.get(parts[0])
            if path and os.path.exists(path):
                return self._file(path)
        self._deny(404)

    def _send(self, code, ctype, body):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _file(self, path):
        size = os.path.getsize(path)
        ctype = mimetypes.guess_type(path)[0] or "application/octet-stream"
        start, end = 0, size - 1
        rng = self.headers.get("Range")
        if rng and rng.startswith("bytes="):
            a, _, b = rng[6:].split(",")[0].partition("-")
            start = int(a) if a else max(0, size - int(b or 0))
            end = min(size - 1, int(b)) if a and b else end
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        else:
            self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        self.end_headers()
        try:
            with open(path, "rb") as f:
                f.seek(start)
                left = end - start + 1
                while left > 0:
                    chunk = f.read(min(65536, left))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    left -= len(chunk)
        except (ConnectionError, OSError):
            pass


class SharePanel(QWidget):
    def __init__(self, api):
        super().__init__()
        self.api = api
        self.server = None
        self.key = api.load("key") or secrets.token_urlsafe(9)
        api.save("key", self.key)
        self.state, self.files, self.page = {}, {}, ""
        self._timer = QTimer(self, interval=500, timeout=self._update_state)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 0)
        top = QHBoxLayout()
        self.enabled = QCheckBox("Partager mon écoute sur le réseau local")
        self.enabled.toggled.connect(self._toggle)
        top.addWidget(self.enabled)
        top.addStretch()
        top.addWidget(QLabel("Port"))
        self.port = QSpinBox()
        self.port.setRange(1025, 65535)
        self.port.setValue(api.load("port", 8765))
        self.port.valueChanged.connect(lambda v: api.save("port", v))
        top.addWidget(self.port)
        lay.addLayout(top)
        row = QHBoxLayout()
        self.url = QLineEdit()
        self.url.setReadOnly(True)
        self.url.setPlaceholderText("Le lien apparaîtra ici une fois le partage activé")
        row.addWidget(self.url, 1)
        cp = QPushButton("Copier le lien")
        cp.setObjectName("ghost")
        cp.clicked.connect(lambda: self.url.text() and (QGuiApplication.clipboard().setText(self.url.text()),
                                                        api.toast("Lien copié")))
        row.addWidget(cp)
        new = QPushButton("Nouvelle clé")
        new.setObjectName("ghost")
        new.setToolTip("Change le lien : les anciens liens ne marchent plus")
        new.clicked.connect(self._new_key)
        row.addWidget(new)
        lay.addLayout(row)
        self.status = QLabel("")
        self.status.setObjectName("small")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        warn = QLabel("⚠ Toute personne connectée au même Wi-Fi et qui a le lien peut écouter. Active-le seulement "
                      "chez toi, et clique « Nouvelle clé » pour couper l'accès à un ancien lien. Windows peut "
                      "demander d'autoriser 4tafy dans le pare-feu : choisis « Réseaux privés » uniquement.")
        warn.setObjectName("small")
        warn.setWordWrap(True)
        lay.addWidget(warn)
        if api.load("enabled", False):
            self.enabled.setChecked(True)

    def _new_key(self):
        self.key = secrets.token_urlsafe(9)
        self.api.save("key", self.key)
        if self.server:
            self.server.RequestHandlerClass.owner = self
            self._show_url()

    def _show_url(self):
        self.url.setText(f"http://{local_ip()}:{self.port.value()}/?k={self.key}")

    def _toggle(self, on):
        self.api.save("enabled", on)
        if on:
            c = self.api.colors()
            self.page = PAGE % {"bg": c["bg"], "card": c["card"], "text": c["text"], "sub": c["subtext"],
                                "acc": c["accent"]}
            handler = type("H", (Handler,), {"owner": self})
            try:
                self.server = ThreadingHTTPServer(("0.0.0.0", self.port.value()), handler)
            except OSError as e:
                self.status.setText(f"Impossible d'ouvrir le port {self.port.value()} ({e}). Choisis un autre port.")
                self.enabled.setChecked(False)
                return
            self.server.daemon_threads = True
            threading.Thread(target=self.server.serve_forever, daemon=True).start()
            self._show_url()
            self._update_state()
            self._timer.start()
            self.status.setText("Partage actif. Ouvre le lien sur ton téléphone (même Wi-Fi), puis appuie sur "
                                "« Rejoindre l'écoute ».")
        else:
            self._stop_server()
            self.url.clear()
            self.status.setText("")

    def _update_state(self):
        p = self.api.player
        t = p.current
        if not t:
            self.state = {"id": None}
            return
        self.files = {"audio": t.get("path"), "cover": t.get("cover")}
        self.state = {"id": t["id"], "title": html.unescape(t["title"]), "artist": t["artist"] or "",
                      "pos": p.mp.position() / 1000, "dur": p.mp.duration() / 1000, "playing": p.is_playing(),
                      "vol": p.effective_volume() ** (1 / 1.6), "ts": time.time()}

    def _stop_server(self):
        self._timer.stop()
        if self.server is not None:
            srv, self.server = self.server, None
            threading.Thread(target=lambda: (srv.shutdown(), srv.server_close()), daemon=True).start()

    def shutdown(self):
        self._stop_server()


panel, stop = live_panel_module(SharePanel)
