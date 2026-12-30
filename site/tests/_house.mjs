// A casa de mentira para o teste de tela (test_screen.py): o Home Assistant de mentira, 8 apps de mentira (com a lista de apps de verdade, o
// site-apps.js e o new-tab.js do CorrerIA) e o site na frente. Escreve PRONTO e o endereço do primeiro convite.
//   node tests/_house.mjs <pasta dos dados> <porta>
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { APPS } from "../app/lib/apps.js";
import { abrir } from "../app/server.js";
import { ligarHA } from "./_ha.mjs";
import { ligarPush, navegador } from "./_push.mjs";
import { ligarTempo } from "./_weather.mjs";

const [pasta, porta] = process.argv.slice(2);
const TELA = fileURLToPath(new URL("../../apps/correria/app/www/", import.meta.url));
const pagina = (nome) => `<!doctype html><html lang="pt-BR"><meta charset="utf-8"><title>${nome}</title><style>
body { margin: 0; font: 16px/1.4 system-ui; --accent: #ffb547; --line: #ddd; } #lado { display: none; } main { padding: 12px 18px; } .eyebrow { margin: 0; }
@media (min-width: 1000px) { .eyebrow { display: none; } #lado { position: fixed; inset: 0 auto 0 0; width: 243px; background: #fafafa; overflow-y: auto; display: flex; flex-direction: column; } main { margin-left: 243px; } }
@media (prefers-color-scheme: dark) { body, #lado { background: #16171a; color: #eee; } }</style>
<aside id="lado"><button class="side-brand ir-inicio">${nome}</button><nav><button data-caminho="/mais">Mais</button></nav><apps-do-site></apps-do-site></aside>
<main><p class="eyebrow"><button class="brand">${nome}</button></p><h1>${nome}</h1><p id="eu"></p></main><script src="new-tab.js"></script><script src="site-apps.js"></script>
<script>abaNova.ligar(document); appsDoSite.ligar(document); fetch("api/eu").then((r) => (r.ok ? r.text() : "")).then((t) => (document.querySelector("#eu").textContent = t));</script>`;

const ligar = (app) => new Promise((ok) => {
  const s = http.createServer((req, res) => {
    const js = /^\/((?:new-tab|site-apps)\.js)$/.exec(req.url);
    if (js) return res.writeHead(200, { "Content-Type": "text/javascript; charset=utf-8" }).end(fs.readFileSync(path.join(TELA, js[1])));
    if (req.url === "/api/eu") return res.writeHead(200, { "Content-Type": "text/plain; charset=utf-8" }).end(req.headers["x-remote-user-id"]);
    res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" }).end(pagina(app.nome));
  }).listen(0, "127.0.0.1", () => ok([app.id, `http://127.0.0.1:${s.address().port}`]));
});

const ha = await ligarHA();
ha.estados.push({ entity_id: "todo.farmacia", state: "1", attributes: { friendly_name: "Farmácia" } }, { entity_id: "calendar.escola", state: "off", attributes: { friendly_name: "Escola do Davi" } }, { entity_id: "calendar.quebrada", state: "off", attributes: { friendly_name: "Quebrada" } });
ha.itens["todo.farmacia"] = [{ uid: "a", summary: "Algodão", status: "needs_action" }];
ha.eventos["calendar.escola"] = [{ uid: "b", summary: "Reunião", start: { date: "2027-02-01" }, end: { date: "2027-02-02" } }];
const apps = Object.fromEntries(await Promise.all(APPS.map(ligar)));
for (const p of ["dados", "share", "media"]) fs.mkdirSync(path.join(pasta, p), { recursive: true });
// a casa demo de mentira: as mesmas páginas, prontas numa pasta
const demo = path.join(pasta, "demonstracao");
for (const a of APPS) {
  const para = path.join(demo, "apps", a.id);
  fs.mkdirSync(path.join(para, "api"), { recursive: true });
  fs.writeFileSync(path.join(para, "index.html"), pagina(a.nome));
  for (const js of ["new-tab.js", "site-apps.js"]) fs.copyFileSync(path.join(TELA, js), path.join(para, js));
  fs.writeFileSync(path.join(para, "api", "eu.json"), "{}");
}
const s = abrir({ SITE_DADOS: path.join(pasta, "dados"), SITE_SHARE: path.join(pasta, "share"), SITE_MIDIA: path.join(pasta, "media"), SITE_ENDERECO: `http://127.0.0.1:${porta}`, SITE_SEM_HTTPS: "1",
  SITE_CHAVE: "chave-de-teste-com-mais-de-24", SITE_PORTA: porta, SITE_PORTA_PONTE: "0", SITE_ESCUTA: "127.0.0.1", SITE_APPS: JSON.stringify(apps),
  SITE_PERFIL: "demo", SITE_DEMO_PASTA: demo });
await s.pronto;
const tempo = await ligarTempo();
Object.assign(s.portao.acervo.lugar, { bases: tempo.bases, cidades: tempo.url });
// o serviço de avisos do navegador é o de mentira: o que chega nele sai no registro, aberto
const push = await ligarPush(), daTela = navegador(push.url, "tela");
Object.assign(s.avisos, { isPushService: (host) => host === "127.0.0.1", http: true });
const emitir = s.avisos.emitir;
s.avisos.emitir = (...x) => (console.log(`TOCOU ${JSON.stringify(x)}`), emitir(...x));
setInterval(() => push.veio.splice(0).forEach((x) => console.log(`AVISO ${JSON.stringify(daTela.abrir(x.corpo))}`)), 50);
console.log(`NAVEGADOR ${JSON.stringify(daTela.assinatura)}`);
console.log(`HA ${ha.url}`);
console.log("PRONTO");
