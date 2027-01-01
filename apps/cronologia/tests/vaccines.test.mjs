// Vacinas em dia (services/vaccine-rules.js, services/vaccine-notices.js): o calendário do SUS de 2026 por idade, o que se marca, o que fica para depois,
// os textos, a caderneta lida pela IA e o aviso no celular. Com o relógio parado. Tudo inventado.
import { at, makeLog, tmpDir } from "./helpers.mjs";
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { Home } from "../rootfs/app/services/home.js";
import { Store } from "../rootfs/app/data/store.js";
import { cleanItem } from "../rootfs/app/ai/ai.js";
import { finds, started, known, brDate, daysUntil, dosesOf, ageText, ageMonths, ageWords, birthAhead, cleanVaccines, brand, nameOf, listNamesOf, toRead, pendingItems, whenText, repeats, summaryOf, sumDays, sumMonths } from "../rootfs/app/services/vaccine-rules.js";

const H = "2026-12-26";
const src = (p, group, today = H) => dosesOf(p, today).filter((d) => d.grupo === group).map((d) => `${d.id} ${d.quando || d.feita}`);
const ids = (p, group, today = H) => dosesOf(p, today).filter((d) => d.grupo === group).map((d) => d.id);
const nbsp = (t) => t.replaceAll("\u00a0", " ");

describe("services/vaccine-rules.js: as datas e os textos", () => {
  it("os meses e os dias: o fim do mês curto, o ano bissexto", () => {
    assert.equal(sumMonths("2026-08-31", 6), "2027-02-28");
    assert.equal(sumMonths("2027-08-31", 6), "2028-02-29");
    assert.equal(sumDays("2026-12-26", 10), "2027-01-05");
    assert.equal(daysUntil("2027-01-01", H), 6);
  });
  it("as frases", () => {
    assert.equal(brDate(H), "26/12/2026");
    assert.deepEqual([0, 15, 48].map(ageText), ["ao nascer", "aos 15 meses", "aos 4 anos"]);
    assert.deepEqual([-1, 0, 1, 7, 30].map((n) => nbsp(whenText(sumDays(H, n), H))), ["", "hoje", "amanhã", "em 7 dias", "em 25/01/2027"]);
    const n = (...l) => l.map((name) => ({ nome: name }));
    assert.deepEqual([n(), n("A"), n("A", "A", "B"), n("A", "B", "C", "D")].map((l) => listNamesOf(l)), ["", "A", "A e B", "A, B e mais 2"]);
    assert.deepEqual(["penta:1", "raiva", "nada"].map(nameOf), ["Penta, 1ª dose", "Raiva", ""]);
    assert.ok(toRead().every(([id, name]) => known(id) && name), "cada uma da lista que a IA recebe tem o nome");
    assert.ok(repeats("gripe") && repeats("x3") && !repeats("bcg:1") && !known("x3"));
  });
});

describe("services/vaccine-rules.js: a idade", () => {
  it("em meses completos; no fim do mês e no 29 de fevereiro, o mesmo aniversário das vacinas", () => {
    const age = (birth, today = H) => ageMonths(birth, today);
    assert.deepEqual([age(H), age("2026-11-27"), age("2026-11-26"), age("2024-12-27"), age("2024-12-26"), age("1954-03-07")], [0, 0, 1, 23, 24, 873]);
    assert.deepEqual([age("2027-01-31", "2027-02-27"), age("2027-01-31", "2027-02-28"), age("2024-02-29", "2026-02-28")], [0, 1, 24]);
    assert.deepEqual([age("2026-12-27"), age(""), age(undefined), age("1954"), age(null)], [null, null, null, null, null], "depois de hoje, ou sem a data");
  });
  it("em palavras: meses até os 2 anos", () => {
    assert.deepEqual([0, 1, 2, 23, 24, 873].map(ageWords), ["menos de 1 mês", "1 mês", "2 meses", "23 meses", "2 anos", "72 anos"]);
  });
  it("o nascimento novo depois de hoje é de quem; o que já estava guardado não impede", () => {
    const people = { Ana: { nasc: "1986-02-10" }, Davi: { nasc: "2027-01-01" }, Beto: {} };
    assert.equal(birthAhead(people, {}, H), "Davi");
    assert.equal(birthAhead(people, { Davi: { nasc: "2027-01-01" } }, H), "");
    assert.deepEqual([birthAhead({ Davi: { nasc: H } }, {}, H), birthAhead(null, undefined, H), birthAhead({ Davi: null }, null, H)], ["", "", ""]);
  });
});

