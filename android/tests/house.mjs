// O site de verdade (a pasta site), com apps de mentira, a casa inventada e um Home Assistant de mentira, para o teste do aplicativo no emulador. Atende
// na porta 8123, e na 8124 o teste manda e pergunta: em que modo o site está, um aviso, o que os apps veem do celular, derrubar e levantar o site.
// Com CORRERIA=<endereço>, o CorrerIA é o de verdade (correria.py), que o teste do relógio usa.
// Uso: node android/tests/house.mjs <pasta vazia>
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { APPS } from "../../site/app/lib/addresses.js";
import { open } from "../../site/app/server.js";
import { TOKEN, connectHA } from "../../site/tests/_ha.mjs";

const folder = process.argv[2], PORT = 8123, CONTROL = 8124, PASSWORD = "uma frase da casa", KEY = "chave-de-teste-com-mais-de-24";
const page = (name) => `<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${name}</title>
<style>body { font: 16px/1.4 system-ui; margin: 12px; background: #fafafa; color: #121820; } @media (prefers-color-scheme: dark) { body { background: #111; color: #eee; } } a, label, button { display: block; margin: 6px 0; padding: 6px; } input { max-width: 60%; }
#stage:fullscreen { background: #246; }</style>
<h1>${name}</h1><p id="output" role="status"></p><textarea id="ch-txt" rows="1"></textarea>
<label>Uma foto<input type="file" id="photo" accept="image/*"></label><label>Várias fotos<input type="file" id="photos" accept="image/*" multiple></label>
<label>Tirar foto<input type="file" id="take" accept="image/*" capture="environment"></label><label>Anexar arquivo<input type="file" id="attachment" accept=".zip,.json,application/zip,application/json"></label>
<button id="other" onclick="parent.correriaSite.abrir('cronologia')">Abrir o CronologIA</button><button id="camera">Ler com a câmera</button><button id="microphone">Falar agora</button><button id="full-screen">Tela cheia</button><button id="print">Imprimir etiqueta</button><button id="send">Mandar a lista</button>
<a id="pdf" href="api/relatorio.pdf" download="relatorio-do-quadro.pdf">Baixar PDF</a><a id="outside" href="https://exemplo.com/mapa" target="_blank" rel="noopener">Um link de fora</a>
<div id="stage">O quadro</div><iframe id="outside-frame" src="http://localhost:${CONTROL}/outside-page" hidden></iframe>
<script>const $ = (s) => document.querySelector(s), say = (t) => ($("#output").textContent = t), names = (l) => [...l].map((f) => f.name + " " + f.type + " " + f.size).join();
document.addEventListener("paste", (e) => say(names(e.clipboardData.files)));
for (const x of document.querySelectorAll("input[type=file]")) x.onchange = () => say(x.id + ": " + names(x.files));
const listen = (o, onStream) => navigator.mediaDevices.getUserMedia(o).then(async (s) => (say(await onStream(s)), s.getTracks().forEach((t) => t.stop())), (e) => say("não deu: " + e.name));
$("#camera").onclick = () => listen({ video: { facingMode: "environment" } }, async (s) => { const v = document.createElement("video"); v.muted = true; v.srcObject = s; await v.play(); return "câmera " + (v.videoWidth > 0); });
$("#microphone").onclick = () => listen({ audio: true }, (s) => "microfone " + s.getAudioTracks().length);
$("#full-screen").onclick = () => document.documentElement.requestFullscreen().then(() => say("cheia"), (e) => say("não deu: " + e.message));
document.addEventListener("fullscreenchange", () => document.fullscreenElement || say("saiu da cheia"));
$("#print").onclick = () => print();
$("#send").onclick = () => navigator.share({ title: "Lista de compras", text: "Leite" }).then(() => say("mandou"));</script>`;
const PDF = Buffer.from("%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj 2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj 3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 200]>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF\n");

