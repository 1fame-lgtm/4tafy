# Page « Packs de thèmes » du site (site/public/themes.html)

À lancer depuis un dossier de travail vide (tout est relatif au dossier courant) :

1. `python packaging/make_theme_pack.py "packs/Pack de thèmes"` et `python packaging/make_theme_pack_2.py packs/4tafy-themes-2`
2. `python make_demo.py` : bibliothèque de démo neutre (`demo_home`, titres inventés) — jamais la vraie bibliothèque sur le site public.
3. `python theme_shots.py` : une capture de 4tafy par thème (`theme_shots/`).
4. `python build_themes_page.py` : zips dans `site/public/packs/`, captures dans `site/public/img/themes/`, page `themes.html`.
5. Dans le dossier `site` du dépôt : `npx wrangler deploy`, puis commit.

Nouveau pack : l'ajouter à `PACKS` dans `build_themes_page.py` et à la boucle de `theme_shots.py`.
