// A casa do site respondendo aos apps, nos três modos: a base no Home Assistant, a base no site e o Home Assistant só para os aparelhos.
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { test } from "node:test";
import { build } from "../app/lib/apps.js";
import { Home } from "../app/lib/house.js";
import { Bridge } from "../app/lib/bridge.js";
import { ItemList } from "../app/lib/todo-list.js";
import { usePhoneCodes } from "../app/lib/phone-codes.js";
import { TOKEN, connectHA } from "./_ha.mjs";

process.env.TZ = "America/Sao_Paulo";
const KEY = "chave-de-teste-com-mais-de-24", DAVI = { id: "0123456789abcdef0123456789abcdef", nome: "Davi", admin: true };
const until = async (f, ms = 4000) => {
  for (const end = Date.now() + ms; !f(); await new Promise((ok) => setTimeout(ok, 5))) if (Date.now() > end) throw new Error(`não chegou: ${f}`);
};

async function open(t, base, withHA = base === "ha") {
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), "casa-")), ha = withHA ? await connectHA() : null, log = [];
  const home = new Home(folder, { modo: () => bridge.modo(), gente: () => [DAVI], site: "https://casa.exemplo" });
  const bridge = new Bridge({ ha: ha ? ha.url : "", token: TOKEN, base, chave: KEY, apps: build({ segredo: "s" }), casa: home, log: (...x) => log.push(x.join(" ")) });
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
  const askFor = async (method, path, d) => {
    const r = await fetch(`http://${where}/core/api${path}`, { method: method, headers: { authorization: `Bearer ${KEY}` }, body: d === undefined ? undefined : typeof d === "string" ? d : JSON.stringify(d) });
    return [r.status, await r.json()];
  };
  return { ha, casa: home, ponte: bridge, pedir: askFor, registro: log, app: () => connectApp(where), pasta: folder };
}

/** Um app ligado: pede(tipo, d) → a resposta; veio: tudo o que chegou, em ordem. */
async function connectApp(where) {
  const w = new WebSocket(`ws://${where}/core/websocket`), came = [];
  let n = 0, ready = false;
  w.addEventListener("message", (ev) => {
    const d = JSON.parse(ev.data);
    if (d.type === "auth_required") w.send(JSON.stringify({ type: "auth", access_token: KEY }));
    else if (d.type === "auth_ok") ready = true;
    else came.push(...[].concat(d));
  });
  const app = { w, veio: came, fechou: false, id: () => n, eventos: (id) => came.filter((x) => x.id === id && x.type === "event").map((x) => x.event) };
  w.addEventListener("close", () => (app.fechou = true));
  app.pede = async (type, d = {}) => {
    const id = ++n;
    w.send(JSON.stringify({ id, type, ...d }));
    await until(() => came.some((x) => x.id === id && x.type !== "event"));
    return came.find((x) => x.id === id && x.type !== "event");
  };
  await until(() => ready || app.fechou);
  return app;
}
const service = (domain, service, id, service_data = {}) => ["call_service", { domain, service, target: { entity_id: id }, service_data }];

