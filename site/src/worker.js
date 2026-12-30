// Site 4tafy : le même code sert deux adresses, avec le même stockage :
//   - 4tafy (wrangler.jsonc)          page d'accueil (public/) + envoi des partages depuis les applis
//   - 4tafy-web (wrangler.web.jsonc)  version web (web/) : écouter les playlists partagées dans le navigateur
//
// Partage (4tafy sur PC -> n'importe qui, sans être sur le même Wi-Fi) :
//   POST   /api/shares                         crée un partage  -> { code, token, url, app, expires }
//   PUT    /api/shares/<code>/<kind>/<id>      envoie un fichier (kind : audio, cover, plcover), par morceaux de
//                                              CHUNK octets : ?part=n&parts=m, en-tête X-Total-Size au morceau 0
//   PUT    /api/shares/<code>/manifest         termine le partage (même format que « Envoyer vers l'iPhone »)
//   DELETE /api/shares/<code>                  supprime le partage tout de suite
//   (écriture : en-tête « Authorization: Bearer <token> », jeton donné à la création, gardé haché)
// Lecture (navigateur ou 4tafy iPhone, mêmes adresses que le serveur du PC) :
//   GET /s/<code>                 version web, ouverte sur ce partage (l'adresse du site principal y renvoie)
//   GET /s/<code>/manifest        playlists et sons
//   GET /s/<code>/<kind>/<id>     fichier (Range accepté : lecture et avance rapide dans le navigateur)
// Synchro entre appareils (mêmes playlists sur PC, Linux et iPhone) :
//   GET / PUT / DELETE /api/sync/<salle>       un seul bloc par synchro, chiffré par les applis : le serveur ne peut
//                                              pas le lire. En-têtes : Authorization: Bearer <jeton>, X-Rev (révision
//                                              connue). PUT refusé (409) si un autre appareil a écrit entre-temps.
//   Stockage : un Durable Object par synchro (écritures dans l'ordre), effacé après 180 jours sans visite.
// Divers : GET /api/latest -> dernière version publiée sur GitHub (pour les boutons de téléchargement).
//
// Stockage : Workers KV, tout expire tout seul après SHARE_DAYS jours. Une valeur KV fait 25 Mio au plus : les
// fichiers sont découpés en morceaux de 20 Mio.

import { DurableObject } from "cloudflare:workers";

const CHUNK = 20 * 1024 * 1024;
const KINDS = new Set(["audio", "cover", "plcover"]);
const CODE_RE = /^[A-Za-z0-9]{10}$/;
const ID_RE = /^[A-Za-z0-9_.:-]{1,80}$/;
const TYPES = {
  mp3: "audio/mpeg", m4a: "audio/mp4", aac: "audio/aac", wav: "audio/wav", flac: "audio/flac",
  aif: "audio/aiff", aiff: "audio/aiff", caf: "audio/x-caf", jpg: "image/jpeg", jpeg: "image/jpeg",
  png: "image/png", webp: "image/webp",
};

export default {
  async fetch(request, env, ctx) {
    try {
      return await route(request, env, ctx);
    } catch (e) {
      console.error(e && e.stack || e);
      return json({ error: "Erreur du serveur" }, 500);
    }
  },
};

async function route(request, env, ctx) {
  const url = new URL(request.url);
  const parts = url.pathname.split("/").filter(Boolean).map(decodeURIComponent);
  const m = request.method;

  if (m === "OPTIONS") return new Response(null, { status: 204, headers: cors() });

  if (parts[0] === "api") {
    if (parts[1] === "latest" && m === "GET") return latest(env, ctx);
    if (parts[1] === "shares") {
      if (parts.length === 2 && m === "POST") return createShare(request, env, url);
      const code = parts[2];
      if (!CODE_RE.test(code || "")) return json({ error: "Partage inconnu" }, 404);
      if (parts.length === 3 && m === "DELETE") return deleteShare(request, env, code);
      if (parts.length === 4 && parts[3] === "manifest" && m === "PUT") return putManifest(request, env, code);
      if (parts.length === 5 && m === "PUT") return putFile(request, env, code, parts[3], parts[4], url);
    }
    if (parts[1] === "sync" && parts.length === 3 && env.SYNC) return syncRoom(request, env, parts[2]);
    return json({ error: "Introuvable" }, 404);
  }

  if (parts[0] === "s" && (m === "GET" || m === "HEAD")) {
    const code = parts[1] || "";
    if (!CODE_RE.test(code)) return notFound(request, env);
    if (parts.length === 2) {
      if (env.WEB) return webPage(request, env, url, code);
      return Response.redirect(`${env.WEB_ORIGIN}/s/${code}${url.search}`, 302);     // liens d'avant la version web
    }
    if (parts.length === 3 && parts[2] === "manifest") return getManifest(env, code);
    if (parts.length === 4 && KINDS.has(parts[2]) && ID_RE.test(parts[3]))
      return getFile(request, env, code, parts[2], parts[3], url);
    return json({ error: "Introuvable" }, 404);
  }

  return notFound(request, env);
}

