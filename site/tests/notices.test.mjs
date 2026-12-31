// Os avisos do site: o que vai cifrado ao navegador, os aparelhos de cada pessoa, o que os apps veem e a resposta dos botões.
import assert from "node:assert/strict";
import crypto from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { test } from "node:test";
import { build } from "../app/lib/apps.js";
import { Notices, EVENT, sign, encrypt, doApp, fromBell, newKeys } from "../app/lib/notices.js";
import { Home } from "../app/lib/house.js";
import { createTables } from "../app/lib/tables.js";
import { Bridge } from "../app/lib/bridge.js";
import { TOKEN, connectHA } from "./_ha.mjs";
import { enablePush, browser } from "./_push.mjs";

const KEY = "chave-de-teste-com-mais-de-24", ANA = { id: "s-ana", login: "u-ana" }, BETO = { id: "s-beto", login: "u-beto" };
const until = async (f, ms = 4000) => {
  for (const end = Date.now() + ms; !f(); await new Promise((ok) => setTimeout(ok, 5))) if (Date.now() > end) throw new Error(`não chegou: ${f}`);
};

/** A casa do site com a Ana e o Beto entrando por dois aparelhos, e a ponte na frente. */
async function open(t, base = "site") {
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), "avisos-")), push = await enablePush(), ha = base === "ha" ? await connectHA() : null, logger = [];
  const log = (...x) => logger.push(x.join(" ")), clock = { agora: Date.now() };
  const peopleList = { d: { sessoes: [{ id: "s-ana", login: "u-ana" }, { id: "s-beto", login: "u-beto" }] }, doLogin: (l) => ["u-ana", "u-beto"].includes(l) };
  const folks = base === "ha" ? [] : [{ id: "u-ana", nome: "Ana", admin: true }, { id: "u-beto", nome: "Beto", admin: false }];
  const home = new Home(folder, { modo: () => bridge.modo(), gente: () => folks });
  const newItem = () => new Notices(folder, { pessoas: peopleList, admins: async () => ["u-ana"], mudou: () => home.folksChanged(), emitir: (...x) => home.emitir(...x), isPushService: (host) => host === "127.0.0.1", http: true, agora: () => clock.agora, log });
  const notices = (home.avisos = newItem());
  const bridge = new Bridge({ ha: ha ? ha.url : "", token: TOKEN, base, chave: KEY, apps: build({ segredo: "s" }), casa: home, log });
  await new Promise((ok) => bridge.servidor.listen(0, "127.0.0.1", ok));
  const where = `127.0.0.1:${bridge.servidor.address().port}`;
  t.after(() => {
    home.fechar();
    bridge.ligar("", "");
    bridge.servidor.close();
    bridge.servidor.closeAllConnections();
    push.fechar();
    if (ha) ha.fechar();
    fs.rmSync(folder, { recursive: true, force: true });
  });
  const askFor = async (method, path, d) => {
    const r = await fetch(`http://${where}/core/api${path}`, { method: method, headers: { authorization: `Bearer ${KEY}` }, body: d && JSON.stringify(d) });
    return [r.status, await r.json()];
  };
  const w = new WebSocket(`ws://${where}/core/websocket`), came = [];
  let n = 0, ready = false;
  w.addEventListener("message", (ev) => {
    const d = JSON.parse(ev.data);
    if (d.type === "auth_required") w.send(JSON.stringify({ type: "auth", access_token: KEY }));
    else if (d.type === "auth_ok") ready = true;
    else came.push(...[].concat(d));
  });
  const asks = async (type, d = {}) => {
    const id = ++n;
    w.send(JSON.stringify({ id, type, ...d }));
    await until(() => came.some((x) => x.id === id && x.type !== "event"));
    return came.find((x) => x.id === id && x.type !== "event");
  };
  await until(() => ready);
  const service = (who) => `mobile_app_site_${notices.daSessao(who.id).id}`;
  return { avisos: notices, novo: newItem, pessoas: peopleList, casa: home, ponte: bridge, push, ha, pedir: askFor, pede: asks, veio: came, servico: service, registro: logger, relogio: clock, pasta: folder, eventos: () => came.filter((x) => x.type === "event").map((x) => x.event) };
}

