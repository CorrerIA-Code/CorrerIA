// ResolvIA 2.123.0, três padrões da família:
// - «Toda busca igual»: dentro de todo campo de busca, só «Procurar»; o fundo
//   cinza, a borda e os cantos do Procurar das Configurações.
// - «Campo obrigatório»: o Item.
// - O Tab não para no Abrir tudo e no Fechar tudo, no X da janela, na alça de arrastar nem na lixeira de uma linha.
import "./_lit.mjs";
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "./_source.mjs";
import { render } from "./_lit.mjs";
import { SearchMixin, searchStyles } from "../frontend/src/shared/search.js";
import { rejectedField } from "../frontend/src/shared/rejected-field.js";
import { equipPickerStyles } from "../frontend/src/shared/equip-picker.js";

const read = (p) => readFileSync(new URL(`../${p}`, import.meta.url), "utf8");
const SRC = readdirSync(new URL("../frontend/src/", import.meta.url)).filter((f) => f.endsWith(".js"));
const css = read("frontend/src/styles/styles.js");
const ruleDef = (source, sel) => {
  // a regra que começa a linha com o seletor (não «.page .search-line > .search-box {», que só termina com ele)
  const esc = sel.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const m = new RegExp(`(^|\\n)[ \\t]*${esc} \\{`).exec(source);
  const i = m ? m.index + m[0].length - sel.length - 2 : -1;
  assert.ok(i >= 0, `sem a regra ${sel}`);
  return source.slice(i, source.indexOf("}", i));
};

test("2.123.0: a busca rápida diz só «Procurar» dentro; o nome diz o quê", () => {
  const B = SearchMixin(class {});
  const b = new B();
  b._search = {};
  const { html } = render(b._searchField("mem", "Procurar na memória"));
  assert.match(html, /placeholder="Procurar"/);
  assert.match(html, /aria-label="Procurar na memória"/);
});

test("2.123.0: nenhum campo de busca com outro texto dentro", () => {
  for (const f of SRC) {
    const s = read(`frontend/src/${f}`);
    for (const m of s.matchAll(/<input\b(?:=>|[^>])*?type="search"(?:=>|[^>])*>/g)) assert.match(m[0], /placeholder="Procurar"/, `${f}: ${m[0].slice(0, 140)}`);
    assert.doesNotMatch(s, /placeholder=[^\s>]*(Buscar|Filtrar)/, f);
  }
});

