// data/bring-back.js: os eventos do app voltam aos calendários no Restaurar e no Importar, sem criar em dobro. Antes, o backup só trazia os pontos, as
// marcações e os ajustes. A casa é a de mentira (frontend/preview/fake-calendars.js).
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { createCalendars } from "../frontend/preview/fake-calendars.js";
import { seriesOf, doApp, dataFollows, dayOf } from "../rootfs/app/data/series.js";
import { fileEvents, createSeries, restoreEvents, MAX_EVENTS } from "../rootfs/app/data/bring-back.js";
import { occurrenceKey, ymdOf, isoWithOffset } from "../rootfs/app/services/kinds.js";

const fromHere = (n, years = 0) => {
  const t = new Date();
  return new Date(t.getFullYear() + years, t.getMonth(), t.getDate() + n);
};
const day = (n) => ymdOf(fromHere(n));
const UNTIL = day(399);

/** Uma casa: o modelo dos calendários e as funções que o server.js dá ao bring-back.js. */
function homeOf(model = createCalendars()) {
  const sentList = [];
  const home = {
    modelo: model,
    mandadas: sentList,
    calendarios: () => model.ids().map((id) => ({ id, responde: true, nomes: [model.calendars[id].name] })),
    pode: (id) => model.calendars[id].features,
    ler: async (id, since = Infinity) => model.occurrences(id, Math.min(+fromHere(0, -1), since), +fromHere(400)),
    mandar: async ({ type, entity_id, event, ...msg }) => {
      sentList.push({ type, entity_id, event, ...msg });
      if (type === "calendar/event/create") model.create(entity_id, { ...event, start: event.dtstart, end: event.dtend });
      else model.remove(entity_id, msg);
    },
    ate: UNTIL,
    espera: async () => {},
    log: { info() {}, warn() {} },
  };
  return home;
}
const backup = async (home) => {
  const cals = [];
  for (const { id, nomes: names } of home.calendarios()) cals.push({ entity_id: id, name: names[0], events: doApp(seriesOf(await home.ler(id), { ate: UNTIL })) });
  return JSON.parse(JSON.stringify(cals.filter((c) => c.events.length)));
};
const deleteEverything = (home, cals) => cals.forEach((c) => new Set(c.events.map((e) => e.uid)).forEach((uid) => home.modelo.remove(c.entity_id, { uid })));
/** O que o calendário mostra, sem os uids (o Home Assistant dá outros aos eventos criados). */
const shows = async (home, id) => (await home.ler(id)).map((e) => `${e.start} ${e.summary} ${e.rrule || ""} ${e.description || ""}`);

