// O que cada pessoa não pode comer (services/allergies.js), o que o store guarda e o que vai no integracao.json para o EconomIA 1.163.0. Tudo
// inventado.
import { after, describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { ALLERGIES, IDS, allergensForScreen, checkAllergens, cleanAllergies, useAllergens, listNamesOf, otherOnes, homeAllergies } from "../rootfs/app/services/allergies.js";
import { Store } from "../rootfs/app/data/store.js";
import { ICONS } from "../frontend/src/helpers/icons.js";
import { tmpDir, makeLog } from "./helpers.mjs";

const dirs = [];
after(() => dirs.forEach((d) => fs.rmSync(d, { recursive: true, force: true })));

describe("os alimentos vêm da tabela", () => {
  const rows = JSON.parse(fs.readFileSync(new URL("../rootfs/app/tables/allergens.json", import.meta.url), "utf8")).data.alergias;
  after(() => useAllergens());
  it("um alimento novo entra sem versão nova", () => {
    checkAllergens({ alergias: rows });
    const ids = IDS;
    useAllergens([...rows, { id: "tremoco", nome: "Tremoço", icone: "bean" }]);
    assert.equal(ids.at(-1), "tremoco", "a mesma lista que a ferramenta da IA guarda");
    assert.deepEqual(cleanAllergies({ alergias: ["tremoco", "outro"] }), { alergias: ["tremoco"] });
    assert.deepEqual(allergensForScreen().at(-1), { id: "tremoco", nome: "Tremoço", icone: "bean" });
    useAllergens();
    assert.equal(ALLERGIES.length, rows.length);
  });
  it("a tabela que perdeu ou repetiu um alimento é recusada", () => {
    for (const wrong of [null, {}, { alergias: rows.slice(1) }, { alergias: [...rows, rows[0]] }, { alergias: [{ ...rows[0], nome: "" }, ...rows.slice(1)] }, { alergias: [{ ...rows[0], id: "Leite 1" }, ...rows] }]) assert.throws(() => checkAllergens(wrong), /alergias/);
  });
});

describe("1.247.0: as alergias da família", () => {
  it("só o que existe na lista, na ordem dela; o escrito em Outra, limpo", () => {
    assert.deepEqual(cleanAllergies({ alergias: ["gluten", "leite", "leite", "nada"], alergia_outra: " kiwi , corante   amarelo;kiwi, x " }), { alergias: ["leite", "gluten"], alergia_outra: "kiwi, corante amarelo" });
    for (const nothingVal of [null, {}, { alergias: "leite", alergia_outra: 0 }, { alergias: [] }]) assert.deepEqual(cleanAllergies(nothingVal), {});
    assert.deepEqual(otherOnes("kiwi, corante, mel, coco, milho, pimenta, corante amarelo tartrazina das balas"), ["kiwi", "corante", "mel", "coco", "milho", "pimenta", "corante amarelo tartrazina das balas"], "nenhuma some, nem a sexta, e nenhuma fica cortada");
    assert.deepEqual(listNamesOf({ alergias: ["ovo"], alergia_outra: "kiwi" }), ["Ovo", "kiwi"]);
    for (const [id, , ic] of ALLERGIES) assert.ok(ICONS[ic], `${id} com ícone`);
  });

  it("o store guarda; de um pet, não", () => {
    const dir = tmpDir("cronologia-alergias-");
    dirs.push(dir);
    const store = new Store(dir, makeLog());
    store.setApp({ people: { Davi: { alergias: ["leite", "x"], alergia_outra: "kiwi" }, Mimi: { pet: true, alergias: ["peixe"] }, Ana: { cor: "rosa" } } });
    assert.deepEqual(store.data.app.people, { Davi: { alergias: ["leite"], alergia_outra: "kiwi" }, Mimi: { pet: true }, Ana: { cor: "rosa" } });
    assert.deepEqual(homeAllergies(store.data.app.people), [{ nome: "Davi", evita: ["leite"], outras: ["kiwi"] }]);
    assert.deepEqual(homeAllergies(null), []);
  });
});
