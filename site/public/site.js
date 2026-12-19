// Page d'accueil : boutons de téléchargement vers la dernière version, copie, apparition douce.
(async () => {
  try {
    const r = await fetch("/api/latest");
    const d = await r.json();
    if (d.version) document.getElementById("ver").textContent = d.version;
    else document.getElementById("tag").style.visibility = "hidden";
    for (const id of ["dl", "dl2"]) if (d.setup) document.getElementById(id).href = d.setup;
    if (d.zip) document.getElementById("zip").href = d.zip;
  } catch {
    document.getElementById("tag").style.visibility = "hidden";
  }
})();

document.querySelectorAll("[data-copy]").forEach((b) => {
  b.addEventListener("click", async () => {
    const text = document.getElementById(b.dataset.copy).textContent.trim();
    try {
      await navigator.clipboard.writeText(text);
      b.textContent = "Copié";
    } catch {
      getSelection().selectAllChildren(document.getElementById(b.dataset.copy));
      b.textContent = "Sélectionné";
    }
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
