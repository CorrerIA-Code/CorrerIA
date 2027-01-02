// Os cantos das vacinas: o calendário baixado que não serve (cada campo), a dose no dia do aniversário, o prazo apertado, a ordem da lista e o que se
// guarda. As idades e os prazos são os do Calendário Nacional de 2026, contados à mão. Pessoas inventadas.
import "./helpers.mjs";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import table from "../rootfs/app/tables/vaccines.json" with { type: "json" };
import { checkCalendar, cleanVaccines, dosesOf, started, whenText, listNamesOf, finds } from "../rootfs/app/services/vaccine-rules.js";

const TODAY = "2026-11-02";
const ids = (p, grupo, today = TODAY) => dosesOf(p, today).filter((d) => !grupo || d.grupo === grupo).map((d) => d.id);
const row = (p, id, grupo = "", today = TODAY) => dosesOf(p, today).find((d) => d.id === id && (!grupo || d.grupo === grupo));

describe("o calendário baixado", () => {
  const changed = (change) => {
    const data = structuredClone(table.data);
    change(data);
    return () => checkCalendar(data);
  };
  const series = (n) => changed((d) => {
    const extra = (i) => ({ nome: `Outra ${i}`, contra: "", doses: [{ id: `z${i}`, dose: "Única", de: 1, ate: 2 }] });
    while (d.series.length < n) d.series.push(extra(d.series.length));
    if (d.series.length > n) {
      // as doses de que as contas falam ficam, todas numa série só
      const doses = d.series.flatMap((s) => s.doses);
      d.series = [{ nome: "Todas", contra: "", doses }, ...Array.from({ length: n - 1 }, (_, i) => extra(i))];
    }
  });

  it("o que veio com o módulo serve, e de 12 a 60 séries também; fora disso, não", () => {
    assert.doesNotThrow(() => checkCalendar(table.data));
    for (const n of [12, 60]) assert.doesNotThrow(series(n), String(n));
    for (const n of [11, 61]) assert.throws(series(n), /as séries/, String(n));
    assert.throws(changed((d) => (d.series = { length: 20 })), /as séries/);
  });
  it("no limite de cada número ainda serve", () => {
    const first = (d) => d.series[0];
    assert.doesNotThrow(changed((d) => (first(d).nome = "N".repeat(80))));
    assert.doesNotThrow(changed((d) => Object.assign(first(d).doses[0], { int: 3700, min: 0 })));
    assert.doesNotThrow(changed((d) => (d.periodicas[0].cada = 240)));
    assert.doesNotThrow(changed((d) => (d.periodicas[0].cada = 1)));
  });
  it("cada campo errado é recusado", () => {
    const serie = (more) => (d) => Object.assign(d.series[0], more);
    const first = (more) => (d) => Object.assign(d.series[0].doses[0], more);
    const again = (more) => (d) => Object.assign(d.periodicas[0], more);
    const bad = {
      "o ano escrito": (d) => (d.ano = "2027"),
      "o ano que já passou": (d) => (d.ano = 2025),
      "a versão comprida": (d) => (d.versao = "v".repeat(81)),
      "o nome em número": serie({ nome: 5 }),
      "sem nome": serie({ nome: "" }),
      "o contra em número": serie({ contra: 5 }),
      "as doses que não são uma lista": serie({ doses: { length: 1 } }),
      "sem doses": serie({ doses: [] }),
      "a dose que começa e acaba na mesma idade": first({ de: 60, ate: 60 }),
      "o intervalo que não cabe": first({ int: 3701 }),
      "o intervalo negativo": first({ int: -1, min: -1 }),
      "o mínimo maior que o intervalo": first({ int: 30, min: 31 }),
      "a que se repete a cada 0 meses": again({ cada: 0 }),
      "a que se repete a cada 241 meses": again({ cada: 241 }),
      "a faixa que não anda": again({ faixas: [[168, 168]] }),
      "a faixa de idade quebrada": again({ faixas: [[1.5, 1800]] }),
      "a faixa sem o fim": again({ faixas: [[168]] }),
      "só uma das que se repetem": (d) => (d.periodicas = []),
    };
    for (const [what, change] of Object.entries(bad)) assert.throws(changed(change), /vacinas: /, what);
  });
});

