// O que o aplicativo do Android conta: os sensores que os apps leem, quem saiu do site e o que chega errado.
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { test } from "node:test";
import { Devices, NO_DEVICE, SHARE } from "../app/lib/device.js";
import { build } from "../app/lib/apps.js";
import { Notices } from "../app/lib/notices.js";
import { Home } from "../app/lib/house.js";
import { Bridge } from "../app/lib/bridge.js";
import { TOKEN, connectHA } from "./_ha.mjs";
import { browser } from "./_push.mjs";

const KEY = "chave-de-teste-com-mais-de-24", ANA = { id: "s-ana", login: "u-ana", nome: "Ana" }, BETO = { id: "s-beto", login: "u-beto", nome: "Beto" };
const BRAND = "celular-da-ana-0001", ANOTHER = "celular-do-beto-0001", EVERYTHING = ["posicao", "bateria", "despertador", "saude", "compras", "apps"];
const until = async (f, ms = 4000) => {
  for (const end = Date.now() + ms; !f(); await new Promise((ok) => setTimeout(ok, 5))) if (Date.now() > end) throw new Error(`não chegou: ${f}`);
};

/** base: "site", "ha" ou "aparelhos" (a base no site, com o Home Assistant só para os aparelhos). A casa do site com a Ana e o Beto, a ponte na frente, o que vai ao places.js anotado e um app ligado nela. */
async function open(t, base = "site") {
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), "aparelho-")), ha = base === "site" ? null : await connectHA(), clock = { agora: Date.now() };
  const peopleList = { d: { sessoes: [{ id: "s-ana", login: "u-ana" }, { id: "s-beto", login: "u-beto" }] }, doLogin: () => true };
  const folks = base === "ha" ? [] : [{ id: "u-ana", nome: "Ana", admin: true }, { id: "u-beto", nome: "Beto", admin: false }];
  const home = new Home(folder, { modo: () => bridge.modo(), gente: () => folks }), place = { veio: [], foi: [] };
  const { posicao: position, esquecer: forget } = home.lugar;
  Object.assign(home.lugar, { posicao: (p) => (place.veio.push(p), position.call(home.lugar, p)), esquecer: (id) => (place.foi.push(id), forget.call(home.lugar, id)) });
  home.avisos = new Notices(folder, { pessoas: peopleList, isPushService: (host) => host === "fcm.googleapis.com", mudou: () => home.folksChanged(), emitir: (...x) => home.emitir(...x), agora: () => clock.agora, log() {} });
  const newItem = () => (home.aparelho = new Devices(folder, { pessoas: peopleList, casa: home, agora: () => clock.agora }));
  newItem();
  home.avisos.idOf = (s) => home.aparelho.idOf(s);
  const bridge = new Bridge({ ha: ha ? ha.url : "", token: TOKEN, base: base === "ha" ? "ha" : "site", chave: KEY, apps: build({ segredo: "s" }), casa: home, log() {} });
  await new Promise((ok) => bridge.servidor.listen(0, "127.0.0.1", ok));
  const where = `127.0.0.1:${bridge.servidor.address().port}`;
  t.after(() => {
    home.fechar();
    bridge.ligar("", "");
    bridge.servidor.close();
    bridge.servidor.closeAllConnections();
    if (ha) ha.fechar();
    fs.rmSync(folder, { recursive: true, force: true });
  });
  const askFor = async (path) => {
    const r = await fetch(`http://${where}/core/api${path}`, { headers: { authorization: `Bearer ${KEY}` } });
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
  const account = (who, d) => home.aparelho.counted(who, { marca: who === BETO ? ANOTHER : BRAND, ...d });
  const state = (end, who = ANA) => home.estado(`sensor.site_${home.aparelho.idOf(who.id)}_${end}`);
  const events = (id) => came.filter((x) => x.type === "event" && (!id || x.id === id)).map((x) => x.event);
  return { pasta: folder, pessoas: peopleList, casa: home, ponte: bridge, ha, relogio: clock, lugar: place, novo: newItem, pedir: askFor, pede: asks, conta: account, estado: state, eventos: events };
}

