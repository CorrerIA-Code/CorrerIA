// ResolvIA: no Selecionar (da lista e de Tarefas), o Apagar em vermelho ao lado do Mover e do Alterar; a pergunta antes, cada lista uma vez (o
// remove_item com as chaves), a repetição de cada item junto e o Desfazer que põe de volta. Listas e tarefas inventadas.
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";
import { describe, it } from "node:test";
import "./_lit.mjs";
import { F, has, plural, clip, parseDue, countOf } from "../frontend/src/helpers/util.js";
import { SaveMixin } from "../frontend/src/core/save.js"; // O apagar e o Desfazer moram aqui

const src = readFileSync(new URL("../frontend/src/core/resolvia-panel.js", import.meta.url), "utf8").replace(/\r\n/g, "\n");
readFileSync(new URL("../frontend/src/styles/styles.js", import.meta.url), "utf8").replace(/\r\n/g, "\n");
const keyOf = (item) => item.uid || item.summary;

/** Um método do painel, para rodar com um this de mentira (com o que ele usa de fora). */
function method(subscription) {
  const i = src.indexOf(`  ${subscription} {`);
  assert.ok(i > 0, subscription);
  const body = src.slice(src.indexOf("{", i) + 1, src.indexOf("\n  }\n", i));
  const args = subscription.slice(subscription.indexOf("(") + 1, subscription.lastIndexOf(")")).split(",").map((a) => a.trim()).filter(Boolean);
  const f = new Function("F", "has", "plural", "clip", "parseDue", "keyOf", "countOf", ...args, body);
  return function (...a) {
    return f.call(this, F, has, plural, clip, parseDue, keyOf, countOf, ...a);
  };
}

const DELETES = F.DELETE | F.CREATE;
const home = () => ({ id: "todo.casa", name: "Casa", features: DELETES, items: [{ uid: "a", summary: "Regar a horta", due: "2026-12-20" }, { uid: "b", summary: "Lavar o carro" }, { uid: "c", summary: "Varrer a garagem" }] });
const alexa = () => ({ id: "todo.alexa", name: "Alexa", features: F.CREATE, items: [{ uid: "x", summary: "Comprar pilhas" }] });

function fake(rows, { falha: failure = [] } = {}) {
  const t = Object.assign(new (SaveMixin(class {}))(), {
    feito: [],
    listas: {},
    toast: null,
    _bsel: null,
    _bulkRows: () => rows,
    _openSheet: (name, f) => t.feito.push(["sheet", name, f]),
    _closeSheet: () => t.feito.push("fecha"),
    _endBulk: () => t.feito.push("fimBusca"),
    _endSelect: () => t.feito.push("fimLista"),
    _haptic: () => {},
    _setItems: (id, items) => (t.listas[id] = items.map(keyOf)),
    _call: async (service, data, id) => (t.feito.push([service, data.item, id]), !failure.includes(id)),
    _ruleFor: (id, item) => (item.uid === "a" ? { uid: "a", match: "regar a horta" } : null),
    _ruleSpec: () => ({ days: 3 }),
    _setRule: async (id, r) => t.feito.push(["regra", id, r.uid || r.summary, r.days]),
    _list: (id) => null,
    _addFull: async (l, f) => t.feito.push(["volta", l.id, f.summary, f.date]),
    _showToast: (text, action) => (t.toast = { texto: text, acao: action }),
    // o que o app guarda pelo nome (tests/integration/two-phones.test.mjs, com o servidor de verdade)
    _rereadData: async () => {},
    _dataFor: () => ({ points: 5 }),
    _writesData: async (id, summary, g) => t.feito.push(["dados", id, summary, g.points]),
  });
  t._deletables = method("_deletables()").bind(t);
  return t;
}

