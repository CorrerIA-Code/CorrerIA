// O sensor.memoria_agora no Home Assistant (rootfs/app/integrations/sensor.js): o bloco e a folha de agora, o próximo,
// e quando ele vai (ou não) para o Home Assistant. Uma casa inventada (Ana e Beto), um fetch de mentira.
import { test, afterEach } from "node:test";
import assert from "node:assert/strict";
import { Sensor } from "../rootfs/app/integrations/sensor.js";
import { home } from "./fixtures/home.mjs";
import { fakeLog, local } from "./_helpers.mjs";

function store(data = home()) {
  return { data, block: (id) => data.blocks.find((b) => b.id === id) || null, page: (id) => data.pages.find((p) => p.id === id) || null };
}

test("às 09:30: o Mercado, com a folha do horário das 09:00, desde 09:00; o próximo é o Inglês às 19:30", () => {
  const s = new Sensor({ store: store(), log: fakeLog() });
  assert.deepEqual(s.state(local(2026, 11, 8, 9, 30)), {
    state: "Mercado",
    attributes: {
      friendly_name: "MemorIA: agora",
      icon: "mdi:notebook-heart-outline",
      periodo: "Manhã",
      desde: "09:00",
      bloco_id: "mercado0001",
      pagina_id: "pg000000002",
      titulo: "Churrasco do Beto",
      texto: "Churrasco do Beto\n\nCarvão, sal grosso, linguiça e pão de alho.",
      proximo: "19:30 Inglês",
    },
  });
});

test("às 06:00 (a manhã do Mercado, sem folha com horário): a última folha, a mesma que o Agora abre, também com uma antiga mudada depois", () => {
  const data = home();
  data.pages.find((p) => p.id === "pg000000001").updated = local(2026, 11, 8, 5, 30).getTime();
  assert.equal(new Sensor({ store: store(data), log: fakeLog() }).state(local(2026, 11, 8, 6, 0)).attributes.pagina_id, "pg000000002");
  assert.equal(new ExtraSensors({ store: store(data), log: fakeLog() }).states(local(2026, 11, 8, 4, 0))["sensor.memoria_proximo"].attributes.titulo, "Churrasco do Beto");
  const a = new Sensor({ store: store(), log: fakeLog() }).state(local(2026, 11, 8, 6, 0));
  assert.equal(a.state, "Mercado");
  assert.equal(a.attributes.desde, "05:00");
  assert.equal(a.attributes.pagina_id, "pg000000002", "a do Churrasco (ontem) e não a Lista da semana (3 dias)");
  assert.equal(a.attributes.proximo, "09:00 Mercado");
});

test("a folha que começa em branco ou por uma foto: o título é a primeira linha escrita, e as marcas da foto e da cor não vão", () => {
  const data = home();
  data.pages.find((p) => p.id === "pg000000002").text = "\n[Foto ab12cd3h]\n{vermelho:Churrasco} do Beto\n\n**Carvão** e ++sal++. [Foto ef45gh6v]";
  const a = new Sensor({ store: store(data), log: fakeLog() }).state(local(2026, 11, 8, 9, 30)).attributes;
  assert.deepEqual([a.titulo, a.texto], ["Churrasco do Beto", "Churrasco do Beto\n\n**Carvão** e **sal**."]);
  const extra = new ExtraSensors({ store: store(data), log: fakeLog() }).states(local(2026, 11, 8, 8, 30));
  assert.equal(extra["sensor.memoria_proximo"].attributes.titulo, "Churrasco do Beto");
});

test("um bloco sem folhas: o nome dele, sem título nem texto; o nome comprido é cortado em 250", () => {
  const data = home();
  data.blocks.push({ id: "vazio000001", name: "R".repeat(300), color: "azul", periods: [], times: ["21:00"], order: 9, created: 1, updated: 1 });
  const a = new Sensor({ store: store(data), log: fakeLog() }).state(local(2026, 11, 8, 21, 30));
  assert.equal(a.state.length, 250);
  assert.deepEqual([a.attributes.bloco_id, a.attributes.pagina_id, a.attributes.titulo, a.attributes.texto], ["vazio000001", null, "", ""]);
  assert.equal(a.attributes.periodo, "Noite");
});