// ============================================================================================ partage : écriture
async function createShare(request, env, url) {
  const body = await readJson(request, 64 * 1024);
  if (!body) return json({ error: "Requête invalide" }, 400);
  const maxDays = clampInt(env.SHARE_DAYS, 1, 30, 7);
  const days = clampInt(body.days, 1, maxDays, maxDays);
  const bytes = clampInt(body.bytes, 0, Number.MAX_SAFE_INTEGER, 0);
  const maxBytes = clampInt(env.MAX_SHARE_MB, 1, 10000, 300) * 1024 * 1024;
  if (bytes > maxBytes)
    return json({ error: `Partage trop gros : ${env.MAX_SHARE_MB || 300} Mo au plus. Choisis moins de sons.` }, 413);
  if (!(await allowCreate(request))) return json({ error: "Trop de partages d'un coup, réessaie dans une heure." }, 429);

  const code = randomCode(10);
  const token = randomCode(32);
  const now = Date.now();
  const meta = {
    v: 1, hash: await sha256(token), name: String(body.name || "").slice(0, 120), created: now,
    expires: now + days * 86400000, bytes, done: false,
  };
  await env.SHARES.put(`s:${code}`, JSON.stringify(meta), { expirationTtl: days * 86400 + 3600 });
  const base = `${env.WEB_ORIGIN || url.origin}/s/${code}`;      // le lien ouvre la version web
  return json({
    code, token, expires: meta.expires, url: base, chunk: CHUNK,
    app: `fourtafy://recevoir?u=${encodeURIComponent(base)}&k=${code}`,
  }, 201);
}

async function putFile(request, env, code, kind, id, url) {
  if (!KINDS.has(kind) || !ID_RE.test(id)) return json({ error: "Fichier invalide" }, 400);
  const meta = await authorized(request, env, code);
  if (meta instanceof Response) return meta;
  const part = clampInt(url.searchParams.get("part"), 0, 999, 0);
  const count = clampInt(url.searchParams.get("parts"), 1, 1000, 1);
  if (part >= count) return json({ error: "Morceau invalide" }, 400);
  const len = Number(request.headers.get("Content-Length") || 0);
  if (len > CHUNK) return json({ error: "Morceau trop gros" }, 413);
  const data = await request.arrayBuffer();
  if (data.byteLength > CHUNK || data.byteLength === 0) return json({ error: "Morceau vide ou trop gros" }, 413);
  const total = clampInt(request.headers.get("X-Total-Size"), 1, meta.bytes || Number.MAX_SAFE_INTEGER, data.byteLength);
  const ext = (url.searchParams.get("ext") || "").toLowerCase();
  const ttl = Math.max(60, Math.ceil((meta.expires - Date.now()) / 1000) + 3600);
  const opts = { expirationTtl: ttl };
  if (part === 0) opts.metadata = { ct: TYPES[ext] || "application/octet-stream", parts: count, size: total, ext };
  await env.SHARES.put(`f:${code}:${kind}:${id}:${part}`, data, opts);
  return json({ ok: true });
}

async function putManifest(request, env, code) {
  const meta = await authorized(request, env, code);
  if (meta instanceof Response) return meta;
  const man = await readJson(request, 2 * 1024 * 1024);
  if (!man || !Array.isArray(man.playlists) || typeof man.tracks !== "object")
    return json({ error: "Manifeste invalide" }, 400);
  const ttl = Math.max(60, Math.ceil((meta.expires - Date.now()) / 1000) + 3600);
  man.expires = meta.expires;
  man.online = true;
  await env.SHARES.put(`m:${code}`, JSON.stringify(man), { expirationTtl: ttl });
  meta.done = true;
  await env.SHARES.put(`s:${code}`, JSON.stringify(meta), { expirationTtl: ttl });
  return json({ ok: true });
}

