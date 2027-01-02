// As ferramentas do CorrerIA sobre a agenda e as Opções, nas beiradas: qual calendário recebe, o que entra no dia, até quando vai, de quem é, e o que cada
// opção diz e guarda.
import { afterEach, beforeEach, describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import { at } from "./helpers.mjs";
import { liveTools } from "./live-tools.mjs";

const NOW = at(2026, 11, 3, 10, 0); // terça
beforeEach(() => mock.timers.enable({ apis: ["Date"], now: NOW.getTime() }));
afterEach(() => mock.timers.reset());

const CREATE = 1;
const DELETE = 2;
const UPDATE = 4;
/** Calendários de mentira: {id: [nome, o que aceita, fora do ar]}. */
const states = (list) => () => new Map(Object.entries(list).map(([id, [name, features, off]]) => [`calendar.${id}`, { state: off ? "unavailable" : "off", attributes: { friendly_name: name, supported_features: features } }]));
const house = (o = {}) => liveTools({ now: () => NOW, ...o });
const refuses = (promise, re) => assert.rejects(promise, re);

const T3 = (hour) => `2026-11-03T${hour}:00-03:00`;

describe("Qual calendário recebe o que é novo", () => {
  const pick = (list, app = {}) => (house({ calStates: states(list), app }).tools.padrao() || { id: "nenhum" }).id;

  it("o que deixa mudar e apagar vem antes do que só apaga, e este antes do que só cria", () => {
    assert.equal(pick({ a: ["A", CREATE], b: ["B", CREATE | DELETE], c: ["C", CREATE | UPDATE], d: ["D", CREATE | DELETE | UPDATE] }), "calendar.d");
    assert.equal(pick({ a: ["A", CREATE], b: ["B", CREATE | DELETE], c: ["C", CREATE | UPDATE] }), "calendar.b");
    assert.equal(pick({ a: ["A", CREATE], c: ["C", CREATE | UPDATE] }), "calendar.a");
  });

  it("o que não aceita e o que está fora do ar não servem; o escondido, só se for o único", () => {
    assert.equal(pick({ a: ["A", DELETE | UPDATE], b: ["B", 7, true], c: ["C", CREATE] }), "calendar.c");
    assert.equal(pick({ a: ["A", 0], b: ["B", 7, true] }), "nenhum");
    const h = house({ calStates: states({ c: ["C", CREATE] }) });
    h.store.setCalendar("calendar.c", { hidden: true });
    assert.equal(h.tools.padrao().id, "calendar.c");
  });

  it("o do remédio é o de nome parecido, se ele aceita e está no ar; o da pessoa também", () => {
    const list = { casa: ["Casa", 7], remedios: ["Remédios", 7, true], saude: ["Saúde", DELETE | UPDATE], ana: ["Ana", 7, true], beto: ["Beto", DELETE | UPDATE] };
    const { tools } = house({ calStates: states(list) });
    assert.equal(tools.ofModel("remedio").id, "calendar.casa");
    assert.throws(() => tools.ofPerson("Ana"), /Ana não tem calendário.*Os que aceitam compromissos novos: Casa \(calendar\.casa\)\./);
    assert.throws(() => tools.ofPerson("Beto"), /Beto não tem calendário/);
  });
});

describe("O que a agenda diz de cada dia", () => {
  const CALS = { casa: ["Casa", 7], ana: ["Ana", 7], beto: ["Beto", 7, true] };
  const withEvents = (events, more = {}) => house({ calStates: states(CALS), fetchEvents: async (cal) => events[cal] || [], ...more });
  const ev = (summary, start, end, more = {}) => ({ uid: summary, summary, start, end, ...more });
  const T = (day, hour) => `2026-11-0${day}T${hour}:00-03:00`;

  it("entra o que toca o dia, e não o que acaba ou começa exatamente na virada", async () => {
    const h = withEvents({ "calendar.casa": [
      ev("acabou na virada", T(2, "22:00"), T(3, "00:00")),
      ev("passa da virada", T(2, "22:00"), T(3, "00:30")),
      ev("lembrete na virada", T(3, "00:00"), T(3, "00:00")),
      ev("lembrete de ontem", "2026-11-02T23:59:59-03:00", "2026-11-02T23:59:59-03:00"),
      ev("última hora", T(3, "23:00"), T(4, "00:00")),
      ev("amanhã", T(4, "00:00"), T(4, "01:00")),
    ] });
    const { lista } = await h.tools.eventos(NOW, NOW);
    assert.deepEqual(lista.map((x) => x.e.summary), ["passa da virada", "lembrete na virada", "última hora"]);
  });

  it("diz até quando vai só quando passa do dia", () => {
    const { tools } = withEvents({});
    const cal = { id: "calendar.casa", nome: "Casa" };
    const read = (start, end) => {
      const r = tools.evento({ cal, e: ev("x", start, end), s: new Date(start.length === 10 ? `${start}T00:00:00` : start).getTime(), f: new Date(end.length === 10 ? `${end}T00:00:00` : end).getTime() });
      return [r.data, r.ate, r.termina];
    };
    assert.deepEqual(read("2026-11-03", "2026-11-04"), ["2026-11-03", undefined, undefined]);
    assert.deepEqual(read("2026-11-03", "2026-11-06"), ["2026-11-03", "2026-11-05", undefined]);
    assert.deepEqual(read(T(3, "22:00"), T(4, "00:00")), ["2026-11-03", undefined, undefined]);
    assert.deepEqual(read(T(3, "22:00"), T(4, "02:00")), ["2026-11-03", undefined, "2026-11-04"]);
  });

  it("de quem é cada um: a pessoa do calendário, e o resto é da casa", async () => {
    const h = withEvents({ "calendar.casa": [ev("Faxina", T(3, "09:00"), T(3, "10:00"))], "calendar.ana": [ev("Consulta", T(3, "11:00"), T(3, "12:00"))] });
    const owners = h.tools.donos(NOW);
    assert.deepEqual([...owners], [["calendar.ana", "Ana"]], "o calendário do Beto está fora do ar");
    const { lista, falhas } = await h.tools.eventos(NOW, NOW);
    assert.deepEqual(lista.map((x) => h.tools.evento(x, true, owners).de), ["casa", "Ana"]);
    assert.deepEqual(falhas, ["Beto"]);
  });

  it("numa série, acha a vez pedida: pelo dia dela, ou pela hora em que está", async () => {
    const turn = (d, rid, hour) => ev("aula", T(d, hour), T(d, "20:00"), { recurrence_id: rid, rrule: "FREQ=DAILY" });
    const list = [turn(2, "20261102T180000", "18:00"), turn(3, "20261103T180000", "19:00"), turn(4, "20261104T180000", "18:00")];
    const h = withEvents({ "calendar.casa": list });
    const found = async (when) => (await h.tools.findEvent(`calendar.casa|aula|${when}`)).raw.recurrence_id;
    assert.equal(await found("20261103T180000"), "20261103T180000", "a vez mudada para as 19h continua a mesma vez");
    assert.equal(await found(T(4, "18:00")), "20261104T180000");
  });
});

describe("A vez que o app acompanha", () => {
  it("acha pelo calendário, pelo evento e pela hora; a de outro calendário, de outro evento ou de outra hora, não", () => {
    const h = house();
    const when = T3("18:00");
    const turn = (cal, uid, start, more = {}) => ({ cal, start: Date.parse(start), raw: { ...(uid ? { uid } : {}), summary: "Banho", ...more } });
    const right = turn("calendar.casa", "u1", when);
    const noUid = turn("calendar.casa", "", when);
    const list = [turn("calendar.ana", "u1", when), turn("calendar.casa", "u2", when), turn("calendar.casa", "u1", T3("19:00")), right, noUid];
    h.home.findOccurrence = () => null;
    h.home.occurrences = () => list;
    assert.equal(h.tools.instance(`calendar.casa|u1|${when}`), right);
    assert.equal(h.tools.instance(`calendar.casa|Banho|${when}`), noUid, "sem uid, vale o nome");
    assert.equal(h.tools.instance(`calendar.casa|u9|${when}`), null);
    const moved = turn("calendar.casa", "u3", T3("20:00"), { recurrence_id: "20261103T180000" });
    list.push(moved);
    assert.equal(h.tools.instance("calendar.casa|u3|20261103T180000"), moved, "a vez mudada de hora");
  });
});

describe("As férias e o calendário de cada um", () => {
  it("férias que acabam hoje ainda valem; as que acabaram ontem, não", async () => {
    const h = house();
    await refuses(h.ask("ferias", { de: "2026-11-01", ate: "2026-11-02" }), /já passaram|já passou/);
    assert.match(await h.ask("ferias", { de: "2026-11-01", ate: "2026-11-03" }), /^Férias de 01\/11\/2026 a 03\/11\/2026/);
    assert.deepEqual(h.store.data.app.away, { from: "2026-11-01", to: "2026-11-03" });
  });

  it("dizer de quem é o calendário guarda na pessoa certa, e o que ela já tinha fica", async () => {
    const h = house({ app: { people: { Ana: { nasc: "1990-05-10" }, Beto: { nasc: "1988-01-02" } } } });
    await h.ask("mudar_calendario", { calendario: "calendar.casa", de_quem: "beto" });
    assert.deepEqual(h.store.data.app.people, { Ana: { nasc: "1990-05-10" }, Beto: { nasc: "1988-01-02", cal: "calendar.casa" } });
    await h.ask("mudar_calendario", { calendario: "calendar.casa", de_quem: "ninguém" });
    assert.deepEqual(h.store.data.app.people, { Ana: { nasc: "1990-05-10" }, Beto: { nasc: "1988-01-02", cal: false } });
  });

  it("a pessoa do Home Assistant, sem nada guardado, também recebe e perde o calendário", async () => {
    const h = house();
    await h.ask("mudar_calendario", { calendario: "calendar.casa", de_quem: "Ana" });
    assert.deepEqual(h.store.data.app.people, { Ana: { cal: "calendar.casa" } });
    await h.ask("mudar_calendario", { calendario: "calendar.casa", de_quem: "ninguém" });
    assert.deepEqual(h.store.data.app.people, { Ana: { cal: false } });
  });
});

describe("As Opções pela conversa", () => {
  it("cada integração diz se está ligada, uma por uma", async () => {
    for (const [key, name] of [["resolvia_on", "resolvia"], ["gerencia_on", "gerencia"], ["memoria_on", "memoria"], ["odisseia_on", "odisseia"], ["sono_on", "google_health"], ["sair_on", "hora_de_sair"], ["football_on", "futebol"]]) {
      const { integracoes } = await house({ app: { [key]: true } }).ask("opcoes");
      const on = Object.entries(integracoes).filter(([k, v]) => v && k !== "usar_ia").map(([k]) => k);
      assert.deepEqual(on, [name]);
    }
  });

  it("os avisos: numa casa que nunca mexeu, só o que se pediu muda", async () => {
    const h = house();
    await h.ask("avisos", { atraso_minutos: 1440 });
    assert.deepEqual([h.store.data.app.alerts.meds, h.store.data.app.alerts.late], [true, 1440]);
    await refuses(h.ask("avisos", { atraso_minutos: 1441 }), /0 \(não avisa\) a 1440/);
    await h.ask("avisos", { remedios: false });
    assert.deepEqual([h.store.data.app.alerts.meds, h.store.data.app.alerts.late], [false, 1440]);
  });

  it("mudar só o aviso da agenda não mexe nos remédios", async () => {
    const h = house();
    await h.ask("avisos", { agenda: true });
    assert.equal(h.store.data.app.agenda_mudou, true);
    assert.equal(h.store.data.app.alerts ?? null, null);
  });

  it("o Não avisar entre da casa muda aqui; com o CorrerIA mandando, só lá, e o resto continua mudando", async () => {
    const h = house();
    await h.ask("mudar_opcoes", { nao_avisar_entre: "22:00-07:00" });
    assert.equal((await h.ask("opcoes")).opcoes.nao_avisar_entre, "22:00-07:00");
    h.home.naoAvisar = () => ({ de: "23:00", ate: "06:00", correria: true });
    await refuses(h.ask("mudar_opcoes", { nao_avisar_entre: "21:00-07:00" }), /é o do CorrerIA/);
    assert.doesNotMatch(String(await h.ask("mudar_opcoes", { documentos: true })), /é o do CorrerIA/);
  });

  it("a diarista: R$ 1 já vai para Contas a pagar, zero não vai, e os limites valem", async () => {
    const h = house({ app: { gerencia_on: true } });
    const pay = (v) => h.ask("mudar_opcoes", { dia_da_diarista: true, diarista_valor: v });
    await pay(1);
    assert.deepEqual([h.store.data.app.diarista.valor, h.store.data.app.diarista.conta], [1, true]);
    await pay(10000);
    assert.equal(h.store.data.app.diarista.valor, 10000);
    await refuses(pay(10000.01), /de 0 a 10000/);
    await pay(0);
    assert.equal(h.store.data.app.diarista.conta, false);
    await h.ask("mudar_opcoes", { diarista_dia_da_guia: 28 });
    assert.equal(h.store.data.app.diarista.dia, 28);
    await refuses(h.ask("mudar_opcoes", { diarista_dia_da_guia: 29 }), /de 1 a 28/);
  });

  it("quem vira pet sai do placar, e só ele", async () => {
    const h = house({ app: { people: { Aurora: {} }, score: { enabled: true, participants: ["Ana", "Aurora", "Beto"] } } });
    await h.ask("pessoas", { acao: "mudar", nome: "Aurora", pet: true });
    assert.deepEqual(h.store.data.app.score.participants, ["Ana", "Beto"]);
    assert.equal(h.store.data.app.people.Aurora.pet, true);
  });
});
