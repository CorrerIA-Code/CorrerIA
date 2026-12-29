// O site de verdade (a pasta site), com apps de mentira, a casa inventada e um Home Assistant de mentira, para o teste do aplicativo no emulador. Atende
// na porta 8123, e na 8124 o teste manda e pergunta: em que modo o site está, um aviso, o que os apps veem do celular, derrubar e levantar o site.
// Com CORRERIA=<endereço>, o CorrerIA é o de verdade (correria.py), que o teste do relógio usa.
// Uso: node android/tests/house.mjs <pasta vazia>
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { APPS } from "../../site/app/lib/addresses.js";
import { abrir } from "../../site/app/server.js";
import { TOKEN, ligarHA } from "../../site/tests/_ha.mjs";

const pasta = process.argv[2], PORTA = 8123, CONTROLE = 8124, SENHA = "uma frase da casa", CHAVE = "chave-de-teste-com-mais-de-24";
const pagina = (nome) => `<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${nome}</title>
<style>body { font: 16px/1.4 system-ui; margin: 12px; background: #fafafa; color: #121820; } @media (prefers-color-scheme: dark) { body { background: #111; color: #eee; } } a, label, button { display: block; margin: 6px 0; padding: 6px; } input { max-width: 60%; }
#palco:fullscreen { background: #246; }</style>
<h1>${nome}</h1><p id="veio" role="status"></p><textarea id="ch-txt" rows="1"></textarea>
<label>Uma foto<input type="file" id="foto" accept="image/*"></label><label>Várias fotos<input type="file" id="varias" accept="image/*" multiple></label>
<label>Tirar foto<input type="file" id="tirar" accept="image/*" capture="environment"></label><label>Anexar arquivo<input type="file" id="anexo" accept=".zip,.json,application/zip,application/json"></label>
<button id="outro" onclick="parent.correriaSite.abrir('cronologia')">Abrir o CronologIA</button><button id="camera">Ler com a câmera</button><button id="microfone">Falar agora</button><button id="cheia">Tela cheia</button><button id="imprimir">Imprimir etiqueta</button><button id="mandar">Mandar a lista</button>
<a id="pdf" href="api/relatorio.pdf" download="relatorio-do-quadro.pdf">Baixar PDF</a><a id="fora" href="https://exemplo.com/mapa" target="_blank" rel="noopener">Um link de fora</a>
<div id="palco">O quadro</div><iframe id="de-fora" src="http://localhost:${CONTROLE}/pagina-de-fora" hidden></iframe>
<script>const $ = (s) => document.querySelector(s), diz = (t) => ($("#veio").textContent = t), nomes = (l) => [...l].map((f) => f.name + " " + f.type + " " + f.size).join();
document.addEventListener("paste", (e) => diz(nomes(e.clipboardData.files)));
for (const x of document.querySelectorAll("input[type=file]")) x.onchange = () => diz(x.id + ": " + nomes(x.files));
const ouvir = (o, certo) => navigator.mediaDevices.getUserMedia(o).then(async (s) => (diz(await certo(s)), s.getTracks().forEach((t) => t.stop())), (e) => diz("não deu: " + e.name));
$("#camera").onclick = () => ouvir({ video: { facingMode: "environment" } }, async (s) => { const v = document.createElement("video"); v.muted = true; v.srcObject = s; await v.play(); return "câmera " + (v.videoWidth > 0); });
$("#microfone").onclick = () => ouvir({ audio: true }, (s) => "microfone " + s.getAudioTracks().length);
$("#cheia").onclick = () => document.documentElement.requestFullscreen().then(() => diz("cheia"), (e) => diz("não deu: " + e.message));
document.addEventListener("fullscreenchange", () => document.fullscreenElement || diz("saiu da cheia"));
$("#imprimir").onclick = () => print();
$("#mandar").onclick = () => navigator.share({ title: "Lista de compras", text: "Leite" }).then(() => diz("mandou"));</script>`;
const PDF = Buffer.from("%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj 2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj 3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 200]>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF\n");

