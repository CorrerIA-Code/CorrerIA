// A previsão do tempo, o lugar da casa e quem está em cada um, com a base no site: os três serviços e as posições são de mentira.
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { test } from "node:test";
import { build } from "../app/lib/apps.js";
import { Home } from "../app/lib/house.js";
import { Place, TIME, ofText, metersOf, point } from "../app/lib/places.js";
import { Bridge } from "../app/lib/bridge.js";
import { fromWMO, fromOpenWeather, readWeather, readAddresses } from "../app/lib/weather.js";
import { fromWeatherApi } from "../app/lib/outside-lists.js";
import { KEY, enableWeather } from "./_weather.mjs";

process.env.TZ = "America/Sao_Paulo";
const NOW = Date.parse("2027-01-10T15:20:00Z"), MINUTE = 60000; // 12:20 na casa
const CAMPINAS = { lat: -22.90556, lon: -47.06083 }, ANA = { id: "u-ana", nome: "Ana" }, BETO = { id: "u-beto", nome: "Beto" };
const newFolder = (t) => {
  const p = fs.mkdtempSync(path.join(os.tmpdir(), "lugar-"));
  t.after(() => fs.rmSync(p, { recursive: true, force: true }));
  return p;
};

async function open(t, more = {}) {
  const c = { hora: NOW, pasta: newFolder(t), registro: [], mudou: [], gente: [ANA, BETO] }, duration = await enableWeather({ agora: () => c.hora });
  c.tempo = duration;
  c.novo = () => {
    const l = new Place(c.pasta, { gente: () => c.gente, tudo: () => l.estados(), mudou: (...x) => c.mudou.push(x), bases: duration.bases, cidades: duration.url, agora: () => c.hora, log: (x) => c.registro.push(x), ...more });
    t.after(() => l.fechar());
    return l;
  };
  c.lugar = c.novo();
  t.after(() => duration.fechar());
  c.estado = (id) => c.lugar.estados().find((e) => e.entity_id === id);
  return c;
}

test("sem o lugar da casa, nenhum pedido sai e os apps não veem previsão", async (t) => {
  const c = await open(t);
  await c.lugar.minute();
  assert.deepEqual([c.lugar.estados(), c.tempo.pedidos, c.lugar.forecast("daily")], [[], [], []]);
  assert.equal(c.lugar.publicItem().tempo.fonte, "open-meteo");
});

test("Open-Meteo: o agora, por hora e por dia, nas palavras do Home Assistant", async (t) => {
  const c = await open(t);
  c.lugar.salvar({ id: "zone.home", onde: "Campinas, São Paulo", ...CAMPINAS });
  assert.equal(c.estado(TIME).state, "unavailable", "ainda buscando");
  await c.lugar.lendo;
  assert.deepEqual([c.tempo.pedidos.length, c.tempo.pedidos[0].q.latitude, c.tempo.pedidos[0].q.longitude], [1, "-22.91", "-47.06"], "a posição sai arredondada");
  const e = c.estado(TIME), a = e.attributes;
  assert.deepEqual([e.state, a.temperature, a.apparent_temperature, a.humidity, a.wind_speed, a.temperature_unit, a.supported_features, a.attribution], ["clear-night", 23.4, 24.1, 61, 7.3, "°C", 3, "Open-Meteo"]);
  const d = c.lugar.forecast("daily");
  assert.deepEqual(d.map((x) => x.condition), ["rainy", "partlycloudy", "lightning-rainy", "cloudy", "sunny", "pouring", "partlycloudy"], "a garoa de 0,3 mm não faz um dia de chuva");
  assert.deepEqual(d[0], { datetime: "2027-01-10T12:00:00+00:00", condition: "rainy", temperature: 28, templow: 16, precipitation_probability: 80, precipitation: 5.2 });
  assert.equal(d[6].precipitation_probability, null);
  const h = c.lugar.forecast("hourly");
  assert.deepEqual([h.length, h[0].datetime, h[0].condition, h[0].t], [72, "2027-01-10T15:00:00.000Z", "rainy", undefined], "da hora de agora em diante");
  // o que mudou chega aos apps
  assert.ok(c.mudou.some(([newItem]) => newItem.entity_id === "zone.home") && c.mudou.some(([newItem, before]) => newItem.entity_id === TIME && before && newItem.state === "clear-night"));
});

