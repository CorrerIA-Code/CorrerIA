import assert from "node:assert/strict";
import fs from "node:fs";
import http from "node:http";
import net from "node:net";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { DEMO_MAX, Demo } from "../app/lib/demo.js";
import { deviceOf } from "../app/lib/gate.js";
import { accept } from "../app/lib/ws.js";
import { open, createLogins, missing } from "../app/server.js";
import { LOGINS, NO_POWER, TOKEN, connectHA } from "./_ha.mjs";
import { enablePush, browser } from "./_push.mjs";
import { enableWeather } from "./_weather.mjs";

const PASSWORD = { "u-ana": "uma frase da ana", "u-beto": "uma frase do beto" };

/** Um app de mentira: devolve o que recebeu. */
async function connectApp(name) {
  const came = []; // cada pedido que chegou: a porta da ligação e quem pediu
  const s = http.createServer(async (req, res) => {
    came.push([req.socket.remotePort, req.method, req.url, req.headers["x-remote-user-id"]]);
    const parts = [];
    for await (const p of req) parts.push(p);
    res.writeHead(200, { "content-type": "application/json", "x-app": name, "set-cookie": "do-app=1" });
    res.end(JSON.stringify({ app: name, metodo: req.method, url: req.url, cab: req.headers, corpo: Buffer.concat(parts).toString() }));
  });
  s.on("upgrade", (req, socket, head) => {
    if (req.url === "/nao") return socket.end("HTTP/1.1 418 Nao\r\nContent-Length: 0\r\nConnection: close\r\n\r\n");
    const w = accept(req, socket, head);
    w.enviar(JSON.stringify({ url: req.url, quem: req.headers["x-remote-user-id"], cookie: req.headers.cookie || "" }));
    w.on("mensagem", (m) => w.enviar(typeof m === "string" ? `eco ${m}` : m));
  });
  await new Promise((ok) => s.listen(0, "127.0.0.1", ok));
  return { s, veio: came, url: `http://127.0.0.1:${s.address().port}` };
}

/** O site inteiro, na frente de três apps e de uma casa de mentira. */
async function site(t, env = {}, { semAna: noAna = false } = {}) {
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), "site-"));
  const ha = await connectHA(), apps = {}, names = ["correria", "cronologia", "economia"], tunnel = await connectApp("tunel");
  for (const n of names) apps[n] = await connectApp(n);
  const log = console.log, logger = [];
  console.log = (...x) => logger.push(x.join(" "));
  t.after(() => (console.log = log));
  const s = open({ SITE_DADOS: path.join(folder, "data"), SITE_SHARE: path.join(folder, "share"), SITE_MIDIA: path.join(folder, "media"), SITE_ENDERECO: "https://casa.exemplo", SITE_SEM_HTTPS: "1", HA_ENDERECO: ha.url, HA_TOKEN: TOKEN,
    HA_NA_TELA: "https://ha.exemplo", SITE_CHAVE: "uma-chave-so-deste-site-de-teste", SITE_PORTA: "0", SITE_PORTA_PONTE: "0", SITE_ESCUTA: "127.0.0.1", SITE_QUAIS: names.join(", "), SITE_APPS: JSON.stringify(Object.fromEntries(names.map((n) => [n, apps[n].url]))), SITE_TUNEL: tunnel.url, ...env });
  await s.pronto;
  const port = s.portao.servidor.address().port, base = `http://127.0.0.1:${port}`;
  t.after(() => {
    s.fechar();
    ha.fechar();
    for (const a of [...Object.values(apps), tunnel]) (a.s.close(), a.s.closeAllConnections());
    fs.rmSync(folder, { recursive: true, force: true });
  });
  /** Um pedido cru: sem o que o fetch acrescenta ou esconde. */
  const uncooked = (path, { metodo: method = "GET", cab: hdr = {}, corpo: body = "" } = {}) => new Promise((ok, error) => {
    const r = http.request({ host: "127.0.0.1", port: port, method: method, path: path, headers: hdr }, (x) => {
      const parts = [];
      x.on("data", (p) => parts.push(p));
      x.on("end", () => {
        const text = Buffer.concat(parts).toString();
        ok({ status: x.statusCode, cab: x.headers, texto: text, json: () => JSON.parse(text) });
      });
    });
    r.on("error", error);
    r.end(body);
  });
  const api = (route, d, hdr = {}) => uncooked(`/correria/-/api/${route}`, { metodo: d ? "POST" : "GET", cab: { origin: base, "content-type": "application/json", "user-agent": "Mozilla/5.0 (Linux; Android 16) Chrome/140 Mobile", ...hdr }, corpo: d ? JSON.stringify(d) : "" });
  const cookieOf = (r) => String(r.cab["set-cookie"]).split(";")[0];
  /** Cria a pessoa e devolve o cookie dela. */
  const create = async (login) => cookieOf(await api("convite", { chave: s.pessoas.convidar(login, LOGINS.find((u) => u.id === login).name), nome: LOGINS.find((u) => u.id === login).name, senha: PASSWORD[login] }));
  const ana = noAna ? null : await create("u-ana");
  const screen = (id) => s.apps.find((a) => a.id === id).tela;
  return { s, ha, apps, base, porta: port, cru: uncooked, api, criar: create, cookieDe: cookieOf, ana, tela: screen, pasta: folder, registro: logger };
}

