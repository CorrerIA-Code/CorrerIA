// O tempo na agenda: a previsão do Home Assistant na hora do compromisso, a chuva na véspera, os avisos do INMET e os alertas da Defesa Civil.
import { describe, it, beforeEach } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { usePages } from "../rootfs/app/services/outside-pages.js";
import { REGIONS, checkFeed, readNotices, noticeLink, noticeName, whenNotice, stateCodeOf } from "../rootfs/app/integrations/inmet.js";
import { eventTime, timeText } from "../rootfs/app/helpers/event-weather.js";
import { viaInternet } from "../rootfs/app/helpers/calendar-services.js";
import { Weather, useAddresses, findTime } from "../rootfs/app/integrations/weather.js";
import addresses from "../rootfs/app/tables/service-addresses.json" with { type: "json" };
import versions from "../rootfs/app/tables/api-versions.json" with { type: "json" };
import { useApiVersions } from "../rootfs/app/shared/api-versions.js";
import { CalendarNotifies } from "../rootfs/app/services/calendar-notices.js";
import { buildDescription } from "../rootfs/app/services/kinds.js";
import { Store } from "../rootfs/app/data/store.js";
import { feed } from "./_civil-defense.mjs";
import { quietOf } from "../rootfs/app/services/house-hours.js";

const H = 3600000;
const no = (day, h, m = 0) => new Date(2026, 11, day, h, m).getTime();
const iso = (t) => new Date(t).toISOString();
const row = (th, td) => `<tr><th align="left">${th}</th><td>${td}</td></tr>`;
const notice = ({ id = 1, evento: event = "Tempestade", grau: degree = "Perigo", de: src = "2026-12-28 14:00:00.0", ate: until = "2026-12-28 23:59:00.0", area = "Norte Goiano, Sul Goiano", status = "Alert", texto: text = "INMET publica aviso iniciando em: 28/12/2026 14:00. Chuva entre 30 e 60 mm/h &amp; ventos." } = {}) =>
  `<item><title>x</title><link>https://apiprevmet3.inmet.gov.br/avisos/rss/${id}</link><description><![CDATA[<table>${row("Status", status)}${row("Evento", event)}${row("Severidade", degree)}${row("Início", src)}${row("Fim", until)}${row("Descrição", text)}${row("Área", `Aviso para as Áreas: ${area}`)}</table>]]></description></item>`;
const rss = (...l) => `<rss><channel>${l.map(notice).join("")}</channel></rss>`;