test("uma casa sem blocos que abrem sozinhos: Nenhum, sem desde nem próximo", () => {
  const data = home();
  data.blocks = [];
  const a = new Sensor({ store: store(data), log: fakeLog() }).state(local(2026, 11, 8, 14, 0));
  assert.equal(a.state, "Nenhum");
  assert.deepEqual([a.attributes.desde, a.attributes.bloco_id, a.attributes.pagina_id, a.attributes.proximo, a.attributes.periodo], [null, null, null, null, "Tarde"]);
});

const fetchBefore = globalThis.fetch;
afterEach(() => {
  globalThis.fetch = fetchBefore;
});

function fakeFetch(responses) {
  const requests = [];
  globalThis.fetch = async (url, op) => {
    requests.push({ url, op });
    const r = responses.shift() ?? 200;
    if (r instanceof Error) throw r;
    return { ok: r < 400, status: r };
  };
  return requests;
}

test("publicar: só com a opção ligada e com o token; vai para /states/sensor.memoria_agora com o token", async () => {
  const requests = fakeFetch([]);
  let isEnabled = false;
  const base = { store: store(), log: fakeLog(), restUrl: "http://ha.local/api", enabled: () => isEnabled };
  await new Sensor({ ...base, token: "tok" }).publish();
  isEnabled = true;
  await new Sensor({ ...base, token: "" }).publish();
  assert.equal(requests.length, 0);
  await new Sensor({ ...base, token: "tok" }).publish();
  assert.equal(requests.length, 1);
  assert.equal(requests[0].url, "http://ha.local/api/states/sensor.memoria_agora");
  assert.equal(requests[0].op.method, "POST");
  assert.equal(requests[0].op.headers.authorization, "Bearer tok");
  assert.ok(["Mercado", "Inglês", "Nenhum", "Reforma da cozinha", "Ideias soltas"].includes(JSON.parse(requests[0].op.body).state));
});

test("publicar: o mesmo estado não vai de novo antes de 10 minutos, a não ser à força; depois de 10 minutos, vai", async () => {
  const requests = fakeFetch([]);
  const s = new Sensor({ store: store(), log: fakeLog(), restUrl: "http://ha", token: "t", enabled: () => true });
  await s.publish();
  await s.publish();
  assert.equal(requests.length, 1);
  await s.publish(true);
  assert.equal(requests.length, 2);
  s.lastAt = Date.now() - 11 * 60 * 1000;
  await s.publish();
  assert.equal(requests.length, 3);
});

test("publicar: o Home Assistant fora do ar avisa uma vez só e, quando volta, diz que publicou de novo", async () => {
  const log = fakeLog();
  fakeFetch([500, new Error("ECONNREFUSED"), 200]);
  const s = new Sensor({ store: store(), log, restUrl: "http://ha", token: "t", enabled: () => true });
  await s.publish();
  await s.publish();
  assert.deepEqual(log.of("warn"), ["Não consegui publicar sensor.memoria_agora: HTTP 500"]);
  assert.equal(s.failures, 2);
  assert.equal(s.last, "", "nada guardado: tenta de novo na próxima");
  await s.publish();
  assert.deepEqual(log.of("info"), ["sensor.memoria_agora publicado de novo"]);
  assert.equal(s.failures, 0);
  assert.notEqual(s.last, "");
});

test("o relógio: a cada 30 s publica; uma mudança publica 2 s depois, uma vez só para várias seguidas", (t) => {
  t.mock.timers.enable({ apis: ["setInterval", "setTimeout"] });
  const s = new Sensor({ store: store(), log: fakeLog(), enabled: () => false });
  let times = 0;
  s.publish = () => times++;
  s.start();
  s.start(); // de novo: um relógio só
  t.mock.timers.tick(30000);
  assert.equal(times, 1);
  t.mock.timers.tick(30000);
  assert.equal(times, 2);
  clearInterval(s.timer);
  s.changed();
  t.mock.timers.tick(1500);
  s.changed();
  t.mock.timers.tick(1500);
  assert.equal(times, 2, "ainda esperando");
  t.mock.timers.tick(500);
  assert.equal(times, 3);
});

