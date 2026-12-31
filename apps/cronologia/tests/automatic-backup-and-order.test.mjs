// CronologIA, o que roda no servidor: Criar backup sozinho, a instalação nova numa casa que já usava o app, a Ordem dos cartões do Relatório no PDF
// e a conta do GerencIA paga num dia que já passou. A casa é inventada.
import { at, makeLog, tmpDir } from "./helpers.mjs";
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { Backups } from "../rootfs/app/data/data.js";
import { Store } from "../rootfs/app/data/store.js";
import { Home } from "../rootfs/app/services/home.js";
import { Gerencia, payWith } from "../rootfs/app/integrations/gerencia.js";
import { cronologiaReportPdf } from "../rootfs/app/reports/report.js";
import { REPORT_CARDS, orderOfCards, reportCards } from "../rootfs/app/reports/report-texts.js";

const NOW = at(2026, 12, 16, 14, 0).getTime(); // uma quarta-feira
const DAY = 86400000;
const HOME = "calendar.casa";
let dir;
beforeEach(() => {
  mock.timers.enable({ apis: ["setTimeout", "setInterval", "Date"], now: NOW });
  dir = tmpDir("cronologia-1230-");
});
afterEach(() => {
  mock.restoreAll();
  mock.timers.reset();
  fs.rmSync(dir, { recursive: true, force: true });
});

describe("Criar backup sozinho: quando falta um", () => {
  const creates = (b, name, daysBack) => {
    fs.mkdirSync(b.dir, { recursive: true });
    const f = path.join(b.dir, name);
    fs.writeFileSync(f, "x");
    fs.utimesSync(f, (NOW - daysBack * DAY) / 1000, (NOW - daysBack * DAY) / 1000);
  };
  it("sem nenhum ou só com os de mais de 7 dias, falta; com um desta semana, não", () => {
    const b = new Backups({ dir: path.join(dir, "share") });
    assert.equal(b.falta(), true, "a pasta vazia");
    creates(b, "cronologia-2026-12-08_1400.zip", 8);
    assert.equal(b.falta(), true, "o de 8 dias atrás");
    creates(b, "cronologia-2026-12-10_1400.zip", 6);
    assert.equal(b.falta(), false, "o de 6 dias atrás");
    assert.equal(b.falta(NOW + DAY), true, "amanhã ele faz 7 dias");
  });
  it("a pasta que não grava: não falta nada (não há onde pôr)", () => {
    const file = path.join(dir, "arquivo");
    fs.writeFileSync(file, "x");
    assert.equal(new Backups({ dir: path.join(file, "share") }).falta(), false);
  });
  it("menos de 2 GB livres é pouco espaço, e a lista diz; sem resposta do sistema, vale que há", () => {
    const with_ = (free) => new Backups({ dir: path.join(dir, "share"), livre: free });
    const [little, enough] = [with_(() => 2e9 - 1), with_(() => 2e9)];
    assert.deepEqual([little.noSpace(), little.list().sem_espaco], [true, true]);
    assert.deepEqual([enough.noSpace(), "sem_espaco" in enough.list()], [false, false]);
    assert.equal(with_(() => { throw new Error("ENOSYS"); }).noSpace(), false);
    assert.ok(new Backups({ dir }).livre(dir) > 0, "o espaço livre de verdade");
  });
  it("a chave guarda só o desligado; ligar de novo tira", () => {
    const s = new Store(dir, makeLog());
    s.setApp({ backup_auto: true });
    assert.equal(s.data.app.backup_auto, undefined, "ligado é o de início");
    s.setApp({ backup_auto: false });
    assert.equal(s.data.app.backup_auto, false);
    s.setApp({ backup_auto: null });
    assert.equal(s.data.app.backup_auto, undefined);
  });
  it("a casa vazia: sem marcação, sem pessoa e sem calendário mexido", () => {
    const s = new Store(dir, makeLog());
    assert.deepEqual([s.vazia(), s.hasBrands()], [true, false]);
    s.setApp({ week_start: 0 });
    assert.equal(s.vazia(), true, "um ajuste só não é a casa");
    s.setCalendar(HOME, { color: "verde" });
    assert.deepEqual([s.vazia(), s.hasBrands()], [false, false]);
    s.setCheck("k", { at: new Date(NOW).toISOString(), by: "Ana", kind: "rotina" });
    assert.equal(s.hasBrands(), true);
    const p = new Store(path.join(dir, "outra"), makeLog());
    p.setApp({ people: { Ana: { cor: "rosa" } } });
    assert.deepEqual([p.vazia(), p.hasBrands()], [false, false]);
    p.addPoints({ key: "a", at: new Date(NOW).toISOString(), who: "Ana", points: 5, title: "Regar", kind: "rotina" });
    assert.equal(p.hasBrands(), true, "um ponto já é marcação");
  });
});