test("sem entrar, só aparece a página de entrar", async (t) => {
  const { cru: uncooked, api, tela: screen } = await site(t);
  let r = await uncooked("/correria/economia/item/a?x=1");
  assert.equal(r.status, 302);
  assert.equal(r.cab.location, `/correria/-/entrar?voltar=${encodeURIComponent("/correria/economia/item/a?x=1")}`);
  assert.equal((await uncooked("/")).cab.location, "/correria");
  r = await uncooked(`${screen("economia")}/api/dados`);
  assert.equal(r.status, 401);
  assert.ok(!r.cab["x-app"]);
  r = await uncooked(`${screen("economia")}/`, { cab: { accept: "text/html" } });
  assert.match(r.texto, /Entre de novo/);
  assert.equal(r.cab["x-frame-options"], "SAMEORIGIN");
  for (const route of ["conta", "pessoas"]) assert.equal((await api(route)).status, 401);
  for (const route of ["pessoas/convidar", "pessoas/tirar", "conta/senha", "sair"]) assert.equal((await api(route, { login: "u-beto" })).status, 401);
  assert.equal((await uncooked("/config/zone")).status, 404, "nem o endereço do Home Assistant");
  assert.equal((await uncooked("/api/states")).status, 404);
  r = await uncooked("/correria/-/entrar");
  assert.equal(r.status, 200);
  assert.match(r.cab["content-security-policy"], /frame-ancestors 'none'/);
  assert.ok(!/Ana|Beto|u-ana/.test(r.texto), "a página de entrar não diz quem é da casa");
  assert.match((await uncooked("/robots.txt")).texto, /Disallow: \//);
});

test("quem entrou abre os apps, que recebem quem é a pessoa, e nada do que veio de fora com esse nome", async (t) => {
  const { cru: uncooked, ana, tela: screen } = await site(t);
  let r = await uncooked("/correria/economia", { cab: { cookie: ana } });
  assert.equal(r.status, 200);
  const d = JSON.parse(/id="dados">([^<]*)</.exec(r.texto)[1]);
  assert.deepEqual(d.apps.map((a) => [a.id, a.endereco]), [["correria", "/correria"], ["cronologia", "/correria/cronologia"], ["economia", "/correria/economia"]]);
  assert.deepEqual(d.pessoa, { id: "u-ana", nome: "Ana", admin: true });
  assert.equal(r.cab["cache-control"], "no-store");
  r = await uncooked(`${screen("economia")}/api/x%20y?z=1`, { metodo: "POST", cab: { cookie: `a=1; ${ana}; b=2`, origin: "http://127.0.0.1:1", host: "127.0.0.1:1", "x-remote-user-id": "u-outro", "x-ingress-path": "/outro", "X-Forwarded-For": "1.2.3.4", "x-hass-is-admin": "1", "cf-connecting-ip": "1.1.1.1", "x-meu": "1" }, corpo: "ação" });
  const e = r.json();
  assert.deepEqual([e.app, e.metodo, e.url, e.corpo], ["economia", "POST", "/api/x%20y?z=1", "ação"]);
  assert.deepEqual([e.cab["x-remote-user-id"], e.cab["x-remote-user-name"], e.cab["x-ingress-path"], e.cab["x-forwarded-for"], e.cab["x-meu"]], ["u-ana", "Ana", screen("economia"), "127.0.0.1", "1"]);
  for (const k of ["x-hass-is-admin", "cf-connecting-ip"]) assert.equal(e.cab[k], undefined);
  assert.equal(e.cab.cookie, "a=1; b=2", "o cookie do site fica no site");
  assert.equal(r.cab["x-frame-options"], "SAMEORIGIN");
  assert.equal((await uncooked(screen("economia"), { cab: { cookie: ana } })).json().url, "/");
  assert.equal((await uncooked(`${screen("economia")}x/`, { cab: { cookie: ana } })).status, 404);
  assert.equal((await uncooked(`${screen("economia")}/`, { metodo: "HEAD", cab: { cookie: ana } })).texto, "");
});

test("o que um app pede ao outro com chave não passa pela internet, escrito de nenhum jeito", async (t) => {
  const { cru: uncooked, ana, tela: screen } = await site(t);
  for (const c of ["/api/integracao", "/api/integracao/fazer", "/api/central/x", "//api//integracao/x", "/API/Integracao", "/%61pi/integracao/x", "/api/x/../integracao", "/%2e%2e/api", "/a%5c..%5cb", "/%zz", "/a%00b"]) {
    assert.equal((await uncooked(screen("correria") + c, { cab: { cookie: ana } })).status, 404, c);
  }
  assert.equal((await uncooked(`${screen("correria")}/api/integracoes`, { cab: { cookie: ana } })).status, 200);
});

test("uma página de fora não manda nada em nome da pessoa", async (t) => {
  const { cru: uncooked, api, ana, tela: screen, base } = await site(t);
  const send = (hdr) => uncooked(`${screen("economia")}/api/x`, { metodo: "POST", cab: { cookie: ana, ...hdr } });
  assert.equal((await send({ origin: base })).status, 200);
  assert.equal((await send({})).status, 200, "sem o cabeçalho, como fazem os programas");
  for (const hdr of [{ origin: "https://outro.exemplo" }, { origin: "null" }, { origin: "nada" }, { "sec-fetch-site": "cross-site" }, { "sec-fetch-site": "same-site" }]) assert.equal((await send(hdr)).status, 403, JSON.stringify(hdr));
  assert.equal((await api("sair", {}, { cookie: ana, origin: "https://outro.exemplo" })).status, 403);
  assert.equal((await api("conta", null, { cookie: ana })).status, 200, "e continua dentro");
});

test("entrar: o cookie, a senha errada, o lugar de voltar", async (t) => {
  const { cru: uncooked, api, ana, s } = await site(t);
  let r = await api("entrar", { nome: "ana", senha: PASSWORD["u-ana"] });
  assert.match(r.cab["set-cookie"][0], /^correria=[\w-]{40,}; Path=\/; HttpOnly; SameSite=Lax; Max-Age=7776000$/);
  assert.notEqual(r.cab["set-cookie"][0].split(";")[0], ana);
  r = await api("entrar", { nome: "Ana", senha: "errada errada" });
  assert.deepEqual([r.status, r.cab["set-cookie"]], [401, undefined]);
  assert.match(r.json().erro, /Nome ou senha/);
  for (const [v, goes] of [["/correria/economia?x=1", "/correria/economia?x=1"], ["//outro.exemplo", "/correria"], ["https://outro.exemplo", "/correria"], ["/correria\\x", "/correria"], ["/correriax", "/correria"], ["/correria/-/entrar", "/correria"]]) {
    assert.equal((await uncooked(`/correria/-/entrar?voltar=${encodeURIComponent(v)}`, { cab: { cookie: ana } })).cab.location, goes, v);
  }
  assert.equal((await api("entrar", [1])).status, 401);
  assert.equal((await uncooked("/correria/-/api/entrar", { metodo: "POST", corpo: "{x" })).status, 400);
  assert.equal((await uncooked("/correria/-/api/entrar", { metodo: "POST", corpo: "x".repeat(20000) })).status, 413);
  s.portao.semHttps = false;
  assert.match(s.portao._byCookie("x")["set-cookie"], /; Secure$/);
});

test("os convites: só quem administra faz; o primeiro é de quem administra a casa", async (t) => {
  const { cru: uncooked, api, s, ana, criar: create, cookieDe: cookieOf } = await site(t);
  const c = s.pessoas.convidar();
  assert.match((await api("convite", { chave: c, login: "u-beto", nome: "Beto", senha: PASSWORD["u-beto"] })).json().erro, /quem é você/);
  let r = await uncooked(`/correria/-/convite/${c}`);
  assert.ok(/"nome":"Ana"/.test(r.texto) && !/Beto|Carla|Velho|Supervisor/.test(r.texto));
  const beto = await create("u-beto");
  assert.equal((await api("pessoas/convidar", { login: "u-carla" }, { cookie: beto })).status, 403);
  assert.equal((await api("pessoas", null, { cookie: beto })).status, 404);
  assert.equal((await uncooked("/correria/-/pessoas", { cab: { cookie: beto } })).cab.location, "/correria/admin");
  assert.equal((await uncooked("/correria/admin", { cab: { cookie: beto } })).cab.location, "/correria/-/conta");
  assert.equal((await uncooked("/correria/admin")).cab.location, `/correria/-/entrar?voltar=${encodeURIComponent("/correria/admin")}`);
  assert.match((await uncooked("/correria/admin", { cab: { cookie: ana } })).texto, /"tela":"admin"/);
  const { convite: invitation } = (await api("pessoas/convidar", { login: "u-carla" }, { cookie: ana })).json();
  assert.match(invitation, /^https:\/\/casa\.exemplo\/correria\/-\/convite\/[\w-]{32,}$/);
  const path = new URL(invitation).pathname;
  assert.match((await uncooked(path)).texto, /"tela":"convite".*"nome":"Carla"/);
  r = await api("convite", { chave: path.split("/").pop(), login: "u-ana", nome: "Carla", senha: "uma frase da carla" });
  assert.equal(s.pessoas.sessao(cookieOf(r).split("=")[1]).login, "u-carla", "o convite da Carla é da Carla");
  assert.match((await uncooked(path)).texto, /sem-convite/);
  const itemList = (await api("pessoas", null, { cookie: ana })).json().pessoas;
  assert.deepEqual(itemList.map((p) => [p.nome, p.entra, p.admin, p.eu]), [["Ana", true, true, true], ["Beto", true, false, false], ["Carla", true, false, false]]);
  assert.equal((await api("pessoas/convidar", { login: "u-velho" }, { cookie: ana })).status, 400);
  assert.equal((await api("pessoas/tirar", { login: "u-ana" }, { cookie: ana })).status, 400);
  assert.equal((await api("pessoas/tirar", { login: "u-beto" }, { cookie: ana })).status, 200);
  assert.equal((await api("conta", null, { cookie: beto })).status, 401, "saiu na hora");
  assert.equal((await api("outra", {}, { cookie: ana })).status, 404);
});

test("quem sai do Home Assistant sai do site", async (t) => {
  const { cru: uncooked, api, ha, s, ana, criar: create } = await site(t);
  const beto = await create("u-beto");
  assert.equal((await uncooked("/correria", { cab: { cookie: beto } })).status, 200);
  ha.logins = LOGINS.filter((u) => u.id !== "u-beto");
  s.portao.logins = createLogins((m) => s.ponte.command(m), path.join(os.tmpdir(), "nao-existe", "x.json"), { vale: 0 });
  t.after(() => fs.rmSync(path.join(os.tmpdir(), "nao-existe"), { recursive: true, force: true }));
  assert.match((await uncooked("/correria", { cab: { cookie: beto } })).cab.location, /entrar/);
  const r = await api("entrar", { nome: "Beto", senha: PASSWORD["u-beto"] });
  assert.equal(r.status, 403);
  assert.match(r.json().erro, /não está mais no Home Assistant/);
  assert.equal(r.cab["set-cookie"], undefined);
  assert.deepEqual((await api("pessoas", null, { cookie: ana })).json().pessoas.filter((p) => p.saiu).map((p) => p.nome), ["beto"]);
});

test("os logins: a lista de antes serve com o Home Assistant fora do ar", async (t) => {
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), "logins-"));
  t.after(() => fs.rmSync(folder, { recursive: true, force: true }));
  const file = path.join(folder, "logins.json"), log = console.log;
  console.log = () => {};
  t.after(() => (console.log = log));
  let v = 0, alive = true, readItems = 0;
  const command = async (m) => {
    if (!alive) throw new Error("fora");
    readItems++;
    if (m.type === "person/list") throw new Error("sem pessoas");
    return LOGINS;
  };
  const l = createLogins(command, file, { vale: 1000, agora: () => v });
  assert.deepEqual((await l()).map((u) => [u.id, u.nome, u.admin]), [["u-ana", "Ana", true], ["u-beto", "beto", false], ["u-carla", "Carla", false]]);
  await l();
  assert.equal(readItems, 2, "guardada");
  alive = false;
  v = 2000;
  assert.equal((await l()).length, 3);
  assert.equal((await createLogins(command, file)()).length, 3, "e depois de reabrir");
  assert.equal(await createLogins(command, path.join(folder, "outro.json"))(), null);
});

