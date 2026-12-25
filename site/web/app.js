// 4tafy web : écouter dans le navigateur les playlists partagées depuis 4tafy (PC ou iPhone).
//   /            accueil : coller un lien, playlists déjà ouvertes (gardées dans ce navigateur, rien sur le site)
//   /s/<code>    un partage ; ?p=n choisit la playlist quand le lien en contient plusieurs
// Le manifeste et les fichiers viennent du site (src/worker.js). Les paroles viennent de lrclib.net, et seulement
// quand on ouvre l'écran des paroles.
const $ = (id) => document.getElementById(id);
const audio = $("audio"), view = $("view"), app = $("app");
const CODE = /^[A-Za-z0-9]{10}$/;

// ============================================================================================ langue
const EN = {
  "Qui écoute ?": "Who's listening?", "Choisis ton profil pour retrouver tes playlists.": "Pick your profile to find your playlists.",
  "Crée ton profil pour garder tes playlists, dans ce navigateur.": "Create your profile to keep your playlists, in this browser.",
  "Ajouter": "Add", "Continuer sans profil": "Continue without a profile", "Gérer les profils": "Manage profiles", "Terminé": "Done",
  "Changer de profil": "Switch profile", "Nouveau profil": "New profile", "Modifier le profil": "Edit profile", "Ton prénom": "Your name",
  "Choisir une photo": "Choose a photo", "Enlever la photo": "Remove photo", "Enregistrer": "Save", "Annuler": "Cancel",
  "Supprimer le profil": "Delete profile", "Toucher encore pour supprimer": "Press again to delete", "Cette image ne s'ouvre pas": "This image cannot be opened",
  "Invité": "Guest",
  "Ma musique": "My music", "Accueil": "Home", "Playlists": "Playlists", "Installer 4tafy": "Get 4tafy", "Fermer": "Close",
  "Afficher le titre en cours": "Show current track", "Lecture aléatoire": "Shuffle", "Précédent": "Previous", "Lecture": "Play",
  "Pause": "Pause", "Suivant": "Next", "Répéter": "Repeat", "Position": "Position", "Paroles": "Lyrics", "Couper le son": "Mute",
  "Volume": "Volume", "Colle un lien de partage": "Paste a share link", "Chercher dans la playlist": "Search in playlist",
  "Bonjour": "Good morning", "Bon après-midi": "Good afternoon", "Bonsoir": "Good evening", "Bonne nuit": "Good night",
  "Écoute les playlists qu'on t'envoie, sans rien installer.": "Listen to the playlists people send you, nothing to install.",
  "Colle ici un lien de partage 4tafy": "Paste a 4tafy share link here", "Ouvrir": "Open",
  "Ce n'est pas un lien de partage 4tafy.": "This is not a 4tafy share link.",
  "Tes playlists": "Your playlists", "Partager une playlist": "Share a playlist",
  "Ouvre 4tafy": "Open 4tafy", "Sur ton PC ou ton iPhone, avec tes sons dedans.": "On your PC or iPhone, with your songs in it.",
  "Crée le lien": "Create the link", "Dans le menu d'une playlist, choisis « Partager ».": "In a playlist's menu, choose “Share”.",
  "Envoie-le": "Send it", "Celui qui l'ouvre écoute ici, tout de suite, pendant 7 jours.": "Whoever opens it can listen right here, for 7 days.",
  "Chargement…": "Loading…", "Envoi en cours…": "Upload in progress…",
  "Les sons sont encore en train d'arriver. La page s'ouvre toute seule dès que c'est prêt.": "The songs are still on their way. This page opens by itself when they are ready.",
  "Pas de connexion": "No connection", "Vérifie ta connexion internet, puis recharge la page.": "Check your internet connection, then reload the page.",
  "Lien expiré": "Link expired", "Cette playlist a été supprimée, ou son lien a dépassé 7 jours. Demande un nouveau lien.": "This playlist was deleted, or its link is over 7 days old. Ask for a new link.",
  "Lien invalide": "Invalid link", "Cette adresse est incomplète. Vérifie que tu as copié tout le lien.": "This address is incomplete. Make sure you copied the whole link.",
  "Retour à l'accueil": "Back to home", "Playlist partagée": "Shared playlist", "Playlist": "Playlist", "Sans titre": "Untitled",
  "Écouter": "Play", "Aléatoire": "Shuffle", "Partager": "Share", "Ouvrir dans l'app": "Open in the app", "Tout télécharger": "Download all",
  "Lien copié": "Link copied", "Copie impossible": "Could not copy", "Télécharger": "Download",
  "Pas de fichier : écouter sur YouTube": "No file: listen on YouTube", "Aucun son ne correspond.": "No matching song.",
  "Cette playlist est vide.": "This playlist is empty.", "Disponible jusqu'au": "Available until", "à": "at", "son": "song", "sons": "songs",
  "Recherche des paroles…": "Looking for lyrics…",
  "Pas de paroles pour ce titre.": "No lyrics for this track.", "Ce son ne se lit pas dans ce navigateur": "This browser cannot play this song",
  "Téléchargement": "Downloading",
};
const store = {
  get(k, d) { try { return JSON.parse(localStorage.getItem(`4tafy.${k}`)) ?? d; } catch { return d; } },
  set(k, v) { try { localStorage.setItem(`4tafy.${k}`, JSON.stringify(v)); } catch { /* navigation privée */ } },
};
let lang = store.get("lang", (navigator.language || "fr").toLowerCase().startsWith("fr") ? "fr" : "en");
const T = (s) => (lang === "en" && EN[s]) || s;