async function deleteShare(request, env, code) {
  const meta = await authorized(request, env, code);
  if (meta instanceof Response) return meta;
  let cursor;
  do {
    const page = await env.SHARES.list({ prefix: `f:${code}:`, cursor });
    await Promise.all(page.keys.map((k) => env.SHARES.delete(k.name)));
    cursor = page.list_complete ? undefined : page.cursor;
  } while (cursor);
  await env.SHARES.delete(`m:${code}`);
  await env.SHARES.delete(`s:${code}`);
  return json({ ok: true });
}

async function authorized(request, env, code) {
  const raw = await env.SHARES.get(`s:${code}`);
  if (!raw) return json({ error: "Partage inconnu ou expiré" }, 404);
  const meta = JSON.parse(raw);
  const auth = request.headers.get("Authorization") || "";
  const token = auth.startsWith("Bearer ") ? auth.slice(7) : "";
  if (!token || (await sha256(token)) !== meta.hash) return json({ error: "Non autorisé" }, 403);
  if (meta.expires < Date.now()) return json({ error: "Partage expiré" }, 410);
  return meta;
}

// Limite douce : 20 partages par heure et par adresse IP (compteur dans le cache de Cloudflare : ne coûte aucune
// écriture KV ; un compteur par datacenter, ce qui suffit à freiner un abus).
async function allowCreate(request) {
  const ip = request.headers.get("CF-Connecting-IP") || "local";
  const hour = Math.floor(Date.now() / 3600000);
  const key = new Request(`https://rate.4tafy.invalid/${encodeURIComponent(ip)}/${hour}`);
  const cache = caches.default;
  const hit = await cache.match(key);
  const n = hit ? Number(await hit.text()) || 0 : 0;
  if (n >= 20) return false;
  await cache.put(key, new Response(String(n + 1), { headers: { "Cache-Control": "max-age=3600" } }));
  return true;
}

// ============================================================================================ synchro
const ROOM_RE = /^[0-9a-f]{40}$/;
const SYNC_MAX = 1_900_000;                 // une ligne d'un Durable Object fait 2 Mo au plus
const SYNC_DAYS = 180;

async function syncRoom(request, env, room) {
  if (!ROOM_RE.test(room)) return json({ error: "Synchro inconnue" }, 404);
  const auth = request.headers.get("Authorization") || "";
  if (!/^Bearer [0-9a-f]{64}$/.test(auth)) return json({ error: "Non autorisé" }, 403);
  const hash = await sha256(auth.slice(7));
  const stub = env.SYNC.get(env.SYNC.idFromName(room));
  const rev = clampInt(request.headers.get("X-Rev"), -1, Number.MAX_SAFE_INTEGER, -1);
  const bin = (body, status, r) => new Response(body, {
    status, headers: { "Content-Type": "application/octet-stream", "Cache-Control": "no-store", "X-Rev": String(r) },
  });
  if (request.method === "GET") {
    const d = await stub.read(hash, rev);
    if (d.status === 204) return bin(null, 204, d.rev);
    if (d.status !== 200) {
      const r = json({ error: d.status === 410 ? "Synchro arrêtée" : "Synchro introuvable" }, d.status);
      r.headers.set("X-Sync", "1");           // réponse voulue : les applis ignorent un 404 venu d'ailleurs
      return r;
    }
    return bin(d.data, 200, d.rev);
  }
  if (request.method === "PUT") {
    if (Number(request.headers.get("Content-Length") || 0) > SYNC_MAX) return json({ error: "Bibliothèque trop grande" }, 413);
    const data = await request.arrayBuffer();
    if (!data.byteLength || data.byteLength > SYNC_MAX) return json({ error: "Bibliothèque trop grande" }, 413);
    if (rev <= 0 && !(await allowCreate(request))) return json({ error: "Trop de créations, réessaie dans une heure." }, 429);
    const d = await stub.write(hash, rev, data);
    return d.status === 200 ? bin(null, 200, d.rev) : json({ error: "Refusé" }, d.status);
  }
  if (request.method === "DELETE") {
    const d = await stub.erase(hash);
    return json({ ok: d.status === 200 }, d.status);
  }
  return json({ error: "Méthode inconnue" }, 405);
}