describe("CR-R46: a instalação nova e as rotinas que já estavam nos calendários", () => {
  const ROUTINE = { uid: "regar", summary: "Regar as plantas", start: "2026-12-14", end: "2026-12-15", description: "#rotina\nQuem faz: Ana" };
  /** Uma casa com um calendário; antes: o de_antes guardado ("ver" é o que o servidor põe numa instalação nova). */
  function home({ eventos: events = [ROUTINE], antes: before = "ver", sub = "casa" } = {}) {
    const store = new Store(path.join(dir, sub), makeLog());
    if (before) store.setApp({ de_antes: before });
    const notices = [];
    const ha = { ready: true, send: async () => null, subscribe: () => ({ unsubscribe() {} }), on() {} };
    const states = new Map([[HOME, { state: "off", attributes: { supported_features: 7 } }]]);
    const home = new Home({ ha, store, log: makeLog(), rest: "http://ha/api", token: "", calState: () => states, gerencia: { state: { ligado: false } }, todos: null, onChange() {} });
    home.onPrefs = () => notices.push(store.data.app.de_antes ?? null);
    mock.method(globalThis, "fetch", async () => ({ ok: true, json: async () => events }));
    return { store, home, avisos: notices };
  }

  it("achou uma rotina do app que não foi criada aqui: oferece o backup e avisa as telas", async () => {
    const { store, home: house, avisos: notices } = home();
    await house.discover();
    assert.equal(store.data.app.de_antes, "tinha");
    assert.deepEqual(notices, ["tinha"]);
    assert.deepEqual(store.data.kind_cals, [HOME], "e o calendário passa a ser acompanhado");
  });
  it("só compromissos nos calendários: fica olhando, sem oferecer nada", async () => {
    const { store, home: house, avisos: notices } = home({ eventos: [{ uid: "x", summary: "Dentista", start: "2026-12-14", end: "2026-12-15", description: "levar o exame" }] });
    await house.discover();
    assert.deepEqual([store.data.app.de_antes, notices], ["ver", []]);
  });
  it("quem cria a primeira rotina aqui nunca vê, mesmo com ela no calendário", async () => {
    const { store, home: house } = home();
    house.startedHere();
    assert.equal(store.data.app.de_antes, undefined);
    await house.discover();
    assert.equal(store.data.app.de_antes, undefined);
    house.startedHere();
    assert.equal(store.data.app.de_antes, undefined, "de novo, nada muda");
  });
  it("criar uma rotina com a pergunta já aberta não a fecha: a casa continua sendo a de antes", async () => {
    const { store, home: house } = home();
    await house.discover();
    house.startedHere();
    assert.equal(store.data.app.de_antes, "tinha");
  });
  it("a casa que já usava o app (sem o de_antes) nunca vê", async () => {
    const { store, home: house, avisos: notices } = home({ antes: null });
    await house.discover();
    assert.deepEqual([store.data.app.de_antes, notices], [undefined, []]);
  });
  it("o primeiro Feito encerra; sem marcação, continua", async () => {
    const { store, home: house } = home();
    await house.discover();
    house.tracked.set(HOME, { sub: null, poll: null, events: [ROUTINE], day: "2026-12-16" });
    house.rebuild();
    assert.equal(store.data.app.de_antes, "tinha", "nada marcado");
    store.setCheck(`${HOME}|regar|2026-12-14`, { at: new Date(NOW).toISOString(), by: "Ana", kind: "rotina" });
    house.rebuild();
    assert.equal(store.data.app.de_antes, undefined);
  });
  it("só um valor conhecido fica guardado; e o arquivo restaurado não traz a pergunta de volta", () => {
    const s = new Store(dir, makeLog());
    s.setApp({ de_antes: "sim" });
    assert.equal(s.data.app.de_antes, undefined);
    s.setApp({ de_antes: "tinha" });
    s.replaceAll({ app: { de_antes: "tinha", week_start: 0 } }, "restaurar");
    assert.deepEqual([s.data.app.de_antes, s.data.app.week_start], [undefined, 0]);
  });
});