function applyLang() {
  document.documentElement.lang = lang;
  document.querySelectorAll("[data-t]").forEach((e) => (e.textContent = T(e.dataset.t)));
  document.querySelectorAll("[data-l]").forEach((e) => { const s = T(e.dataset.l); e.setAttribute("aria-label", s); if (e.tagName !== "INPUT") e.title = s; });
  $("lang").textContent = lang === "fr" ? "EN" : "FR";
  $("lang").title = lang === "fr" ? "English" : "Français";
}

// ============================================================================================ outils
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const enc = encodeURIComponent;
const ico = (n) => `<svg aria-hidden="true"><use href="#i-${n}"/></svg>`;
const setIco = (b, n) => b.querySelector("use").setAttribute("href", `#i-${n}`);
const fmt = (s) => {
  s = Math.max(0, Math.floor(s || 0));
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), r = String(s % 60).padStart(2, "0");
  return h ? `${h}:${String(m).padStart(2, "0")}:${r}` : `${m}:${r}`;
};
const songs = (n) => `${n} ${T(n > 1 ? "sons" : "son")}`;
const plain = (s) => String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
const total = (s) => { const h = Math.floor(s / 3600), m = Math.round((s % 3600) / 60); return h ? `${h} h ${m} min` : `${Math.max(1, m)} min`; };
const ytId = (t) => (/(?:v=|youtu\.be\/|shorts\/)([A-Za-z0-9_-]{11})/.exec(t.url || "") || /^Youtube:([A-Za-z0-9_-]{11})$/.exec(t.source_id || "") || [])[1];
const fileName = (t) => `${t.artist ? t.artist + " - " : ""}${t.title || "son"}.${t.audio}`;

// dégradé stable d'après le nom, quand il n'y a pas de pochette (comme sur PC)
const GRADS = [["#5b4be0", "#b9a8f5"], ["#4a5fd0", "#4d1550"], ["#ef5f8c", "#f6cf55"], ["#fa6a2d", "#f5c52a"], ["#0f9a5a", "#7fd6a8"], ["#4fc3de", "#1a2f7a"], ["#c2477a", "#5a4a1a"]];
function grad(name) {
  let h = 0;
  for (const c of String(name)) h = (h * 31 + c.charCodeAt(0)) >>> 0;
  const [a, b] = GRADS[h % GRADS.length];
  return `linear-gradient(135deg, ${a}, ${b})`;
}
function art(url, name) {       // [style, contenu]
  return url ? [`background-image:url('${esc(url)}')`, ""] : [`background-image:${grad(name)}`, ico("note")];
}
function setArt(el, url, name) { const [s, c] = art(url, name); el.style.cssText = s; el.innerHTML = c; }
const artTag = (url, name) => { const [s, c] = art(url, name); return `<span class="art" style="${s}">${c}</span>`; };

let toastTimer;
function toast(text) {
  const t = $("toast");
  t.textContent = text;
  t.classList.add("on");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => t.classList.remove("on"), 2400);
}

