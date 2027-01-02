// O tempo na agenda, nas beiradas: de quanto em quanto se lê, até quando uma leitura vale, a ordem dos avisos de perigo, a hora de tocar e a mensagem da chuva.
import { beforeEach, describe, it } from "node:test";
import assert from "node:assert/strict";
import { at } from "./helpers.mjs";
import { eventTime } from "../rootfs/app/helpers/event-weather.js";
import { Weather } from "../rootfs/app/integrations/weather.js";
import { CalendarNotifies } from "../rootfs/app/services/calendar-notices.js";
import { quietOf } from "../rootfs/app/services/house-hours.js";

const MIN = 60000;
const H = 60 * MIN;
const REGION = "Sul Goiano";
const CITY = { ibge: "5208707", nome: "Goiânia" };
const no = (day, h, m = 0) => at(2026, 12, day, h, m).getTime();
const iso = (t) => new Date(t).toISOString();

let app, sent, marks, toPhones, asked, evs, store, home, w, forecast;
beforeEach(() => {
  [app, sent, marks, toPhones, asked, evs] = [{ people: { Ana: { cal: "calendar.ana" } } }, {}, [], [], [], {}];
  forecast = { hourly: [], daily: [] };
  store = {
    data: { app, sent, checks: {}, avisar: {}, calendars: {} }, save() {}, received() {},
    markSent(k, stage, phones) { marks.push([k, phones]); sent[k] = { ...(sent[k] || {}), [stage]: iso(store.now), targets: phones }; },
    wasSent: (k) => !!sent[k],
  };
  home = {
    naoAvisar: () => quietOf(null, null), ha: { send: async (m) => (asked.push(m.service_data.type), { response: { "weather.casa": { forecast: forecast[m.service_data.type] } } }) },
    index: { people: [{ name: "Ana" }] }, persons: new Map(), tracked: new Map(), track: (c) => home.tracked.set(c, 1), calReg: () => ({}),
    calState: () => new Map([["calendar.ana", { attributes: {} }]]), features: () => 7, phonesOf: () => ["mobile_app_ana"], ownPhones: () => ["mobile_app_ana"], eventosDe: (c) => evs[c] || [], changed() {},
  };
  const log = { info() {}, warn() {} };
  home.agenda = new CalendarNotifies({ store, log, home, mandar: async (_phone, a) => toPhones.push(a) });
  w = new Weather({ store, log, home, url: "http://inmet", buscar: async () => { throw new Error("fora do ar"); } });
  w.estados([{ entity_id: "weather.casa", state: "sunny", attributes: { supported_features: 3 } }]);
});
const notice = (id, grau, from, until, more = {}) => ({ id, evento: `Aviso ${id}`, grau, inicio: from, fim: until, texto: "Chuva forte.", regioes: [REGION], ...more });
/** As leituras já feitas: só o que se manda e se mostra com elas. */
const notices = (...list) => {
  app.inmet = REGION;
  w.avisos = list;
  w.le = async () => false;
};
const tick = (now) => {
  store.now = now;
  return w.tick(now);
};

describe("De quanto em quanto se lê", () => {
  it("a previsão, de meia em meia hora, também quando os avisos são lidos a cada hora", async () => {
    Object.assign(app, { tempo_on: true, tempo_cada: 60 });
    const reads = [];
    for (let m = 0; m <= 90; m += 1) {
      const before = asked.length;
      await tick(no(28, 10) + m * MIN);
      if (asked.length > before) reads.push(m);
    }
    assert.deepEqual(reads, [0, 30, 60, 90]);
    assert.equal(w.cada("previsao"), 30 * MIN);
    assert.equal(w.cada("inmet"), 60 * MIN);
  });

  it("outra previsão escolhida na casa é lida na hora; a mesma, não", async () => {
    app.tempo_on = true;
    await tick(no(28, 10));
    w.estados([{ entity_id: "weather.casa", state: "rainy", attributes: { supported_features: 3 } }]);
    await tick(no(28, 10, 1));
    assert.equal(asked.length, 2, "por hora e por dia, uma vez só");
    w.estados([{ entity_id: "weather.antes", state: "rainy", attributes: { supported_features: 3 } }]);
    await tick(no(28, 10, 2));
    assert.equal(asked.length, 4);
  });

  it("a leitura vale três horas, e a que vem com um pedaço faltando não inventa zero", async () => {
    app.tempo_on = true;
    forecast.hourly = [null, { datetime: "sem data" }, { datetime: iso(no(28, 11)), temperature: null, precipitation_probability: "", precipitation: "2.5" }];
    await tick(no(28, 10));
    assert.deepEqual(w.prev.horas, [[no(28, 11), null, null, 2.5, ""]]);
    assert.equal(w.recent(no(28, 13) - 1), true);
    assert.equal(w.recent(no(28, 13)), false);
  });
});