test("2.123.0: toda busca com o fundo cinza, a borda fina e os cantos do Procurar das Configurações", () => {
  const ref = ruleDef(searchStyles, ".search-quick input");
  assert.match(ref, /border: 1px solid var\(--rv-field-line\)/);
  assert.match(ref, /background: var\(--rv-surface-2\)/);
  assert.match(ref, /border-radius: 12px/);
  for (const sel of [".search-box", ".side-search"]) {
    const r = ruleDef(css, sel);
    assert.match(r, /background: var\(--rv-surface-2\)/, sel);
    assert.match(r, /border: 1px solid var\(--rv-field-line\)/, sel);
    assert.match(r, /border-radius: 12px/, sel);
  }
  assert.match(ruleDef(css, ".search-box"), /min-height: 50px/);
  const eq = ruleDef(equipPickerStyles, ".eq-search");
  assert.match(eq, /background: var\(--rv-surface-2/);
  assert.match(eq, /border: 1px solid var\(--rv-line-strong/);
  assert.match(eq, /border-radius: 12px/);
  assert.match(eq, /min-height: 50px/);
});

test("2.123.0: o Item é obrigatório: a borda na cor do app; recusado, a vermelha, até escrever", () => {
  const p = read("frontend/src/core/resolvia-panel.js");
  assert.match(p, /<textarea rows="2" data-obrigatorio="summary" aria-required="true" aria-invalid=\$\{this\._missing === "summary" \? "true" : "false"\}/);
  assert.match(read("frontend/src/core/save.js"), /if \(!summary\) return this\._refuse\("summary"\);/); // O salvar num arquivo só dele
  assert.match(p, /@input=\$\{\(e\) => \(\(this\._missing = ""\), this\._setForm\(this\._dateFromName\(e\.target\.value\)\)\)\}/, "escrever tira o vermelho");
  assert.match(p, /this\._form = form;\s+this\._missing = "";/, "uma janela nova começa sem o vermelho");
  assert.match(ruleDef(css, '.field input[aria-required="true"]'), /border-color: color-mix\(in srgb, var\(--rv-accent\) 55%, var\(--rv-field-line\)\)/);
  assert.match(css, /\.field input\[aria-invalid="true"\]:focus \{\s*border-color: var\(--rv-late\);/);
  // o vermelho vale também com o foco: a mesma força do [aria-required]:focus, e depois dele
  assert.ok(css.indexOf('.field textarea[aria-invalid="true"]:focus') > css.indexOf('.field input[aria-required="true"]:focus'));
  assert.doesNotMatch(ruleDef(css, '.field input[aria-required="true"]'), /border-width|border:/, "a mesma espessura");
});

test("2.123.0: campoRecusado: o foco só no computador; no celular, só a rolagem, e só fora da tela", () => {
  const field = (top, bottom) => {
    const done = [];
    return { feito: done, focus: (o) => done.push(["foco", o]), scrollIntoView: (o) => done.push(["rolou", o]), getBoundingClientRect: () => ({ top, bottom }) };
  };
  const win = (thin) => ({ innerHeight: 800, matchMedia: (q) => ({ matches: q === "(hover: hover) and (pointer: fine)" && thin }) });
  const pc = field(100, 150);
  assert.equal(rejectedField(pc, win(true)), "foco");
  assert.deepEqual(pc.feito, [["foco", { preventScroll: true }], ["rolou", { block: "center" }]]);
  const cel = field(100, 150);
  assert.equal(rejectedField(cel, win(false)), "");
  assert.deepEqual(cel.feito, [], "à vista no celular: nada, nem o foco");
  for (const [t, b] of [[900, 950], [-80, -30]]) {
    const outside = field(t, b);
    assert.equal(rejectedField(outside, win(false)), "rolou");
    assert.deepEqual(outside.feito, [["rolou", { block: "center" }]], "fora da tela: rola, sem o foco");
  }
  assert.equal(rejectedField(null, win(true)), "");
});

// O Abrir tudo e o Fechar tudo fora do Tab: no tests/fold-all.test.mjs (pelo import, que a cobertura conta).

test("2.123.0: o X da janela, a alça de arrastar e a lixeira de uma linha ficam fora do Tab", () => {
  let x = 0;
  for (const f of SRC) {
    const s = read(`frontend/src/${f}`);
    // o X de toda janela (o .sheet-head; o Esc fecha)
    for (const m of s.matchAll(/<div class="sheet-head">([\s\S]*?)<\/div>/g))
      for (const bt of m[1].matchAll(/<button\b(?:=>|[^>])*?aria-label="Fechar"/g)) {
        x++;
        assert.match(bt[0], /tabindex="-1"/, `${f}: ${bt[0]}`);
      }
    for (const g of s.matchAll(/<button class="grip"(?:=>|[^>])*>/g)) assert.match(g[0], /tabindex="-1"/, `${f}: ${g[0]}`);
  }
  assert.ok(x >= 9, `os X das janelas (${x})`);
  assert.match(read("frontend/src/shared/chat.js"), /class="icon-btn" tabindex="-1" aria-label="Fechar"/, "a Conversa");
  assert.match(read("frontend/src/shared/ai-memory.js"), /<button class="mem-del" tabindex="-1" aria-label="Apagar"/, "a lixeira de uma frase da Memória da IA");
  assert.match(read("frontend/src/shared/select-sheet.js"), /class="ss-x" tabindex="-1" aria-label="Fechar"/, "as caixas de seleção");
  assert.match(read("frontend/src/screens/suggest.js"), /<button class="grip" tabindex="-1"/, "a Ordem dos cartões");
  assert.match(read("frontend/src/core/resolvia-panel.js"), /<button class="grip" tabindex="-1"/, "os itens de uma lista");
});