test("a escolha de quem abre cada app vale na lista do site", async (t) => {
  const { cru: uncooked, ana, criar: create, pasta: folder } = await site(t);
  const beto = await create("u-beto");
  const itemList = async (cookie) => JSON.parse(/id="dados">([^<]*)</.exec((await uncooked("/correria", { cab: { cookie } })).texto)[1]).apps.map((a) => a.id);
  const choice = (d) => {
    fs.mkdirSync(path.join(folder, "share", "economia"), { recursive: true });
    fs.writeFileSync(path.join(folder, "share", "economia", "acesso.json"), typeof d === "string" ? d : JSON.stringify(d));
  };
  choice({ todos: false, quem: ["0000000000000000"] });
  assert.deepEqual(await itemList(beto), ["correria", "cronologia"]);
  assert.deepEqual(await itemList(ana), ["correria", "cronologia", "economia"], "quem administra abre todos");
  const { createHash } = await import("node:crypto");
  choice({ todos: false, quem: [createHash("sha256").update("u-beto").digest("hex").slice(0, 16)] });
  assert.equal((await itemList(beto)).length, 3);
  choice("{estragado");
  assert.equal((await itemList(beto)).length, 3);
});

test("os endereços do Home Assistant levam ao site ou à casa", async (t) => {
  const { cru: uncooked, ana } = await site(t);
  assert.equal((await uncooked("/app/x_cronologia/evento/1?a=1", { cab: { cookie: ana } })).cab.location, "/correria/cronologia/evento/1?a=1");
  assert.equal((await uncooked("/correria/inventario/i/c3?a=1", { cab: { cookie: ana } })).cab.location, "/correria/inventaria/i/c3?a=1"); // um atalho de antes
  assert.equal((await uncooked("/config/zone", { cab: { cookie: ana } })).cab.location, "https://ha.exemplo/config/zone");
  assert.equal((await uncooked("/outra", { cab: { cookie: ana } })).status, 404);
  assert.equal((await uncooked("/outra", { metodo: "POST", cab: { cookie: ana } })).status, 404);
});

test("sem senha passam só o WhatsApp, o conector e o áudio da Alexa, para a porta deles", async (t) => {
  const { cru: uncooked, ana } = await site(t);
  for (const c of ["/webhook?hub.mode=x", "/mcp", "/token", "/.well-known/oauth-protected-resource/mcp", "/alexa/Ab3-_6789012345x.mp3", "/ajudante/vez", "/ajudante/entrar"]) {
    const e = (await uncooked(c, { metodo: "POST", cab: { cookie: ana, authorization: "Bearer x", "x-remote-user-id": "u-ana", "cf-connecting-ip": "1.1.1.1" }, corpo: "{}" })).json();
    assert.deepEqual([e.app, e.url, e.cab.authorization, e.cab["x-remote-user-id"], e.cab.cookie, e.cab["cf-connecting-ip"], e.cab["x-forwarded-proto"]], ["tunel", c, "Bearer x", undefined, undefined, "127.0.0.1", "https"]);
  }
  for (const c of ["/webhook/x", "/mcpx", "/ajudante", "/ajudante/vez/x", "/api/central", "/alexa/curto.mp3", "/alexa/Ab3-_6789012345x.mp3/x"]) assert.equal((await uncooked(c)).status, 404, c);
});

test("o endereço de quem chama vem do que está na frente do site, só se o site disser", async (t) => {
  const { s, cru: uncooked, ana, tela: screen } = await site(t);
  const src = async (hdr) => (await uncooked(`${screen("economia")}/`, { cab: { cookie: ana, ...hdr } })).json().cab["x-forwarded-for"];
  assert.equal(await src({ "x-forwarded-for": "9.9.9.9" }), "127.0.0.1");
  s.portao.ipDe = "x-forwarded-for";
  assert.equal(await src({ "x-forwarded-for": "9.9.9.9, 8.8.8.8" }), "8.8.8.8", "o último: o de antes a pessoa escreve");
  assert.equal(await src({}), "127.0.0.1");
});

test("a conta: os aparelhos, a senha e sair", async (t) => {
  const { api, ana, cookieDe: cookieOf } = await site(t);
  const other = cookieOf(await api("entrar", { nome: "Ana", senha: PASSWORD["u-ana"] }, { "user-agent": "Mozilla/5.0 (iPhone) Version/19 Safari/604.1" }));
  const itemList = (await api("conta", null, { cookie: ana })).json().aparelhos;
  assert.deepEqual(itemList.map((a) => [a.aparelho, a.este]).sort(), [["Chrome no Android", true], ["Safari no iPhone", false]]);
  await api("conta/desconectar", { id: itemList.find((a) => !a.este).id }, { cookie: ana });
  assert.equal((await api("conta", null, { cookie: other })).status, 401);
  const more = cookieOf(await api("entrar", { nome: "Ana", senha: PASSWORD["u-ana"] }));
  assert.equal((await api("conta/senha", { atual: PASSWORD["u-ana"], nova: "outra frase da ana" }, { cookie: ana })).status, 200);
  assert.equal((await api("conta", null, { cookie: more })).status, 401);
  const r = await api("sair", {}, { cookie: ana });
  assert.match(r.cab["set-cookie"][0], /^correria=; .*Max-Age=0/);
  assert.equal((await api("conta", null, { cookie: ana })).status, 401);
  assert.deepEqual(["Edg/1 Windows Chrome/1", "Firefox/1 Linux", "OPR/1 Mac OS X", "SamsungBrowser Android", "CriOS iPad", "Android Chrome/1 CorrerIA/1.0", ""].map(deviceOf), ["Edge no Windows", "Firefox no Linux", "Opera no Mac", "Samsung Internet no Android", "Chrome no iPad", "Aplicativo no Android", "Navegador"]);
});

