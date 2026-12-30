// As linhas da família na ferramenta agora: as vacinas atrasadas e os documentos vencidos, só com a chave ligada e só para quem pede. Pessoas inventadas.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { NOW_TOOL, lateFamilyRows } from "../rootfs/app/ai/now-tool.js";
import { itemList } from "../rootfs/app/ai/definitions.js";
import { CARD_IC } from "../frontend/src/screens/now/panel-cards.js";

const TODAY = "2027-01-08";
const people = {
  Ana: { docs: [{ id: "dana1", t: "passaporte", vence: "2027-01-05" }, { id: "dana2", t: "habilitacao", vence: "2027-01-20" }, { id: "dana3", t: "identidade", vence: "" }] },
  Beto: { vacx: [{ id: "x1", nome: "Vacina Lua", datas: ["2025-12-01"], cada: { n: 12, unit: "meses" } }, { id: "x2", nome: "Vacina Sol", datas: ["2026-12-20"], cada: { n: 12, unit: "meses" } }] },
  Rex: { pet: true, perfil: "outro", vacx: [{ id: "x1", nome: "Raiva", datas: ["2025-06-01"], cada: { n: 12, unit: "meses" } }], docs: [{ id: "drex1", t: "seguro", nome: "Seguro do Rex", vence: "2027-01-08" }] },
};
const both = { vacinas: { on: true }, documentos: { on: true }, people };

describe("a família no agora", () => {
  it("só o que atrasou ou venceu, com o nome e de quem é", () => {
    assert.deepEqual(lateFamilyRows(both, TODAY), [
      { texto: "Raiva", detalhe: "vacina atrasada · Rex", tom: "atrasado", tipo: "vacina" },
      { texto: "Vacina Lua", detalhe: "vacina atrasada · Beto", tom: "atrasado", tipo: "vacina" },
      { texto: "Passaporte", detalhe: "venceu em 05/01/2027 · Ana", tom: "atrasado", tipo: "documento" },
    ]);
    const two = { ...both, people: { Beto: { vacx: people.Beto.vacx.map((x) => ({ ...x, datas: ["2025-01-01"] })) } } };
    assert.deepEqual(lateFamilyRows(two, TODAY).map((l) => [l.texto, l.detalhe]), [["Vacina Lua e Vacina Sol", "vacinas atrasadas · Beto"]]);
  });
  it("com a chave desligada, nada", () => {
    const kinds = (app) => [...new Set(lateFamilyRows(app, TODAY).map((l) => l.tipo))];
    assert.deepEqual(kinds({ ...both, vacinas: { on: false } }), ["documento"]);
    assert.deepEqual(kinds({ ...both, documentos: null }), ["vacina"]);
    assert.deepEqual([kinds({ people }), lateFamilyRows(undefined, TODAY)], [[], []]);
  });
  it("na Tela cheia, cada um volta pelo CorrerIA com o ícone dele", () => {
    assert.deepEqual(lateFamilyRows(both, TODAY).map((l) => CARD_IC[l.tipo]), ["syringe", "syringe", "id-card"]);
  });
  it("o campo só existe com uma das duas ligada: sem ele, o CorrerIA não pede", () => {
    const field = (on) => Object.keys(itemList(on).find((t) => t.nome === "agora").entrada.properties);
    assert.deepEqual([field({ familia: true }), field({ familia: false })], [["familia"], []]);
    assert.equal(NOW_TOOL.grava, false);
  });
});
