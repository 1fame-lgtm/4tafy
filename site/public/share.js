// Page d'un partage : lit le manifeste envoyé par 4tafy sur PC, affiche les playlists, lecture et téléchargement.
const $ = (id) => document.getElementById(id);
const code = location.pathname.split("/").filter(Boolean)[1] || "";
const base = `/s/${code}`;
const audio = $("audio");
let queue = [];          // sons lisibles, dans l'ordre affiché
let cur = -1;

const fmt = (s) => {
  s = Math.max(0, Math.round(s || 0));
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), r = String(s % 60).padStart(2, "0");
  return h ? `${h}:${String(m).padStart(2, "0")}:${r}` : `${m}:${r}`;
};
const plural = (n, one, many) => `${n} ${n > 1 ? many : one}`;
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const fileName = (t) => `${t.artist ? t.artist + " - " : ""}${t.title || "son"}.${t.audio}`;
const ytId = (t) => (/(?:v=|youtu\.be\/|shorts\/)([A-Za-z0-9_-]{11})/.exec(t.url || "") || /^Youtube:([A-Za-z0-9_-]{11})$/.exec(t.source_id || "") || [])[1];

$("app").href = `fourtafy://recevoir?u=${encodeURIComponent(location.origin + base)}&k=${code}`;
$("copy").onclick = async () => {
  const b = $("copy");
  try { await navigator.clipboard.writeText(location.origin + base); b.lastChild.textContent = "Lien copié"; }
  catch { b.lastChild.textContent = "Copie impossible"; }
  setTimeout(() => (b.lastChild.textContent = "Copier le lien"), 1800);
};

function showError(title, text) {
  $("title").textContent = title;
  $("meta").textContent = "";
  $("msg").hidden = false;
  $("msg").innerHTML = `<b>${esc(title)}</b>${esc(text)}`;
  document.querySelector(".actions").hidden = true;
  document.title = `${title} · 4tafy`;
}

async function load(attempt = 0) {
  let r;
  try {
    r = await fetch(`${base}/manifest`, { cache: "no-store" });
  } catch {
    return showError("Pas de connexion", "Vérifie ta connexion internet puis recharge la page.");
  }
  if (r.status === 409 && attempt < 40) {     // le PC est encore en train d'envoyer les sons
    $("title").textContent = "Envoi en cours…";
    $("meta").textContent = "Le PC envoie encore les sons, la page se met à jour toute seule.";
    return setTimeout(() => load(attempt + 1), 3000);
  }
  if (!r.ok) return showError("Lien expiré", "Ce partage n'existe plus : il a été supprimé ou il a dépassé 7 jours. Demande un nouveau lien.");
  render(await r.json());
}

function render(m) {
  const pls = m.playlists || [];
  const tracks = m.tracks || {};
  const total = pls.reduce((n, p) => n + p.tracks.length, 0);
  const secs = pls.reduce((n, p) => n + p.tracks.reduce((s, id) => s + (tracks[id]?.duration || 0), 0), 0);
  const title = pls.length === 1 ? pls[0].name || "Playlist" : plural(pls.length, "playlist", "playlists");
  $("title").textContent = title;
  $("kind").textContent = "Partagé avec 4tafy";
  $("meta").textContent = `${plural(total, "son", "sons")} · ${fmt(secs)}`;
  document.title = `${title} · 4tafy`;
  if (m.expires) {
    const d = new Date(m.expires);
    $("exp").textContent = ` le ${d.toLocaleDateString("fr-FR", { day: "numeric", month: "long" })} à ${d.toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" })}`;
  }
  const firstCover = pls.find((p) => p.cover);
  const firstTrackCover = Object.entries(tracks).find(([, t]) => t.cover);
  const coverUrl = firstCover ? `${base}/plcover/${encodeURIComponent(firstCover.id)}` : firstTrackCover ? `${base}/cover/${encodeURIComponent(firstTrackCover[0])}` : "";
  if (coverUrl) $("cover").innerHTML = `<img src="${coverUrl}" alt="">`;

  const lists = $("lists");
  const seen = new Set();
  queue = [];
  for (const p of pls) {
    const h = document.createElement("h2");
    h.className = "pl-h";
    h.innerHTML = `${esc(p.name || "Playlist")}<span>${plural(p.tracks.length, "son", "sons")}</span>`;
    if (pls.length > 1) lists.append(h);
    const ol = document.createElement("ol");
    ol.className = "tracks";
    p.tracks.forEach((id, i) => {
      const t = tracks[id];
      if (!t) return;
      const li = document.createElement("li");
      li.className = "tr";
      const art = t.cover ? `style="background-image:url('${base}/cover/${encodeURIComponent(id)}')"` : "";
      const yt = ytId(t);
      let actions;
      if (t.audio) {
        const q = queue.length;
        if (!seen.has(id)) seen.add(id);
        queue.push({ id, t, li });
        li.dataset.q = q;
        const dl = `${base}/audio/${encodeURIComponent(id)}?dl=${encodeURIComponent(fileName(t))}`;
        actions = `<button class="ib" type="button" data-play="${q}" aria-label="Écouter"><svg><use href="#i-play"/></svg></button>
          <a class="ib" href="${dl}" download aria-label="Télécharger"><svg><use href="#i-dl"/></svg></a>`;
      } else if (yt) {
        actions = `<a class="ib" href="https://www.youtube.com/watch?v=${yt}" rel="noopener" target="_blank" aria-label="Écouter sur YouTube" title="Pas de fichier : écouter sur YouTube"><svg><use href="#i-yt"/></svg></a>`;
      } else {
        actions = `<span class="ib off"><svg><use href="#i-play"/></svg></span>`;
      }
      li.innerHTML = `<span class="n">${i + 1}</span><span class="a" ${art}></span>
        <span class="t"><b>${esc(t.title || "Sans titre")}</b><span>${esc(t.artist || "")}</span></span>
        <span class="d">${t.duration ? fmt(t.duration) : ""}</span><span class="x">${actions}</span>`;
      ol.append(li);
    });
    lists.append(ol);
  }
  lists.addEventListener("click", (e) => {
    const b = e.target.closest("[data-play]");
    if (b) play(Number(b.dataset.play));
  });
  if (queue.length) {
    $("playall").disabled = false;
    $("all").disabled = false;
  }
  $("playall").onclick = () => play(cur >= 0 ? cur : 0);
  $("all").onclick = downloadAll;
}