test("os sensores do celular são os do aplicativo do Home Assistant", async (t) => {
  const c = await open(t), now = c.relogio.agora, tomorrow = now + 10 * 3600000;
  await c.pede("subscribe_events", { event_type: "state_changed" });
  const r = c.conta(ANA, {
    conta: EVERYTHING, bateria: { nivel: 81.4, estado: "charging" }, despertador: { em: tomorrow, app: "com.exemplo.relogio" }, posicao: { lat: -10.5, lon: -20.25, precisao: 12, em: now },
    saude: { peso: { v: 70.5004, em: now - 60000 }, pressao: { v: 120, w: 80, em: now - 50000 }, temperatura: { v: 36.6, em: now - 40000 } },
    avisos: [{ pacote: "com.exemplo.banco", titulo: "Compra aprovada", texto: "Compra de R$ 25,00 na Padaria Exemplo", em: now - 2000 }, { pacote: "com.exemplo.banco", titulo: "Compra aprovada", texto: "Compra de R$ 9,00 na Banca Exemplo", em: now - 1000 }],
    apps: [{ pacote: "com.exemplo.jogo", nome: "Jogo", em: now - 3000 }, { pacote: "com.exemplo.mapa", nome: "Mapa", em: now - 500 }],
  });
  assert.deepEqual(r, { id: r.id, avisos: false });
  assert.match(r.id, /^[0-9a-f]{8}$/);
  assert.equal(c.estado("battery_level").state, "81");
  assert.equal(c.estado("battery_state").state, "charging");
  assert.equal(c.estado("next_alarm").state, new Date(tomorrow).toISOString());
  assert.deepEqual([c.estado("weight").state, c.estado("weight").attributes.unit_of_measurement, c.estado("weight").attributes.date], ["70.5", "kg", new Date(now - 60000).toISOString()]);
  assert.deepEqual([c.estado("systolic_blood_pressure").state, c.estado("diastolic_blood_pressure").state], ["120", "80"]);
  assert.equal(c.estado("systolic_blood_pressure").attributes.date, c.estado("diastolic_blood_pressure").attributes.date);
  assert.deepEqual([c.estado("body_temperature").state, c.estado("body_temperature").attributes.unit_of_measurement], ["36.6", "°C"]);
  const bank = c.estado("last_notification");
  assert.deepEqual([bank.state, bank.attributes["android.title"], bank.attributes.package, bank.attributes.post_time], ["Compra de R$ 9,00 na Banca Exemplo", "Compra aprovada", "com.exemplo.banco", now - 1000]);
  assert.deepEqual([c.estado("last_used_app").state, c.estado("last_used_app").attributes.Label], ["com.exemplo.mapa", "Mapa"]);
  assert.deepEqual(c.lugar.veio, [{ id: r.id, login: "u-ana", lat: -10.5, lon: -20.25, precisao: 12, em: now }]);

  // o que os apps perguntam: os estados, o registro dos sensores e o dos aparelhos, e a pessoa com o rastreador
  const allItems = (await c.pede("get_states")).result, person = allItems.find((e) => e.attributes.user_id === "u-ana");
  assert.deepEqual(person.attributes.device_trackers, [`device_tracker.site_${r.id}`]);
  assert.equal(allItems.filter((e) => e.entity_id.startsWith(`sensor.site_${r.id}_`)).length, 9);
  const reg = (await c.pede("config/entity_registry/list")).result.filter((x) => x.platform === "mobile_app"), owner = `site_${r.id}`;
  assert.deepEqual(new Set(reg.map((x) => x.device_id)), new Set([owner]));
  assert.ok(reg.some((x) => x.entity_id === `device_tracker.${owner}`));
  for (const end of ["_health_connect_weight", "_health_connect_systolic_blood_pressure", "_health_connect_diastolic_blood_pressure", "_health_connect_body_temperature", "_last_notification"]) assert.ok(reg.some((x) => x.unique_id.endsWith(end)), end);
  assert.ok((await c.pede("config/entity_registry/list_for_display")).result.entities.some((x) => x.ei === `sensor.${owner}_next_alarm` && x.di === owner));
  assert.equal((await c.pede("config/entity_registry/get_entries", { entity_ids: [`device_tracker.${owner}`] })).result[`device_tracker.${owner}`].device_id, owner);
  const [ap] = (await c.pede("config/device_registry/list")).result;
  assert.deepEqual([ap.id, ap.name, ap.name_by_user], [owner, `Site ${r.id}`, "Celular de Ana"]);
  assert.deepEqual((await c.pedir(`/states/sensor.${owner}_battery_level`))[1].state, "81");

  // cada aviso do banco é um evento, na ordem; o texto dele não vai para o arquivo
  const banks = c.eventos().filter((e) => e.data.entity_id.endsWith("_last_notification") && e.data.new_state).map((e) => e.data.new_state.attributes.post_time);
  assert.deepEqual(banks, [now - 2000, now - 1000]);
  const disco = fs.readFileSync(path.join(c.pasta, "aparelhos.json"), "utf8");
  for (const x of ["Padaria", "Banca", "-10.5", "-20.25"]) assert.ok(!disco.includes(x), x);

  // depois de reiniciar o site, continua tudo, menos o texto do banco
  c.novo();
  assert.equal(c.estado("battery_level").state, "81");
  assert.equal(c.estado("last_notification").state, "unknown");
});