test("o que vai ao navegador é cifrado só para ele, e o pedido sai assinado", () => {
  const n = browser("https://fcm.googleapis.com/fcm/send"), keys = newKeys(), now = Date.UTC(2026, 11, 27);
  assert.deepEqual(n.abrir(encrypt('{"titulo":"Olá, Ana"}', { p256dh: n.assinatura.keys.p256dh, auth: n.assinatura.keys.auth })), { titulo: "Olá, Ana" });
  const [, t, k] = /^vapid t=([^,]+), k=(.+)$/.exec(sign(keys, n.assinatura.endpoint, now));
  assert.equal(k, keys.publica);
  const [topEdge, body, correct] = t.split(".");
  assert.deepEqual(JSON.parse(Buffer.from(body, "base64url")), { aud: "https://fcm.googleapis.com", exp: now / 1000 + 43200, sub: "mailto:avisos@example.com" });
  const p = Buffer.from(k, "base64url"), key = crypto.createPublicKey({ format: "jwk", key: { kty: "EC", crv: "P-256", x: p.subarray(1, 33).toString("base64url"), y: p.subarray(33).toString("base64url") } });
  assert.ok(crypto.verify("sha256", Buffer.from(`${topEdge}.${body}`), { key, dsaEncoding: "ieee-p1363" }, Buffer.from(correct, "base64url")));
});

test("o aviso de um app vira o do navegador", () => {
  assert.deepEqual([{ importance: "high" }, { priority: "max" }, { importance: "low" }, {}].map((data) => doApp({ message: "x", data }).alto), [true, true, undefined, undefined]);
  const v = doApp({ title: "CronologIA · Remédio", message: "Vitamina às 08:00", data: { tag: "r1", url: "/app/a1b2c3d4_cronologia/evento/1", clickAction: "/app/a1b2c3d4_cronologia/evento/1", sticky: "true",
    actions: [{ action: "TOMEI", title: "Tomei" }, { action: "URI", title: "Abrir o mapa", uri: "https://www.google.com/maps/dir/?api=1" }, { action: "X", title: "O terceiro não cabe" }] } });
  assert.deepEqual(v, { titulo: "CronologIA · Remédio", texto: "Vitamina às 08:00", tag: "r1", abre: "/correria/cronologia/evento/1", fica: true, quieto: false, umaVez: false,
    acoes: [{ acao: "TOMEI", nome: "Tomei" }, { acao: "URI", nome: "Abrir o mapa", abre: "https://www.google.com/maps/dir/?api=1" }] });
  assert.equal(doApp({ message: "x", data: { url: "javascript:alert(1)" } }).abre, "");
  assert.equal(doApp({ message: "x", data: { actions: [{ action: "SIM", title: "Sim", authenticationRequired: true }] } }).acoes[0].confere, true);
  assert.deepEqual(doApp({ message: "clear_notification", data: { tag: "r1" } }), { tira: "r1" });
  assert.equal(doApp({ message: "clear_notification" }), null);
  assert.equal(doApp({ message: "command_dnd" }), null);
  const longText = doApp({ title: "t".repeat(900), message: "é".repeat(5000) });
  assert.ok(encrypt(JSON.stringify(longText), browser("https://x").assinatura.keys).length < 4096); // o que os serviços aceitam
  assert.deepEqual(fromBell({ notification_id: "n1", message: "**Olá**, [abra aqui](/app/a1b2c3d4_correria/mcp)" }), { title: "CorrerIA", message: "Olá, abra aqui", data: { tag: "sino-n1", url: "/app/a1b2c3d4_correria/mcp" } });
});