// ============================================================================================ profils
// Un profil = un nom, une photo et ses playlists, gardés dans ce navigateur (rien n'est envoyé au site).
const GUEST = "guest";
const profiles = () => store.get("profiles", []);
let me = store.get("me", GUEST);
if (me !== GUEST && !profiles().some((p) => p.id === me)) me = GUEST;
const AV = [["#ff6a5a", "#b0306a"], ["#12c2e9", "#1e3c72"], ["#f7b733", "#fc4a1a"], ["#a18cd1", "#5b247a"], ["#43e97b", "#0f766e"], ["#8ec5fc", "#3b4a9b"]];
function avatar(p, cls = "av") {
  if (p.photo) return `<span class="${cls}" style="background-image:url('${esc(p.photo)}')"></span>`;
  const [a, b] = AV[[...p.id].reduce((n, c) => n + c.charCodeAt(0), 0) % AV.length];
  return `<span class="${cls}" style="background-image:linear-gradient(135deg,${a},${b})">${esc((p.name.trim()[0] || "?").toUpperCase())}</span>`;
}
function drawMe() {
  const p = profiles().find((x) => x.id === me) || { id: GUEST, name: T("Invité") };
  const b = document.createElement("div");
  b.innerHTML = avatar(p);
  $("me").style.cssText = b.firstChild.style.cssText;
  $("me").textContent = b.firstChild.textContent;
}
let whoTimer;
function openWho(intro) {
  const w = $("who");
  clearTimeout(whoTimer);
  w.classList.remove("bye");
  w.classList.toggle("intro", !!intro);
  w.hidden = false;
  app.inert = true;
  drawWho(false);
}
function closeWho() {
  const w = $("who");
  w.classList.add("bye");
  app.inert = false;
  sessionStorage.setItem("4tafy.ok", "1");
  whoTimer = setTimeout(() => (w.hidden = true), 330);
}
function choose(id) {
  me = id;
  store.set("me", id);
  drawMe();
  drawSide();
  if (page) remember(page.code, page.share);       // le partage ouvert rejoint les playlists de ce profil
  else if (location.pathname === "/") drawHome();
  closeWho();
}
function drawWho(edit) {
  const all = profiles(), box = $("w-body");
  box.innerHTML = `<h1 id="w-title">${T("Qui écoute ?")}</h1>
    <p class="lead">${T(all.length ? "Choisis ton profil pour retrouver tes playlists." : "Crée ton profil pour garder tes playlists, dans ce navigateur.")}</p>
    <div class="w-list">${all.map((p, i) => `<button class="w-p" type="button" style="--i:${i + 1}" data-id="${esc(p.id)}">${avatar(p)}${edit ? `<span class="pen">${ico("pen")}</span>` : ""}<b>${esc(p.name)}</b></button>`).join("")}
      ${all.length < 12 ? `<button class="w-p add" type="button" style="--i:${all.length + 1}"><span class="av">${ico("plus")}</span><b>${T("Ajouter")}</b></button>` : ""}</div>
    <div class="w-acts" style="--i:${all.length + 2}">${all.length ? `<button class="btn" id="w-edit" type="button">${T(edit ? "Terminé" : "Gérer les profils")}</button>` : ""}
      ${edit ? "" : `<button class="btn" id="w-guest" type="button">${T("Continuer sans profil")}</button>`}</div>`;
  box.querySelectorAll(".w-p").forEach((b) => (b.onclick = () => {
    if (!b.dataset.id) return editWho(null);
    if (edit) return editWho(all.find((p) => p.id === b.dataset.id));
    b.classList.add("me2");
    b.parentElement.classList.add("pick");
    setTimeout(() => choose(b.dataset.id), 260);
  }));
  if ($("w-edit")) $("w-edit").onclick = () => { $("who").classList.remove("intro"); drawWho(!edit); };
  if ($("w-guest")) $("w-guest").onclick = () => choose(GUEST);
}
function editWho(old) {
  $("who").classList.remove("intro");
  const p = old ? { ...old } : { id: Math.random().toString(36).slice(2, 10), name: "", photo: "" };
  const box = $("w-body");
  box.innerHTML = `<h1 id="w-title">${T(old ? "Modifier le profil" : "Nouveau profil")}</h1>
    <form class="w-form"><div id="w-av"></div>
      <div class="w-acts"><button class="btn" id="w-photo" type="button">${T("Choisir une photo")}</button><button class="btn" id="w-nophoto" type="button">${T("Enlever la photo")}</button></div>
      <input id="w-file" type="file" accept="image/*" hidden>
      <input id="w-name" type="text" maxlength="24" autocomplete="off" placeholder="${T("Ton prénom")}" aria-label="${T("Ton prénom")}" value="${esc(p.name)}">
      <div class="w-acts"><button class="btn w" type="submit">${T("Enregistrer")}</button><button class="btn" id="w-no" type="button">${T("Annuler")}</button></div>
      ${old ? `<button class="btn red" id="w-del" type="button">${T("Supprimer le profil")}</button>` : ""}</form>`;
  const name = $("w-name");
  const draw = () => { $("w-av").innerHTML = avatar({ ...p, name: name.value }); $("w-nophoto").hidden = !p.photo; };
  draw();
  name.oninput = draw;
  name.focus();
  $("w-photo").onclick = () => $("w-file").click();
  $("w-nophoto").onclick = () => { p.photo = ""; draw(); };
  $("w-file").onchange = async () => {
    const f = $("w-file").files[0];
    if (!f) return;
    try { p.photo = await square(f); draw(); } catch { toast(T("Cette image ne s'ouvre pas")); }
  };
  $("w-no").onclick = () => drawWho(!!old);
  box.querySelector("form").onsubmit = (e) => {
    e.preventDefault();
    p.name = name.value.trim();
    if (!p.name) return name.focus();
    const all = profiles();
    if (old) {
      store.set("profiles", all.map((x) => (x.id === p.id ? p : x)));
      drawMe();
      return drawWho(false);
    }
    store.set("profiles", [...all, p]);
    if (!all.length) {                       // premier profil : il reprend les playlists déjà ouvertes sans profil
      store.set(`lists.${p.id}`, store.get(`lists.${GUEST}`, []));
      store.set(`lists.${GUEST}`, []);
    }
    choose(p.id);
  };
  if (old) $("w-del").onclick = () => {
    const b = $("w-del");
    if (!b.dataset.sure) { b.dataset.sure = 1; b.textContent = T("Toucher encore pour supprimer"); return; }
    store.set("profiles", profiles().filter((x) => x.id !== p.id));
    try { localStorage.removeItem(`4tafy.lists.${p.id}`); } catch { /* rien */ }
    if (me === p.id) { me = GUEST; store.set("me", GUEST); drawMe(); drawSide(); if (!page) route(); }
    drawWho(false);
  };
}
async function square(file) {                // photo recadrée au carré, 192 px
  const url = URL.createObjectURL(file);
  try {
    const img = new Image();
    img.src = url;
    await img.decode();
    const s = Math.min(img.naturalWidth, img.naturalHeight), c = document.createElement("canvas");
    c.width = c.height = 192;
    c.getContext("2d").drawImage(img, (img.naturalWidth - s) / 2, (img.naturalHeight - s) / 2, s, s, 0, 0, 192, 192);
    return c.toDataURL("image/jpeg", .86);
  } finally { URL.revokeObjectURL(url); }
}