test("a previsão de antes vale por 3 horas, e o que falhou tenta de novo em 5 minutos", async (t) => {
  const c = await open(t), passes = async (min) => ((c.hora += min * MINUTE), await c.lugar.minute());
  c.lugar.salvar({ id: "zone.home", ...CAMPINAS });
  await c.lugar.lendo;
  await passes(29);
  assert.equal(c.tempo.pedidos.length, 1);
  c.tempo.muda["/v1/forecast"] = 500;
  await passes(1);
  await passes(4);
  assert.equal(c.tempo.pedidos.length, 2);
  await passes(1);
  assert.equal(c.tempo.pedidos.length, 3);
  assert.deepEqual([c.registro, c.estado(TIME).state], [["Previsão do tempo: Open-Meteo não respondeu. O site tenta de novo em alguns minutos."], "clear-night"], "uma linha só, sem o lugar");
  assert.equal(c.lugar.publicItem().tempo.erro, "Open-Meteo não respondeu. O site tenta de novo em alguns minutos.");
  await passes(150);
  assert.deepEqual([c.estado(TIME).state, c.lugar.forecast("hourly"), c.lugar.publicItem().tempo.agora], ["unavailable", [], null]);
  c.tempo.muda["/v1/forecast"] = { nada: 1 }; // uma resposta de outro formato
  await passes(5);
  assert.match(c.lugar.erro, /não respondeu/);
  delete c.tempo.muda["/v1/forecast"];
  await passes(5);
  assert.deepEqual([c.estado(TIME).state, c.lugar.erro], ["clear-night", ""]);
  // mudou de cidade: a previsão da outra não serve; na mesma rua, serve
  c.lugar.salvar({ id: "zone.home", lat: -22.906, lon: -47.061 });
  assert.equal(c.estado(TIME).state, "clear-night");
  c.lugar.salvar({ id: "zone.home", lat: -23.55, lon: -46.63 });
  assert.equal(c.estado(TIME).state, "unavailable");
  await c.lugar.lendo;
  c.lugar.fechar();
  c.lugar.proxima = 0;
  const n = c.tempo.pedidos.length;
  await c.lugar.minute();
  assert.equal(c.tempo.pedidos.length, n, "fechado, não pede mais nada");
});

test("OpenWeather: a chave é testada antes de valer, e o dia sai dos pedaços de 3 horas", async (t) => {
  const c = await open(t);
  c.lugar.salvar({ id: "zone.home", ...CAMPINAS });
  await c.lugar.lendo;
  await assert.rejects(c.lugar.escolher({ fonte: "outra" }), /Escolha de onde/);
  await assert.rejects(c.lugar.escolher({ fonte: "openweather" }), /Cole a chave/);
  await assert.rejects(c.lugar.escolher({ fonte: "openweather", chave: "curta" }), /parece incompleta/);
  await assert.rejects(c.lugar.escolher({ fonte: "openweather", chave: "f".repeat(32) }), /OpenWeather não aceitou a chave. Uma chave nova leva até 2 horas/);
  assert.equal(c.lugar.fonte(), "open-meteo", "a recusada não troca nada");
  await c.lugar.escolher({ fonte: "openweather", chave: ` ${KEY.openweather} ` });
  const e = c.estado(TIME), d = c.lugar.forecast("daily");
  assert.deepEqual([e.state, e.attributes.temperature, e.attributes.wind_speed, e.attributes.attribution], ["sunny", 25.3, 18, "OpenWeather"]);
  assert.deepEqual(d.slice(0, 2), [
    { datetime: "2027-01-10T12:00:00+00:00", condition: "partlycloudy", temperature: 23, templow: 19, precipitation_probability: 10, precipitation: 0 },
    { datetime: "2027-01-11T12:00:00+00:00", condition: "pouring", temperature: 25, templow: 19, precipitation_probability: 90, precipitation: 9 },
  ]);
  assert.deepEqual([c.lugar.forecast("hourly")[0].condition, c.lugar.forecast("hourly")[1].precipitation_probability], ["partlycloudy", 10]);
  // a tela só vê o fim da chave; o arquivo é só do dono; aberto de novo, continua
  const p = c.lugar.publicItem();
  assert.deepEqual([p.tempo.fonte, p.tempo.fontes.map((x) => x.chave)], ["openweather", ["", "••••e-um", ""]]);
  assert.ok(!JSON.stringify(p).includes(KEY.openweather));
  if (process.platform !== "win32") assert.equal(fs.statSync(path.join(c.pasta, "lugares.json")).mode & 0o777, 0o600);
  assert.equal(c.novo().fonte(), "openweather");
  // a chave guardada serve de novo sem colar
  await c.lugar.escolher({ fonte: "open-meteo" });
  await c.lugar.escolher({ fonte: "openweather" });
  assert.equal(c.lugar.fonte(), "openweather");
  c.tempo.muda["/data/2.5/weather"] = 429;
  await assert.rejects(c.lugar.escolher({ fonte: "openweather" }), /limite de consultas do plano grátis/);
});