const tags = {}, touches = []; // a etiqueta de encostar: o que cada app responde a um código, e os toques que chegaram
async function answerTouch(app, req, res) {
  const parts = [];
  for await (const p of req) parts.push(p);
  const touch = JSON.parse(Buffer.concat(parts).toString()), known = (tags[app.id] || {})[touch.codigo];
  touches.push({ app: app.id, ...touch, quem: req.headers["x-remote-user-name"] });
  res.writeHead(200, { "Content-Type": "application/json" }).end(JSON.stringify(known ? { conhece: true, ...known } : { conhece: false }));
}

const ligar = (app) => new Promise((ok) => {
  const s = http.createServer((req, res) => {
    if (req.url === "/api/etiqueta/toque") return answerTouch(app, req, res);
    if (req.url.startsWith("/api/relatorio.pdf")) return res.writeHead(200, { "Content-Type": "application/pdf", ...(req.url.includes("dito") ? { "Content-Disposition": "attachment; filename*=UTF-8''contas%20de%20mar%C3%A7o.pdf" } : {}) }).end(PDF);
    res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" }).end(pagina(app.nome));
  }).listen(0, "127.0.0.1", () => ok([app.id, `http://127.0.0.1:${s.address().port}`]));
});

const ha = await ligarHA();
ha.estados.push({ entity_id: "person.beto", state: "home", attributes: { friendly_name: "Beto", user_id: "u-beto", device_trackers: ["device_tracker.celular_do_beto"] } }, { entity_id: "sensor.celular_do_beto_battery_level", state: "55", attributes: {} });
const apps = Object.fromEntries(await Promise.all(APPS.map(ligar)));
if (process.env.CORRERIA) apps.correria = process.env.CORRERIA;
for (const p of ["dados", "share", "media"]) fs.mkdirSync(path.join(pasta, p), { recursive: true });
const s = abrir({ SITE_DADOS: path.join(pasta, "dados"), SITE_SHARE: path.join(pasta, "share"), SITE_MIDIA: path.join(pasta, "media"), SITE_ENDERECO: `http://localhost:${PORTA}`, SITE_SEM_HTTPS: "1",
  SITE_CHAVE: CHAVE, SITE_PORTA: String(PORTA), SITE_PORTA_PONTE: "0", SITE_ESCUTA: "127.0.0.1", SITE_APPS: JSON.stringify(apps) });
await s.pronto;
// os avisos vão ao serviço de mentira daqui ou, no teste com o do Google, ao de verdade
Object.assign(s.avisos, { servicosDeAviso: /^(?:127\.0\.0\.1|fcm\.googleapis\.com)$/, http: true });
const { acervo } = s.portao, posicoes = [], entregues = [], eventos = [];
const { posicao, esquecer } = acervo.lugar;
Object.assign(acervo.lugar, { posicao: (p) => (posicoes.push(p), posicao.call(acervo.lugar, p)), esquecer: (id) => (posicoes.push({ esquecer: id }), esquecer.call(acervo.lugar, id)) });

/** Um app da casa, ligado na ponte como os de verdade: pede("get_states"). */
let app = null;
async function ligarApp() {
  const w = new WebSocket(`ws://127.0.0.1:${s.ponte.servidor.address().port}/core/websocket`), espera = new Map();
  let n = 0;
  await new Promise((ok, erro) => {
    w.onclose = () => erro(new Error("a ponte fechou"));
    w.onmessage = (ev) => {
      const d = JSON.parse(ev.data);
      if (d.type === "auth_required") w.send(JSON.stringify({ type: "auth", access_token: CHAVE }));
      else if (d.type === "auth_ok") ok();
      else for (const x of [].concat(d)) {
        if (x.type === "event") { eventos.push({ tipo: x.event.event_type, d: x.event.data }); continue; }
        const done = espera.get(x.id);
        if (typeof done === "function") done(x);
      }
    };
  });
  app = (type, d = {}) => new Promise((ok, erro) => {
    espera.set(++n, (r) => (r.success ? ok(r.result) : erro(new Error(`${type}: ${JSON.stringify(r.error)}`))));
    w.send(JSON.stringify({ id: n, type, ...d }));
  });
  for (const event_type of ["mobile_app_notification_action", "mobile_app.share"]) await app("subscribe_events", { event_type });
}