test("só o site: um app cria a lista, põe itens e vê cada mudança", async (t) => {
  const { app, pedir: askFor, casa: home, pasta: folder } = await open(t, "site");
  const a = await app(), b = await app();
  await b.pede("subscribe_events", { event_type: "state_changed" });
  // «Nova lista», como o ResolvIA pede
  const [, flux] = await askFor("POST", "/config/config_entries/flow", { handler: "local_todo" });
  const [, done] = await askFor("POST", `/config/config_entries/flow/${flux.flow_id}`, { todo_list_name: "Compras da Casa" });
  assert.equal(done.type, "create_entry");
  const id = (await a.pede("config/entity_registry/list")).result.find((x) => x.config_entry_id === done.result.entry_id).entity_id;
  assert.equal(id, "todo.site_compras_da_casa");
  assert.equal((await askFor("POST", `/config/config_entries/flow/${flux.flow_id}`, {}))[0], 404, "o pedido vale uma vez");
  const [, src2] = await askFor("POST", "/config/config_entries/flow", { handler: "local_todo" });
  assert.deepEqual((await askFor("POST", `/config/config_entries/flow/${src2.flow_id}`, { todo_list_name: "compras da casa" }))[1].type, "abort", "o nome já existe");
  assert.equal((await askFor("POST", "/config/config_entries/flow", { handler: "hue" }))[0], 404);

  const sub = await a.pede("todo/item/subscribe", { entity_id: id }), n = a.id();
  await until(() => a.eventos(n).length === 1);
  assert.deepEqual([sub.success, a.veio.findIndex((x) => x.id === n && x.type === "result") < a.veio.findIndex((x) => x.id === n && x.type === "event"), a.eventos(n)[0]], [true, true, { items: [] }]);
  assert.equal((await b.pede(...service("todo", "add_item", id, { item: "Pão" }))).success, true);
  await until(() => a.eventos(n).length === 2);
  assert.deepEqual(a.eventos(n)[1].items.map((x) => x.summary), ["Pão"]);
  await until(() => b.eventos(1).length >= 2);
  assert.deepEqual([b.eventos(1).at(-1).data.entity_id, b.eventos(1).at(-1).data.new_state.state, b.eventos(1).at(-1).data.new_state.attributes.friendly_name], [id, "1", "Compras da Casa"]);
  // por http, como o EconomIA e o InventarIA
  assert.equal((await askFor("POST", "/services/todo/add_item", { entity_id: id, item: "Leite" }))[0], 200);
  const [, readSet] = await askFor("POST", "/services/todo/get_items?return_response", { entity_id: id, status: ["needs_action"] });
  assert.deepEqual(readSet.service_response[id].items.map((x) => x.summary), ["Pão", "Leite"]);
  const items = (await a.pede("todo/item/list", { entity_id: id })).result.items;
  assert.equal((await a.pede("todo/item/move", { entity_id: id, uid: items[1].uid })).success, true);
  assert.deepEqual((await a.pede(...service("todo", "get_items", id))).result.response[id].items.map((x) => x.summary), ["Leite", "Pão"]);
  assert.deepEqual((await a.pede(...service("todo", "remove_item", id, { item: ["Sal"] }))).error, { code: "not_found", message: "Não está mais na lista." });
  await a.pede(...service("todo", "update_item", id, { item: "Pão", status: "completed" }));
  await a.pede(...service("todo", "remove_completed_items", id));
  assert.equal((await askFor("POST", "/services/todo/some", { entity_id: id }))[0], 400);
  assert.equal((await a.pede("unsubscribe_events", { subscription: n })).success, true);
  assert.equal((await a.pede("unsubscribe_events", { subscription: n })).success, false);
  // tudo continua depois de reiniciar
  const another = new Home(folder);
  t.after(() => another.fechar());
  assert.deepEqual(another.summary(), [{ id, tipo: "lista", nome: "Compras da Casa", quantos: 1 }]);
  home.rename(id, "Mercado");
  assert.equal(home.estado(id).attributes.friendly_name, "Mercado");
  home.apagar(id);
  await until(() => b.eventos(1).at(-1).data.new_state === null);
  assert.equal((await a.pede("todo/item/list", { entity_id: id })).error.code, "not_found");
  assert.deepEqual(fs.readdirSync(path.join(folder, "casa")), []);
});