describe("os eventos do app voltam aos calendários", () => {
  it("apagados, voltam todos, cada um uma vez, nos mesmos dias; de novo, nenhum em dobro", async () => {
    const home = homeOf();
    const before = [await shows(home, "calendar.casa"), await shows(home, "calendar.remedios")];
    const cals = await backup(home);
    const n = cals.reduce((s, c) => s + c.events.length, 0);
    assert.ok(n >= 15, `${n} cadastros na casa de mentira`);
    deleteEverything(home, cals);
    assert.equal(doApp(seriesOf(await home.ler("calendar.casa"))).length, 0);
    const v = await restoreEvents(cals, home);
    assert.deepEqual([v.voltaram, v.haviam, v.faltou], [n, 0, []]);
    assert.deepEqual([await shows(home, "calendar.casa"), await shows(home, "calendar.remedios")].map((x) => x.sort()), before.map((x) => x.sort()));
    const another = await restoreEvents(cals, home);
    assert.deepEqual([another.voltaram, another.haviam, another.calendarios], [0, n, []]);
    assert.equal(another.trocas.size, n, "já estão lá, com outro uid: as chaves do backup seguem para eles");
  });
  it("1.222.0: o que mudou pelo app depois do backup (outro uid, outro dia, outro calendário) é o mesmo: não volta, e as marcações seguem", async () => {
    const home = homeOf();
    const cals = await backup(home);
    const n = cals.reduce((s, c) => s + c.events.length, 0);
    const { events } = cals.find((c) => c.entity_id === "calendar.casa");
    const [loose, series] = [events.find((e) => !e.rrule), events.find((e) => e.rrule)];
    for (const e of [loose, series]) home.modelo.remove("calendar.casa", { uid: e.uid });
    const today = {
      [loose.uid]: { cal: "calendar.pessoal", uid: "novo", vezes: new Map([[day(9), day(9)]]) },
      [series.uid]: { cal: "calendar.casa", uid: "nova", vezes: new Map([[day(1), "r1"]]) },
    };
    home.agora = (cal, uid) => (cal === "calendar.casa" && today[uid]) || null;
    const v = await restoreEvents(cals, home);
    assert.deepEqual([v.voltaram, v.haviam, v.parecidos], [0, n, []]);
    const [a, b] = [loose, series].map((e) => v.trocas.get(`calendar.casa|${e.uid}`));
    assert.deepEqual([a.para, a.vezes.get(dayOf(loose.start))], ["calendar.pessoal|novo", `calendar.pessoal|novo|${day(9)}`]);
    assert.deepEqual([b.para, [...b.vezes]], ["calendar.casa|nova", [[day(1), "calendar.casa|nova|r1"]]]);
  });
  it("só o que falta: o que está no calendário não muda, nem o que a pessoa criou depois", async () => {
    const home = homeOf();
    const cals = await backup(home);
    const [one] = cals.find((c) => c.entity_id === "calendar.casa").events;
    home.modelo.remove("calendar.casa", { uid: one.uid });
    home.modelo.create("calendar.casa", { summary: "Varrer o quintal", start: day(1), end: day(2), description: "#rotina" });
    const v = await restoreEvents(cals, home);
    assert.equal(v.voltaram, 1);
    assert.deepEqual(v.calendarios, ["calendar.casa"]);
    assert.deepEqual([...v.trocas.keys()], [`calendar.casa|${one.uid}`], "os outros têm o mesmo uid");
    assert.equal(home.mandadas.length, 1);
    assert.equal(home.mandadas[0].event.uid, undefined);
    assert.ok((await shows(home, "calendar.casa")).some((x) => x.includes("Varrer o quintal")));
  });
  it("as marcações, os pontos e o extrato seguem o evento que voltou, no mesmo dia", async () => {
    const home = homeOf();
    const cals = await backup(home);
    const dishes = (await home.ler("calendar.casa")).filter((e) => e.summary === "Lavar a louça");
    const [yesterday, today] = [day(-1), day(0)].map((d) => dishes.find((e) => e.start === d));
    const [k, k2] = [yesterday, today].map((e) => occurrenceKey("calendar.casa", e));
    deleteEverything(home, cals);
    const { trocas: swaps } = await restoreEvents(cals, home);
    const data = dataFollows(
      {
        checks: { [k]: { at: "x", moved: { cal: "calendar.casa", uid: yesterday.uid }, part: { frac: 0.5, entry: `${k}|parte|1`, id: k }, parts: { id: k, done: 0.5, list: [{ frac: 0.5, entry: `${k}|parte|1` }, { frac: 0.25 }] } }, "todo|a": { at: "x" } },
        parts: { [k2]: { done: 0.5, list: [{ entry: `${k2}|parte|2` }] } },
        sent: { [k]: { on: "x" } },
        score: { entries: [{ key: k }, { key: `${k}|+1` }, { key: "extra|1" }], log: [{ key: k }, { type: "fechou" }] },
      },
      swaps,
    );
    const now = (await home.ler("calendar.casa")).filter((e) => e.summary === "Lavar a louça");
    const [n, n2] = [day(-1), day(0)].map((d) => occurrenceKey("calendar.casa", now.find((e) => e.start === d)));
    assert.notEqual(n, k);
    assert.deepEqual(Object.keys(data.checks), [n, "todo|a"]);
    assert.deepEqual(data.checks[n], { at: "x", moved: { cal: "calendar.casa", uid: n.split("|")[1] }, part: { frac: 0.5, entry: `${n}|parte|1`, id: n }, parts: { id: n, done: 0.5, list: [{ frac: 0.5, entry: `${n}|parte|1` }, { frac: 0.25 }] } });
    assert.deepEqual(data.parts, { [n2]: { done: 0.5, list: [{ entry: `${n2}|parte|2` }] } });
    assert.deepEqual(data.sent, { [n]: { on: "x", era: [k] } }, "1.222.0: o botão do aviso que já está no celular diz a chave de antes");
    assert.deepEqual(data.score, { entries: [{ key: n }, { key: `${n}|+1` }, { key: "extra|1" }], log: [{ key: n }, { type: "fechou" }] });
    const same = {};
    assert.equal(dataFollows(same, new Map()), same, "sem trocas, os dados ficam como estão");
    assert.equal(dataFollows(same, null), same);
  });
  it("os dias tirados continuam fora, e o dia mudado volta à parte, com as marcações dele", async () => {
    const home = homeOf();
    const s = { uid: "velho", summary: "Pia", start: day(-3), end: day(-2), description: "#rotina", rrule: "FREQ=DAILY", fora: [day(-2), "2020-01-01"], mudadas: [{ de: day(-1), summary: "Pia e fogão", start: day(2), end: day(3), description: "#rotina" }] };
    const v = await restoreEvents([{ entity_id: "calendar.casa", name: "Casa", events: [s] }], home);
    const sink = (await home.ler("calendar.casa")).filter((e) => /^Pia/.test(e.summary));
    assert.deepEqual(sink.slice(0, 4).map((e) => [e.summary, e.start]), [["Pia", day(-3)], ["Pia", day(0)], ["Pia", day(1)], ["Pia", day(2)]]);
    const wasChanged = sink.find((e) => e.summary === "Pia e fogão");
    assert.equal(wasChanged.start, day(2));
    const t = v.trocas.get("calendar.casa|velho");
    assert.equal(t.vezes.get(day(-1)), `calendar.casa|${wasChanged.uid}|${wasChanged.start}`);
    assert.equal(t.vezes.has(day(-2)), false);
  });
  it("num calendário que só cria, a série volta inteira", async () => {
    const home = homeOf();
    home.modelo.calendars["calendar.casa"].features = 1;
    await createSeries("calendar.casa", [{ summary: "Pia", start: day(0), end: day(1), rrule: "FREQ=DAILY", fora: [day(1)] }], home);
    assert.deepEqual(home.mandadas.map((m) => m.type), ["calendar/event/create"]);
  });
  it("o dia que não saiu fica como os outros, e os demais seguem", async () => {
    const home = homeOf();
    const doSend = home.mandar;
    home.mandar = async (m) => (m.type === "calendar/event/delete" && m.recurrence_id === day(1).replace(/-/g, "") ? Promise.reject(new Error("recusado")) : doSend(m));
    const { criadas: created } = await createSeries("calendar.casa", [{ summary: "Pia", start: day(0), end: day(1), rrule: "FREQ=DAILY", fora: [day(1), day(2)] }], home);
    assert.deepEqual([created[0].vezes.has(day(1)), created[0].vezes.has(day(2))], [true, false]);
  });
  it("o dia mudado que o calendário recusa não some: fica como os outros, e a pessoa lê", async () => {
    const physio = { uid: "velho", summary: "Fisioterapia da Ana", start: day(1), end: day(2), rrule: "FREQ=WEEKLY", description: "#rotina\nQuem faz: Ana", mudadas: [{ de: day(8), summary: "Fisioterapia da Ana", start: day(9), end: day(10), description: "#rotina\nQuem faz: Ana" }] };
    const onDay = (n) => `Fisioterapia da Ana em ${day(n).split("-").reverse().join("/")}`;
    const back = async (refusal) => {
      const home = homeOf();
      const doSend = home.mandar;
      home.mandar = async (m) => (refusal(m) ? Promise.reject(new Error("limite por minuto")) : doSend(m));
      const v = await restoreEvents([{ entity_id: "calendar.casa", name: "Casa", events: [physio] }], home);
      return { v, dias: (await home.ler("calendar.casa")).filter((e) => e.summary === physio.summary).map((e) => e.start).slice(0, 5) };
    };
    const noCreate = await back((m) => m.type === "calendar/event/create" && !m.event.rrule);
    assert.deepEqual(noCreate.dias, [1, 8, 15, 22, 29].map(day), "o dia continua na série");
    assert.deepEqual([noCreate.v.voltaram, noCreate.v.faltou], [1, [{ nome: "Casa", eventos: 1, motivo: "dia_igual", quais: [onDay(8)] }]]);
    const noRemove = await back((m) => m.type === "calendar/event/delete");
    assert.deepEqual(noRemove.dias, [1, 8, 9, 15, 22].map(day));
    assert.deepEqual(noRemove.v.faltou, [{ nome: "Casa", eventos: 1, motivo: "dia_a_mais", quais: [onDay(8)] }]);
    assert.match(noRemove.v.trocas.get("calendar.casa|velho").vezes.get(day(8)), new RegExp(`\\|${day(9)}$`), "as marcações vão para o dia mudado");
    const whole = await back(() => false);
    assert.deepEqual([whole.dias, whole.v.faltou], [[1, 9, 15, 22, 29].map(day), []]);
  });
  it("num calendário que só cria, os dias que a série não perdeu são ditos", async () => {
    const home = homeOf();
    home.modelo.calendars["calendar.casa"].features = 1;
    const sink = { uid: "p", summary: "Pia", start: day(0), end: day(1), description: "#rotina", rrule: "FREQ=DAILY", fora: [day(1), day(2)], mudadas: [{ de: day(3), summary: "Pia e fogão", start: day(4), end: day(5) }] };
    const v = await restoreEvents([{ entity_id: "calendar.casa", name: "Casa", events: [sink] }], home);
    assert.deepEqual(v.faltou.map((x) => [x.motivo, x.eventos]), [["dia_igual", 1], ["dia_a_mais", 2]]);
  });
});