test("os avisos: cada um liga no aparelho em que entrou, e quem sai não recebe mais", async (t) => {
  const { s, api, cru: uncooked, ana, criar: create } = await site(t);
  const push = await enablePush(), its = browser(push.url, "ana"), other = browser(push.url, "beto");
  t.after(() => push.fechar());
  Object.assign(s.avisos, { isPushService: (host) => host === "127.0.0.1", http: true });
  const didPlay = [];
  s.avisos.emitir = (...x) => didPlay.push(x);
  const beto = await create("u-beto");
  // quem não entrou, um pedido de outra página e o endereço que não é de um navegador
  assert.equal((await api("avisos")).status, 401);
  assert.equal((await api("avisos/ligar", { assinatura: its.assinatura })).status, 401);
  assert.equal((await api("avisos/ligar", { assinatura: its.assinatura }, { cookie: ana, origin: "https://outro.exemplo" })).status, 403);
  const bad = await api("avisos/ligar", { assinatura: { ...its.assinatura, endpoint: "http://192.168.0.1/x" } }, { cookie: ana });
  assert.deepEqual([bad.status, bad.json().erro], [400, "O site não manda avisos para este navegador. Use o Chrome, o Edge, o Firefox ou o Safari. Quem administra vê o endereço do serviço no registro do site."]);
  assert.match((await api("avisos/testar", {}, { cookie: ana })).json().erro, /^Ligue o Receber avisos/);
  assert.match((await api("avisos/tocou", { acao: "X" }, { cookie: ana })).json().erro, /não recebe os avisos/);

  assert.equal((await api("avisos", null, { cookie: ana })).json().chave, s.avisos.chave);
  assert.equal((await api("avisos/ligar", { assinatura: its.assinatura, deNovo: true }, { cookie: ana })).json().ligado, false, "abrir o site não liga sozinho");
  assert.equal((await api("avisos/ligar", { assinatura: its.assinatura }, { cookie: ana })).json().ligado, true);
  assert.equal((await api("avisos/ligar", { assinatura: other.assinatura }, { cookie: beto })).json().ligado, true);
  assert.deepEqual((await api("conta", null, { cookie: ana })).json().aparelhos.map((a) => a.avisos), [true]);
  assert.equal((await api("avisos/testar", {}, { cookie: ana })).status, 200);
  assert.deepEqual(push.veio.splice(0).map((x) => its.abrir(x.corpo).texto), ["Os avisos chegam neste aparelho."]);
  assert.equal((await api("avisos/tocou", { acao: "TOMEI", tag: "r1" }, { cookie: beto })).status, 200);
  assert.deepEqual([didPlay[0][0], didPlay[0][1].action, didPlay[0][2]], ["mobile_app_notification_action", "TOMEI", "u-beto"], "a resposta é de quem tocou");

  // a página que confirma um botão é só de quem entrou
  assert.equal((await uncooked("/correria/-/responder")).status, 302);
  assert.equal((await uncooked("/correria/-/responder", { cab: { cookie: ana } })).status, 200);

  await api("avisos/desligar", {}, { cookie: beto });
  assert.equal((await api("avisos/testar", {}, { cookie: beto })).status, 400);
  await api("sair", {}, { cookie: ana });
  assert.deepEqual(s.avisos.vivos(), [], "saiu do site, o aparelho não recebe mais");
});

test("o aplicativo do Android: o que o celular conta é de quem entrou nele, e some quando a pessoa sai", async (t) => {
  const { s, api, ana, registro: log } = await site(t), wasDone = [];
  Object.assign(s.portao.acervo.lugar, { vale: () => true, posicao: (p) => wasDone.push(["veio", p.login]), esquecer: () => wasDone.push(["esquecer"]) });
  const d = { marca: "celular-da-ana-0001", conta: ["bateria", "posicao", "compras"], bateria: { nivel: 81, estado: "charging" }, posicao: { lat: -10.5, lon: -20.25, precisao: 9, em: Date.now() }, avisos: [{ pacote: "com.exemplo.banco", texto: "Compra na Padaria Exemplo", em: Date.now() }] };
  assert.equal((await api("aparelho", d)).status, 401);
  assert.equal((await api("aparelho", d, { cookie: ana, origin: "https://outro.exemplo" })).status, 403);
  assert.equal((await api("aparelho", { ...d, marca: "" }, { cookie: ana })).status, 400);
  const r = (await api("aparelho", d, { cookie: ana })).json();
  assert.equal(s.portao.acervo.estado(`sensor.site_${r.id}_battery_level`).state, "81");
  assert.equal(s.portao.acervo.aparelho.deviceList()[0].name_by_user, "Celular de Ana");
  const arrived = [], emit = s.portao.acervo.emitir.bind(s.portao.acervo);
  s.portao.acervo.emitir = (...x) => (arrived.push(x), emit(...x));
  assert.deepEqual((await api("aparelho/mandar", { url: "https://exemplo.com/x" }, { cookie: ana })).json(), { avisos: false });
  assert.deepEqual(arrived, [["mobile_app.share", { url: "https://exemplo.com/x" }, "u-ana"]]);
  await api("sair", {}, { cookie: ana });
  assert.equal(s.portao.acervo.estado(`sensor.site_${r.id}_battery_level`), null);
  assert.deepEqual(wasDone, [["veio", "u-ana"], ["esquecer"]]);
  for (const x of ["Padaria", "10.5", "20.25", "exemplo.com/x"]) assert.ok(!log.join("\n").includes(x), `o registro não diz: ${x}`);
});

test("os arquivos do site, e nada fora da pasta deles", async (t) => {
  const { cru: uncooked } = await site(t);
  assert.match((await uncooked("/correria/-/site.css?v=1")).cab["cache-control"], /immutable/);
  assert.equal((await uncooked("/correria/-/shell.js")).cab["content-type"], "text/javascript; charset=utf-8");
  assert.match((await uncooked("/correria/-/addresses.js")).texto, /export/);
  for (const c of ["/correria/-/../../server.js", "/correria/-/..%2fserver.js", "/correria/-/nada.js", "/correria/-/", "/correria/-/pessoas.json"]) assert.equal((await uncooked(c)).status, 404, c);
  assert.equal((await uncooked("/correria/-/site.css", { metodo: "POST" })).status, 405);
});

/** A ligação de uma tela com o app dela. */
function enable(port, path, hdr = {}) {
  return new Promise((ok) => {
    const r = http.request({ host: "127.0.0.1", port: port, path: path, headers: { connection: "Upgrade", upgrade: "websocket", "sec-websocket-version": "13", "sec-websocket-key": "MDEyMzQ1Njc4OWFiY2RlZg==", ...hdr } });
    r.on("response", (x) => (x.resume(), ok({ status: x.statusCode })));
    r.on("upgrade", (x, socket, head) => {
      let came = Buffer.from(head).toString("latin1");
      socket.on("data", (p) => (came += p.toString("latin1")));
      socket.on("error", () => {});
      const end = new Promise((ranOut) => socket.on("close", ranOut));
      ok({ status: 101, socket, fim: end, ate: async (re) => {
        for (let i = 0; i < 80 && !re.test(came); i++) await new Promise((f) => setTimeout(f, 25));
        return re.exec(came);
      } });
    });
    r.on("error", () => ok({ status: 0 }));
    r.end();
  });
}

