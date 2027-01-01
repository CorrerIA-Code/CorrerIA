// O Nascimento na janela da pessoa e do pet (Mais › Família, screens/family/people.js): é ali, e só ali, que ele se preenche, com as vacinas ligadas ou
// não. O gravado é o mesmo people[nome].nasc de quando ele ficava na janela das Vacinas.
import { controls, text, click } from "../_lit.mjs";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { App, ANA, DAVI, REX } from "./_h_models.mjs";
import { ymd } from "../../frontend/src/helpers/util.js";

const TIO = { name: "Tio", person: null, pet: false, phone: false };
const KEPT = {
  Rex: { pet: true, perfil: "cachorro", care: "Ana" },
  Tio: { perfil: "homem", nasc: "1954-03-07", vac: { gripe: ["2026-04-10"] }, docs: [{ id: "d1" }] },
};
const house = (app = {}) => new App({ home: { people: [ANA, DAVI, REX, TIO] }, app: { people: structuredClone(KEPT), ...app } });
const view = (a) => a._renderPersonSheet();
const field = (a) => controls(view(a)).find((c) => c.tag === "date-pick");
const picks = (a, value) => field(a).on.pick({ detail: { value } });
const edits = (a, name) => a._openPersonEdit(a._home.people.find((p) => p.name === name));
const HINT = { ai: "A IA explica os remédios pela idade.", vaccines: "As vacinas do SUS aparecem pela data." };

describe("o Nascimento no cadastro", () => {
  it("quem já tinha preenchido nas Vacinas vê a data; trocar e limpar gravam só ela", async () => {
    const a = house();
    edits(a, "Tio");
    assert.equal(a._form.nasc, "1954-03-07");
    await click(view(a), "Salvar");
    assert.deepEqual(a.prefs, [], "só abrir não grava nada");
    edits(a, "Tio");
    picks(a, "1955-04-08");
    await click(view(a), "Salvar");
    assert.deepEqual(a.prefs[0].people, { ...KEPT, Tio: { ...KEPT.Tio, nasc: "1955-04-08" } });
    edits(a, "Tio");
    picks(a, "");
    await click(view(a), "Salvar");
    const { nasc, ...rest } = KEPT.Tio;
    assert.deepEqual([a.prefs[1].people.Tio, !!nasc], [rest, true], "limpa: o resto fica");
  });

  it("de quem é do Home Assistant, sem registro aqui; num pet, com as vacinas desligadas", async () => {
    const a = house();
    edits(a, "Ana");
    picks(a, "1986-02-10");
    await click(view(a), "Salvar");
    edits(a, "Rex");
    picks(a, "2026-08-18");
    await click(view(a), "Salvar");
    assert.deepEqual([a.prefs[1].people.Ana, a.prefs[1].people.Rex], [{ nasc: "1986-02-10" }, { ...KEPT.Rex, nasc: "2026-08-18" }]);
  });

  it("trocar outra coisa da pessoa, ou o nome com outro acento no Home Assistant, não perde a data", async () => {
    const a = house({ people: { "Tío": KEPT.Tio } });
    edits(a, "Tio");
    assert.equal(a._form.nasc, "1954-03-07");
    click(view(a), "Pet");
    click(view(a), "Rosa");
    await click(view(a), "Salvar");
    assert.deepEqual([Object.keys(a.prefs[0].people), a.prefs[0].people["Tío"].nasc], [["Tío"], "1954-03-07"]);
  });

  it("numa pessoa nova: o nome e o tipo trocados depois não tiram a data; o outro começa sem ela; sem preencher, não vai", async () => {
    const a = house();
    a._openPerson();
    picks(a, "2018-12-19");
    a._setForm({ name: "Li" });
    click(view(a), "Pet");
    controls(view(a)).find((c) => c.tag === "textarea").on.input({ target: { value: "Lia" } });
    click(view(a), "Pessoa");
    a._openOther = (opens) => opens();
    await a._savePerson(true);
    assert.deepEqual([a.prefs[0].people.Lia.nasc, a._form.name, a._form.nasc], ["2018-12-19", "", ""]);
    a._setForm({ name: "Caio" });
    await a._savePerson();
    assert.ok(!("nasc" in a.prefs[1].people.Caio));
  });

  it("vai até hoje e dá para ficar sem", () => {
    const a = house();
    const tags = [];
    a._openPerson();
    // as propriedades do campo, que o texto da tela não mostra
    const walks = (t) => t && t.strings ? (t.strings.forEach((s, i) => /\.(max|none|bid)=$/.test(s) && tags.push([s.match(/\.(\w+)=$/)[1], t.values[i]])), t.values.forEach(walks)) : Array.isArray(t) && t.forEach(walks);
    walks(view(a));
    assert.deepEqual(Object.fromEntries(tags), { max: ymd(new Date(a._now)), none: "Sem data", bid: "person-nasc" });
  });

  it("a frase diz só o que está ligado", () => {
    const says = (app, name) => {
      const a = house(app);
      edits(a, name);
      const t = text(view(a));
      assert.match(t, /Nascimento/, "o campo aparece sempre");
      return Object.keys(HINT).filter((k) => t.includes(HINT[k])).join();
    };
    assert.deepEqual([says({}, "Tio"), says({ vacinas: { on: true } }, "Tio"), says({ vacinas: { on: true } }, "Rex")], ["ai", "ai,vaccines", "ai"]);
    assert.deepEqual([says({ ai_off: true }, "Tio"), says({ ai_off: true, vacinas: { on: true } }, "Tio")], ["", "vaccines"]);
  });
});