// ============================================================================================ playlists ouvertes
// [{code, p, name, n, cover, expires}] : gardées dans ce navigateur ; celles dont le lien est fini disparaissent.
const lists = () => `lists.${me}`;
const library = () => store.get(lists(), []).filter((l) => l.expires > Date.now());
const listUrl = (l) => `/s/${l.code}${l.p ? `?p=${l.p}` : ""}`;
function remember(code, share) {
  const mine = share.playlists.map((p, i) => ({ code, p: i, name: p.name, n: p.items.length, cover: p.cover, expires: share.expires }));
  const old = library();
  const known = old.some((l) => l.code === code);
  store.set(lists(), known ? old.flatMap((l) => (l.code !== code ? [l] : l === old.find((x) => x.code === code) ? mine : [])) : [...mine, ...old].slice(0, 60));
  drawSide();
}
function forget(code) {
  store.set(lists(), library().filter((l) => l.code !== code));
  drawSide();
}
function drawSide() {
  const mine = library();
  $("s-cap").hidden = !mine.length;
  $("s-lists").innerHTML = mine.map((l) => `<a class="item" data-nav href="${listUrl(l)}">${artTag(l.cover, l.name)}<span>${esc(l.name)}</span></a>`).join("");
  markSide();
}
function markSide() {
  const here = location.pathname + location.search;
  document.querySelectorAll(".side .item").forEach((a) => a.classList.toggle("on", a.getAttribute("href") === here));
}

// ============================================================================================ partages
const shares = new Map();
async function getShare(code) {
  if (shares.has(code)) return shares.get(code);
  let r;
  try { r = await fetch(`/s/${code}/manifest`, { cache: "no-store" }); } catch { throw "offline"; }
  if (r.status === 409) throw "pending";
  if (r.status === 404 || r.status === 410) throw "gone";
  if (!r.ok) throw "offline";
  const m = await r.json();
  const base = `/s/${code}`;
  const share = {
    code, expires: m.expires || Date.now() + 86400000,
    playlists: (m.playlists || []).map((p) => {
      const items = (p.tracks || []).filter((id) => m.tracks[id]).map((id) => {
        const t = m.tracks[id];
        return {
          key: `${code}/${id}`, title: t.title || "", artist: t.artist || "", album: t.album || "", duration: t.duration || 0,
          audio: t.audio || "", yt: ytId(t), src: t.audio ? `${base}/audio/${enc(id)}` : "", cover: t.cover ? `${base}/cover/${enc(id)}` : "",
        };
      });
      const cover = p.cover ? `${base}/plcover/${enc(p.id)}` : (items.find((t) => t.cover) || {}).cover || "";
      return { name: p.name || T("Playlist"), items, cover };
    }),
  };
  shares.set(code, share);
  return share;
}
const codeOf = (text) => {
  const s = String(text).trim();
  return (/\/s\/([A-Za-z0-9]{10})(?![A-Za-z0-9])/.exec(s) || /[?&]k=([A-Za-z0-9]{10})(?![A-Za-z0-9])/.exec(s) || (CODE.test(s) ? [0, s] : []))[1];
};

// ============================================================================================ pages
let page = null;               // playlist affichée : { code, p, share, pl }
let visit = 0, retry;

function go(url) { history.pushState(null, "", url); route(); }
addEventListener("popstate", () => { closeNow(); route(); });
document.addEventListener("click", (e) => {
  const a = e.target.closest("a[data-nav]");
  if (!a || e.ctrlKey || e.metaKey || e.shiftKey || e.button) return;
  e.preventDefault();
  closeNow();
  if (a.getAttribute("href") !== location.pathname + location.search) go(a.getAttribute("href"));
});

async function route() {
  const n = ++visit;
  clearTimeout(retry);
  page = null;
  $("q").value = "";
  $("main").scrollTop = 0;
  markSide();
  const parts = location.pathname.split("/").filter(Boolean);
  if (parts[0] !== "s") { drawHome(); return; }
  setSearch(true);
  const code = parts[1] || "";
  if (!CODE.test(code)) return message("Lien invalide", "Cette adresse est incomplète. Vérifie que tu as copié tout le lien.");
  if (!shares.has(code)) show(`<p class="empty">${T("Chargement…")}</p>`);
  try {
    const share = await getShare(code);
    if (n !== visit) return;
    if (!share.playlists.length) throw "gone";
    remember(code, share);
    const p = Math.min(Math.max(0, Number(new URLSearchParams(location.search).get("p")) | 0), share.playlists.length - 1);
    page = { code, p, share, pl: share.playlists[p] };
    drawList();
  } catch (e) {
    if (n !== visit) return;
    if (e === "pending") {
      message("Envoi en cours…", "Les sons sont encore en train d'arriver. La page s'ouvre toute seule dès que c'est prêt.", false);
      retry = setTimeout(() => n === visit && route(), 3000);
    } else if (e === "gone") {
      forget(code);
      message("Lien expiré", "Cette playlist a été supprimée, ou son lien a dépassé 7 jours. Demande un nouveau lien.");
    } else {
      if (typeof e !== "string") console.error(e);
      message("Pas de connexion", "Vérifie ta connexion internet, puis recharge la page.");
    }
  }
}

function show(html) {
  view.innerHTML = html;
  view.style.animation = "none";
  void view.offsetWidth;
  view.style.animation = "";
}
function message(title, text, back = true) {
  document.title = `${T(title)} · 4tafy`;
  show(`<h1>${T(title)}</h1><p class="lead">${T(text)}</p>${back ? `<p style="margin-top:22px"><a class="btn" href="/" data-nav>${ico("home")}${T("Retour à l'accueil")}</a></p>` : ""}`);
}
function setSearch(inList) {
  const q = $("q");
  q.parentElement.hidden = !inList;          // l'accueil a son propre champ
  q.dataset.mode = inList ? "list" : "link";
  q.placeholder = T(inList ? "Chercher dans la playlist" : "Colle un lien de partage");
  q.setAttribute("aria-label", q.placeholder);
}