describe("services/vaccine-rules.js: o calendário", () => {
  it("o bebê de 2 meses: o que era ao nascer, o que vence agora e o que vem", () => {
    const p = { nasc: "2026-10-26", vac: { "bcg:1": "2026-10-27", "hbn:1": "2026-10-27" } };
    assert.deepEqual(ids(p, "conferir").sort(), ["penta:1", "pneumo:1", "rota:1", "vip:1"]);
    assert.ok(src(p, "proximas").includes("menc:1 2027-01-26") || ids(p, "proximas").some((x) => dosesOf(p, H).find((d) => d.id === x).quando === "2027-01-26"), "as dos 3 meses, um mês depois");
    assert.deepEqual(src(p, "feitas").sort(), ["bcg:1 2026-10-27", "hbn:1 2026-10-27"]);
  });
  it("a dose atrasada empurra a seguinte pelo intervalo", () => {
    const p = { nasc: "2026-06-01", vac: { "penta:1": "2026-12-20" } };
    const monday = dosesOf(p, H).find((d) => d.id === "penta:2");
    assert.equal(monday.grupo, "proximas");
    assert.ok(monday.quando > "2027-01-15" && monday.quando <= "2027-02-20", `dois meses depois da 1ª (${monday.quando})`);
    assert.equal(monday.vez, true);
    assert.equal(dosesOf(p, H).find((d) => d.id === "penta:3").vez, false, "a 3ª espera a 2ª");
  });
  it("a que passou do limite de idade some (rotavírus), e a hepatite B dos maiores conta as da penta", () => {
    assert.ok(!dosesOf({ nasc: "2024-01-10" }, H).some((d) => d.id.startsWith("rota:")));
    const dose = (vac) => ids({ nasc: "2014-05-05", vac }, "conferir").filter((x) => x.startsWith("hb:"));
    assert.equal(dose({}).length + ids({ nasc: "2014-05-05" }, "proximas").filter((x) => x.startsWith("hb:")).length, 3);
    assert.equal(dose({ "penta:1": "sim", "penta:2": "sim", "penta:3": "sim" }).length, 0);
  });
  it("a febre amarela: o reforço só para quem tomou a 1ª antes dos 5 anos", () => {
    const has = (birth, vac) => dosesOf({ nasc: birth, vac }, H).some((d) => d.id === "fa:2");
    assert.equal(has("2018-01-01", { "fa:1": "2018-10-01" }), true);
    assert.equal(has("2010-01-01", { "fa:1": "2019-10-01" }), false);
    assert.deepEqual(["2014-12-31", "2015-01-01", "2015-01-20"].map((d) => has("2010-01-01", { "fa:1": d })), [true, false, false], "no dia dos 5 anos já não pede a 2ª");
    assert.equal(has("2010-01-01", {}), false, "aos 16 anos, é dose única");
    assert.equal(has("2024-01-01", {}), true);
    assert.equal(has("2024-01-01", { "fa:1": "nao" }), false);
  });
  it("o adulto: a dT dez anos depois da última; a tríplice viral é uma só depois dos 30", () => {
    const p = { nasc: "1986-02-10", vac: { dt: ["2019-03-01"] } };
    assert.ok(src(p, "proximas").includes("dt 2029-03-01"));
    assert.equal(dosesOf(p, H).find((d) => d.id === "scr:1").dose, "Dose única");
    assert.ok(!dosesOf(p, H).some((d) => d.id === "gripe"), "sem a da gripe entre os 6 e os 60 anos");
    assert.ok(dosesOf({ nasc: "1961-02-10" }, H).some((d) => d.id === "gripe"), "aos 65, tem");
    assert.ok(!src({ nasc: "2014-05-05", vac: { "dtp:2": "2018-06-01" } }, "conferir").some((x) => x.startsWith("dt ")), "a conta da dT sai do reforço dos 4 anos");
    assert.ok(src({ nasc: "2014-05-05", vac: { "dtp:2": "2018-06-01" } }, "proximas").includes("dt 2028-06-01"));
  });
  it("a gripe da criança: na primeira vez, a 2ª dose em 30 dias", () => {
    const g = (vac) => dosesOf({ nasc: "2024-06-01", vac: { gripe: vac } }, H).find((d) => d.id === "gripe" && d.grupo !== "feitas");
    assert.deepEqual([g(["2026-12-10"]).quando, g(["2026-12-10"]).dose], ["2027-01-09", "2ª dose"]);
    assert.equal(g(["2025-12-10", "2026-12-10"]).quando, "2027-12-10");
  });
  it("o pet: a raiva todo ano; o que não é cão nem gato, só as de fora da lista", () => {
    assert.deepEqual(src({ pet: true, vac: { raiva: ["2026-01-10"] } }, "proximas"), ["raiva 2027-01-10"]);
    assert.deepEqual(src({ pet: true }, "conferir"), [`raiva ${H}`]);
    assert.deepEqual(src({ pet: true, nasc: "2026-12-01" }, "proximas"), ["raiva 2027-03-01"], "o filhote, aos 3 meses");
    assert.deepEqual(dosesOf({ pet: true, perfil: "outro" }, H), []);
  });
  it("sem a data de nascimento não há conta; sem o dia da última, não há próxima", () => {
    assert.deepEqual(dosesOf({}, H), []);
    const l = dosesOf({ pet: true, vac: { raiva: ["sim"] } }, H);
    assert.deepEqual(l.map((d) => [d.grupo, d.feita, d.semData]), [["feitas", "sim", true]]);
    assert.deepEqual(dosesOf({ pet: true, vac: { raiva: "nao" } }, H).map((d) => d.feita), ["nao"]);
  });
  it("as de fora da lista: a que se repete, a marcada para um dia, a só com o nome", () => {
    const x = (o) => ({ id: "x1", nome: "V4", datas: [], ...o });
    const p = (o) => ({ pet: true, perfil: "outro", vacx: [x(o)] });
    assert.deepEqual(src(p({ datas: ["2026-02-01"], cada: { n: 1, unit: "anos" } }), "proximas"), ["x1 2027-02-01"]);
    assert.deepEqual(src(p({ datas: ["2026-12-20"], cada: { n: 3, unit: "semanas" } }), "proximas"), ["x1 2027-01-10"]);
    assert.deepEqual(src(p({ datas: ["2026-12-20"], cada: { n: 10, unit: "dias" } }), "proximas"), ["x1 2026-12-30"]);
    assert.deepEqual(src(p({ para: "2027-03-01" }), "proximas"), ["x1 2027-03-01"]);
    assert.deepEqual(src(p({}), "conferir"), [`x1 ${H}`]);
    assert.deepEqual(src(p({ datas: ["2026-02-01"] }), "feitas"), ["x1 2026-02-01"], "a que não se repete, só entre as tomadas");
    assert.deepEqual([{ n: 1, unit: "anos" }, { n: 6, unit: "meses" }].map((each) => dosesOf(p({ cada: each }), H)[0].dose), ["Todo ano", "A cada 6 meses"]);
  });
  it("em dia, para marcar, sem nada", () => {
    assert.equal(summaryOf({}, H), "Falta a data de nascimento");
    assert.equal(summaryOf({ pet: true }, H), "1 para marcar");
    assert.equal(summaryOf({ pet: true, vac: { raiva: ["2026-01-10"] } }, H), "Em dia · Raiva em 10/01/2027");
    assert.equal(summaryOf({ pet: true, vac: { raiva: "nao" } }, H), "Em dia");
    assert.equal(summaryOf({ pet: true, perfil: "outro" }, H), "Nenhuma vacina");
  });
});

