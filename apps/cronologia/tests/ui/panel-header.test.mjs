// O alto do painel na ordem título, relógio, Pedir algo, Conversar e Sair; as listas sem a barra de rolagem à vista; o relógio com o ícone e a
// temperatura do weather.* do Home Assistant. O Procurar logo depois do relógio, e os botões com o nome só acima de 1280 px.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "../_source.mjs";

const dashboard = readFileSync(new URL("../../frontend/src/screens/now/wall-panel.js", import.meta.url), "utf8");
const app = readFileSync(new URL("../../frontend/src/core/cronologia-app.js", import.meta.url), "utf8");
const order = (sel) => Number((dashboard.match(new RegExp(sel.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + " \\{\\s*order: (\\d+);")) || [])[1]);

describe("1.151.1: a linha do Depois não espreme o nome", () => {
  it("quem fez, os pontos e o botão descem para uma segunda linha, à direita, quando não cabem", () => {
    // sem isto, os botões de quem fez e dos pontos deixavam o nome com uma letra só («L», «E»)
    assert.match(dashboard, /<span class="wall-main"><button class="wall-tx"[^\n]*<span class="wall-act">\$\{who \? this\._pnWho\(who\) : nothing\}\$\{act\}<\/span>` : nothing\}(\$\{how\})?<\/span>/, "o nome e o que vem depois dele num bloco só");
    assert.match(dashboard, /\n  \.wall-main \{[^}]*flex-wrap: wrap;/, "o bloco quebra; o horário e o ícone ficam na primeira linha");
    assert.doesNotMatch(dashboard, /\n  \.wall-line \{[^}]*flex-wrap/, "a linha inteira não quebra");
    assert.match(dashboard, /\n  \.wall-tx \{\s*flex: 1 1 140px;/, "o nome com pelo menos 140 px");
    assert.match(dashboard, /\n  \.wall-act \{\s*flex: none;[^}]*margin-left: auto;[^}]*flex-wrap: wrap;/, "os botões à direita, também na segunda linha");
  });
});

describe("o alto do painel na Tela cheia", () => {
  it("a ordem: o relógio, o Procurar, o Pedir algo e os botões (Conversar, Sair)", () => {
    const clock = order(".wall-panel > .brand-head .full-clock");
    const search = order(".wall-panel > .brand-head .wall-search");
    const askFor = order(".wall-panel > .brand-head .wall-ask");
    const buttons = order(".wall-panel > .brand-head .full-btn");
    // O Procurar com a ordem do Pedir algo, antes dele no HTML
    assert.ok(clock < search && search === askFor && askFor < buttons, `${clock} < ${search} = ${askFor} < ${buttons}`);
    assert.doesNotMatch(dashboard, /\.wall-search\.before/, "sem o Pedir algo, o Procurar não vai mais para antes do relógio");
    // As Anotações do MemorIA entre o Pedir algo e o Conversar; O YouTube do CorrerIA entre as duas; A Visita antes do Conversar
    assert.match(app, /\$\{h1\}\$\{on \? this\._fullClock\(\) : nothing\}\$\{on \? this\._pnSearchField\(\) : nothing\}\$\{askFor\}\$\{memo\}\$\{yt\}\$\{spotify\}\$\{radio\}\$\{visit\}\$\{chat\}/, "no HTML também, depois do relógio");
    assert.match(app, /this\._fullClock\(\) : nothing\}\$\{on \? this\._pnSearchField\(\) : nothing\}\$\{on \? this\._renderMemoBtn\(\) : nothing\}<button class="full-btn"/, "fora do CorrerIA, o Procurar depois do relógio e as Anotações antes do Sair");
    assert.match(dashboard, /\.full-btn\.memo-btn \{\s*background: var\(--rv-accent-soft\);/, "com o fundo do Conversar");
  });
  it("1.149.0: os botões do alto com o nome só acima de 1280 px; com o Procurar e o Pedir algo, a partir de 1400 px", () => {
    const block = (q) => {
      const i = dashboard.indexOf(`@media ${q} {`);
      assert.ok(i >= 0, q);
      return dashboard.slice(i, dashboard.indexOf("\n  }\n", i));
    };
    const until1280 = block("(max-width: 1280px)");
    // o Conversar (.full-btn.conv, com o width: auto dele) também: antes, abaixo de 1100 px, ficava com 22 px
    assert.match(until1280, /\.wall-panel > \.brand-head \.full-btn,\s*\.wall-panel > \.brand-head \.full-btn\.conv \{\s*width: 44px;\s*padding: 0;/);
    assert.match(until1280, /\.wall-panel > \.brand-head \.full-btn \.top-lbl \{\s*display: none;/);
    assert.doesNotMatch(dashboard, /@media \(max-width: 1099px\) \{\s*\.wall-panel > \.brand-head \.full-btn \{/, "o limite de antes (1100 px) saiu");
    // com o Pedir algo, os dois campos com 240 px ou mais com o nome nos botões: medido na prévia, a partir de 1400 px
    const middle = block("(min-width: 1281px) and (max-width: 1399px)");
    assert.match(middle, /\.wall-panel > \.brand-head:has\(\.wall-ask\) \.full-btn \.top-lbl \{\s*display: none;/);
    assert.match(block("(min-width: 1400px)"), /\.wall-search,\s*\.wall-panel > \.brand-head \.wall-ask \{\s*min-width: 240px;/);
  });
  it("com mais botões (o YouTube, o Spotify, a Visita) ou a temperatura, os nomes só numa tela mais larga: o Adicionar não sai dela", async () => {
    (await import("../_dom.mjs")).installDom();
    const { panelWideStyles } = await import("../../frontend/src/styles/panel-wide.js");
    const css = String(panelWideStyles.cssText);
    for (const [until, n] of [[1539, 5], [1659, 6], [1779, 7]]) {
      const i = css.indexOf(`@media (max-width: ${until}px) {`);
      const who = (k) => `:has(${Array(k).fill(".full-btn").join(" ~ ")})`;
      assert.ok(i >= 0 && css.slice(i, i + 400).includes(`:is(${who(n)}, :has(.full-temp)${who(n - 1)}) .full-btn {`), `até ${until} px, com ${n} botões`);
    }
  });
  it("1.149.0: o Procurar saiu das Tarefas do dia", () => {
    const tasks = dashboard.slice(dashboard.indexOf("    _pnTasks(p, now) {"), dashboard.indexOf("    _pnSearchField() {"));
    assert.doesNotMatch(tasks, /_pnSearchField\(|_pnBuscaCorpo/);
    assert.doesNotMatch(dashboard, /_pnBuscaCorpo/);
  });
  it("as listas do painel rolam sem a barra à vista", () => {
    assert.match(dashboard, /\.wall-panel \*::-webkit-scrollbar \{\s*display: none;/);
    assert.match(dashboard, /\.wall-panel \* \{\s*scrollbar-width: none;/);
  });
  it("o relógio com o ícone e a temperatura do weather.* que responde", () => {
    assert.match(app, /_fullClock\(\) \{[\s\S]*?startsWith\("weather\."\)[\s\S]*?icon\("clock-3", "fc-ic"\)/);
  });
  it("1.142.1: fechado, o bloco de baixo fica só com o título (sem a altura da divisória, sem a divisória)", () => {
    assert.match(dashboard, /\.wall-panel \.wall-col > \.wall-split-h:has\(\+ \.panel\.folded\) \{\s*display: none;/);
    assert.match(dashboard, /\.wall-panel \.wall-col > \.wall-split-h \+ \.panel\.folded \{\s*margin-top: auto;/);
    assert.match(dashboard, /\.wall-panel \.wall-col\.upper > \.wall-split-h \+ \.panel\.folded \{\s*flex: none;\s*min-height: 0;/);
  });
  it("1.183.1: o placar depois da divisória segue as regras dela (colado embaixo da divisória, com a altura arrastada)", () => {
    // a regra do placar, com o id, passava por cima das da divisória (o margin-top: auto dividia o vão e o flex: none não deixava a altura mudar)
    assert.match(dashboard, /\.wall-panel \.wall-col\.wall-time > #placar-agora:not\(\.wall-split-h \+ \*\) \{\s*margin-top: auto;/);
    assert.doesNotMatch(dashboard, /\.wall-panel \.wall-col\.wall-time > #placar-agora \{/, "sem a regra que vale também depois da divisória");
    assert.match(dashboard, /\.wall-panel \.wall-col\.upper > \.wall-split-h \+ \.panel \{\s*flex: 0 0 var\(--wall-upper\);/);
  });
  it("1.183.1: a linha fina entre o nome do período (Manhã, Tarde, Noite) e o horário", () => {
    assert.match(dashboard, /\n  \.wall-grp::after \{\s*content: "";\s*flex: 1;\s*order: 1;\s*height: 1px;\s*background: var\(--rv-line\);/);
    assert.match(dashboard, /\n  \.wall-grp small \{\s*order: 2;/, "o horário depois da linha, na direita");
    assert.doesNotMatch(dashboard, /\n  \.wall-grp small \{[^}]*margin-left: auto/, "a linha ocupa o vão");
  });
  it("1.211.0: sem maiúsculas espaçadas: o O dia todo, o Amanhã cedo e os períodos como título de grupo; «seg» e o dia da semana em frase normal", () => {
    const ruleDef = (src, sel) => (src.match(new RegExp("\\n  " + sel.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + " \\{([^}]*)\\}")) || [])[1] || "";
    const summary = readFileSync(new URL("../../frontend/src/screens/now/now-summary.js", import.meta.url), "utf8");
    const cal = readFileSync(new URL("../../frontend/src/styles/cal-styles.js", import.meta.url), "utf8");
    for (const [src, sel] of [[dashboard, ".wall-sep"], [dashboard, ".wall-grp"], [dashboard, ".wall-grp small"], [summary, ".fl-none"], [cal, ".dh-cal small"]]) {
      const r = ruleDef(src, sel);
      assert.ok(r, sel);
      assert.doesNotMatch(r, /text-transform|letter-spacing/, `${sel}: sem maiúsculas nem letras espaçadas`);
    }
    for (const sel of [".wall-sep", ".wall-grp"]) assert.match(ruleDef(dashboard, sel), /color: var\(--rv-text-2\);\s*font-size: 14px;\s*font-weight: 500;\s*line-height: 1\.3;/, `${sel}: o título de grupo`);
    assert.match(ruleDef(summary, ".fl-none"), /font-size: 15px;\s*font-weight: 500;/);
    assert.match(summary, /<span class="fl-none">\$\{cap\(WEEKDAYS\[now\.getDay\(\)\]\)\}<\/span>/, "«Sexta»");
    assert.match(ruleDef(cal, ".dh-cal small"), /font-size: 12px;/);
  });
  it("a temperatura do tamanho da hora, os ícones também", () => {
    assert.match(dashboard, /\.full-clock > \.full-temp \{[^}]*font-size: inherit;/);
    const ic = (sel) => (dashboard.match(new RegExp(sel.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + " \\{\\s*width: ([\\d.]+em);")) || [])[1];
    assert.equal(ic(".full-clock > .full-temp .i"), ic(".full-clock > .fc-ic"));
  });
});

describe("1.152.1: o Procurar do alto não cresce", () => {
  it("escrevendo ou com algo escrito, o campo fica do mesmo tamanho", () => {
    assert.doesNotMatch(dashboard, /\.wall-search:focus-within,?[^{]*\{[^}]*flex/, "o foco não muda o flex");
    assert.doesNotMatch(dashboard, /\.wall-search\.has[^{]*\{[^}]*flex/, "algo escrito também não");
    assert.match(dashboard, /\.wall-panel > \.brand-head \.wall-search \{\s*order: 4;\s*flex: 0 1 320px;/, "o tamanho de sempre");
  });
});

describe("1.178.0: o Adicionar do CorrerIA em laranja", () => {
  it("o #c83c0a do Nova e do Adicionar, com o texto branco", () => {
    // (a 1.174.1 o pôs na cor do app)
    const add = (dashboard.match(/\.wall-panel > \.brand-head \.full-btn\.add \{([^}]*)\}/) || [])[1] || "";
    assert.match(add, /background: var\(--new, #c83c0a\);/);
    assert.match(add, /color: #fff;/);
    assert.doesNotMatch(add, /--rv-accent/);
  });
});
