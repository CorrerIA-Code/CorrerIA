// As ferramentas de compromisso da IA nas beiradas: o período mais longo que se pode pedir, quanto dura o que não tem fim, a dose marcada para agora, o
// limite de cada número e o calendário que não deixa mudar. Casa inventada.
import { afterEach, beforeEach, describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import { occurrenceKey } from "../rootfs/app/services/kinds.js";
import { liveTools } from "./live-tools.mjs";

const NOW = new Date("2027-03-10T12:00:00-03:00"); // uma quarta-feira
const [CASA, MEDS] = ["calendar.casa", "calendar.remedios"];
beforeEach(() => mock.timers.enable({ apis: ["Date"], now: NOW.getTime() }));
afterEach(() => mock.timers.reset());
const house = (o = {}) => liveTools({ now: () => new Date(), ...o });
const events = (h, cal = CASA) => h.modelo.calendars[cal].events.map((e) => h.modelo.occurrences(cal, NOW - 40 * 864e5, +NOW + 800 * 864e5).find((x) => x.uid === e.uid));
const no = (promise, message) => assert.rejects(promise, (err) => (message instanceof RegExp ? message.test(err.message) : err.message === message) || assert.fail(err.message));
/** N dias depois de 10 de março de 2027, pelo calendário. */
const day = (n) => new Date(Date.UTC(2027, 2, 10 + n)).toISOString().slice(0, 10);

describe("Achar um horário livre", () => {
  const open = () => {
    const h = house({ app: { horario_livre: true } });
    h.tools.donos = () => new Map([[CASA, "Ana"], [MEDS, "Beto"]]);
    return h;
  };

  it("de 15 minutos ao máximo, e um período de um dia só a um ano", async () => {
    const h = open();
    const ask = (o) => h.ask("horario_livre", o);
    for (const [minutos, ok] of [[14, false], [15, true], [60.5, false]]) await (ok ? ask({ minutos }) : no(ask({ minutos }), /^minutos: de 15 a/));
    const top = Number((await ask({ minutos: 1e9 }).catch((e) => e.message)).match(/a (\d+)/)[1]);
    await ask({ minutos: top });
    await no(ask({ minutos: top + 1 }), /^minutos: de 15 a/);
    assert.ok((await ask({ de: day(1), ate: day(1) })).horarios.every((x) => x.data === day(1)));
    await no(ask({ de: day(5), ate: day(4) }), /^O fim do período/);
    await ask({ ate: day(366) });
    await no(ask({ ate: day(367) }), "Período grande demais (até 366 dias).");
  });

  it("o passado não conta, e um horário só não serve se for compromisso de quem foi perguntado", async () => {
    const h = open();
    h.criar({ summary: "Trabalho", start: `${day(1)}T00:00:00`, end: `${day(1)}T23:59:00`, description: "" }, CASA);
    h.criar({ summary: "Regar", start: `${day(2)}T00:00:00`, end: `${day(2)}T23:59:00`, description: "#rotina" }, CASA);
    const days = async (o) => [...new Set((await h.ask("horario_livre", { quantos: 10, ...o })).horarios.map((x) => x.data))];
    assert.ok(!(await days({ de: day(-5), ate: day(0) })).some((d) => d < day(0)));
    assert.deepEqual(await days({ de: day(1), ate: day(1) }), []);
    assert.deepEqual(await days({ de: day(1), ate: day(1), pessoas: ["Beto"] }), [day(1)]);
    assert.deepEqual(await days({ de: day(2), ate: day(2) }), [day(2)], "a rotina não ocupa a pessoa");
  });
});

describe("Ler a agenda", () => {
  it("até dez anos por vez (3.660 dias), e um dia só", async () => {
    const h = house();
    await h.ask("agenda", { de: day(0), ate: day(0) });
    for (const name of ["agenda", "feriados"]) {
      await h.ask(name, { de: day(0), ate: day(3660) });
      await no(h.ask(name, { de: day(0), ate: day(3661) }), /^Período grande demais/);
      await no(h.ask(name, { de: day(3), ate: day(2) }), /./);
    }
    assert.match(await h.ask("feriados", { de: "2027-09-07", ate: "2027-09-07" }), /^2027-09-07 \(ter/);
  });

  it("em pedaços: quantos vieram, e de qual continuar; no último, acabou", async () => {
    const h = house();
    for (let i = 1; i <= 5; i++) h.criar({ summary: `Consulta ${i}`, start: `${day(i)}T10:00:00`, end: `${day(i)}T11:00:00`, description: "" }, CASA);
    const page = async (a_partir_de) => {
      const r = await h.ask("agenda", { limite: 2, ...(a_partir_de ? { a_partir_de } : {}) });
      return [r.encontrados, r.mostrando, r.eventos.length, r.proximo];
    };
    assert.deepEqual([await page(), await page(3), await page(4), await page(5)], [[5, 2, 2, 3], [5, 2, 2, 5], [5, 2, 2, undefined], [5, 1, 1, undefined]]);
  });
});

describe("Os anexos", () => {
  it("o item pelo id, pela vez ou pelo nome; o tamanho em KB, e ao menos 1", async () => {
    const h = house({ arquivos: null });
    const uid = h.criar({ summary: "Trocar o filtro", start: day(3), end: day(4), description: "#manutencao" }, CASA);
    const key = `${CASA}|${typeof uid === "string" ? uid : h.modelo.calendars[CASA].events[0].uid}`;
    const files = { ler: () => ({ itens: { a: { chave: key, tipo: "manutencao", arquivos: [["nota.pdf", 100], ["manual.pdf", 1536000]].map(([nome, tamanho]) => ({ nome, tamanho, mime: "application/pdf", em: NOW.toISOString() })) }, b: { chave: `${CASA}|sumiu`, tipo: "conta", titulo: "Luz", arquivos: [] } } }) };
    h.tools.arquivos = files;
    const found = async (item) => (await h.ask("anexos", { item }).then((r) => (typeof r === "string" ? [] : r))).map((x) => x.item);
    for (const item of [key, `${key}|${day(3)}`, "filtro"]) assert.deepEqual(await found(item), ["Trocar o filtro"], item);
    assert.deepEqual([await found("luz"), await found("outra coisa")], [["Luz"], []]);
    assert.deepEqual((await h.ask("anexos", { item: key }))[0].anexos.map((a) => a.tamanho_kb), [1, 1500]);
    h.tools.index = () => ({});
    assert.deepEqual(await found("luz"), ["Luz"], "antes da primeira leitura da agenda");
  });
});

describe("Criar um compromisso, um remédio, uma rotina ou uma conta", () => {
  const create = async (o, options) => {
    const h = house(options);
    const answer = await h.ask("criar_compromisso", { titulo: "Teste", ...o });
    const all = [...events(h), ...events(h, MEDS)];
    return { h, answer, ev: all[0] };
  };
  const span = (ev) => [ev.start.slice(0, 16), ev.end.slice(0, 16)];

  it("sem o fim: o remédio dura 15 minutos, a rotina 30 e o compromisso 1 hora; o fim igual ao começo é no dia seguinte", async () => {
    const at = { data: day(1), inicio: "14:00" };
    for (const [tipo, end] of [["remedio", "14:15"], ["rotina", "14:30"], ["compromisso", "15:00"]]) assert.deepEqual(span((await create({ tipo, ...at })).ev), [`${day(1)}T14:00`, `${day(1)}T${end}`], tipo);
    assert.deepEqual(span((await create({ ...at, fim: "14:00" })).ev), [`${day(1)}T14:00`, `${day(2)}T14:00`]);
  });

  it("a dose de hoje que já passou começa amanhã; a de agora, hoje", async () => {
    for (const [inicio, first] of [["11:59", day(1)], ["12:00", day(0)], ["12:01", day(0)]]) assert.equal((await create({ tipo: "remedio", data: day(0), inicio })).ev.start.slice(0, 10), first, inicio);
  });

  it("volta_dias de 1 a 365, e a conta de qualquer valor acima de zero", async () => {
    for (const volta_dias of [1, 365]) await create({ tipo: "rotina", data: day(1), volta_dias });
    for (const volta_dias of [0, 366]) await no(create({ tipo: "rotina", data: day(1), volta_dias }), "volta_dias: de 1 a 365.");
    for (const valor of [0.5, 1]) assert.match((await create({ tipo: "conta", data: day(1), valor })).ev.description, valor === 1 ? /1,00/ : /0,50/);
    for (const valor of [0, -3]) await no(create({ tipo: "conta", data: day(1), valor }), "Conta precisa do valor (em reais).");
  });

  it("a repetição pode acabar no mesmo dia em que começa, e não antes", async () => {
    const { ev } = await create({ data: day(1), repete: "semanal", repete_ate: day(1) });
    assert.match(ev.rrule || "", /UNTIL=20270311/);
    await no(create({ data: day(2), repete: "semanal", repete_ate: day(1) }), /repete_ate/);
  });

  it("no dia todo, o aviso é em dias; com horário, em minutos", async () => {
    const h = house();
    const given = [];
    h.tools.createEvent = async (cal, ev, o) => void given.push(o.avisar);
    h.tools.createdId = async () => "";
    const ask = (o) => h.ask("criar_compromisso", { titulo: "Teste", data: day(5), ...o });
    await ask({ avisar_antes: "1 dia" });
    await ask({ avisar_antes: "2 dias" });
    await ask({ avisar_antes: "10 minutos", inicio: "10:00" });
    assert.deepEqual(given, [1440, 2880, 10]);
    await no(ask({ avisar_antes: "1 hora" }), /é em dias/);
    await no(ask({ avisar_antes: "no dia", inicio: "10:00" }), /só vale num compromisso de dia todo/);
  });
});

describe("Mudar um compromisso", () => {
  const change = async (event, o, { cal = CASA, features, ...options } = {}) => {
    const h = house(options);
    h.criar({ description: "", ...event }, cal);
    if (features != null) h.modelo.calendars[cal].features = features;
    await h.ask("editar_compromisso", { id: occurrenceKey(cal, events(h, cal)[0]), ...o });
    return events(h, cal)[0];
  };
  const ALL_DAY = { summary: "Teste", start: day(3), end: day(4) };

  it("do dia todo para um horário: 15 minutos, 30 ou 1 hora, como no novo; o fim igual ao começo é no dia seguinte", async () => {
    for (const [description, end] of [["#remedio\nQuem toma: Ana", "14:15"], ["#rotina", "14:30"], ["", "15:00"]]) {
      const ev = await change({ ...ALL_DAY, description }, { inicio: "14:00" });
      assert.deepEqual([ev.start.slice(0, 16), ev.end.slice(0, 16)], [`${day(3)}T14:00`, `${day(3)}T${end}`], description);
    }
    assert.equal((await change(ALL_DAY, { inicio: "14:00", fim: "14:00" })).end.slice(0, 16), `${day(4)}T14:00`);
  });

  it("o calendário precisa deixar mudar, ou criar e apagar", async () => {
    for (const features of [7, 3]) assert.equal((await change(ALL_DAY, { titulo: "Outro" }, { features })).summary, "Outro");
    for (const features of [0, 1, 2]) await no(change(ALL_DAY, { titulo: "Outro" }, { features }), /não deixa mudar compromissos/);
  });

  it("a conta de menos de um real vale; a de zero, não", async () => {
    const bill = { ...ALL_DAY, description: "#conta\nValor: 10,00" };
    assert.match((await change(bill, { valor: 0.5 })).description, /0,50/);
    await no(change(bill, { valor: 0 }), "valor inválido: 0.");
  });

  it("os quilômetros novos levam a manutenção para o dia da conta; com uma data pedida, ou os mesmos quilômetros, fica o dia", async () => {
    const h = house({ app: { carros_on: true } });
    await h.home.carros.salva({ nome: "Carro da Ana", por_mes: 1000, km: 40000 }, NOW.getTime());
    await h.ask("criar_compromisso", { tipo: "manutencao", titulo: "Óleo", a_cada: "1 ano", ultima_vez: day(0), km_ultima_vez: 40000, a_cada_km: 6000, carro: "Carro da Ana" });
    const edit = (o) => h.ask("editar_compromisso", { id: occurrenceKey(CASA, events(h)[0]), ...o }).then(() => events(h)[0].start);
    const near = (date, n) => assert.ok(date >= day(n - 5) && date <= day(n + 5), `${date}, e não perto de ${day(n)}`);
    near(events(h)[0].start, 182); // 6.000 km a 1.000 por mês: 6 meses
    near(await edit({ a_cada_km: 3000 }), 91);
    assert.equal(await edit({ data: day(20), a_cada_km: 2000 }), day(20));
    assert.equal(await edit({ a_cada_km: 2000, titulo: "Óleo do motor" }), day(20));
    assert.equal(await edit({ a_cada_km: 0 }), "2028-03-10"); // só pelo tempo: um ano depois da última vez
  });

  it("sem dizer com quantos quilômetros foi feita, vale o que o carro tinha no dia da última vez", async () => {
    const h = house({ app: { carros_on: true } });
    await h.home.carros.salva({ nome: "Carro da Ana", por_mes: 1000, km: 40000 }, NOW.getTime());
    await h.ask("criar_compromisso", { tipo: "manutencao", titulo: "Correia", a_cada: "1 ano", ultima_vez: day(-60) });
    await h.ask("editar_compromisso", { id: occurrenceKey(CASA, events(h)[0]), a_cada_km: 5000, carro: "Carro da Ana" });
    // há dois meses ele tinha uns 38.000: faltam 3.000, e não 5.000
    const { start } = events(h)[0];
    assert.ok(start >= day(86) && start <= day(96), start);
  });

  it("a manutenção nunca feita conta os quilômetros a partir de hoje", async () => {
    const h = house({ app: { carros_on: true } });
    await h.home.carros.salva({ nome: "Carro da Ana", por_mes: 1000, km: 40000 }, NOW.getTime());
    h.criar({ summary: "Correia", start: day(300), end: day(301), description: "#manutencao\nA cada: 12 meses" }, CASA);
    await h.ask("editar_compromisso", { id: occurrenceKey(CASA, events(h)[0]), a_cada_km: 3000, km_ultima_vez: 40000, carro: "Carro da Ana" });
    const { start } = events(h)[0];
    assert.ok(start >= day(86) && start <= day(96), start);
  });

  it("os cômodos, sem repetir, e a regra nova quando a repetição muda", async () => {
    const ev = await change({ ...ALL_DAY, description: "#rotina" }, { comodos: ["Sala", "sala", "Cozinha"], repete: "semanal" });
    assert.match(ev.description, /Sala; ?Cozinha/);
    assert.match(ev.rrule, /^FREQ=WEEKLY/);
    assert.match((await change({ ...ALL_DAY, description: "#rotina", rrule: "FREQ=DAILY" }, { a_cada: "2 semanas" })).rrule, /FREQ=WEEKLY;INTERVAL=2/);
  });
});

describe("Apagar um compromisso com preparativos", () => {
  it("diz quantas tarefas dele continuam no ResolvIA, e só as dele", async () => {
    const h = house();
    const made = ["Praia", "Serra"].map((summary, i) => {
      h.criar({ summary, start: day(20 + i), end: day(21 + i), description: "" }, CASA);
      return occurrenceKey(CASA, events(h).find((e) => e.summary === summary));
    });
    const own = `${CASA}|${h.modelo.calendars[CASA].events[0].uid}|`;
    const tasks = [{ titulo: "Mala" }, { titulo: "Protetor" }, { titulo: "Passagem", feita: true }, { titulo: "Hotel", saiu: true }];
    let gone = false;
    h.home.preparos = { apagou() {}, indice: () => ({ feitos: { [`${CASA}|outro|`]: { sumiu: true, tarefas: [{}] }, [own]: { sumiu: gone, tarefas: tasks } } }) };
    h.tools.deleteEvent = async () => ({});
    assert.doesNotMatch(await h.ask("apagar_compromisso", { id: made[0] }), /preparativos/);
    gone = true;
    assert.match(await h.ask("apagar_compromisso", { id: made[0] }), /2 tarefas dos preparativos continuam no ResolvIA/);
    assert.doesNotMatch(await h.ask("apagar_compromisso", { id: made[1] }), /preparativos/);
  });
});

describe("Os voos pela IA", () => {
  const house2 = (key, inside) => {
    const flights = { calls: [], refreshAll: async () => void flights.calls.push("todos"), refreshFlight: async () => void flights.calls.push("um"), estado: () => ({ voos: [] }), chave: () => key, _activeInDialog: () => inside, adicionar: (o) => ({ id: "v1", nota: "", ...o }) };
    return [house({ voos: flights, app: { voos_on: true } }), flights];
  };

  it("só consulta de novo quando pedem, e o voo novo só com a chave e perto do dia", async () => {
    const [h, flights] = house2("chave-de-teste", true);
    await h.ask("voos", {});
    assert.deepEqual(flights.calls, []);
    await h.ask("voos", { atualizar: true });
    assert.deepEqual(flights.calls, ["todos"]);
    for (const [key, inside, calls] of [["", true, []], ["chave-de-teste", false, []], ["chave-de-teste", true, ["um"]]]) {
      const [other, f] = house2(key, inside);
      await other.ask("gerenciar_voo", { acao: "adicionar", codigo: "XX1234", data: day(1) });
      assert.deepEqual(f.calls, calls);
    }
  });
});