export class SyncRoom extends DurableObject {
  row() {
    this.ctx.storage.sql.exec("CREATE TABLE IF NOT EXISTS room (id INTEGER PRIMARY KEY, hash TEXT, rev INTEGER, data BLOB)");
    return this.ctx.storage.sql.exec("SELECT hash, rev, data FROM room WHERE id = 1").toArray()[0];
  }

  async keep() {                             // repousse l'effacement, une fois par jour au plus
    const at = Date.now() + SYNC_DAYS * 86400000;
    const now = await this.ctx.storage.getAlarm();
    if (!now || at - now > 86400000) await this.ctx.storage.setAlarm(at);
  }

  async read(hash, rev) {
    if (!(await this.ctx.storage.getAlarm())) return { status: 404 };      // jamais écrite : rien à créer
    const r = this.row();
    if (!r) return { status: 404 };
    if (r.hash !== hash) return { status: 403 };
    if (r.rev < 0) return { status: 410 };
    await this.keep();
    return r.rev === rev ? { status: 204, rev } : { status: 200, rev: r.rev, data: r.data };
  }

  async write(hash, rev, data) {
    const r = this.row();
    if (r && r.hash !== hash) return { status: 403 };
    if (r && r.rev < 0) return { status: 410 };
    if ((r ? r.rev : 0) !== rev) return { status: 409 };
    this.ctx.storage.sql.exec("INSERT OR REPLACE INTO room (id, hash, rev, data) VALUES (1, ?, ?, ?)", hash, rev + 1, data);
    await this.keep();
    return { status: 200, rev: rev + 1 };
  }

  async erase(hash) {                        // contenu effacé tout de suite ; reste « arrêtée », pour prévenir les autres appareils
    if (!(await this.ctx.storage.getAlarm())) return { status: 404 };
    const r = this.row();
    if (r && r.hash !== hash) return { status: 403 };
    this.ctx.storage.sql.exec("INSERT OR REPLACE INTO room (id, hash, rev, data) VALUES (1, ?, -1, NULL)", hash);
    return { status: 200 };
  }

  async clear() {
    await this.ctx.storage.deleteAlarm();
    await this.ctx.storage.deleteAll();
  }

  alarm() { return this.clear(); }
}

// ============================================================================================ version web
// Même page pour tous les partages ; le worker y écrit seulement le titre et la pochette, pour que l'aperçu du lien
// (WhatsApp, Discord, Messages…) montre la playlist.
async function webPage(request, env, url, code) {
  const [page, raw] = await Promise.all([
    env.ASSETS.fetch(new Request(new URL("/", url))), env.SHARES.get(`m:${code}`).catch(() => null),
  ]);
  let html = await page.text();
  let m = null;
  try { m = JSON.parse(raw); } catch { /* sans aperçu */ }
  const pls = m?.playlists || [];
  const pl = pls[clampInt(url.searchParams.get("p"), 0, Math.max(0, pls.length - 1), 0)];
  if (pl) {
    const ids = (pl.tracks || []).filter((id) => m.tracks[id]);
    const first = ids.find((id) => m.tracks[id].cover);
    const cover = pl.cover ? `plcover/${encodeURIComponent(pl.id)}` : first ? `cover/${encodeURIComponent(first)}` : "";
    const name = escHtml(String(pl.name || "Playlist").slice(0, 120));
    const text = `${ids.length} ${ids.length > 1 ? "sons" : "son"} à écouter dans le navigateur, avec 4tafy.`;
    const head = `<title>${name} · 4tafy</title>
<meta name="description" content="${text}">
<meta property="og:site_name" content="4tafy">
<meta property="og:type" content="music.playlist">
<meta property="og:title" content="${name}">
<meta property="og:description" content="${text}">
<meta property="og:url" content="${url.origin}/s/${code}">
<meta name="twitter:card" content="summary">${cover ? `
<meta property="og:image" content="${url.origin}/s/${code}/${cover}">` : ""}`;
    html = html.replace(/<!--tete-->[\s\S]*<!--\/tete-->/, () => head);
  }
  const h = new Headers(page.headers);
  for (const k of ["ETag", "Last-Modified", "Content-Length"]) h.delete(k);
  h.set("Content-Type", "text/html; charset=utf-8");
  h.set("Cache-Control", "no-store");
  h.set("X-Robots-Tag", "noindex");
  return new Response(request.method === "HEAD" ? null : html, { status: 200, headers: h });
}