describe("o que já está no calendário em outro dia ou horário só volta se a pessoa pedir", () => {
  const as = (n, h, m = 0) => isoWithOffset(new Date(fromHere(n).getFullYear(), fromHere(n).getMonth(), fromHere(n).getDate(), h, m));
  const dose = (h, extra = {}) => ({ uid: `d${h}`, summary: "Vitamina C", start: as(0, h), end: as(0, h, 15), rrule: "FREQ=DAILY", description: "#remedio\nQuem toma: Ana", ...extra });
  const ofFile = (...events) => [{ entity_id: "calendar.casa", name: "Casa", events }];
  const hourList = async (home, name = "Vitamina C") => (await home.ler("calendar.casa")).filter((e) => e.summary === name && e.start.startsWith(day(1))).map((e) => e.start.slice(11, 16)).sort();
  it("o remédio das 8 que passou para as 9 (no Google, com outro uid) não volta em dobro: a resposta traz os dois horários", async () => {
    const home = homeOf();
    home.modelo.create("calendar.casa", dose(9, { summary: "VITAMINA C", uid: undefined }));
    const v = await restoreEvents(ofFile(dose(8)), home);
    assert.deepEqual([v.voltaram, v.haviam, v.faltou, home.mandadas.length, v.trocas.size], [0, 0, [], 0, 0]);
    assert.deepEqual(v.parecidos, [{ entity_id: "calendar.casa", name: "Casa", serie: dose(8), la: { start: as(0, 9), end: as(0, 9, 15), rrule: "FREQ=DAILY" } }]);
    // a pessoa quer os dois: volta, com as chaves dele; de novo, já está lá
    const yes = await restoreEvents(ofFile(v.parecidos[0].serie), home, { todos: true });
    assert.deepEqual([yes.voltaram, yes.parecidos, [...yes.trocas.keys()]], [1, [], ["calendar.casa|d8"]]);
    assert.deepEqual([await hourList(home), await hourList(home, "VITAMINA C")], [["08:00"], ["09:00"]]);
    const another = await restoreEvents(ofFile(dose(8)), home, { todos: true });
    assert.deepEqual([another.voltaram, another.haviam], [0, 1]);
  });
  it("cada um do calendário vale por um só: o horário que falta de um remédio de três volta", async () => {
    const home = homeOf();
    for (const h of [8, 21]) home.modelo.create("calendar.casa", dose(h, { uid: undefined }));
    const v = await restoreEvents(ofFile(dose(8), dose(14), dose(20)), home);
    assert.deepEqual([v.haviam, v.voltaram, v.parecidos.map((x) => [x.serie.start, x.la.start])], [1, 1, [[as(0, 20), as(0, 21)]]]);
    assert.deepEqual(await hourList(home), ["08:00", "14:00", "21:00"]);
  });
  it("de outra pessoa, de outro tipo, com outro nome ou em outro cômodo não é o mesmo: volta", async () => {
    const home = homeOf();
    const filterSel = (where, n) => ({ uid: where, summary: "Trocar o filtro", start: day(n), end: day(n + 1), description: `#manutenção\nA cada: 6 meses\nCômodo: ${where}` });
    for (const e of [dose(9, { description: "#remedio\nQuem toma: Beto" }), dose(10, { description: "" }), dose(11, { summary: "Vitamina D3" }), filterSel("Quintal", 30)]) home.modelo.create("calendar.casa", { ...e, uid: undefined });
    const v = await restoreEvents(ofFile(dose(8), filterSel("Banheiro", 20)), home);
    assert.deepEqual([v.voltaram, v.parecidos, v.faltou], [2, [], []]);
  });
  it("a conta solta de um mês, com outra no outro mês: dita, e o calendário que só deixa ler continua dito como antes", async () => {
    const home = homeOf(); // já tem a Conta de luz de todo mês
    const lightPower = (n, uid) => ({ uid, summary: "Conta de luz", start: day(n), end: day(n + 1), description: "#conta\nValor: R$ 210,00" });
    for (const n of [40, 11]) home.modelo.create("calendar.casa", lightPower(n));
    const v = await restoreEvents(ofFile(lightPower(10, "a")), home);
    assert.deepEqual([v.voltaram, v.parecidos.map((x) => x.la)], [0, [{ start: day(11), end: day(12) }]], "a solta de data mais perto");
    home.modelo.calendars["calendar.casa"].features = 0;
    const le = await restoreEvents(ofFile(lightPower(10, "a")), home);
    assert.deepEqual([le.parecidos, le.faltou.map((x) => x.motivo)], [[], ["so_leitura"]]);
  });
  it("um backup velho: o calendário é lido desde o primeiro dia dele, e o que passou de um ano atrás não dobra", async () => {
    const home = homeOf();
    const staleList = [-700, -420].map((n) => ({ summary: "Limpar a caixa d'água", start: day(n), end: day(n + 1), description: "#rotina\nQuem faz: Beto" }));
    for (const e of staleList) home.modelo.create("calendar.casa", e);
    const readSet = [];
    const read = home.ler;
    home.ler = async (id, since) => (readSet.push(ymdOf(new Date(since))), read(id, since));
    const v = await restoreEvents(ofFile(...staleList.map((e, i) => ({ ...e, uid: `v${i}`, mudadas: i ? "x" : [null] }))), home);
    assert.deepEqual([v.voltaram, v.haviam, v.parecidos, home.mandadas.length], [0, 2, [], 0]);
    assert.deepEqual(readSet, [day(-700)]);
  });
});

