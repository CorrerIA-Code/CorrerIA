// Os avisos do site: o que vai cifrado ao navegador, os aparelhos de cada pessoa, o que os apps veem e a resposta dos botões.
import assert from "node:assert/strict";
import crypto from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { test } from "node:test";
import { montar } from "../app/lib/apps.js";
import { Avisos, EVENTO, assinar, cifrar, doApp, doSino, novasChaves } from "../app/lib/notices.js";
import { Casa } from "../app/lib/house.js";
import { createTables } from "../app/lib/tables.js";
import { Ponte } from "../app/lib/bridge.js";
import { TOKEN, ligarHA } from "./_ha.mjs";
import { ligarPush, navegador } from "./_push.mjs";

const CHAVE = "chave-de-teste-com-mais-de-24", ANA = { id: "s-ana", login: "u-ana" }, BETO = { id: "s-beto", login: "u-beto" };
const ate = async (f, ms = 4000) => {
  for (const fim = Date.now() + ms; !f(); await new Promise((ok) => setTimeout(ok, 5))) if (Date.now() > fim) throw new Error(`não chegou: ${f}`);
};

/** A casa do site com a Ana e o Beto entrando por dois aparelhos, e a ponte na frente. */
async function abrir(t, base = "site") {
  const pasta = fs.mkdtempSync(path.join(os.tmpdir(), "avisos-")), push = await ligarPush(), ha = base === "ha" ? await ligarHA() : null, registro = [];
  const log = (...x) => registro.push(x.join(" ")), relogio = { agora: Date.now() };
  const pessoas = { d: { sessoes: [{ id: "s-ana", login: "u-ana" }, { id: "s-beto", login: "u-beto" }] }, doLogin: (l) => ["u-ana", "u-beto"].includes(l) };
  const gente = base === "ha" ? [] : [{ id: "u-ana", nome: "Ana", admin: true }, { id: "u-beto", nome: "Beto", admin: false }];
  const casa = new Casa(pasta, { modo: () => ponte.modo(), gente: () => gente });
  const novo = () => new Avisos(pasta, { pessoas, admins: async () => ["u-ana"], mudou: () => casa.mudouGente(), emitir: (...x) => casa.emitir(...x), isPushService: (host) => host === "127.0.0.1", http: true, agora: () => relogio.agora, log });
  const avisos = (casa.avisos = novo());
  const ponte = new Ponte({ ha: ha ? ha.url : "", token: TOKEN, base, chave: CHAVE, apps: montar({ segredo: "s" }), casa, log });
  await new Promise((ok) => ponte.servidor.listen(0, "127.0.0.1", ok));
  const onde = `127.0.0.1:${ponte.servidor.address().port}`;
  t.after(() => {
    casa.fechar();
    ponte.ligar("", "");
    ponte.servidor.close();
    ponte.servidor.closeAllConnections();
    push.fechar();
    if (ha) ha.fechar();
    fs.rmSync(pasta, { recursive: true, force: true });
  });
  const pedir = async (metodo, caminho, d) => {
    const r = await fetch(`http://${onde}/core/api${caminho}`, { method: metodo, headers: { authorization: `Bearer ${CHAVE}` }, body: d && JSON.stringify(d) });
    return [r.status, await r.json()];
  };
  const w = new WebSocket(`ws://${onde}/core/websocket`), veio = [];
  let n = 0, pronta = false;
  w.addEventListener("message", (ev) => {
    const d = JSON.parse(ev.data);
    if (d.type === "auth_required") w.send(JSON.stringify({ type: "auth", access_token: CHAVE }));
    else if (d.type === "auth_ok") pronta = true;
    else veio.push(...[].concat(d));
  });
  const pede = async (type, d = {}) => {
    const id = ++n;
    w.send(JSON.stringify({ id, type, ...d }));
    await ate(() => veio.some((x) => x.id === id && x.type !== "event"));
    return veio.find((x) => x.id === id && x.type !== "event");
  };
  await ate(() => pronta);
  const servico = (quem) => `mobile_app_site_${avisos.daSessao(quem.id).id}`;
  return { avisos, novo, pessoas, casa, ponte, push, ha, pedir, pede, veio, servico, registro, relogio, pasta, eventos: () => veio.filter((x) => x.type === "event").map((x) => x.event) };
}