test("o que não mudou não vira evento, e sem despertador o estado diz", async (t) => {
  const c = await open(t);
  await c.pede("subscribe_events", { event_type: "state_changed" });
  const { id } = c.conta(ANA, { conta: ["bateria", "despertador"] }), so = () => c.eventos().filter((e) => e.data.entity_id.startsWith("sensor."));
  assert.deepEqual([c.estado("battery_level").state, c.estado("next_alarm").state], ["unknown", "unknown"]);
  c.conta(ANA, { conta: ["bateria", "despertador"], bateria: { nivel: 50, estado: "sei lá" }, despertador: {} });
  c.conta(ANA, { conta: ["bateria", "despertador"], bateria: { nivel: 50, estado: "sei lá" }, despertador: {} });
  await c.pede("get_config");
  assert.deepEqual(so().map((e) => [e.data.entity_id, e.data.new_state.state]), [[`sensor.site_${id}_battery_level`, "50"], [`sensor.site_${id}_next_alarm`, "unavailable"]]);
  assert.deepEqual(c.estado("next_alarm").attributes["Time in Milliseconds"], undefined);
});

test("o que a pessoa desliga some, e desligar tudo tira o aparelho", async (t) => {
  const c = await open(t), now = c.relogio.agora;
  await c.pede("subscribe_events");
  const { id } = c.conta(ANA, { conta: EVERYTHING, bateria: { nivel: 50, estado: "full" }, posicao: { lat: 1, lon: 2, em: now }, apps: [{ pacote: "com.exemplo.jogo", nome: "Jogo", em: now }], avisos: [{ pacote: "com.exemplo.banco", texto: "Compra", em: now }] });
  assert.equal(c.lugar.veio[0].precisao, 0);
  assert.equal(c.conta(ANA, { conta: ["bateria"], posicao: { lat: 1, lon: 2, em: now }, despertador: { em: now + 1000 }, saude: { peso: { v: 70, em: now } }, avisos: [{ pacote: "com.exemplo.banco", texto: "x", em: now }], apps: [{ pacote: "com.exemplo.jogo", em: now }] }).id, id);
  assert.deepEqual([c.lugar.veio.length, c.lugar.foi], [1, [id]], "o que está desligado não entra, e a posição é esquecida");
  assert.deepEqual(c.casa.aparelho.estados().map((e) => e.entity_id), [`sensor.site_${id}_battery_level`, `sensor.site_${id}_battery_state`]);
  // ligou de novo: começa sem o que havia antes
  c.conta(ANA, { conta: ["bateria", "apps", "compras"] });
  assert.deepEqual([c.estado("last_used_app").state, c.estado("last_notification").state], ["unknown", "unknown"]);
  assert.deepEqual(c.casa.aparelho.historico(`sensor.site_${id}_last_used_app`, "", ""), []);
  c.conta(ANA, { conta: [] });
  assert.deepEqual([c.casa.aparelho.vivos(), c.casa.aparelho.registro(""), c.casa.aparelho.deviceList(), [...c.casa.trackers()]], [[], [], [], []]);
  await c.pede("get_config");
  const v = c.eventos(), removedItems = v.filter((e) => e.event_type === "entity_registry_updated" && e.data.action === "remove").map((e) => e.data.entity_id);
  assert.ok(removedItems.includes(`sensor.site_${id}_battery_level`) && removedItems.includes(`sensor.site_${id}_last_used_app`));
  assert.ok(v.some((e) => e.event_type === "state_changed" && e.data.entity_id === `sensor.site_${id}_battery_level` && !e.data.new_state));
  const its = v.filter((e) => e.event_type === "state_changed" && e.data.new_state && e.data.new_state.attributes.user_id === "u-ana").map((e) => (e.data.new_state.attributes.device_trackers || []).length);
  assert.deepEqual([its[0], its.at(-1)], [1, 0], "a pessoa ganhou o rastreador e ficou sem ele");
});