test("cada aparelho é de uma pessoa, e quem saiu do site não recebe mais", async (t) => {
  const c = await open(t), a = browser(c.push.url, "ana"), b = browser(c.push.url, "beto");
  assert.equal(c.avisos.ligar(ANA, a.assinatura, true), false); // nunca ligou aqui: abrir o site não liga sozinho
  assert.equal(c.avisos.ligar(ANA, a.assinatura), true);
  const id = c.avisos.daSessao("s-ana").id;
  assert.equal(c.avisos.ligar(ANA, a.assinatura), true);
  assert.deepEqual(c.avisos.d.aparelhos.length, 1);
  c.pessoas.d.sessoes[0].id = "s-ana-2"; // saiu e entrou de novo no mesmo navegador
  assert.equal(c.avisos.tem(`mobile_app_site_${id}`), false);
  assert.equal(c.avisos.ligar(BETO, a.assinatura, true), false); // o navegador era da Ana
  assert.equal(c.avisos.ligar({ id: "s-ana-2", login: "u-ana" }, a.assinatura, true), true);
  assert.equal(c.avisos.daSessao("s-ana-2").id, id); // o mesmo celular para os apps
  assert.equal(c.avisos.ligar({ id: "s-ana-2", login: "u-ana" }, browser(c.push.url, "ana-nova").assinatura), true); // o navegador trocou o endereço dele
  assert.equal(c.avisos.daSessao("s-ana-2").id, id);
  c.avisos.ligar(BETO, b.assinatura);
  assert.deepEqual(Object.keys(c.novo().servicos()).length, 2); // depois de reiniciar, continuam
  assert.equal(c.avisos.ligar(BETO, browser(c.push.url, "ana-nova").assinatura), true); // o Beto ligou no navegador que era da Ana
  assert.deepEqual([...c.avisos.trackers().keys()], ["u-beto"]);
  assert.notEqual(c.avisos.daSessao("s-beto").id, id);
  c.avisos.desligar("s-beto");
  c.avisos.desligar("s-beto");
  assert.deepEqual(c.avisos.servicos(), {});
  // quem não voltou ao site em 90 dias sai da lista
  c.avisos.ligar(BETO, b.assinatura);
  c.pessoas.d.sessoes = [{ id: "s-ana", login: "u-ana" }];
  c.relogio.agora += 91 * 86400000;
  c.avisos.ligar(ANA, a.assinatura);
  assert.deepEqual(c.avisos.d.aparelhos.map((x) => x.login), ["u-ana"]);
  if (process.platform !== "win32") assert.equal(fs.statSync(path.join(c.pasta, "avisos.json")).mode & 0o777, 0o600);
});

test("só entra o endereço de um serviço de avisos de navegador, com as chaves certas", async (t) => {
  const { pasta: folder, pessoas: peopleList } = await open(t), log = [], tables = createTables(folder, () => {}), notices = new Notices(folder, { pessoas: peopleList, isPushService: tables.isPushService, log: (...x) => log.push(x.join(" ")) }), right = browser("https://fcm.googleapis.com/fcm/send").assinatura;
  assert.equal(notices.ligar(ANA, right), true);
  for (const e of ["https://updates.push.services.mozilla.com/wpush/v2/x", "https://wns2-par02p.notify.windows.com/w/?token=x", "https://web.push.apple.com/x"]) assert.equal(notices.ligar(ANA, { ...right, endpoint: e }), true, e);
  for (const e of ["http://fcm.googleapis.com/x", "https://fcm.googleapis.com:8443/x", "https://ana@fcm.googleapis.com/x", "nada", `https://fcm.googleapis.com/${"x".repeat(2000)}`])
    assert.throws(() => notices.ligar(ANA, { ...right, endpoint: e }), /não recebe os avisos/, e);
  // o navegador que o site não conhece: a tela diz, e o registro leva só o nome do servidor, uma vez
  for (const e of ["https://fcm.googleapis.com.exemplo.net/segredo", "https://fcm.googleapis.com.exemplo.net/outro", "https://192.168.1.10/x", "https://x.fcm.googleapis.com/x", "https://storage.googleapis.com/x"])
    assert.throws(() => notices.ligar(ANA, { ...right, endpoint: e }), /não manda avisos para este navegador/, e);
  assert.deepEqual(log.map((x) => /por (\S+), que não está na tabela/.exec(x)[1]), ["fcm.googleapis.com.exemplo.net", "192.168.1.10", "x.fcm.googleapis.com", "storage.googleapis.com"]);
  assert.ok(!log.join().includes("segredo"));
  for (let n = 0; n < 40; n++) assert.throws(() => notices.ligar(ANA, { ...right, endpoint: `https://n${n}.exemplo.net/x` }), /não manda avisos para este navegador/);
  assert.equal(log.length, 20, "o registro não enche");
  for (const keys of [null, {}, { ...right.keys, auth: "curta" }, { ...right.keys, p256dh: Buffer.concat([Buffer.from([4]), crypto.randomBytes(64)]).toString("base64url") }]) assert.throws(() => notices.ligar(ANA, { ...right, keys }), /não recebe os avisos/);
  assert.throws(() => notices.ligar(ANA, null), /não recebe os avisos/);
});