test("o que vai ao navegador é cifrado só para ele, e o pedido sai assinado", () => {
  const n = navegador("https://fcm.googleapis.com/fcm/send"), chaves = novasChaves(), agora = Date.UTC(2026, 11, 27);
  assert.deepEqual(n.abrir(cifrar('{"titulo":"Olá, Ana"}', { p256dh: n.assinatura.keys.p256dh, auth: n.assinatura.keys.auth })), { titulo: "Olá, Ana" });
  const [, t, k] = /^vapid t=([^,]+), k=(.+)$/.exec(assinar(chaves, n.assinatura.endpoint, agora));
  assert.equal(k, chaves.publica);
  const [alto, corpo, certo] = t.split(".");
  assert.deepEqual(JSON.parse(Buffer.from(corpo, "base64url")), { aud: "https://fcm.googleapis.com", exp: agora / 1000 + 43200, sub: "mailto:avisos@example.com" });
  const p = Buffer.from(k, "base64url"), key = crypto.createPublicKey({ format: "jwk", key: { kty: "EC", crv: "P-256", x: p.subarray(1, 33).toString("base64url"), y: p.subarray(33).toString("base64url") } });
  assert.ok(crypto.verify("sha256", Buffer.from(`${alto}.${corpo}`), { key, dsaEncoding: "ieee-p1363" }, Buffer.from(certo, "base64url")));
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
  const longo = doApp({ title: "t".repeat(900), message: "é".repeat(5000) });
  assert.ok(cifrar(JSON.stringify(longo), navegador("https://x").assinatura.keys).length < 4096); // o que os serviços aceitam
  assert.deepEqual(doSino({ notification_id: "n1", message: "**Olá**, [abra aqui](/app/a1b2c3d4_correria/mcp)" }), { title: "CorrerIA", message: "Olá, abra aqui", data: { tag: "sino-n1", url: "/app/a1b2c3d4_correria/mcp" } });
});

test("cada aparelho é de uma pessoa, e quem saiu do site não recebe mais", async (t) => {
  const c = await abrir(t), a = navegador(c.push.url, "ana"), b = navegador(c.push.url, "beto");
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
  assert.equal(c.avisos.ligar({ id: "s-ana-2", login: "u-ana" }, navegador(c.push.url, "ana-nova").assinatura), true); // o navegador trocou o endereço dele
  assert.equal(c.avisos.daSessao("s-ana-2").id, id);
  c.avisos.ligar(BETO, b.assinatura);
  assert.deepEqual(Object.keys(c.novo().servicos()).length, 2); // depois de reiniciar, continuam
  assert.equal(c.avisos.ligar(BETO, navegador(c.push.url, "ana-nova").assinatura), true); // o Beto ligou no navegador que era da Ana
  assert.deepEqual([...c.avisos.rastreadores().keys()], ["u-beto"]);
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
  const { pasta, pessoas } = await abrir(t), registro = [], tabelas = createTables(pasta, () => {}), avisos = new Avisos(pasta, { pessoas, isPushService: tabelas.isPushService, log: (...x) => registro.push(x.join(" ")) }), certa = navegador("https://fcm.googleapis.com/fcm/send").assinatura;
  assert.equal(avisos.ligar(ANA, certa), true);
  for (const e of ["https://updates.push.services.mozilla.com/wpush/v2/x", "https://wns2-par02p.notify.windows.com/w/?token=x", "https://web.push.apple.com/x"]) assert.equal(avisos.ligar(ANA, { ...certa, endpoint: e }), true, e);
  for (const e of ["http://fcm.googleapis.com/x", "https://fcm.googleapis.com:8443/x", "https://ana@fcm.googleapis.com/x", "nada", `https://fcm.googleapis.com/${"x".repeat(2000)}`])
    assert.throws(() => avisos.ligar(ANA, { ...certa, endpoint: e }), /não recebe os avisos/, e);
  // o navegador que o site não conhece: a tela diz, e o registro leva só o nome do servidor, uma vez
  for (const e of ["https://fcm.googleapis.com.exemplo.net/segredo", "https://fcm.googleapis.com.exemplo.net/outro", "https://192.168.1.10/x", "https://x.fcm.googleapis.com/x", "https://storage.googleapis.com/x"])
    assert.throws(() => avisos.ligar(ANA, { ...certa, endpoint: e }), /não manda avisos para este navegador/, e);
  assert.deepEqual(registro.map((x) => /por (\S+), que não está na tabela/.exec(x)[1]), ["fcm.googleapis.com.exemplo.net", "192.168.1.10", "x.fcm.googleapis.com", "storage.googleapis.com"]);
  assert.ok(!registro.join().includes("segredo"));
  for (let n = 0; n < 40; n++) assert.throws(() => avisos.ligar(ANA, { ...certa, endpoint: `https://n${n}.exemplo.net/x` }), /não conhece/);
  assert.equal(registro.length, 20, "o registro não enche");
  for (const keys of [null, {}, { ...certa.keys, auth: "curta" }, { ...certa.keys, p256dh: Buffer.concat([Buffer.from([4]), crypto.randomBytes(64)]).toString("base64url") }]) assert.throws(() => avisos.ligar(ANA, { ...certa, keys }), /não recebe os avisos/);
  assert.throws(() => avisos.ligar(ANA, null), /não recebe os avisos/);
});

