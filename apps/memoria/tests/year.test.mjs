// O ano da casa: as folhas de um ano (services/year.js) e a ferramenta indicadores com o ano. Blocos e folhas inventados.
import { test } from "node:test";
import assert from "node:assert/strict";
import { homeYear } from "../rootfs/app/services/year.js";
import { itemKey } from "../rootfs/app/services/chart-data.js";

const NOW = new Date(2026, 11, 26, 20, 0).getTime();
const at = (year, month, day) => new Date(year, month - 1, day, 10).getTime();
const sheet = (id, block, year, month, day) => ({ id, block, title: "Segredo", text: "Segredo", created: at(year, month, day), updated: NOW });
const data = {
  blocks: [{ id: "b1", name: "Receitas" }, { id: "b2", name: "Diário" }],
  pages: [sheet("p1", "b1", 2026, 3, 5), sheet("p2", "b1", 2026, 7, 1), sheet("p3", "b2", 2026, 7, 2), sheet("p4", "b2", 2025, 12, 31), { id: "p5", block: "sumiu", updated: at(2026, 7, 9) }],
};

test("1.134.0: o ano da casa: as folhas novas por mês, o bloco que mais cresceu e os itens marcados, sem o texto", () => {
  const with_ = { ...data, pages: [{ ...data.pages[0], text: "☑ Segredo um\n☑ Segredo dois\n☐ Segredo três" }, ...data.pages.slice(1)] };
  const checks = { [itemKey("p1", "Segredo um")]: ["2026-11-01", "2026-12-20"], [itemKey("p1", "Segredo dois")]: ["2025-11-01", "2025-12-20"], [itemKey("escondida", "x")]: ["2026-11-01", "2026-12-20"] };
  const r = homeYear(with_, { desde: "2026-12-10", checks }, { ano: 2026, now: NOW });
  assert.deepEqual(r, {
    app: "memoria",
    ano: 2026,
    desde: "2026-01-01",
    ate: "2026-12-26",
    feito: { n: 4, um: "folha nova", muitos: "folhas novas" },
    pessoas: {},
    meses: { "2026-03": 1, "2026-07": 3 },
    mais: ["O bloco que mais cresceu foi Receitas, com 2 folhas.", "1 item marcado nas listas."],
  });
  assert.ok(!JSON.stringify(r).includes("Segredo"));
});

test("1.134.0: o ano que passou vai até o fim dele; um bloco só, ou nada, sem frase", () => {
  const r = homeYear(data, null, { ano: 2025, now: NOW });
  assert.deepEqual([r.feito.n, r.desde, r.ate, r.mais], [1, "2025-12-31", "2025-12-31", []]);
  const empty = homeYear({}, null, { ano: 2026, now: NOW });
  assert.deepEqual([empty.feito.n, empty.desde, empty.meses, empty.mais], [0, "2026-12-26", {}, []]);
});
