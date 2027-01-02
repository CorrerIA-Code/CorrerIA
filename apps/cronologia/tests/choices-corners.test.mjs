// O horário livre, os sensores de saúde e os documentos pela conversa, e as páginas de fora, nas beiradas.
import { afterEach, beforeEach, describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { at, tmpDir } from "./helpers.mjs";
import { liveTools } from "./live-tools.mjs";
import { itemList } from "../rootfs/app/ai/definitions.js";
import { dangerRows } from "../rootfs/app/ai/weather-options.js";
import { PARTS, dialogsText, freeList } from "../rootfs/app/services/free-time.js";
import { buildDescription, useDayParts } from "../rootfs/app/services/kinds.js";
import { sonoDeAntes } from "../rootfs/app/services/old-health-sensors.js";
import { SentNotices } from "../rootfs/app/data/sent-notices.js";
import { HouseChoices } from "../rootfs/app/integrations/house-choices.js";
import { cleanSheets } from "../rootfs/app/integrations/how-to.js";
import { checkPages } from "../rootfs/app/services/outside-pages.js";
import { routinesAt } from "../rootfs/app/services/routines-at.js";
import { whenText } from "../rootfs/app/services/send-invite.js";

const NOW = at(2026, 11, 3, 10, 0); // terça
beforeEach(() => mock.timers.enable({ apis: ["Date"], now: NOW.getTime() }));
afterEach(() => mock.timers.reset());
const house = (o = {}) => liveTools({ now: () => NOW, ...o });

describe("O horário livre", () => {
  const D = (h, m = 0, d = 4) => at(2026, 11, d, h, m);
  const day = D(0);
  const free = (events = [], more = {}) => freeList({ eventos: events.map(([a, b, diaTodo]) => ({ inicio: a, fim: b, diaTodo: !!diaTodo, titulo: "x" })), de: day, ate: D(0, 0, 5), parte: "tarde", ...more })[0];
  const windows = (...a) => free(...a).janelas;

  it("sobra o que fica entre um compromisso e outro, e nada de vazio quando um encosta no outro", () => {
    assert.deepEqual(windows(), [[720, 1080]], "a tarde inteira: do meio-dia às 18h");
    assert.deepEqual(windows([[D(13), D(14)], [D(14), D(15)]]), [[720, 780], [900, 1080]]);
    assert.deepEqual(windows([[D(12), D(13)], [D(17), D(18)]]), [[780, 1020]], "encostado no começo e no fim");
    assert.deepEqual(windows([[D(11), D(19)]]), []);
    assert.deepEqual(windows([[D(13), D(17)], [D(14), D(15)]]), [[720, 780], [1020, 1080]], "um dentro do outro");
  });
  it("hoje, só o que ainda vem; sem dizer a hora, e à meia-noite, o dia inteiro", () => {
    assert.deepEqual(windows([], { agora: D(15) }), [[900, 1080]]);
    assert.deepEqual(windows([], { agora: day }), [[720, 1080]]);
    assert.deepEqual(windows([], { agora: null }), [[720, 1080]]);
    assert.deepEqual(windows([], { agora: D(15, 0, 3) }), [[720, 1080]], "o dia de amanhã");
  });
  it("o aniversário não ocupa o dia, nem no dia de 25 horas; a viagem de dois dias ocupa", () => {
    const birthday = free([[day, D(0, 0, 5), true]]);
    assert.deepEqual([birthday.janelas.length, birthday.junto], [1, ["x"]]);
    assert.deepEqual(free([[day, D(1, 0, 5), true]]).junto, ["x"], "o dia em que o relógio volta uma hora");
    const trip = free([[day, D(0, 0, 6), true]]);
    assert.deepEqual([trip.janelas, trip.junto], [[], []]);
  });
  it("meia hora exata ainda é dita; menos, não", () => {
    assert.equal(dialogsText([[480, 510], [600, 629], [720, 1320]]), "08:00–08:30, 12:00–22:00");
  });
  it("combina-se até as 22h; na casa em que a noite começa às 21h, até o fim dela", () => {
    const until = (noite) => {
      useDayParts({ manha: "06:00", tarde: "12:00", noite });
      return PARTS[0].ate;
    };
    try {
      assert.equal(until("20:59"), 22 * 60);
      assert.ok(until("21:00") > 22 * 60);
    } finally {
      useDayParts(null);
    }
    assert.equal(PARTS[1].bom, 9 * 60);
  });
});

describe("Os documentos e as medidas pela conversa", () => {
  const docs = (n) => Array.from({ length: n }, (_, i) => ({ id: `d${String(i).padStart(5, "0")}a`, t: "outro", nome: `Papel ${i}`, vence: "" }));
  it("cabem cinco mil documentos; com a lista cheia, mudar um que existe ainda pode", async () => {
    const h = house({ app: { documentos: { on: true }, people: { Ana: { docs: docs(4999) } } } });
    const save = (o) => h.ask("guardar_documento", { pessoa: "Ana", vence: "2027-05-10", ...o });
    await save({ documento: "passaporte" });
    await assert.rejects(save({ documento: "identidade" }), /Até 5000 documentos/);
    await save({ documento: "passaporte", vence: "2028-05-10" });
    assert.equal(h.store.data.app.people.Ana.docs.find((d) => d.t === "passaporte").vence, "2028-05-10");
  });
  it("só o visto, o seguro e o outro têm nome; o passaporte não guarda o que veio a mais", async () => {
    const h = house({ app: { documentos: { on: true } } });
    await h.ask("guardar_documento", { pessoa: "Ana", documento: "passaporte", nome: "Azul", vence: "2027-05-10" });
    await h.ask("guardar_documento", { pessoa: "Ana", documento: "visto", nome: "Chile", vence: "2027-05-10" });
    await h.ask("guardar_documento", { pessoa: "Ana", documento: "visto", novo: true, vence: "2027-06-10" });
    assert.deepEqual(h.store.data.app.people.Ana.docs.map((d) => [d.t, d.nome]), [["passaporte", undefined], ["visto", "Chile"], ["visto", undefined]]);
  });
  it("a casa sem férias lê os documentos", async () => {
    const h = house({ app: { documentos: { on: true }, people: { Ana: { docs: [{ id: "dabcd1", t: "passaporte", vence: "2027-05-10" }] } } } });
    assert.match(JSON.stringify(await h.ask("documentos")), /2027-05-10|10\/05\/2027/);
  });
  it("as medidas de 1 a 3650 dias, e quantas ficaram de fora das sessenta", async () => {
    const h = house({ app: { medidas: { on: true } } });
    const many = (n) => Array.from({ length: n }, (_, i) => ({ id: `m${i}`, t: "peso", v: 70, em: new Date(NOW.getTime() - (i + 1) * 60000).toISOString() }));
    const ask = async (n, dias) => {
      h.home.medidas.de = (name) => (name === "Ana" ? many(n) : []);
      return (await h.ask("medidas", { pessoa: "Ana", ...(dias === undefined ? {} : { dias }) })).pessoas[0];
    };
    assert.equal("ha_mais" in (await ask(60)), false);
    const r = await ask(61, 3650);
    assert.deepEqual([r.medidas.length, r.ha_mais], [60, 1]);
    assert.equal((await ask(3, 1)).medidas.length, 3);
    for (const bad of [0, 3651, 1.5, "30"]) await assert.rejects(ask(1, bad), /dias: de 1 a 3650/);
  });
  it("escolher o sensor do sono não mexe no das medidas, e o das medidas guarda o que já estava ligado", async () => {
    const make = (app) => {
      const h = house({ app });
      h.home.medidas.sensoresPara = async (group) => ({ opcoes: group === "sono" ? { dormiu: [{ id: "sensor.sono", nome: "Sono" }] } : { peso: [{ id: "sensor.balanca", nome: "Balança" }] } });
      return h;
    };
    const h = make({ medidas: { on: true, celular: true, sensores: { Beto: { peso: "sensor.outro" } } }, sono_sensores: { Beto: { dormiu: "sensor.beto" } } });
    await h.ask("mudar_opcoes", { sensor_de_saude: { pessoa: "Ana", campo: "dormiu", sensor: "Sono" } });
    assert.deepEqual(h.store.data.app.sono_sensores, { Beto: { dormiu: "sensor.beto" }, Ana: { dormiu: "sensor.sono" } });
    await h.ask("mudar_opcoes", { sensor_de_saude: { pessoa: "Ana", campo: "peso", sensor: "sensor.balanca" } });
    assert.deepEqual(h.store.data.app.medidas, { on: true, celular: true, sensores: { Beto: { peso: "sensor.outro" }, Ana: { peso: "sensor.balanca" } } });
    const first = make({});
    await first.ask("mudar_opcoes", { sensor_de_saude: { pessoa: "Ana", campo: "peso", sensor: "Balança" } });
    assert.deepEqual(first.store.data.app.medidas.sensores, { Ana: { peso: "sensor.balanca" } });
    const both = make({});
    await both.ask("mudar_opcoes", { medidas: true, sensor_de_saude: { pessoa: "Ana", campo: "peso", sensor: "Balança" } });
    assert.equal(both.store.data.app.medidas.on, true, "ligadas no mesmo pedido");
  });
  it("o aparelho que não diz a hora de acordar não vira o de ninguém pelo nome", () => {
    const ent = (ei, di, tk) => ({ ei, di, tk, pl: "google_health" });
    const ents = { entities: [ent("sensor.a_leve", "d1", "sleep_light"), ent("sensor.b_fim", "d2", "sleep_end_time")] };
    const devs = [{ id: "d1", name: "Ana" }, { id: "d2", name: "Beto" }];
    assert.deepEqual(sonoDeAntes(ents, devs, ["Ana", "Beto"], {}), { Beto: { fim: "sensor.b_fim" } });
  });
});

describe("O perigo e as páginas de fora", () => {
  it("o aviso que começa agora já vale, em vermelho; o de daqui a um minuto, sem cor", () => {
    const now = NOW.getTime();
    const notice = (inicio) => ({ evento: "Tempestade", grau: 2, inicio, fim: now + 3600000, texto: "" });
    assert.deepEqual(dangerRows({ avisos: [notice(now), notice(now + 60000)] }, now).map((r) => r.l.tom), ["atrasado", undefined]);
  });
  it("mudar a região tira a cidade, que era da de antes; a mesma região a deixa; e quem não tinha cidade continua sem", async () => {
    const city = { ibge: "5221601", nome: "Uruaçu" };
    const after = async (app, tempestade) => {
      const h = house({ app });
      await h.ask("avisos", { tempestade });
      return h.store.data.app.defesa ?? null;
    };
    assert.deepEqual(await after({ inmet: "Norte Goiano", defesa: city }, "Norte Goiano"), city);
    assert.equal(await after({ inmet: "Norte Goiano", defesa: city }, "Sul Goiano"), null);
    assert.equal(await after({ inmet: "Norte Goiano" }, "Sul Goiano"), null);
  });
  it("o endereço de uma página: até trezentas letras, no site certo, ou vazio", () => {
    const base = { esocial: "", ms365_calendar: "", inmet_page: "" };
    const long = (n) => `https://www.gov.br/${"a".repeat(n - 19)}`;
    checkPages(base);
    checkPages({ ...base, esocial: long(300) });
    for (const bad of [long(301), "http://www.gov.br/x", "https://gov.br.exemplo.com/", "https://ana@www.gov.br/", 7, undefined]) assert.throws(() => checkPages({ ...base, esocial: bad }), /a página esocial/);
    for (const bad of [null, undefined, {}]) assert.throws(() => checkPages(bad), /a página/);
  });
  it("a folha do Como se faz fica guardada com a chave de até 600 letras", () => {
    const key = (n) => `calendar.casa|${"u".repeat(n - 14)}`;
    const sheet = { id: "f1", titulo: "Como se faz" };
    assert.deepEqual(Object.keys(cleanSheets({ [key(600)]: sheet, [key(601)]: sheet, "calendar.casa|": sheet })), [key(600)]);
  });
  it("com o placar desligado, só as recompensas mudam de texto, e só elas ficam com menos campos", () => {
    const fields = (on, name) => Object.keys(itemList({ placar: on }).find((t) => t.nome === name).entrada.properties);
    assert.deepEqual(fields(false, "recompensas"), ["ligado", "participantes"]);
    assert.ok(fields(true, "recompensas").length > 2);
    for (const name of ["criar_compromisso", "agenda", "ferias"]) assert.ok(fields(false, name).length > 2 || name === "ferias", name);
    assert.ok(fields(false, "criar_compromisso").includes("titulo"));
  });
});

describe("O convite, a escolha do CorrerIA e a hora que já passou", () => {
  it("a festa que passa da meia-noite tem um dia só; a de doze horas ou mais, dois", () => {
    const text = (fim) => whenText({ inicio: at(2026, 11, 7, 20), fim }, NOW);
    assert.equal(text(at(2026, 11, 8, 7, 59)), "Sábado, 7 de novembro, das 20:00 às 07:59");
    assert.equal(text(at(2026, 11, 8, 8)), "De sábado, 7 de novembro, às 20:00, até domingo, 8 de novembro, às 08:00");
  });
  it("o arquivo do CorrerIA com nada dentro vale como casa sem escolha", () => {
    const dir = tmpDir("cronologia-choices-");
    try {
      fs.mkdirSync(path.join(dir, "correria"));
      const read = (text) => (fs.writeFileSync(path.join(dir, "correria", "casa.json"), text), new HouseChoices(dir).read());
      for (const none of ["null", "7", '"x"', "{pela metade"]) assert.deepEqual(read(none), {}, none);
      assert.deepEqual(read('{"nao_avisar":{"de":"22:00","ate":"07:00"}}').nao_avisar, { de: "22:00", ate: "07:00" });
    } finally {
      fs.rmSync(dir, { recursive: true, force: true });
    }
  });
  it("o aviso anotado por uma versão de antes, sem os celulares, junta os de agora", () => {
    const sent = new (SentNotices(Object))();
    Object.assign(sent, { data: { sent: { a: { on: "2026-11-01T10:00:00Z" } } }, save() {} });
    sent.markSent("a", "late", ["cel_ana", "cel_ana"]);
    assert.deepEqual(sent.data.sent.a.targets, ["cel_ana"]);
  });
  it("as rotinas de uma hora que já passou: com os feriados e as férias da casa, e sem nada feito em parte", () => {
    const at2 = at(2026, 11, 2, 20).getTime(); // Finados
    const list = (app) => {
      const h = house({ app });
      h.criar({ summary: "Lixo", start: "2026-11-02", end: "2026-11-03", rrule: "FREQ=DAILY", description: buildDescription({ kind: "rotina", who: "Ana", skipHolidays: true }) });
      h.store.data.parts = undefined;
      return routinesAt(h.home, at2).filter((r) => r.summary === "Lixo" && !r.yesterday).length;
    };
    assert.deepEqual([list({}), list({ feriados: false }), list({ feriados: false, away: { from: "2026-11-01", to: "2026-11-05" } })], [0, 1, 0]);
  });
});
