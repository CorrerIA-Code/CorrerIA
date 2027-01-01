// ResolvIA: a mensagem comprida que a IA não leu até o fim. A revisão diz que faltou, e o Ler o resto junta o que vier, sem repetir. E as linhas da
// revisão, cada uma com o equipamento dela e, na comprida, com o resto nas observações. Tarefas inventadas.
import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { click, controls, text } from "./_lit.mjs";
import { dashboard } from "./_panel.mjs";
import { splitLong } from "../rootfs/app/helpers/long-name.js";
import { AddScreen } from "../frontend/src/screens/add.js";

class Panel extends AddScreen(dashboard().constructor) {}

function screen(answers) {
  const t = new Panel();
  t.asked = [];
  t._aiInfo = () => ({ ready: true, images: true });
  t.hass = {
    states: { "todo.casa": { state: "0", attributes: { friendly_name: "Casa", supported_features: 127 } } },
    entities: {},
    devices: {},
    resolvia: {
      extract: async (m) => {
        t.asked.push(m.text);
        t.photos = [...(t.photos || []), (m.images || []).length];
        const r = answers.shift();
        if (r instanceof Error) throw r;
        return { provider: "Claude", ...r };
      },
    },
    callWS: async () => ({ lists: {}, app: {} }),
  };
  t._items.set("todo.casa", []);
  t._openImport("todo.casa", "text");
  t._form.text = "leite\npão\ncafé";
  return t;
}
const waits = () => new Promise((r) => setTimeout(r, 5));
const names = (t) => t._form.items.map((i) => i.text);

describe("Ler o resto", () => {
  it("diz que faltou, lê o fim e junta sem repetir; sem mais nada, o botão sai", async () => {
    const t = screen([{ items: ["Leite"], resto: "pão\ncafé" }, { items: ["Leite", "Pão", "Café"] }]);
    t._readText();
    await waits();
    assert.deepEqual([t._form.step, names(t)], ["review", ["Leite"]]);
    assert.match(text(t._renderImportSheet()), /A IA parou no meio: falta ler o fim da mensagem\.\s*Ler o resto/);
    click(t._renderImportSheet(), "Ler o resto");
    assert.equal(t._form.step, "loading");
    await waits();
    assert.deepEqual([t.asked, names(t)], [["leite\npão\ncafé", "pão\ncafé"], ["Leite", "Pão", "Café"]]);
    assert.doesNotMatch(text(t._renderImportSheet()), /Ler o resto|parou no meio/);
  });

  it("o fim sem nada para adicionar, e a IA que não responde: separa por linhas, e nada se perde", async () => {
    const t = screen([{ items: ["Leite"], resto: "tchau" }, { items: [] }]);
    t._readText();
    await waits();
    await t._readRest();
    assert.deepEqual([names(t), t._form.rest, t._form.step], [["Leite"], null, "review"]);
    const o = screen([{ items: ["Leite"], resto: "pão\ncafé" }, new Error("x")]);
    o._readText();
    await waits();
    await o._readRest();
    assert.deepEqual([names(o), o._form.rest], [["Leite", "Pão", "Café"], null]);
    assert.match(o._form.note, /A IA não respondeu, então separei por linhas/);
  });

  it("o Cancelar no meio: a revisão ainda diz que falta o fim da mensagem, e o botão continua", async () => {
    let late;
    const t = screen([{ items: ["Leite"], resto: "pão\ncafé" }, new Promise((ok) => (late = ok)), { items: ["Pão"] }]);
    t._readText();
    await waits();
    click(t._renderImportSheet(), "Ler o resto");
    click(t._renderImportSheet(), "Cancelar");
    late({ items: ["Tarde"] });
    await waits();
    assert.deepEqual([t._form.step, names(t), t._form.rest.text], ["review", ["Leite"], "pão\ncafé"]);
    assert.match(text(t._renderImportSheet()), /A IA parou no meio: falta ler o fim da mensagem\.\s*Ler o resto/);
    await t._readRest();
    assert.deepEqual([names(t), t._form.rest], [["Leite", "Pão"], null]);
  });

  it("as fotos que faltaram vão de novo, só elas; e a leitura que falha não perde quais são", async () => {
    const t = screen([{ items: ["Leite"], fotos_resto: 7 }, new Error("x"), { items: ["Pão"] }]);
    t._form.text = "";
    t._runExtract({ images: Array.from({ length: 13 }, () => ({ data: "x", mime: "image/jpeg" })) });
    await waits();
    assert.match(text(t._renderImportSheet()), /A IA parou no meio: faltam ler 7 fotos\.\s*Ler o resto/);
    await t._readRest();
    assert.deepEqual([names(t), t._form.rest.images.length, t._form.step], [["Leite"], 7, "review"]);
    assert.match(text(t._renderImportSheet()), /Ler o resto/);
    await t._readRest();
    assert.deepEqual([names(t), t._form.rest, t.photos], [["Leite", "Pão"], null, [13, 7, 7]]);
  });
});