const tags = {}, touches = []; // a etiqueta de encostar: o que cada app responde a um código, e os toques que chegaram
async function answerTouch(app, req, res) {
  const parts = [];
  for await (const p of req) parts.push(p);
  const touch = JSON.parse(Buffer.concat(parts).toString()), known = (tags[app.id] || {})[touch.codigo];
  touches.push({ app: app.id, ...touch, who: req.headers["x-remote-user-name"] });
  res.writeHead(200, { "Content-Type": "application/json" }).end(JSON.stringify(known ? { conhece: true, ...known } : { conhece: false }));
}

const startModule = (app) => new Promise((ok) => {
  const s = http.createServer((req, res) => {
    if (req.url === "/api/etiqueta/toque") return answerTouch(app, req, res);
    if (req.url.startsWith("/api/relatorio.pdf")) return res.writeHead(200, { "Content-Type": "application/pdf", ...(req.url.includes("named") ? { "Content-Disposition": "attachment; filename*=UTF-8''contas%20de%20mar%C3%A7o.pdf" } : {}) }).end(PDF);
    res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" }).end(page(app.nome));
  }).listen(0, "127.0.0.1", () => ok([app.id, `http://127.0.0.1:${s.address().port}`]));
});

const ha = await connectHA();
ha.estados.push({ entity_id: "person.beto", state: "home", attributes: { friendly_name: "Beto", user_id: "u-beto", device_trackers: ["device_tracker.celular_do_beto"] } }, { entity_id: "sensor.celular_do_beto_battery_level", state: "55", attributes: {} });
const apps = Object.fromEntries(await Promise.all(APPS.map(startModule)));
if (process.env.CORRERIA) apps.correria = process.env.CORRERIA;
for (const p of ["dados", "share", "media"]) fs.mkdirSync(path.join(folder, p), { recursive: true });
const s = open({ SITE_DADOS: path.join(folder, "dados"), SITE_SHARE: path.join(folder, "share"), SITE_MIDIA: path.join(folder, "media"), SITE_ENDERECO: `http://localhost:${PORT}`, SITE_SEM_HTTPS: "1",
  SITE_CHAVE: KEY, SITE_PORTA: String(PORT), SITE_PORTA_PONTE: "0", SITE_ESCUTA: "127.0.0.1", SITE_APPS: JSON.stringify(apps) });
await s.pronto;
// os avisos vão ao serviço de mentira daqui ou, no teste com o do Google, ao de verdade
Object.assign(s.avisos, { isPushService: (host) => ["127.0.0.1", "fcm.googleapis.com"].includes(host), http: true });
const { acervo: collection } = s.portao, locations = [], delivered = [], events = [];
const { posicao: addLocation, esquecer: forget } = collection.lugar;
Object.assign(collection.lugar, { posicao: (p) => (locations.push(p), addLocation.call(collection.lugar, p)), esquecer: (id) => (locations.push({ forget: id }), forget.call(collection.lugar, id)) });

/** Um app da casa, ligado na ponte como os de verdade: app("get_states"). */
let app = null;
async function connectApp() {
  const w = new WebSocket(`ws://127.0.0.1:${s.ponte.servidor.address().port}/core/websocket`), pending = new Map();
  let n = 0;
  await new Promise((ok, fail) => {
    w.onclose = () => fail(new Error("a ponte fechou"));
    w.onmessage = (ev) => {
      const d = JSON.parse(ev.data);
      if (d.type === "auth_required") w.send(JSON.stringify({ type: "auth", access_token: KEY }));
      else if (d.type === "auth_ok") ok();
      else for (const x of [].concat(d)) {
        if (x.type === "event") { events.push({ type: x.event.event_type, data: x.event.data }); continue; }
        const done = pending.get(x.id);
        if (typeof done === "function") done(x);
      }
    };
  });
  app = (type, d = {}) => new Promise((ok, fail) => {
    pending.set(++n, (r) => (r.success ? ok(r.result) : fail(new Error(`${type}: ${JSON.stringify(r.error)}`))));
    w.send(JSON.stringify({ id: n, type, ...d }));
  });
  for (const event_type of ["mobile_app_notification_action", "mobile_app.share"]) await app("subscribe_events", { event_type });
}