test("quem sai do site não conta mais nada, e entrando de novo volta com o mesmo nome", async (t) => {
  const c = await open(t), { id } = c.conta(ANA, { conta: ["posicao", "compras"], avisos: [{ pacote: "com.exemplo.banco", texto: "Compra", em: c.relogio.agora }] });
  assert.equal(c.casa.aparelho.idOf("s-ana"), id);
  c.casa.aparelho.conferir();
  assert.deepEqual(c.lugar.foi, []);
  c.pessoas.d.sessoes = c.pessoas.d.sessoes.filter((s) => s.id !== "s-ana");
  assert.deepEqual([c.casa.aparelho.estado(`sensor.site_${id}_last_notification`), c.casa.aparelho.idOf("s-ana")], [null, ""]);
  c.casa.aparelho.conferir();
  c.casa.aparelho.conferir();
  assert.deepEqual(c.lugar.foi, [id]);
  c.pessoas.d.sessoes.push({ id: "s-ana-2", login: "u-ana" });
  assert.equal(c.conta({ ...ANA, id: "s-ana-2" }, { conta: ["compras"] }).id, id);
  assert.equal(c.estado("last_notification", { id: "s-ana-2" }).state, "unknown", "o aviso de antes não volta");
  // o celular passou para o Beto: a Ana não fica com ele
  const dele = c.casa.aparelho.counted(BETO, { marca: BRAND, conta: ["bateria"] });
  assert.notEqual(dele.id, id);
  assert.deepEqual([...c.casa.trackers()], [["u-beto", [`device_tracker.site_${dele.id}`]]]);
  // e quem não volta em 90 dias sai do arquivo
  c.pessoas.d.sessoes = [{ id: "s-ana", login: "u-ana" }];
  c.relogio.agora += 91 * 86400000;
  c.conta(ANA, { conta: ["bateria"] });
  assert.deepEqual(c.casa.aparelho.d.map((a) => a.login), ["u-ana"]);
});

test("o aparelho é o mesmo dos avisos, ligado antes ou depois", async (t) => {
  const c = await open(t), key = (n) => browser("https://fcm.googleapis.com/fcm/send", n).assinatura;
  const { id } = c.conta(ANA, { conta: ["bateria"] });
  c.casa.avisos.ligar(ANA, key("ana"));
  assert.equal(c.casa.avisos.daSessao("s-ana").id, id);
  assert.deepEqual(c.conta(ANA, { conta: ["bateria"] }), { id, avisos: true });
  assert.deepEqual(c.casa.trackers().get("u-ana"), [`device_tracker.site_${id}`], "uma vez só");
  c.casa.avisos.ligar(BETO, key("beto"));
  const dele = c.casa.avisos.daSessao("s-beto").id;
  assert.deepEqual(c.conta(BETO, { conta: ["bateria"], bateria: { nivel: 10, estado: "discharging" } }), { id: dele, avisos: true });
  c.casa.avisos.desligar("s-beto");
  assert.deepEqual(c.casa.trackers().get("u-beto"), [`device_tracker.site_${dele}`], "sem os avisos, o que o celular conta continua valendo");
  c.casa.avisos.ligar(BETO, key("beto-2"));
  assert.equal(c.casa.avisos.daSessao("s-beto").id, dele);
});

