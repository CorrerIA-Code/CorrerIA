// MemorIA 1.72.0, os padrões da família e o Seu dia:
// - «Toda busca igual»: a «Buscar nos blocos» era branca.
// - «Campo obrigatório»: o nome de uma categoria.
// - O Tab não para no Abrir tudo e no Fechar tudo, no X da janela nem na lixeira de uma linha.
// - O título do Seu dia.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "./_source.mjs";
import { rejectedField } from "../frontend/src/shared/rejected-field.js";

const read = (p) => readFileSync(new URL(`../${p}`, import.meta.url), "utf8");
const SRC = readdirSync(new URL("../frontend/src/", import.meta.url)).filter((f) => f.endsWith(".js"));
const TAG = (start) => new RegExp(`${start}(?:=>|[^>])*>`, "g");
const app = read("frontend/src/core/memoria-app.js");
const css = read("frontend/src/styles/styles.js");
const ruleDef = (source, sel) => {
  const i = source.indexOf(`${sel} {`);
  assert.ok(i >= 0, `sem a regra ${sel}`);
  return source.slice(i, source.indexOf("}", i));
};

test("1.72.0: dentro de toda busca, só «Procurar»; o nome diz o quê", () => {
  const search = read("frontend/src/shared/search.js");
  assert.match(search, /type="search" autocomplete="off" enterkeyhint="search" placeholder="Procurar" aria-label=\$\{ph\}/, "a busca rápida (search.js)");
  let n = 0;
  for (const f of SRC) {
    const s = read(`frontend/src/${f}`);
    for (const m of s.matchAll(TAG('<input\\b(?=(?:=>|[^>])*type="search")'))) {
      n++;
      assert.match(m[0], /placeholder="Procurar"/, `${f}: ${m[0].slice(0, 140)}`);
      assert.match(m[0], /aria-label=("Procurar[^"]+"|"?\$\{)/, `${f}: o nome diz o quê`);
    }
    assert.doesNotMatch(s, /placeholder=[^\s>]*(Buscar|Filtrar)/, f);
  }
  assert.ok(n >= 3, `os campos de busca (${n})`);
  assert.match(read("frontend/src/screens/pages.js"), /placeholder="Procurar" \.value=\$\{this\._query\}(?:=>|[^>])*aria-label="Procurar nas folhas"/, "a de Folhas (1.98.0: o Buscar de antes)");
});

test("1.72.0: a busca do Buscar e a da barra lateral com o fundo cinza do Procurar das Configurações", () => {
  assert.match(ruleDef(read("frontend/src/shared/search.js"), ".search-quick input"), /background: var\(--rv-surface-2\)/);
  for (const sel of [".search-box", ".side-search"]) {
    const r = ruleDef(css, sel);
    assert.match(r, /background: var\(--rv-surface-2\)/, sel);
    assert.match(r, /border: 1px solid var\(--rv-field-line\)/, sel);
    assert.match(r, /border-radius: var\(--rv-r-ctl\)/, sel);
  }
  assert.match(ruleDef(css, ".search-box"), /min-height: 50px/);
});

test("1.72.0: o nome de uma categoria é obrigatório: a borda na cor do app; recusado, a vermelha, até escrever", () => {
  assert.match(app, /data-obrigatorio="name" aria-required="true" aria-invalid=\$\{this\._missing === "name" \? "true" : "false"\}/);
  assert.match(app, /if \(!name\) return this\._refuse\("name"\);/, "o Salvar recusa e mostra");
  assert.match(app, /<button class="btn primary" \?disabled=\$\{f\.busy\} @click=\$\{\(\) => this\._saveCategorySheet\(\)\}>/, "o Salvar não fica inativo: a recusa mostra o campo");
  assert.match(app, /if \(this\._missing && this\._missing in changes\) this\._missing = "";/, "escrever tira o vermelho");
  assert.match(app, /this\._form = form;\s+this\._missing = "";/, "uma janela nova começa sem o vermelho");
  assert.match(ruleDef(css, '.field input[aria-required="true"]'), /border-color: color-mix\(in srgb, var\(--rv-accent\) 55%, var\(--rv-field-line\)\)/);
  assert.match(css, /\.field input\[aria-invalid="true"\]:focus \{\s*border-color: var\(--rv-late\);/);
  // o vermelho vale também com o foco: a mesma força do [aria-required]:focus, e depois dele
  assert.ok(css.indexOf('.field textarea[aria-invalid="true"]:focus') > css.indexOf('.field input[aria-required="true"]:focus'));
});

test("1.72.0: campoRecusado: o foco só no computador; no celular, só a rolagem, e só fora da tela", () => {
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
  assert.deepEqual(cel.feito, []);
  const outside = field(-60, -10);
  assert.equal(rejectedField(outside, win(false)), "rolou");
  assert.deepEqual(outside.feito, [["rolou", { block: "center" }]]);
});

// O Abrir tudo e o Fechar tudo fora do Tab: no tests/fold-all.test.mjs (pelo import, que a cobertura conta).

test("1.72.0: o X da janela e a lixeira de uma linha ficam fora do Tab", () => {
  assert.match(app, /_sheetHead\(title, back, ic = ""\) \{[\s\S]{0,400}<button class="icon-btn" tabindex="-1" @click=\$\{\(\) => this\._sheetBack\(\)\} aria-label="Fechar">/);
  assert.match(read("frontend/src/shared/chat.js"), /class="icon-btn" tabindex="-1" aria-label="Fechar"/, "a Conversa");
  assert.match(read("frontend/src/shared/select-sheet.js"), /class="ss-x" tabindex="-1" aria-label="Fechar"/, "as caixas de seleção");
  assert.match(read("frontend/src/shared/ai-memory.js"), /<button class="mem-del" tabindex="-1" aria-label="Apagar"/, "uma frase da Memória da IA");
});

test("1.72.0: o título do Seu dia com a fonte e o tamanho dos grupos de Blocos (Manhã, Tarde, Noite)", () => {
  const group = ruleDef(css, ".shelf-grp > .grp-h b");
  assert.match(group, /font-family: var\(--rv-display\)/);
  assert.match(group, /font-size: 20px/);
  assert.match(group, /font-weight: 600/);
  // A regra .panel.your-day > .more-head h2 saiu: desde a 1.81.0 o Seu dia é um grupo e o título é o .grp-h b
  assert.doesNotMatch(css, /\.panel\.your-day/);
  // O Seu dia é um grupo como os de Blocos (o .grp-h com o ícone, o nome e quantos horários)
  assert.match(app, /<section class="shelf-grp your-day [\s\S]{0,60}data-grupo="seu-dia">\s*<button type="button" class="grp-h"[\s\S]{0,500}<span class="tile">\$\{icon\("calendar-clock"\)\}<\/span><span class="grp-t"><b>Seu dia<\/b>/);
});