test("sem o Home Assistant, os apps veem o aparelho como o celular da pessoa, mandam e recebem a resposta", async (t) => {
  const c = await open(t), a = browser(c.push.url, "ana");
  await c.pede("subscribe_events", { event_type: "state_changed" });
  await c.pede("subscribe_events", { event_type: EVENT });
  assert.deepEqual((await c.pede("get_services")).result.notify, {});
  c.avisos.ligar(ANA, a.assinatura);
  const s = c.servico(ANA), rail = `device_tracker.${s.slice(11)}`;
  await until(() => c.eventos().some((e) => e.data.entity_id === "person.site_u-ana" && e.data.new_state.attributes.device_trackers.includes(rail)));
  assert.deepEqual((await c.pede("get_services")).result.notify, { [s]: {} });
  const ana = (l) => l.find((e) => e.entity_id === "person.site_u-ana").attributes.device_trackers;
  assert.deepEqual(ana((await c.pede("get_states")).result), [rail]);
  assert.deepEqual(ana((await c.pedir("GET", "/states"))[1]), [rail]);
  assert.deepEqual((await c.pede("person/list")).result.storage.map((p) => p.device_trackers), [[rail], []]);
  assert.deepEqual((await c.pedir("GET", "/services"))[1].find((x) => x.domain === "notify").services, { [s]: {} });
  // pelos dois caminhos: o WebSocket e o http
  const data = { title: "ResolvIA · Lembrete", message: "Pagar a escola", data: { tag: "t1", priority: "high", url: "/app/a1b2c3d4_resolvia/tarefa/1", actions: [{ action: "RESOLVIA_LEMBRETE_FEITO_0123456789", title: "Concluir" }] } };
  assert.equal((await c.pede("call_service", { domain: "notify", service: s, service_data: data })).success, true);
  assert.equal(c.push.veio[0].url, "/ana");
  assert.deepEqual([c.push.veio[0].cab.urgency, c.push.veio[0].cab.ttl, c.push.veio[0].cab["content-encoding"]], ["high", "86400", "aes128gcm"]);
  const v = a.abrir(c.push.veio[0].corpo);
  assert.deepEqual([v.titulo, v.texto, v.abre, v.acoes], ["ResolvIA · Lembrete", "Pagar a escola", "/correria/resolvia/tarefa/1", [{ acao: "RESOLVIA_LEMBRETE_FEITO_0123456789", nome: "Concluir" }]]);
  assert.deepEqual(await c.pedir("POST", `/services/notify/${s}`, { title: "Oi", message: "Sem pressa", data: { tag: "t2", timeout: 300 } }), [200, []]);
  assert.deepEqual([c.push.veio[1].cab.urgency, c.push.veio[1].cab.ttl], ["normal", "300"]);
  // o botão tocado volta com o login de quem tocou
  c.avisos.didPlay(ANA, { acao: "RESOLVIA_LEMBRETE_FEITO_0123456789", tag: "t1" });
  await until(() => c.eventos().some((e) => e.event_type === EVENT));
  const e = c.eventos().find((x) => x.event_type === EVENT);
  assert.deepEqual([e.data.action, e.data.tag, e.context.user_id], ["RESOLVIA_LEMBRETE_FEITO_0123456789", "t1", "u-ana"]);
  assert.throws(() => c.avisos.didPlay(BETO, { acao: "X" }), /não recebe/);
  assert.throws(() => c.avisos.didPlay(ANA, { acao: "" }), /Não entendi/);
  // tirar da tela: só o que está nela, e no lugar do que ainda não chegou
  const strip = (tag) => c.pede("call_service", { domain: "notify", service: s, service_data: { message: "clear_notification", data: { tag } } });
  await strip("t1"); // já saiu com o toque
  await strip("nunca");
  assert.equal(c.push.veio.length, 2);
  await strip("t2");
  assert.deepEqual(a.abrir(c.push.veio[2].corpo), { tira: "t2" });
  assert.equal(c.push.veio[2].cab.topic, c.push.veio[1].cab.topic);
  assert.equal((await c.pede("call_service", { domain: "notify", service: s, service_data: { message: "command_dnd" } })).success, true); // só o aplicativo do Home Assistant faz
  assert.equal(c.push.veio.length, 3);
  assert.equal((await c.pede("call_service", { domain: "notify", service: "mobile_app_celular_da_ana", service_data: { message: "x" } })).error.code, "service_not_found");
  assert.equal((await c.pedir("POST", "/services/notify/mobile_app_site_00000000", { message: "x" }))[0], 400);
});

