# Site 4tafy (Cloudflare, gratuit)

- Page d'accueil pour installer 4tafy (boutons vers la dernière release GitHub).
- **Partage en ligne** : 4tafy sur PC envoie des playlists (vrais fichiers audio + pochettes), et donne un lien
  `https://4tafy-web…/s/<code>`. Celui qui l'ouvre écoute dans **4tafy web** (`web/`), ou touche « Ouvrir dans l'app »
  sur iPhone (mêmes adresses que « Envoyer vers l'iPhone » sur le Wi-Fi : `manifest`, `audio/<id>`…).
  Chaque partage s'efface tout seul au bout de 7 jours.

Deux Workers Cloudflare (offre gratuite) avec le même code `src/worker.js` et le même stockage : `wrangler.jsonc`
(site, `public/`) et `wrangler.web.jsonc` (version web, `web/`).
Stockage : Workers KV (gratuit : 1 Go, 1 000 écritures par jour, 100 000 lectures par jour). Un son = une écriture
(un par tranche de 20 Mo), une pochette = une écriture.

## Mettre en ligne

```
npm install
npm run setup
```

La première fois, une page Cloudflare s'ouvre pour te connecter (clique « Allow »). Le script crée le stockage,
envoie le site et écrit son adresse dans `url.txt`. Pour tout renvoyer après une modification : `npm run deploy`.

## Tester sur le PC

```
npx wrangler dev
```

puis `FOURTAFY_SITE=http://127.0.0.1:8787` pour que 4tafy envoie ses partages au site local.

## Réglages (`wrangler.jsonc`, `vars`)

- `SHARE_DAYS` : durée de vie d'un partage (7 jours).
- `MAX_SHARE_MB` : taille maximale d'un partage (300 Mo).
- Limite douce : 20 partages par heure et par adresse IP.