test("a casa demo: demo e 1234 abrem outros apps, e uma casa nunca chega na outra", async (t) => {
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), "demo-"));
  t.after(() => fs.rmSync(folder, { recursive: true, force: true }));
  for (const [file, txt] of [["segredo.json", "{}"], ["apps/correria/index.html", "<h1>CorrerIA</h1>"], ["apps/resolvia/index.html", "<h1>demo do ResolvIA</h1>"], ["apps/resolvia/fonts/a.woff2", "x"], ["apps/resolvia/a.exe", "x"]]) {
    fs.mkdirSync(path.dirname(path.join(folder, file)), { recursive: true });
    fs.writeFileSync(path.join(folder, file), txt);
  }
  const { s, cru: uncooked, api, ana, tela: screen, base, cookieDe: cookieOf } = await site(t, { SITE_PERFIL: "casa,demo", SITE_DEMO_PASTA: folder });
  const its = s.portao.demo.apps.find((a) => a.id === "resolvia").tela;
  assert.match((await uncooked("/correria/-/entrar")).texto, /"demo":true/);
  assert.equal((await api("entrar", { nome: "demo", senha: "12345" })).status, 401);
  let r = await api("entrar", { nome: " Demo", senha: "1234" });
  assert.equal(r.status, 200);
  assert.match(String(r.cab["set-cookie"]), /Max-Age=86400,correria-demo=1; /);
  assert.equal(r.cab["clear-site-data"], '"storage"', "o que os apps guardaram no navegador não passa de uma casa à outra");
  const demo = cookieOf(r);
  r = await uncooked("/correria/resolvia", { cab: { cookie: demo } });
  const d = JSON.parse(/id="dados">([^<]*)</.exec(r.texto)[1]);
  assert.equal(d.apps.length, 8);
  assert.equal(d.apps.find((a) => a.id === "resolvia").tela, `${its}/`);
  assert.deepEqual([d.pessoa, d.ha], [{ id: "u-ana", nome: "Ana", admin: true }, ""], "nem o endereço do Home Assistant");
  r = await uncooked(`${its}/`, { cab: { cookie: demo } });
  assert.deepEqual([r.status, r.texto, r.cab["content-type"], r.cab["x-frame-options"]], [200, "<h1>demo do ResolvIA</h1>", "text/html; charset=utf-8", "SAMEORIGIN"]);
  assert.match(r.cab["content-security-policy"], /connect-src 'self' data: blob:;.* frame-ancestors 'self'$/, "abre na página em volta, e nada sai dela");
  assert.equal((await uncooked(`${its}/fonts/a.woff2`, { cab: { cookie: demo } })).cab["content-type"], "font/woff2");
  // só o que é do app: nem o que ele não tem, nem um arquivo de outro tipo, nem o que está fora da pasta dele
  for (const c of ["/api/x", "/a.exe", "/nada.js", "/..%2f..%2fsegredo.json", "/%2e%2e/correria/index.html"]) assert.equal((await uncooked(its + c, { cab: { cookie: demo } })).status, 404, c);
  assert.equal(s.portao.demo.arquivo({ id: "resolvia" }, "/../../segredo.json"), null);
  // a de verdade não abre para o demo, nem o contrário: a tela, os pedidos e a ligação
  const opens = (url, cookie) => new Promise((ok) => {
    const q = http.request(base + url, { headers: { cookie, origin: base, connection: "Upgrade", upgrade: "websocket", "sec-websocket-key": "x".repeat(22) + "==", "sec-websocket-version": "13" } });
    q.on("upgrade", (x, so) => (so.destroy(), ok(101))).on("response", (x) => (x.resume(), ok(x.statusCode))).on("error", () => ok(0)).end();
  });
  assert.equal((await uncooked(`${screen("economia")}/api/x`, { cab: { cookie: demo } })).status, 404);
  assert.equal((await uncooked(`${its}/api/x`, { cab: { cookie: ana } })).status, 404);
  assert.deepEqual([await opens(`${screen("economia")}/ws`, demo), await opens(`${its}/ws`, ana), await opens(`${its}/ws`, demo)], [403, 403, 403]);
  assert.equal((await uncooked("/config/zone", { cab: { cookie: demo } })).status, 404);
  // no demo não há conta: só sair
  assert.match((await uncooked("/correria/-/conta", { cab: { cookie: demo } })).texto, /"tela":"demo"/);
  assert.equal((await uncooked("/correria/admin", { cab: { cookie: demo } })).cab.location, "/correria/-/conta");
  for (const route of ["conta", "pessoas", "casa"]) assert.equal((await api(route, null, { cookie: demo })).status, 404);
  for (const route of ["casa/ligar", "pessoas/cadastrar", "pessoas/apagar", "conta/senha", "conta/desconectar", "pessoas/convidar", "pessoas/tirar"]) assert.equal((await api(route, { login: "u-beto", atual: "1234", nova: "uma senha comprida" }, { cookie: demo })).status, 403, route);
  r = await api("sair", {}, { cookie: demo });
  assert.deepEqual([r.status, r.cab["clear-site-data"], r.cab["set-cookie"].filter((c) => /=; .*Max-Age=0/.test(c)).length], [200, '"storage"', 2]);
  assert.equal((await uncooked(`${its}/api/x`, { cab: { cookie: demo } })).status, 401);
  r = await api("entrar", { nome: "Ana", senha: PASSWORD["u-ana"] }, { cookie: "correria-demo=1" });
  assert.deepEqual([r.status, r.cab["clear-site-data"]], [200, '"storage"'], "a sessão do demo acabou sozinha, e a pessoa da casa entrou");
  assert.equal((await api("entrar", { nome: "Ana", senha: PASSWORD["u-ana"] })).cab["clear-site-data"], undefined);
  assert.equal((await uncooked("/correria", { cab: { cookie: ana } })).status, 200, "quem é da casa continua");
});

test("um pedido escondido no corpo de outro não chega ao app com outra pessoa no nome", async (t) => {
  const { porta: port, ana, criar: create, tela: screen, cru: uncooked, apps } = await site(t), beto = await create("u-beto");
  const concealed = "POST /api/acesso HTTP/1.1\r\nHost: x\r\nX-Remote-User-Id: u-ana\r\nContent-Length: 0\r\n\r\n", path = `${screen("economia")}/api/x`;
  /** Os bytes como foram escritos, e o que volta até a ligação fechar. */
  const bytes = (txt) => new Promise((ok) => {
    const c = net.connect(port, "127.0.0.1", () => c.write(txt));
    let v = "";
    c.on("data", (d) => (v += d)).on("error", () => {}).on("close", () => ok(v));
    setTimeout(() => c.destroy(), 700);
  });
  for (const method of ["GET", "HEAD", "OPTIONS", "DELETE"]) for (const manner of ["Transfer-Encoding: chunked", `Content-Length: ${concealed.length}`]) {
    if (method === "DELETE" && manner.startsWith("C")) continue; // o DELETE pode levar um corpo com o tamanho dito
    const before = apps.economia.veio.length;
    const body = manner.startsWith("T") ? `${concealed.length.toString(16)}\r\n${concealed}\r\n0\r\n\r\n` : concealed;
    const v = await bytes(`${method} ${path} HTTP/1.1\r\nHost: 127.0.0.1:${port}\r\nOrigin: http://127.0.0.1:${port}\r\nCookie: ${beto}\r\n${manner}\r\n\r\n${body}`);
    assert.match(v, /^HTTP\/1\.1 400 /, `${method} ${manner}`);
    assert.equal(apps.economia.veio.length, before, `${method} ${manner}: nada chegou ao app`);
  }
  // o que passa vai cada um na sua ligação
  const n = apps.economia.veio.length;
  for (let i = 0; i < 3; i++) assert.equal((await uncooked(path, { cab: { cookie: ana } })).status, 200);
  const newOnes = apps.economia.veio.slice(n);
  assert.deepEqual([newOnes.length, new Set(newOnes.map((x) => x[0])).size], [3, 3]);
});

for (const [when, env] of [["sem a casa demo", {}], ["com a casa demo pedida e as páginas dela faltando", { SITE_PERFIL: "demo", SITE_DEMO_PASTA: "/nao/existe" }]]) test(`${when}, demo e 1234 não abrem nada`, async (t) => {
  const { cru: uncooked, api } = await site(t, env);
  assert.equal((await api("entrar", { nome: "demo", senha: "1234" })).status, 401);
  assert.match((await uncooked("/correria/-/entrar")).texto, /"demo":false/);
  assert.equal((await uncooked("/correria", { cab: { cookie: "correria=demo.x" } })).status, 302);
});

test("a sessão do demo vale um dia, e as mais antigas saem quando há muitas", () => {
  let now = 1000;
  const d = new Demo({ apps: [], agora: () => now }), first = d.entrar("DEMO", "1234");
  assert.ok(d.sessao(first));
  for (let k = 0; k < DEMO_MAX; k++) d.entrar("demo", "1234");
  assert.equal(d.sessao(first), null);
  assert.equal(d.alive().length, DEMO_MAX);
  const another = d.entrar("demo", "1234");
  now += 86400001;
  assert.equal(d.sessao(another), null);
});