describe("o que não volta é dito, e nada é criado às cegas", () => {
  const sink = (extra = {}) => ({ uid: "p", summary: "Pia", start: day(0), end: day(1), description: "#rotina", rrule: "FREQ=DAILY", ...extra });
  const ofFile = (extra = {}) => [{ entity_id: "calendar.casa", name: "Casa", events: [sink(), sink({ uid: "q", summary: "Fogão" })], ...extra }];
  it("o calendário que não respondeu fica de fora (criar tudo dobraria o que ele tem)", async () => {
    for (const lineBreak of [(c) => (c.ler = async () => Promise.reject(new Error("HTTP 500"))), (c) => (c.calendarios = () => [{ id: "calendar.casa", responde: false, nomes: ["Casa"] }])]) {
      const home = homeOf();
      lineBreak(home);
      const v = await restoreEvents(ofFile(), home);
      assert.deepEqual(v.faltou, [{ nome: "Casa", eventos: 2, motivo: "sem_resposta", quais: ["Pia", "Fogão"] }]);
      assert.equal(home.mandadas.length, 0);
    }
  });
  it("o calendário que não existe mais: o de mesmo nome; sem ele, diz", async () => {
    const home = homeOf();
    const v = await restoreEvents(ofFile({ entity_id: "calendar.casa_antiga", name: "CASA" }), home);
    assert.equal(v.voltaram, 2);
    assert.match(v.trocas.get("calendar.casa_antiga|p").para, /^calendar\.casa\|/);
    const without = await restoreEvents(ofFile({ entity_id: "calendar.sitio", name: "Sítio" }), homeOf());
    assert.deepEqual(without.faltou, [{ nome: "Sítio", eventos: 2, motivo: "sem_calendario", quais: ["Pia", "Fogão"] }]);
    const noName = await restoreEvents(ofFile({ entity_id: "calendar.sitio", name: "" }), homeOf());
    assert.equal(noName.faltou[0].nome, "calendar.sitio");
  });
  it("o calendário que só deixa ler, e o evento que ele recusou", async () => {
    const home = homeOf();
    home.modelo.calendars["calendar.casa"].features = 0;
    assert.equal((await restoreEvents(ofFile(), home)).faltou[0].motivo, "so_leitura");
    const refusal = homeOf();
    const doSend = refusal.mandar;
    refusal.mandar = async (m) => (m.event.summary === "Pia" ? Promise.reject(Object.assign(new Error("Invalid rrule"), { code: "invalid_format" })) : doSend(m));
    const v = await restoreEvents(ofFile(), refusal);
    assert.deepEqual([v.voltaram, v.faltou], [1, [{ nome: "Casa", eventos: 1, motivo: "recusou", quais: ["Pia"] }]]);
  });
  it("1.222.0: mais eventos do que o app traz de uma vez: diz quantos ficaram, de qual calendário, e o de novo traz o resto", async () => {
    const home = homeOf();
    const many = Array.from({ length: MAX_EVENTS + 5 }, (_, i) => ({ uid: `b${i}`, summary: `Regar a planta ${i}`, start: day(i % 300), end: day((i % 300) + 1), description: "#rotina" }));
    const cals = fileEvents({ events: [{ entity_id: "calendar.casa", name: "Casa", events: many }] });
    const v = await restoreEvents(cals, home);
    assert.deepEqual([v.voltaram, v.faltou], [MAX_EVENTS, [{ nome: "Casa", eventos: 5, motivo: "limite", quais: [0, 1, 2].map((n) => `Regar a planta ${MAX_EVENTS + n}`) }]]);
    const another = await restoreEvents(cals, home);
    assert.deepEqual([another.voltaram, another.haviam, another.faltou], [5, MAX_EVENTS, []]);
  });
  it("a conexão que cai no meio para ali: o que foi conta, o resto é dito", async () => {
    const home = homeOf();
    const doSend = home.mandar;
    const falls = Object.assign(new Error("não respondeu"), { code: "timeout" });
    let n = 0;
    home.mandar = async (m) => {
      if (++n === 1) return doSend(m);
      throw falls;
    };
    const threeItems = ofFile({ events: [sink(), sink({ uid: "q", summary: "Fogão" }), sink({ uid: "r", summary: "Quintal" })] });
    const v = await restoreEvents(threeItems, home);
    assert.deepEqual([n, v.voltaram, v.faltou], [2, 1, [{ nome: "Casa", eventos: 2, motivo: "sem_resposta", quais: ["Fogão", "Quintal"] }]]);
    // a resposta não veio, mas o evento entrou: não conta como faltando
    const entered = homeOf();
    const sendTheirs = entered.mandar;
    entered.mandar = async (m) => sendTheirs(m).then(() => Promise.reject(falls));
    const w = await restoreEvents(ofFile({ events: [sink()] }), entered);
    assert.deepEqual([w.voltaram, w.faltou], [1, []]);
    // no meio de quatro: o segundo entrou sem resposta, e só os dois que não foram são ditos
    const half = homeOf();
    const sendsHalf = half.mandar;
    let sentOnes = 0;
    half.mandar = async (m) => sendsHalf(m).then(() => (++sentOnes === 2 ? Promise.reject(falls) : undefined));
    const four = ofFile({ events: [sink(), sink({ uid: "q", summary: "Fogão" }), sink({ uid: "r", summary: "Quintal" }), sink({ uid: "s", summary: "Jardim" })] });
    const x = await restoreEvents(four, half);
    assert.deepEqual([x.voltaram, x.faltou], [2, [{ nome: "Casa", eventos: 2, motivo: "sem_resposta", quais: ["Quintal", "Jardim"] }]]);
  });
  it("o calendário que demora a mostrar o evento novo é lido de novo; o que não mostra, volta sem as chaves", async () => {
    const home = homeOf();
    const read = home.ler;
    let n = 0;
    home.ler = async (id) => (++n < 4 ? (await read(id)).filter((e) => !["Pia", "Fogão"].includes(e.summary)) : read(id));
    assert.equal((await restoreEvents(ofFile(), home)).trocas.size, 2);
    assert.equal(n, 4);
    const never = homeOf();
    const readTheirs = never.ler;
    let m = 0;
    never.ler = async (id) => (++m > 1 ? Promise.reject(new Error("HTTP 502")) : readTheirs(id));
    const v = await restoreEvents(ofFile(), never);
    assert.deepEqual([v.voltaram, v.trocas.size, m], [2, 0, 6]);
  });
  it("sem uid (o CalDAV), as chaves são pelo nome e não mudam", async () => {
    const home = homeOf();
    const read = home.ler;
    home.ler = async (id) => (await read(id)).map(({ uid, ...e }) => e);
    const v = await restoreEvents([{ entity_id: "calendar.casa", name: "Casa", events: [{ ...sink({ rrule: undefined }), uid: undefined }] }], home);
    assert.deepEqual([v.voltaram, v.trocas.size], [1, 0]);
  });
});

describe("eventosDoArquivo: só o que parece um evento", () => {
  it("o arquivo de agora, o de antes do Começar do zero (sem o nome do calendário) e o que não vale", () => {
    const e = { uid: "a", summary: "Pia", start: "2026-12-01", end: "2026-12-02" };
    assert.deepEqual(fileEvents({ events: [{ entity_id: "calendar.casa", name: "Casa", events: [e, null, { summary: "sem data" }] }] }), [{ entity_id: "calendar.casa", name: "Casa", events: [e] }]);
    assert.deepEqual(fileEvents({ calendars: { "calendar.casa": { name: "Nossa casa" } }, events: [{ entity_id: "calendar.casa", events: [e] }] })[0].name, "Nossa casa");
    assert.deepEqual(fileEvents({ events: [null, { entity_id: "light.sala", events: [e] }, { entity_id: "calendar.casa", events: "x" }, { entity_id: "calendar.casa", events: [] }] }), []);
    for (const raw of [null, {}, { events: "x" }]) assert.deepEqual(fileEvents(raw), []);
  });
});