test("WeatherAPI.com: os dias que o plano manda, de hora em hora; sem o lugar da casa, a chave fica guardada", async (t) => {
  const c = await open(t);
  await c.lugar.escolher({ fonte: "weatherapi", chave: KEY.weatherapi });
  assert.equal(c.tempo.pedidos.length, 0);
  c.lugar.salvar({ id: "zone.home", ...CAMPINAS });
  await c.lugar.lendo;
  assert.deepEqual([c.tempo.pedidos[0].q.q, c.tempo.pedidos[0].q.days], ["-22.91,-47.06", "14"]);
  assert.deepEqual([c.estado(TIME).state, c.estado(TIME).attributes.wind_speed], ["partlycloudy", 11]);
  assert.deepEqual(c.lugar.forecast("daily").map((x) => [x.datetime.slice(0, 10), x.condition, x.temperature, x.precipitation_probability, x.precipitation]), [["2027-01-10", "sunny", 27, 0, 0], ["2027-01-11", "rainy", 28, 40, 3], ["2027-01-12", "rainy", 29, 80, 6]]);
  assert.deepEqual([c.lugar.forecast("hourly")[0].temperature, c.lugar.forecast("hourly").at(-1).condition], [21, "clear-night"]);
});

test("o endereço de cada serviço vem da tabela, só do domínio de sempre", async () => {
  const table = (data, status = 200) => async () => new Response(JSON.stringify({ name: "service-addresses", data }), { status });
  assert.deepEqual(await readAddresses(table({ open_meteo: "https://novo.open-meteo.com/", openweather: "https://openweathermap.org.exemplo.com", weatherapi: "http://api.weatherapi.com" })), { "open-meteo": "https://novo.open-meteo.com" });
  assert.deepEqual(await readAddresses(table({ open_meteo_geocoding: "https://cidades.open-meteo.com" })), { cities: "https://cidades.open-meteo.com" });
  await assert.rejects(readAddresses(table({}, 404)), /404/);
  await assert.rejects(readAddresses(async () => new Response("{}")), /não é esta tabela/);
});

