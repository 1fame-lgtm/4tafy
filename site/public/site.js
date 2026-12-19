// Accueil : boutons vers la dernière version (taille, date), copie, apparition douce.
(async () => {
  try {
    const d = await (await fetch("/api/latest")).json();
    for (const id of ["dl", "dl2"]) if (d.setup) document.getElementById(id).href = d.setup;
    if (d.version) {
      const mo = d.size ? ` · ${Math.round(d.size / 1048576)} Mo` : "";
      const date = d.date ? new Date(d.date).toLocaleDateString("fr-FR", { day: "numeric", month: "long", year: "numeric" }) : "";
      document.getElementById("dlmeta").innerHTML = `Version ${d.version}${mo}<br>${date}`;
      document.getElementById("dlnote").textContent = `Version ${d.version} · Windows 10 et 11 · mises à jour automatiques · open source`;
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
