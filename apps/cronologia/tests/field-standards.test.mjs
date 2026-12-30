// CronologIA 1.146.0, três padrões da família:
// - «Toda busca igual»: dentro de todo campo de busca, só «Procurar»; o fundo
//   cinza, a borda e os cantos do Procurar das Configurações.
// - «Campo obrigatório»: o título de um evento, de um
//   cadastro e de uma tarefa, o valor de uma conta, o demérito e o que foi feito dos pontos extras.
// - O Tab não para no Abrir tudo e no Fechar tudo, no X da janela, na alça de arrastar nem na lixeira de uma linha.
import "./_lit.mjs";
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "./_source.mjs";
import { render } from "./_lit.mjs";
import { SearchMixin, searchStyles } from "../frontend/src/shared/search.js";
import { rejectedField } from "../frontend/src/shared/rejected-field.js";

const read = (p) => readFileSync(new URL(`../${p}`, import.meta.url), "utf8");
const SRC = readdirSync(new URL("../frontend/src/", import.meta.url)).filter((f) => f.endsWith(".js"));
const TAG = (start) => new RegExp(`${start}(?:=>|[^>])*>`, "g");
const ruleDef = (source, sel) => {
  const i = source.indexOf(`${sel} {`);
  assert.ok(i >= 0, `sem a regra ${sel}`);
  return source.slice(i, source.indexOf("}", i));
};

test("1.146.0: a busca rápida diz só «Procurar» dentro; o nome diz o quê", () => {
  const B = SearchMixin(class {});
  const b = new B();
  b._search = {};
  const { html } = render(b._searchField("mem", "Procurar na memória"));
  assert.match(html, /placeholder="Procurar"/);
  assert.match(html, /aria-label="Procurar na memória"/);
});

test("1.146.0: nenhum campo de busca com outro texto dentro, e cada um diz o quê", () => {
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
  assert.ok(n >= 6, `os campos de busca (${n})`);
});

test("1.146.0: toda busca com o fundo cinza, a borda fina e os cantos do Procurar das Configurações", () => {
  const ref = ruleDef(searchStyles, ".search-quick input");
  for (const [source, sel] of [[read("frontend/src/styles/styles.js"), ".search-box"], [read("frontend/src/screens/now/wall-panel.js"), ".wall-search"]]) {
    const r = ruleDef(source, sel);
    assert.match(r, /background: var\(--rv-surface-2\)/, sel);
    assert.match(r, /border: 1px solid var\(--rv-field-line\)/, sel);
    assert.match(r, /border-radius: 12px/, sel);
    assert.match(ref, /background: var\(--rv-surface-2\)/);
  }
  assert.match(ruleDef(read("frontend/src/styles/styles.js"), ".search-box"), /min-height: 50px/);
});