describe("o que se guarda", () => {
  it("a data, o «sim» e o «nao» de cada dose ficam; o resto, não", () => {
    const vac = { "bcg:1": "2026-01-05", "hbn:1": "sim", "penta:1": "nao", "penta:2": "talvez", "penta:3": 20260105, gripe: ["2026-04-10", "sim", "2025-04-10"] };
    assert.deepEqual(cleanVaccines({ vac }).vac, { "bcg:1": "2026-01-05", "hbn:1": "sim", "penta:1": "nao", gripe: ["sim", "2025-04-10", "2026-04-10"] });
  });
  it("a cada 999, sim; a cada 1000, não", () => {
    const each = (n) => cleanVaccines({ vacx: [{ id: "x1", nome: "Alergia", datas: [], cada: { n, unit: "dias" } }] }).vacx[0].cada;
    assert.deepEqual([each(999), each(1000)], [{ n: 999, unit: "dias" }, undefined]);
  });
});

describe("a dose no dia do aniversário", () => {
  it("o reforço da febre amarela: no dia dos 5 anos, sem a 1ª, ele já não aparece; na véspera, sim", () => {
    assert.equal(row({ nasc: "2021-11-02" }, "fa:2"), undefined);
    assert.ok(row({ nasc: "2021-11-03" }, "fa:2"));
  });
  it("a hepatite B de quem não tomou a Penta começa no dia dos 7 anos", () => {
    assert.ok(row({ nasc: "2019-11-02" }, "hb:1"));
    assert.equal(row({ nasc: "2019-11-03" }, "hb:1"), undefined);
  });
  it("a tríplice viral é dose única a partir do dia dos 30 anos", () => {
    assert.deepEqual([row({ nasc: "1996-11-02" }, "scr:1").dose, row({ nasc: "1996-11-03" }, "scr:1").dose], ["Dose única", "1ª dose"]);
  });
  it("no dia dos 6 anos não há mais a 2ª dose da gripe; na véspera, há", () => {
    const vac = { gripe: ["2026-10-01"] };
    assert.notEqual(row({ nasc: "2020-11-02", vac }, "gripe", "proximas").dose, "2ª dose");
    const before = row({ nasc: "2020-11-03", vac }, "gripe", "conferir");
    assert.deepEqual([before.dose, before.quando], ["2ª dose", "2026-10-31"]);
  });
  it("o bebê entra nos avisos até a véspera dos 3 meses, mesmo sem nada marcado", () => {
    assert.deepEqual([started({ nasc: "2026-08-03" }, TODAY), started({ nasc: "2026-08-02" }, TODAY)], [true, false]);
  });
});

describe("o prazo que aperta", () => {
  // nasceu em 15/12/2025: a 2ª da Pneumocócica 10 vale até a véspera de 15/12/2026
  const baby = (pneumo) => ({ nasc: "2025-12-15", vac: { "pneumo:1": pneumo } });
  it("60 dias depois cai no dia em que a idade acaba: vale o mínimo de 30", () => {
    // 16/10 + 60 dias = 15/12; + 30 = 15/11
    assert.equal(row(baby("2026-10-16"), "pneumo:2").quando, "2026-11-15");
    assert.equal(row(baby("2026-10-15"), "pneumo:2").quando, "2026-12-14", "um dia antes, os 60 dias ainda cabem");
  });
  it("nem o mínimo cabe (cai no próprio dia): a dose não aparece mais", () => {
    assert.equal(row(baby("2026-11-15"), "pneumo:2", "", "2026-11-20"), undefined);
    assert.equal(row(baby("2026-11-14"), "pneumo:2", "", "2026-11-20").quando, "2026-12-14");
  });
  it("perdida a 1ª do rotavírus, a 2ª também não aparece; quem tomou a 1ª ainda tem a 2ª", () => {
    const nasc = "2025-06-02"; // 17 meses: a 1ª é até 12, e a 2ª, até 24
    assert.deepEqual(ids({ nasc }).filter((x) => x.startsWith("rota")), []);
    assert.ok(row({ nasc, vac: { "rota:1": "2025-08-10" } }, "rota:2"));
  });
});