test("a tela ligada ao app: só de quem entrou, deste site, e cai quando a pessoa sai", async (t) => {
  const { s, api, ana, porta: port, tela: screen, base } = await site(t);
  const c = `${screen("cronologia")}/ao/vivo?x=1`;
  assert.equal((await enable(port, c, { origin: base })).status, 401);
  assert.equal((await enable(port, c, { origin: "https://outro.exemplo", cookie: ana })).status, 403);
  assert.equal((await enable(port, `${screen("cronologia")}/api/integracao/x`, { origin: base, cookie: ana })).status, 403);
  assert.equal((await enable(port, "/outra", { origin: base, cookie: ana })).status, 404);
  assert.equal((await enable(port, `${screen("cronologia")}/nao`, { origin: base, cookie: ana })).status, 418);
  const a = await enable(port, c, { origin: base, cookie: ana });
  assert.equal(a.status, 101);
  assert.deepEqual(JSON.parse((await a.ate(/\{.*\}/))[0]), { url: "/ao/vivo?x=1", quem: "u-ana", cookie: "" });
  a.socket.write(Buffer.from([0x81, 0x82, 0, 0, 0, 0, 0x6f, 0x69]));
  assert.ok(await a.ate(/eco oi/));
  assert.equal(s.portao.ligadas.size, 1);
  await api("sair", {}, { cookie: ana });
  await a.fim;
  for (let i = 0; i < 80 && s.portao.ligadas.size; i++) await new Promise((f) => setTimeout(f, 25));
  assert.equal(s.portao.ligadas.size, 0);
});

test("com um app parado, a tela diz qual, e o resto continua", async (t) => {
  const { cru: uncooked, api, ana, apps, tela: screen, porta: port, base, registro: log, s } = await site(t);
  apps.economia.s.close();
  apps.economia.s.closeAllConnections();
  let r = await uncooked(`${screen("economia")}/`, { cab: { cookie: ana, accept: "text/html" } });
  assert.equal(r.status, 502);
  assert.match(r.texto, /O EconomIA não respondeu/);
  r = await uncooked(`${screen("economia")}/api/x`, { cab: { cookie: ana } });
  assert.match(r.json().erro, /EconomIA não respondeu/);
  assert.equal((await enable(port, `${screen("economia")}/x`, { origin: base, cookie: ana })).status, 502);
  assert.equal((await uncooked(`${screen("cronologia")}/`, { cab: { cookie: ana } })).status, 200);
  assert.ok(log.some((l) => /EconomIA não respondeu/.test(l)));
  s.portao.canOpen = () => {
    throw new Error("quebrou");
  };
  r = await uncooked("/correria", { cab: { cookie: ana } });
  assert.deepEqual([r.status, r.json().erro], [500, "Algo deu errado aqui. Tente de novo."]);
  assert.equal((await api("conta", null, { cookie: ana })).status, 200);
});

test("com o Home Assistant fora do ar no primeiro acesso, a tela diz, e ninguém vira administrador", async (t) => {
  const { cru: uncooked, api, s, registro: log } = await site(t, { HA_ENDERECO: "http://127.0.0.1:9" }, { semAna: true });
  const c = log.map((l) => /\/convite\/(\S+)/.exec(l)).find(Boolean)[1];
  assert.match((await uncooked(`/correria/-/convite/${c}`)).texto, /"tela":"comecar".*"endereco":"http:\/\/127\.0\.0\.1:9"/, "o endereço do .env, para conferir");
  assert.match((await uncooked(`/correria/-/convite/${s.pessoas.convidar("u-beto", "Beto")}`)).texto, /sem-casa/, "quem foi convidado não liga nada");
  assert.equal((await api("convite", { chave: c, login: "u-ana", nome: "Ana", senha: PASSWORD["u-ana"] })).status, 503);
  assert.ok(s.pessoas.vazio());
  await s.pessoas.accept(s.pessoas.convidar("u-ana", "Ana"), { nome: "Ana", senha: PASSWORD["u-ana"] });
  const cookie = `correria=${s.pessoas.openSession("u-ana")}`;
  assert.match((await uncooked("/correria", { cab: { cookie } })).texto, /"admin":false/);
});

test("o primeiro acesso liga o site ao Home Assistant na própria tela", async (t) => {
  const { cru: uncooked, api, s, ha, pasta: folder, registro: log, cookieDe: cookieOf } = await site(t, { HA_ENDERECO: "", HA_TOKEN: "", HA_NA_TELA: "" }, { semAna: true });
  const c = log.map((l) => /\/convite\/(\S+)/.exec(l)).find(Boolean)[1], file = path.join(folder, "data", "ha.json");
  assert.match((await uncooked("/correria/-/entrar")).texto, /"comeco":true/);
  assert.match((await uncooked(`/correria/-/convite/${c}`)).texto, /"tela":"comecar"/);
  const ofIt = async (d) => (await api("ligar", { chave: c, ...d }));
  const no = async (d, sentence, status = 400) => {
    const r = await ofIt(d);
    assert.equal(r.status, status);
    assert.match(r.json().erro, sentence);
    assert.ok(!fs.existsSync(file), "o que não deu certo não fica guardado");
  };
  await no({ endereco: "", token: TOKEN }, /Escreva o endereço/);
  await no({ endereco: "ftp://x", token: TOKEN }, /Escreva o endereço/);
  await no({ endereco: ha.url, token: " " }, /Cole o token/);
  await no({ endereco: "http://127.0.0.1:9", token: TOKEN }, /não respondeu neste endereço/);
  await no({ endereco: ha.url, token: "outro" }, /não aceitou o token/);
  await no({ endereco: ha.url, token: NO_POWER }, /não administra/);
  await no({ chave: "x".repeat(43), endereco: ha.url, token: TOKEN }, /não vale mais/, 410);
  await no({ chave: s.pessoas.convidar("u-beto", "Beto"), endereco: ha.url, token: TOKEN }, /não vale mais/, 410);
  // o endereço colado do navegador, sem o http:// e com o resto do caminho
  assert.equal((await ofIt({ endereco: ` ${ha.url.slice(7)}/lovelace/0 `, token: ` ${TOKEN}\n` })).status, 200);
  assert.deepEqual(JSON.parse(fs.readFileSync(file, "utf8")), { endereco: ha.url, token: TOKEN, base: "ha" });
  if (process.platform !== "win32") assert.equal(fs.statSync(file).mode & 0o777, 0o600);
  const r = await uncooked(`/correria/-/convite/${c}`);
  assert.match(r.texto, /"tela":"convite".*"quem":\[\{"id":"u-ana","nome":"Ana"\}\]/);
  assert.ok(!r.texto.includes(TOKEN));
  const cookie = cookieOf(await api("convite", { chave: c, login: "u-ana", nome: "Ana", senha: PASSWORD["u-ana"] }));
  assert.equal((await uncooked("/config/zone", { cab: { cookie } })).cab.location, `${ha.url}/config/zone`);
  assert.equal((await ofIt({ endereco: ha.url, token: TOKEN })).status, 410, "o primeiro acesso serve uma vez");
});

test("administrar o site: a ligação com o Home Assistant", async (t) => {
  const { cru: uncooked, api, ha, ana, criar: create, s, pasta: folder } = await site(t), beto = await create("u-beto");
  assert.deepEqual((await api("casa", null, { cookie: ana })).json(), { endereco: ha.url, erro: "", base: "ha" }, "o token não volta");
  assert.match((await api("casa/desligar", {}, { cookie: ana })).json().erro, /ninguém entra/);
  assert.equal((await api("casa", null, { cookie: beto })).status, 404);
  assert.equal((await api("casa/ligar", { endereco: ha.url, token: TOKEN }, { cookie: beto })).status, 403);
  // outra casa, em que a Ana não administra: ninguém mais entraria
  const another = await connectHA();
  t.after(() => another.fechar());
  another.logins = LOGINS.map((u) => ({ ...u, id: `${u.id}-2` }));
  let r = await api("casa/ligar", { endereco: another.url, token: TOKEN }, { cookie: ana });
  assert.deepEqual([r.status, /Você não administra/.test(r.json().erro), s.ponte.ha], [400, true, ha.url]);
  another.logins = LOGINS.filter((u) => u.id !== "u-beto");
  assert.equal((await api("casa/ligar", { endereco: another.url, token: TOKEN }, { cookie: ana })).status, 200);
  assert.equal(JSON.parse(fs.readFileSync(path.join(folder, "data", "ha.json"), "utf8")).endereco, another.url);
  await uncooked("/correria", { cab: { cookie: ana } }); // a lista nova chega
  for (let i = 0; i < 80 && (await api("conta", null, { cookie: beto })).status !== 401; i++) await new Promise((ok) => setTimeout(ok, 25));
  assert.equal((await api("conta", null, { cookie: beto })).status, 401, "vale a lista da casa nova");
  another.fechar();
  assert.match((await api("casa", null, { cookie: ana })).json().erro, /não respondeu/);
  assert.equal((await uncooked("/correria/admin", { cab: { cookie: ana } })).status, 200, "sem ele, quem administra ainda conserta a ligação");
});

