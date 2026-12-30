// ResolvIA: a tarefa abre pelo teclado. Antes, o Tab e as setas só chegavam ao círculo de resolver, e o nome, que abre a tarefa com o toque, ficava
// fora do teclado e do leitor de tela. No Selecionar, a linha inteira é a marca. E o Filtros fechado diz também de quem são as tarefas.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";
import { render, controls } from "./_lit.mjs";

const { html, nothing } = await import("../frontend/vendor/lit-all.min.js");
const { F, has, dueInfo, colorVars, splitLinks, fold } = await import("../frontend/src/helpers/util.js");
const { stripMark } = await import("../frontend/src/screens/points.js");

const read = (f) => readFileSync(new URL(`../frontend/src/${f}`, import.meta.url), "utf8").replace(/\r\n/g, "\n");
const src = read("resolvia-panel.js");
const css = read("styles.js");
/** Um método da classe do app, para rodar com um this de mentira. */
const method = (name, uses = {}) => {
  const i = src.indexOf(`\n  ${name}(`);
  assert.ok(i > 0, name);
  return new Function(...Object.keys(uses), `return function ${src.slice(i + 3, src.indexOf("\n  }\n", i) + 4)}`)(...Object.values(uses));
};
const uses = {
  html, nothing, F, has, dueInfo, colorVars, splitLinks, stripMark,
  icon: () => "",
  label: () => "",
  isDone: (i) => i.status === "completed",
  keyOf: (i) => i.uid || i.summary,
};
const HOME = { id: "todo.casa", name: "Casa", features: F.UPDATE };

/** A tela com uma tarefa, guardando o que cada gesto fez. */
function screen() {
  const nothingVal = () => "";
  return {
    feito: [],
    _dueOn: () => true,
    _ruleFor: () => null,
    _roomIdOf: nothingVal, _equipIdOf: nothingVal, _externalOf: nothingVal, _photosOf: () => [], _stepsOf: () => [], _arriveOf: () => [],
    _splitOn: () => false, _sheetsOn: () => false, _stored: () => null, _renderHow: nothingVal, _renderOwnerTag: nothingVal, _renderExternalTag: nothingVal, _renderRoomTag: nothingVal, _renderEquipTag: nothingVal, _renderPhotoTag: nothingVal, _renderStepsTag: nothingVal, _renderArriveTag: nothingVal, _renderPointsTag: nothingVal,
    _renderText: (s) => s,
    _openTask(l, i) { this.feito.push(`abre ${i.summary}`); },
    _toggle(l, i) { this.feito.push(`resolve ${i.summary}`); },
    _toggleSel(i) { this.feito.push(`marca ${i.summary}`); },
    _showToast(t) { this.feito.push(t); },
    _key: method("_key"),
    _renderItem: method("_renderItem", uses),
  };
}
/** Uma tecla no próprio elemento (ou num filho dele, com o alvo dado). */
function keyName(c, key, target) {
  const ev = { key, parou: 0, preventDefault() { ev.parou++; }, stopPropagation() {} };
  ev.currentTarget = ev.target = {};
  if (target) ev.target = target;
  c.on.keydown(ev);
  return ev.parou > 0;
}
const ofName = (view) => controls(view).find((c) => /class="it-text"/.test(c.attrs));