function drawHome() {
  setSearch(false);
  document.title = "4tafy web";
  const h = new Date().getHours();
  const hello = h < 5 || h >= 23 ? "Bonne nuit" : h < 12 ? "Bonjour" : h < 18 ? "Bon après-midi" : "Bonsoir";
  const mine = library();
  show(`<h1>${T(hello)}</h1>
    <p class="lead">${T("Écoute les playlists qu'on t'envoie, sans rien installer.")}</p>
    <form class="open" id="open"><input id="open-q" type="text" autocomplete="off" spellcheck="false" placeholder="${esc(T("Colle ici un lien de partage 4tafy"))}" aria-label="${esc(T("Colle ici un lien de partage 4tafy"))}">
      <button class="btn w" type="submit">${T("Ouvrir")}</button></form>
    <p class="err" id="open-err" hidden>${T("Ce n'est pas un lien de partage 4tafy.")}</p>
    ${mine.length ? `<h2>${T("Tes playlists")}</h2><div class="grid">${mine.map((l) => `<a class="pl" data-nav href="${listUrl(l)}">${artTag(l.cover, l.name)}<b>${esc(l.name)}</b><span class="m">${songs(l.n)}</span></a>`).join("")}</div>` : ""}
    <h2>${T("Partager une playlist")}</h2>
    <ol class="steps">
      <li><b>${T("Ouvre 4tafy")}</b>${T("Sur ton PC ou ton iPhone, avec tes sons dedans.")}</li>
      <li><b>${T("Crée le lien")}</b>${T("Dans le menu d'une playlist, choisis « Partager ».")}</li>
      <li><b>${T("Envoie-le")}</b>${T("Celui qui l'ouvre écoute ici, tout de suite, pendant 7 jours.")}</li>
    </ol>
    <p class="get2"><a class="btn" href="https://4tafy.1fame.workers.dev">${ico("dl")}${T("Installer 4tafy")}</a></p>`);
  $("open").onsubmit = (e) => {
    e.preventDefault();
    openLink($("open-q").value);
  };
}
function openLink(text) {
  const code = codeOf(text);
  if (code) return go(`/s/${code}`);
  if ($("open-err")) $("open-err").hidden = false;
  else toast(T("Ce n'est pas un lien de partage 4tafy."));
}

function drawList() {
  setSearch(true);
  const { code, p, share, pl } = page;
  const secs = pl.items.reduce((s, t) => s + t.duration, 0);
  const playable = pl.items.some((t) => t.src);
  const d = new Date(share.expires), loc = lang === "fr" ? "fr-FR" : "en-GB";
  const until = `${T("Disponible jusqu'au")} ${d.toLocaleDateString(loc, { day: "numeric", month: "long" })} ${T("à")} ${d.toLocaleTimeString(loc, { hour: "2-digit", minute: "2-digit" })}`;
  const appUrl = `fourtafy://recevoir?u=${enc(`${location.origin}/s/${code}`)}&k=${code}`;
  document.title = `${pl.name} · 4tafy`;
  show(`<div class="head" id="head">${artTag(pl.cover, pl.name)}
      <div class="hi"><p class="kick">${T("Playlist partagée")}</p><h1>${esc(pl.name)}</h1>
        <p class="meta">${songs(pl.items.length)}${secs ? ` · ${total(secs)}` : ""}<br>${until}</p></div></div>
    <div class="acts">
      <button class="btn w" id="a-play" type="button" ${playable ? "" : "disabled"}>${ico("play")}<span>${T("Écouter")}</span></button>
      <button class="btn" id="a-shuf" type="button" ${playable ? "" : "disabled"}>${ico("shuf")}${T("Aléatoire")}</button>
      <button class="btn" id="a-share" type="button">${ico("share")}${T("Partager")}</button>
      ${playable ? `<button class="btn" id="a-all" type="button">${ico("dl")}<span>${T("Tout télécharger")}</span></button>` : ""}
      <a class="btn" href="${esc(appUrl)}">${ico("phone")}${T("Ouvrir dans l'app")}</a>
    </div>
    ${share.playlists.length > 1 ? `<nav class="chips">${share.playlists.map((x, i) => `<a data-nav class="${i === p ? "on" : ""}" href="${listUrl({ code, p: i })}">${esc(x.name)}</a>`).join("")}</nav>` : ""}
    <ol class="tracks" id="tracks"></ol>
    <p class="empty" id="none" hidden></p>`);
  drawTracks("");
  $("a-play").onclick = () => (playingHere() ? toggle() : playList(pl.items, shuffle ? -1 : 0));
  $("a-shuf").onclick = () => { setShuffle(true); playList(pl.items, -1); };
  $("a-share").onclick = shareLink;
  if ($("a-all")) $("a-all").onclick = downloadAll;
  tint(pl.cover);
  marks();
}