test("revisão: Criar sensores desligado tira o sensor.memoria_agora do Home Assistant; ligado de novo, vai já", async () => {
  const requests = fakeFetch([200, 200, 200, new Error("ECONNREFUSED")]);
  const s = new Sensor({ store: store(), log: fakeLog(), restUrl: "http://ha", token: "t", enabled: () => true });
  await s.publish();
  await s.remove();
  assert.deepEqual([requests[1].url, requests[1].op.method, requests[1].op.headers.authorization], ["http://ha/states/sensor.memoria_agora", "DELETE", "Bearer t"]);
  await s.publish();
  assert.equal(requests.length, 3, "o mesmo estado vai de novo depois de tirar (antes, esperava os 10 minutos)");
  await s.remove(); // fora do ar: sai no próximo reinício, sem derrubar nada
  assert.equal(requests.length, 4);
  await new Sensor({ store: store(), log: fakeLog(), restUrl: "http://ha", token: "", enabled: () => true }).remove();
  assert.equal(requests.length, 4, "sem o token, nada");
});

// O próximo (SE-ME1), os dias sem escrever (SE-ME2), o nome «MemorIA: …» (SE-VA3) e a volta depois do reinício do Home Assistant (SE-VA2)
import { ExtraSensors } from "../rootfs/app/integrations/sensor.js";

test("1.109.0: às 09:30, o próximo é o Inglês às 19:30 de hoje, com a hora certa para a automação", () => {
  const st = new ExtraSensors({ store: store(), log: fakeLog() }).states(local(2026, 11, 8, 9, 30));
  const p = st["sensor.memoria_proximo"];
  assert.equal(p.state, local(2026, 11, 8, 19, 30).toISOString());
  assert.deepEqual([p.attributes.friendly_name, p.attributes.device_class, p.attributes.bloco], ["MemorIA: próximo", "timestamp", "Inglês"]);
  assert.equal(typeof p.attributes.periodo, "string");
});

test("1.109.0: um horário só, aberto agora: o próximo é o mesmo, amanhã; sem nada com horário: desconhecido", () => {
  const data = home();
  data.blocks = [{ id: "diario00001", name: "Diário", color: "azul", periods: [], times: ["21:00"], order: 0, created: 1, updated: 1 }];
  data.pages = [{ id: "pg000000099", block: "diario00001", text: "Hoje foi bom\nmais", created: 1, updated: local(2026, 11, 1, 22, 0).getTime() }];
  const st = new ExtraSensors({ store: store(data), log: fakeLog() }).states(local(2026, 11, 8, 21, 30));
  assert.equal(st["sensor.memoria_proximo"].state, local(2026, 11, 9, 21, 0).toISOString());
  assert.deepEqual([st["sensor.memoria_proximo"].attributes.bloco, st["sensor.memoria_proximo"].attributes.titulo], ["Diário", "Hoje foi bom"]);
  // a última folha em 01/11; dia 08: 7 dias sem escrever
  const d = st["sensor.memoria_dias_sem_escrever"];
  assert.deepEqual([d.state, d.attributes.ultima, d.attributes.unit_of_measurement, d.attributes.device_class, d.attributes.state_class], [7, "2026-11-01", "d", "duration", "measurement"]);
  assert.equal(d.attributes.friendly_name, "MemorIA: dias sem escrever");
  data.blocks = [];
  data.pages = [];
  const empty = new ExtraSensors({ store: store(data), log: fakeLog() }).states(local(2026, 11, 8, 21, 30));
  assert.deepEqual([empty["sensor.memoria_proximo"].state, empty["sensor.memoria_proximo"].attributes.bloco, empty["sensor.memoria_dias_sem_escrever"].state], ["unknown", null, "unknown"]);
});