describe("Os avisos de perigo na tela", () => {
  it("o mais grave primeiro e, entre iguais, o que começa antes; o que acabou agora sai", () => {
    notices(notice("c", 2, no(28, 15), no(28, 20)), notice("b", 2, no(28, 12), no(28, 20)), notice("a", 3, no(28, 18), no(28, 20)), notice("fim", 3, no(28, 8), no(28, 11)), notice("leve", 1, no(28, 8), no(28, 20)));
    assert.deepEqual(w.indice(no(28, 11)).avisos.map((a) => a.id), ["a", "b", "c"]);
    assert.deepEqual(w.ofRegion(REGION, no(28, 11)).map((a) => a.id), ["a", "b", "c", "leve"]);
  });
  it("os da cidade entram na mesma ordem, e o que acabou agora também sai", () => {
    notices(notice("região", 2, no(28, 12), no(28, 20)));
    app.defesa = CITY;
    w.alertas = { ibge: CITY.ibge, lista: [notice("fim", 3, no(28, 8), no(28, 11)), notice("cidade", 3, no(28, 13), no(28, 20))] };
    assert.deepEqual(w.indice(no(28, 11)).avisos.map((a) => a.id), ["cidade", "região"]);
  });
  it("quanto pesa uma leitura: o da região mais o da cidade, se ela foi escolhida", () => {
    notices();
    assert.equal(w.indice(no(28, 11)).leitura, 0);
    w.peso = { inmet: 1000, defesa: 300 };
    assert.equal(w.indice(no(28, 11)).leitura, 1000, "sem a cidade, a Defesa Civil não é lida");
    app.defesa = CITY;
    assert.equal(w.indice(no(28, 11)).leitura, 1300);
    w.peso = { defesa: 300 };
    assert.equal(w.indice(no(28, 11)).leitura, 300);
  });
  it("sem leitura boa: a tela diz depois de três horas, e o Agora depois de seis", () => {
    notices();
    w.dito = { ...w.dito, inmet: "fora do ar" };
    w.em = { ...w.em, inmet: no(28, 8) };
    assert.equal(w.indice(no(28, 11)).mudo, false);
    assert.deepEqual(w.indice(no(28, 11) + 1).mudo, { desde: no(28, 8) });
    assert.equal(w.indice(no(28, 14)).silent, undefined);
    assert.equal(w.indice(no(28, 14) + 1).silent.length, 1);
  });
});

describe("A hora de tocar", () => {
  const plays = async (from, now) => {
    notices(notice("a", 2, from, from + 5 * H));
    await tick(now);
    return toPhones.length;
  };
  it("um dia antes toca; um minuto antes disso, ainda não", async () => {
    assert.equal(await plays(no(29, 10), no(28, 9, 59)), 0);
    assert.equal(await plays(no(29, 10), no(28, 10)), 1);
  });
  it("no Não avisar entre, espera; faltando três horas, toca mesmo assim", async () => {
    home.naoAvisar = () => quietOf({ de: "22:00", ate: "07:00" }, null);
    assert.equal(await plays(no(29, 5), no(29, 1, 59)), 0);
    assert.equal(await plays(no(29, 5), no(29, 2)), 1);
  });
  it("o mesmo aviso que dura dias toca uma vez, e a marca é renovada só depois de um dia", async () => {
    notices(notice("a", 2, no(28, 10), no(31, 10)));
    await tick(no(28, 10));
    assert.deepEqual(marks.map(([, p]) => p), [["mobile_app_ana"]]);
    await tick(no(28, 22));
    await tick(no(29, 10));
    assert.equal(marks.length, 1);
    await tick(no(29, 10, 1));
    assert.deepEqual(marks.at(-1)[1], [], "só a marca, sem celular");
    assert.equal(marks.length, 2);
    await tick(no(29, 12));
    assert.equal(marks.length, 2);
    assert.equal(toPhones.length, 1);
  });
  it("o alerta que começa quando o outro acaba é a continuação dele; o que começa depois toca", async () => {
    app.defesa = CITY;
    w.le = async () => false;
    const same = { evento: "Tempestade", quem: "Defesa Civil" };
    w.alertas = { ibge: CITY.ibge, lista: [notice("1", 2, no(28, 10), no(28, 14), same)] };
    await tick(no(28, 10));
    w.alertas.lista.push(notice("2", 2, no(28, 14), no(28, 18), same));
    await tick(no(28, 11));
    assert.equal(toPhones.length, 1);
    w.alertas.lista.push(notice("3", 2, no(28, 18, 1), no(28, 22), same));
    await tick(no(28, 12));
    assert.equal(toPhones.length, 2);
  });
});