describe("os avisos do INMET", () => {
  it("lê o evento, a gravidade, a hora de Brasília, o texto sem a abertura e as regiões", () => {
    const [a] = readNotices(rss({ id: 77 }));
    assert.deepEqual(a, { id: "77", evento: "Tempestade", grau: 2, inicio: Date.parse("2026-12-28T17:00:00Z"), fim: Date.parse("2026-12-29T02:59:00Z"), texto: "Chuva entre 30 e 60 mm/h & ventos.", regioes: ["Norte Goiano", "Sul Goiano"] });
    assert.equal(noticeName(a), "Tempestade: perigo");
    assert.equal(noticeLink(a, "https://avisos.inmet.gov.br"), "https://avisos.inmet.gov.br/77");
    assert.equal(noticeLink(a, ""), "", "a página saiu do ar: o aviso vai sem link");
  });
  it("o cancelado e o que veio pela metade ficam de fora; nada, nada", () => {
    assert.deepEqual(readNotices(rss({ status: "Cancel" }, { grau: "Outro" }, { evento: "" }, { de: "ontem" }, { de: "2026-12-29 14:00:00.0" }, { area: "" })), []);
    assert.deepEqual(readNotices(""), []);
    assert.deepEqual(readNotices(null), []);
    assert.deepEqual(readNotices("<item><description></description></item>"), []);
  });
  it("a lista que mudou de jeito não vira «nenhum aviso»; o dia sem avisos vale", () => {
    checkFeed(rss());
    checkFeed(rss({ id: 1 }, { status: "Cancel" }));
    assert.throws(() => checkFeed("<html>Fora do ar</html>"), /não veio/);
    assert.throws(() => checkFeed(null), /não veio/);
    assert.throws(() => checkFeed(rss({ id: 1 }).replaceAll("Severidade", "Gravidade")), /mudou de formato/);
    assert.throws(() => checkFeed(rss({ id: 1, area: "Região Imediata de Porangatu" })), /nomes das regiões/);
  });
  it("as regiões são as 137 do IBGE, sem nome repetido, cada uma no seu estado", () => {
    const everyOne = Object.values(REGIONS).flatMap((l) => l.slice(1));
    assert.equal(everyOne.length, 137);
    assert.equal(new Set(everyOne).size, 137);
    assert.equal(Object.keys(REGIONS).length, 27);
    assert.equal(stateCodeOf("Sul Goiano"), "GO");
    assert.equal(stateCodeOf("Distrito Federal"), "DF");
    assert.equal(stateCodeOf("Goiás"), "", "o nome do estado não é uma região");
    assert.equal(stateCodeOf(""), "");
    assert.equal(stateCodeOf("Atlântida"), "");
  });
  it("quando: já começou, hoje, amanhã o dia todo, de um dia ao outro e num dia da semana", () => {
    const q = (src, until, now) => whenNotice({ inicio: src, fim: until }, now);
    assert.equal(q(no(28, 14), no(28, 23, 59), no(28, 15)), "Até hoje às 23:59");
    assert.equal(q(no(28, 14), no(29, 10), no(28, 15)), "Até amanhã às 10:00");
    assert.equal(q(no(28, 14), no(28, 23, 59), no(28, 9)), "Hoje, das 14:00 às 23:59");
    assert.equal(q(no(29, 0), no(29, 23, 59), no(28, 9)), "Amanhã, o dia todo");
    assert.equal(q(no(28, 14), no(29, 10), no(28, 9)), "De hoje às 14:00 até amanhã às 10:00");
    assert.equal(q(no(30, 8), no(30, 12), no(28, 9)), "Quarta, 30/12, das 08:00 às 12:00");
  });
});

describe("o tempo na hora do compromisso", () => {
  const time = (h, degrees, chance = null, mm = null, how = "cloudy", day = 28) => [no(day, h), degrees, chance, mm, how];
  const ev = (h, until, day = 28) => ({ start: iso(no(day, h)), end: iso(no(day, until)) });
  const now = no(28, 9);
  it("a primeira hora de chuva dentro dele, com a temperatura do começo", () => {
    const prev = { horas: [time(15, 27, 10), time(16, 24.4, 70, 2, "rainy"), time(17, 22, 90, 5, "pouring"), time(18, 21, 95)], dias: [] };
    const t = eventTime(prev, ev(15, 18), now);
    assert.deepEqual(t, { hora: no(28, 16), chove: true, chance: 70, como: "rainy", graus: 27 });
    assert.equal(timeText(t), "Chuva às 16h · 27°");
    assert.equal(timeText(eventTime(prev, ev(15, 16), now)), "27°", "a chuva das 16h não pega o que acaba às 16h");
  });
  it("sem a chance, vale a chuva em mm; sem as duas, o jeito do tempo", () => {
    const src = (h) => timeText(eventTime({ horas: [h] }, ev(15, 16), now));
    assert.equal(src(time(15, 20, null, 0.1, "rainy")), "20°");
    assert.equal(src(time(15, 20, null, 0.4)), "Chuva às 15h · 20°");
    assert.equal(src(time(15, null, null, null, "lightning-rainy")), "Chuva às 15h");
    assert.equal(src(time(15, 20)), "20°");
  });
  it("sem a previsão da hora, a do dia; sem nada, nada", () => {
    const prev = { horas: [time(9, 20)], dias: [["2026-12-30", 27.2, 18, 80, 9, "rainy"], ["2026-12-31", 30, null, 20, 0, "sunny"]] };
    assert.equal(timeText(eventTime(prev, ev(15, 16, 30), now)), "Chuva no dia · 18° a 27°");
    assert.equal(timeText(eventTime(prev, { start: "2026-12-31", end: "2027-01-01" }, now)), "30°");
    assert.equal(eventTime(prev, ev(15, 16, 29), now), null);
    assert.equal(eventTime(null, ev(15, 16), now), null);
    assert.equal(timeText(null), "");
    // o que dura mais de 12 horas leva a do dia
    assert.equal(eventTime(prev, { start: iso(no(30, 8)), end: iso(no(31, 8)) }, now).dia, true);
  });
  it("o que está acontecendo olha daqui para a frente, e o que passou não tem", () => {
    const prev = { horas: [time(9, 20, 90), time(10, 21, 0), time(11, 22, 80)], dias: [] };
    assert.equal(timeText(eventTime(prev, ev(8, 12), no(28, 10, 30))), "Chuva às 11h · 21°");
    assert.equal(eventTime(prev, ev(8, 9), no(28, 10)), null);
    assert.equal(timeText(eventTime(prev, ev(10, 10), now)), "21°", "o que não tem duração");
  });
  it("a reunião pela internet não tem tempo", () => {
    for (const l of ["https://meet.google.com/abc", "Online", "zoom.us/j/1", "Microsoft Teams", "Google Meet"]) assert.equal(viaInternet(l), true, l);
    for (const l of ["", null, "Rua das Flores, 10", "Parque"]) assert.equal(viaInternet(l), false, String(l));
  });
});