describe("services/vaccine-rules.js: marcar e guardar", () => {
  it("marca, troca o dia e desmarca, sem mexer no que veio", () => {
    const p = { vac: { "bcg:1": "sim", gripe: ["2025-04-01"] }, vacx: [{ id: "x1", nome: "V4", datas: ["2026-02-01"], para: "2027-02-01" }] };
    const was = JSON.stringify(p);
    assert.equal(brand(p, "bcg:1", "2026-01-02").vac["bcg:1"], "2026-01-02");
    assert.equal("bcg:1" in brand(p, "bcg:1", "").vac, false);
    assert.deepEqual(brand(p, "gripe", "2026-04-01").vac.gripe, ["2025-04-01", "2026-04-01"]);
    assert.equal("gripe" in brand(p, "gripe", "").vac, false, "desmarcar tira a última");
    assert.equal(brand(p, "gripe", "nao").vac.gripe, "nao");
    assert.deepEqual(brand({ vac: { gripe: "nao" } }, "gripe", "2026-04-01").vac.gripe, ["2026-04-01"]);
    assert.deepEqual(brand({ vac: { gripe: "nao" } }, "gripe", "").vac, {});
    assert.deepEqual(brand(p, "x1", "2026-12-20").vacx, [{ id: "x1", nome: "V4", datas: ["2026-02-01", "2026-12-20"] }], "tomou: o dia marcado sai");
    assert.deepEqual(brand(p, "x1", "nao").vacx[0].datas, ["2026-02-01"]);
    assert.deepEqual(brand(p, "x9", "2026-12-20").vacx, p.vacx);
    assert.equal(JSON.stringify(p), was);
  });
  it("só o que vale entra no arquivo", () => {
    assert.deepEqual(cleanVaccines(), {});
    assert.deepEqual(cleanVaccines({ nasc: "ontem", vac: "x", vacx: "y" }), {});
    assert.deepEqual(
      cleanVaccines({
        nasc: "2020-01-02",
        vac: { "bcg:1": "sim", "penta:1": "talvez", nada: "sim", gripe: ["2026-04-01", "sim", "x", "2025-04-01", "2026-04-01"], dt: [], raiva: "nao" },
        vacx: [{ id: "x1", nome: "  V4   da Mimi ", datas: ["2026-02-01"], cada: { n: 1, unit: "anos" }, para: "2027-02-01" }, { id: "x1", nome: "Repetida" }, { id: "y", nome: "Sem id" }, { id: "x2", nome: "" }, null, { id: "x3", nome: "Só o nome", cada: { n: 0, unit: "anos" }, para: "x" }],
      }),
      { nasc: "2020-01-02", vac: { "bcg:1": "sim", gripe: ["sim", "2025-04-01", "2026-04-01"], raiva: "nao" }, vacx: [{ id: "x1", nome: "V4 da Mimi", datas: ["2026-02-01"], para: "2027-02-01", cada: { n: 1, unit: "anos" } }, { id: "x3", nome: "Só o nome", datas: [] }] },
    );
  });
  it("acha a dose pelo id, pelo nome com a dose ou só pelo nome", () => {
    const l = dosesOf({ nasc: "2026-10-26" }, H).filter((d) => d.grupo !== "feitas");
    assert.equal(finds(l, "penta:2").id, "penta:2");
    assert.equal(finds(l, "PENTA, 2ª dose").id, "penta:2");
    assert.equal(finds(l, "penta").id, "penta:1", "sem a dose, a primeira que falta");
    assert.equal(finds(l, "inventada"), null);
    assert.equal(finds(l, ""), null);
  });
  it("as pendências: só de quem já começou a marcar, ou do bebê", () => {
    assert.equal(started({ nasc: "1986-02-10" }, H), false);
    assert.equal(started({ nasc: "2026-10-26" }, H), true);
    assert.equal(started({ vacx: [{ id: "x1" }] }, H), true);
    const l = pendingItems({ Ana: { nasc: "1986-02-10" }, Beto: { nasc: "1990-01-01", vac: { "hb:1": "2026-12-20" } }, Davi: { nasc: "2026-10-26", vac: { "bcg:1": "sim", "hbn:1": "sim" } }, Mimi: { pet: true, vac: { raiva: ["2025-12-30"] } }, Rex: { pet: true } }, H);
    assert.ok(!l.some((x) => ["Ana", "Rex"].includes(x.quem)));
    assert.deepEqual(l.find((x) => x.quem === "Mimi").doses.map((d) => d.quando), ["2026-12-30"]);
    assert.ok(l.find((x) => x.quem === "Davi").doses.every((d) => d.vez));
    assert.deepEqual(pendingItems(null, H), []);
  });
});