test("só o site: a agenda", async (t) => {
  const { app, pedir: askFor, casa: home } = await open(t, "site");
  const { id } = home.criar("agenda", "Família"), a = await app();
  assert.equal(id, "calendar.site_familia");
  await a.pede("calendar/event/subscribe", { entity_id: id, start: "2026-12-01T00:00:00-03:00", end: "2027-01-01T00:00:00-03:00" });
  assert.equal((await a.pede("calendar/event/create", { entity_id: id, event: { summary: "Natação", dtstart: "2026-12-07T19:00:00", dtend: "2026-12-07T20:00:00", rrule: "FREQ=WEEKLY" } })).success, true);
  await until(() => a.eventos(1).length === 2);
  const [e] = a.eventos(1)[1].events;
  assert.deepEqual([a.eventos(1)[1].events.length, e.start], [4, "2026-12-07T19:00:00-03:00"]);
  await a.pede("calendar/event/update", { entity_id: id, uid: e.uid, recurrence_id: "20261221T190000", recurrence_range: "THISANDFUTURE", event: { summary: "Natação nova", dtstart: "2026-12-21T18:00:00", dtend: "2026-12-21T19:00:00", rrule: "FREQ=WEEKLY" } });
  await a.pede("calendar/event/delete", { entity_id: id, uid: e.uid, recurrence_id: "20261214T190000" });
  const [, l] = await askFor("GET", `/calendars/${id}?start=${encodeURIComponent("2026-12-01T03:00:00.000Z")}&end=2027-01-01T03:00:00.000Z`);
  assert.deepEqual(l.map((x) => [x.start.dateTime, x.summary]), [["2026-12-07T19:00:00-03:00", "Natação"], ["2026-12-21T18:00:00-03:00", "Natação nova"], ["2026-12-28T18:00:00-03:00", "Natação nova"]]);
  assert.deepEqual((await askFor("GET", "/calendars"))[1], [{ entity_id: id, name: "Família" }]);
  assert.equal((await askFor("GET", `/calendars/${id}?start=x&end=y`))[0], 400);
  const bad = await a.pede("calendar/event/create", { entity_id: id, event: { summary: "" } });
  assert.deepEqual([bad.success, bad.error.code], [false, "invalid_format"]);
  assert.equal((await a.pede("calendar/event/subscribe", { entity_id: "calendar.outra", start: "2026-12-01", end: "2027-01-01" })).error.code, "not_found");
  assert.equal((await a.pede("calendar/event/xis", { entity_id: id })).error.code, "unknown_command");
  home.criar("agenda", "Hoje");
  const already = new Date(), time = (m) => new Date(+already + m * 60000).toISOString();
  await a.pede("calendar/event/create", { entity_id: "calendar.site_hoje", event: { summary: "Agora", dtstart: time(-10), dtend: time(10) } });
  const s = (await askFor("GET", "/states/calendar.site_hoje"))[1];
  assert.deepEqual([s.state, s.attributes.message, s.attributes.all_day], ["on", "Agora", false]);
  home.antes.set("calendar.site_hoje", "off x");
  await a.pede("subscribe_events", { event_type: "state_changed" });
  const n = a.id();
  home._minute();
  await until(() => a.eventos(n).length === 1);
});

test("só o site: as pessoas, os sensores dos apps, os recados entre eles e o que não existe", async (t) => {
  const { app, pedir: askFor } = await open(t, "site");
  const a = await app(), b = await app();
  assert.deepEqual((await a.pede("config/auth/list")).result.map((u) => [u.id, u.name]), [[DAVI.id, "Davi"]]);
  assert.deepEqual((await a.pede("person/list")).result.storage.map((p) => p.user_id), [DAVI.id]);
  assert.equal((await a.pede("get_config")).result.time_zone, "America/Sao_Paulo");
  assert.equal((await a.pede("ping")).type, "pong");
  await b.pede("subscribe_events", { event_type: "resolvia_comodo" });
  await askFor("POST", "/events/resolvia_comodo", { comodo: "Sala" });
  await a.pede("fire_event", { event_type: "resolvia_comodo", event_data: { comodo: "Quarto" } });
  await until(() => b.eventos(1).length === 2);
  assert.deepEqual(b.eventos(1).map((e) => e.data.comodo), ["Sala", "Quarto"]);
  assert.equal((await askFor("GET", "/states/sensor.gerencia_caixa"))[0], 404);
  assert.deepEqual([(await askFor("POST", "/states/sensor.gerencia_caixa", { state: 5, attributes: { a: 1 } }))[0], (await askFor("POST", "/states/sensor.gerencia_caixa", { state: 5 }))[0]], [201, 200]);
  assert.deepEqual((await askFor("GET", "/states"))[1].map((e) => [e.entity_id, e.state]), [["sensor.gerencia_caixa", "5"], ["person.site_01234567", "unknown"]]);
  assert.deepEqual([(await askFor("DELETE", "/states/sensor.gerencia_caixa"))[0], (await askFor("DELETE", "/states/sensor.gerencia_caixa"))[0]], [200, 404]);
  assert.equal((await askFor("POST", "/states/errado", { state: 1 }))[0], 400);
  for (const [m, c, d, s] of [["GET", "/", undefined, 200], ["GET", "/config", undefined, 200], ["GET", "/services", undefined, 200], ["GET", "/history/period/x", undefined, 200], ["POST", "/template", { template: "{{ 1 }}" }, 404],
    ["POST", "/services/notify/mobile_app_x", { message: "oi" }, 400], ["GET", "/stt/x", undefined, 404], ["POST", "/template", "não é json", 400]]) assert.equal((await askFor(m, c, d))[0], s, c);
  for (const [kind, d] of [["nao/existe", {}], service("light", "turn_on", "light.sala"), ["toString", {}]]) assert.equal((await a.pede(kind, d)).success, false);
  assert.deepEqual((await a.pede("config/device_registry/list")).result, []);
  a.w.send("isto não é um pedido");
  assert.equal((await a.pede("ping")).type, "pong", "e a ligação continua");
});