const convidar = async (login, nome) => {
  const r = await fetch(`http://127.0.0.1:${PORTA}/correria/-/api/convite`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ chave: s.pessoas.convidar(login, nome), nome, senha: SENHA }) });
  if (!r.ok) throw new Error(`o convite não valeu: ${r.status} ${await r.text()}`);
};
// só o site; a base no Home Assistant; a base no site, com o Home Assistant só para os aparelhos
const MODOS = { site: ["", "", "site"], ha: [ha.url, TOKEN, "ha"], aparelhos: [ha.url, TOKEN, "site"] };
const noModo = async (qual) => (s.portao.casa._guardar(...MODOS[qual]), ligarApp());
await noModo("ha");
await convidar("u-beto", "Beto");
await noModo("site");
await convidar(s.pessoas.cadastrar({ nome: "Ana", admin: true }), "Ana");

const FAZ = {
  "/modo": async ({ qual }) => (await noModo(qual), {}),
  // um app avisa todos os celulares que o site tem
  "/avisar": async (d) => {
    const servicos = Object.keys((await app("get_services")).notify || {}).filter((x) => x.startsWith("mobile_app_site_"));
    for (const service of servicos) await app("call_service", { domain: "notify", service, service_data: d });
    return { aparelhos: servicos.length };
  },
  "/etiquetas": (d) => (Object.assign(tags, d), {}),
  "/toques": () => touches.splice(0),
  "/entregues": () => entregues.splice(0),
  "/eventos": () => eventos.splice(0),
  // o que um app vê: os sensores dos celulares do site, os celulares de cada pessoa e a posição que foi ao places.js
  "/celular": async () => {
    const l = await app("get_states"), so = (e) => e.entity_id.replace(/^sensor\.site_[0-9a-f]{8}_/, "");
    return { estados: Object.fromEntries(l.filter((e) => e.entity_id.startsWith("sensor.site_")).map((e) => [so(e), { estado: e.state, ...e.attributes }])),
      pessoas: Object.fromEntries(l.filter((e) => e.entity_id.startsWith("person.")).map((e) => [e.attributes.friendly_name, e.attributes.device_trackers || []])), posicoes };
  },
  "/anota": (d) => (console.log("ANOTA", JSON.stringify(d)), {}),
  "/sessoes": () => s.pessoas.d.sessoes.map((x) => x.aparelho),
  "/tirar-sessoes": () => ((s.pessoas.d.sessoes = []), s.portao._soltar(), {}),
  "/derrubar": () => new Promise((ok) => (s.portao.servidor.close(() => ok({})), s.portao.servidor.closeAllConnections())),
  "/levantar": () => new Promise((ok) => (s.portao.servidor.listening ? ok({}) : s.portao.servidor.listen(PORTA, "127.0.0.1", () => ok({})))),
};
http.createServer(async (req, res) => {
  const partes = [];
  for await (const p of req) partes.push(p);
  const corpo = Buffer.concat(partes), caminho = req.url.split("?")[0];
  if (caminho === "/entrega") return entregues.push(corpo.toString("base64")), res.writeHead(201).end();
  if (caminho === "/pagina-de-fora") return res.writeHead(200, { "Content-Type": "text/html" }).end("<!doctype html><script>parent.postMessage({ daqui: [typeof window.CorreriaApp, typeof window.correriaCanal] }, '*')</script>");
  if (!FAZ[caminho]) return res.writeHead(404).end();
  try {
    const r = JSON.stringify(await FAZ[caminho](corpo.length ? JSON.parse(corpo) : {}));
    res.writeHead(200, { "Content-Type": "application/json" }).end(r);
  } catch (e) {
    console.log("%s", caminho, e);
    res.writeHead(500).end(String(e && e.stack));
  }
}).listen(CONTROLE, "127.0.0.1", () => console.log("PRONTO"));