test("o que chega errado fica de fora", async (t) => {
  const c = await open(t), now = c.relogio.agora;
  for (const brand of [undefined, "", "curta", "x".repeat(65), "com espaço no meio dela"]) assert.throws(() => c.casa.aparelho.counted(ANA, { marca: brand, conta: ["bateria"] }), /não disse quem é/);
  c.conta({ ...ANA, nome: "" }, { conta: "bateria" });
  assert.deepEqual(c.casa.aparelho.vivos(), []);
  c.conta({ ...ANA, nome: "" }, {
    conta: [...EVERYTHING, "senhas", "__proto__"], bateria: { nivel: "81" }, despertador: [1], posicao: { lat: 91, lon: 0, em: now }, saude: { peso: { v: 0, em: now }, pressao: { v: 120, em: now }, temperatura: { v: 36, em: now + 86400000 } },
    avisos: [null, "x", { pacote: "sem ponto", texto: "x", em: now }, { pacote: "com.exemplo.banco", texto: "x" }, { pacote: "com.exemplo.banco", em: now }], apps: [{ pacote: "<b>", em: now }, { pacote: "com.exemplo.jogo", em: "ontem" }],
  });
  assert.ok(c.casa.aparelho.estados().every((e) => e.state === "unknown"));
  assert.deepEqual([c.casa.aparelho.vivos()[0].conta, c.casa.aparelho.vivos()[0].nome, c.lugar.veio], [EVERYTHING, "alguém da casa", []]);
  for (const position of [null, { lat: 1 }, { lat: 1, lon: 2 }, { lat: 0, lon: 0, em: now }, { lat: 1, lon: 200, em: now }, { lat: 1, lon: 2, em: now + 3600000 }]) c.conta(ANA, { conta: ["posicao"], posicao: position });
  assert.deepEqual(c.lugar.veio, []);
  c.conta(ANA, { conta: [] });
  // o aviso só com o título também vale
  c.conta(ANA, { conta: ["compras"], avisos: [{ pacote: "com.exemplo.banco", titulo: "Compra de R$ 5,00", em: now }] });
  assert.deepEqual([c.estado("last_notification").state, c.estado("last_notification").attributes["android.title"]], ["unknown", "Compra de R$ 5,00"]);
});

test("os apps usados têm 10 dias de histórico, para o InventarIA", async (t) => {
  const c = await open(t), now = c.relogio.agora, H = 3600000, usage = (name, at) => ({ pacote: `com.exemplo.${name}`, nome: name, em: at });
  const { id } = c.conta(ANA, { conta: ["apps", "bateria"], bateria: { nivel: 50, estado: "full" }, apps: [usage("velho", now - 11 * 24 * H), usage("mapa", now - 2 * H), usage("jogo", now - 5 * H)] });
  c.conta(ANA, { conta: ["apps", "bateria"], apps: [usage("jogo", now - 5 * H), usage("banco", now - H)] });
  const askFor = async (end, since, until = "") => (await c.pedir(`/history/period/${encodeURIComponent(new Date(since).toISOString())}?filter_entity_id=sensor.site_${id}_${end}&minimal_response${until && `&end_time=${encodeURIComponent(new Date(until).toISOString())}`}`))[1];
  assert.deepEqual((await askFor("last_used_app", now - 20 * 24 * H))[0].map((e) => [e.state, e.attributes.Label, e.last_changed]), [["jogo", 5], ["mapa", 2], ["banco", 1]].map(([n, h]) => [`com.exemplo.${n}`, n, new Date(now - h * H).toISOString()]));
  assert.deepEqual((await askFor("last_used_app", now - 3 * H, now - 1.5 * H))[0].map((e) => e.state), ["com.exemplo.mapa"]);
  assert.deepEqual(await askFor("last_used_app", now - 1000), []);
  assert.deepEqual((await askFor("battery_level", now - H))[0].map((e) => e.state), ["50"]);
  assert.deepEqual(await askFor("next_alarm", now - H), []);
  assert.deepEqual(c.casa.aparelho.historico("sensor.outro", "", ""), []);
});

test("dias de muito uso e muitos avisos do banco chegam inteiros", async (t) => {
  const c = await open(t), now = c.relogio.agora, first = now - 3 * 24 * 3600000;
  const { id } = c.conta(ANA, { conta: ["apps", "compras"], apps: Array.from({ length: 2_500 }, (_, i) => ({ pacote: `com.exemplo.app${i % 7}`, nome: `App ${i % 7}`, em: first + i * 60000 })) });
  const [, all] = await c.pedir(`/history/period/${encodeURIComponent(new Date(first - 1000).toISOString())}?filter_entity_id=sensor.site_${id}_last_used_app&minimal_response`);
  assert.equal(all[0].length, 2_500, "o InventarIA conta todos os dias");
  await c.pede("subscribe_events", { event_type: "state_changed" });
  c.conta(ANA, { conta: ["apps", "compras"], avisos: Array.from({ length: 60 }, (_, i) => ({ pacote: "com.exemplo.banco", titulo: "Banco", texto: `Compra de R$ ${i + 1},00`, em: now - 60000 + i })) });
  const banks = () => c.eventos().filter((e) => e.data.entity_id.endsWith("_last_notification") && e.data.new_state && e.data.new_state.state.startsWith("Compra"));
  await until(() => banks().length >= 60);
  assert.equal(banks()[0].data.new_state.state, "Compra de R$ 1,00", "a primeira compra também: antes, só as 20 últimas");
});