test("1.146.0: os campos obrigatórios: a borda na cor do app; recusado, a vermelha, até escrever", () => {
  const required = (file, field) => {
    const s = read(`frontend/src/${file}`);
    const r = new RegExp(`data-obrigatorio="${field}" aria-required="true" aria-invalid=\\$\\{this\\._missing === "${field}" \\? "true" : "false"\\}`, "g");
    return (s.match(r) || []).length;
  };
  // O nome do evento, da tarefa e dos cadastros (remédio, rotina, conta, manutenção) é um campo só
  assert.equal(required("title-date.js", "title"), 1, "o campo do nome");
  for (const file of ["cronologia-app.js", "models.js", "tasks.js"]) assert.match(read(`frontend/src/${file}`), /\$\{this\._titleField\(/, file);
  assert.equal(required("models.js", "value"), 1, "o valor de uma conta");
  assert.equal((read("frontend/src/screens/score/rewards.js").match(/aria-required="true"/g) || []).length, 2, "o demérito e o que foi feito");
  const app = read("frontend/src/core/cronologia-app.js");
  assert.match(app, /if \(this\._missing && this\._missing in changes\) this\._missing = "";/, "escrever tira o vermelho");
  assert.match(app, /this\._missing = "";\s+this\._storeOpened\(\);/, "uma janela nova começa sem o vermelho");
  assert.match(app, /this\._showToast\(err\.message\);\s+this\._refuse\(err\.campo\);/);
  assert.match(app, /throw Object\.assign\(new Error\("Dê um nome ao compromisso"\), \{ campo: "title" \}\)/);
  const css = read("frontend/src/styles/styles.js");
  assert.match(css, /\.money:has\(> input\[aria-required="true"\]\) \{\s*border-color: color-mix\(in srgb, var\(--rv-accent\) 55%, var\(--rv-field-line\)\);/);
  assert.match(css, /\.money:has\(> input\[aria-invalid="true"\]:focus\) \{\s*border-color: var\(--rv-late\);/);
  assert.ok(css.indexOf('.field input[aria-invalid="true"]:focus') > css.indexOf('.field input[aria-required="true"]:focus'), "o vermelho vale também com o foco");
});

test("1.146.0: campoRecusado: o foco só no computador; no celular, só a rolagem, e só fora da tela", () => {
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
  const outside = field(900, 950);
  assert.equal(rejectedField(outside, win(false)), "rolou");
  assert.deepEqual(outside.feito, [["rolou", { block: "center" }]]);
});

// O Abrir tudo e o Fechar tudo fora do Tab: no tests/fold-all.test.mjs (pelo import, que a cobertura conta).

test("1.146.0: o X da janela, a alça de arrastar e a lixeira de uma linha ficam fora do Tab", () => {
  const app = read("frontend/src/core/cronologia-app.js");
  let x = 0;
  for (const f of SRC) {
    const s = read(`frontend/src/${f}`);
    // o X de toda janela (o Esc fecha): o _sheetHead, o _profileHead (o evento, a conta e a tarefa), os horários e as datas
    for (const m of s.matchAll(TAG('<button(?=(?:=>|[^>])*aria-label="Fechar")(?=(?:=>|[^>])*(?:_requestClose|_closeSheet|close\\(null\\)|onClose))'))) {
      x++;
      assert.match(m[0], /tabindex="-1"/, `${f}: ${m[0]}`);
    }
    for (const g of s.matchAll(TAG('<button class="(?:icon-btn )?grip"'))) assert.match(g[0], /tabindex="-1"/, `${f}: ${g[0]}`);
  }
  assert.ok(x >= 4, `os X das janelas (${x})`);
  assert.match(app, /_sheetHead\(title, back, ic = ""\) \{[\s\S]{0,600}<button class="icon-btn" tabindex="-1" @click=\$\{\(\) => this\._sheetBack\(\)\} aria-label="Fechar">/);
  assert.match(app, /_sheetBack\(\) \{\s*this\._requestClose\(\);/, "com mudança, a pergunta");
  // A janela da Ordem dos cartões (a da Agora e a dos Gráficos) foi para o card-order-window.js
  assert.match(read("frontend/src/components/card-order-window.js"), /<button class="icon-btn grip" tabindex="-1"/, "a Ordem dos cartões");
  assert.match(read("frontend/src/shared/ai-memory.js"), /<button class="mem-del" tabindex="-1" aria-label="Apagar"/);
  assert.match(read("frontend/src/shared/select-sheet.js"), /class="ss-x" tabindex="-1" aria-label="Fechar"/);
  assert.match(read("frontend/src/components/when-picker.js"), /class="ss-x" tabindex="-1" aria-label="Fechar"/);
});

// A caixa de seleção (o select-sheet.js, igual em todos) com 8 opções ou mais tem o Procurar no alto, como toda busca: «Procurar» dentro, o que
// procura no nome, a lupa e o X; sem acento nem maiúscula.
test("1.172.0: o Procurar nas caixas de seleção longas", () => {
  const s = read("frontend/src/shared/select-sheet.js");
  assert.match(s, /const BUSCA_MIN = 8;/);
  assert.match(s, /<input type="search" placeholder="Procurar" aria-label="\$\{name\}"/);
  assert.match(s, /const name = \(title \? `Procurar em \$\{title\}` : "Procurar"\)/);
  assert.match(s, /class="ss-clear" tabindex="-1" aria-label="Limpar a busca" hidden/);
  assert.match(s, /"Nada com esse nome\. Tente outra palavra\."/);
  assert.match(s, /normalize\("NFD"\)\.replace\(\/\[\\u0300-\\u036f\]\/g, ""\)\.toLowerCase\(\)/);
});