const invite = async (login, name) => {
  const r = await fetch(`http://127.0.0.1:${PORT}/correria/-/api/convite`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ chave: s.pessoas.convidar(login, name), nome: name, senha: PASSWORD }) });
  if (!r.ok) throw new Error(`o convite não valeu: ${r.status} ${await r.text()}`);
};
// só o site; a base no Home Assistant; a base no site, com o Home Assistant só para os aparelhos
const MODES = { site: ["", "", "site"], ha: [ha.url, TOKEN, "ha"], devices: [ha.url, TOKEN, "site"] };
const setMode = async (which) => (s.portao.casa._store(...MODES[which]), connectApp());
await setMode("ha");
await invite("u-beto", "Beto");
await setMode("site");
await invite(s.pessoas.cadastrar({ nome: "Ana", admin: true }), "Ana");

const ROUTES = {
  "/mode": async ({ which }) => (await setMode(which), {}),
  // um app avisa todos os celulares que o site tem
  "/notify": async (d) => {
    const services = Object.keys((await app("get_services")).notify || {}).filter((x) => x.startsWith("mobile_app_site_"));
    for (const service of services) await app("call_service", { domain: "notify", service, service_data: d });
    return { phones: services.length };
  },
  "/tags": (d) => (Object.assign(tags, d), {}),
  "/touches": () => touches.splice(0),
  "/delivered": () => delivered.splice(0),
  "/events": () => events.splice(0),
  // o que um app vê: os sensores dos celulares do site, os celulares de cada pessoa e a posição que foi ao places.js
  "/phone": async () => {
    const l = await app("get_states"), shortName = (e) => e.entity_id.replace(/^sensor\.site_[0-9a-f]{8}_/, "");
    return { states: Object.fromEntries(l.filter((e) => e.entity_id.startsWith("sensor.site_")).map((e) => [shortName(e), { state: e.state, ...e.attributes }])),
      people: Object.fromEntries(l.filter((e) => e.entity_id.startsWith("person.")).map((e) => [e.attributes.friendly_name, e.attributes.device_trackers || []])), locations };
  },
  "/note": (d) => (console.log("NOTE", JSON.stringify(d)), {}),
  "/sessions": () => s.pessoas.d.sessoes.map((x) => x.aparelho),
  "/clear-sessions": () => ((s.pessoas.d.sessoes = []), s.portao._drop(), {}),
  "/take-down": () => new Promise((ok) => (s.portao.servidor.close(() => ok({})), s.portao.servidor.closeAllConnections())),
  "/bring-up": () => new Promise((ok) => (s.portao.servidor.listening ? ok({}) : s.portao.servidor.listen(PORT, "127.0.0.1", () => ok({})))),
};
http.createServer(async (req, res) => {
  const parts = [];
  for await (const p of req) parts.push(p);
  const body = Buffer.concat(parts), route = req.url.split("?")[0];
  if (route === "/push") return delivered.push(body.toString("base64")), res.writeHead(201).end();
  if (route === "/outside-page") return res.writeHead(200, { "Content-Type": "text/html" }).end("<!doctype html><script>parent.postMessage({ fromHere: [typeof window.CorreriaApp, typeof window.correriaCanal] }, '*')</script>");
  if (!ROUTES[route]) return res.writeHead(404).end();
  try {
    const r = JSON.stringify(await ROUTES[route](body.length ? JSON.parse(body) : {}));
    res.writeHead(200, { "Content-Type": "application/json" }).end(r);
  } catch (e) {
    console.log("%s", route, e);
    res.writeHead(500).end(String(e && e.stack));
  }
}).listen(CONTROL, "127.0.0.1", () => console.log("READY"));