test("o que o serviço do tempo não mandou fica em branco ou em zero, e o que não é resposta vira uma frase", async () => {
  const where = { lat: -22.9, lon: -47.06, chave: "x" }, answers = (bodies) => async (url) => ({ ok: true, json: async () => structuredClone(Object.entries(bodies).find(([k]) => new URL(url).pathname.endsWith(k))[1]) });
  const t0 = Date.parse("2026-12-28T15:00:00Z") / 1000, part = (dt, more = {}) => ({ dt, main: { temp: 20, temp_max: 22, temp_min: 18 }, weather: [{ id: 800 }], ...more });
  const o = await readWeather("openweather", { ...where, buscar: answers({ "/weather": { weather: [{ id: 804 }], main: { temp: 20 } }, "/forecast": { list: [part(t0), part(t0 + 10800, { snow: { "3h": 2 }, weather: [{ id: 601 }] })] } }) });
  assert.deepEqual(o.agora, { cond: "cloudy", temp: 20, sensacao: null, umidade: null, vento: 0 });
  assert.deepEqual(o.dias.map((d) => [d.condition, d.temperature, d.templow, d.precipitation, d.precipitation_probability]), [["snowy", 22, 18, 2, 0]], "a neve conta como o que cai no dia");
  const day = { maxtemp_c: 27, mintemp_c: 15, condition: { code: 1000 } };
  const w = await readWeather("weatherapi", { ...where, buscar: answers({ "/forecast.json": { current: { temp_c: 22, is_day: 1, condition: { code: 1000 } }, forecast: { forecastday: [{ date: "2026-12-28", day: day }] } } }) });
  assert.deepEqual([w.horas, w.dias[0].precipitation, w.dias[0].precipitation_probability, w.agora.vento], [[], null, 0, null]);
  // a rede caiu, uma página no lugar da resposta e outro formato: a mesma frase, sem o endereço nem a chave
  const breaks = [async () => { throw new Error("getaddrinfo https://x/?appid=x"); }, async () => ({ ok: true, json: async () => JSON.parse("<html>") }), async () => ({ ok: true, json: async () => ({}) }), async () => ({ ok: false, status: 500, arrayBuffer: async () => {} })];
  for (const fetch of breaks) for (const source of ["open-meteo", "openweather", "weatherapi"]) await assert.rejects(readWeather(source, { ...where, buscar: fetch }), { codigo: "tempo_mudo", message: /^\S.* não respondeu\. O site tenta de novo em alguns minutos\.$/ });
});

test("cada código do tempo vira a palavra certa", () => {
  const says = (f, cases) => Object.entries(cases).forEach(([c, p]) => assert.equal(f(Number(c)), p, `${f.name} ${c}`));
  says(fromWMO, { 0: "sunny", 1: "sunny", 2: "partlycloudy", 3: "cloudy", 45: "fog", 48: "fog", 51: "rainy", 61: "rainy", 65: "pouring", 66: "snowy-rainy", 71: "snowy", 80: "rainy", 82: "pouring", 86: "snowy", 95: "lightning-rainy", 99: "lightning-rainy" });
  says(fromOpenWeather, { 200: "lightning-rainy", 211: "lightning", 300: "rainy", 500: "rainy", 503: "pouring", 511: "snowy-rainy", 601: "snowy", 613: "snowy-rainy", 701: "fog", 781: "windy", 800: "sunny", 802: "partlycloudy", 804: "cloudy" });
  says(fromWeatherApi, { 1000: "sunny", 1003: "partlycloudy", 1009: "cloudy", 1030: "fog", 1063: "rainy", 1066: "snowy", 1087: "lightning", 1135: "fog", 1183: "rainy", 1195: "pouring", 1204: "snowy-rainy", 1237: "hail", 1240: "rainy", 1246: "pouring", 1276: "lightning-rainy", 1282: "snowy" });
});

test("achar o lugar: a cidade pelo nome ou os números do mapa", async (t) => {
  const c = await open(t);
  assert.deepEqual(await c.lugar.procurar("Campinas"), [{ nome: "Campinas, São Paulo", pais: "BR", ...CAMPINAS }, { nome: "Campinas, Espanha", pais: "ES", lat: 40.1, lon: -3.2 }]);
  assert.deepEqual([c.tempo.pedidos[0].q.language, await c.lugar.procurar("Lugar nenhum")], ["pt", []]);
  assert.deepEqual(await c.lugar.procurar("-22,9056, -47,0608"), [{ nome: "-22.9056, -47.0608", lat: -22.9056, lon: -47.0608 }]);
  assert.deepEqual(ofText("https://www.google.com/maps/@-22.90556,-47.06083,17z"), CAMPINAS);
  assert.deepEqual([ofText("99.1234, 10.1234"), point(null, 1), point("", ""), point(0, 0), point("a", 2)], [null, null, null, null, null]);
  await assert.rejects(c.lugar.procurar(" "), /Escreva a cidade/);
  c.tempo.muda["/v1/search"] = 503;
  await assert.rejects(c.lugar.procurar("Campinas"), /A busca de cidades não respondeu/);
});