describe("as que se repetem", () => {
  it("diz que falta o dia só quando falta mesmo", () => {
    const p = { nasc: "1990-01-01", vac: { dt: ["2020-05-01"], "dtp:1": "sim" }, vacx: [{ id: "x1", nome: "Alergia", datas: ["sim"] }, { id: "x2", nome: "Febre tifoide", datas: ["2025-05-01"], cada: { n: 3, unit: "anos" } }, { id: "x3", nome: "Raiva", datas: ["sim"], cada: { n: 1, unit: "anos" } }] };
    assert.deepEqual(["dt", "x1", "x2", "x3"].map((id) => row(p, id, "feitas").semData), [false, false, false, true]);
    assert.deepEqual([row(p, "dt", "feitas").feita, row({ nasc: "1990-01-01", vac: { dt: "nao" } }, "dt", "feitas").semData], ["2020-05-01", false]);
  });
  it("a gripe da criança para aos 6 anos: a do ano que vem, depois deles ou no dia, não é marcada", () => {
    const vac = { gripe: ["2025-06-10", "2026-06-10"] };
    const dates = (nasc) => dosesOf({ nasc, vac }, TODAY).filter((d) => d.id === "gripe" && d.quando).map((d) => d.quando);
    for (const nasc of ["2020-10-10", "2021-06-10"]) assert.ok(!dates(nasc).includes("2027-06-10"), nasc);
    assert.deepEqual(dates("2021-06-11"), ["2027-06-10"], "na véspera, sim");
  });
  it("a dT de um bebê, a mais de um ano, não aparece; a de quem fez o 2º reforço, sim", () => {
    assert.equal(row({ nasc: "2026-10-01" }, "dt"), undefined);
    assert.equal(row({ nasc: "2020-10-01", vac: { "dtp:2": "2025-01-10" } }, "dt").quando, "2035-01-10");
    assert.equal(row({ nasc: "2013-06-01" }, "dt").quando, "2027-06-01", "14 anos em menos de um ano");
  });
  it("a marcada para hoje é para conferir hoje", () => {
    const mine = (para) => dosesOf({ vacx: [{ id: "x1", nome: "Alergia", datas: [], para }] }, TODAY)[0].grupo;
    assert.deepEqual([mine(TODAY), mine("2026-11-03")], ["conferir", "proximas"]);
  });
});

describe("a lista e os textos", () => {
  const mine = (...l) => ({ vacx: l.map(([nome, more], i) => ({ id: `x${i + 1}`, nome, datas: [], ...more })) });
  const names = (p) => dosesOf(p, TODAY).map((d) => d.nome);
  it("as próximas pela data, e no mesmo dia pelo nome", () => {
    assert.deepEqual(names(mine(["Zoster", { para: "2026-12-01" }], ["Dengue", { para: "2027-01-10" }], ["Alergia", { para: "2027-01-10" }], ["Cólera", { para: "2026-12-20" }])), ["Zoster", "Cólera", "Alergia", "Dengue"]);
  });
  it("as feitas, a mais nova primeiro, e no mesmo dia pelo nome", () => {
    const on = (d) => ({ datas: [d] });
    assert.deepEqual(names(mine(["Alergia", on("2024-01-10")], ["Zoster", on("2026-01-10")], ["Dengue", on("2026-01-10")], ["Cólera", on("2025-01-10")])), ["Dengue", "Zoster", "Cólera", "Alergia"]);
  });
  it("até 14 dias, em dias; depois, a data. E três nomes cabem sem o «e mais»", () => {
    assert.deepEqual([whenText("2026-11-16", TODAY), whenText("2026-11-17", TODAY)], ["em 14\u00a0dias", "em 17/11/2026"]);
    const l = ["Penta", "VIP", "BCG", "Gripe"].map((nome) => ({ nome }));
    assert.deepEqual([listNamesOf(l.slice(0, 3)), listNamesOf(l)], ["Penta, VIP e BCG", "Penta, VIP e mais 2"]);
  });
  it("o nome dito inteiro ganha do que só contém as palavras", () => {
    const doses = [{ id: "a", nome: "Gripe aviária", contra: "", dose: "1ª dose" }, { id: "b", nome: "Gripe", contra: "", dose: "Todo ano" }];
    assert.deepEqual([finds(doses, "gripe").id, finds(doses, "gripe todo ano").id, finds(doses, "aviaria").id, finds(doses, "sarampo")], ["b", "b", "a", null]);
  });
});