test("sem o Home Assistant, os apps veem o aparelho como o celular da pessoa, mandam e recebem a resposta", async (t) => {
  const c = await abrir(t), a = navegador(c.push.url, "ana");
  await c.pede("subscribe_events", { event_type: "state_changed" });
  await c.pede("subscribe_events", { event_type: EVENTO });
  assert.deepEqual((await c.pede("get_services")).result.notify, {});
  c.avisos.ligar(ANA, a.assinatura);
  const s = c.servico(ANA), trilho = `device_tracker.${s.slice(11)}`;
  await ate(() => c.eventos().some((e) => e.data.entity_id === "person.site_u-ana" && e.data.new_state.attributes.device_trackers.includes(trilho)));
  assert.deepEqual((await c.pede("get_services")).result.notify, { [s]: {} });
  const ana = (l) => l.find((e) => e.entity_id === "person.site_u-ana").attributes.device_trackers;
  assert.deepEqual(ana((await c.pede("get_states")).result), [trilho]);
  assert.deepEqual(ana((await c.pedir("GET", "/states"))[1]), [trilho]);
  assert.deepEqual((await c.pede("person/list")).result.storage.map((p) => p.device_trackers), [[trilho], []]);
  assert.deepEqual((await c.pedir("GET", "/services"))[1].find((x) => x.domain === "notify").services, { [s]: {} });
  // pelos dois caminhos: o WebSocket e o http
  const dados = { title: "ResolvIA · Lembrete", message: "Pagar a escola", data: { tag: "t1", priority: "high", url: "/app/a1b2c3d4_resolvia/tarefa/1", actions: [{ action: "RESOLVIA_LEMBRETE_FEITO_0123456789", title: "Concluir" }] } };
  assert.equal((await c.pede("call_service", { domain: "notify", service: s, service_data: dados })).success, true);
  assert.equal(c.push.veio[0].url, "/ana");
  assert.deepEqual([c.push.veio[0].cab.urgency, c.push.veio[0].cab.ttl, c.push.veio[0].cab["content-encoding"]], ["high", "86400", "aes128gcm"]);
  const v = a.abrir(c.push.veio[0].corpo);
  assert.deepEqual([v.titulo, v.texto, v.abre, v.acoes], ["ResolvIA · Lembrete", "Pagar a escola", "/correria/resolvia/tarefa/1", [{ acao: "RESOLVIA_LEMBRETE_FEITO_0123456789", nome: "Concluir" }]]);
  assert.deepEqual(await c.pedir("POST", `/services/notify/${s}`, { title: "Oi", message: "Sem pressa", data: { tag: "t2", timeout: 300 } }), [200, []]);
  assert.deepEqual([c.push.veio[1].cab.urgency, c.push.veio[1].cab.ttl], ["normal", "300"]);
  // o botão tocado volta com o login de quem tocou
  c.avisos.tocou(ANA, { acao: "RESOLVIA_LEMBRETE_FEITO_0123456789", tag: "t1" });
  await ate(() => c.eventos().some((e) => e.event_type === EVENTO));
  const e = c.eventos().find((x) => x.event_type === EVENTO);
  assert.deepEqual([e.data.action, e.data.tag, e.context.user_id], ["RESOLVIA_LEMBRETE_FEITO_0123456789", "t1", "u-ana"]);
  assert.throws(() => c.avisos.tocou(BETO, { acao: "X" }), /não recebe/);
  assert.throws(() => c.avisos.tocou(ANA, { acao: "" }), /Não entendi/);
  // tirar da tela: só o que está nela, e no lugar do que ainda não chegou
  const tira = (tag) => c.pede("call_service", { domain: "notify", service: s, service_data: { message: "clear_notification", data: { tag } } });
  await tira("t1"); // já saiu com o toque
  await tira("nunca");
  assert.equal(c.push.veio.length, 2);
  await tira("t2");
  assert.deepEqual(a.abrir(c.push.veio[2].corpo), { tira: "t2" });
  assert.equal(c.push.veio[2].cab.topic, c.push.veio[1].cab.topic);
  assert.equal((await c.pede("call_service", { domain: "notify", service: s, service_data: { message: "command_dnd" } })).success, true); // só o aplicativo do Home Assistant faz
  assert.equal(c.push.veio.length, 3);
  assert.equal((await c.pede("call_service", { domain: "notify", service: "mobile_app_celular_da_ana", service_data: { message: "x" } })).error.code, "service_not_found");
  assert.equal((await c.pedir("POST", "/services/notify/mobile_app_site_00000000", { message: "x" }))[0], 400);
});