test("a cidade é procurada no endereço da tabela, também antes de a casa ter um lugar", async (t) => {
  const asked = [], c = await open(t), l = c.lugar;
  Object.assign(l, { cidades: undefined, addressesUntil: 0, buscar: async (url) => {
    asked.push(String(url));
    return new Response(JSON.stringify(String(url).endsWith(".json") ? { name: "service-addresses", data: { open_meteo_geocoding: "https://cidades.open-meteo.com" } } : { results: [{ name: "Campinas", ...{ latitude: CAMPINAS.lat, longitude: CAMPINAS.lon }, country_code: "BR" }] }));
  } });
  assert.deepEqual(await l.procurar("Campinas"), [{ nome: "Campinas", pais: "BR", ...CAMPINAS }]);
  assert.match(asked[1], /^https:\/\/cidades\.open-meteo\.com\/v1\/search\?/);
});

test("os lugares: criar, mudar e apagar, sem dois com o mesmo nome", async (t) => {
  const c = await open(t), l = c.lugar;
  assert.throws(() => l.salvar({ id: "zone.home", lat: 200, lon: 1 }), /Escolha onde fica/);
  assert.throws(() => l.salvar({ ...CAMPINAS }), /Escreva o nome/);
  assert.throws(() => l.salvar({ nome: "Casa", ...CAMPINAS }), /Já existe/);
  assert.equal(l.salvar({ nome: " Escola  do Davi ", onde: "Rua de cima", ...CAMPINAS, raio: 500 }), "zone.site_escola_do_davi");
  assert.throws(() => l.salvar({ nome: "escola do davi", ...CAMPINAS }), /Já existe/);
  assert.equal(l.salvar({ nome: "Escola do Davi!", ...CAMPINAS, raio: 7 }), "zone.site_escola_do_davi_2");
  assert.equal(l.salvar({ nome: "🏊", ...CAMPINAS }), "zone.site_lugar");
  assert.equal(l.salvar({ id: "zone.site_lugar", nome: "Natação", ...CAMPINAS }), "zone.site_lugar", "o nome muda, o lugar é o mesmo");
  assert.throws(() => l.salvar({ id: "zone.x", nome: "X", ...CAMPINAS }), /não existe mais/);
  assert.throws(() => l.apagar("zone.home"), /não existe mais/);
  l.apagar("zone.site_escola_do_davi_2");
  assert.deepEqual(l.publicItem().lugares.map((x) => [x.nome, x.onde, x.raio]), [["Escola do Davi", "Rua de cima", 500], ["Natação", "-22.9056, -47.0608", 100]]);
  assert.deepEqual(c.mudou.at(-1).map((e) => e && e.entity_id), [null, "zone.site_escola_do_davi_2"], "o apagado some dos apps");
  for (let i = 0; i < 80; i++) l.salvar({ nome: `Lugar ${i}`, ...CAMPINAS });
  assert.equal(l.publicItem().lugares.length, 82, "sem máximo");
});