describe("2.154.0: o Apagar do Selecionar", () => {
  it("só os itens de uma lista que apaga contam; a pergunta diz quantos e de onde", () => {
    const l = home(), a = alexa();
    const rows = [{ l, i: l.items[0] }, { l, i: l.items[1] }, { l: a, i: a.items[0] }];
    const t = fake(rows);
    assert.deepEqual(t._deletables().map((r) => r.i.uid), ["a", "b"], "a lista da Alexa não apaga: fica de fora");
    method("_confirmDeleteSel()").call(t);
    const [, name, f] = t.feito[0];
    assert.equal(name, "confirm");
    assert.equal(f.title, "Apagar 2 tarefas?");
    assert.equal(f.label, "Apagar");
    assert.equal(f.text, "Saem da lista, com a repetição. Depois, o Desfazer põe de volta.");
    // um só: o nome dele
    const one = fake([{ l, i: l.items[2] }]);
    method("_confirmDeleteSel()").call(one);
    assert.equal(one.feito[0][2].title, "Apagar “Varrer a garagem”?");
    assert.match(one.feito[0][2].text, /^Sai da lista/);
    // nada para apagar: nem a pergunta
    const nothingVal = fake([{ l: a, i: a.items[0] }]);
    method("_confirmDeleteSel()").call(nothingVal);
    assert.deepEqual(nothingVal.feito, []);
  });

  it("cada lista uma vez, a repetição junto, e o Desfazer põe de volta onde a lista aceita item novo", async () => {
    const l = home(), d = { id: "todo.depois", name: "Depois", features: F.DELETE, items: [{ uid: "d", summary: "Pintar o muro" }] };
    const t = fake([]);
    await t._deleteSel([{ l, i: l.items[0] }, { l, i: l.items[1] }, { l: d, i: d.items[0] }]);
    assert.deepEqual(t.feito.slice(0, 2), ["fecha", "fimLista"], "a pergunta fecha e a seleção da lista acaba");
    assert.deepEqual(t.feito.filter((x) => x[0] === "remove_item"), [["remove_item", ["a", "b"], "todo.casa"], ["remove_item", ["d"], "todo.depois"]]);
    assert.deepEqual(t.listas, { "todo.casa": ["c"], "todo.depois": [] }, "somem da tela já");
    assert.deepEqual(t.feito.filter((x) => x[0] === "regra"), [["regra", "todo.casa", "a", null]]);
    assert.equal(t.toast.texto, "3 tarefas apagadas");
    assert.equal(t.toast.acao.label, "Desfazer");
    await t.toast.acao.run();
    assert.deepEqual(t.feito.filter((x) => x[0] === "volta"), [["volta", "todo.casa", "Regar a horta", "2026-12-20"], ["volta", "todo.casa", "Lavar o carro", null]], "a lista Depois não aceita item novo");
    // A repetição e o que o app guarda também voltam
    assert.deepEqual(t.feito.filter((x) => x[0] === "regra").at(-1), ["regra", "todo.casa", "Regar a horta", 3]);
    assert.deepEqual(t.feito.filter((x) => x[0] === "dados"), [["dados", "todo.casa", "Regar a horta", 5], ["dados", "todo.casa", "Lavar o carro", 5]]);
  });

  it("em Tarefas, a seleção de lá acaba; a lista que falha volta como era e o aviso diz quantos", async () => {
    const l = home(), d = { id: "todo.depois", name: "Depois", features: F.DELETE, items: [{ uid: "d", summary: "Pintar o muro" }] };
    const t = fake([], { falha: ["todo.casa"] });
    t._bsel = { keys: new Set() };
    await t._deleteSel([{ l, i: l.items[1] }, { l: d, i: d.items[0] }]);
    assert.equal(t.feito[1], "fimBusca");
    assert.deepEqual(t.listas["todo.casa"], ["a", "b", "c"], "a que falhou volta");
    assert.equal(t.toast.texto, "Apagados 1 de 2");
    assert.equal(t.toast.acao, null, "nada que volte");
    const noneItem = fake([], { falha: ["todo.casa"] });
    await noneItem._deleteSel([{ l, i: l.items[0] }]);
    assert.equal(noneItem.toast, null, "nada apagado: nenhum aviso daqui (o erro é do _call)");
  });

  it("o botão: na lista que apaga, Apagar, Mover e Alterar lado a lado; em Tarefas, Apagar e Alterar", () => {
    // Os botões são os mesmos nas duas telas, cada um escrito uma vez só; a lista também tem o Mover
    assert.match(src, /_renderSelDelete\(\) \{\n\s*return html`<button class="btn outline danger sel-delete" \?disabled=\$\{!this\._deletables\(\)\.length\} @click=\$\{\(\) => this\._confirmDeleteSel\(\)\}>\$\{icon\("trash"\)\}Apagar<\/button>`/);
    assert.match(src, /<div class="sel-bar \$\{\["two-cols", "three-cols", "two-cols four-cols"\]\[Number\(canDelete\) \+ Number\(this\._splitOn\(\)\)\]\}">\n\s*\$\{canDelete \? this\._renderSelDelete\(\) : nothing\}\n\s*<button class="btn outline" [^\n]*Mover<\/button>\n\s*\$\{this\._renderSelSplit\(\)\}\n\s*\$\{this\._renderSelUpdate\(\)\}/);
    assert.match(src, /<div class="sel-bar \$\{this\._splitOn\(\) \? "three-cols" : "two-cols"\}">\$\{this\._renderSelDelete\(\)\}\$\{this\._renderSelSplit\(\)\}\$\{this\._renderSelUpdate\(\)\}<\/div>/);
    // A barra é a do search.js, igual nos três: com fundo, encostada na de baixo
  const search = readFileSync(new URL("../frontend/src/shared/search.js", import.meta.url), "utf8");
  assert.match(search, /\.sel-bar\.three-cols \{ grid-template-columns: repeat\(3, minmax\(0, 1fr\)\); \}/);
  });
});
