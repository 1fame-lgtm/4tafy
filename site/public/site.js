// Accueil : boutons vers la dernière version (taille, date), copie, apparition douce.
(async () => {
  try {
    const d = await (await fetch("/api/latest")).json();
    const $ = (id) => document.getElementById(id);
    const ua = navigator.userAgent;
    // le bon fichier selon le système du visiteur : Linux (hors Android / ChromeOS) → .deb s'il existe
    const linux = !!d.deb && /Linux|X11/i.test(ua) && !/Android|CrOS/i.test(ua);
    const url = linux ? d.deb : d.setup;
    for (const id of ["dl", "dl2"]) if (url) $(id).href = url;
    const sys = linux ? "Linux" : "Windows";
    $("dlt").textContent = $("dl2t").textContent = `Télécharger pour ${sys}`;
    if (d.version) {
      const size = linux ? d.debsize : d.size;
      const mo = size ? ` · ${Math.round(size / 1048576)} Mo` : "";
      const date = d.date ? new Date(d.date).toLocaleDateString("fr-FR", { day: "numeric", month: "long", year: "numeric" }) : "";
      $("dlmeta").innerHTML = `Version ${d.version}${mo}<br>${linux ? "Debian 12+, Ubuntu 22.04+" : date}`;
      $("dlnote").textContent = linux
        ? `Version ${d.version} · Debian et Ubuntu (64 bits) · open source`
        : `Version ${d.version} · Windows 10 et 11 · mises à jour automatiques · open source`;
    }
    // l'autre système, en petit sous le grand bouton
    const alt = $("dlalt");
    if (linux && d.setup) {
      alt.innerHTML = `Sur Windows ? <a href="${d.setup}">Télécharger l'installateur Windows</a>`;
      alt.hidden = false;
    } else if (!linux && d.deb) {
      alt.innerHTML = `Sur Linux ? <a href="${d.deb}">Télécharger le paquet .deb</a> (Debian, Ubuntu) · installation : <code>sudo apt install ./${d.debname}</code>`;
      alt.hidden = false;
    }
  } catch {}
})();

document.querySelectorAll("[data-copy]").forEach((b) => {
  b.addEventListener("click", async () => {
    const el = document.getElementById(b.dataset.copy);
    try { await navigator.clipboard.writeText(el.textContent.trim()); b.textContent = "Copié"; }
    catch { getSelection().selectAllChildren(el); b.textContent = "Sélectionné"; }
    setTimeout(() => (b.textContent = "Copier"), 1800);
  });
});

const io = "IntersectionObserver" in window
  ? new IntersectionObserver((es) => es.forEach((e) => {
      if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); }
    }), { rootMargin: "0px 0px -8% 0px" })
  : null;
document.querySelectorAll(".rv").forEach((el, i) => {
  el.style.transitionDelay = `${(i % 3) * 60}ms`;
  io ? io.observe(el) : el.classList.add("in");
});
