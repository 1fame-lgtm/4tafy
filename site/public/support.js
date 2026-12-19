// Page Support : filtre par catégorie et par mots (sans accents ni majuscules), surlignage, lien direct (#…).
const norm = (s) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
const q = document.getElementById("q");
const items = [...document.querySelectorAll("#faq details")];
const cats = [...document.querySelectorAll("#faq .cat")];
let cat = "";

items.forEach((d, i) => {
  d.id = d.id || `q${i + 1}`;
  d.dataset.text = norm(d.textContent);
  d.querySelectorAll("summary, p").forEach((el) => (el.dataset.html = el.innerHTML));
  d.addEventListener("toggle", () => {
    if (d.open) history.replaceState(null, "", `#${d.id}`);
  });
});

function mark(el, words) {
  el.innerHTML = el.dataset.html;
  if (!words.length) return;
  const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
  const nodes = [];
  while (walker.nextNode()) nodes.push(walker.currentNode);
  for (const node of nodes) {
    const text = node.nodeValue;
    const n = norm(text);
    const hits = [];
    for (const w of words) {
      let i = n.indexOf(w);
      while (i !== -1) { hits.push([i, i + w.length]); i = n.indexOf(w, i + w.length); }
    }
    if (!hits.length) continue;
    hits.sort((a, b) => a[0] - b[0]);
    const frag = document.createDocumentFragment();
    let pos = 0;
    for (const [a, b] of hits) {
      if (a < pos) continue;
      frag.append(text.slice(pos, a));
      const m = document.createElement("mark");
      m.textContent = text.slice(a, b);
      frag.append(m);
      pos = b;
    }
    frag.append(text.slice(pos));
    node.replaceWith(frag);
  }
}

function apply() {
  const words = norm(q.value).split(/\s+/).filter((w) => w.length > 1);
  let shown = 0;
  for (const c of cats) {
    let any = false;
    for (const d of c.querySelectorAll("details")) {
      const ok = (!cat || c.dataset.cat === cat) && words.every((w) => d.dataset.text.includes(w));
      d.hidden = !ok;
      d.querySelectorAll("summary, p").forEach((el) => mark(el, ok ? words : []));
      if (ok && words.length) d.open = true;
      if (!words.length && !location.hash.includes(d.id)) d.open = false;
      any ||= ok;
      shown += ok;
    }
    c.hidden = !any;
  }
  document.getElementById("empty").hidden = shown > 0;
}

q.addEventListener("input", () => {            // une recherche fouille toutes les catégories
  if (cat && q.value.trim()) {
    cat = "";
    document.querySelectorAll("#chips button").forEach((x) => x.classList.toggle("on", !x.dataset.cat));
  }
  apply();
});
document.getElementById("chips").addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  cat = b.dataset.cat;
  document.querySelectorAll("#chips button").forEach((x) => x.classList.toggle("on", x === b));
  apply();
});

// lien direct vers une question : /support#q7
const target = location.hash && document.getElementById(location.hash.slice(1));
if (target && target.tagName === "DETAILS") {
  target.open = true;
  setTimeout(() => target.scrollIntoView({ block: "center" }), 50);
}
