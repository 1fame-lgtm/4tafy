# Site 4tafy (Cloudflare, gratuit)

- Page d'accueil pour installer 4tafy (boutons vers la dernière release GitHub).
- **Partage en ligne** : 4tafy sur PC envoie des playlists (vrais fichiers audio + pochettes), et donne un lien
  `https://…/s/<code>`. Celui qui l'ouvre écoute ou télécharge dans son navigateur, ou touche « Ouvrir dans 4tafy »
  sur iPhone (mêmes adresses que « Envoyer vers l'iPhone » sur le Wi-Fi : `manifest`, `audio/<id>`…).
  Chaque partage s'efface tout seul au bout de 7 jours.

Tout tourne sur un Worker Cloudflare (offre gratuite) : `src/worker.js` + fichiers statiques `public/`.
Stockage : Workers KV (gratuit : 1 Go, 1 000 écritures par jour, 100 000 lectures par jour). Un son = une écriture
(un par tranche de 20 Mo), une pochette = une écriture.

## Mettre en ligne

```
npm install
npm run setup
```

La première fois, une page Cloudflare s'ouvre pour te connecter (clique « Allow »). Le script crée le stockage,
envoie le site et écrit son adresse dans `url.txt`. Pour renvoyer le site après une modification : `npx wrangler deploy`.

## Tester sur le PC

```
npx wrangler dev
```

puis `FOURTAFY_SITE=http://127.0.0.1:8787` pour que 4tafy envoie ses partages au site local.

## Réglages (`wrangler.jsonc`, `vars`)

- `SHARE_DAYS` : durée de vie d'un partage (7 jours).
- `MAX_SHARE_MB` : taille maximale d'un partage (300 Mo).
- Limite douce : 20 partages par heure et par adresse IP.
