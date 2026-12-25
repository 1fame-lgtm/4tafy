// Mise en ligne du site 4tafy sur Cloudflare (gratuit) en une commande :  npm run setup
// 1. connexion à Cloudflare si besoin (une page s'ouvre : clique « Allow ») ;
// 2. création du stockage des partages (Workers KV) la première fois ;
// 3. envoi du site ; l'adresse obtenue est écrite dans url.txt.
import { execSync, spawnSync } from "node:child_process";
import { readFileSync, writeFileSync } from "node:fs";

const run = (cmd, opts = {}) => execSync(cmd, { encoding: "utf8", stdio: ["inherit", "pipe", "pipe"], ...opts });
const say = (s) => console.log(`\n== ${s}`);

say("Connexion à Cloudflare");
let logged = true;
try {
  run("npx wrangler whoami");
  logged = !/not authenticated|not logged in/i.test(run("npx wrangler whoami"));
} catch {
  logged = false;
}
if (!logged) {
  const r = spawnSync("npx wrangler login", { stdio: "inherit", shell: true });
  if (r.status !== 0) process.exit(r.status || 1);
}

const cfgPath = new URL("./wrangler.jsonc", import.meta.url);
let cfg = readFileSync(cfgPath, "utf8");
if (cfg.includes("REMPLACE_PAR_ID_KV")) {
  say("Création du stockage des partages (Workers KV)");
  let out = "";
  try {
    out = run("npx wrangler kv namespace create SHARES");
  } catch (e) {
    out = String(e.stdout || "") + String(e.stderr || "");
  }
  let id = (out.match(/"id"\s*[:=]\s*"([0-9a-f]{32})"/) || out.match(/\b([0-9a-f]{32})\b/) || [])[1];
  if (!id) {                                   // déjà créé lors d'un essai précédent : on le retrouve
    const list = JSON.parse(run("npx wrangler kv namespace list"));
    id = (list.find((n) => /SHARES/.test(n.title)) || {}).id;
  }
  if (!id) {
    console.error(out);
    console.error("Impossible de créer le stockage KV.");
    process.exit(1);
  }
  cfg = cfg.replace("REMPLACE_PAR_ID_KV", id);
  writeFileSync(cfgPath, cfg);
  console.log(`stockage : ${id}`);
}

say("Envoi du site");
const web = spawnSync("npx wrangler deploy -c wrangler.web.jsonc", { shell: true, stdio: "inherit" });   // version web
if (web.status !== 0) process.exit(web.status || 1);
const r = spawnSync("npx wrangler deploy", { shell: true, encoding: "utf8" });
process.stdout.write(r.stdout || "");
process.stderr.write(r.stderr || "");
if (r.status !== 0) process.exit(r.status || 1);
const url = ((r.stdout || "").match(/https:\/\/[\w.-]+\.workers\.dev/) || [])[0];
if (url) {
  writeFileSync(new URL("./url.txt", import.meta.url), url + "\n");
  say(`Site en ligne : ${url}`);
}