describe("o app lê e avisa", () => {
  let app, sent, sentItems, requests, evs, haError, refused, arrived, response, duration, home, changed, notices;
  const hourList = (...l) => l.map(([day, h, degrees, chance]) => ({ datetime: iso(no(day, h)), temperature: degrees, precipitation_probability: chance, condition: chance > 50 ? "rainy" : "sunny" }));
  beforeEach(() => {
    usePages(addresses.data);
    app = {};
    sent = {};
    sentItems = [];
    requests = [];
    evs = {};
    haError = null;
    [refused, arrived] = [false, []];
    response = { hourly: hourList([29, 15, 28, 0], [29, 16, 24, 80]), daily: [{ datetime: iso(no(29, 12)), temperature: 29, templow: 19, precipitation_probability: 80, condition: "rainy" }] };
    changed = 0;
    notices = [];
    const store = { data: { app, sent, checks: {}, avisar: {}, calendars: {} }, save() {}, markSent(k, stage, phones) { sent[k] = { ...(sent[k] || {}), [stage]: iso(Date.now()), targets: phones }; }, wasSent: (k) => !!sent[k], received: (k, n) => arrived.push([k, n]) };
    const log = { info() {}, warn: (m) => notices.push(m) };
    home = {
      naoAvisar: () => quietOf(null, null),
      ha: { send: async (m) => { requests.push(m.service_data.type); if (haError) throw new Error(haError); return { response: { "weather.casa": { forecast: response[m.service_data.type] } } }; } },
      index: { people: [{ name: "Ana" }, { name: "Beto" }, { name: "Rex", pet: true }] },
      persons: new Map(),
      tracked: new Map(),
      track: (c) => home.tracked.set(c, 1),
      calReg: () => ({}),
      calState: () => new Map([["calendar.ana", { attributes: {} }], ["calendar.casa", { attributes: {} }]]),
      features: () => 7,
      phonesOf: (n) => home.ownPhones(n),
      ownPhones: (n) => ({ Ana: ["mobile_app_ana"], Beto: ["mobile_app_beto"] })[n] || [],
      eventosDe: (c) => evs[c] || [],
      changed: () => (changed += 1),
    };
    app.people = { Ana: { cal: "calendar.ana" } };
    home.agenda = new CalendarNotifies({ store, log, home, mandar: async (phone, a) => (refused ? Promise.reject(new Error("sem rede")) : sentItems.push([phone, a])) });
    duration = new Weather({ store, log, home, url: "http://inmet", buscar: async (url) => { requests.push(url); return response.inmet instanceof Error ? Promise.reject(response.inmet) : { ok: response.status == null, status: response.status, text: async () => response.inmet || rss() }; } });
    duration.estados([{ entity_id: "weather.casa", state: "sunny", attributes: { supported_features: 3 } }]);
  });
  const ev = (summary, day, h, more = {}) => ({ uid: summary, summary, start: iso(no(day, h)), end: iso(no(day, h + 2)), ...more });

  it("a previsão da casa é a primeira que responde", () => {
    const w = (id, state, f) => ({ entity_id: id, state, attributes: { supported_features: f } });
    assert.deepEqual(findTime([w("weather.b", "sunny", 1), w("weather.a", "unavailable", 3), w("weather.c", "rainy", 3), null]), { id: "weather.b", faz: 1 });
    assert.equal(findTime([]), null);
    assert.equal(findTime(undefined), null);
    assert.deepEqual(findTime([{ entity_id: "weather.b", state: "sunny" }]), { id: "weather.b", faz: 0 });
  });

  it("desligado, não pergunta nada; a tela só sabe se há previsão", async () => {
    await duration.tick(no(28, 18));
    assert.deepEqual(requests, []);
    assert.deepEqual(duration.indice(no(28, 18)), { tem: true });
    duration.estados([]);
    assert.deepEqual(duration.indice(), { tem: false });
    app.tempo_on = true;
    await duration.tick(no(28, 18));
    assert.deepEqual(requests, [], "sem previsão na casa");
  });

  it("ligado, lê por hora e por dia a cada 30 minutos; falhou, em 5, e a de antes vale por 3 horas", async () => {
    app.tempo_on = true;
    await duration.tick(no(28, 10));
    assert.deepEqual(requests, ["hourly", "daily"]);
    assert.equal(timeText(duration.ofEvent(ev("Churrasco", 29, 15), no(28, 10))), "Chuva às 16h · 28°");
    assert.equal(duration.indice(no(28, 10)).dias[0][1], 29);
    await duration.tick(no(28, 10, 29));
    assert.equal(requests.length, 2);
    haError = "sem resposta";
    await duration.tick(no(28, 10, 31));
    await duration.tick(no(28, 10, 33));
    assert.equal(requests.length, 4);
    await duration.tick(no(28, 10, 37));
    assert.equal(requests.length, 6);
    assert.equal(notices.filter((m) => /Previsão do tempo: sem resposta/.test(m)).length, 1, "o mesmo erro, uma vez no registro");
    assert.ok(duration.indice(no(28, 12)).horas);
    assert.equal(duration.indice(no(28, 14)).horas, undefined);
    assert.equal(duration.ofEvent(ev("Churrasco", 29, 15), no(28, 14)), null);
  });

  it("a integração que só dá o dia: só pergunta o dia", async () => {
    app.chuva_vespera = true;
    duration.estados([{ entity_id: "weather.casa", state: "sunny", attributes: { supported_features: 1 } }]);
    await duration.tick(no(28, 10));
    assert.deepEqual(requests, ["daily"]);
    response.daily = undefined;
    await duration.mudou();
    assert.deepEqual(duration.prev, { horas: [], dias: [] });
  });

  it("remédio, reunião pela internet e dia com ninguém em casa: sem tempo", async () => {
    app.tempo_on = true;
    await duration.tick(no(28, 10));
    const t = (more) => duration.ofEvent(ev("X", 29, 15, more), no(28, 10));
    assert.equal(t({ location: "https://meet.google.com/x" }), null);
    assert.equal(t({ description: buildDescription({ kind: "remedio", who: "Ana" }) }), null);
    app.away = { from: "2026-12-29", to: "2026-12-30" };
    assert.equal(t({}), null);
  });

  it("às 18h, a chuva de amanhã: cada celular recebe um aviso só, uma vez", async () => {
    app.chuva_vespera = true;
    evs["calendar.ana"] = [ev("Corrida", 29, 15, { location: "Parque" }), ev("Seco", 29, 10), ev("Dia todo", 29, 0, { start: "2026-12-29", end: "2026-12-30" }), ev("Hoje", 28, 19)];
    evs["calendar.casa"] = [ev("Churrasco", 29, 14)];
    await duration.tick(no(28, 17));
    assert.equal(sentItems.length, 0);
    await duration.tick(no(28, 18));
    assert.deepEqual(sentItems.map(([c, a]) => [c, a.title, a.message]), [
      ["mobile_app_ana", "🌧️ Chuva nos compromissos de amanhã", "10:00 Seco: chuva no dia\n14:00 Churrasco: chuva no dia\n15:00 Corrida: chuva às 16h"],
      ["mobile_app_beto", "🌧️ Chuva amanhã", "Churrasco, às 14:00"],
    ]);
    assert.deepEqual([...home.tracked.keys()], ["calendar.ana", "calendar.casa"]);
    await duration.tick(no(28, 18, 1));
    assert.equal(sentItems.length, 2);
    assert.deepEqual(arrived.map(([, n]) => n).sort(), [1, 1, 2], "cada compromisso, em quantos celulares chegou");
    // um só, com a hora e o local
    sentItems.length = 0;
    delete evs["calendar.casa"];
    evs["calendar.ana"] = [ev("Feira", 29, 16, { location: "Praça\nCentral" })];
    await duration.tick(no(28, 19));
    assert.deepEqual([sentItems[0][1].title, sentItems[0][1].message], ["🌧️ Chuva amanhã às 16h", "Feira, às 16:00 · Praça Central"]);
    // sem chegar em nenhum, fica para tentar de novo
    [refused, arrived] = [true, []];
    evs["calendar.ana"] = [ev("Passeio", 29, 16)];
    await duration.tick(no(28, 20));
    assert.deepEqual(arrived.map(([, n]) => n), [0]);
    refused = false;
    // depois das 21h, não acorda ninguém
    evs["calendar.ana"] = [ev("Outra", 29, 16)];
    await duration.tick(no(28, 21));
    assert.equal(sentItems.length, 1);
  });

  it("o Perigo e o Grande Perigo da região chegam a todos, uma vez, com o link do INMET", async () => {
    app.inmet = "Norte Goiano";
    response.inmet = rss({ id: 5 }, { id: 6, grau: "Perigo Potencial" }, { id: 7, area: "Centro Goiano" }, { id: 8, grau: "Grande Perigo", evento: "Vendaval", de: "2026-12-30 14:00:00.0", ate: "2026-12-30 20:00:00.0" });
    await duration.tick(no(28, 9));
    assert.deepEqual(requests, ["http://inmet"]);
    assert.deepEqual(sentItems.map(([c, a]) => [c, a.title]), [["mobile_app_ana", "⚠️ Tempestade: perigo"], ["mobile_app_beto", "⚠️ Tempestade: perigo"]]);
    const [, a] = sentItems[0];
    assert.match(a.message, /^Hoje, das \d\d:00 às \d\d:59\. Chuva entre 30 e 60 mm\/h & ventos\. Fonte: INMET, Norte Goiano\.$/);
    assert.equal(a.data.url, "https://avisos.inmet.gov.br/5");
    assert.equal(a.data.channel, "Tempestade");
    const ix = duration.indice(no(28, 9));
    assert.deepEqual(ix.avisos.map((x) => x.id), ["8", "5"], "os dois na tela, o mais grave antes");
    assert.equal("regioes" in ix.avisos[0], false);
    assert.equal(ix.mudo, false);
    // o INMET publicou de novo o mesmo aviso, com outro número: não toca outra vez
    response.inmet = rss({ id: 9 });
    await duration.tick(no(28, 10));
    assert.equal(sentItems.length, 2);
    // o que já foi continua anotado enquanto o aviso vale
    const k = Object.keys(sent)[0];
    sent[k].on = iso(no(27, 9));
    await duration.tick(no(28, 10, 1));
    assert.notEqual(sent[k].on, iso(no(27, 9)));
    assert.equal(sentItems.length, 2);
  });

  it("de noite, só o que está perto; o resto espera a manhã", async () => {
    app.inmet = "Norte Goiano";
    const brasilia = (t) => iso(t - 3 * H).replace("T", " ").replace("Z", "");
    response.inmet = rss({ id: 1, de: brasilia(no(29, 9)), ate: brasilia(no(29, 20)) });
    await duration.tick(no(28, 23));
    assert.equal(sentItems.length, 0);
    await duration.tick(no(29, 6, 30));
    assert.equal(sentItems.length, 2, "faltam menos de 3 horas");
  });

  it("o INMET fora do ar: a tela diz, depois de 3 horas sem ele", async () => {
    app.inmet = "Norte Goiano";
    await duration.tick(no(28, 9));
    assert.equal(duration.indice(no(28, 9)).mudo, false);
    response.status = 503;
    await duration.tick(no(28, 10));
    assert.match(notices.join(), /Avisos do INMET: o INMET respondeu 503/);
    assert.equal(duration.indice(no(28, 11)).mudo, false);
    assert.ok(duration.indice(no(28, 13)).mudo.desde);
    const m = changed;
    await duration.mudou();
    assert.ok(changed > m);
  });

  it("os avisos e as cidades são pedidos onde a tabela diz agora, e sem a página do INMET o aviso vai sem link", async () => {
    app.inmet = "Norte Goiano";
    const asked = [], now = new Weather({ store: duration.store, log: duration.log, home, url: "", ibgeUrl: "", buscar: async (url) => (asked.push(url), { ok: true, json: async () => [], text: async () => "<rss><channel></channel></rss>" }) });
    useAddresses({ ...addresses.data, inmet: "https://novo.inmet.gov.br/rss", ibge: "https://novo.ibge.gov.br/api" });
    try {
      await now.tick(no(28, 9));
      await now.cities("Norte Goiano");
    } finally {
      useAddresses(addresses.data);
    }
    assert.deepEqual(asked, ["https://novo.inmet.gov.br/rss", "https://novo.ibge.gov.br/api/v1/localidades/estados/GO/municipios?view=nivelado"]);
  });

  it("the version of the IBGE comes from the table too", async () => {
    const asked = [], now = new Weather({ store: duration.store, log: duration.log, home, url: "", ibgeUrl: "http://ibge", buscar: async (url) => (asked.push(url), { ok: true, json: async () => [{ centroide: {} }] }) });
    useApiVersions({ ibge_places: "v2", ibge_maps: "v4" });
    try {
      await now.cities("Norte Goiano");
      await now.centroDe("5200050");
    } finally {
      useApiVersions(versions.data);
    }
    assert.deepEqual(asked, ["http://ibge/v2/localidades/estados/GO/municipios?view=nivelado", "http://ibge/v4/malhas/municipios/5200050/metadados"]);
  });

  it("as opções guardadas são conferidas", () => {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), "cron-tempo-"));
    const s = new Store(dir, { info() {}, warn() {}, error() {} });
    s.setApp({ tempo_on: true, chuva_vespera: true, inmet: "Sul Goiano" });
    const { tempo_on: timeOn, chuva_vespera: rainEve, inmet } = s.data.app;
    assert.deepEqual([timeOn, rainEve, inmet], [true, true, "Sul Goiano"]);
    s.setApp({ tempo_on: false, chuva_vespera: 1, inmet: "<b>1</b>" });
    assert.deepEqual([s.data.app.tempo_on, s.data.app.chuva_vespera, s.data.app.inmet].filter(Boolean), []);
    s.setApp({ inmet: "Região Antiga" }); // a que saiu da tabela fica: a tela pede outra, em vez de desligar os avisos sem dizer
    assert.equal(s.data.app.inmet, "Região Antiga");
    fs.rmSync(dir, { recursive: true, force: true });
  });
});

