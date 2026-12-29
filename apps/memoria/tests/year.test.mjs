// O ano da casa: as folhas de um ano (services/year.js) e a ferramenta indicadores com o ano. Blocos e folhas inventados.
import { test } from "node:test";
import assert from "node:assert/strict";
import { anoDaCasa } from "../rootfs/app/services/year.js";
import { chaveItem } from "../rootfs/app/services/chart-data.js";

const NOW = new Date(2026, 11, 26, 20, 0).getTime();
const em = (ano, mes, dia) => new Date(ano, mes - 1, dia, 10).getTime();
const folha = (id, block, ano, mes, dia) => ({ id, block, title: "Segredo", text: "Segredo", created: em(ano, mes, dia), updated: NOW });
const data = {
  blocks: [{ id: "b1", name: "Receitas" }, { id: "b2", name: "Diário" }],
  pages: [folha("p1", "b1", 2026, 3, 5), folha("p2", "b1", 2026, 7, 1), folha("p3", "b2", 2026, 7, 2), folha("p4", "b2", 2025, 12, 31), { id: "p5", block: "sumiu", updated: em(2026, 7, 9) }],
};

test("1.134.0: o ano da casa: as folhas novas por mês, o bloco que mais cresceu e os itens marcados, sem o texto", () => {
  const com = { ...data, pages: [{ ...data.pages[0], text: "☑ Segredo um\n☑ Segredo dois\n☐ Segredo três" }, ...data.pages.slice(1)] };
  const checks = { [chaveItem("p1", "Segredo um")]: ["2026-11-01", "2026-12-20"], [chaveItem("p1", "Segredo dois")]: ["2025-11-01", "2025-12-20"], [chaveItem("escondida", "x")]: ["2026-11-01", "2026-12-20"] };
  const r = anoDaCasa(com, { desde: "2026-12-10", checks }, { ano: 2026, now: NOW });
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
  const r = anoDaCasa(data, null, { ano: 2025, now: NOW });
  assert.deepEqual([r.feito.n, r.desde, r.ate, r.mais], [1, "2025-12-31", "2025-12-31", []]);
  const vazio = anoDaCasa({}, null, { ano: 2026, now: NOW });
  assert.deepEqual([vazio.feito.n, vazio.desde, vazio.meses, vazio.mais], [0, "2026-12-26", {}, []]);
});