describe("a tarefa abre pelo teclado", () => {
  it("o nome é um botão: o Enter e o Espaço abrem; as outras teclas, não; o toque na linha abre uma vez só", () => {
    const t = screen();
    const view = t._renderItem(HOME, { summary: "Trocar o filtro" });
    const name = ofName(view);
    assert.match(name.attrs, /data-abre/);
    assert.match(name.attrs, /role="button"/);
    assert.match(name.attrs, /tabindex="0"/);
    assert.match(name.attrs, /aria-label=""/, "o nome do botão é o texto dele");
    assert.equal(keyName(name, "Enter"), true);
    assert.equal(keyName(name, " "), true);
    assert.equal(keyName(name, "a"), false);
    assert.deepEqual(t.feito, ["abre Trocar o filtro", "abre Trocar o filtro"]);
    assert.equal(name.on.click, undefined, "o clique no nome sobe para a linha");
    controls(view).find((c) => /class="it-body"/.test(c.attrs)).on.click();
    assert.equal(t.feito.length, 3);
    assert.match(render(view).html, /class="item "[^>]*data-resultado/, "uma linha da lista, para as setas");
  });

  it("com um link no nome, um grupo que diz «Abrir…»; o Enter em cima do link é do link", () => {
    const t = screen();
    const name = ofName(t._renderItem(HOME, { summary: "Ver https://exemplo.com/filtro" }));
    assert.match(name.attrs, /role="group"/);
    assert.match(name.attrs, /aria-label="Abrir Ver https:\/\/exemplo\.com\/filtro"/);
    assert.equal(keyName(name, "Enter", { localName: "a" }), false);
    assert.deepEqual(t.feito, []);
    keyName(name, "Enter");
    assert.equal(t.feito.length, 1);
  });

  it("numa lista que não deixa mudar, o nome é só o nome", () => {
    const t = screen();
    const view = t._renderItem({ ...HOME, features: 0 }, { summary: "Só para ver" });
    const name = ofName(view);
    assert.doesNotMatch(name.attrs, /data-abre|role="button"|tabindex="0"/);
    assert.equal(keyName(name, "Enter"), false);
    controls(view).find((c) => /class="it-body"/.test(c.attrs)).on.click();
    assert.deepEqual(t.feito, []);
  });

  it("no Selecionar, a linha inteira é a marca: o toque, o Enter e o Espaço; a presa diz o porquê", () => {
    const t = screen();
    const row = (opts) => controls(t._renderItem(HOME, { summary: "Pão" }, { selecting: true, ...opts })).find((c) => /class="item selecting/.test(c.attrs));
    const release = row({ selected: false });
    assert.match(release.attrs, /role="checkbox" tabindex="0" aria-checked="false" aria-disabled="false" aria-label="Selecionar Pão"/);
    release.on.click();
    assert.equal(keyName(release, " "), true);
    assert.match(row({ selected: true }).attrs, /aria-checked="true"/);
    const stuck = row({ locked: "Esta lista não deixa mudar." });
    assert.match(stuck.attrs, /aria-disabled="true"/);
    keyName(stuck, "Enter");
    assert.deepEqual(t.feito, ["marca Pão", "marca Pão", "Esta lista não deixa mudar."]);
    let another = 0;
    row({ onToggle: () => another++ }).on.click();
    assert.equal(another, 1);
  });

  it("o contorno do foco: por dentro na linha do Selecionar, solto em volta do nome", () => {
    assert.match(css, /\.item\.selecting:focus-visible,\n\s*\.grp-h:focus-visible \{\n\s*outline-offset: -2px;/);
    assert.match(css, /\.it-text:focus-visible \{\n\s*outline-offset: 4px;/);
  });
});

describe("as listas que as setas percorrem a partir da busca (data-resultados)", () => {
  it("Tarefas, Catálogo, uma lista e os resolvidos dela, Mais › Listas e Repetição", () => {
    for (const s of ['class="side-lists" data-resultados', '<div class="grp-cols" data-resultados>', 'class="panel items" data-resultados', 'class="panel items search-list list-grp" data-resultados', 'id="listas-ativas" data-resultados', 'id="listas-inativas" data-inicio-fechado data-resultados', "html`<div data-resultados>${this._rules.map("])
      assert.ok(src.includes(s), s);
    assert.equal(src.split('data-abre style="text-align:left"').length - 1, 2, "em Listas e na Repetição, a linha abre pelo nome, não pelo botão do fim");
  });
});

describe("o Filtros fechado", () => {
  const with_ = (extra = {}) => ({
    hass: { user: { name: "Beto Souza" } },
    _searchPeople: () => ["Ana", "Beto"],
    _searchWhoNow: method("_searchWhoNow", { fold }),
    _filtersVal: method("_filtersVal"),
    _extOn: () => true, _roomsOn: () => true, _equipsOn: () => true,
    ...extra,
  });
  it("diz de quem são as tarefas, antes do resto; com Todos, só o resto", () => {
    assert.equal(with_()._filtersVal(false), "Beto", "sem escolher, quem usa o app");
    assert.equal(with_({ _searchDone: true, _searchExt: true })._filtersVal(false), "Beto, Concluídos, Serviços externos");
    assert.equal(with_({ _searchWho: "Ana", _searchDone: true })._filtersVal(true), "Ana", "no Selecionar, os concluídos não entram");
    assert.equal(with_({ _searchWho: "" })._filtersVal(false), "");
    assert.equal(with_({ _searchWho: "", _rooms: { encontrado: true }, _searchRooms: true, _searchEquips: true })._filtersVal(false), "Cômodos, Equipamentos");
  });

  it("o cartão tem o respiro dos outros (o do .panel), sem um só dele", () => {
    for (const [, ruleDef] of css.matchAll(/\.panel\.alto-lista \{([^}]*)\}/g)) assert.doesNotMatch(ruleDef, /padding|margin-top|margin:/);
    assert.match(css, /\.panel\.alto-lista > \.incluir > :last-child \{[^}]*margin-bottom: 0;/);
  });
});