const escHtml = (s) => s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

// ============================================================================================ partage : lecture
async function getManifest(env, code) {
  const raw = await env.SHARES.get(`m:${code}`);
  if (!raw) {
    const meta = await env.SHARES.get(`s:${code}`);
    return json({ error: meta ? "Envoi en cours depuis le PC, réessaie dans un instant." : "Partage introuvable ou expiré" },
      meta ? 409 : 404);
  }
  return new Response(raw, { headers: { ...cors(), "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store" } });
}

async function getFile(request, env, code, kind, id, url) {
  const first = await env.SHARES.getWithMetadata(`f:${code}:${kind}:${id}:0`, { type: "stream" });
  if (!first.value) return json({ error: "Fichier introuvable ou expiré" }, 404);
  const md = first.metadata || {};
  const parts = md.parts || 1;
  const size = md.size || 0;
  const headers = new Headers({
    ...cors(), "Content-Type": md.ct || "application/octet-stream", "Accept-Ranges": "bytes",
    "Cache-Control": "private, max-age=3600",
  });
  const dl = url.searchParams.get("dl");
  if (dl) headers.set("Content-Disposition", `attachment; filename*=UTF-8''${encodeURIComponent(safeName(dl))}`);

  const range = parseRange(request.headers.get("Range"), size);
  if (range === "bad") {
    first.value.cancel();
    return new Response(null, { status: 416, headers: { ...cors(), "Content-Range": `bytes */${size}` } });
  }
  if (request.method === "HEAD") {
    first.value.cancel();
    headers.set("Content-Length", String(size));
    return new Response(null, { status: 200, headers });
  }
  if (!range) {
    headers.set("Content-Length", String(size));
    if (parts === 1) return new Response(first.value, { status: 200, headers });
    const { readable, writable } = new FixedLengthStream(size);
    (async () => {
      try {
        await first.value.pipeTo(writable, { preventClose: true });
        for (let i = 1; i < parts; i++) {
          const s = await env.SHARES.get(`f:${code}:${kind}:${id}:${i}`, { type: "stream" });
          if (!s) throw new Error("morceau manquant");
          await s.pipeTo(writable, { preventClose: true });
        }
        await writable.close();
      } catch (e) {
        await writable.abort(e).catch(() => {});
      }
    })();
    return new Response(readable, { status: 200, headers });
  }

  first.value.cancel();
  const [start, end] = range;
  const chunks = [];
  for (let i = Math.floor(start / CHUNK); i <= Math.floor(end / CHUNK); i++) {
    const buf = await env.SHARES.get(`f:${code}:${kind}:${id}:${i}`, { type: "arrayBuffer" });
    if (!buf) return json({ error: "Fichier incomplet" }, 404);
    const a = Math.max(start - i * CHUNK, 0);
    const b = Math.min(end - i * CHUNK, buf.byteLength - 1);
    chunks.push(new Uint8Array(buf, a, b - a + 1));
  }
  headers.set("Content-Range", `bytes ${start}-${end}/${size}`);
  headers.set("Content-Length", String(end - start + 1));
  return new Response(new Blob(chunks), { status: 206, headers });
}

function parseRange(h, size) {
  if (!h || !h.startsWith("bytes=") || !size) return null;
  const [a, b] = h.slice(6).split(",")[0].trim().split("-");
  let start, end;
  if (a === "") {
    const n = Number(b);
    if (!Number.isFinite(n) || n <= 0) return "bad";
    start = Math.max(0, size - n);
    end = size - 1;
  } else {
    start = Number(a);
    end = b === "" || b === undefined ? size - 1 : Math.min(Number(b), size - 1);
  }
  if (!Number.isInteger(start) || !Number.isInteger(end) || start > end || start >= size) return "bad";
  // le navigateur demande souvent « 0- » : on lui sert au plus 4 Mio d'un coup (lecture rapide, KV léger)
  if (end - start + 1 > 4 * 1024 * 1024 && b === "") end = start + 4 * 1024 * 1024 - 1;
  return [start, end];
}

// ============================================================================================ dernière version
// GitHub refuse parfois les demandes (limite par adresse, et celles de Cloudflare sont partagées) : la dernière
// réponse valable est gardée dans KV et sert de secours. KV n'est écrit que si quelque chose a changé.
const LATEST_KEY = "latest";