test("o GerencIA acompanha o aviso do banco sem o Home Assistant", async (t) => {
  const c = await open(t), { id } = c.conta(ANA, { conta: ["compras"] }), ent = `sensor.site_${id}_last_notification`;
  const trigger = (entity_id, platform = "state") => c.pede("subscribe_trigger", { trigger: { platform, entity_id } }), r = await trigger([ent]);
  assert.equal(r.success, true);
  assert.equal((await trigger("sensor.outro")).error.code, "unknown_command");
  assert.equal((await trigger([])).error.code, "unknown_command");
  assert.equal((await trigger(ent, "sun")).error.code, "unknown_command");
  c.conta(ANA, { conta: ["compras", "bateria"], bateria: { nivel: 3, estado: "discharging" }, avisos: [{ pacote: "com.exemplo.banco", texto: "Compra de R$ 25,00", em: c.relogio.agora - 5 }] });
  c.conta(ANA, { conta: ["compras"], avisos: [{ pacote: "com.exemplo.banco", texto: "De novo, sem saber se chegou", em: c.relogio.agora - 5 }] });
  await c.pede("get_config");
  const [e, ...more] = c.eventos(r.id);
  assert.deepEqual([e.variables.trigger.platform, e.variables.trigger.entity_id, e.variables.trigger.from_state.state, e.variables.trigger.to_state.attributes["android.text"], more], ["state", ent, "unknown", "Compra de R$ 25,00", []]);
  assert.equal((await c.pede("unsubscribe_events", { subscription: r.id })).success, true);
  c.conta(ANA, { conta: ["compras"], avisos: [{ pacote: "com.exemplo.banco", texto: "Compra de R$ 26,00", em: c.relogio.agora }] });
  c.conta(ANA, { conta: [] });
  await c.pede("get_config");
  assert.equal(c.eventos(r.id).length, 1);
});

for (const base of ["ha", "aparelhos"])
  test(`com o Home Assistant (${base}), o celular do site aparece junto com os dele`, async (t) => {
    const c = await open(t, base), { id } = c.conta(ANA, { conta: ["bateria", "compras"], bateria: { nivel: 42, estado: "discharging" } }), ent = `sensor.site_${id}_last_notification`;
    await until(() => c.ha.ligadas.size);
    assert.equal((await c.pedir(`/states/sensor.site_${id}_battery_level`))[1].state, "42");
    assert.ok((await c.pedir("/states"))[1].some((e) => e.entity_id === `sensor.site_${id}_battery_level`));
    assert.ok((await c.pede("get_states")).result.some((e) => e.entity_id === ent));
    assert.ok((await c.pede("config/device_registry/list")).result.some((d) => d.id === `site_${id}`));
    const r = await c.pede("subscribe_trigger", { trigger: { platform: "state", entity_id: [ent] } });
    assert.equal(r.success, true);
    assert.ok(!c.ha.comandos.some((x) => x.type === "subscribe_trigger"), "o que é daqui não vai ao Home Assistant");
    const togetherList = await c.pede("subscribe_trigger", { trigger: { platform: "state", entity_id: [ent, "sensor.do_ha"] } });
    assert.ok(c.ha.comandos.some((x) => x.type === "subscribe_trigger"), "o que tem um de lá vai também");
    c.conta(ANA, { conta: ["compras"], avisos: [{ pacote: "com.exemplo.banco", texto: "Compra", em: c.relogio.agora }] });
    await c.pede("ping");
    assert.deepEqual([c.eventos(r.id).length, c.eventos(togetherList.id).length], [1, 1]);
    assert.equal((await c.pede("unsubscribe_events", { subscription: r.id })).success, true);
  });