function drawTracks(search) {
  const q = plain(search).trim();
  const rows = page.pl.items.map((t, i) => [t, i]).filter(([t]) => !q || plain(`${t.title} ${t.artist} ${t.album}`).includes(q));
  $("tracks").innerHTML = rows.map(([t, i]) => {
    const act = t.src
      ? `<a class="ib" href="${t.src}?dl=${enc(fileName(t))}" download title="${T("Télécharger")}" aria-label="${T("Télécharger")}">${ico("dl")}</a>`
      : t.yt ? `<a class="ib" href="https://www.youtube.com/watch?v=${t.yt}" target="_blank" rel="noopener" title="${T("Pas de fichier : écouter sur YouTube")}" aria-label="${T("Pas de fichier : écouter sur YouTube")}">${ico("ext")}</a>` : "<span></span>";
    return `<li class="tr${t.src ? "" : " off"}" data-i="${i}" data-k="${esc(t.key)}"${t.src ? ' tabindex="0" role="button"' : ""}><span class="n"><i>${i + 1}</i>${t.src ? ico("play") : ""}</span>${artTag(t.cover, t.title + t.artist)}
      <span class="t2"><b>${esc(t.title || T("Sans titre"))}</b><span>${esc(t.artist)}</span></span><span class="al">${esc(t.album)}</span><span class="d">${t.duration ? fmt(t.duration) : ""}</span>${act}</li>`;
  }).join("");
  $("none").hidden = rows.length > 0;
  $("none").textContent = T(q ? "Aucun son ne correspond." : "Cette playlist est vide.");
  marks();
}
view.addEventListener("click", (e) => {
  const row = e.target.closest(".tr");
  if (!row || row.classList.contains("off") || e.target.closest("a")) return;
  const t = page.pl.items[row.dataset.i];
  if (current() === t) toggle();
  else playList(page.pl.items, Number(row.dataset.i));
});
view.addEventListener("keydown", (e) => {
  if ((e.key === "Enter" || e.key === " ") && e.target.classList.contains("tr")) { e.preventDefault(); e.target.click(); }
});

// couleur douce derrière l'en-tête, tirée de la pochette
function tint(url) {
  const head = $("head");
  if (!url) return head.style.setProperty("--tint", "rgba(255,255,255,.07)");
  const img = new Image();
  img.onload = () => {
    try {
      const c = document.createElement("canvas");
      c.width = c.height = 8;
      const x = c.getContext("2d");
      x.drawImage(img, 0, 0, 8, 8);
      const d = x.getImageData(0, 0, 8, 8).data;
      let r = 0, g = 0, b = 0;
      for (let i = 0; i < d.length; i += 4) { r += d[i]; g += d[i + 1]; b += d[i + 2]; }
      const n = d.length / 4;
      head.style.setProperty("--tint", `rgba(${r / n | 0},${g / n | 0},${b / n | 0},.34)`);
    } catch { /* sans couleur, tant pis */ }
  };
  img.src = url;
}

async function shareLink() {
  const url = `${location.origin}${listUrl(page)}`;
  if (navigator.share && matchMedia("(pointer: coarse)").matches) {
    try { await navigator.share({ title: page.pl.name, url }); } catch { /* fermé */ }
    return;
  }
  try { await navigator.clipboard.writeText(url); toast(T("Lien copié")); } catch { toast(T("Copie impossible")); }
}

async function downloadAll() {
  const b = $("a-all"), label = b.querySelector("span"), items = page.pl.items.filter((t) => t.src);
  b.disabled = true;
  for (let i = 0; i < items.length; i++) {
    label.textContent = `${T("Téléchargement")} ${i + 1} / ${items.length}`;
    const a = document.createElement("a");
    a.href = `${items[i].src}?dl=${enc(fileName(items[i]))}`;
    a.download = "";
    document.body.append(a);
    a.click();
    a.remove();
    await new Promise((r) => setTimeout(r, 900));      // un par un : les navigateurs bloquent les rafales
  }
  label.textContent = T("Tout télécharger");
  b.disabled = false;
}

$("q").addEventListener("input", () => page && $("tracks") && drawTracks($("q").value));
$("q").addEventListener("keydown", (e) => {
  if (e.key !== "Enter") return;
  if ($("q").dataset.mode === "link" || codeOf($("q").value)) openLink($("q").value);
});

// ============================================================================================ lecture
let items = [];                // playlist en cours (sons lisibles)
let order = [], at = -1;       // ordre de lecture et position dedans
let shuffle = store.get("shuffle", false), repeat = store.get("repeat", 0);     // 0 non, 1 tout, 2 le titre
let errors = 0, seeking = false;
const current = () => items[order[at]];
const playingHere = () => !!page && !!current() && page.pl.items.includes(current());

