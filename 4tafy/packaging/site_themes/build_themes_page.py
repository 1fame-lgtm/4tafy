"""Page « Packs de thèmes » du site : captures (theme_shots/), zips des packs, themes.html."""
import html, json, shutil, zipfile
from pathlib import Path
from PySide6.QtGui import QColor
SITE = Path(__file__).resolve().parents[3] / "depot" / "site" / "public"   # dossier site/public du dépôt
PACKS = [("Pack de thèmes", "pack-de-themes-1", "Pack de thèmes", "Les 10 premiers : néon, papier, terminal, verre, forêt…"),
         ("4tafy-themes-2", "pack-de-themes-2", "Pack de thèmes 2", "24 thèmes de plus, tous différents du premier pack.")]
IMG = SITE / "img" / "themes"; IMG.mkdir(parents=True, exist_ok=True)
DL = SITE / "packs"; DL.mkdir(exist_ok=True)
esc = html.escape

def mo(n): return f"{n / 1048576:.1f}".replace(".", ",") + " Mo"

sections, total = [], 0
for folder, slug, title, sub in PACKS:
    src = Path("packs") / folder
    zp = DL / f"4tafy-{slug}.zip"
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(src.iterdir()):
            z.write(f, f"{folder}/{f.name}")
    themes = []
    for f in src.glob("*.json"):
        d = json.loads(f.read_text(encoding="utf-8"))
        themes.append((d.get("order", 99), d["name"].lower(), f.stem, d))
    themes.sort()
    total += len(themes)
    cards = []
    for _, _, stem, d in themes:
        shutil.copy2(Path("theme_shots") / f"{stem}.jpg", IMG / f"{stem}.jpg")
        c = d["colors"]; light = QColor(c["bg"]).lightnessF() > 0.5
        dots = "".join(f'<i style="background:{esc(c[k])}"></i>' for k in ("bg", "card", "accent", "text"))
        cards.append(f'''      <figure class="th" data-tone="{'clair' if light else 'sombre'}">
        <button type="button" class="tshot" data-img="/img/themes/{stem}.jpg" aria-label="Agrandir « {esc(d['name'])} »"><img src="/img/themes/{stem}.jpg" alt="4tafy avec le thème {esc(d['name'])}" loading="lazy" width="1200" height="532"></button>
        <figcaption><span class="nm">{esc(d['name'])}</span><span class="pal" aria-hidden="true">{dots}</span><span class="ds">{esc(d.get('description', ''))}</span></figcaption>
      </figure>''')
    sections.append(f'''  <section class="pack" id="{slug}">
    <div class="pack-head">
      <div><h2>{esc(title)}</h2><p>{len(themes)} thèmes · {esc(sub)}</p></div>
      <a class="btn ghost" href="/packs/{zp.name}" download><svg><use href="#i-dl"/></svg>Télécharger le pack <span class="sz">.zip · {mo(zp.stat().st_size)}</span></a>
    </div>
    <div class="tgrid">
{chr(10).join(cards)}
    </div>
  </section>''')
    print(title, len(themes), mo(zp.stat().st_size))

page = (Path("themes_template.html").read_text(encoding="utf-8")
        .replace("{{TOTAL}}", str(total)).replace("{{PACKS}}", "\n".join(sections)))
(SITE / "themes.html").write_text(page, encoding="utf-8")
print("page ok", total)
