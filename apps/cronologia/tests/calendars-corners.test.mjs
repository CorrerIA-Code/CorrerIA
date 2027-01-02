// Os calendários do Home Assistant: o período que se pode pedir, o registro dele, a lista que muda de nome, o que um evento leva junto quando muda e a
// leitura para o backup.
import { describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import { liveApp } from "./live-app.mjs";

const NOON = Date.parse("2027-03-10T12:00:00-03:00");
mock.timers.enable({ apis: ["Date"], now: NOON });
const app = await liveApp({ cals: ["calendar.casa", "calendar.remedios", "calendar.ana"] });
const { calendars, home, store, call, model, answers } = app;
const CASA = "calendar.casa";
const MEDS = "calendar.remedios";
const until = async (fn, what) => {
  for (let i = 0; i < 200; i++) {
    const v = fn();
    if (v) return v;
    await new Promise((r) => setTimeout(r, 5));
  }
  throw new Error(`não veio: ${what}`);
};
const clear = () => {
  for (const id of app.cals) ((model.calendars[id].events = []), app.sync(id));
  Object.assign(store.data, { avisar: {}, sair: {}, estoque: {} });
  app.log.length = 0;
};
const WEEKLY = { start: "2027-03-15T10:00:00", end: "2027-03-15T11:00:00", rrule: "FREQ=WEEKLY" };
const days = (cal, name) => model.occurrences(cal, NOON - 400 * 864e5, NOON + 60 * 864e5).filter((e) => e.summary === name).map((e) => e.start.slice(0, 10));
const rid = (cal, uid, day) => model.occurrences(cal, NOON, NOON + 60 * 864e5).find((e) => e.uid === uid && e.start.startsWith(day)).recurrence_id;

describe("O período que a tela pede de um calendário", () => {
  const list = (start, end) => call("cronologia/events/list", { entity_id: CASA, start, end });

  it("900 dias, sim; um milésimo a mais, não", async () => {
    const start = "2026-01-01T00:00:00.000Z"; // 900 dias depois: 2026 tem 365, 2027 tem 365, e faltam 170, o 19 de junho de 2028 (ano de 29 de fevereiro)
    assert.deepEqual(await list(start, "2028-06-19T00:00:00.000Z"), { events: [] });
    await assert.rejects(list(start, "2028-06-19T00:00:00.001Z"), { code: "invalid_format", message: "Período grande demais" });
  });

  it("um fim igual ao começo, ou uma ponta que não é data, não passa", async () => {
    const day = "2027-03-10T00:00:00Z";
    for (const [a, b] of [[day, day], [day, "2027-03-09T00:00:00Z"], ["ontem", day], [day, "amanhã"]]) await assert.rejects(list(a, b), { code: "invalid_format", message: "Período inválido" }, `${a} a ${b}`);
  });

  it("o erro do Home Assistant: fora do ar, a frase de sempre; o resto diz o número", async () => {
    for (const [status, message] of [[500, /^O Home Assistant não respondeu/], [502, /^O Home Assistant não respondeu/], [499, /respondeu 499 para calendar\.casa/], [404, /respondeu 404/]]) {
      app.site = () => app.json({}, status);
      await assert.rejects(calendars.fetchEvents(CASA, "2027-03-01", "2027-03-02"), { code: "ha_error", message });
    }
    app.site = null;
  });
});

describe("O registro do Home Assistant", () => {
  const entities = [
    { ei: CASA, pl: "local_calendar" },
    { ei: "calendar.ana", pl: "google", di: "aparelho-1", en: "Agenda da Ana" },
    { ei: "light.sala", pl: "hue", di: "aparelho-2" },
  ];

  it("diz a integração, o aparelho e o nome de cada calendário, e só dos calendários", async () => {
    answers["config/entity_registry/list_for_display"] = () => ({ entities });
    answers["config/device_registry/list"] = () => [{ id: "aparelho-1", name: "Conta", name_by_user: "Conta da Ana" }, { id: "aparelho-2", name: "Lâmpada" }];
    const r = await call("cronologia/registry");
    assert.deepEqual(r.entities, {
      [CASA]: { entity_id: CASA, platform: "local_calendar", device_id: null, name: null },
      "calendar.ana": { entity_id: "calendar.ana", platform: "google", device_id: "aparelho-1", name: "Agenda da Ana" },
    });
    assert.deepEqual(r.devices, { "aparelho-1": { id: "aparelho-1", name: "Conta", name_by_user: "Conta da Ana" } });
  });

  it("a mesma resposta vale 15 segundos", async () => {
    await call("cronologia/registry");
    const asked = () => app.sent.filter((m) => m.type === "config/device_registry/list").length;
    const before = asked();
    mock.timers.setTime(NOON + 14999);
    await calendars.registry();
    assert.equal(asked(), before);
    mock.timers.setTime(NOON + 15000);
    await calendars.registry();
    assert.equal(asked(), before + 1);
    mock.timers.setTime(NOON);
  });

  it("o Agora só é refeito quando um calendário mudou de grupo", async () => {
    await call("cronologia/registry");
    const changed = mock.method(home, "changed");
    await call("cronologia/registry");
    assert.equal(changed.mock.callCount(), 0);
    answers["config/entity_registry/list_for_display"] = () => ({ entities: [{ ...entities[0], pl: "caldav" }, entities[1]] });
    await call("cronologia/registry");
    assert.equal(changed.mock.callCount(), 1);
    changed.mock.restore();
  });
});

describe("O estado de cada calendário", () => {
  it("quem acompanha ouve o estado novo, e o vazio quando ele sai", async () => {
    const screen = app.screen();
    await screen.call("cronologia/subscribe_calendars");
    const state = { entity_id: "calendar.ana", state: "on", attributes: {} };
    calendars.setCalState("calendar.ana", state);
    calendars.setCalState("calendar.ana", null);
    assert.deepEqual(screen.events(), [{ entity_id: "calendar.ana", new_state: state }, { entity_id: "calendar.ana", new_state: null }]);
    screen.close();
    calendars.setCalState("calendar.ana", { ...state, state: "off" });
    assert.equal(screen.events().length, 2);
  });
});

describe("A lista de tarefas que mudou de nome no Home Assistant", () => {
  const list = (id) => app.wiring.allItems.states.set(id, { entity_id: id, state: "0", attributes: {} });

  it("com o app fechado, o que ele guarda dela vai para o nome novo", async () => {
    list("todo.compras_novas");
    store.setApp({ todo_hidden: ["todo.compras"] });
    answers["config/entity_registry/get_entries"] = () => ({ "todo.compras": { id: "reg-1" } });
    await calendars.checkLists();
    assert.deepEqual(store.data.app.todo_hidden, ["todo.compras"]);
    answers["config/entity_registry/get_entries"] = ({ entity_ids: ids }) => {
      assert.ok(ids.includes("todo.compras_novas"));
      return { "todo.compras_novas": { id: "reg-1" }, "todo.outra": null, "todo.sem_registro": {} };
    };
    await calendars.checkLists();
    assert.deepEqual(store.data.app.todo_hidden, ["todo.compras_novas"]);
    assert.equal(app.log.filter((l) => l.includes("todo.compras agora é todo.compras_novas")).length, 1);
    // de novo, e sem nada novo: nem o registro, nem a tela
    await calendars.checkLists();
    assert.equal(app.log.filter((l) => l.includes(" agora é ")).length, 1);
  });

  it("uma lista que o app não usa muda de nome sem aviso nenhum", () => {
    clear();
    const changed = mock.method(home, "changed");
    calendars.replaceLists({ "todo.de_outro": "todo.de_outro_2" });
    assert.equal(changed.mock.callCount(), 0);
    changed.mock.restore();
    assert.deepEqual(app.log.filter((l) => l.includes(" agora é ")), []);
  });

  it("o Home Assistant sem resposta não muda nada, e fica no registro", async () => {
    answers["config/entity_registry/get_entries"] = () => null;
    const ids = { ...store.data.ids };
    await calendars.checkLists();
    assert.deepEqual(store.data.ids, ids);
    assert.deepEqual(app.log.filter((l) => l.includes("Registro das listas")), []);
  });
});

describe("Mudar e apagar um compromisso", () => {
  const update = (cal, uid, event, more = {}) => call("calendar/event/update", { entity_id: cal, uid, event, ...more });
  const notice = (key) => (store.data.avisar[key] || {}).min;

  it("sem o identificador, ou com um destino que não é calendário, não muda nada", async () => {
    clear();
    const event = { summary: "Dentista", start: "2027-03-20T10:00:00", end: "2027-03-20T11:00:00" };
    for (const uid of ["", null, 7]) await assert.rejects(update(CASA, uid, event), { code: "invalid_format", message: "Compromisso sem identificador" });
    const uid = app.put(CASA, event);
    await assert.rejects(update(CASA, uid, event, { para: "light.sala" }), { code: "invalid_format", message: "Não é um calendário" });
    await assert.rejects(update("light.sala", uid, event), { message: "Não é um calendário" });
    assert.deepEqual(days(CASA, "Dentista"), ["2027-03-20"]);
  });

  it("o remédio que muda de nome leva o que há em casa; só um dia dele, não", async () => {
    clear();
    const med = (name) => ({ ...WEEKLY, summary: name, description: "#remedio\nDose: 1 comprimido\nQuem toma: Ana" });
    const uid = app.put(MEDS, med("Losartana"));
    await call("cronologia/estoque/save", { nome: "Losartana", quem: "Ana", tem: 20 });
    const inHouse = () => Object.values(store.data.estoque).map((e) => [e.nome, e.quem, e.tem]);
    assert.deepEqual(inHouse(), [["Losartana", "Ana", 20]]);
    await update(MEDS, uid, med("Losartana 50 mg"), { recurrence_id: rid(MEDS, uid, "2027-03-22") });
    assert.deepEqual(inHouse(), [["Losartana", "Ana", 20]]);
    clear();
    const again = app.put(MEDS, med("Losartana"));
    await call("cronologia/estoque/save", { nome: "Losartana", quem: "Ana", tem: 20 });
    await update(MEDS, again, med("Losartana 50 mg"));
    assert.deepEqual(inHouse(), [["Losartana 50 mg", "Ana", 20]]);
  });

  it("este e os próximos: a parte nova da série fica com o aviso da de antes, ou com o que a pessoa escolheu agora", async () => {
    for (const [asked, now] of [[undefined, 30], [10, 10]]) {
      clear();
      const uid = app.put(CASA, { ...WEEKLY, summary: "Natação" });
      home.agenda.guarda(CASA, uid, 30);
      await update(CASA, uid, { ...WEEKLY, summary: "Natação do Davi", start: "2027-03-29T10:00:00", end: "2027-03-29T11:00:00" }, { recurrence_id: rid(CASA, uid, "2027-03-29"), recurrence_range: "THISANDFUTURE", ...(asked ? { avisar: asked } : {}) });
      const part = model.calendars[CASA].events.find((e) => e.uid !== uid).uid;
      await until(() => notice(`${CASA}|${part}`) != null, "o aviso da parte nova");
      assert.equal(notice(`${CASA}|${part}`), now);
      assert.equal(notice(`${CASA}|${uid}`), 30);
    }
  });

  it("este e os próximos, com o aviso tirado: a parte nova fica sem", async () => {
    clear();
    const uid = app.put(CASA, { ...WEEKLY, summary: "Natação" });
    home.agenda.guarda(CASA, uid, 30);
    await update(CASA, uid, { ...WEEKLY, summary: "Natação do Davi", start: "2027-03-29T10:00:00", end: "2027-03-29T11:00:00" }, { recurrence_id: rid(CASA, uid, "2027-03-29"), recurrence_range: "THISANDFUTURE", avisar: null });
    await new Promise((r) => setTimeout(r, 30));
    assert.deepEqual(Object.entries(store.data.avisar).filter(([k]) => !k.startsWith(`${CASA}|${uid}`)), []);
  });

  it("só um dia da série: o aviso escolhido vale só para ele; sem dizer nada, o de antes fica como estava", async () => {
    clear();
    const uid = app.put(CASA, { ...WEEKLY, summary: "Natação" });
    home.agenda.guarda(CASA, uid, 30);
    const since = store.data.avisar[`${CASA}|${uid}`].em;
    const day = rid(CASA, uid, "2027-03-22");
    const event = { summary: "Natação", start: "2027-03-22T15:00:00", end: "2027-03-22T16:00:00" };
    mock.timers.setTime(NOON + 60000);
    await update(CASA, uid, event, { recurrence_id: day });
    assert.deepEqual(store.data.avisar, { [`${CASA}|${uid}`]: { min: 30, em: since } });
    await update(CASA, uid, event, { recurrence_id: day, avisar: 10 });
    await new Promise((r) => setTimeout(r, 30));
    assert.deepEqual([notice(`${CASA}|${uid}`), notice(`${CASA}|${uid}|${day}`)], [30, 10]);
    assert.equal(Object.keys(store.data.avisar).length, 2);
    mock.timers.setTime(NOON);
  });

  it("a folha do Como se faz: a rotina guarda; o compromisso comum, não", async () => {
    clear();
    const keep = mock.method(home.como, "guarda", () => {});
    const sheet = { id: "folha-1", titulo: "Filtro" };
    for (const description of ["#rotina", ""]) {
      const uid = app.put(CASA, { ...WEEKLY, summary: "Trocar o filtro", description });
      await update(CASA, uid, { ...WEEKLY, summary: "Trocar o filtro", description }, { folha: sheet });
    }
    assert.deepEqual(keep.mock.calls.map((c) => c.arguments[2]), [sheet]);
    keep.mock.restore();
  });

  it("a folha nova da parte nova da série é procurada pelo nome; a da rotina toda fica na própria rotina", async () => {
    clear();
    const keep = mock.method(home.como, "guarda", () => {});
    const find = mock.method(home.como, "storeNew", () => {});
    const sheet = { id: "folha-1", titulo: "Filtro" };
    const routine = { ...WEEKLY, summary: "Trocar o filtro", description: "#rotina" };
    const uid = app.put(CASA, routine);
    await update(CASA, uid, routine, { folha: sheet });
    assert.deepEqual([keep.mock.calls.map((c) => c.arguments), find.mock.callCount()], [[[CASA, uid, sheet]], 0]);
    await update(CASA, uid, { ...routine, start: "2027-03-29T10:00:00", end: "2027-03-29T11:00:00" }, { recurrence_id: rid(CASA, uid, "2027-03-29"), recurrence_range: "THISANDFUTURE", folha: sheet });
    assert.deepEqual([keep.mock.callCount(), find.mock.calls.map((c) => [c.arguments[1].start, c.arguments[2]])], [1, [["2027-03-29T10:00:00", sheet]]]);
    keep.mock.restore();
    find.mock.restore();
  });

  it("mudar um compromisso comum não faz o calendário ser dos modelos do app; mudar uma rotina, sim", async () => {
    clear();
    store.data.kind_cals = [];
    const started = mock.method(home, "startedHere", () => {});
    const plain = { summary: "Dentista", start: "2027-03-20T10:00:00", end: "2027-03-20T11:00:00" };
    await update(CASA, app.put(CASA, plain), { ...plain, location: "Centro" });
    await call("calendar/event/create", { entity_id: CASA, event: { ...plain, summary: "Consulta" } });
    assert.deepEqual([store.data.kind_cals, started.mock.callCount()], [[], 0]);
    await update(CASA, app.put(CASA, { ...plain, summary: "Varrer" }), { ...plain, summary: "Varrer", description: "#rotina" });
    assert.deepEqual([store.data.kind_cals, started.mock.callCount()], [[CASA], 1]);
    started.mock.restore();
  });

  it("apagar só um dia diz aos preparativos e à contagem qual dia foi, e ao dono como ele era", async () => {
    clear();
    const uid = app.put(CASA, { ...WEEKLY, summary: "Natação" });
    const day = rid(CASA, uid, "2027-03-22");
    const spies = [home.preparos, home.contagem].map((o) => mock.method(o, "apagou", () => {}));
    const owner = mock.method(home.agenda, "mudou", () => {});
    await call("calendar/event/delete", { entity_id: CASA, uid, recurrence_id: day });
    for (const spy of spies) assert.deepEqual(spy.mock.calls.map((c) => [c.arguments[0], c.arguments[1], c.arguments[2].recurrence_id]), [[CASA, uid, day]]);
    const told = owner.mock.calls[0].arguments[0];
    assert.deepEqual([told.cal, told.antes.summary, told.antes.start.slice(0, 10), told.depois], [CASA, "Natação", "2027-03-22", null]);
    for (const spy of [...spies, owner]) spy.mock.restore();
  });

  it("a janela que já tinha tentado, com o app reaberto no meio, acha o que entrou; uma nova cria", async () => {
    clear();
    const event = { summary: "Dentista", start: "2027-03-20T10:00:00", end: "2027-03-20T11:00:00", description: "" };
    app.put(CASA, event);
    await call("calendar/event/create", { entity_id: CASA, event, pedido: "pedido-1", de_novo: true });
    assert.equal(days(CASA, "Dentista").length, 1);
    await call("calendar/event/create", { entity_id: CASA, event, pedido: "pedido-2", de_novo: false });
    assert.equal(days(CASA, "Dentista").length, 2);
    await call("calendar/event/create", { entity_id: CASA, event, pedido: "pedido-2" });
    assert.equal(days(CASA, "Dentista").length, 2);
  });

  it("a etiqueta que veio com o evento novo é guardada; sem ela, nada", async () => {
    clear();
    const keep = mock.method(home.etiquetas, "guarda", () => {});
    const event = { ...WEEKLY, summary: "Regar", description: "#rotina" };
    await call("calendar/event/create", { entity_id: CASA, event });
    await call("calendar/event/create", { entity_id: CASA, event: { ...event, summary: "Varrer" }, etiqueta: "" });
    await call("calendar/event/create", { entity_id: CASA, event: { ...event, summary: "Lavar" }, etiqueta: 12 });
    assert.equal(keep.mock.callCount(), 0);
    await call("calendar/event/create", { entity_id: CASA, event: { ...event, summary: "Passar" }, etiqueta: "aa-bb-01" });
    assert.deepEqual(keep.mock.calls.map((c) => [c.arguments[0].summary, c.arguments[1]]), [["Passar", "aa-bb-01"]]);
    keep.mock.restore();
  });
});

describe("A leitura de um calendário inteiro, para o backup", () => {
  const windows = () => app.requests.filter((r) => r.url.pathname.endsWith(`/calendars/${CASA}`)).map((r) => ["start", "end"].map((k) => r.url.searchParams.get(k).slice(0, 10)));

  it("de um ano atrás a 400 dias à frente", async () => {
    clear();
    app.requests.length = 0;
    await calendars.readCalendar(CASA);
    // 400 dias depois de 10 de março de 2027: 366 até 10 de março de 2028, e mais 34
    assert.deepEqual(windows()[0], ["2026-03-10", "2028-04-13"]);
  });

  it("um backup velho: para trás, em pedaços de 800 dias, até o primeiro dia dele", async () => {
    clear();
    app.requests.length = 0;
    // 800 dias antes de 10 de março de 2026 é 31 de dezembro de 2023 (365, 365 e os 70 dias do ano até 10 de março); mais 800, 22 de outubro de 2021
    app.put(CASA, { summary: "Viagem", start: "2023-12-29", end: "2024-01-02" }); // cruza os dois pedaços
    app.put(CASA, { summary: "Festa", start: "2022-05-01", end: "2022-05-02" });
    const events = await calendars.readCalendar(CASA, Date.parse("2023-06-01T00:00:00-03:00"));
    assert.deepEqual(windows().filter(([a]) => a < "2024-01-01"), [["2023-12-31", "2026-03-10"], ["2021-10-22", "2023-12-31"]]);
    assert.deepEqual(events.map((e) => e.summary).sort(), ["Festa", "Viagem"]);
  });

  it("no máximo 12 pedaços, por mais velho que o backup diga que é", async () => {
    clear();
    app.requests.length = 0;
    await calendars.readCalendar(CASA, Date.parse("1950-01-01T00:00:00Z"));
    assert.equal(windows().filter(([a]) => a < "2026-03-10").length, 12);
  });

  it("o calendário que não responde fica de fora, com o nome que a pessoa deu; o escondido e sem nada do app não conta", async () => {
    clear();
    app.put(CASA, { summary: "Dentista", start: "2027-03-20", end: "2027-03-21" });
    await call("cronologia/prefs/set_calendar", { entity_id: MEDS, prefs: { name: "Remédios da Ana" } });
    const state = (id, v) => calendars.setCalState(id, { entity_id: id, state: v, attributes: { friendly_name: `Nome de ${id}` } });
    state(MEDS, "unavailable");
    state("calendar.ana", "unavailable");
    store.data.kind_cals = [];
    let all = await calendars.allEvents();
    assert.deepEqual(all.cals.map((c) => [c.entity_id, c.name, c.events.length, c.series.length]), [[CASA, CASA, 1, 1]]);
    assert.deepEqual(all.fora, ["Remédios da Ana", "Nome de calendar.ana"]);
    store.setCalendar("calendar.ana", { hidden: true });
    store.setCalendar(MEDS, { hidden: true });
    store.data.kind_cals = [MEDS];
    all = await calendars.allEvents();
    assert.deepEqual(all.fora, ["Remédios da Ana"]);
    for (const id of app.cals) state(id, "off");
  });
});