async function latest(env, ctx) {
  const cache = caches.default;
  const key = new Request("https://cache.4tafy.invalid/latest-v4");
  const hit = await cache.match(key);
  if (hit) return hit;
  const repo = env.GITHUB_REPO || "1fame-lgtm/4tafy";
  const fallback = { version: "", url: `https://github.com/${repo}/releases/latest`, setup: "", zip: "", ipa: "", date: "" };
  const saved = await env.SHARES.get(LATEST_KEY).catch(() => null);
  let out = null;
  try {
    const r = await fetch(`https://api.github.com/repos/${repo}/releases/latest`, {
      headers: { "User-Agent": "4tafy-site", Accept: "application/vnd.github+json" },
      signal: AbortSignal.timeout(5000),
    });
    const d = r.ok ? await r.json() : null;
    if (!r.ok) console.warn("github", r.status);
    if (d?.tag_name) {
      const asset = (re) => (d.assets || []).find((a) => re.test(a.name));
      const find = (re) => asset(re)?.browser_download_url || "";
      let deb;
      out = {
        version: d.tag_name, url: d.html_url || fallback.url, date: d.published_at || "",
        setup: find(/^4tafy-Setup-.*\.exe$/i), size: asset(/^4tafy-Setup-.*\.exe$/i)?.size || 0,
        zip: find(/\.zip$/i), ipa: find(/\.ipa$/i),
        // paquet Linux x86-64 (.deb ou .AppImage), jamais une version ARM
        deb: (deb = (d.assets || []).find((a) => /^4tafy.*\.(deb|appimage)$/i.test(a.name) && !/arm|aarch/i.test(a.name)))?.browser_download_url || "",
        debsize: deb?.size || 0, debname: deb?.name || "",
      };
    }
  } catch (e) {
    console.error("github", e);
  }
  const fresh = !!out;
  if (fresh) {
    const text = JSON.stringify(out);
    if (text !== saved) ctx.waitUntil(env.SHARES.put(LATEST_KEY, text).catch((e) => console.error("kv", e)));
  } else {
    try { out = JSON.parse(saved); } catch { /* illisible : lien général */ }
    out = out || fallback;
  }
  const res = json(out, 200, { "Cache-Control": `public, max-age=${fresh ? 600 : 60}` });
  ctx.waitUntil(cache.put(key, res.clone()));
  return res;
}

// ============================================================================================ outils
async function notFound(request, env) {
  if (env.WEB) return Response.redirect(new URL("/", request.url).href, 302);
  const r = await env.ASSETS.fetch(new Request(new URL("/404", request.url), request));
  return new Response(r.body, { status: 404, headers: r.headers });
}

function json(obj, status = 200, extra = {}) {
  return new Response(JSON.stringify(obj), {
    status, headers: { ...cors(), "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store", ...extra },
  });
}

function cors() {
  return {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Methods": "GET, HEAD, POST, PUT, DELETE, OPTIONS",
    "Access-Control-Allow-Headers": "Authorization, Content-Type, Range, X-Total-Size",
    "Access-Control-Expose-Headers": "Content-Length, Content-Range, Accept-Ranges",
  };
}

async function readJson(request, max) {
  const len = Number(request.headers.get("Content-Length") || 0);
  if (len > max) return null;
  const text = await request.text();
  if (text.length > max) return null;
  try {
    const v = JSON.parse(text);
    return v && typeof v === "object" ? v : null;
  } catch {
    return null;
  }
}

function clampInt(v, lo, hi, dflt) {
  const n = Math.floor(Number(v));
  if (!Number.isFinite(n)) return dflt;
  return Math.min(hi, Math.max(lo, n));
}

const ALPHA = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789";
function randomCode(n) {
  const bytes = crypto.getRandomValues(new Uint8Array(n * 2));
  let s = "";
  for (let i = 0; i < bytes.length && s.length < n; i++) if (bytes[i] < 228) s += ALPHA[bytes[i] % 57];
  while (s.length < n) s += ALPHA[crypto.getRandomValues(new Uint8Array(1))[0] % 57];
  return s;
}

async function sha256(text) {
  const d = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return [...new Uint8Array(d)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

function safeName(s) {
  return String(s).replace(/[\\/:*?"<>|\x00-\x1f]/g, "_").slice(0, 150) || "son";
}
