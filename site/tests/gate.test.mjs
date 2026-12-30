import assert from "node:assert/strict";
import fs from "node:fs";
import http from "node:http";
import net from "node:net";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { DEMO_MAX, Demo } from "../app/lib/demo.js";
import { aparelhoDe } from "../app/lib/gate.js";
import { aceitar } from "../app/lib/ws.js";
import { abrir, criaLogins, falta } from "../app/server.js";
import { LOGINS, SEM_PODER, TOKEN, ligarHA } from "./_ha.mjs";
import { ligarPush, navegador } from "./_push.mjs";
import { ligarTempo } from "./_weather.mjs";

const SENHA = { "u-ana": "uma frase da ana", "u-beto": "uma frase do beto" };

/** Um app de mentira: devolve o que recebeu. */
async function ligarApp(nome) {
  const veio = []; // cada pedido que chegou: a porta da ligação e quem pediu
  const s = http.createServer(async (req, res) => {
    veio.push([req.socket.remotePort, req.method, req.url, req.headers["x-remote-user-id"]]);
    const partes = [];
    for await (const p of req) partes.push(p);
    res.writeHead(200, { "content-type": "application/json", "x-app": nome, "set-cookie": "do-app=1" });
    res.end(JSON.stringify({ app: nome, metodo: req.method, url: req.url, cab: req.headers, corpo: Buffer.concat(partes).toString() }));
  });
  s.on("upgrade", (req, socket, head) => {
    if (req.url === "/nao") return socket.end("HTTP/1.1 418 Nao\r\nContent-Length: 0\r\nConnection: close\r\n\r\n");
    const w = aceitar(req, socket, head);
    w.enviar(JSON.stringify({ url: req.url, quem: req.headers["x-remote-user-id"], cookie: req.headers.cookie || "" }));
    w.on("mensagem", (m) => w.enviar(typeof m === "string" ? `eco ${m}` : m));
  });
  await new Promise((ok) => s.listen(0, "127.0.0.1", ok));
  return { s, veio, url: `http://127.0.0.1:${s.address().port}` };
}

/** O site inteiro, na frente de três apps e de uma casa de mentira. */
async function site(t, env = {}, { semAna = false } = {}) {
  const pasta = fs.mkdtempSync(path.join(os.tmpdir(), "site-"));
  const ha = await ligarHA(), apps = {}, nomes = ["correria", "cronologia", "economia"], tunel = await ligarApp("tunel");
  for (const n of nomes) apps[n] = await ligarApp(n);
  const log = console.log, registro = [];
  console.log = (...x) => registro.push(x.join(" "));
  t.after(() => (console.log = log));
  const s = abrir({ SITE_DADOS: path.join(pasta, "data"), SITE_SHARE: path.join(pasta, "share"), SITE_MIDIA: path.join(pasta, "media"), SITE_ENDERECO: "https://casa.exemplo", SITE_SEM_HTTPS: "1", HA_ENDERECO: ha.url, HA_TOKEN: TOKEN,
    HA_NA_TELA: "https://ha.exemplo", SITE_CHAVE: "uma-chave-so-deste-site-de-teste", SITE_PORTA: "0", SITE_PORTA_PONTE: "0", SITE_ESCUTA: "127.0.0.1", SITE_QUAIS: nomes.join(", "), SITE_APPS: JSON.stringify(Object.fromEntries(nomes.map((n) => [n, apps[n].url]))), SITE_TUNEL: tunel.url, ...env });
  await s.pronto;
  const porta = s.portao.servidor.address().port, base = `http://127.0.0.1:${porta}`;
  t.after(() => {
    s.fechar();
    ha.fechar();
    for (const a of [...Object.values(apps), tunel]) (a.s.close(), a.s.closeAllConnections());
    fs.rmSync(pasta, { recursive: true, force: true });
  });
  /** Um pedido cru: sem o que o fetch acrescenta ou esconde. */
  const cru = (caminho, { metodo = "GET", cab = {}, corpo = "" } = {}) => new Promise((ok, erro) => {
    const r = http.request({ host: "127.0.0.1", port: porta, method: metodo, path: caminho, headers: cab }, (x) => {
      const partes = [];
      x.on("data", (p) => partes.push(p));
      x.on("end", () => {
        const texto = Buffer.concat(partes).toString();
        ok({ status: x.statusCode, cab: x.headers, texto, json: () => JSON.parse(texto) });
      });
    });
    r.on("error", erro);
    r.end(corpo);
  });
  const api = (rota, d, cab = {}) => cru(`/correria/-/api/${rota}`, { metodo: d ? "POST" : "GET", cab: { origin: base, "content-type": "application/json", "user-agent": "Mozilla/5.0 (Linux; Android 16) Chrome/140 Mobile", ...cab }, corpo: d ? JSON.stringify(d) : "" });
  const cookieDe = (r) => String(r.cab["set-cookie"]).split(";")[0];
  /** Cria a pessoa e devolve o cookie dela. */
  const criar = async (login) => cookieDe(await api("convite", { chave: s.pessoas.convidar(login, LOGINS.find((u) => u.id === login).name), nome: LOGINS.find((u) => u.id === login).name, senha: SENHA[login] }));
  const ana = semAna ? null : await criar("u-ana");
  const tela = (id) => s.apps.find((a) => a.id === id).tela;
  return { s, ha, apps, base, porta, cru, api, criar, cookieDe, ana, tela, pasta, registro };
}