describe("A chuva de amanhã", () => {
  const ev = (summary, h, more = {}) => ({ uid: summary, summary, start: iso(no(29, h)), end: iso(no(29, h + 1)), ...more });
  const rain = (h, chance) => ({ datetime: iso(no(29, h)), temperature: 24, precipitation_probability: chance, condition: chance > 50 ? "rainy" : "sunny" });
  beforeEach(() => {
    app.chuva_vespera = true;
    forecast.hourly = Array.from({ length: 24 }, (_, h) => rain(h, h >= 15 && h < 20 ? 90 : 0));
  });

  it("um compromisso só: o nome e a hora dele; o do sol não entra", async () => {
    evs["calendar.ana"] = [ev("Caminhada", 8), ev("Churrasco", 15, { location: "Praça\n Central" })];
    await tick(no(28, 18));
    assert.equal(toPhones.length, 1);
    assert.equal(toPhones[0].title, "🌧️ Chuva amanhã às 15h");
    assert.equal(toPhones[0].message, "Churrasco, às 15:00 · Praça Central");
  });
  it("dois já são os compromissos, um por linha", async () => {
    evs["calendar.ana"] = [ev("Jogo", 18), ev("Churrasco", 15)];
    await tick(no(28, 18));
    assert.equal(toPhones[0].title, "🌧️ Chuva nos compromissos de amanhã");
    assert.equal(toPhones[0].message, "15:00 Churrasco: chuva às 15h\n18:00 Jogo: chuva às 18h");
  });
});

describe("O tempo na hora do compromisso", () => {
  const hour = (h, chance, mm = null, how = "cloudy") => [no(28, h), 20 + h, chance, mm, how];
  const at2 = (from, to) => ({ start: new Date(from), end: new Date(to) });
  const prev = { horas: [hour(14, 0), hour(15, 49), hour(16, 50), hour(17, 90)], dias: [["2026-12-28", 30, 18, 80, null, "rainy"], ["2026-12-29", 29, 17, 10, null, "sunny"]] };

  it("chove com 50% ou mais e, sem a chance, com dois décimos de milímetro na hora", () => {
    assert.equal(eventTime(prev, at2(no(28, 14), no(28, 18)), no(28, 10)).hora, no(28, 16));
    const rain = (mm) => eventTime({ horas: [hour(14, null, mm)] }, at2(no(28, 14), no(28, 15)), no(28, 10)).chove;
    assert.deepEqual([rain(0.2), rain(0.19), rain(0)], [true, false, false]);
  });
  it("o que acabou agora já passou; o lembrete sem duração vale até a hora dele", () => {
    const now = no(28, 14);
    assert.equal(eventTime(prev, at2(no(28, 13), now), now), null);
    assert.equal(eventTime(prev, at2(no(28, 15), no(28, 15)), now).graus, 35);
    assert.equal(eventTime(prev, at2(now, now), now), null);
    assert.equal(eventTime(prev, at2(no(28, 15), no(28, 13)), now), null, "o que acaba antes de começar");
  });
  it("até 12 horas, hora por hora; o mais comprido e o de dia todo, pelo dia", () => {
    assert.equal(eventTime(prev, at2(no(28, 14), no(29, 2)), no(28, 10)).dia, undefined);
    assert.equal(eventTime(prev, at2(no(28, 14), no(29, 2, 1)), no(28, 10)).dia, true);
    const all = eventTime(prev, { start: "2026-12-28", end: "2026-12-29" }, no(27, 10));
    assert.deepEqual([all.dia, all.chove, all.max, all.min], [true, true, 30, 18]);
  });
  it("a chuva de quando ele começa no meio da hora é dita na hora cheia", () => {
    assert.equal(eventTime(prev, at2(no(28, 16, 30), no(28, 18)), no(28, 10)).hora, no(28, 16));
    assert.equal(eventTime({ ...prev, horas: [hour(16, 90)] }, at2(no(28, 16, 30), no(28, 17)), no(28, 10)).hora, no(28, 16));
  });
});