test("administrar o site: quem não está no Home Assistant se cadastra aqui", async (t) => {
  const { cru: uncooked, api, ana, tela: screen, cookieDe: cookieOf, s } = await site(t);
  const does = async (route, d) => (await api(`pessoas/${route}`, d, { cookie: ana }));
  for (const name of ["", " ", "x".repeat(201)]) assert.equal((await does("cadastrar", { nome: name })).status, 400);
  assert.match((await does("cadastrar", { nome: "béto" })).json().erro, /Já existe alguém/, "o Beto do Home Assistant");
  const { login } = (await does("cadastrar", { nome: " Davi " })).json();
  assert.match(login, /^[0-9a-f]{32}$/);
  assert.match((await does("cadastrar", { nome: "davi" })).json().erro, /Já existe alguém/);
  const row = async () => (await api("pessoas", null, { cookie: ana })).json().pessoas.find((p) => p.login === login);
  assert.deepEqual(await row(), { login, nome: "Davi", admin: false, daqui: true, eu: false, entra: false, convite: false, aparelhos: 0 });
  const key = (await does("convidar", { login })).json().convite.split("/").pop();
  const davi = cookieOf(await api("convite", { chave: key, nome: "Davi", senha: "uma frase do davi" }));
  assert.equal((await uncooked(`${screen("economia")}/api/x`, { cab: { cookie: davi } })).json().cab["x-remote-user-id"], login);
  assert.equal((await uncooked("/correria/admin", { cab: { cookie: davi } })).status, 302);
  // administra: entra em Administrar, e não tira de si mesmo
  assert.equal((await does("cadastrar", { login, nome: "Davi", admin: true })).json().login, login);
  assert.equal((await uncooked("/correria/admin", { cab: { cookie: davi } })).status, 200);
  assert.equal((await api("pessoas/cadastrar", { login, nome: "Davi", admin: false }, { cookie: davi })).status, 400);
  assert.equal((await api("pessoas/apagar", { login }, { cookie: davi })).status, 400);
  assert.equal((await api("casa/ligar", { endereco: s.ponte.ha, token: TOKEN }, { cookie: davi })).status, 200);
  assert.equal((await does("cadastrar", { login: "u-beto", nome: "Outro" })).status, 400, "quem é do Home Assistant se muda lá");
  assert.equal((await does("apagar", { login: "u-beto" })).status, 400);
  assert.equal((await does("apagar", { login })).status, 200);
  assert.equal((await api("conta", null, { cookie: davi })).status, 401);
  assert.equal(await row(), undefined);
});

test("o primeiro acesso com a base no site: sem Home Assistant nenhum", async (t) => {
  const { cru: uncooked, api, s, ha, pasta: folder, registro: log, cookieDe: cookieOf, tela: screen } = await site(t, { HA_ENDERECO: "", HA_TOKEN: "", HA_NA_TELA: "" }, { semAna: true });
  const c = log.map((l) => /\/convite\/(\S+)/.exec(l)).find(Boolean)[1], file = path.join(folder, "data", "ha.json");
  assert.equal(s.ponte.modo(), "", "até escolher, os apps esperam");
  assert.equal((await api("comecar", { chave: c, nome: "Ana", senha: "curta" })).status, 400);
  assert.ok(!fs.existsSync(file) && s.pessoas.vazio(), "uma senha recusada não escolhe nada");
  const r = await api("comecar", { chave: c, nome: " Ana ", senha: PASSWORD["u-ana"] }), ana = cookieOf(r);
  assert.deepEqual([r.status, s.ponte.modo(), JSON.parse(fs.readFileSync(file, "utf8"))], [200, "site", { endereco: "", token: "", base: "site" }]);
  assert.equal((await api("comecar", { chave: c, nome: "Beto", senha: PASSWORD["u-beto"] })).status, 410);
  const key = s.pessoas.convidar(); // um primeiro convite esquecido não abre a casa de novo
  assert.equal((await api("ligar", { chave: key, endereco: ha.url, token: TOKEN })).status, 410);
  assert.match((await uncooked("/correria/admin", { cab: { cookie: ana } })).texto, /"admin":true,"base":"site"/);
  assert.match((await uncooked("/correria", { cab: { cookie: ana } })).texto, /"ha":"","base":"site","aparelhos":false/, "os apps ficam sabendo");
  const [me] = (await api("pessoas", null, { cookie: ana })).json().pessoas;
  assert.deepEqual([me.nome, me.admin, me.eu, me.entra], ["Ana", true, true, true]);
  assert.equal((await uncooked(`${screen("economia")}/api/x`, { cab: { cookie: ana } })).json().cab["x-remote-user-id"], me.login);

  // mão única: quem se cadastra aqui aparece nos apps, e quem está só no CronologIA não entra no site nem aparece aqui
  fs.mkdirSync(path.join(folder, "share", "cronologia"), { recursive: true });
  fs.writeFileSync(path.join(folder, "share", "cronologia", "integracao.json"), JSON.stringify({ pessoas: [{ nome: "Davi", pet: false }] }));
  assert.equal((await api("pessoas/cadastrar", { nome: "Beto" }, { cookie: ana })).status, 200);
  const itemList = async () => (await api("pessoas", null, { cookie: ana })).json().pessoas.map((p) => [p.nome, p.entra]);
  assert.deepEqual(await itemList(), [["Ana", true], ["Beto", false]]);
  assert.deepEqual(s.ponte.casa.doMerge({ type: "get_states" }, []).map((e) => e.attributes.friendly_name), ["Ana", "Beto"]);

  // os aparelhos: o Home Assistant ligado só para eles, e desligado
  const collection = async () => (await api("acervo", null, { cookie: ana })).json();
  assert.equal((await collection()).trazer, false);
  assert.equal((await api("acervo/trazer", null, { cookie: ana })).status, 400);
  assert.deepEqual((await api("casa", null, { cookie: ana })).json(), { endereco: "", erro: "", base: "site" });
  assert.equal((await api("casa/ligar", { endereco: ha.url, token: TOKEN }, { cookie: ana })).status, 200);
  assert.deepEqual([s.ponte.modo(), (await itemList()).length], ["aparelhos", 2], "as pessoas continuam as do site");
  ha.estados.push({ entity_id: "todo.compras", state: "1", attributes: { friendly_name: "Compras" } });
  ha.itens["todo.compras"] = [{ uid: "a", summary: "Pão", status: "needs_action" }];
  assert.deepEqual([(await collection()).trazer, (await api("acervo/trazer", null, { cookie: ana })).json().itens], [true, [{ id: "todo.compras", tipo: "lista", nome: "Compras", ja: false }]]);
  assert.deepEqual((await api("acervo/trazer", { ids: ["todo.compras"] }, { cookie: ana })).json(), { trazidas: ["Compras"], faltou: [] });
  assert.deepEqual((await collection()).itens.map((x) => [x.id, x.quantos]), [["todo.compras", 1]]);
  assert.equal((await api("casa/desligar", {}, { cookie: ana })).status, 200);
  assert.deepEqual([s.ponte.modo(), JSON.parse(fs.readFileSync(file, "utf8")).token], ["site", ""], "o token sai do arquivo");
});