describe("Revisar a lista: o equipamento é da linha", () => {
  const review = async () => {
    const t = screen([{ items: ["Trocar o filtro", "Limpar a tela", "Varrer"] }]);
    t._rooms = { on: true, equips_on: true, comodos: [{ id: "sala", nome: "Sala" }], itens: [{ id: "e1", nome: "Ar", comodo: "sala" }, { id: "e2", nome: "TV", comodo: "sala" }], map: {}, emap: {} };
    t._readText();
    await waits();
    return t;
  };
  const presses = (t, name, k = 0) => controls(t._renderImportSheet()).filter((c) => c.aria === name)[k].on.click();
  const chosen = (t) => t._form.items.map((i) => [i.text, i.equip]);

  it("apagada a linha de cima com a escolha aberta, o equipamento vai para a mesma linha", async () => {
    const t = await review();
    presses(t, "Equipamento de Limpar a tela");
    presses(t, "Tirar tarefa", 0);
    t._setForm({ eqQ: "tv" }); // a busca escrita
    click(t._renderImportSheet(), /^TV/);
    assert.deepEqual(chosen(t), [["Limpar a tela", "e2"], ["Varrer", null]]);
    assert.equal(t._form.items.some((i) => i.choosing), false, "escolhido, a escolha fecha");
  });

  it("apagada a própria linha, a escolha fecha, e nenhuma outra fica com ela", async () => {
    const t = await review();
    presses(t, "Equipamento de Limpar a tela");
    presses(t, "Tirar tarefa", 1);
    assert.equal(controls(t._renderImportSheet()).some((c) => c.aria === "Procurar equipamento"), false);
    presses(t, "Equipamento de Varrer");
    presses(t, "Equipamento de Trocar o filtro");
    assert.deepEqual(t._form.items.map((i) => !!i.choosing), [true, false], "uma por vez");
  });
});

describe("Revisar a lista: a linha com mais de 255 letras", () => {
  const LONG = `Levar ${"palavra ".repeat(40)}fim`;
  const review = async (items, lists = {}) => {
    const t = screen([{ items }]);
    t.added = [];
    t.hass.callService = async (_, service, data) => t.added.push([service, data.item, data.description]);
    Object.assign(t.hass.states["todo.casa"].attributes, lists);
    t._readText();
    await waits();
    return t;
  };

  it("o nome para numa palavra, e o que sobra é o resto, inteiro", () => {
    const { name, rest } = splitLong(LONG);
    assert.ok(name.length <= 255 && name.length > 240 && name.endsWith("palavra"));
    assert.equal(`${name} ${rest}`, LONG);
    assert.deepEqual(splitLong(`  ${"x".repeat(255)} `), { name: "x".repeat(255), rest: "" });
    assert.deepEqual(splitLong(`${"x".repeat(255)} y`), { name: "x".repeat(255), rest: "y" });
    const noSpace = splitLong(`${"x".repeat(254)}\u{1F600}${"y".repeat(9)}`);
    assert.deepEqual([noSpace.name.length, noSpace.rest], [254, `\u{1F600}${"y".repeat(9)}`], "sem partir o emoji");
  });

  it("diz até onde vai o nome, e o resto entra nas observações", async () => {
    const t = await review([LONG, "Varrer"]);
    assert.match(text(t._renderImportSheet()), /O nome vai até “…[^”]*palavra”\. O resto fica nas Observações\./);
    await t._importAdd();
    const { name, rest } = splitLong(LONG);
    assert.deepEqual(t.added, [["add_item", name, rest], ["add_item", "Varrer", undefined]]);
  });

  it("o que não cabe ou ia se misturar com as observações de outra: a janela fica, e diz o que fazer", async () => {
    let t = await review(["palavra ".repeat(600)]);
    t._setForm({ items: [{ text: "palavra ".repeat(600), on: true }] });
    await t._importAdd();
    assert.deepEqual([t.added, t._form.step], [[], "review"]);
    assert.match(t.aviso, /é comprida demais\. Divida em duas linhas\./);
    t = await review([LONG], { resolvia_notas: true });
    t._items.set("todo.casa", [{ uid: "u1", summary: splitLong(LONG).name, status: "needs_action" }]);
    t._setForm({});
    await t._importAdd();
    assert.deepEqual(t.added, []);
    assert.match(t.aviso, /^Já há “Levar palavra.*” em Casa\. Mude o começo da linha/);
  });
});