test("onde cada um está: o lugar mais perto que alcança a posição", async (t) => {
  const c = await open(t), l = c.lugar, atThe = (m) => ({ lat: CAMPINAS.lat + m / 111195, lon: CAMPINAS.lon });
  assert.ok(Math.abs(metersOf(CAMPINAS, atThe(300)) - 300) < 1);
  l.salvar({ id: "zone.home", ...CAMPINAS });
  l.salvar({ nome: "Bairro", ...CAMPINAS, raio: 1000 });
  l.salvar({ nome: "Escola", ...atThe(600), raio: 200 });
  await l.lendo;
  const where = (m, precision = 10) => (l.posicao({ id: "abcd1234", login: "u-ana", ...atThe(m), precisao: precision }), c.estado("device_tracker.site_abcd1234").state);
  assert.deepEqual([where(0), where(50), where(300), where(590), where(5000), where(105), where(120)], ["home", "home", "Bairro", "Escola", "not_home", "home", "Bairro"], "o erro do celular conta a favor");
  const e = c.estado("device_tracker.site_abcd1234");
  assert.deepEqual([e.attributes.source_type, e.attributes.gps_accuracy], ["gps", 10]);
  where(10);
  assert.deepEqual([c.estado("zone.home").state, c.estado("zone.home").attributes.persons], ["1", ["person.site_u-ana"]]);
  // a pessoa: o lugar da posição mais nova dos aparelhos dela
  const person = { entity_id: "person.site_u-ana", state: "unknown", attributes: { user_id: "u-ana", friendly_name: "Ana" } };
  assert.deepEqual([l.withPlace(person).state, l.withPlace(person).attributes.source], ["home", "device_tracker.site_abcd1234"]);
  const since = l.withPlace(person).last_changed;
  c.hora += MINUTE;
  assert.equal(l.withPlace(person).last_changed, since, "parado no mesmo lugar, desde quando não muda");
  l.posicao({ id: "tablet99", login: "u-ana", ...atThe(9000) });
  assert.equal(l.withPlace(person).state, "not_home");
  // a atrasada não volta no tempo; a errada não entra; no futuro, vale agora
  l.posicao({ id: "tablet99", login: "u-ana", ...atThe(0), em: c.hora - 5 * MINUTE });
  assert.equal(l.withPlace(person).state, "not_home");
  l.posicao({ id: "tablet99", login: "u-ana", ...atThe(0), em: c.hora + 90 * MINUTE });
  assert.equal(l.dela("u-ana").em, c.hora);
  for (const x of [{ id: "a b", login: "u-ana", ...CAMPINAS }, { id: "abcd1234", login: "", ...CAMPINAS }, { id: "abcd1234", login: "u-ana", lat: "x", lon: 1 }]) assert.throws(() => l.posicao(x), /A posição não vale/);
  assert.equal(c.novo().dela("u-ana").id, "tablet99", "guardado para depois de reiniciar");
  // parou de mandar, saiu do site
  l.esquecer("tablet99");
  l.esquecer("nenhum");
  assert.equal(l.dela("u-ana").id, "abcd1234");
  l.forgetOf("u-ana");
  assert.deepEqual([l.dela("u-ana"), l.withPlace(person), c.estado("zone.home").attributes.persons], [null, person, []]);
});

test("com a base no Home Assistant, nada daqui vale", async (t) => {
  let isValid = true;
  const c = await open(t, { vale: () => isValid });
  c.lugar.salvar({ id: "zone.home", ...CAMPINAS });
  await c.lugar.lendo;
  isValid = false;
  const n = c.mudou.length;
  c.hora += 60 * MINUTE;
  await c.lugar.minute();
  c.lugar.avisar();
  assert.deepEqual([c.lugar.estados(), c.mudou.length, c.tempo.pedidos.length], [[], n, 1]);
});