// ------------------------------------------------------------------------------------------ lecteur
function play(i) {
  if (i < 0 || i >= queue.length) return;
  if (i === cur) return toggle();
  queue[cur]?.li.classList.remove("on");
  cur = i;
  const { id, t, li } = queue[i];
  li.classList.add("on");
  audio.src = `${base}/audio/${encodeURIComponent(id)}`;
  audio.play().catch(() => {});
  $("player").hidden = false;
  $("p-title").textContent = t.title || "Sans titre";
  $("p-artist").textContent = t.artist || "";
  $("p-art").style.backgroundImage = t.cover ? `url('${base}/cover/${encodeURIComponent(id)}')` : "";
  if ("mediaSession" in navigator) {
    navigator.mediaSession.metadata = new MediaMetadata({
      title: t.title || "", artist: t.artist || "", album: t.album || "",
      artwork: t.cover ? [{ src: `${base}/cover/${encodeURIComponent(id)}` }] : [],
    });
  }
}
function toggle() { audio.paused ? audio.play().catch(() => {}) : audio.pause(); }
const icon = () => ($("p-play").innerHTML = `<svg><use href="#i-${audio.paused ? "play" : "pause"}"/></svg>`);
audio.addEventListener("play", icon);
audio.addEventListener("pause", icon);
audio.addEventListener("ended", () => (cur + 1 < queue.length ? play(cur + 1) : icon()));
audio.addEventListener("timeupdate", () => {
  $("p-cur").textContent = fmt(audio.currentTime);
  $("p-dur").textContent = fmt(audio.duration || queue[cur]?.t.duration);
  if (!seeking && audio.duration) $("p-seek").value = Math.round((audio.currentTime / audio.duration) * 1000);
});
let seeking = false;
$("p-seek").addEventListener("input", () => (seeking = true));
$("p-seek").addEventListener("change", () => {
  if (audio.duration) audio.currentTime = ($("p-seek").value / 1000) * audio.duration;
  seeking = false;
});
$("p-play").onclick = toggle;
$("p-prev").onclick = () => (audio.currentTime > 3 ? (audio.currentTime = 0) : play(cur - 1));
$("p-next").onclick = () => play(cur + 1);
if ("mediaSession" in navigator) {
  navigator.mediaSession.setActionHandler("previoustrack", () => play(cur - 1));
  navigator.mediaSession.setActionHandler("nexttrack", () => play(cur + 1));
}
document.addEventListener("keydown", (e) => {
  if (e.code === "Space" && cur >= 0 && !/INPUT|BUTTON|A/.test(document.activeElement.tagName)) {
    e.preventDefault();
    toggle();
  }
});

// ------------------------------------------------------------------------------------------ tout télécharger
async function downloadAll() {
  const b = $("all");
  b.disabled = true;
  const label = b.lastChild;
  for (let i = 0; i < queue.length; i++) {
    label.textContent = `Téléchargement ${i + 1} / ${queue.length}`;
    const a = document.createElement("a");
    a.href = `${base}/audio/${encodeURIComponent(queue[i].id)}?dl=${encodeURIComponent(fileName(queue[i].t))}`;
    a.download = "";
    document.body.append(a);
    a.click();
    a.remove();
    await new Promise((r) => setTimeout(r, 900));   // un par un : les navigateurs bloquent les rafales
  }
  label.textContent = "Tout télécharger";
  b.disabled = false;
}

if (!/^[A-Za-z0-9]{10}$/.test(code)) showError("Lien invalide", "L'adresse de ce partage est incomplète. Vérifie que tu as copié tout le lien.");
else load();