describe("a caderneta lida pela IA", () => {
  it("só as doses da lista, com uma data que já passou, sem repetir", () => {
    const item = cleanItem(JSON.stringify({ item: { doses: [{ id: "penta:1", data: "2020-03-01" }, { id: "penta:1", data: "2020-03-01" }, { id: "penta:9", data: "2020-03-01" }, { id: "bcg:1", data: "2999-01-01" }, { id: "gripe" }, null], outras: [{ nome: "Herpes-zóster", data: "2025-05-05" }, { nome: "", data: "2025-05-05" }, { nome: "Herpes-zóster", data: "2025-05-05" }] } }), "caderneta");
    assert.deepEqual(item, { doses: [{ id: "penta:1", data: "2020-03-01" }], outras: [{ nome: "Herpes-zóster", data: "2025-05-05" }] });
    assert.equal(cleanItem('{"doses": [], "outras": "x"}', "caderneta"), null);
  });
});

describe("o aviso no celular", () => {
  let dir;
  beforeEach(() => {
    mock.timers.enable({ apis: ["setTimeout", "setInterval", "Date"], now: at(2026, 12, 26, 11, 0).getTime() });
    dir = tmpDir("cronologia-vacinas-");
  });
  afterEach(() => {
    mock.timers.reset();
    fs.rmSync(dir, { recursive: true, force: true });
  });
  function home({ people = {}, opcoes: options = { on: true, avisar: true }, celulares: phones = ["ana"], cuida: takesCare } = {}) {
    const store = new Store(dir, makeLog());
    store.setApp({ vacinas: options, people, ...(takesCare ? { care: takesCare } : {}) });
    const sent = [];
    const ha = { ready: true, fora: false, send: async (msg) => (sent.push(msg), ha.fora && msg.domain === "notify" ? Promise.reject(new Error("sem rede")) : null), subscribe: () => ({ unsubscribe() {} }), on() {} };
    const home = new Home({ ha, store, log: makeLog(), rest: "http://ha/api", token: "", calState: () => new Map(), calReg: () => ({}), gerencia: { state: {} }, odisseia: { state: {} }, todos: { state: { lists: [] }, items: () => [] }, onChange() {} });
    for (const n of phones) home.persons.set(`person.${n}`, { id: `person.${n}`, name: n[0].toUpperCase() + n.slice(1), trackers: [`device_tracker.cel_${n}`] });
    home.targets = new Set(phones.map((n) => `mobile_app_cel_${n}`));
    home.rebuild();
    return { store, home, ha, em: (h) => (mock.timers.setTime(at(2026, 12, 26, h, 0).getTime()), home.vacinas.tick()), avisos: () => sent.filter((x) => x.domain === "notify").map((x) => [x.service, x.service_data.title, nbsp(x.service_data.message)]) };
  }
  const ANA = { nasc: "1986-02-10", vac: { dt: ["2017-01-02"] } };
  it("uma semana antes, uma vez, no celular da pessoa", async () => {
    const c = home({ people: { Ana: ANA } });
    await c.em(11);
    assert.deepEqual(c.avisos(), [["mobile_app_cel_ana", "CronologIA · 💉 Vacinas de Ana", "Difteria e tétano (dT): em 7 dias, 02/01."]]);
    await c.em(15);
    assert.equal(c.avisos().length, 1, "não repete");
    mock.timers.setTime(at(2026, 12, 30, 11, 0).getTime());
    c.store.prune();
    await c.home.vacinas.tick();
    assert.equal(c.avisos().length, 1, "nem quatro dias depois");
  });
  it("a que não chegou em nenhum celular sai de novo", async () => {
    const c = home({ people: { Ana: ANA } });
    c.ha.fora = true;
    await c.em(11);
    c.ha.fora = false;
    for (let i = 0; i < 2; i++) {
      mock.timers.tick(60000);
      await c.home.vacinas.tick();
    }
    assert.equal(c.avisos().length, 2, "a que falhou e a que chegou");
  });
  it("de madrugada não; desligado não; sem nada para tomar não", async () => {
    const c = home({ people: { Ana: ANA } });
    await c.em(8);
    await c.em(21);
    c.store.setApp({ vacinas: { on: true, avisar: false } });
    await c.em(11);
    c.store.setApp({ vacinas: { on: true, avisar: true }, people: { Ana: { nasc: "1986-02-10", vac: { dt: ["2020-01-02"] } } } });
    await c.em(11);
    c.store.setApp({ vacinas: null });
    await c.em(11);
    assert.deepEqual(c.avisos(), []);
  });
  it("a que já tinha passado há dias fica só no Agora; a de ontem ainda avisa, com o dia", async () => {
    const c = home({ people: { Ana: { nasc: "1986-02-10", vac: { dt: ["2016-12-25"] } }, Beto: { nasc: "1986-02-10", vac: { dt: ["2016-12-01"] } } }, celulares: ["ana", "beto"] });
    await c.em(11);
    assert.deepEqual(c.avisos().map((a) => a[2]), ["Difteria e tétano (dT): desde 25/12."]);
  });
  it("o pet, sem celular: o de Quem cuida; sem ninguém marcado, os de todos", async () => {
    const people = { Mimi: { pet: true, vac: { raiva: ["2025-12-27"] } } };
    const c = home({ people, celulares: ["ana", "beto"] });
    await c.em(11);
    assert.deepEqual(c.avisos().map((a) => [a[0], a[2]]), [["mobile_app_cel_ana", "Raiva: amanhã."], ["mobile_app_cel_beto", "Raiva: amanhã."]]);
    c.home.carePhones = () => ["mobile_app_cel_beto"];
    assert.deepEqual(c.home.vacinas.celulares("Mimi"), ["mobile_app_cel_beto"]);
  });
  it("na hora e com os dias que a casa escolheu, uma vez só até a dose", async () => {
    const c = home({ people: { Ana: ANA }, opcoes: { on: true, avisar: true, hora: "20:30", antes: [30] } });
    assert.deepEqual(c.store.data.app.vacinas, { on: true, avisar: true, hora: "20:30", antes: [30] });
    mock.timers.setTime(at(2026, 12, 5, 20, 0).getTime());
    await c.home.vacinas.tick();
    assert.equal(c.avisos().length, 0, "antes da hora");
    mock.timers.setTime(at(2026, 12, 5, 20, 40).getTime());
    await c.home.vacinas.tick();
    assert.equal(c.avisos()[0][2], "Difteria e tétano (dT): em 02/01/2027.");
    for (const d of [10, 22, 31]) {
      mock.timers.setTime(at(2026, 12, d, 20, 40).getTime());
      c.store.prune();
      await c.home.vacinas.tick();
    }
    assert.equal(c.avisos().length, 1, "a marca dura até a dose");
    c.store.setApp({ vacinas: { on: true, avisar: true, hora: "25:00", antes: [7] } });
    assert.deepEqual(c.store.data.app.vacinas, { on: true, avisar: true }, "o de início e o que não vale não ocupam lugar");
  });
  it("duas vezes ao mesmo tempo: um aviso só", async () => {
    const c = home({ people: { Ana: ANA } });
    await Promise.all([c.home.vacinas.tick(), c.home.vacinas.tick()]);
    assert.equal(c.avisos().length, 1);
  });
});