function mix(first) {          // ordre au hasard ; « first » reste en tête
  const o = items.map((_, i) => i).filter((i) => i !== first);
  for (let i = o.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [o[i], o[j]] = [o[j], o[i]]; }
  return first >= 0 ? [first, ...o] : o;
}
function playList(all, index) {     // index -1 : au hasard
  const start = all[index];
  items = all.filter((t) => t.src);
  if (!items.length) return;
  const i = start ? items.indexOf(start) : -1;
  if (shuffle) { order = mix(i); at = 0; } else { order = items.map((_, k) => k); at = Math.max(0, i); }
  errors = 0;
  load();
}
function load() {
  const t = current();
  if (!t) return;
  audio.src = t.src;
  audio.play().catch(() => {});
  $("bar").hidden = false;
  $("b-title").textContent = $("n-title").textContent = t.title || T("Sans titre");
  $("b-artist").textContent = $("n-artist").textContent = t.artist;
  setArt($("b-art"), t.cover, t.title + t.artist);
  setArt($("n-art"), t.cover, t.title + t.artist);
  $("n-bg").style.backgroundImage = t.cover ? `url('${t.cover}')` : grad(t.title + t.artist);
  progress();
  marks();
  if (!$("now").hidden) lyrics();
  if ("mediaSession" in navigator) {
    navigator.mediaSession.metadata = new MediaMetadata({ title: t.title, artist: t.artist, album: t.album, artwork: t.cover ? [{ src: new URL(t.cover, location).href }] : [] });
  }
}
function toggle() { if (current()) audio.paused ? audio.play().catch(() => {}) : audio.pause(); }
function next(auto) {
  if (auto && repeat === 2) { audio.currentTime = 0; return audio.play().catch(() => {}); }
  if (at + 1 < order.length) at++;
  else if (repeat || !auto) { if (shuffle) order = mix(-1); at = 0; } else return;
  load();
}
function prev() {
  if (audio.currentTime > 3 || at <= 0) { audio.currentTime = 0; return; }
  at--;
  load();
}
function setShuffle(on) {
  shuffle = on;
  store.set("shuffle", on);
  if (items.length && at >= 0) {
    const i = order[at];
    if (on) { order = mix(i); at = 0; } else { order = items.map((_, k) => k); at = i; }
  }
  marks();
}
function marks() {             // tout ce qui dépend du son en cours ou de lecture / pause
  const t = current(), on = !!t && !audio.paused;
  setIco($("b-play"), on ? "pause" : "play");
  $("b-play").setAttribute("aria-label", T(on ? "Pause" : "Lecture"));
  $("b-play").title = T(on ? "Pause" : "Lecture");
  $("b-shuf").classList.toggle("on", shuffle);
  $("b-shuf").setAttribute("aria-pressed", shuffle);
  $("b-rep").classList.toggle("on", repeat > 0);
  $("b-rep").classList.toggle("one", repeat === 2);
  document.querySelectorAll(".tr").forEach((r) => {
    const mine = !!t && r.dataset.k === t.key;
    r.classList.toggle("on", mine);
    if (r.querySelector(".n use")) setIco(r.querySelector(".n"), mine && on ? "pause" : "play");
  });
  if ($("a-play")) {
    const here = playingHere() && on;
    setIco($("a-play"), here ? "pause" : "play");
    $("a-play").querySelector("span").textContent = T(here ? "Pause" : "Écouter");
    $("a-shuf").classList.toggle("lit", shuffle);
  }
}
const fill = (r) => r.style.setProperty("--p", `${((r.value - r.min) / (r.max - r.min)) * 100}%`);
function progress() {
  const d = Number.isFinite(audio.duration) && audio.duration || current()?.duration || 0;
  const s = $("b-pos");
  if (!seeking) s.value = d ? Math.round((audio.currentTime / d) * 1000) : 0;
  fill(s);
  $("b-cur").textContent = fmt(seeking ? (s.value / 1000) * d : audio.currentTime);
  $("b-dur").textContent = fmt(d);
}

audio.addEventListener("play", marks);
audio.addEventListener("pause", marks);
audio.addEventListener("playing", () => (errors = 0));
audio.addEventListener("ended", () => next(true));
audio.addEventListener("timeupdate", () => { progress(); follow(); });
audio.addEventListener("durationchange", progress);
audio.addEventListener("error", () => {
  if (!current()) return;
  toast(T("Ce son ne se lit pas dans ce navigateur"));
  if (++errors < Math.min(5, order.length) && at + 1 < order.length) setTimeout(() => next(true), 900);
});
$("b-pos").addEventListener("input", () => { seeking = true; progress(); });
$("b-pos").addEventListener("change", () => {
  const d = Number.isFinite(audio.duration) && audio.duration;
  if (d) audio.currentTime = ($("b-pos").value / 1000) * d;
  seeking = false;
});
$("b-play").onclick = toggle;
$("b-prev").onclick = prev;
$("b-next").onclick = () => next(false);
$("b-shuf").onclick = () => setShuffle(!shuffle);
$("b-rep").onclick = () => { repeat = (repeat + 1) % 3; store.set("repeat", repeat); marks(); };

const vol = $("b-vol");
function setVol(v, save = true) {
  audio.volume = (v / 100) ** 2;       // réglage plus fin dans les faibles volumes
  audio.muted = v === 0;
  vol.value = v;
  fill(vol);
  setIco($("b-mute"), v ? "vol" : "mute");
  if (save && v) store.set("volume", v);
}
vol.addEventListener("input", () => setVol(Number(vol.value)));
$("b-mute").onclick = () => setVol(Number(vol.value) ? 0 : store.get("volume", 100));
setVol(store.get("volume", 100), false);

if ("mediaSession" in navigator) {
  const ms = (k, f) => { try { navigator.mediaSession.setActionHandler(k, f); } catch { /* touche non gérée */ } };
  ms("play", () => audio.play()); ms("pause", () => audio.pause());
  ms("previoustrack", prev); ms("nexttrack", () => next(false));
  ms("seekto", (d) => (audio.currentTime = d.seekTime));
}
document.addEventListener("keydown", (e) => {
  if (!$("who").hidden) { if (e.key === "Escape" && sessionStorage.getItem("4tafy.ok")) closeWho(); return; }
  if (e.key === "Escape") return closeNow();
  if (!current() || e.ctrlKey || e.metaKey || e.altKey || /INPUT|BUTTON|A/.test(e.target.tagName) || e.target.classList?.contains("tr")) return;
  if (e.code === "Space") { e.preventDefault(); toggle(); }
  else if (e.key === "ArrowRight") audio.currentTime = Math.min(audio.currentTime + 5, audio.duration || 0);
  else if (e.key === "ArrowLeft") audio.currentTime = Math.max(0, audio.currentTime - 5);
});