test("sem entrar, só aparece a página de entrar", async (t) => {
  const { cru, api, tela } = await site(t);
  let r = await cru("/correria/economia/item/a?x=1");
  assert.equal(r.status, 302);
  assert.equal(r.cab.location, `/correria/-/entrar?voltar=${encodeURIComponent("/correria/economia/item/a?x=1")}`);
  assert.equal((await cru("/")).cab.location, "/correria");
  r = await cru(`${tela("economia")}/api/dados`);
  assert.equal(r.status, 401);
  assert.ok(!r.cab["x-app"]);
  r = await cru(`${tela("economia")}/`, { cab: { accept: "text/html" } });
  assert.match(r.texto, /Entre de novo/);
  assert.equal(r.cab["x-frame-options"], "SAMEORIGIN");
  for (const rota of ["conta", "pessoas"]) assert.equal((await api(rota)).status, 401);
  for (const rota of ["pessoas/convidar", "pessoas/tirar", "conta/senha", "sair"]) assert.equal((await api(rota, { login: "u-beto" })).status, 401);
  assert.equal((await cru("/config/zone")).status, 404, "nem o endereço do Home Assistant");
  assert.equal((await cru("/api/states")).status, 404);
  r = await cru("/correria/-/entrar");
  assert.equal(r.status, 200);
  assert.match(r.cab["content-security-policy"], /frame-ancestors 'none'/);
  assert.ok(!/Ana|Beto|u-ana/.test(r.texto), "a página de entrar não diz quem é da casa");
  assert.match((await cru("/robots.txt")).texto, /Disallow: \//);
});

test("quem entrou abre os apps, que recebem quem é a pessoa, e nada do que veio de fora com esse nome", async (t) => {
  const { cru, ana, tela } = await site(t);
  let r = await cru("/correria/economia", { cab: { cookie: ana } });
  assert.equal(r.status, 200);
  const d = JSON.parse(/id="dados">([^<]*)</.exec(r.texto)[1]);
  assert.deepEqual(d.apps.map((a) => [a.id, a.endereco]), [["correria", "/correria"], ["cronologia", "/correria/cronologia"], ["economia", "/correria/economia"]]);
  assert.deepEqual(d.pessoa, { id: "u-ana", nome: "Ana", admin: true });
  assert.equal(r.cab["cache-control"], "no-store");
  r = await cru(`${tela("economia")}/api/x%20y?z=1`, { metodo: "POST", cab: { cookie: `a=1; ${ana}; b=2`, origin: "http://127.0.0.1:1", host: "127.0.0.1:1", "x-remote-user-id": "u-outro", "x-ingress-path": "/outro", "X-Forwarded-For": "1.2.3.4", "x-hass-is-admin": "1", "cf-connecting-ip": "1.1.1.1", "x-meu": "1" }, corpo: "ação" });
  const e = r.json();
  assert.deepEqual([e.app, e.metodo, e.url, e.corpo], ["economia", "POST", "/api/x%20y?z=1", "ação"]);
  assert.deepEqual([e.cab["x-remote-user-id"], e.cab["x-remote-user-name"], e.cab["x-ingress-path"], e.cab["x-forwarded-for"], e.cab["x-meu"]], ["u-ana", "Ana", tela("economia"), "127.0.0.1", "1"]);
  for (const k of ["x-hass-is-admin", "cf-connecting-ip"]) assert.equal(e.cab[k], undefined);
  assert.equal(e.cab.cookie, "a=1; b=2", "o cookie do site fica no site");
  assert.equal(r.cab["x-frame-options"], "SAMEORIGIN");
  assert.equal((await cru(tela("economia"), { cab: { cookie: ana } })).json().url, "/");
  assert.equal((await cru(`${tela("economia")}x/`, { cab: { cookie: ana } })).status, 404);
  assert.equal((await cru(`${tela("economia")}/`, { metodo: "HEAD", cab: { cookie: ana } })).texto, "");
});

test("o que um app pede ao outro com chave não passa pela internet, escrito de nenhum jeito", async (t) => {
  const { cru, ana, tela } = await site(t);
  for (const c of ["/api/integracao", "/api/integracao/fazer", "/api/central/x", "//api//integracao/x", "/API/Integracao", "/%61pi/integracao/x", "/api/x/../integracao", "/%2e%2e/api", "/a%5c..%5cb", "/%zz", "/a%00b"]) {
    assert.equal((await cru(tela("correria") + c, { cab: { cookie: ana } })).status, 404, c);
  }
  assert.equal((await cru(`${tela("correria")}/api/integracoes`, { cab: { cookie: ana } })).status, 200);
});

test("uma página de fora não manda nada em nome da pessoa", async (t) => {
  const { cru, api, ana, tela, base } = await site(t);
  const manda = (cab) => cru(`${tela("economia")}/api/x`, { metodo: "POST", cab: { cookie: ana, ...cab } });
  assert.equal((await manda({ origin: base })).status, 200);
  assert.equal((await manda({})).status, 200, "sem o cabeçalho, como fazem os programas");
  for (const cab of [{ origin: "https://outro.exemplo" }, { origin: "null" }, { origin: "nada" }, { "sec-fetch-site": "cross-site" }, { "sec-fetch-site": "same-site" }]) assert.equal((await manda(cab)).status, 403, JSON.stringify(cab));
  assert.equal((await api("sair", {}, { cookie: ana, origin: "https://outro.exemplo" })).status, 403);
  assert.equal((await api("conta", null, { cookie: ana })).status, 200, "e continua dentro");
});

test("entrar: o cookie, a senha errada, o lugar de voltar", async (t) => {
  const { cru, api, ana, s } = await site(t);
  let r = await api("entrar", { nome: "ana", senha: SENHA["u-ana"] });
  assert.match(r.cab["set-cookie"][0], /^correria=[\w-]{40,}; Path=\/; HttpOnly; SameSite=Lax; Max-Age=7776000$/);
  assert.notEqual(r.cab["set-cookie"][0].split(";")[0], ana);
  r = await api("entrar", { nome: "Ana", senha: "errada errada" });
  assert.deepEqual([r.status, r.cab["set-cookie"]], [401, undefined]);
  assert.match(r.json().erro, /Nome ou senha/);
  for (const [v, vai] of [["/correria/economia?x=1", "/correria/economia?x=1"], ["//outro.exemplo", "/correria"], ["https://outro.exemplo", "/correria"], ["/correria\\x", "/correria"], ["/correriax", "/correria"], ["/correria/-/entrar", "/correria"]]) {
    assert.equal((await cru(`/correria/-/entrar?voltar=${encodeURIComponent(v)}`, { cab: { cookie: ana } })).cab.location, vai, v);
  }
  assert.equal((await api("entrar", [1])).status, 401);
  assert.equal((await cru("/correria/-/api/entrar", { metodo: "POST", corpo: "{x" })).status, 400);
  assert.equal((await cru("/correria/-/api/entrar", { metodo: "POST", corpo: "x".repeat(20000) })).status, 413);
  s.portao.semHttps = false;
  assert.match(s.portao._porCookie("x")["set-cookie"], /; Secure$/);
});

test("os convites: só quem administra faz; o primeiro é de quem administra a casa", async (t) => {
  const { cru, api, s, ana, criar, cookieDe } = await site(t);
  const c = s.pessoas.convidar();
  assert.match((await api("convite", { chave: c, login: "u-beto", nome: "Beto", senha: SENHA["u-beto"] })).json().erro, /quem é você/);
  let r = await cru(`/correria/-/convite/${c}`);
  assert.ok(/"nome":"Ana"/.test(r.texto) && !/Beto|Carla|Velho|Supervisor/.test(r.texto));
  const beto = await criar("u-beto");
  assert.equal((await api("pessoas/convidar", { login: "u-carla" }, { cookie: beto })).status, 403);
  assert.equal((await api("pessoas", null, { cookie: beto })).status, 404);
  assert.equal((await cru("/correria/-/pessoas", { cab: { cookie: beto } })).cab.location, "/correria/admin");
  assert.equal((await cru("/correria/admin", { cab: { cookie: beto } })).cab.location, "/correria/-/conta");
  assert.equal((await cru("/correria/admin")).cab.location, `/correria/-/entrar?voltar=${encodeURIComponent("/correria/admin")}`);
  assert.match((await cru("/correria/admin", { cab: { cookie: ana } })).texto, /"tela":"admin"/);
  const { convite } = (await api("pessoas/convidar", { login: "u-carla" }, { cookie: ana })).json();
  assert.match(convite, /^https:\/\/casa\.exemplo\/correria\/-\/convite\/[\w-]{32,}$/);
  const caminho = new URL(convite).pathname;
  assert.match((await cru(caminho)).texto, /"tela":"convite".*"nome":"Carla"/);
  r = await api("convite", { chave: caminho.split("/").pop(), login: "u-ana", nome: "Carla", senha: "uma frase da carla" });
  assert.equal(s.pessoas.sessao(cookieDe(r).split("=")[1]).login, "u-carla", "o convite da Carla é da Carla");
  assert.match((await cru(caminho)).texto, /sem-convite/);
  const lista = (await api("pessoas", null, { cookie: ana })).json().pessoas;
  assert.deepEqual(lista.map((p) => [p.nome, p.entra, p.admin, p.eu]), [["Ana", true, true, true], ["Beto", true, false, false], ["Carla", true, false, false]]);
  assert.equal((await api("pessoas/convidar", { login: "u-velho" }, { cookie: ana })).status, 400);
  assert.equal((await api("pessoas/tirar", { login: "u-ana" }, { cookie: ana })).status, 400);
  assert.equal((await api("pessoas/tirar", { login: "u-beto" }, { cookie: ana })).status, 200);
  assert.equal((await api("conta", null, { cookie: beto })).status, 401, "saiu na hora");
  assert.equal((await api("outra", {}, { cookie: ana })).status, 404);
});

test("quem sai do Home Assistant sai do site", async (t) => {
  const { cru, api, ha, s, ana, criar } = await site(t);
  const beto = await criar("u-beto");
  assert.equal((await cru("/correria", { cab: { cookie: beto } })).status, 200);
  ha.logins = LOGINS.filter((u) => u.id !== "u-beto");
  s.portao.logins = criaLogins((m) => s.ponte.comando(m), path.join(os.tmpdir(), "nao-existe", "x.json"), { vale: 0 });
  t.after(() => fs.rmSync(path.join(os.tmpdir(), "nao-existe"), { recursive: true, force: true }));
  assert.match((await cru("/correria", { cab: { cookie: beto } })).cab.location, /entrar/);
  const r = await api("entrar", { nome: "Beto", senha: SENHA["u-beto"] });
  assert.equal(r.status, 403);
  assert.match(r.json().erro, /não está mais no Home Assistant/);
  assert.equal(r.cab["set-cookie"], undefined);
  assert.deepEqual((await api("pessoas", null, { cookie: ana })).json().pessoas.filter((p) => p.saiu).map((p) => p.nome), ["beto"]);
});

test("os logins: a lista de antes serve com o Home Assistant fora do ar", async (t) => {
  const pasta = fs.mkdtempSync(path.join(os.tmpdir(), "logins-"));
  t.after(() => fs.rmSync(pasta, { recursive: true, force: true }));
  const arq = path.join(pasta, "logins.json"), log = console.log;
  console.log = () => {};
  t.after(() => (console.log = log));
  let v = 0, vivo = true, lidas = 0;
  const comando = async (m) => {
    if (!vivo) throw new Error("fora");
    lidas++;
    if (m.type === "person/list") throw new Error("sem pessoas");
    return LOGINS;
  };
  const l = criaLogins(comando, arq, { vale: 1000, agora: () => v });
  assert.deepEqual((await l()).map((u) => [u.id, u.nome, u.admin]), [["u-ana", "Ana", true], ["u-beto", "beto", false], ["u-carla", "Carla", false]]);
  await l();
  assert.equal(lidas, 2, "guardada");
  vivo = false;
  v = 2000;
  assert.equal((await l()).length, 3);
  assert.equal((await criaLogins(comando, arq)()).length, 3, "e depois de reabrir");
  assert.equal(await criaLogins(comando, path.join(pasta, "outro.json"))(), null);
});

test("a escolha de quem abre cada app vale na lista do site", async (t) => {
  const { cru, ana, criar, pasta } = await site(t);
  const beto = await criar("u-beto");
  const lista = async (cookie) => JSON.parse(/id="dados">([^<]*)</.exec((await cru("/correria", { cab: { cookie } })).texto)[1]).apps.map((a) => a.id);
  const escolha = (d) => {
    fs.mkdirSync(path.join(pasta, "share", "economia"), { recursive: true });
    fs.writeFileSync(path.join(pasta, "share", "economia", "acesso.json"), typeof d === "string" ? d : JSON.stringify(d));
  };
  escolha({ todos: false, quem: ["0000000000000000"] });
  assert.deepEqual(await lista(beto), ["correria", "cronologia"]);
  assert.deepEqual(await lista(ana), ["correria", "cronologia", "economia"], "quem administra abre todos");
  const { createHash } = await import("node:crypto");
  escolha({ todos: false, quem: [createHash("sha256").update("u-beto").digest("hex").slice(0, 16)] });
  assert.equal((await lista(beto)).length, 3);
  escolha("{estragado");
  assert.equal((await lista(beto)).length, 3);
});

test("os endereços do Home Assistant levam ao site ou à casa", async (t) => {
  const { cru, ana } = await site(t);
  assert.equal((await cru("/app/x_cronologia/evento/1?a=1", { cab: { cookie: ana } })).cab.location, "/correria/cronologia/evento/1?a=1");
  assert.equal((await cru("/correria/inventario/i/c3?a=1", { cab: { cookie: ana } })).cab.location, "/correria/inventaria/i/c3?a=1"); // um atalho de antes
  assert.equal((await cru("/config/zone", { cab: { cookie: ana } })).cab.location, "https://ha.exemplo/config/zone");
  assert.equal((await cru("/outra", { cab: { cookie: ana } })).status, 404);
  assert.equal((await cru("/outra", { metodo: "POST", cab: { cookie: ana } })).status, 404);
});

test("sem senha passam só o WhatsApp, o conector e o áudio da Alexa, para a porta deles", async (t) => {
  const { cru, ana } = await site(t);
  for (const c of ["/webhook?hub.mode=x", "/mcp", "/token", "/.well-known/oauth-protected-resource/mcp", "/alexa/Ab3-_6789012345x.mp3", "/ajudante/vez", "/ajudante/entrar"]) {
    const e = (await cru(c, { metodo: "POST", cab: { cookie: ana, authorization: "Bearer x", "x-remote-user-id": "u-ana", "cf-connecting-ip": "1.1.1.1" }, corpo: "{}" })).json();
    assert.deepEqual([e.app, e.url, e.cab.authorization, e.cab["x-remote-user-id"], e.cab.cookie, e.cab["cf-connecting-ip"], e.cab["x-forwarded-proto"]], ["tunel", c, "Bearer x", undefined, undefined, "127.0.0.1", "https"]);
  }
  for (const c of ["/webhook/x", "/mcpx", "/ajudante", "/ajudante/vez/x", "/api/central", "/alexa/curto.mp3", "/alexa/Ab3-_6789012345x.mp3/x"]) assert.equal((await cru(c)).status, 404, c);
});

test("o endereço de quem chama vem do que está na frente do site, só se o site disser", async (t) => {
  const { s, cru, ana, tela } = await site(t);
  const de = async (cab) => (await cru(`${tela("economia")}/`, { cab: { cookie: ana, ...cab } })).json().cab["x-forwarded-for"];
  assert.equal(await de({ "x-forwarded-for": "9.9.9.9" }), "127.0.0.1");
  s.portao.ipDe = "x-forwarded-for";
  assert.equal(await de({ "x-forwarded-for": "9.9.9.9, 8.8.8.8" }), "8.8.8.8", "o último: o de antes a pessoa escreve");
  assert.equal(await de({}), "127.0.0.1");
});

test("a conta: os aparelhos, a senha e sair", async (t) => {
  const { api, ana, cookieDe } = await site(t);
  const outro = cookieDe(await api("entrar", { nome: "Ana", senha: SENHA["u-ana"] }, { "user-agent": "Mozilla/5.0 (iPhone) Version/19 Safari/604.1" }));
  const lista = (await api("conta", null, { cookie: ana })).json().aparelhos;
  assert.deepEqual(lista.map((a) => [a.aparelho, a.este]).sort(), [["Chrome no Android", true], ["Safari no iPhone", false]]);
  await api("conta/desconectar", { id: lista.find((a) => !a.este).id }, { cookie: ana });
  assert.equal((await api("conta", null, { cookie: outro })).status, 401);
  const mais = cookieDe(await api("entrar", { nome: "Ana", senha: SENHA["u-ana"] }));
  assert.equal((await api("conta/senha", { atual: SENHA["u-ana"], nova: "outra frase da ana" }, { cookie: ana })).status, 200);
  assert.equal((await api("conta", null, { cookie: mais })).status, 401);
  const r = await api("sair", {}, { cookie: ana });
  assert.match(r.cab["set-cookie"][0], /^correria=; .*Max-Age=0/);
  assert.equal((await api("conta", null, { cookie: ana })).status, 401);
  assert.deepEqual(["Edg/1 Windows Chrome/1", "Firefox/1 Linux", "OPR/1 Mac OS X", "SamsungBrowser Android", "CriOS iPad", "Android Chrome/1 CorrerIA/1.0", ""].map(aparelhoDe), ["Edge no Windows", "Firefox no Linux", "Opera no Mac", "Samsung Internet no Android", "Chrome no iPad", "Aplicativo no Android", "Navegador"]);
});

test("os avisos: cada um liga no aparelho em que entrou, e quem sai não recebe mais", async (t) => {
  const { s, api, cru, ana, criar } = await site(t);
  const push = await ligarPush(), dela = navegador(push.url, "ana"), outro = navegador(push.url, "beto");
  t.after(() => push.fechar());
  Object.assign(s.avisos, { isPushService: (host) => host === "127.0.0.1", http: true });
  const tocou = [];
  s.avisos.emitir = (...x) => tocou.push(x);
  const beto = await criar("u-beto");
  // quem não entrou, um pedido de outra página e o endereço que não é de um navegador
  assert.equal((await api("avisos")).status, 401);
  assert.equal((await api("avisos/ligar", { assinatura: dela.assinatura })).status, 401);
  assert.equal((await api("avisos/ligar", { assinatura: dela.assinatura }, { cookie: ana, origin: "https://outro.exemplo" })).status, 403);
  const ruim = await api("avisos/ligar", { assinatura: { ...dela.assinatura, endpoint: "http://192.168.0.1/x" } }, { cookie: ana });
  assert.deepEqual([ruim.status, ruim.json().erro], [400, "O site não manda avisos para este navegador. Use o Chrome, o Edge, o Firefox ou o Safari. Quem administra vê o endereço do serviço no registro do site."]);
  assert.match((await api("avisos/testar", {}, { cookie: ana })).json().erro, /^Ligue o Receber avisos/);
  assert.match((await api("avisos/tocou", { acao: "X" }, { cookie: ana })).json().erro, /não recebe os avisos/);

  assert.equal((await api("avisos", null, { cookie: ana })).json().chave, s.avisos.chave);
  assert.equal((await api("avisos/ligar", { assinatura: dela.assinatura, deNovo: true }, { cookie: ana })).json().ligado, false, "abrir o site não liga sozinho");
  assert.equal((await api("avisos/ligar", { assinatura: dela.assinatura }, { cookie: ana })).json().ligado, true);
  assert.equal((await api("avisos/ligar", { assinatura: outro.assinatura }, { cookie: beto })).json().ligado, true);
  assert.deepEqual((await api("conta", null, { cookie: ana })).json().aparelhos.map((a) => a.avisos), [true]);
  assert.equal((await api("avisos/testar", {}, { cookie: ana })).status, 200);
  assert.deepEqual(push.veio.splice(0).map((x) => dela.abrir(x.corpo).texto), ["Os avisos chegam neste aparelho."]);
  assert.equal((await api("avisos/tocou", { acao: "TOMEI", tag: "r1" }, { cookie: beto })).status, 200);
  assert.deepEqual([tocou[0][0], tocou[0][1].action, tocou[0][2]], ["mobile_app_notification_action", "TOMEI", "u-beto"], "a resposta é de quem tocou");

  // a página que confirma um botão é só de quem entrou
  assert.equal((await cru("/correria/-/responder")).status, 302);
  assert.equal((await cru("/correria/-/responder", { cab: { cookie: ana } })).status, 200);

  await api("avisos/desligar", {}, { cookie: beto });
  assert.equal((await api("avisos/testar", {}, { cookie: beto })).status, 400);
  await api("sair", {}, { cookie: ana });
  assert.deepEqual(s.avisos.vivos(), [], "saiu do site, o aparelho não recebe mais");
});

test("o aplicativo do Android: o que o celular conta é de quem entrou nele, e some quando a pessoa sai", async (t) => {
  const { s, api, ana, registro } = await site(t), foi = [];
  Object.assign(s.portao.acervo.lugar, { vale: () => true, posicao: (p) => foi.push(["veio", p.login]), esquecer: () => foi.push(["esquecer"]) });
  const d = { marca: "celular-da-ana-0001", conta: ["bateria", "posicao", "compras"], bateria: { nivel: 81, estado: "charging" }, posicao: { lat: -10.5, lon: -20.25, precisao: 9, em: Date.now() }, avisos: [{ pacote: "com.exemplo.banco", texto: "Compra na Padaria Exemplo", em: Date.now() }] };
  assert.equal((await api("aparelho", d)).status, 401);
  assert.equal((await api("aparelho", d, { cookie: ana, origin: "https://outro.exemplo" })).status, 403);
  assert.equal((await api("aparelho", { ...d, marca: "" }, { cookie: ana })).status, 400);
  const r = (await api("aparelho", d, { cookie: ana })).json();
  assert.equal(s.portao.acervo.estado(`sensor.site_${r.id}_battery_level`).state, "81");
  assert.equal(s.portao.acervo.aparelho.dispositivos()[0].name_by_user, "Celular de Ana");
  const chegou = [], emitir = s.portao.acervo.emitir.bind(s.portao.acervo);
  s.portao.acervo.emitir = (...x) => (chegou.push(x), emitir(...x));
  assert.deepEqual((await api("aparelho/mandar", { url: "https://exemplo.com/x" }, { cookie: ana })).json(), { avisos: false });
  assert.deepEqual(chegou, [["mobile_app.share", { url: "https://exemplo.com/x" }, "u-ana"]]);
  await api("sair", {}, { cookie: ana });
  assert.equal(s.portao.acervo.estado(`sensor.site_${r.id}_battery_level`), null);
  assert.deepEqual(foi, [["veio", "u-ana"], ["esquecer"]]);
  for (const x of ["Padaria", "10.5", "20.25", "exemplo.com/x"]) assert.ok(!registro.join("\n").includes(x), `o registro não diz: ${x}`);
});

test("os arquivos do site, e nada fora da pasta deles", async (t) => {
  const { cru } = await site(t);
  assert.match((await cru("/correria/-/site.css?v=1")).cab["cache-control"], /immutable/);
  assert.equal((await cru("/correria/-/shell.js")).cab["content-type"], "text/javascript; charset=utf-8");
  assert.match((await cru("/correria/-/addresses.js")).texto, /export/);
  for (const c of ["/correria/-/../../server.js", "/correria/-/..%2fserver.js", "/correria/-/nada.js", "/correria/-/", "/correria/-/pessoas.json"]) assert.equal((await cru(c)).status, 404, c);
  assert.equal((await cru("/correria/-/site.css", { metodo: "POST" })).status, 405);
});

/** A ligação de uma tela com o app dela. */
function ligar(porta, caminho, cab = {}) {
  return new Promise((ok) => {
    const r = http.request({ host: "127.0.0.1", port: porta, path: caminho, headers: { connection: "Upgrade", upgrade: "websocket", "sec-websocket-version": "13", "sec-websocket-key": "MDEyMzQ1Njc4OWFiY2RlZg==", ...cab } });
    r.on("response", (x) => (x.resume(), ok({ status: x.statusCode })));
    r.on("upgrade", (x, socket, head) => {
      let veio = Buffer.from(head).toString("latin1");
      socket.on("data", (p) => (veio += p.toString("latin1")));
      socket.on("error", () => {});
      const fim = new Promise((acabou) => socket.on("close", acabou));
      ok({ status: 101, socket, fim, ate: async (re) => {
        for (let i = 0; i < 80 && !re.test(veio); i++) await new Promise((f) => setTimeout(f, 25));
        return re.exec(veio);
      } });
    });
    r.on("error", () => ok({ status: 0 }));
    r.end();
  });
}

test("a casa demo: demo e 1234 abrem outros apps, e uma casa nunca chega na outra", async (t) => {
  const pasta = fs.mkdtempSync(path.join(os.tmpdir(), "demo-"));
  t.after(() => fs.rmSync(pasta, { recursive: true, force: true }));
  for (const [arq, txt] of [["segredo.json", "{}"], ["apps/correria/index.html", "<h1>CorrerIA</h1>"], ["apps/resolvia/index.html", "<h1>demo do ResolvIA</h1>"], ["apps/resolvia/fonts/a.woff2", "x"], ["apps/resolvia/a.exe", "x"]]) {
    fs.mkdirSync(path.dirname(path.join(pasta, arq)), { recursive: true });
    fs.writeFileSync(path.join(pasta, arq), txt);
  }
  const { s, cru, api, ana, tela, base, cookieDe } = await site(t, { SITE_PERFIL: "casa,demo", SITE_DEMO_PASTA: pasta });
  const dela = s.portao.demo.apps.find((a) => a.id === "resolvia").tela;
  assert.match((await cru("/correria/-/entrar")).texto, /"demo":true/);
  assert.equal((await api("entrar", { nome: "demo", senha: "12345" })).status, 401);
  let r = await api("entrar", { nome: " Demo", senha: "1234" });
  assert.equal(r.status, 200);
  assert.match(String(r.cab["set-cookie"]), /Max-Age=86400,correria-demo=1; /);
  assert.equal(r.cab["clear-site-data"], '"storage"', "o que os apps guardaram no navegador não passa de uma casa à outra");
  const demo = cookieDe(r);
  r = await cru("/correria/resolvia", { cab: { cookie: demo } });
  const d = JSON.parse(/id="dados">([^<]*)</.exec(r.texto)[1]);
  assert.equal(d.apps.length, 8);
  assert.equal(d.apps.find((a) => a.id === "resolvia").tela, `${dela}/`);
  assert.deepEqual([d.pessoa, d.ha], [{ id: "u-ana", nome: "Ana", admin: true }, ""], "nem o endereço do Home Assistant");
  r = await cru(`${dela}/`, { cab: { cookie: demo } });
  assert.deepEqual([r.status, r.texto, r.cab["content-type"], r.cab["x-frame-options"]], [200, "<h1>demo do ResolvIA</h1>", "text/html; charset=utf-8", "SAMEORIGIN"]);
  assert.match(r.cab["content-security-policy"], /connect-src 'self' data: blob:;.* frame-ancestors 'self'$/, "abre na página em volta, e nada sai dela");
  assert.equal((await cru(`${dela}/fonts/a.woff2`, { cab: { cookie: demo } })).cab["content-type"], "font/woff2");
  // só o que é do app: nem o que ele não tem, nem um arquivo de outro tipo, nem o que está fora da pasta dele
  for (const c of ["/api/x", "/a.exe", "/nada.js", "/..%2f..%2fsegredo.json", "/%2e%2e/correria/index.html"]) assert.equal((await cru(dela + c, { cab: { cookie: demo } })).status, 404, c);
  assert.equal(s.portao.demo.arquivo({ id: "resolvia" }, "/../../segredo.json"), null);
  // a de verdade não abre para o demo, nem o contrário: a tela, os pedidos e a ligação
  const abre = (url, cookie) => new Promise((ok) => {
    const q = http.request(base + url, { headers: { cookie, origin: base, connection: "Upgrade", upgrade: "websocket", "sec-websocket-key": "x".repeat(22) + "==", "sec-websocket-version": "13" } });
    q.on("upgrade", (x, so) => (so.destroy(), ok(101))).on("response", (x) => (x.resume(), ok(x.statusCode))).on("error", () => ok(0)).end();
  });
  assert.equal((await cru(`${tela("economia")}/api/x`, { cab: { cookie: demo } })).status, 404);
  assert.equal((await cru(`${dela}/api/x`, { cab: { cookie: ana } })).status, 404);
  assert.deepEqual([await abre(`${tela("economia")}/ws`, demo), await abre(`${dela}/ws`, ana), await abre(`${dela}/ws`, demo)], [403, 403, 403]);
  assert.equal((await cru("/config/zone", { cab: { cookie: demo } })).status, 404);
  // no demo não há conta: só sair
  assert.match((await cru("/correria/-/conta", { cab: { cookie: demo } })).texto, /"tela":"demo"/);
  assert.equal((await cru("/correria/admin", { cab: { cookie: demo } })).cab.location, "/correria/-/conta");
  for (const rota of ["conta", "pessoas", "casa"]) assert.equal((await api(rota, null, { cookie: demo })).status, 404);
  for (const rota of ["casa/ligar", "pessoas/cadastrar", "pessoas/apagar", "conta/senha", "conta/desconectar", "pessoas/convidar", "pessoas/tirar"]) assert.equal((await api(rota, { login: "u-beto", atual: "1234", nova: "uma senha comprida" }, { cookie: demo })).status, 403, rota);
  r = await api("sair", {}, { cookie: demo });
  assert.deepEqual([r.status, r.cab["clear-site-data"], r.cab["set-cookie"].filter((c) => /=; .*Max-Age=0/.test(c)).length], [200, '"storage"', 2]);
  assert.equal((await cru(`${dela}/api/x`, { cab: { cookie: demo } })).status, 401);
  r = await api("entrar", { nome: "Ana", senha: SENHA["u-ana"] }, { cookie: "correria-demo=1" });
  assert.deepEqual([r.status, r.cab["clear-site-data"]], [200, '"storage"'], "a sessão do demo acabou sozinha, e a pessoa da casa entrou");
  assert.equal((await api("entrar", { nome: "Ana", senha: SENHA["u-ana"] })).cab["clear-site-data"], undefined);
  assert.equal((await cru("/correria", { cab: { cookie: ana } })).status, 200, "quem é da casa continua");
});

test("um pedido escondido no corpo de outro não chega ao app com outra pessoa no nome", async (t) => {
  const { porta, ana, criar, tela, cru, apps } = await site(t), beto = await criar("u-beto");
  const escondido = "POST /api/acesso HTTP/1.1\r\nHost: x\r\nX-Remote-User-Id: u-ana\r\nContent-Length: 0\r\n\r\n", caminho = `${tela("economia")}/api/x`;
  /** Os bytes como foram escritos, e o que volta até a ligação fechar. */
  const bytes = (txt) => new Promise((ok) => {
    const c = net.connect(porta, "127.0.0.1", () => c.write(txt));
    let v = "";
    c.on("data", (d) => (v += d)).on("error", () => {}).on("close", () => ok(v));
    setTimeout(() => c.destroy(), 700);
  });
  for (const metodo of ["GET", "HEAD", "OPTIONS", "DELETE"]) for (const jeito of ["Transfer-Encoding: chunked", `Content-Length: ${escondido.length}`]) {
    if (metodo === "DELETE" && jeito.startsWith("C")) continue; // o DELETE pode levar um corpo com o tamanho dito
    const antes = apps.economia.veio.length;
    const corpo = jeito.startsWith("T") ? `${escondido.length.toString(16)}\r\n${escondido}\r\n0\r\n\r\n` : escondido;
    const v = await bytes(`${metodo} ${caminho} HTTP/1.1\r\nHost: 127.0.0.1:${porta}\r\nOrigin: http://127.0.0.1:${porta}\r\nCookie: ${beto}\r\n${jeito}\r\n\r\n${corpo}`);
    assert.match(v, /^HTTP\/1\.1 400 /, `${metodo} ${jeito}`);
    assert.equal(apps.economia.veio.length, antes, `${metodo} ${jeito}: nada chegou ao app`);
  }
  // o que passa vai cada um na sua ligação
  const n = apps.economia.veio.length;
  for (let i = 0; i < 3; i++) assert.equal((await cru(caminho, { cab: { cookie: ana } })).status, 200);
  const novos = apps.economia.veio.slice(n);
  assert.deepEqual([novos.length, new Set(novos.map((x) => x[0])).size], [3, 3]);
});

for (const [quando, env] of [["sem a casa demo", {}], ["com a casa demo pedida e as páginas dela faltando", { SITE_PERFIL: "demo", SITE_DEMO_PASTA: "/nao/existe" }]]) test(`${quando}, demo e 1234 não abrem nada`, async (t) => {
  const { cru, api } = await site(t, env);
  assert.equal((await api("entrar", { nome: "demo", senha: "1234" })).status, 401);
  assert.match((await cru("/correria/-/entrar")).texto, /"demo":false/);
  assert.equal((await cru("/correria", { cab: { cookie: "correria=demo.x" } })).status, 302);
});

test("a sessão do demo vale um dia, e as mais antigas saem quando há muitas", () => {
  let agora = 1000;
  const d = new Demo({ apps: [], agora: () => agora }), primeira = d.entrar("DEMO", "1234");
  assert.ok(d.sessao(primeira));
  for (let k = 0; k < DEMO_MAX; k++) d.entrar("demo", "1234");
  assert.equal(d.sessao(primeira), null);
  assert.equal(d.vivas().length, DEMO_MAX);
  const outra = d.entrar("demo", "1234");
  agora += 86400001;
  assert.equal(d.sessao(outra), null);
});

test("a tela ligada ao app: só de quem entrou, deste site, e cai quando a pessoa sai", async (t) => {
  const { s, api, ana, porta, tela, base } = await site(t);
  const c = `${tela("cronologia")}/ao/vivo?x=1`;
  assert.equal((await ligar(porta, c, { origin: base })).status, 401);
  assert.equal((await ligar(porta, c, { origin: "https://outro.exemplo", cookie: ana })).status, 403);
  assert.equal((await ligar(porta, `${tela("cronologia")}/api/integracao/x`, { origin: base, cookie: ana })).status, 403);
  assert.equal((await ligar(porta, "/outra", { origin: base, cookie: ana })).status, 404);
  assert.equal((await ligar(porta, `${tela("cronologia")}/nao`, { origin: base, cookie: ana })).status, 418);
  const a = await ligar(porta, c, { origin: base, cookie: ana });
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
  const { cru, api, ana, apps, tela, porta, base, registro, s } = await site(t);
  apps.economia.s.close();
  apps.economia.s.closeAllConnections();
  let r = await cru(`${tela("economia")}/`, { cab: { cookie: ana, accept: "text/html" } });
  assert.equal(r.status, 502);
  assert.match(r.texto, /O EconomIA não respondeu/);
  r = await cru(`${tela("economia")}/api/x`, { cab: { cookie: ana } });
  assert.match(r.json().erro, /EconomIA não respondeu/);
  assert.equal((await ligar(porta, `${tela("economia")}/x`, { origin: base, cookie: ana })).status, 502);
  assert.equal((await cru(`${tela("cronologia")}/`, { cab: { cookie: ana } })).status, 200);
  assert.ok(registro.some((l) => /EconomIA não respondeu/.test(l)));
  s.portao.podeAbrir = () => {
    throw new Error("quebrou");
  };
  r = await cru("/correria", { cab: { cookie: ana } });
  assert.deepEqual([r.status, r.json().erro], [500, "Algo deu errado aqui. Tente de novo."]);
  assert.equal((await api("conta", null, { cookie: ana })).status, 200);
});

test("com o Home Assistant fora do ar no primeiro acesso, a tela diz, e ninguém vira administrador", async (t) => {
  const { cru, api, s, registro } = await site(t, { HA_ENDERECO: "http://127.0.0.1:9" }, { semAna: true });
  const c = registro.map((l) => /\/convite\/(\S+)/.exec(l)).find(Boolean)[1];
  assert.match((await cru(`/correria/-/convite/${c}`)).texto, /"tela":"comecar".*"endereco":"http:\/\/127\.0\.0\.1:9"/, "o endereço do .env, para conferir");
  assert.match((await cru(`/correria/-/convite/${s.pessoas.convidar("u-beto", "Beto")}`)).texto, /sem-casa/, "quem foi convidado não liga nada");
  assert.equal((await api("convite", { chave: c, login: "u-ana", nome: "Ana", senha: SENHA["u-ana"] })).status, 503);
  assert.ok(s.pessoas.vazio());
  await s.pessoas.aceitar(s.pessoas.convidar("u-ana", "Ana"), { nome: "Ana", senha: SENHA["u-ana"] });
  const cookie = `correria=${s.pessoas.abrirSessao("u-ana")}`;
  assert.match((await cru("/correria", { cab: { cookie } })).texto, /"admin":false/);
});

test("o primeiro acesso liga o site ao Home Assistant na própria tela", async (t) => {
  const { cru, api, s, ha, pasta, registro, cookieDe } = await site(t, { HA_ENDERECO: "", HA_TOKEN: "", HA_NA_TELA: "" }, { semAna: true });
  const c = registro.map((l) => /\/convite\/(\S+)/.exec(l)).find(Boolean)[1], arq = path.join(pasta, "data", "ha.json");
  assert.match((await cru("/correria/-/entrar")).texto, /"comeco":true/);
  assert.match((await cru(`/correria/-/convite/${c}`)).texto, /"tela":"comecar"/);
  const da = async (d) => (await api("ligar", { chave: c, ...d }));
  const nao = async (d, frase, status = 400) => {
    const r = await da(d);
    assert.equal(r.status, status);
    assert.match(r.json().erro, frase);
    assert.ok(!fs.existsSync(arq), "o que não deu certo não fica guardado");
  };
  await nao({ endereco: "", token: TOKEN }, /Escreva o endereço/);
  await nao({ endereco: "ftp://x", token: TOKEN }, /Escreva o endereço/);
  await nao({ endereco: ha.url, token: " " }, /Cole o token/);
  await nao({ endereco: "http://127.0.0.1:9", token: TOKEN }, /não respondeu neste endereço/);
  await nao({ endereco: ha.url, token: "outro" }, /não aceitou o token/);
  await nao({ endereco: ha.url, token: SEM_PODER }, /não administra/);
  await nao({ chave: "x".repeat(43), endereco: ha.url, token: TOKEN }, /não vale mais/, 410);
  await nao({ chave: s.pessoas.convidar("u-beto", "Beto"), endereco: ha.url, token: TOKEN }, /não vale mais/, 410);
  // o endereço colado do navegador, sem o http:// e com o resto do caminho
  assert.equal((await da({ endereco: ` ${ha.url.slice(7)}/lovelace/0 `, token: ` ${TOKEN}\n` })).status, 200);
  assert.deepEqual(JSON.parse(fs.readFileSync(arq, "utf8")), { endereco: ha.url, token: TOKEN, base: "ha" });
  if (process.platform !== "win32") assert.equal(fs.statSync(arq).mode & 0o777, 0o600);
  const r = await cru(`/correria/-/convite/${c}`);
  assert.match(r.texto, /"tela":"convite".*"quem":\[\{"id":"u-ana","nome":"Ana"\}\]/);
  assert.ok(!r.texto.includes(TOKEN));
  const cookie = cookieDe(await api("convite", { chave: c, login: "u-ana", nome: "Ana", senha: SENHA["u-ana"] }));
  assert.equal((await cru("/config/zone", { cab: { cookie } })).cab.location, `${ha.url}/config/zone`);
  assert.equal((await da({ endereco: ha.url, token: TOKEN })).status, 410, "o primeiro acesso serve uma vez");
});

test("administrar o site: a ligação com o Home Assistant", async (t) => {
  const { cru, api, ha, ana, criar, s, pasta } = await site(t), beto = await criar("u-beto");
  assert.deepEqual((await api("casa", null, { cookie: ana })).json(), { endereco: ha.url, erro: "", base: "ha" }, "o token não volta");
  assert.match((await api("casa/desligar", {}, { cookie: ana })).json().erro, /ninguém entra/);
  assert.equal((await api("casa", null, { cookie: beto })).status, 404);
  assert.equal((await api("casa/ligar", { endereco: ha.url, token: TOKEN }, { cookie: beto })).status, 403);
  // outra casa, em que a Ana não administra: ninguém mais entraria
  const outra = await ligarHA();
  t.after(() => outra.fechar());
  outra.logins = LOGINS.map((u) => ({ ...u, id: `${u.id}-2` }));
  let r = await api("casa/ligar", { endereco: outra.url, token: TOKEN }, { cookie: ana });
  assert.deepEqual([r.status, /Você não administra/.test(r.json().erro), s.ponte.ha], [400, true, ha.url]);
  outra.logins = LOGINS.filter((u) => u.id !== "u-beto");
  assert.equal((await api("casa/ligar", { endereco: outra.url, token: TOKEN }, { cookie: ana })).status, 200);
  assert.equal(JSON.parse(fs.readFileSync(path.join(pasta, "data", "ha.json"), "utf8")).endereco, outra.url);
  await cru("/correria", { cab: { cookie: ana } }); // a lista nova chega
  for (let i = 0; i < 80 && (await api("conta", null, { cookie: beto })).status !== 401; i++) await new Promise((ok) => setTimeout(ok, 25));
  assert.equal((await api("conta", null, { cookie: beto })).status, 401, "vale a lista da casa nova");
  outra.fechar();
  assert.match((await api("casa", null, { cookie: ana })).json().erro, /não respondeu/);
  assert.equal((await cru("/correria/admin", { cab: { cookie: ana } })).status, 200, "sem ele, quem administra ainda conserta a ligação");
});

test("administrar o site: quem não está no Home Assistant se cadastra aqui", async (t) => {
  const { cru, api, ana, tela, cookieDe, s } = await site(t);
  const faz = async (rota, d) => (await api(`pessoas/${rota}`, d, { cookie: ana }));
  for (const nome of ["", " ", "x".repeat(61)]) assert.equal((await faz("cadastrar", { nome })).status, 400);
  assert.match((await faz("cadastrar", { nome: "béto" })).json().erro, /Já existe alguém/, "o Beto do Home Assistant");
  const { login } = (await faz("cadastrar", { nome: " Davi " })).json();
  assert.match(login, /^[0-9a-f]{32}$/);
  assert.match((await faz("cadastrar", { nome: "davi" })).json().erro, /Já existe alguém/);
  const linha = async () => (await api("pessoas", null, { cookie: ana })).json().pessoas.find((p) => p.login === login);
  assert.deepEqual(await linha(), { login, nome: "Davi", admin: false, daqui: true, eu: false, entra: false, convite: false, aparelhos: 0 });
  const chave = (await faz("convidar", { login })).json().convite.split("/").pop();
  const davi = cookieDe(await api("convite", { chave, nome: "Davi", senha: "uma frase do davi" }));
  assert.equal((await cru(`${tela("economia")}/api/x`, { cab: { cookie: davi } })).json().cab["x-remote-user-id"], login);
  assert.equal((await cru("/correria/admin", { cab: { cookie: davi } })).status, 302);
  // administra: entra em Administrar, e não tira de si mesmo
  assert.equal((await faz("cadastrar", { login, nome: "Davi", admin: true })).json().login, login);
  assert.equal((await cru("/correria/admin", { cab: { cookie: davi } })).status, 200);
  assert.equal((await api("pessoas/cadastrar", { login, nome: "Davi", admin: false }, { cookie: davi })).status, 400);
  assert.equal((await api("pessoas/apagar", { login }, { cookie: davi })).status, 400);
  assert.equal((await api("casa/ligar", { endereco: s.ponte.ha, token: TOKEN }, { cookie: davi })).status, 200);
  assert.equal((await faz("cadastrar", { login: "u-beto", nome: "Outro" })).status, 400, "quem é do Home Assistant se muda lá");
  assert.equal((await faz("apagar", { login: "u-beto" })).status, 400);
  assert.equal((await faz("apagar", { login })).status, 200);
  assert.equal((await api("conta", null, { cookie: davi })).status, 401);
  assert.equal(await linha(), undefined);
});

test("o primeiro acesso com a base no site: sem Home Assistant nenhum", async (t) => {
  const { cru, api, s, ha, pasta, registro, cookieDe, tela } = await site(t, { HA_ENDERECO: "", HA_TOKEN: "", HA_NA_TELA: "" }, { semAna: true });
  const c = registro.map((l) => /\/convite\/(\S+)/.exec(l)).find(Boolean)[1], arq = path.join(pasta, "data", "ha.json");
  assert.equal(s.ponte.modo(), "", "até escolher, os apps esperam");
  assert.equal((await api("comecar", { chave: c, nome: "Ana", senha: "curta" })).status, 400);
  assert.ok(!fs.existsSync(arq) && s.pessoas.vazio(), "uma senha recusada não escolhe nada");
  const r = await api("comecar", { chave: c, nome: " Ana ", senha: SENHA["u-ana"] }), ana = cookieDe(r);
  assert.deepEqual([r.status, s.ponte.modo(), JSON.parse(fs.readFileSync(arq, "utf8"))], [200, "site", { endereco: "", token: "", base: "site" }]);
  assert.equal((await api("comecar", { chave: c, nome: "Beto", senha: SENHA["u-beto"] })).status, 410);
  const chave = s.pessoas.convidar(); // um primeiro convite esquecido não abre a casa de novo
  assert.equal((await api("ligar", { chave, endereco: ha.url, token: TOKEN })).status, 410);
  assert.match((await cru("/correria/admin", { cab: { cookie: ana } })).texto, /"admin":true,"base":"site"/);
  assert.match((await cru("/correria", { cab: { cookie: ana } })).texto, /"ha":"","base":"site","aparelhos":false/, "os apps ficam sabendo");
  const [eu] = (await api("pessoas", null, { cookie: ana })).json().pessoas;
  assert.deepEqual([eu.nome, eu.admin, eu.eu, eu.entra], ["Ana", true, true, true]);
  assert.equal((await cru(`${tela("economia")}/api/x`, { cab: { cookie: ana } })).json().cab["x-remote-user-id"], eu.login);

  // mão única: quem se cadastra aqui aparece nos apps, e quem está só no CronologIA não entra no site nem aparece aqui
  fs.mkdirSync(path.join(pasta, "share", "cronologia"), { recursive: true });
  fs.writeFileSync(path.join(pasta, "share", "cronologia", "integracao.json"), JSON.stringify({ pessoas: [{ nome: "Davi", pet: false }] }));
  assert.equal((await api("pessoas/cadastrar", { nome: "Beto" }, { cookie: ana })).status, 200);
  const lista = async () => (await api("pessoas", null, { cookie: ana })).json().pessoas.map((p) => [p.nome, p.entra]);
  assert.deepEqual(await lista(), [["Ana", true], ["Beto", false]]);
  assert.deepEqual(s.ponte.casa.juntar({ type: "get_states" }, []).map((e) => e.attributes.friendly_name), ["Ana", "Beto"]);

  // os aparelhos: o Home Assistant ligado só para eles, e desligado
  const acervo = async () => (await api("acervo", null, { cookie: ana })).json();
  assert.equal((await acervo()).trazer, false);
  assert.equal((await api("acervo/trazer", null, { cookie: ana })).status, 400);
  assert.deepEqual((await api("casa", null, { cookie: ana })).json(), { endereco: "", erro: "", base: "site" });
  assert.equal((await api("casa/ligar", { endereco: ha.url, token: TOKEN }, { cookie: ana })).status, 200);
  assert.deepEqual([s.ponte.modo(), (await lista()).length], ["aparelhos", 2], "as pessoas continuam as do site");
  ha.estados.push({ entity_id: "todo.compras", state: "1", attributes: { friendly_name: "Compras" } });
  ha.itens["todo.compras"] = [{ uid: "a", summary: "Pão", status: "needs_action" }];
  assert.deepEqual([(await acervo()).trazer, (await api("acervo/trazer", null, { cookie: ana })).json().itens], [true, [{ id: "todo.compras", tipo: "lista", nome: "Compras", ja: false }]]);
  assert.deepEqual((await api("acervo/trazer", { ids: ["todo.compras"] }, { cookie: ana })).json(), { trazidas: ["Compras"], faltou: [] });
  assert.deepEqual((await acervo()).itens.map((x) => [x.id, x.quantos]), [["todo.compras", 1]]);
  assert.equal((await api("casa/desligar", {}, { cookie: ana })).status, 200);
  assert.deepEqual([s.ponte.modo(), JSON.parse(fs.readFileSync(arq, "utf8")).token], ["site", ""], "o token sai do arquivo");
});

test("administrar o site: as listas e as agendas", async (t) => {
  const { api, ana, criar, s } = await site(t), beto = await criar("u-beto");
  for (const r of [await api("lugares", null, { cookie: ana }), await api("lugares/salvar", { id: "zone.home", lat: 1, lon: 1 }, { cookie: ana })]) assert.equal(r.status, 404, "os lugares são do Home Assistant");
  const faz = (rota, d) => api(`acervo/${rota}`, d, { cookie: ana }), itens = async () => (await api("acervo", null, { cookie: ana })).json().itens;
  assert.equal((await api("acervo", null, { cookie: beto })).status, 404);
  assert.equal((await api("acervo/salvar", { tipo: "lista", nome: "X" }, { cookie: beto })).status, 403);
  assert.deepEqual([(await faz("salvar", { tipo: "lista", nome: "Compras" })).status, (await faz("salvar", { tipo: "agenda", nome: "Família" })).status], [200, 200]);
  s.ponte.casa.servico("add_item", "todo.site_compras", { item: "Pão" });
  assert.deepEqual(await itens(), [{ id: "todo.site_compras", tipo: "lista", nome: "Compras", quantos: 1 }, { id: "calendar.site_familia", tipo: "agenda", nome: "Família", quantos: 0 }]);
  for (const [d, frase] of [[{ tipo: "x", nome: "Y" }, /Escolha/], [{ tipo: "lista", nome: "" }, /Escreva o nome/], [{ id: "todo.outra", nome: "Y" }, /não existe mais/]]) {
    const r = await faz("salvar", d);
    assert.equal(r.status, 400);
    assert.match(r.json().erro, frase);
  }
  assert.equal((await faz("salvar", { id: "todo.site_compras", nome: "Mercado" })).status, 200);
  assert.equal((await faz("apagar", { id: "calendar.site_familia" })).status, 200);
  assert.deepEqual((await itens()).map((x) => x.nome), ["Mercado"]);
});

test("administrar o site: os lugares e o tempo só existem com a base no site", async (t) => {
  const { api, s, registro, cookieDe } = await site(t, { HA_ENDERECO: "", HA_TOKEN: "", HA_NA_TELA: "" }, { semAna: true }), tempo = await ligarTempo();
  t.after(() => tempo.fechar());
  const c = registro.map((l) => /\/convite\/(\S+)/.exec(l)).find(Boolean)[1], { lugar } = s.portao.acervo, ana = cookieDe(await api("comecar", { chave: c, nome: "Ana", senha: SENHA["u-ana"] }));
  Object.assign(lugar, { bases: tempo.bases, cidades: tempo.url });
  const faz = (rota, d, cookie = ana) => api(rota, d, { cookie }), ver = async () => (await api("lugares", null, { cookie: ana })).json();
  const davi = (await faz("pessoas/cadastrar", { nome: "Davi" })).json().login, doDavi = cookieDe(await api("convite", { chave: s.pessoas.convidar(davi, "Davi"), nome: "Davi", senha: "uma frase do davi" }));
  assert.deepEqual([(await api("lugares", null, { cookie: doDavi })).status, (await faz("lugares/salvar", { id: "zone.home", lat: 1, lon: 1 }, doDavi)).status], [404, 403]);
  const { achados } = (await faz("lugares/procurar", { texto: "Campinas, SP" })).json();
  assert.equal((await faz("lugares/salvar", { id: "zone.home", onde: achados[0].nome, ...achados[0] })).status, 200);
  await lugar.lendo;
  assert.deepEqual((await ver()).tempo.agora, { cond: "clear-night", temp: 23.4 });
  assert.equal((await faz("tempo/escolher", { fonte: "openweather", chave: "f".repeat(32) })).status, 502);
  assert.equal((await faz("tempo/escolher", { fonte: "open-meteo" })).status, 200);
  const { id } = (await faz("lugares/salvar", { nome: "Escola", lat: -22.91, lon: -47.07, raio: 200 })).json();
  assert.deepEqual((await ver()).lugares.map((x) => x.nome), ["Casa", "Escola"]);
  assert.equal((await faz("lugares/apagar", { id })).status, 200);
  assert.equal((await faz("lugares/apagar", { id })).status, 404);
  // quem sai do site leva a posição junto
  for (const rota of ["pessoas/tirar", "pessoas/apagar"]) {
    lugar.posicao({ id: "abcd1234", login: davi, lat: -22.9, lon: -47.06 });
    assert.equal((await ver()).celulares, true);
    assert.equal((await faz(rota, { login: davi })).status, 200);
    assert.equal((await ver()).celulares, false);
  }
  assert.ok(!registro.join().includes("-22.9"), "o lugar nunca vai para o registro");
});

test("um pedido pela metade é recusado com uma frase, e nada muda", async (t) => {
  const { s, api, cru, base, registro, cookieDe } = await site(t, { HA_ENDERECO: "", HA_TOKEN: "", HA_NA_TELA: "" }, { semAna: true });
  const c = registro.map((l) => /\/convite\/(\S+)/.exec(l)).find(Boolean)[1], { lugar } = s.portao.acervo;
  Object.assign(lugar, { bases: {}, cidades: "http://127.0.0.1:9" });
  const ana = cookieDe(await api("comecar", { chave: c, nome: "Ana", senha: SENHA["u-ana"] })), outro = cookieDe(await api("entrar", { nome: "Ana", senha: SENHA["u-ana"] }));
  await api("pessoas/cadastrar", { nome: "Carla" }, { cookie: ana });
  const retrato = () => JSON.stringify([s.pessoas.d.daqui, s.pessoas.d.pessoas.map((p) => p.login), s.pessoas.d.convites.length, s.portao.acervo.resumo(), lugar.publico()]), antes = retrato();
  const respostas = {};
  for (const rota of ["acervo/salvar", "acervo/apagar", "lugares/procurar", "lugares/salvar", "lugares/apagar", "tempo/escolher", "pessoas/cadastrar", "pessoas/apagar", "pessoas/convidar", "pessoas/tirar", "nada/disto",
    "entrar", "convite", "conta/senha", "avisos/ligar", "aparelho", "aparelho/mandar"]) for (const corpo of ["{}", "[]", "", "null", '"oi"', "{"]) {
    const r = await cru(`/correria/-/api/${rota}`, { metodo: "POST", cab: { origin: base, "content-type": "application/json", cookie: ana }, corpo });
    assert.ok(r.status < 500, `${rota} ${corpo}: ${r.status} ${r.texto}`);
    if (r.status >= 400) assert.match(r.json().erro, /^[A-ZÉ].*\.$/, `${rota}: diz o que faltou`);
    assert.notEqual(r.json().erro, "Entre de novo no site.", `${rota}: a sessão continua`);
    (respostas[r.status] ||= new Set()).add(rota);
  }
  assert.deepEqual([...respostas[200] || []], ["pessoas/tirar"], "tirar o acesso de ninguém não é erro");
  assert.equal(retrato(), antes);
  assert.ok(!registro.some((x) => /TypeError|undefined/.test(x)), registro.join("\n"));
  // sem dizer qual aparelho, saem todos os outros, e nunca o que pediu
  assert.equal((await api("conta/desconectar", {}, { cookie: ana })).status, 200);
  assert.deepEqual([(await api("conta", null, { cookie: ana })).status, (await api("conta", null, { cookie: outro })).status], [200, 401]);
});

test("o que falta no .env aparece em palavras", () => {
  assert.equal(falta({}).length, 2);
  const certo = { SITE_ENDERECO: "https://casa.exemplo", HA_ENDERECO: "http://192.168.1.10:8123", HA_TOKEN: "x", SITE_CHAVE: "x".repeat(24) };
  assert.deepEqual(falta(certo), []);
  assert.deepEqual(falta({ SITE_ENDERECO: certo.SITE_ENDERECO, SITE_CHAVE: certo.SITE_CHAVE }), [], "o Home Assistant se liga na tela");
  assert.match(falta({ ...certo, SITE_ENDERECO: "http://casa.exemplo" })[0], /SITE_ENDERECO/);
  assert.deepEqual(falta({ ...certo, SITE_ENDERECO: "http://192.168.1.5:8080", SITE_SEM_HTTPS: "1" }), []);
  assert.match(falta({ ...certo, HA_ENDERECO: "192.168.1.10" })[0], /HA_ENDERECO/);
});