test("a base no Home Assistant: as listas daqui entram no meio das dele", async (t) => {
  const { app, pedir: askFor, casa: home, ha } = await open(t, "ha");
  const { id } = home.criar("lista", "Do site"), { id: ag } = home.criar("agenda", "Do site"), a = await app();
  assert.deepEqual((await a.pede("get_states")).result.map((e) => e.entity_id), ["person.ana", id, ag, "person.site_01234567"]);
  assert.deepEqual((await a.pede("config/entity_registry/list")).result.map((e) => [e.entity_id, e.platform]), [[id, "local_todo"], [ag, "local_calendar"]]);
  assert.deepEqual(Object.keys((await a.pede("config/entity_registry/get_entries", { entity_ids: [id, "light.x"] })).result).includes(id), true);
  const before = ha.comandos.length;
  assert.equal((await a.pede(...service("todo", "add_item", id, { item: "Pão" }))).success, true);
  assert.equal((await a.pede("todo/item/list", { entity_id: id })).result.items.length, 1);
  assert.equal((await askFor("POST", "/services/todo/add_item", { entity_id: id, item: "Leite" }))[0], 200);
  assert.deepEqual([ha.comandos.length, ha.servicos.length], [before, 0], "nada disto foi ao Home Assistant");
  assert.equal((await askFor("GET", `/states/${id}`))[1].state, "2");
  assert.equal((await askFor("POST", `/states/${id}`, { state: "9" }))[0], 400);
  await a.pede("todo/item/list", { entity_id: "todo.dele" });
  await askFor("POST", "/services/todo/add_item", { entity_id: "todo.dele", item: "Sal" });
  assert.deepEqual([ha.comandos.at(-1).entity_id, ha.servicos.at(-1).dados], ["todo.dele", { entity_id: "todo.dele", item: "Sal" }]);
  await a.pede("subscribe_events", { event_type: "state_changed" });
  const n = a.id();
  home.rename(id, "Outro nome");
  await until(() => a.eventos(n).length === 1);
  await a.pede("unsubscribe_events", { subscription: n });
  assert.equal(ha.comandos.at(-1).type, "unsubscribe_events");
  await a.pede("todo/item/subscribe", { entity_id: id });
  const s = a.id();
  await a.pede("unsubscribe_events", { subscription: s });
  assert.equal(ha.comandos.filter((x) => x.subscription === s).length, 0);
  const two = [{ id: 90, type: "todo/item/list", entity_id: id }, { id: 91, type: "do/ha" }];
  a.w.send(JSON.stringify(two));
  await until(() => a.veio.some((x) => x.id === 90) && a.veio.some((x) => x.id === 91));
});