test("o aviso que não chega é dito ao app, e o navegador que não recebe mais sai da lista", async (t) => {
  const c = await open(t), send = (s) => c.pede("call_service", { domain: "notify", service: s, service_data: { message: "x", data: { tag: "t" } } });
  c.avisos.ligar(ANA, browser(c.push.url).assinatura);
  const s = c.servico(ANA);
  c.push.status = 500;
  assert.deepEqual((await send(s)).error, { code: "home_assistant_error", message: "O aparelho não recebeu o aviso." });
  assert.equal(c.avisos.tem(s), true);
  await assert.rejects(c.avisos.testar("s-ana"), /não saiu/);
  assert.equal((await c.pedir("POST", `/services/notify/${s}`, { message: "x" }))[0], 503);
  c.push.status = 410;
  c.avisos.deNovo = 1;
  assert.equal((await send(s)).success, false);
  assert.equal(c.avisos.tem(s), false);
  await assert.rejects(c.avisos.testar("s-ana"), /Ligue o Receber avisos/);
  c.push.status = 201;
  c.avisos.ligar(ANA, browser(c.push.url).assinatura);
  await c.avisos.testar("s-ana");
  c.push.fechar();
  await new Promise((ok) => setTimeout(ok, 20));
  assert.equal((await send(c.servico(ANA))).error.message, "O aparelho não recebeu o aviso.");
  assert.match(c.registro.join("\n"), /recusou: 500[\s\S]*não respondeu/);
});

test("um registro que acabou de nascer pode demorar a valer no serviço do navegador", async (t) => {
  const c = await open(t), send = async (s) => (await c.pede("call_service", { domain: "notify", service: s, service_data: { message: "x" } })).success;
  c.avisos.deNovo = 300;
  c.avisos.ligar(ANA, browser(c.push.url).assinatura);
  const s = c.servico(ANA);
  c.push.status = 404;
  const wasDone = send(s);
  while (!c.push.veio.length) await new Promise((ok) => setTimeout(ok, 5));
  setTimeout(() => (c.push.status = 201), 50); // a resposta da primeira já saiu
  assert.equal(await wasDone, true, "a segunda chega");
  assert.equal(c.push.veio.length, 2);
  c.push.status = 404;
  c.relogio.agora += 61000;
  assert.equal(await send(s), false);
  assert.equal(c.push.veio.length, 3, "um registro de antes não espera");
  assert.equal(c.avisos.tem(s), false);
});

test("o sino do Home Assistant vira um aviso para quem administra", async (t) => {
  const c = await open(t), a = browser(c.push.url, "ana"), bell = (service, d) => c.pedir("POST", `/services/persistent_notification/${service}`, d);
  c.avisos.ligar(ANA, a.assinatura);
  c.avisos.ligar(BETO, browser(c.push.url, "beto").assinatura);
  const d = { notification_id: "correria_ronda", title: "CorrerIA · Rondas", message: "Ronda da cozinha: sem fazer há mais de 7 dias." };
  assert.deepEqual(await bell("create", d), [200, []]);
  assert.deepEqual(c.push.veio.map((x) => x.url), ["/ana"]);
  assert.deepEqual([a.abrir(c.push.veio[0].corpo).titulo, a.abrir(c.push.veio[0].corpo).abre], ["CorrerIA · Rondas", "/correria"]);
  await bell("create", d); // o mesmo texto não toca de novo
  assert.equal(c.push.veio.length, 1);
  await bell("create", { ...d, message: "Ronda da sala: sem fazer há mais de 7 dias." });
  await bell("dismiss", { notification_id: "correria_ronda" });
  await bell("dismiss", { notification_id: "correria_ronda" });
  assert.deepEqual(c.push.veio.slice(1).map((x) => a.abrir(x.corpo).tira || a.abrir(x.corpo).texto), ["Ronda da sala: sem fazer há mais de 7 dias.", "sino-correria_ronda"]);
  c.push.status = 500;
  assert.deepEqual(await bell("create", d), [200, []]); // um aparelho sem resposta não segura o app
  assert.equal((await bell("create", { message: "x" }))[0], 400);
  assert.equal((await bell("outro", d))[0], 400);
});

