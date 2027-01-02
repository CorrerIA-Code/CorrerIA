// O Relatório e a Folha para o médico pela tela: o que é lido e de quanto em quanto, o calendário que não responde, o escondido, a cor e o nome do arquivo.
import { afterEach, beforeEach, describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import { liveApp } from "./live-app.mjs";
import { drawn, forget, stopPdf, texts, watchPdf } from "./pdf-layout.mjs";

const NOON = Date.parse("2027-03-10T12:00:00-03:00");
mock.timers.enable({ apis: ["Date"], now: NOON });
const app = await liveApp({ cals: ["calendar.casa", "calendar.remedios", "calendar.ana"] });
const { home, store, context, model, calendars, http } = app;
const [CASA, MEDS, ANA] = app.cals;
const state = (id, attributes = {}) => calendars.setCalState(id, { entity_id: id, state: "off", attributes: { supported_features: 7, ...attributes } });
const out = (...ids) => (app.site = (url) => (ids.some((id) => url.pathname.endsWith(`/calendars/${id}`)) ? app.json({}, 500) : null));
const report = async (q = "periodo=7d") => http("GET", `/api/relatorio?${q}`);
const windows = (cal) => app.requests.filter((r) => r.url.pathname.endsWith(`/calendars/${cal}`)).map((r) => ["start", "end"].map((k) => r.url.searchParams.get(k).slice(0, 10)));
const meeting = (summary, day, more = {}) => ({ summary, start: `${day}T10:00:00`, end: `${day}T11:00:00`, ...more });
beforeEach(() => {
  for (const id of app.cals) ((model.calendars[id].events = []), app.sync(id), state(id, { friendly_name: `Nome de ${id}` }));
  Object.assign(store.data, { calendars: {}, checks: {} });
  app.site = null;
  app.requests.length = 0;
});
afterEach(() => mock.restoreAll());

describe("O Relatório pela tela", () => {
  it("lê um ano por vez, sem repetir nem pular um dia, e o que cruza a virada conta uma vez só", async () => {
    app.put(CASA, { summary: "Viagem", start: "2026-01-01", end: "2026-01-04" }); // cruza a virada dos dois pedaços
    const r = await report("periodo=outro&inicio=2025-01-01&fim=2027-03-10");
    // 366 dias a partir de 1º de janeiro de 2025 (que tem 365) dão 2 de janeiro de 2026; mais 366, 3 de janeiro de 2027
    assert.deepEqual(windows(CASA), [["2025-01-01", "2026-01-02"], ["2026-01-02", "2027-01-03"], ["2027-01-03", "2027-03-11"]]);
    assert.deepEqual(r.json.compromissos.map((c) => c.titulo || c.nome || c.summary), ["Viagem"]);
    app.requests.length = 0;
    await report("periodo=outro&inicio=2026-01-01&fim=2027-01-01"); // 366 dias certos
    assert.deepEqual(windows(CASA), [["2026-01-01", "2027-01-02"]]);
  });

  it("de um calendário só, ou de todos menos os escondidos; o nome é o da pessoa, o do Home Assistant ou o endereço", async () => {
    for (const id of app.cals) app.put(id, meeting(`Evento de ${id}`, "2027-03-09"));
    store.setCalendar(CASA, { name: "Nossa agenda", color: "verde" });
    state(ANA, { friendly_name: undefined });
    const names = async (q) => (await report(q)).json.compromissos.map((c) => JSON.stringify(c)).sort();
    const all = await names();
    assert.equal(all.length, 3);
    for (const name of ["Nossa agenda", `Nome de ${MEDS}`, `"${ANA}"`]) assert.ok(all.some((c) => c.includes(name)), `${name} em ${all}`);
    assert.equal((await names(`periodo=7d&cal=${MEDS}`)).length, 1);
    store.setCalendar(MEDS, { hidden: true });
    assert.equal((await names()).length, 2);
    context.calStates.set(ANA, null);
    assert.equal((await names()).length, 2, "o que o Home Assistant ainda não disse como está também é lido");
  });

  it("um calendário sem resposta é dito numa nota; nenhum respondendo, é erro", async () => {
    app.put(CASA, meeting("Dentista", "2027-03-09"));
    out(MEDS);
    const r = await report();
    assert.equal(r.status, 200);
    assert.ok(r.json.notas.some((n) => JSON.stringify(n).includes(`Nome de ${MEDS}`)), JSON.stringify(r.json.notas));
    out(...app.cals);
    const no = await report();
    assert.deepEqual([no.status, no.json.error.slice(0, 33)], [500, "O Home Assistant não respondeu. E"]);
  });

  it("a semana começa no domingo só para quem escolheu", async () => {
    // 10 de março de 2027 é uma quarta-feira: a segunda é 8 e o domingo, 7
    for (const [week_start, start] of [[1, "2027-03-08"], [0, "2027-03-07"]]) {
      store.setApp({ week_start });
      assert.equal((await report("periodo=semana")).json.periodo.startYmd, start);
    }
    store.setApp({ week_start: 1 });
  });

  it("os pontos só com o placar ligado, contando os que já foram para o arquivo", async () => {
    store.data.score.entries = [{ at: "2027-03-09T12:00:00.000Z", who: "Ana", points: 7, title: "Varrer", key: "k" }];
    const old = mock.method(store.antigas, "pointsFrom", () => [{ at: "2027-03-05T12:00:00.000Z", who: "Ana", points: 4, title: "Regar", key: "q" }]);
    store.setApp({ score: { enabled: true, participants: ["Ana"] } });
    assert.equal((await report()).json.resumo.pontosTotal, 11);
    // sete dias até 10 de março: desde a meia-noite do dia 4, em São Paulo
    assert.equal(old.mock.calls[0].arguments[0], Date.parse("2027-03-04T00:00:00-03:00"));
    store.setApp({ score: { enabled: false, participants: ["Ana"] } });
    assert.equal((await report()).json.resumo.pontosTotal, 0);
    store.data.score.entries = [];
  });

  it("a cor de cada pessoa é a da família; sem a agenda lida, sai assim mesmo", async () => {
    store.setApp({ score: { enabled: true, participants: ["Ana"] } });
    store.data.score.entries = [{ at: "2027-03-09T12:00:00.000Z", who: "Ana", points: 7, title: "Varrer", key: "k" }];
    const { index } = home;
    home.index = { ...index, people: [{ name: "Ana", cor: "rosa" }] };
    assert.equal((await report()).json.pontos[0].cor, "rosa");
    home.index = null;
    assert.equal((await report()).status, 200);
    home.index = index;
    store.data.score.entries = [];
    store.setApp({ score: { enabled: false } });
  });

  it("o que foi feito conta, a cópia antiga não, a cor do calendário vai junto, e um nome não o tira dos gráficos", async () => {
    const { occurrenceKey } = await import("../rootfs/app/services/kinds.js");
    const { closeHistory } = await import("../rootfs/app/services/month-history.js");
    store.setCalendar(CASA, { name: "Nossa agenda", color: "verde" });
    app.put(CASA, meeting("Varrer", "2027-03-08", { description: "#rotina" }));
    app.put(CASA, meeting("Regar", "2027-03-08", { description: "#rotina" }));
    app.put(CASA, meeting("Lavar", "2027-03-08", { description: "#rotina" }));
    app.put(CASA, meeting("Dentista", "2027-03-09"));
    const key = (name) => occurrenceKey(CASA, model.occurrences(CASA, NOON - 9 * 864e5, NOON).find((e) => e.summary === name));
    store.setCheck(key("Varrer"), { kind: "rotina", by: "Ana", at: "2027-03-08T14:00:00.000Z" });
    const { index } = home;
    home.index = { ...index, copias: [key("Lavar")] };
    await closeHistory();
    const r = (await report()).json;
    assert.deepEqual([r.resumo.rotinasFeitas, r.resumo.rotinasTotal], [1, 2]);
    assert.match(JSON.stringify(r.compromissos), /"cor":"#8BD45F"/);
    assert.deepEqual([r.feitas.f, r.feitas.e], [1, 2]);
    store.setCalendar(CASA, { hidden: true });
    assert.deepEqual((await report()).json.feitas, { e: 0, f: 0, pct: null });
    home.index = index;
  });

  it("com os dados que não abriram, nenhum número é mostrado", async () => {
    store.arquivo.naoAbriu = true;
    const r = await report();
    store.arquivo.naoAbriu = false;
    assert.deepEqual([r.status, Object.keys(r.json)], [502, ["error"]]);
  });
});

describe("O Relatório em PDF", () => {
  beforeEach(watchPdf);
  afterEach(stopPdf);
  const colors = () => new Set(drawn().map((m) => m.fill).filter(Boolean));

  it("o nome do arquivo é o do primeiro dia; o calendário escolhido e a cor da tela vão nele", async () => {
    app.put(CASA, meeting("Dentista", "2027-03-09"));
    store.setCalendar(CASA, { name: "Nossa agenda" });
    const r = await http("GET", `/api/relatorio.pdf?periodo=7d&cal=${CASA}&cor=%23AA3355`);
    assert.deepEqual([r.headers["Content-Type"], r.headers["Content-Disposition"]], ["application/pdf", 'attachment; filename="cronologia-relatorio-2027-03-04.pdf"']);
    assert.ok(texts().some((m) => m.text.includes("Nossa agenda")));
    assert.ok(colors().has("#AA3355"));
    forget();
    await http("GET", "/api/relatorio.pdf?periodo=7d&cal=calendar.sumiu");
    assert.ok(texts().some((m) => m.text.includes("calendar.sumiu")), "sem o calendário, o endereço dele");
    assert.ok(colors().has("#62B5FF"), "sem cor, a do módulo");
    forget();
    await http("GET", "/api/relatorio.pdf?periodo=7d");
    assert.ok(!texts().some((m) => m.text.includes("calendar.")));
  });
});

describe("A Folha para o médico pela tela", () => {
  const med = (summary, hour, more = "") => ({ summary, start: `2027-02-20T${hour}:00`, end: `2027-02-20T${hour}:15`, rrule: "FREQ=DAILY", description: `#remedio\nQuem toma: Ana${more}` });
  const sheet = (q = "") => http("GET", `/api/folha-medica${q}`);

  it("quem tem remédio ou medida, quando cada um começou e as receitas, da mais nova para a mais velha", async () => {
    const uid = app.put(MEDS, med("Losartana", "08:00"));
    store.setApp({ medidas: { on: true } });
    store.data.medidas = { Beto: [{ id: "m1", t: "peso", v: 80, em: "2027-03-01T10:00:00.000Z" }] };
    const pdf = Buffer.from("%PDF-1.4 receita inventada");
    for (const [i, rotulo] of ["receita", "bula", "receita"].entries()) {
      mock.timers.setTime(NOON + i * 60000);
      context.files.adicionar(`${MEDS}|${uid}`, { tipo: "remedio", rotulo, nome: `${rotulo}${i}.pdf`, buf: pdf });
    }
    mock.timers.setTime(NOON);
    const { pessoas, fora } = (await sheet()).json;
    assert.deepEqual(pessoas.map((p) => [p.nome, p.receitas.map((a) => a.nome), p.remedios]), [["Ana", ["receita2.pdf", "receita0.pdf"], [{ nome: "Losartana", desde: "2027-02-20" }]], ["Beto", [], []]]);
    assert.deepEqual(fora, []);
    // com as medidas desligadas, quem só tem medida sai da lista
    store.setApp({ medidas: { on: false } });
    assert.deepEqual((await sheet()).json.pessoas.map((p) => p.nome), ["Ana"]);
  });

  it("o calendário de remédios que não responde é dito; o que não tem remédio não faz falta", async () => {
    app.put(MEDS, med("Losartana", "08:00"));
    app.put(CASA, med("Vitamina", "09:00"));
    out(MEDS, ANA);
    assert.deepEqual((await sheet()).json.fora, [`Nome de ${MEDS}`]);
    // um que nunca foi lido pode ter remédio
    const leu = home.leu.bind(home);
    mock.method(home, "leu", (id) => id !== ANA && leu(id));
    assert.deepEqual((await sheet()).json.fora, [`Nome de ${MEDS}`, `Nome de ${ANA}`]);
  });

  it("sem nada para mostrar porque nada respondeu, é erro; com uma medida, não", async () => {
    app.put(MEDS, med("Losartana", "08:00"));
    out(MEDS);
    store.data.medidas = {};
    store.setApp({ medidas: { on: true } });
    assert.equal((await sheet()).status, 502);
    store.data.medidas = { Ana: [{ id: "m1", t: "peso", v: 60, em: "2027-03-01T10:00:00.000Z" }] };
    assert.equal((await sheet()).status, 200);
    store.data.medidas = {};
    out();
    for (const id of app.cals) ((model.calendars[id].events = []), app.sync(id));
    home.rebuild();
    assert.deepEqual((await sheet()).json.pessoas, [], "sem remédio nenhum, a lista vem vazia, e não um erro");
  });

  it("o PDF: de quem é e até quando no nome, com a cor da tela; sem nada no período, diz", async () => {
    watchPdf();
    try {
      app.put(MEDS, med("Losartana", "08:00"));
      const r = await sheet(".pdf?quem=Ana&dias=30&cor=%23AA3355");
      assert.deepEqual([r.status, r.headers["Content-Disposition"]], [200, 'attachment; filename="remedios-ana-2027-03-10.pdf"']);
      assert.ok(texts().some((m) => m.text.includes("Losartana")));
      assert.ok(drawn().some((m) => m.fill === "#AA3355"));
      assert.equal((await sheet(".pdf?quem=Davi&dias=30")).status, 404);
      assert.equal((await sheet(".pdf")).status, 404);
      store.setApp({ medidas: { on: true } });
      store.data.medidas = { Davi: [{ id: "m1", t: "peso", v: 20, em: "2027-03-01T10:00:00.000Z" }] };
      assert.equal((await sheet(".pdf?quem=davi&dias=30")).status, 200);
      store.data.medidas = {};
      store.setApp({ medidas: { on: false } });
    } finally {
      stopPdf();
    }
  });

  it("lê ao menos o que a folha sempre mostra, e mais quando a pessoa pede mais dias", async () => {
    const { SHEET_DAYS, MAX_SHEET_DAYS } = await import("../rootfs/app/reports/doctor-sheet.js");
    const starts = [];
    for (const q of ["", "?dias=abc", `?dias=${SHEET_DAYS + 10}`, "?dias=99999"]) {
      app.requests.length = 0;
      await sheet(q);
      starts.push(windows(MEDS)[0][0]);
    }
    const back = (n) => new Date(Date.UTC(2027, 2, 10 - n)).toISOString().slice(0, 10);
    assert.deepEqual(starts, [back(SHEET_DAYS), back(SHEET_DAYS), back(SHEET_DAYS + 10), back(MAX_SHEET_DAYS)]);
  });
});