test("o Home Assistant só para os aparelhos", async (t) => {
  const { app, pedir: askFor, casa: home, ha } = await open(t, "site", true);
  ha.estados = [{ entity_id: "light.sala", state: "on", attributes: {} }, { entity_id: "person.ana", state: "home", attributes: {} }, { entity_id: "todo.dele", state: "3", attributes: {} }];
  const { id } = home.criar("lista", "Do site"), a = await app();
  assert.deepEqual((await a.pede("get_states")).result.map((e) => e.entity_id), ["light.sala", id, "person.site_01234567"], "as pessoas e as listas são as do site; a luz, a do Home Assistant");
  assert.deepEqual((await askFor("GET", "/states"))[1].map((e) => e.entity_id), ["light.sala", id, "person.site_01234567"]);
  ha.registro = [{ entity_id: "light.sala" }, { entity_id: "todo.dele" }];
  assert.deepEqual((await a.pede("config/entity_registry/list")).result.map((e) => e.entity_id), ["light.sala", id]);
  assert.deepEqual((await a.pede("config/auth/list")).result.map((u) => u.name), ["Davi"]);
  assert.equal((await a.pede("todo/item/list", { entity_id: "todo.dele" })).success, false);
  assert.equal((await a.pede(...service("notify", "mobile_app_x", []))).success, false);
  assert.equal((await a.pede(...service("light", "turn_off", "light.sala"))).success, true);
  assert.deepEqual([ha.comandos.at(-1).domain, ha.comandos.at(-1).service], ["light", "turn_off"]);
  assert.equal((await a.pede("energy/get_prefs")).result.veio, "energy/get_prefs", "o medidor de luz");
  // as caixas de som: a Alexa (notify.<caixa>) e a voz das outras são dos aparelhos; o aviso no celular continua daqui
  ha.estados.push({ entity_id: "notify.cozinha_speak", state: "unknown", attributes: {} });
  assert.ok((await a.pede("get_states")).result.some((e) => e.entity_id === "notify.cozinha_speak"));
  assert.equal((await a.pede("tts/engine/list")).result.veio, "tts/engine/list");
  for (const [d, s] of [["notify", "send_message"], ["tts", "speak"]]) {
    await askFor("POST", `/services/${d}/${s}`, { entity_id: "notify.cozinha_speak", message: "Oi" });
    assert.equal(ha.servicos.at(-1).dominio, d);
    assert.equal((await a.pede(...service(d, s, "notify.cozinha_speak"))).success, true);
    assert.deepEqual([ha.comandos.at(-1).domain, ha.comandos.at(-1).service], [d, s]);
  }
  assert.equal((await askFor("POST", "/services/notify/mobile_app_x", { message: "Oi" }))[0], 400);
  await askFor("POST", "/services/light/turn_off", { entity_id: "light.sala" });
  assert.equal(ha.servicos.at(-1).dominio, "light");
  assert.equal((await askFor("POST", "/template", { template: "{{ states('sensor.luz') }}" }))[0], 200);
  assert.equal((await askFor("POST", "/template", { template: "{{ states.person }}" }))[0], 404);
  assert.equal((await askFor("GET", "/states/sensor.luz"))[1].url, "/api/states/sensor.luz");
  await a.pede("subscribe_events", { event_type: "state_changed" });
  const n = a.id();
  for (const e of ["person.ana", "light.sala"]) for (const w of ha.ligadas) w.enviar(JSON.stringify({ id: n, type: "event", event: { event_type: "state_changed", data: { entity_id: e, new_state: {} } } }));
  await until(() => a.eventos(n).length === 1);
  assert.equal(a.eventos(n)[0].data.entity_id, "light.sala");
  home.rename(id, "Outro");
  await until(() => a.eventos(n).length === 2);
  await a.pede("unsubscribe_events", { subscription: n });
  assert.equal(ha.comandos.at(-1).type, "unsubscribe_events");
  // a Etiqueta de encostar do CronologIA: quem lê é o Home Assistant
  await a.pede("subscribe_events", { event_type: "tag_scanned" });
  assert.equal(ha.comandos.at(-1).event_type, "tag_scanned");
  const m = a.id();
  for (const w of ha.ligadas) w.enviar(JSON.stringify({ id: m, type: "event", event: { event_type: "tag_scanned", data: { tag_id: "t7", device_id: "d1" }, context: { user_id: "la" } } }));
  await until(() => a.eventos(m).length === 1);
  assert.equal(a.eventos(m)[0].data.tag_id, "t7");
});