for (const base of ["site", "ha", "aparelhos"])
  test(`tudo o que o celular conta chega aos apps, com os avisos e a resposta deles (${base})`, async (t) => {
    const c = await open(t, base), now = c.relogio.agora;
    if (base !== "site") await until(() => c.ha.ligadas.size);
    for (const event_type of ["mobile_app_notification_action", SHARE]) assert.equal((await c.pede("subscribe_events", { event_type })).success, true);
    const { id } = c.conta(ANA, { conta: EVERYTHING, bateria: { nivel: 42, estado: "charging" }, despertador: { em: now + 3600000, app: "com.exemplo.relogio" }, posicao: { lat: 10.5, lon: 20.5, precisao: 12, em: now },
      saude: { peso: { v: 70.5, em: now }, pressao: { v: 120, w: 80, em: now }, temperatura: { v: 36.6, em: now } }, avisos: [{ pacote: "com.exemplo.banco", texto: "Compra de R$ 25,00", em: now }], apps: [{ pacote: "com.exemplo.jogo", nome: "Jogo", em: now }] });
    const states = (await c.pede("get_states")).result, isValid = (end) => states.find((e) => e.entity_id === `sensor.site_${id}_${end}`).state;
    assert.deepEqual(["battery_level", "battery_state", "next_alarm", "weight", "systolic_blood_pressure", "diastolic_blood_pressure", "body_temperature", "last_notification", "last_used_app"].map(isValid),
      ["42", "charging", new Date(now + 3600000).toISOString(), "70.5", "120", "80", "36.6", "Compra de R$ 25,00", "com.exemplo.jogo"]);
    // com a base no Home Assistant, é ele que diz onde cada um está: a posição nem é guardada
    assert.deepEqual(c.lugar.veio, base === "ha" ? [] : [{ id, login: "u-ana", lat: 10.5, lon: 20.5, precisao: 12, em: now }]);
    // na pessoa e no registro, que é por onde o GerencIA, o CronologIA e o InventarIA acham de quem é o celular
    assert.deepEqual(states.find((e) => e.attributes.user_id === "u-ana").attributes.device_trackers, [`device_tracker.site_${id}`]);
    const log = (await c.pede("config/entity_registry/list")).result.filter((e) => e.device_id === `site_${id}`);
    assert.ok(["last_notification", "health_connect_weight", "last_used_app"].every((end) => log.some((e) => e.platform === "mobile_app" && e.unique_id.endsWith(end))));
    // o aviso de um app e a resposta do botão
    c.casa.avisos.ligar(ANA, browser("https://fcm.googleapis.com/fcm/send", "ana").assinatura);
    assert.ok((await c.pede("get_services")).result.notify[`mobile_app_site_${id}`], "o mesmo aparelho recebe os avisos");
    c.casa.emitir("mobile_app_notification_action", { action: "TOMEI", tag: "r1" }, "u-ana");
    c.casa.aparelho.didSend(ANA, { url: "https://exemplo.com/receita" });
    await c.pede("get_states");
    assert.deepEqual(c.eventos().map((e) => [e.event_type, e.context.user_id]), [["mobile_app_notification_action", "u-ana"], [SHARE, "u-ana"]]);
  });

test("o que a pessoa compartilha chega ao CorrerIA", async (t) => {
  const c = await open(t), r = await c.pede("subscribe_events", { event_type: SHARE });
  assert.deepEqual(c.casa.aparelho.didSend(ANA, { url: "https://exemplo.com/receita", texto: "Bolo\n de milho\u0000", titulo: "Receita" }), { avisos: false });
  c.casa.avisos.ligar(BETO, browser("https://fcm.googleapis.com/fcm/send", "beto").assinatura);
  assert.deepEqual(c.casa.aparelho.didSend(BETO, { texto: "leite" }), { avisos: true });
  await c.pede("get_config");
  assert.deepEqual(c.eventos(r.id).map((e) => [e.data, e.context.user_id]), [[{ url: "https://exemplo.com/receita", text: "Bolo\n de milho", subject: "Receita" }, "u-ana"], [{ text: "leite" }, "u-beto"]]);
  for (const d of [{}, { texto: "  " }, { url: null }]) assert.throws(() => c.casa.aparelho.didSend(ANA, d), /Não veio nada/);
});

test("sem o aplicativo, nada muda", () => {
  assert.deepEqual([NO_DEVICE.trackers().size, NO_DEVICE.estado("sensor.x"), NO_DEVICE.estados(), NO_DEVICE.registro(), NO_DEVICE.deviceList(), NO_DEVICE.historico(), NO_DEVICE.idOf(), NO_DEVICE.conferir()], [0, null, [], [], [], [], "", undefined]);
});
