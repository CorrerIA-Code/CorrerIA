// O que o aplicativo do Android conta: os sensores que os apps leem, quem saiu do site e o que chega errado.
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { test } from "node:test";
import { Aparelhos, SEM_APARELHO, SHARE } from "../app/lib/device.js";
import { montar } from "../app/lib/apps.js";
import { Avisos } from "../app/lib/notices.js";
import { Casa } from "../app/lib/house.js";
import { Ponte } from "../app/lib/bridge.js";
import { TOKEN, ligarHA } from "./_ha.mjs";
import { navegador } from "./_push.mjs";

const CHAVE = "chave-de-teste-com-mais-de-24", ANA = { id: "s-ana", login: "u-ana", nome: "Ana" }, BETO = { id: "s-beto", login: "u-beto", nome: "Beto" };
const MARCA = "celular-da-ana-0001", OUTRA = "celular-do-beto-0001", TUDO = ["posicao", "bateria", "despertador", "saude", "compras", "apps"];
const ate = async (f, ms = 4000) => {
  for (const fim = Date.now() + ms; !f(); await new Promise((ok) => setTimeout(ok, 5))) if (Date.now() > fim) throw new Error(`não chegou: ${f}`);
};

/** base: "site", "ha" ou "aparelhos" (a base no site, com o Home Assistant só para os aparelhos). A casa do site com a Ana e o Beto, a ponte na frente, o que vai ao places.js anotado e um app ligado nela. */
async function abrir(t, base = "site") {
  const pasta = fs.mkdtempSync(path.join(os.tmpdir(), "aparelho-")), ha = base === "site" ? null : await ligarHA(), relogio = { agora: Date.now() };
  const pessoas = { d: { sessoes: [{ id: "s-ana", login: "u-ana" }, { id: "s-beto", login: "u-beto" }] }, doLogin: () => true };
  const gente = base === "ha" ? [] : [{ id: "u-ana", nome: "Ana", admin: true }, { id: "u-beto", nome: "Beto", admin: false }];
  const casa = new Casa(pasta, { modo: () => ponte.modo(), gente: () => gente }), lugar = { veio: [], foi: [] };
  const { posicao, esquecer } = casa.lugar;
  Object.assign(casa.lugar, { posicao: (p) => (lugar.veio.push(p), posicao.call(casa.lugar, p)), esquecer: (id) => (lugar.foi.push(id), esquecer.call(casa.lugar, id)) });
  casa.avisos = new Avisos(pasta, { pessoas, isPushService: (host) => host === "fcm.googleapis.com", mudou: () => casa.mudouGente(), emitir: (...x) => casa.emitir(...x), agora: () => relogio.agora, log() {} });
  const novo = () => (casa.aparelho = new Aparelhos(pasta, { pessoas, casa, agora: () => relogio.agora }));
  novo();
  casa.avisos.idDe = (s) => casa.aparelho.idDe(s);
  const ponte = new Ponte({ ha: ha ? ha.url : "", token: TOKEN, base: base === "ha" ? "ha" : "site", chave: CHAVE, apps: montar({ segredo: "s" }), casa, log() {} });
  await new Promise((ok) => ponte.servidor.listen(0, "127.0.0.1", ok));
  const onde = `127.0.0.1:${ponte.servidor.address().port}`;
  t.after(() => {
    casa.fechar();
    ponte.ligar("", "");
    ponte.servidor.close();
    ponte.servidor.closeAllConnections();
    if (ha) ha.fechar();
    fs.rmSync(pasta, { recursive: true, force: true });
  });
  const pedir = async (caminho) => {
    const r = await fetch(`http://${onde}/core/api${caminho}`, { headers: { authorization: `Bearer ${CHAVE}` } });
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
  const conta = (quem, d) => casa.aparelho.contou(quem, { marca: quem === BETO ? OUTRA : MARCA, ...d });
  const estado = (fim, quem = ANA) => casa.estado(`sensor.site_${casa.aparelho.idDe(quem.id)}_${fim}`);
  const eventos = (id) => veio.filter((x) => x.type === "event" && (!id || x.id === id)).map((x) => x.event);
  return { pasta, pessoas, casa, ponte, ha, relogio, lugar, novo, pedir, pede, conta, estado, eventos };
}

test("os sensores do celular são os do aplicativo do Home Assistant", async (t) => {
  const c = await abrir(t), agora = c.relogio.agora, amanha = agora + 10 * 3600000;
  await c.pede("subscribe_events", { event_type: "state_changed" });
  const r = c.conta(ANA, {
    conta: TUDO, bateria: { nivel: 81.4, estado: "charging" }, despertador: { em: amanha, app: "com.exemplo.relogio" }, posicao: { lat: -10.5, lon: -20.25, precisao: 12, em: agora },
    saude: { peso: { v: 70.5004, em: agora - 60000 }, pressao: { v: 120, w: 80, em: agora - 50000 }, temperatura: { v: 36.6, em: agora - 40000 } },
    avisos: [{ pacote: "com.exemplo.banco", titulo: "Compra aprovada", texto: "Compra de R$ 25,00 na Padaria Exemplo", em: agora - 2000 }, { pacote: "com.exemplo.banco", titulo: "Compra aprovada", texto: "Compra de R$ 9,00 na Banca Exemplo", em: agora - 1000 }],
    apps: [{ pacote: "com.exemplo.jogo", nome: "Jogo", em: agora - 3000 }, { pacote: "com.exemplo.mapa", nome: "Mapa", em: agora - 500 }],
  });
  assert.deepEqual(r, { id: r.id, avisos: false });
  assert.match(r.id, /^[0-9a-f]{8}$/);
  assert.equal(c.estado("battery_level").state, "81");
  assert.equal(c.estado("battery_state").state, "charging");
  assert.equal(c.estado("next_alarm").state, new Date(amanha).toISOString());
  assert.deepEqual([c.estado("weight").state, c.estado("weight").attributes.unit_of_measurement, c.estado("weight").attributes.date], ["70.5", "kg", new Date(agora - 60000).toISOString()]);
  assert.deepEqual([c.estado("systolic_blood_pressure").state, c.estado("diastolic_blood_pressure").state], ["120", "80"]);
  assert.equal(c.estado("systolic_blood_pressure").attributes.date, c.estado("diastolic_blood_pressure").attributes.date);
  assert.deepEqual([c.estado("body_temperature").state, c.estado("body_temperature").attributes.unit_of_measurement], ["36.6", "°C"]);
  const banco = c.estado("last_notification");
  assert.deepEqual([banco.state, banco.attributes["android.title"], banco.attributes.package, banco.attributes.post_time], ["Compra de R$ 9,00 na Banca Exemplo", "Compra aprovada", "com.exemplo.banco", agora - 1000]);
  assert.deepEqual([c.estado("last_used_app").state, c.estado("last_used_app").attributes.Label], ["com.exemplo.mapa", "Mapa"]);
  assert.deepEqual(c.lugar.veio, [{ id: r.id, login: "u-ana", lat: -10.5, lon: -20.25, precisao: 12, em: agora }]);

  // o que os apps perguntam: os estados, o registro dos sensores e o dos aparelhos, e a pessoa com o rastreador
  const todos = (await c.pede("get_states")).result, pessoa = todos.find((e) => e.attributes.user_id === "u-ana");
  assert.deepEqual(pessoa.attributes.device_trackers, [`device_tracker.site_${r.id}`]);
  assert.equal(todos.filter((e) => e.entity_id.startsWith(`sensor.site_${r.id}_`)).length, 9);
  const reg = (await c.pede("config/entity_registry/list")).result.filter((x) => x.platform === "mobile_app"), dono = `site_${r.id}`;
  assert.deepEqual(new Set(reg.map((x) => x.device_id)), new Set([dono]));
  assert.ok(reg.some((x) => x.entity_id === `device_tracker.${dono}`));
  for (const fim of ["_health_connect_weight", "_health_connect_systolic_blood_pressure", "_health_connect_diastolic_blood_pressure", "_health_connect_body_temperature", "_last_notification"]) assert.ok(reg.some((x) => x.unique_id.endsWith(fim)), fim);
  assert.ok((await c.pede("config/entity_registry/list_for_display")).result.entities.some((x) => x.ei === `sensor.${dono}_next_alarm` && x.di === dono));
  assert.equal((await c.pede("config/entity_registry/get_entries", { entity_ids: [`device_tracker.${dono}`] })).result[`device_tracker.${dono}`].device_id, dono);
  const [ap] = (await c.pede("config/device_registry/list")).result;
  assert.deepEqual([ap.id, ap.name, ap.name_by_user], [dono, `Site ${r.id}`, "Celular de Ana"]);
  assert.deepEqual((await c.pedir(`/states/sensor.${dono}_battery_level`))[1].state, "81");

  // cada aviso do banco é um evento, na ordem; o texto dele não vai para o arquivo
  const bancos = c.eventos().filter((e) => e.data.entity_id.endsWith("_last_notification") && e.data.new_state).map((e) => e.data.new_state.attributes.post_time);
  assert.deepEqual(bancos, [agora - 2000, agora - 1000]);
  const disco = fs.readFileSync(path.join(c.pasta, "aparelhos.json"), "utf8");
  for (const x of ["Padaria", "Banca", "-10.5", "-20.25"]) assert.ok(!disco.includes(x), x);

  // depois de reiniciar o site, continua tudo, menos o texto do banco
  c.novo();
  assert.equal(c.estado("battery_level").state, "81");
  assert.equal(c.estado("last_notification").state, "unknown");
});

test("o que não mudou não vira evento, e sem despertador o estado diz", async (t) => {
  const c = await abrir(t);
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
  const c = await abrir(t), agora = c.relogio.agora;
  await c.pede("subscribe_events");
  const { id } = c.conta(ANA, { conta: TUDO, bateria: { nivel: 50, estado: "full" }, posicao: { lat: 1, lon: 2, em: agora }, apps: [{ pacote: "com.exemplo.jogo", nome: "Jogo", em: agora }], avisos: [{ pacote: "com.exemplo.banco", texto: "Compra", em: agora }] });
  assert.equal(c.lugar.veio[0].precisao, 0);
  assert.equal(c.conta(ANA, { conta: ["bateria"], posicao: { lat: 1, lon: 2, em: agora }, despertador: { em: agora + 1000 }, saude: { peso: { v: 70, em: agora } }, avisos: [{ pacote: "com.exemplo.banco", texto: "x", em: agora }], apps: [{ pacote: "com.exemplo.jogo", em: agora }] }).id, id);
  assert.deepEqual([c.lugar.veio.length, c.lugar.foi], [1, [id]], "o que está desligado não entra, e a posição é esquecida");
  assert.deepEqual(c.casa.aparelho.estados().map((e) => e.entity_id), [`sensor.site_${id}_battery_level`, `sensor.site_${id}_battery_state`]);
  // ligou de novo: começa sem o que havia antes
  c.conta(ANA, { conta: ["bateria", "apps", "compras"] });
  assert.deepEqual([c.estado("last_used_app").state, c.estado("last_notification").state], ["unknown", "unknown"]);
  assert.deepEqual(c.casa.aparelho.historico(`sensor.site_${id}_last_used_app`, "", ""), []);
  c.conta(ANA, { conta: [] });
  assert.deepEqual([c.casa.aparelho.vivos(), c.casa.aparelho.registro(""), c.casa.aparelho.dispositivos(), [...c.casa.rastreadores()]], [[], [], [], []]);
  await c.pede("get_config");
  const v = c.eventos(), tirados = v.filter((e) => e.event_type === "entity_registry_updated" && e.data.action === "remove").map((e) => e.data.entity_id);
  assert.ok(tirados.includes(`sensor.site_${id}_battery_level`) && tirados.includes(`sensor.site_${id}_last_used_app`));
  assert.ok(v.some((e) => e.event_type === "state_changed" && e.data.entity_id === `sensor.site_${id}_battery_level` && !e.data.new_state));
  const dela = v.filter((e) => e.event_type === "state_changed" && e.data.new_state && e.data.new_state.attributes.user_id === "u-ana").map((e) => (e.data.new_state.attributes.device_trackers || []).length);
  assert.deepEqual([dela[0], dela.at(-1)], [1, 0], "a pessoa ganhou o rastreador e ficou sem ele");
});

test("quem sai do site não conta mais nada, e entrando de novo volta com o mesmo nome", async (t) => {
  const c = await abrir(t), { id } = c.conta(ANA, { conta: ["posicao", "compras"], avisos: [{ pacote: "com.exemplo.banco", texto: "Compra", em: c.relogio.agora }] });
  assert.equal(c.casa.aparelho.idDe("s-ana"), id);
  c.casa.aparelho.conferir();
  assert.deepEqual(c.lugar.foi, []);
  c.pessoas.d.sessoes = c.pessoas.d.sessoes.filter((s) => s.id !== "s-ana");
  assert.deepEqual([c.casa.aparelho.estado(`sensor.site_${id}_last_notification`), c.casa.aparelho.idDe("s-ana")], [null, ""]);
  c.casa.aparelho.conferir();
  c.casa.aparelho.conferir();
  assert.deepEqual(c.lugar.foi, [id]);
  c.pessoas.d.sessoes.push({ id: "s-ana-2", login: "u-ana" });
  assert.equal(c.conta({ ...ANA, id: "s-ana-2" }, { conta: ["compras"] }).id, id);
  assert.equal(c.estado("last_notification", { id: "s-ana-2" }).state, "unknown", "o aviso de antes não volta");
  // o celular passou para o Beto: a Ana não fica com ele
  const dele = c.casa.aparelho.contou(BETO, { marca: MARCA, conta: ["bateria"] });
  assert.notEqual(dele.id, id);
  assert.deepEqual([...c.casa.rastreadores()], [["u-beto", [`device_tracker.site_${dele.id}`]]]);
  // e quem não volta em 90 dias sai do arquivo
  c.pessoas.d.sessoes = [{ id: "s-ana", login: "u-ana" }];
  c.relogio.agora += 91 * 86400000;
  c.conta(ANA, { conta: ["bateria"] });
  assert.deepEqual(c.casa.aparelho.d.map((a) => a.login), ["u-ana"]);
});

test("o aparelho é o mesmo dos avisos, ligado antes ou depois", async (t) => {
  const c = await abrir(t), chave = (n) => navegador("https://fcm.googleapis.com/fcm/send", n).assinatura;
  const { id } = c.conta(ANA, { conta: ["bateria"] });
  c.casa.avisos.ligar(ANA, chave("ana"));
  assert.equal(c.casa.avisos.daSessao("s-ana").id, id);
  assert.deepEqual(c.conta(ANA, { conta: ["bateria"] }), { id, avisos: true });
  assert.deepEqual(c.casa.rastreadores().get("u-ana"), [`device_tracker.site_${id}`], "uma vez só");
  c.casa.avisos.ligar(BETO, chave("beto"));
  const dele = c.casa.avisos.daSessao("s-beto").id;
  assert.deepEqual(c.conta(BETO, { conta: ["bateria"], bateria: { nivel: 10, estado: "discharging" } }), { id: dele, avisos: true });
  c.casa.avisos.desligar("s-beto");
  assert.deepEqual(c.casa.rastreadores().get("u-beto"), [`device_tracker.site_${dele}`], "sem os avisos, o que o celular conta continua valendo");
  c.casa.avisos.ligar(BETO, chave("beto-2"));
  assert.equal(c.casa.avisos.daSessao("s-beto").id, dele);
});

test("o que chega errado fica de fora", async (t) => {
  const c = await abrir(t), agora = c.relogio.agora;
  for (const marca of [undefined, "", "curta", "x".repeat(65), "com espaço no meio dela"]) assert.throws(() => c.casa.aparelho.contou(ANA, { marca, conta: ["bateria"] }), /não disse quem é/);
  c.conta({ ...ANA, nome: "" }, { conta: "bateria" });
  assert.deepEqual(c.casa.aparelho.vivos(), []);
  c.conta({ ...ANA, nome: "" }, {
    conta: [...TUDO, "senhas", "__proto__"], bateria: { nivel: "81" }, despertador: [1], posicao: { lat: 91, lon: 0, em: agora }, saude: { peso: { v: 0, em: agora }, pressao: { v: 120, em: agora }, temperatura: { v: 36, em: agora + 86400000 } },
    avisos: [null, "x", { pacote: "sem ponto", texto: "x", em: agora }, { pacote: "com.exemplo.banco", texto: "x" }, { pacote: "com.exemplo.banco", em: agora }], apps: [{ pacote: "<b>", em: agora }, { pacote: "com.exemplo.jogo", em: "ontem" }],
  });
  assert.ok(c.casa.aparelho.estados().every((e) => e.state === "unknown"));
  assert.deepEqual([c.casa.aparelho.vivos()[0].conta, c.casa.aparelho.vivos()[0].nome, c.lugar.veio], [TUDO, "alguém da casa", []]);
  for (const posicao of [null, { lat: 1 }, { lat: 1, lon: 2 }, { lat: 0, lon: 0, em: agora }, { lat: 1, lon: 200, em: agora }, { lat: 1, lon: 2, em: agora + 3600000 }]) c.conta(ANA, { conta: ["posicao"], posicao });
  assert.deepEqual(c.lugar.veio, []);
  c.conta(ANA, { conta: [] });
  // o aviso só com o título também vale
  c.conta(ANA, { conta: ["compras"], avisos: [{ pacote: "com.exemplo.banco", titulo: "Compra de R$ 5,00", em: agora }] });
  assert.deepEqual([c.estado("last_notification").state, c.estado("last_notification").attributes["android.title"]], ["unknown", "Compra de R$ 5,00"]);
});

test("os apps usados têm 10 dias de histórico, para o InventarIA", async (t) => {
  const c = await abrir(t), agora = c.relogio.agora, H = 3600000, uso = (nome, em) => ({ pacote: `com.exemplo.${nome}`, nome, em });
  const { id } = c.conta(ANA, { conta: ["apps", "bateria"], bateria: { nivel: 50, estado: "full" }, apps: [uso("velho", agora - 11 * 24 * H), uso("mapa", agora - 2 * H), uso("jogo", agora - 5 * H)] });
  c.conta(ANA, { conta: ["apps", "bateria"], apps: [uso("jogo", agora - 5 * H), uso("banco", agora - H)] });
  const pedir = async (fim, desde, ate_ = "") => (await c.pedir(`/history/period/${encodeURIComponent(new Date(desde).toISOString())}?filter_entity_id=sensor.site_${id}_${fim}&minimal_response${ate_ && `&end_time=${encodeURIComponent(new Date(ate_).toISOString())}`}`))[1];
  assert.deepEqual((await pedir("last_used_app", agora - 20 * 24 * H))[0].map((e) => [e.state, e.attributes.Label, e.last_changed]), [["jogo", 5], ["mapa", 2], ["banco", 1]].map(([n, h]) => [`com.exemplo.${n}`, n, new Date(agora - h * H).toISOString()]));
  assert.deepEqual((await pedir("last_used_app", agora - 3 * H, agora - 1.5 * H))[0].map((e) => e.state), ["com.exemplo.mapa"]);
  assert.deepEqual(await pedir("last_used_app", agora - 1000), []);
  assert.deepEqual((await pedir("battery_level", agora - H))[0].map((e) => e.state), ["50"]);
  assert.deepEqual(await pedir("next_alarm", agora - H), []);
  assert.deepEqual(c.casa.aparelho.historico("sensor.outro", "", ""), []);
});

test("o GerencIA acompanha o aviso do banco sem o Home Assistant", async (t) => {
  const c = await abrir(t), { id } = c.conta(ANA, { conta: ["compras"] }), ent = `sensor.site_${id}_last_notification`;
  const gatilho = (entity_id, platform = "state") => c.pede("subscribe_trigger", { trigger: { platform, entity_id } }), r = await gatilho([ent]);
  assert.equal(r.success, true);
  assert.equal((await gatilho("sensor.outro")).error.code, "unknown_command");
  assert.equal((await gatilho([])).error.code, "unknown_command");
  assert.equal((await gatilho(ent, "sun")).error.code, "unknown_command");
  c.conta(ANA, { conta: ["compras", "bateria"], bateria: { nivel: 3, estado: "discharging" }, avisos: [{ pacote: "com.exemplo.banco", texto: "Compra de R$ 25,00", em: c.relogio.agora - 5 }] });
  c.conta(ANA, { conta: ["compras"], avisos: [{ pacote: "com.exemplo.banco", texto: "De novo, sem saber se chegou", em: c.relogio.agora - 5 }] });
  await c.pede("get_config");
  const [e, ...mais] = c.eventos(r.id);
  assert.deepEqual([e.variables.trigger.platform, e.variables.trigger.entity_id, e.variables.trigger.from_state.state, e.variables.trigger.to_state.attributes["android.text"], mais], ["state", ent, "unknown", "Compra de R$ 25,00", []]);
  assert.equal((await c.pede("unsubscribe_events", { subscription: r.id })).success, true);
  c.conta(ANA, { conta: ["compras"], avisos: [{ pacote: "com.exemplo.banco", texto: "Compra de R$ 26,00", em: c.relogio.agora }] });
  c.conta(ANA, { conta: [] });
  await c.pede("get_config");
  assert.equal(c.eventos(r.id).length, 1);
});

for (const base of ["ha", "aparelhos"])
  test(`com o Home Assistant (${base}), o celular do site aparece junto com os dele`, async (t) => {
    const c = await abrir(t, base), { id } = c.conta(ANA, { conta: ["bateria", "compras"], bateria: { nivel: 42, estado: "discharging" } }), ent = `sensor.site_${id}_last_notification`;
    await ate(() => c.ha.ligadas.size);
    assert.equal((await c.pedir(`/states/sensor.site_${id}_battery_level`))[1].state, "42");
    assert.ok((await c.pedir("/states"))[1].some((e) => e.entity_id === `sensor.site_${id}_battery_level`));
    assert.ok((await c.pede("get_states")).result.some((e) => e.entity_id === ent));
    assert.ok((await c.pede("config/device_registry/list")).result.some((d) => d.id === `site_${id}`));
    const r = await c.pede("subscribe_trigger", { trigger: { platform: "state", entity_id: [ent] } });
    assert.equal(r.success, true);
    assert.ok(!c.ha.comandos.some((x) => x.type === "subscribe_trigger"), "o que é daqui não vai ao Home Assistant");
    const juntos = await c.pede("subscribe_trigger", { trigger: { platform: "state", entity_id: [ent, "sensor.do_ha"] } });
    assert.ok(c.ha.comandos.some((x) => x.type === "subscribe_trigger"), "o que tem um de lá vai também");
    c.conta(ANA, { conta: ["compras"], avisos: [{ pacote: "com.exemplo.banco", texto: "Compra", em: c.relogio.agora }] });
    await c.pede("ping");
    assert.deepEqual([c.eventos(r.id).length, c.eventos(juntos.id).length], [1, 1]);
    assert.equal((await c.pede("unsubscribe_events", { subscription: r.id })).success, true);
  });

for (const base of ["site", "ha", "aparelhos"])
  test(`tudo o que o celular conta chega aos apps, com os avisos e a resposta deles (${base})`, async (t) => {
    const c = await abrir(t, base), agora = c.relogio.agora;
    if (base !== "site") await ate(() => c.ha.ligadas.size);
    for (const event_type of ["mobile_app_notification_action", SHARE]) assert.equal((await c.pede("subscribe_events", { event_type })).success, true);
    const { id } = c.conta(ANA, { conta: TUDO, bateria: { nivel: 42, estado: "charging" }, despertador: { em: agora + 3600000, app: "com.exemplo.relogio" }, posicao: { lat: 10.5, lon: 20.5, precisao: 12, em: agora },
      saude: { peso: { v: 70.5, em: agora }, pressao: { v: 120, w: 80, em: agora }, temperatura: { v: 36.6, em: agora } }, avisos: [{ pacote: "com.exemplo.banco", texto: "Compra de R$ 25,00", em: agora }], apps: [{ pacote: "com.exemplo.jogo", nome: "Jogo", em: agora }] });
    const estados = (await c.pede("get_states")).result, vale = (fim) => estados.find((e) => e.entity_id === `sensor.site_${id}_${fim}`).state;
    assert.deepEqual(["battery_level", "battery_state", "next_alarm", "weight", "systolic_blood_pressure", "diastolic_blood_pressure", "body_temperature", "last_notification", "last_used_app"].map(vale),
      ["42", "charging", new Date(agora + 3600000).toISOString(), "70.5", "120", "80", "36.6", "Compra de R$ 25,00", "com.exemplo.jogo"]);
    // com a base no Home Assistant, é ele que diz onde cada um está: a posição nem é guardada
    assert.deepEqual(c.lugar.veio, base === "ha" ? [] : [{ id, login: "u-ana", lat: 10.5, lon: 20.5, precisao: 12, em: agora }]);
    // na pessoa e no registro, que é por onde o GerencIA, o CronologIA e o InventarIA acham de quem é o celular
    assert.deepEqual(estados.find((e) => e.attributes.user_id === "u-ana").attributes.device_trackers, [`device_tracker.site_${id}`]);
    const registro = (await c.pede("config/entity_registry/list")).result.filter((e) => e.device_id === `site_${id}`);
    assert.ok(["last_notification", "health_connect_weight", "last_used_app"].every((fim) => registro.some((e) => e.platform === "mobile_app" && e.unique_id.endsWith(fim))));
    // o aviso de um app e a resposta do botão
    c.casa.avisos.ligar(ANA, navegador("https://fcm.googleapis.com/fcm/send", "ana").assinatura);
    assert.ok((await c.pede("get_services")).result.notify[`mobile_app_site_${id}`], "o mesmo aparelho recebe os avisos");
    c.casa.emitir("mobile_app_notification_action", { action: "TOMEI", tag: "r1" }, "u-ana");
    c.casa.aparelho.mandou(ANA, { url: "https://exemplo.com/receita" });
    await c.pede("get_states");
    assert.deepEqual(c.eventos().map((e) => [e.event_type, e.context.user_id]), [["mobile_app_notification_action", "u-ana"], [SHARE, "u-ana"]]);
  });

test("o que a pessoa compartilha chega ao CorrerIA", async (t) => {
  const c = await abrir(t), r = await c.pede("subscribe_events", { event_type: SHARE });
  assert.deepEqual(c.casa.aparelho.mandou(ANA, { url: "https://exemplo.com/receita", texto: "Bolo\n de milho\u0000", titulo: "Receita" }), { avisos: false });
  c.casa.avisos.ligar(BETO, navegador("https://fcm.googleapis.com/fcm/send", "beto").assinatura);
  assert.deepEqual(c.casa.aparelho.mandou(BETO, { texto: "leite" }), { avisos: true });
  await c.pede("get_config");
  assert.deepEqual(c.eventos(r.id).map((e) => [e.data, e.context.user_id]), [[{ url: "https://exemplo.com/receita", text: "Bolo\n de milho", subject: "Receita" }, "u-ana"], [{ text: "leite" }, "u-beto"]]);
  for (const d of [{}, { texto: "  " }, { url: null }]) assert.throws(() => c.casa.aparelho.mandou(ANA, d), /Não veio nada/);
});

test("sem o aplicativo, nada muda", () => {
  assert.deepEqual([SEM_APARELHO.rastreadores().size, SEM_APARELHO.estado("sensor.x"), SEM_APARELHO.estados(), SEM_APARELHO.registro(), SEM_APARELHO.dispositivos(), SEM_APARELHO.historico(), SEM_APARELHO.idDe(), SEM_APARELHO.conferir()], [0, null, [], [], [], [], "", undefined]);
});