// ============================================================================================ écran du titre + paroles
const small = matchMedia("(max-width: 680px)");
function openNow(withLyrics) {
  if (!current()) return;
  $("now").hidden = false;
  app.classList.add("full");
  app.classList.toggle("lyr", withLyrics);
  $("b-ly").classList.toggle("on", withLyrics || !small.matches);
  lyrics();
}
function closeNow() {
  $("now").hidden = true;
  app.classList.remove("full", "lyr");
  $("b-ly").classList.remove("on");
}
$("n-close").onclick = closeNow;
$("b-info").onclick = () => ($("now").hidden ? openNow(false) : small.matches ? openNow(false) : closeNow());
$("b-ly").onclick = () => {
  if ($("now").hidden) openNow(true);
  else if (small.matches) openNow(!app.classList.contains("lyr"));
  else closeNow();
};

const lyCache = new Map();
let lines = [], lineAt = -1, lyKey = "", handsOff = 0;
const cleanTitle = (s) => s.replace(/\s*[([](?:official|officiel|clip|audio|video|vidéo|lyrics?|paroles|visuali[sz]er|hd|hq|4k)[^)\]]*[)\]]/gi, "").trim();
const cleanArtist = (s) => s.replace(/\s*-\s*topic$/i, "").replace(/VEVO$/, "").split(/,| feat\.? | ft\.? | & /i)[0].trim();

async function findLyrics(t) {
  const q = (path, o) => fetch(`https://lrclib.net/api/${path}?${new URLSearchParams(o)}`, { signal: AbortSignal.timeout(12000) }).then((r) => (r.ok ? r.json() : null));
  let title = cleanTitle(t.title), artist = cleanArtist(t.artist);
  const cut = / [-–] /.exec(title);       // « Artiste - Titre » dans le titre (vidéos YouTube)
  if (cut && (!artist || plain(title).startsWith(plain(artist)))) { artist = artist || title.slice(0, cut.index); title = title.slice(cut.index + 3); }
  if (!title) return null;
  let r = artist && t.duration ? await q("get", { artist_name: artist, track_name: title, duration: Math.round(t.duration) }).catch(() => null) : null;
  if (!r?.syncedLyrics) {
    const all = (await q("search", artist ? { track_name: title, artist_name: artist } : { q: title })) || [];
    const near = all.filter((x) => !t.duration || Math.abs(x.duration - t.duration) < 6);
    r = near.find((x) => x.syncedLyrics) || r || near.find((x) => x.plainLyrics) || null;
  }
  return r;
}
function parseLrc(text) {
  const out = [];
  for (const l of text.split("\n")) {
    const times = [...l.matchAll(/\[(\d+):(\d+(?:\.\d+)?)\]/g)];
    const words = l.replace(/\[[^\]]*\]/g, "").trim();
    if (words) for (const m of times) out.push([m[1] * 60 + Number(m[2]), words]);
  }
  return out.sort((a, b) => a[0] - b[0]);
}
async function lyrics() {
  const t = current(), box = $("ly");
  if (lyKey === t.key) return follow(true);
  lyKey = t.key;
  lines = [];
  lineAt = -1;
  const say = (s) => { box.className = "ly"; box.innerHTML = `<div class="none">${T(s)}</div>`; };
  say("Recherche des paroles…");
  let r = lyCache.get(t.key);
  if (r === undefined) {
    try { r = await findLyrics(t); lyCache.set(t.key, r); } catch { r = null; }
  }
  if (lyKey !== t.key) return;
  if (r?.syncedLyrics) lines = parseLrc(r.syncedLyrics);
  if (lines.length) {
    box.className = "ly sync";
    box.innerHTML = lines.map(([, w], i) => `<p data-i="${i}">${esc(w)}</p>`).join("");
    box.scrollTop = 0;
    follow(true);
  } else if (r?.plainLyrics) {
    box.className = "ly plain";
    box.innerHTML = r.plainLyrics.split("\n").map((w) => `<p>${esc(w)}</p>`).join("");
    box.scrollTop = 0;
  } else say("Pas de paroles pour ce titre.");
}
function follow(force) {
  if (!lines.length || $("now").hidden || lyKey !== current()?.key) return;
  let i = -1;
  while (i + 1 < lines.length && lines[i + 1][0] <= audio.currentTime + .15) i++;
  if (i === lineAt && !force) return;
  lineAt = i;
  const box = $("ly"), ps = box.children;
  for (let k = 0; k < ps.length; k++) ps[k].classList.toggle("on", k === i);
  if (i >= 0 && Date.now() > handsOff) box.scrollTo({ top: ps[i].offsetTop - box.clientHeight * .42, behavior: force ? "auto" : "smooth" });
}
addEventListener("resize", () => follow(true));
for (const ev of ["wheel", "touchmove"]) $("ly").addEventListener(ev, () => (handsOff = Date.now() + 4000), { passive: true });
$("ly").addEventListener("click", (e) => {
  const p = e.target.closest(".sync p");
  if (p) { handsOff = 0; audio.currentTime = lines[p.dataset.i][0]; audio.play().catch(() => {}); }
});

// ============================================================================================ départ
$("lang").onclick = () => {
  lang = lang === "fr" ? "en" : "fr";
  store.set("lang", lang);
  applyLang();
  lyKey = "";
  if (!$("now").hidden) lyrics();
  drawMe();
  if (page) drawList(); else route();
  marks();
};
$("me").onclick = () => openWho(false);
applyLang();
drawMe();
drawSide();
route();
marks();
// à l'ouverture : « Qui écoute ? ». Sur un lien reçu, on ne fait pas attendre : seulement s'il y a un choix à faire.
if (!sessionStorage.getItem("4tafy.ok") && (location.pathname === "/" || profiles().length > 1)) openWho(true);