describe("a Ordem dos cartões do Relatório", () => {
  const always = REPORT_CARDS.map((c) => c.id);
  it("a ordem guardada, com os que faltam no fim e sem os que não existem", () => {
    assert.deepEqual(orderOfCards(null, always), always);
    assert.deepEqual(orderOfCards(["pontos", "nada", "resumo"], always).slice(0, 2), ["pontos", "resumo"]);
    assert.equal(orderOfCards(["pontos"], always).length, always.length);
    assert.deepEqual(reportCards(null, null), always);
    assert.deepEqual(reportCards(["remedios"], always.filter((x) => x !== "remedios" && x !== "pontos")), ["remedios", "pontos"]);
  });
  it("os ajustes guardam só ids; vazio tira", () => {
    const s = new Store(dir, makeLog());
    s.setApp({ relatorio_ordem: ["pontos", "pontos", "Não vale", 3], relatorio_ocultos: ["doses"] });
    assert.deepEqual([s.data.app.relatorio_ordem, s.data.app.relatorio_ocultos], [["pontos"], ["doses"]]);
    s.setApp({ relatorio_ordem: null, relatorio_ocultos: [] });
    assert.deepEqual([s.data.app.relatorio_ordem, s.data.app.relatorio_ocultos], [undefined, undefined]);
  });

  const rep = (extra = {}) => ({
    periodo: { startYmd: "2026-12-01", startBr: "01/12/2026", endBr: "31/12/2026", dias: 31, ate: "até o dia 31", semana: 1 },
    notas: [],
    resumo: { total: 3, mediaDia: 0.1, eventos: 1, eventosRealizados: 1, eventosPorVir: 0, eventosPct: 100, rotinasTotal: 1, rotinasFeitas: 1, rotinasPct: 100, remediosTotal: 1, remediosTomados: 1, remediosPct: 100, pontosTotal: 40 },
    remedios: [{ nome: "Lecitina", quem: "Ana", dose: "", horarios: ["08:00"], tomadas: 1, previstas: 1, pct: 100 }],
    rotinas: [{ nome: "Regar as plantas", tipo: "rotina", quem: "Ana", comodos: [], feitas: 1, previstas: 1, pct: 100 }],
    compromissos: [{ nome: "Aula de inglês", calendario: "Casa", local: "", quando: "05/12 · 10:00", realizados: 1, total: 1, porVir: 0, pct: 100 }],
    compromissosTotal: 1,
    pontos: [{ nome: "Ana", pontos: 40, cor: "rosa" }],
    pontosFrase: { frase: "Ana na frente.", sinal: "bom" },
    ...extra,
  });
  /** Os textos do PDF, na ordem. */
  const texts = (r, cardList) =>
    [...cronologiaReportPdf(r, { now: new Date(NOW), ...(cardList ? { cartoes: cardList } : {}) }).toString("latin1").matchAll(/\(((?:\\[\s\S]|[^\\)])*)\) Tj/g)].map((m) => m[1].replace(/\\(\d{3}|[\s\S])/g, (_, x) => (x.length === 3 ? String.fromCharCode(parseInt(x, 8)) : x)));
  const where = (t, name) => t.findIndex((x) => x === name);

  it("o PDF segue a da tela: o Resumo no alto, sem título; os Remédios no fim", () => {
    const t = texts(rep());
    assert.equal(where(t, "Resumo"), -1);
    const occasion = ["Tudo na agenda", "Pontos por pessoa", "Aula de inglês", "Regar as plantas", "Lecitina"].map((x) => where(t, x));
    assert.ok(occasion[0] > 0, t.join("|"));
    assert.deepEqual(occasion, occasion.toSorted((a, b) => a - b));
  });
  it("na ordem da pessoa e sem os escondidos; o Resumo fora do alto ganha o título", () => {
    const t = texts(rep(), ["remedios", "resumo"]);
    assert.ok(where(t, "Lecitina") > 0 && where(t, "Lecitina") < where(t, "Resumo"));
    assert.ok(where(t, "Resumo") < where(t, "Tudo na agenda"));
    for (const name of ["Pontos por pessoa", "Regar as plantas", "Aula de inglês"]) assert.equal(where(t, name), -1, name);
  });
  it("com o Resumo escondido, o que vale para o período inteiro continua no alto", () => {
    const note = "Remédios não respondeu.";
    const t = texts(rep({ notas: [note] }), ["pontos"]);
    assert.ok(where(t, note) > 0 && where(t, note) < where(t, "Pontos por pessoa"));
    const empty = rep({ resumo: { ...rep().resumo, total: 0 }, remedios: [], rotinas: [], compromissos: [], pontos: [] });
    assert.ok(texts(empty, ["pontos"]).some((x) => x.startsWith("Nada registrado nesse per")));
  });
  it("tudo escondido: a folha diz isso", () => {
    const t = texts(rep(), []);
    assert.ok(t.includes("Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões."), t.join("|"));
  });
});