test("os apps leem o tempo e os lugares como no Home Assistant", async (t) => {
  const folder = newFolder(t), duration = await enableWeather(), K = "chave-de-teste-com-mais-de-24";
  const home = new Home(folder, { modo: () => bridge.modo(), gente: () => [ANA, BETO], lugar: { bases: duration.bases } });
  const bridge = new Bridge({ base: "site", chave: K, apps: build({ segredo: "s" }), casa: home, log: () => {} });
  await new Promise((ok) => bridge.servidor.listen(0, "127.0.0.1", ok));
  const where = `127.0.0.1:${bridge.servidor.address().port}`;
  t.after(() => (home.fechar(), duration.fechar(), bridge.servidor.close(), bridge.servidor.closeAllConnections()));
  const askFor = async (method, path, d) => {
    const r = await fetch(`http://${where}/core/api${path}`, { method: method, headers: { authorization: `Bearer ${K}` }, body: d && JSON.stringify(d) });
    return [r.status, await r.json()];
  };
  const w = new WebSocket(`ws://${where}/core/websocket`), came = [], until = async (f) => {
    for (let i = 0; i < 400; i++) {
      const x = f();
      if (x) return x;
      await new Promise((ok) => setTimeout(ok, 10));
    }
    throw new Error(`não chegou: ${f}`);
  };
  t.after(() => w.close());
  w.addEventListener("message", (ev) => came.push(...[].concat(JSON.parse(ev.data))));
  await until(() => came.some((x) => x.type === "auth_required"));
  w.send(JSON.stringify({ type: "auth", access_token: K }));
  await until(() => came.some((x) => x.type === "auth_ok"));
  let n = 0;
  const asks = (type, d = {}) => {
    const id = ++n;
    w.send(JSON.stringify({ id, type, ...d }));
    return until(() => came.find((x) => x.id === id && x.type === "result"));
  };
  await asks("subscribe_events", { event_type: "state_changed" });
  const changed = (id) => came.filter((x) => x.type === "event" && x.event.data.entity_id === id).map((x) => x.event.data.new_state);

  assert.equal((await askFor("GET", "/states/zone.home"))[0], 404, "sem o lugar da casa");
  assert.equal((await askFor("GET", "/config"))[1].latitude, undefined);
  home.lugar.salvar({ id: "zone.home", ...CAMPINAS });
  await home.lugar.lendo;
  home.lugar.posicao({ id: "abcd1234", login: "u-ana", ...CAMPINAS });
  await until(() => changed("person.site_u-ana").length && changed("weather.site_casa").at(-1)?.state === "clear-night");
  assert.equal(changed("person.site_u-ana").at(-1).state, "home");

  const [, states] = await askFor("GET", "/states"), doWs = (await asks("get_states")).result;
  for (const l of [states, doWs]) {
    const src = (id) => l.find((e) => e.entity_id === id);
    assert.deepEqual([src("zone.home").attributes.latitude, src("weather.site_casa").state, src("person.site_u-ana").state, src("person.site_u-beto").state, src("device_tracker.site_abcd1234").state], [CAMPINAS.lat, "clear-night", "home", "unknown", "home"]);
  }
  assert.equal((await askFor("GET", "/states/zone.home"))[1].attributes.longitude, CAMPINAS.lon);
  assert.equal((await askFor("GET", "/states/person.site_u-ana"))[1].state, "home");
  assert.equal((await askFor("GET", "/config"))[1].latitude, CAMPINAS.lat);
  assert.ok((await askFor("GET", "/services"))[1].some((x) => x.domain === "weather"));

  const r = await asks("call_service", { domain: "weather", service: "get_forecasts", target: { entity_id: "weather.site_casa" }, service_data: { type: "daily" }, return_response: true });
  assert.equal(r.result.response["weather.site_casa"].forecast.length, 7);
  const [status, rest] = await askFor("POST", "/services/weather/get_forecasts?return_response", { entity_id: "weather.site_casa", type: "hourly" });
  assert.deepEqual([status, rest.changed_states, rest.service_response["weather.site_casa"].forecast.length > 24], [200, [], true]);
  assert.deepEqual((await askFor("POST", "/services/weather/get_forecasts?return_response", { entity_id: ["weather.outra"], type: "daily" }))[1].service_response, {});
  assert.equal((await asks("call_service", { domain: "weather", service: "get_forecasts", target: { entity_id: "weather.site_casa" }, service_data: { type: "twice_daily" } })).success, false);
  assert.equal((await askFor("POST", "/services/weather/get_forecasts?return_response", { entity_id: "weather.site_casa" }))[0], 400);
});