test("um horário só, aberto desde ontem: até a hora chegar, o próximo é hoje; na hora, passa para amanhã", () => {
  const data = home();
  data.blocks = [{ id: "diario00001", name: "Diário", color: "azul", periods: [], times: ["21:00"], order: 0, created: 1, updated: 1 }];
  data.pages = [];
  const next = (h, m) => new ExtraSensors({ store: store(data), log: fakeLog() }).states(local(2026, 12, 31, h, m))["sensor.memoria_proximo"].state;
  const at = local(2026, 12, 31, 21, 0).toISOString();
  assert.deepEqual([next(0, 0), next(10, 0), next(20, 59)], [at, at, at]);
  assert.equal(next(21, 0), local(2027, 1, 1, 21, 0).toISOString());
});

test("1.109.0: os dois vão com o sensor.memoria_agora e saem com ele; o mesmo estado não vai de novo antes de 10 minutos", async () => {
  const requests = fakeFetch([]);
  const base = { store: store(), log: fakeLog(), restUrl: "http://ha", token: "t", enabled: () => true };
  const s = new Sensor({ ...base, outros: new ExtraSensors(base) });
  await s.publish();
  assert.deepEqual(requests.map((p) => p.url.split("/states/")[1]), ["sensor.memoria_proximo", "sensor.memoria_dias_sem_escrever", "sensor.memoria_agora"]);
  await s.publish();
  assert.equal(requests.length, 3, "nada mudou");
  await s.remove();
  assert.deepEqual(requests.slice(3).map((p) => [p.op.method, p.url.split("/states/")[1]]), [["DELETE", "sensor.memoria_proximo"], ["DELETE", "sensor.memoria_dias_sem_escrever"], ["DELETE", "sensor.memoria_agora"]]);
  const off = new ExtraSensors({ ...base, enabled: () => false });
  await off.publish();
  assert.equal(requests.length, 6, "Criar sensores desligado: nada");
});

test("1.109.0: fora do ar, avisa uma vez e tenta de novo; sem o token, nada", async () => {
  const log = fakeLog();
  fakeFetch([500, 500, 200, 200]);
  const m = new ExtraSensors({ store: store(), log, restUrl: "http://ha", token: "t", enabled: () => true });
  await m.publish();
  assert.deepEqual(log.of("warn"), ["Não consegui publicar sensor.memoria_proximo: HTTP 500"]);
  assert.deepEqual(m.last, {});
  await m.publish();
  assert.equal(Object.keys(m.last).length, 2);
  fakeFetch([new Error("ECONNREFUSED"), 200]);
  await m.remove(); // fora do ar: o de proximo falha, o outro sai; nada derruba
  assert.deepEqual(m.last, {});
  const requests = fakeFetch([]);
  await new ExtraSensors({ store: store(), log, restUrl: "http://ha", token: "", enabled: () => true }).publish();
  await new ExtraSensors({ store: store(), log, restUrl: "http://ha", token: "", enabled: () => true }).remove();
  assert.equal(requests.length, 0);
});

test("1.109.0: check: o sensor.memoria_agora sumido (o Home Assistant reiniciou) manda todos de novo; lá, fora do ar ou nada mandado: nada", async () => {
  const base = { store: store(), log: fakeLog(), restUrl: "http://ha", token: "t", enabled: () => true };
  const s = new Sensor({ ...base, outros: new ExtraSensors(base) });
  let requests = fakeFetch([]);
  assert.equal(await s.check(), false, "nada mandado ainda");
  assert.equal(requests.length, 0);
  await s.publish();
  requests = fakeFetch([200]);
  assert.equal(await s.check(), false);
  assert.deepEqual([requests.length, requests[0].url, requests[0].op.method], [1, "http://ha/states/sensor.memoria_agora", undefined]);
  fakeFetch([new Error("ECONNREFUSED")]);
  assert.equal(await s.check(), false, "fora do ar: a volta seguinte vê");
  requests = fakeFetch([404]);
  assert.equal(await s.check(), true);
  assert.deepEqual(requests.map((p) => p.url.split("/states/")[1]), ["sensor.memoria_agora", "sensor.memoria_proximo", "sensor.memoria_dias_sem_escrever", "sensor.memoria_agora"]);
  assert.equal(await new Sensor({ ...base, enabled: () => false }).check(), false);
});