test("os aparelhos fora do ar não param o site, e voltam sozinhos", async (t) => {
  const { app, pedir: askFor, casa: home, ponte: bridge, ha } = await open(t, "site", true);
  const { id } = home.criar("lista", "Do site"), a = await app();
  assert.equal((await a.pede("get_states")).success, true);
  ha.mudo = true; // recebe e não responde: a queda vem com o pedido no meio
  const waits = a.pede("get_states");
  await until(() => ha.comandos.some((c) => c.type === "get_states" && c.mudo));
  for (const w of ha.ligadas) w.fechar();
  assert.deepEqual((await waits).result.map((e) => e.entity_id), [id, "person.site_01234567"]);
  assert.equal(bridge.fora, true);
  assert.equal((await a.pede(...service("light", "turn_on", "light.sala"))).success, false);
  assert.equal((await a.pede("todo/item/list", { entity_id: id })).success, true);
  const b = await app(); // quem liga agora nem tenta
  assert.equal((await b.pede("get_states")).result.length, 2);
  const url = bridge.ha;
  bridge.ha = "http://127.0.0.1:9";
  assert.deepEqual((await askFor("GET", "/states"))[1].map((e) => e.entity_id), [id, "person.site_01234567"]);
  bridge.ligar(url, TOKEN, "site");
  await until(() => a.fechou && b.fechou);
  assert.equal(bridge.fora, false);
});

test("um app que abre e fecha a ligação dele não é o Home Assistant fora do ar", async (t) => {
  const { app, ponte: bridge, registro: log, ha } = await open(t, "site", true);
  for (const waits of [0, 60]) {
    const a = await app(); // os apps em Python perguntam uma coisa e fecham, às vezes antes de o Home Assistant atender
    await new Promise((ok) => setTimeout(ok, waits));
    a.w.close();
    await until(() => a.fechou);
  }
  await until(() => !ha.ligadas.size);
  await new Promise((ok) => setTimeout(ok, 60));
  assert.deepEqual([bridge.fora, log], [false, []]);
});

test("antes de escolher a base, os apps esperam", async (t) => {
  const { app, pedir: askFor } = await open(t, "ha", false);
  assert.equal((await app()).fechou, true);
  assert.equal((await askFor("GET", "/states"))[0], 502);
});

test("os nomes das listas e das agendas", (t) => {
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), "casa-")), home = new Home(folder);
  t.after(() => (home.fechar(), fs.rmSync(folder, { recursive: true, force: true })));
  assert.deepEqual(["Pão & Cia", "Pão  Cia", "…"].map((n) => home.criar("lista", n).id), ["todo.site_pao_cia", "todo.site_pao_cia_2", "todo.site_lista"]);
  assert.throws(() => home.criar("lista", " "), /Escreva o nome/);
  assert.throws(() => home.criar("lista", "pão & cia"), /Já existe uma lista/);
  assert.throws(() => home.criar("casa", "X"), /Escolha/);
  home.criar("agenda", "Pão & Cia");
  assert.throws(() => home.apagar("todo.outra"), /não existe mais/);
  fs.writeFileSync(path.join(folder, "casa", "todo.site_pao_cia.json"), "{estragado");
  const another = new Home(folder);
  t.after(() => another.fechar());
  assert.throws(() => another.dentro("todo.site_pao_cia"), SyntaxError, "um arquivo estragado não vira uma lista vazia");
});

test("um nome comprido e uma descrição enorme não perdem o fim", () => {
  const list = new ItemList(), name = "comprar ".repeat(100).trim(), text = "linha ".repeat(5_000).trim();
  const uid = list.por({ item: name, description: text });
  assert.deepEqual([list.itens.find((x) => x.uid === uid).summary, list.itens.find((x) => x.uid === uid).description], [name, text]);
});

test("o país da casa: vem da cidade escolhida ou do campo, e os módulos recebem", (t) => {
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), "pais-")), c = { casa: new Home(folder, {}) }, l = c.casa.lugar;
  t.after(() => (c.casa.fechar(), fs.rmSync(folder, { recursive: true, force: true })));
  usePhoneCodes(JSON.parse(fs.readFileSync(new URL("../app/tables/phone-codes.json", import.meta.url), "utf8")).data);
  assert.deepEqual([c.casa.config().country, c.casa.config().language], ["BR", "pt-BR"], "sem ninguém dizer, o Brasil");
  l.salvar({ id: "zone.home", onde: "Lisboa", lat: 38.72, lon: -9.14, pais: "PT" });
  assert.deepEqual([c.casa.config().country, c.casa.config().language, l.publicItem().pais], ["PT", "pt-PT", "PT"]);
  l.salvar({ id: "zone.home", onde: "Lisboa", lat: 38.72, lon: -9.14, pais: "<b>" });
  assert.equal(c.casa.config().country, "PT", "o que não existe não muda");
  assert.ok(l.publicItem().paises.length > 200);
});