describe("CR-R47: a conta do GerencIA paga num dia que já passou", () => {
  const now = new Date(NOW);
  const with_ = { paga_com_data: true };
  it("qualquer dia até hoje, com o GerencIA que aceita (paga_sem_prazo)", () => {
    const any = { ...with_, paga_sem_prazo: true };
    assert.deepEqual(payWith(any, { id: "luz", data: "2024-02-29" }, now), { id: "luz", data: "2024-02-29" });
    assert.throws(() => payWith(any, { id: "luz", data: "2026-12-17" }, now), { code: "invalid_format", message: "O dia do pagamento é hoje ou um dia que já passou." });
  });
  it("até 60 dias atrás, com o GerencIA que guarda o dia mas ainda tem o prazo", () => {
    assert.deepEqual(payWith(with_, { id: "luz", data: "2026-12-12" }, now), { id: "luz", data: "2026-12-12" });
    assert.deepEqual(payWith(with_, { id: "luz", valor: "120.5", data: "2026-10-17" }, now), { id: "luz", valor: 120.5, data: "2026-10-17" });
    assert.deepEqual(payWith(with_, { id: "luz" }, now), { id: "luz" }, "sem o dia, como antes");
    for (const data of ["2026-12-17", "12/12/2026", "ontem"]) assert.throws(() => payWith(with_, { id: "luz", data }, now), { code: "invalid_format", message: "O dia do pagamento é hoje ou um dia que já passou." }, data);
    assert.throws(() => payWith(with_, { id: "luz", data: "2026-10-16" }, now), { code: "invalid_format", message: "Este GerencIA só aceita um pagamento de até 60 dias atrás. Atualize o GerencIA." });
  });
  it("com um GerencIA de antes: hoje vale como sempre; um dia que já passou é recusado, em vez de dar baixa em hoje", () => {
    assert.deepEqual(payWith({}, { id: "luz", data: "2026-12-16" }, now), { id: "luz" });
    assert.throws(() => payWith({}, { id: "luz", data: "2026-12-12" }, now), { code: "gerencia_error", message: /não guarda o dia do pagamento/ });
  });
  it("o paga_com_data do integracao.json chega às telas", async () => {
    const share = path.join(dir, "share");
    fs.mkdirSync(path.join(share, "gerencia"), { recursive: true });
    const info = (extra) => fs.writeFileSync(path.join(share, "gerencia", "integracao.json"), JSON.stringify({ url: "http://g", chave: "k", ...extra }));
    mock.method(globalThis, "fetch", async () => new Response(JSON.stringify({ contas: [] }), { status: 200, headers: { "content-type": "application/json" } }));
    const g = new Gerencia({ shareDir: share, log: makeLog(), enabled: () => true, onChange() {} });
    info({ paga_com_data: true });
    await g.refresh();
    assert.deepEqual([g.state.ligado, g.state.paga_com_data], [true, true]);
    info({});
    await g.refresh();
    assert.equal(g.state.paga_com_data, undefined);
    info({ paga_com_data: "sim" });
    await g.refresh();
    assert.equal(g.state.paga_com_data, undefined, "só o true");
  });
});