test("depois de o site reiniciar, o aviso já feito sai do celular, e o do sino não toca de novo", async (t) => {
  const c = await open(t), a = browser(c.push.url, "ana"), bell = { notification_id: "correria_ronda", message: "Ronda da cozinha: sem fazer há mais de 7 dias." };
  c.avisos.ligar(ANA, a.assinatura);
  await c.avisos.doSend(c.servico(ANA), { title: "Remédio", message: "Vitamina D da Ana", data: { tag: "dose-1" } });
  await c.avisos.sino("create", bell);
  assert.equal(c.push.veio.length, 2);
  assert.doesNotMatch(fs.readFileSync(path.join(c.pasta, "avisos.json"), "utf8"), /Vitamina|cozinha/, "o texto dos avisos não fica no arquivo");
  const again = c.novo();
  await again.sino("create", bell);
  assert.equal(c.push.veio.length, 2, "o mesmo texto não toca de novo");
  await again.doSend(c.servico(ANA), { message: "clear_notification", data: { tag: "dose-1" } });
  assert.deepEqual(a.abrir(c.push.veio[2].corpo), { tira: "dose-1" });
  await c.novo().doSend(c.servico(ANA), { message: "clear_notification", data: { tag: "dose-1" } });
  assert.equal(c.push.veio.length, 3, "já saiu: não há o que tirar");
  // o que já não está na tela, ou é de um aparelho que saiu, não fica guardado
  again.didPlay(ANA, { acao: "feito", tag: "sino-correria_ronda" });
  assert.deepEqual(again.d.noAr, {});
});

test("com a base no Home Assistant, os aparelhos do site entram junto com os celulares de lá", async (t) => {
  const c = await open(t, "ha"), a = browser(c.push.url, "ana");
  c.ha.estados[0].attributes.device_trackers = ["device_tracker.celular_da_ana"];
  await c.pede("subscribe_events", { event_type: EVENT });
  c.avisos.ligar(ANA, a.assinatura);
  const s = c.servico(ANA), rails = ["device_tracker.celular_da_ana", `device_tracker.${s.slice(11)}`];
  assert.deepEqual((await c.pede("get_states")).result[0].attributes.device_trackers, rails);
  assert.deepEqual((await c.pedir("GET", "/states"))[1][0].attributes.device_trackers, rails);
  assert.ok((await c.pede("get_services")).result.notify[s]);
  // o Home Assistant diz que a Ana mudou de lugar: o aparelho do site continua com ela
  await c.pede("subscribe_events", { event_type: "state_changed" });
  for (const w of c.ha.ligadas) w.enviar(JSON.stringify({ id: 9, type: "event", event: { event_type: "state_changed", data: { entity_id: "person.ana", new_state: { ...c.ha.estados[0], state: "not_home" } } } }));
  await until(() => c.eventos().some((e) => e.event_type === "state_changed"));
  assert.deepEqual(c.eventos().find((e) => e.event_type === "state_changed").data.new_state.attributes.device_trackers, rails);
  // o do site vai pelo site; o do aplicativo do Home Assistant, por ele, e o sino também
  assert.equal((await c.pede("call_service", { domain: "notify", service: s, service_data: { message: "x" } })).success, true);
  await c.pedir("POST", "/services/notify/mobile_app_celular_da_ana", { message: "y" });
  await c.pedir("POST", "/services/persistent_notification/create", { notification_id: "n", message: "z" });
  assert.deepEqual([c.push.veio.length, c.ha.servicos.map((x) => `${x.dominio}.${x.servico}`)], [1, ["notify.mobile_app_celular_da_ana", "persistent_notification.create"]]);
  c.avisos.didPlay(ANA, { acao: "X" });
  await until(() => c.eventos().some((e) => e.event_type === EVENT));
});
