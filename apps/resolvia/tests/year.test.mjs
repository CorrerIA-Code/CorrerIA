// O ano da casa: o que as listas fizeram num ano (services/year.js) e a ferramenta indicadores com o ano. Nomes inventados.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { homeYear } from "../rootfs/app/services/year.js";

const NOW = new Date(2026, 11, 26, 20, 0).getTime();
const at = (month, day, year = 2026) => new Date(year, month - 1, day, 10).getTime();
const done = (month, day, l, more = {}) => ({ em: at(month, day, more.ano), l, u: `u${month}-${day}`, ...more });
const NAMES = { "todo.casa": "Casa", "todo.jardim": "Jardim", "todo.oculta": "Oculta" };
const account = (doneList, more = {}) => homeYear({ hist: { inicio: "2026-03-10", feitas: doneList }, ids: ["todo.casa", "todo.jardim"], nomes: NAMES, ano: 2026, now: NOW, ...more });

describe("2.190.0: o ano da casa", () => {
  it("as feitas do ano, por mês e por pessoa, só das listas que aparecem", () => {
    const r = account([
      done(3, 12, "todo.casa", { q: "Ana" }),
      done(7, 1, "todo.casa", { q: "Ana", r: "r1", n: "Regar as plantas" }),
      done(7, 8, "todo.casa", { q: "Beto", r: "r1", n: "Regar as plantas" }),
      done(7, 9, "todo.jardim"),
      done(7, 9, "todo.oculta", { q: "Beto" }),
      done(12, 30, "todo.casa", { ano: 2025, q: "Ana" }),
    ]);
    assert.deepEqual(r, {
      app: "resolvia",
      ano: 2026,
      desde: "2026-03-10",
      ate: "2026-12-26",
      feito: { n: 4, um: "tarefa feita", muitos: "tarefas feitas" },
      pessoas: { Ana: 2, Beto: 1 },
      meses: { "2026-03": 1, "2026-07": 3 },
      mais: ["A lista que mais andou foi Casa, com 3 tarefas.", "A que mais voltou foi Regar as plantas: 2 vezes."],
    });
  });
  it("uma lista só e nada que volta: sem frase; o ano que passou vai até o fim dele", () => {
    const r = account([done(5, 2, "todo.casa", { ano: 2025 })], { ano: 2025, hist: { inicio: "2025-01-01", feitas: [done(5, 2, "todo.casa", { ano: 2025 })] } });
    assert.deepEqual([r.feito.n, r.desde, r.ate, r.mais, r.pessoas], [1, "2025-01-01", "2025-12-31", [], {}]);
    const empty = account([], { hist: null });
    assert.deepEqual([empty.feito.n, empty.desde, empty.meses], [0, "2026-12-26", {}]);
  });
});