test("o aviso que não chega é dito ao app, e o navegador que não recebe mais sai da lista", async (t) => {
  const c = await abrir(t), manda = (s) => c.pede("call_service", { domain: "notify", service: s, service_data: { message: "x", data: { tag: "t" } } });
  c.avisos.ligar(ANA, navegador(c.push.url).assinatura);
  const s = c.servico(ANA);
  c.push.status = 500;
  assert.deepEqual((await manda(s)).error, { code: "home_assistant_error", message: "O aparelho não recebeu o aviso." });
  assert.equal(c.avisos.tem(s), true);
  await assert.rejects(c.avisos.testar("s-ana"), /não saiu/);
  assert.equal((await c.pedir("POST", `/services/notify/${s}`, { message: "x" }))[0], 503);
  c.push.status = 410;
  c.avisos.deNovo = 1;
  assert.equal((await manda(s)).success, false);
  assert.equal(c.avisos.tem(s), false);
  await assert.rejects(c.avisos.testar("s-ana"), /Ligue o Receber avisos/);
  c.push.status = 201;
  c.avisos.ligar(ANA, navegador(c.push.url).assinatura);
  await c.avisos.testar("s-ana");
  c.push.fechar();
  await new Promise((ok) => setTimeout(ok, 20));
  assert.equal((await manda(c.servico(ANA))).error.message, "O aparelho não recebeu o aviso.");
  assert.match(c.registro.join("\n"), /recusou: 500[\s\S]*não respondeu/);
});

test("um registro que acabou de nascer pode demorar a valer no serviço do navegador", async (t) => {
  const c = await abrir(t), manda = async (s) => (await c.pede("call_service", { domain: "notify", service: s, service_data: { message: "x" } })).success;
  c.avisos.deNovo = 300;
  c.avisos.ligar(ANA, navegador(c.push.url).assinatura);
  const s = c.servico(ANA);
  c.push.status = 404;
  const foi = manda(s);
  while (!c.push.veio.length) await new Promise((ok) => setTimeout(ok, 5));
  setTimeout(() => (c.push.status = 201), 50); // a resposta da primeira já saiu
  assert.equal(await foi, true, "a segunda chega");
  assert.equal(c.push.veio.length, 2);
  c.push.status = 404;
  c.relogio.agora += 61000;
  assert.equal(await manda(s), false);
  assert.equal(c.push.veio.length, 3, "um registro de antes não espera");
  assert.equal(c.avisos.tem(s), false);
});