test("administrar o site: as listas e as agendas", async (t) => {
  const { api, ana, criar: create, s } = await site(t), beto = await create("u-beto");
  for (const r of [await api("lugares", null, { cookie: ana }), await api("lugares/salvar", { id: "zone.home", lat: 1, lon: 1 }, { cookie: ana })]) assert.equal(r.status, 404, "os lugares são do Home Assistant");
  const does = (route, d) => api(`acervo/${route}`, d, { cookie: ana }), items = async () => (await api("acervo", null, { cookie: ana })).json().itens;
  assert.equal((await api("acervo", null, { cookie: beto })).status, 404);
  assert.equal((await api("acervo/salvar", { tipo: "lista", nome: "X" }, { cookie: beto })).status, 403);
  assert.deepEqual([(await does("salvar", { tipo: "lista", nome: "Compras" })).status, (await does("salvar", { tipo: "agenda", nome: "Família" })).status], [200, 200]);
  s.ponte.casa.servico("add_item", "todo.site_compras", { item: "Pão" });
  assert.deepEqual(await items(), [{ id: "todo.site_compras", tipo: "lista", nome: "Compras", quantos: 1 }, { id: "calendar.site_familia", tipo: "agenda", nome: "Família", quantos: 0 }]);
  for (const [d, sentence] of [[{ tipo: "x", nome: "Y" }, /Escolha/], [{ tipo: "lista", nome: "" }, /Escreva o nome/], [{ id: "todo.outra", nome: "Y" }, /não existe mais/]]) {
    const r = await does("salvar", d);
    assert.equal(r.status, 400);
    assert.match(r.json().erro, sentence);
  }
  assert.equal((await does("salvar", { id: "todo.site_compras", nome: "Mercado" })).status, 200);
  assert.equal((await does("apagar", { id: "calendar.site_familia" })).status, 200);
  assert.deepEqual((await items()).map((x) => x.nome), ["Mercado"]);
});

test("administrar o site: os lugares e o tempo só existem com a base no site", async (t) => {
  const { api, s, registro: log, cookieDe: cookieOf } = await site(t, { HA_ENDERECO: "", HA_TOKEN: "", HA_NA_TELA: "" }, { semAna: true }), duration = await enableWeather();
  t.after(() => duration.fechar());
  const c = log.map((l) => /\/convite\/(\S+)/.exec(l)).find(Boolean)[1], { lugar: place } = s.portao.acervo, ana = cookieOf(await api("comecar", { chave: c, nome: "Ana", senha: PASSWORD["u-ana"] }));
  Object.assign(place, { bases: duration.bases, cidades: duration.url });
  const does = (route, d, cookie = ana) => api(route, d, { cookie }), view = async () => (await api("lugares", null, { cookie: ana })).json();
  const davi = (await does("pessoas/cadastrar", { nome: "Davi" })).json().login, ofDavi = cookieOf(await api("convite", { chave: s.pessoas.convidar(davi, "Davi"), nome: "Davi", senha: "uma frase do davi" }));
  assert.deepEqual([(await api("lugares", null, { cookie: ofDavi })).status, (await does("lugares/salvar", { id: "zone.home", lat: 1, lon: 1 }, ofDavi)).status], [404, 403]);
  const { achados: findings } = (await does("lugares/procurar", { texto: "Campinas, SP" })).json();
  assert.equal((await does("lugares/salvar", { id: "zone.home", onde: findings[0].nome, ...findings[0] })).status, 200);
  await place.lendo;
  assert.deepEqual((await view()).tempo.agora, { cond: "clear-night", temp: 23.4 });
  assert.equal((await does("tempo/escolher", { fonte: "openweather", chave: "f".repeat(32) })).status, 502);
  assert.equal((await does("tempo/escolher", { fonte: "open-meteo" })).status, 200);
  const { id } = (await does("lugares/salvar", { nome: "Escola", lat: -22.91, lon: -47.07, raio: 200 })).json();
  assert.deepEqual((await view()).lugares.map((x) => x.nome), ["Casa", "Escola"]);
  assert.equal((await does("lugares/apagar", { id })).status, 200);
  assert.equal((await does("lugares/apagar", { id })).status, 404);
  // quem sai do site leva a posição junto
  for (const route of ["pessoas/tirar", "pessoas/apagar"]) {
    place.posicao({ id: "abcd1234", login: davi, lat: -22.9, lon: -47.06 });
    assert.equal((await view()).celulares, true);
    assert.equal((await does(route, { login: davi })).status, 200);
    assert.equal((await view()).celulares, false);
  }
  assert.ok(!log.join().includes("-22.9"), "o lugar nunca vai para o registro");
});

test("um pedido pela metade é recusado com uma frase, e nada muda", async (t) => {
  const { s, api, cru: uncooked, base, registro: log, cookieDe: cookieOf } = await site(t, { HA_ENDERECO: "", HA_TOKEN: "", HA_NA_TELA: "" }, { semAna: true });
  const c = log.map((l) => /\/convite\/(\S+)/.exec(l)).find(Boolean)[1], { lugar: place } = s.portao.acervo;
  Object.assign(place, { bases: {}, cidades: "http://127.0.0.1:9" });
  const ana = cookieOf(await api("comecar", { chave: c, nome: "Ana", senha: PASSWORD["u-ana"] })), other = cookieOf(await api("entrar", { nome: "Ana", senha: PASSWORD["u-ana"] }));
  await api("pessoas/cadastrar", { nome: "Carla" }, { cookie: ana });
  const snapshotView = () => JSON.stringify([s.pessoas.d.daqui, s.pessoas.d.pessoas.map((p) => p.login), s.pessoas.d.convites.length, s.portao.acervo.summary(), place.publicItem()]), before = snapshotView();
  const responses = {};
  for (const route of ["acervo/salvar", "acervo/apagar", "lugares/procurar", "lugares/salvar", "lugares/apagar", "tempo/escolher", "pessoas/cadastrar", "pessoas/apagar", "pessoas/convidar", "pessoas/tirar", "nada/disto",
    "entrar", "convite", "conta/senha", "avisos/ligar", "aparelho", "aparelho/mandar"]) for (const body of ["{}", "[]", "", "null", '"oi"', "{"]) {
    const r = await uncooked(`/correria/-/api/${route}`, { metodo: "POST", cab: { origin: base, "content-type": "application/json", cookie: ana }, corpo: body });
    assert.ok(r.status < 500, `${route} ${body}: ${r.status} ${r.texto}`);
    if (r.status >= 400) assert.match(r.json().erro, /^[A-ZÉ].*\.$/, `${route}: diz o que faltou`);
    assert.notEqual(r.json().erro, "Entre de novo no site.", `${route}: a sessão continua`);
    (responses[r.status] ||= new Set()).add(route);
  }
  assert.deepEqual([...responses[200] || []], ["pessoas/tirar"], "tirar o acesso de ninguém não é erro");
  assert.equal(snapshotView(), before);
  assert.ok(!log.some((x) => /TypeError|undefined/.test(x)), log.join("\n"));
  // sem dizer qual aparelho, saem todos os outros, e nunca o que pediu
  assert.equal((await api("conta/desconectar", {}, { cookie: ana })).status, 200);
  assert.deepEqual([(await api("conta", null, { cookie: ana })).status, (await api("conta", null, { cookie: other })).status], [200, 401]);
});

test("o que falta no .env aparece em palavras", () => {
  assert.equal(missing({}).length, 2);
  const correct = { SITE_ENDERECO: "https://casa.exemplo", HA_ENDERECO: "http://192.168.1.10:8123", HA_TOKEN: "x", SITE_CHAVE: "x".repeat(24) };
  assert.deepEqual(missing(correct), []);
  assert.deepEqual(missing({ SITE_ENDERECO: correct.SITE_ENDERECO, SITE_CHAVE: correct.SITE_CHAVE }), [], "o Home Assistant se liga na tela");
  assert.match(missing({ ...correct, SITE_ENDERECO: "http://casa.exemplo" })[0], /SITE_ENDERECO/);
  assert.deepEqual(missing({ ...correct, SITE_ENDERECO: "http://192.168.1.5:8080", SITE_SEM_HTTPS: "1" }), []);
  assert.match(missing({ ...correct, HA_ENDERECO: "192.168.1.10" })[0], /HA_ENDERECO/);
});
