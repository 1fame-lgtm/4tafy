// Packs de thèmes : filtre sombres / clairs, aperçu agrandi (flèches du clavier, Échap).
const figs = [...document.querySelectorAll(".th")];
const zoom = document.getElementById("zoom");
const zimg = document.getElementById("zimg");
const zname = document.getElementById("zname");
let cur = 0;

document.getElementById("chips").addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  document.querySelectorAll("#chips button").forEach((x) => x.classList.toggle("on", x === b));
  figs.forEach((f) => (f.hidden = !!b.dataset.tone && f.dataset.tone !== b.dataset.tone));
});

const shown = () => figs.filter((f) => !f.hidden);
function show(i) {
  const list = shown();
  if (!list.length) return;
  cur = (i + list.length) % list.length;
  const f = list[cur];
  zimg.src = f.querySelector(".tshot").dataset.img;
  zimg.alt = f.querySelector("img").alt;
  zname.textContent = f.querySelector(".nm").textContent;
}
figs.forEach((f) =>
  f.querySelector(".tshot").addEventListener("click", () => {
    show(shown().indexOf(f));
    zoom.showModal();
  })
);
document.getElementById("zprev").onclick = () => show(cur - 1);
document.getElementById("znext").onclick = () => show(cur + 1);
document.getElementById("zclose").onclick = () => zoom.close();
zoom.addEventListener("click", (e) => { if (e.target === zoom) zoom.close(); });
document.addEventListener("keydown", (e) => {
  if (!zoom.open) return;
  if (e.key === "ArrowLeft") show(cur - 1);
  if (e.key === "ArrowRight") show(cur + 1);
});