test("o sino do Home Assistant vira um aviso para quem administra", async (t) => {
  const c = await abrir(t), a = navegador(c.push.url, "ana"), sino = (servico, d) => c.pedir("POST", `/services/persistent_notification/${servico}`, d);
  c.avisos.ligar(ANA, a.assinatura);
  c.avisos.ligar(BETO, navegador(c.push.url, "beto").assinatura);
  const d = { notification_id: "correria_ronda", title: "CorrerIA · Rondas", message: "Ronda da cozinha: sem fazer há mais de 7 dias." };
  assert.deepEqual(await sino("create", d), [200, []]);
  assert.deepEqual(c.push.veio.map((x) => x.url), ["/ana"]);
  assert.deepEqual([a.abrir(c.push.veio[0].corpo).titulo, a.abrir(c.push.veio[0].corpo).abre], ["CorrerIA · Rondas", "/correria"]);
  await sino("create", d); // o mesmo texto não toca de novo
  assert.equal(c.push.veio.length, 1);
  await sino("create", { ...d, message: "Ronda da sala: sem fazer há mais de 7 dias." });
  await sino("dismiss", { notification_id: "correria_ronda" });
  await sino("dismiss", { notification_id: "correria_ronda" });
  assert.deepEqual(c.push.veio.slice(1).map((x) => a.abrir(x.corpo).tira || a.abrir(x.corpo).texto), ["Ronda da sala: sem fazer há mais de 7 dias.", "sino-correria_ronda"]);
  c.push.status = 500;
  assert.deepEqual(await sino("create", d), [200, []]); // um aparelho sem resposta não segura o app
  assert.equal((await sino("create", { message: "x" }))[0], 400);
  assert.equal((await sino("outro", d))[0], 400);
});

test("com a base no Home Assistant, os aparelhos do site entram junto com os celulares de lá", async (t) => {
  const c = await abrir(t, "ha"), a = navegador(c.push.url, "ana");
  c.ha.estados[0].attributes.device_trackers = ["device_tracker.celular_da_ana"];
  await c.pede("subscribe_events", { event_type: EVENTO });
  c.avisos.ligar(ANA, a.assinatura);
  const s = c.servico(ANA), trilhos = ["device_tracker.celular_da_ana", `device_tracker.${s.slice(11)}`];
  assert.deepEqual((await c.pede("get_states")).result[0].attributes.device_trackers, trilhos);
  assert.deepEqual((await c.pedir("GET", "/states"))[1][0].attributes.device_trackers, trilhos);
  assert.ok((await c.pede("get_services")).result.notify[s]);
  // o Home Assistant diz que a Ana mudou de lugar: o aparelho do site continua com ela
  await c.pede("subscribe_events", { event_type: "state_changed" });
  for (const w of c.ha.ligadas) w.enviar(JSON.stringify({ id: 9, type: "event", event: { event_type: "state_changed", data: { entity_id: "person.ana", new_state: { ...c.ha.estados[0], state: "not_home" } } } }));
  await ate(() => c.eventos().some((e) => e.event_type === "state_changed"));
  assert.deepEqual(c.eventos().find((e) => e.event_type === "state_changed").data.new_state.attributes.device_trackers, trilhos);
  // o do site vai pelo site; o do aplicativo do Home Assistant, por ele, e o sino também
  assert.equal((await c.pede("call_service", { domain: "notify", service: s, service_data: { message: "x" } })).success, true);
  await c.pedir("POST", "/services/notify/mobile_app_celular_da_ana", { message: "y" });
  await c.pedir("POST", "/services/persistent_notification/create", { notification_id: "n", message: "z" });
  assert.deepEqual([c.push.veio.length, c.ha.servicos.map((x) => `${x.dominio}.${x.servico}`)], [1, ["notify.mobile_app_celular_da_ana", "persistent_notification.create"]]);
  c.avisos.tocou(ANA, { acao: "X" });
  await ate(() => c.eventos().some((e) => e.event_type === EVENTO));
});