describe("os alertas da Defesa Civil no app", () => {
  const TOWN = { ibge: "5200050", nome: "Abadia de Goiás" };
  let app, sent, pushed, asked, warnings, alertList, down, home, duration;
  const at = (h, m = 0, day = 28) => no(day, h, m);
  const zone = (t) => new Date(t - 3 * H).toISOString().slice(0, 19) + "-03:00";
  const alert = (id, from, to, more = {}) => ({ id, codes: [TOWN.ibge], onset: zone(from), expires: zone(to), ...more });
  const CITIES = [["5200050", "Abadia de Goiás", "Centro Goiano"], ["5221601", "Uruaçu", "Norte Goiano"], ["5299999", "Cidade Nova", null]];
  beforeEach(() => {
    [app, sent, pushed, asked, warnings, alertList, down] = [{ inmet: "Centro Goiano", defesa: TOWN }, {}, [], [], [], [], ""];
    const store = { data: { app, sent }, markSent: (k, step, phones) => (sent[k] = { ...(sent[k] || {}), [step]: iso(duration.relogio), targets: phones }), wasSent: (k) => !!sent[k], received() {} };
    home = { index: null, changed() {}, naoAvisar: () => quietOf(null, null), posicao: null, agenda: { todos: () => ["mobile_app_ana"], envia: async (phones, title, message, tagName, data) => pushed.push({ phones, title, message, tagName, data }) } };
    const get = async (url) => {
      asked.push(url);
      if (down && url.includes(down)) return { ok: false, status: 503 };
      if (url === "http://inmet") return { ok: true, text: async () => rss() };
      if (url === "http://alertas") return { ok: true, body: [new TextEncoder().encode(feed(alertList))] };
      if (url.endsWith("/metadados")) return { ok: true, json: async () => [{ centroide: { latitude: -16.7, longitude: -49.4 } }] };
      return { ok: true, json: async () => CITIES.map(([id, name, region]) => ({ "municipio-id": Number(id), "municipio-nome": name, "mesorregiao-nome": region })) };
    };
    duration = new Weather({ store, log: { warn: (m) => warnings.push(m) }, home, url: "http://inmet", alertsUrl: "http://alertas", ibgeUrl: "http://ibge", buscar: get });
  });
  const tick = (t) => ((duration.relogio = t), duration.tick(t));

  it("o alto toca uma vez no celular de todos e fica no Agora até acabar; o moderado, não", async () => {
    alertList = [alert("7/2026", at(9), at(13)), alert("8/2026", at(9), at(13), { severity: "Moderate", event: "VENDAVAL" })];
    await tick(at(10));
    assert.deepEqual(pushed.map((p) => [p.title, p.message, p.tagName]), [["⚠️ Chuva forte: alerta da Defesa Civil", "Até hoje às 13:00. Risco de alagamento & queda de árvores. Fonte: Defesa Civil Estadual de Goiás.", "cronologia-defesa-7-2026"]]);
    assert.match(pushed[0].data.url, /^https:\/\/www\.gov\.br\//);
    await tick(at(10, 31));
    assert.equal(pushed.length, 1);
    assert.deepEqual(duration.indice(at(11)).avisos.map((a) => [a.id, a.fonte, a.fazer]), [["7-2026", "defesa", "Ligue 199."]]);
    assert.deepEqual(duration.indice(at(14)).avisos, []);
    assert.equal(duration.indice(at(11)).defesaMuda, false);
  });
  it("o que só prorroga não toca de novo; o mais grave e o de outro tipo tocam; o que demora espera a manhã", async () => {
    alertList = [alert("1", at(9), at(13))];
    await tick(at(10));
    alertList = [...alertList, alert("2", at(12), at(16)), alert("3", at(12), at(16), { severity: "Extreme" }), alert("4", at(12), at(16), { event: "GRANIZO" })];
    await tick(at(10, 31));
    assert.deepEqual(pushed.map((p) => p.tagName), ["cronologia-defesa-1", "cronologia-defesa-3", "cronologia-defesa-4"]);
    pushed.length = 0;
    alertList = [alert("5", at(9, 0, 29), at(12, 0, 29), { event: "VENDAVAL" })];
    await tick(at(23));
    assert.equal(pushed.length, 0);
    await tick(at(7, 0, 29));
    assert.deepEqual(pushed.map((p) => p.tagName), ["cronologia-defesa-5"]);
  });
  it("o do estado todo vale pelo meio da cidade ou pela posição da casa; sem o IBGE, só pela casa", async () => {
    const square = (lat, lon) => [[-1, -1], [-1, 1], [1, 1], [1, -1]].map(([y, x]) => `${lat + y / 10},${lon + x / 10}`).join(" ");
    alertList = [alert("1", at(9), at(13), { codes: [], shapes: [square(-16.7, -49.4)] }), alert("2", at(9), at(13), { codes: [], shapes: [square(-16.9, -49.7)], event: "VENDAVAL" })];
    await tick(at(10));
    assert.deepEqual(duration.indice(at(10)).avisos.map((a) => a.id), ["1"]);
    home.posicao = { lat: -16.9, lon: -49.7 };
    await tick(at(10, 31));
    assert.deepEqual(duration.indice(at(10, 31)).avisos.map((a) => a.id), ["1", "2"]);
    assert.equal(asked.filter((u) => u.endsWith("/metadados")).length, 1, "o meio da cidade é perguntado uma vez");
    duration.centros.clear();
    down = "metadados";
    await tick(at(11, 2));
    assert.deepEqual(duration.indice(at(11, 2)).avisos.map((a) => a.id), ["2"]);
  });
  it("sem uma leitura boa há mais de 6 horas, o Agora diz de quem são os avisos que não chegam", async () => {
    await tick(at(10));
    down = "alertas";
    await tick(at(10, 31));
    assert.equal(duration.indice(at(15)).silent, undefined);
    assert.deepEqual(duration.indice(at(17)).silent, [{ fonte: "da Defesa Civil", desde: at(10) }]);
    down = "http";
    await tick(at(17));
    assert.deepEqual(duration.indice(at(17)).silent.map((x) => x.fonte), ["do INMET", "da Defesa Civil"]);
    down = "";
    await tick(at(17, 6));
    assert.equal(duration.indice(at(17, 6)).silent, undefined, "voltou");
  });
  it("a lista que mudou de formato: a tela diz desde quando, em 1 hora, e a de antes e o INMET continuam", async () => {
    alertList = [alert("1", at(9), at(20))];
    await tick(at(10));
    const { buscar: fetch } = duration;
    duration.buscar = async (url) => (url === "http://alertas" ? { ok: true, body: [new TextEncoder().encode("<rss><item/></rss>")] } : fetch(url));
    await tick(at(10, 31));
    assert.deepEqual(duration.indice(at(10, 40)).defesaMuda, { desde: at(10), mudou: true });
    assert.equal(duration.indice(at(10, 40)).silent, undefined);
    const ix = duration.indice(at(11, 10));
    assert.deepEqual([ix.silent, ix.avisos.length, ix.mudo], [[{ fonte: "da Defesa Civil", desde: at(10), mudou: true }], 1, false]);
    duration.buscar = fetch;
    await tick(at(11, 15));
    assert.deepEqual([duration.indice(at(11, 15)).defesaMuda, duration.indice(at(11, 15)).silent], [false, undefined]);
  });
  it("o endereço vem da tabela", async () => {
    try {
      useAddresses({ civil_defense_alerts: "https://novo.mdr.gov.br/alertas" });
      duration.alertsUrl = "";
      await tick(at(10));
      assert.ok(asked.some((url) => url === "https://novo.mdr.gov.br/alertas"));
    } finally {
      useAddresses(addresses.data);
    }
  });
  it("fora do ar: o registro diz uma vez, a lista de antes vale e a tela avisa depois de 3 horas; trocar de cidade zera", async () => {
    alertList = [alert("1", at(9), at(20))];
    await tick(at(10));
    down = "alertas";
    await tick(at(10, 31));
    await tick(at(10, 37));
    assert.deepEqual(warnings, ["Alertas da Defesa Civil: a Defesa Civil respondeu 503"]);
    assert.equal(duration.indice(at(11)).avisos.length, 1);
    assert.deepEqual([duration.indice(at(11)).defesaMuda, duration.indice(at(14)).defesaMuda], [false, { desde: at(10) }]);
    app.defesa = { ibge: "5221601", nome: "Uruaçu" };
    assert.deepEqual(duration.indice(at(11)).avisos, []);
    app.defesa = undefined;
    asked.length = 0;
    await duration.mudou();
    assert.ok(!asked.includes("http://alertas"), "sem cidade, não pergunta");
  });
  it("a cidade guardada: só com o código do IBGE e o nome", () => {
    const store = new Store(fs.mkdtempSync(path.join(os.tmpdir(), "tempo-")), { info() {}, warn() {}, error() {} });
    const kept = (defesa) => (store.setApp({ defesa }), store.data.app.defesa);
    assert.deepEqual(kept({ ibge: 5200050, nome: "  Abadia de Goiás ", outro: 1 }), TOWN);
    for (const bad of [{ ibge: "52", nome: "X" }, { ibge: "5200050", nome: " " }, { ibge: "5200050" }, "Goiânia", null]) assert.equal(kept(bad), undefined);
  });
  it("as cidades são as da região, com a que o IBGE ainda não pôs em nenhuma; o estado é perguntado uma vez", async () => {
    assert.deepEqual(await duration.cities("Centro Goiano"), [{ ibge: "5200050", nome: "Abadia de Goiás" }, { ibge: "5299999", nome: "Cidade Nova" }]);
    assert.deepEqual((await duration.cities("Norte Goiano")).map((c) => c.nome), ["Uruaçu", "Cidade Nova"]);
    assert.deepEqual(asked, ["http://ibge/v1/localidades/estados/GO/municipios?view=nivelado"]);
    assert.equal((await duration.cities("Distrito Federal")).length, 3, "o estado de uma região só");
    assert.deepEqual(await duration.cities("Atlântida"), []);
    down = "ibge";
    await assert.rejects(duration.cities("Agreste Sergipano"), /IBGE respondeu 503/);
  });
});
