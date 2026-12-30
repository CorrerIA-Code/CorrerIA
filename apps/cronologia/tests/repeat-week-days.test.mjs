// Na tela, os dias da semana do Repetir ocupam a largura toda.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";
import "./_lit.mjs";
const { SpeakBase } = await import("../frontend/src/shared/speak.js");

const read = (f) => readFileSync(new URL(`../frontend/src/${f}`, import.meta.url), "utf8").replace(/\s+/g, " ");

describe("1.180.0: a tela", () => {
  it("os 7 dias do Repetir na largura do campo, do mesmo tamanho, com 50 px", () => {
    const c = read("cal-styles.js");
    assert.match(c, /\.wdp-row \{ display: grid; grid-template-columns: repeat\(7, minmax\(0, 1fr\)\); gap: 6px; margin-top: 10px; \}/);
    assert.match(c, /\.wdp \{ width: 100%; min-width: 0; height: 50px; border-radius: 12px;/);
    assert.doesNotMatch(c, /\.wdp \{ width: 40px/, "o círculo de 40 px saiu");
  });
  it("Pontuação no computador: as linhas em duas colunas, com a linha fina em pé no meio", () => {
    const c = read("cal-styles.js");
    const block = c.slice(c.indexOf("@media (min-width: 1000px) { .panel.demerits-set, .panel.worth-points {"));
    assert.match(block, /@media \(min-width: 1000px\) \{ \.panel\.demerits-set, \.panel\.worth-points \{ display: grid; grid-template-columns: repeat\(2, minmax\(0, 1fr\)\); align-content: start; \}/);
    assert.match(block, /\.panel\.demerits-set > :not\(\.dm-edit\), \.panel\.worth-points > :not\(\.vp-row\) \{ grid-column: 1 \/ -1; \}/, "o título na largura toda");
    assert.match(block, /\.dm-edit:nth-child\(odd of \.dm-edit\), \.panel\.worth-points > \.vp-row:nth-child\(odd of \.vp-row\) \{ box-shadow: inset -1px 0 0 var\(--rv-line\); \}/, "a linha no da esquerda");
    assert.match(block, /:nth-child\(1 of \.vp-row\):nth-last-child\(1 of \.vp-row\) \{ box-shadow: none; \}/, "um sozinho na lista, sem a linha");
  });
  it("Pessoas e pets no computador: as pessoas em duas colunas, o aviso e o botão na largura toda", () => {
    const c = read("cal-styles.js");
    const block = c.slice(c.indexOf("#pessoas > .people-field {"));
    assert.match(block, /#pessoas > \.people-field \{ display: grid; grid-template-columns: repeat\(2, minmax\(0, 1fr\)\); column-gap: 0;/);
    assert.match(block, /#pessoas > \.people-field > :not\(\.person-row\) \{ grid-column: 1 \/ -1; \}/);
    assert.match(block, /\.person-row:nth-child\(odd of \.person-row\) \{ padding-right: 14px; box-shadow: inset -1px 0 0 var\(--rv-line\); \}/);
    assert.ok(c.lastIndexOf("@media (min-width: 1000px)", c.indexOf("#pessoas > .people-field {")) > c.lastIndexOf("}", c.indexOf("@media (min-width: 1000px)", c.indexOf("@media (min-width: 1000px) { .panel.demerits-set, .panel.worth-points {")) - 1), "dentro do computador");
  });
  it("Mais › Rotinas: o lápis ao lado da linha, a linha fina na .cat-linha", () => {
    const c = read("cal-styles.js");
    assert.match(c, /\.cat-line \{ display: flex; align-items: center; gap: 6px; border-top: 1px solid var\(--rv-line\); \}/);
    assert.match(c, /\.cat-line > \.cat-row \{ flex: 1; min-width: 0; border-top: 0; \}/);
    assert.match(c, /\.cat-sec \.chores-head \+ \.cat-line, \.panel > \.cat-line:first-child \{ border-top: 0; \}/);
    assert.match(read("models.js"), /const pencil = !sel && c\.uid && this\._canEdit\(c\.cal\)/);
  });
  it("a conta do GerencIA: o Pagar hoje e o Pagar amanhã, o marcado cheio na cor do app", () => {
    assert.match(read("cal-styles.js"), /\.pay-when\.on \{ background: var\(--rv-accent\); border-color: var\(--rv-accent\); color: var\(--rv-on-accent\); \}/);
  });
  it("a Tela cheia na largura toda do monitor", () => {
    assert.match(read("wall-panel.js"), /:host\(\[full\]\) \.page\.wall-panel \{ max-width: none; padding-top: 12px; \}/);
    assert.match(read("styles.js"), /:host\(\[full\]\) \.page \{ max-width: none; \}/);
    assert.doesNotMatch(read("wall-panel.js"), /max-width: 1880px/);
  });
  // à vista também numa tela de 800 px de altura
  it("Tela cheia: o placar completo (1.183.3, com o duelo) embaixo do Depois, que cede o lugar com o Acontecendo agora", () => {
    assert.match(read("cronologia-app.js"), /const scoreboard = this\._renderScoreboardNow\(\);/);
    assert.match(read("wall-panel.js"), /if \(q\.placar\) return this\._renderScoreboardNow\(this\._pnNav\(k, q\), !!q\.compacto\);/, "o do CorrerIA continua o compacto");
    const p = read("wall-panel.js");
    assert.match(p, /\.wall-panel \.wall-col > \.panel\.wall-board, \.wall-panel \.wall-col\.wall-time > #placar-agora:not\(\.wall-split-h \+ \*\) \{ margin-top: auto; flex: none;/, 'o placar embaixo (1.183.1: só sem a divisória antes)');
    // Quem cede é medido, em linhas inteiras (tests/ui/time-column.test.mjs), e o placar fica à vista
    assert.match(p, /\.wall-panel \.wall-col\[data-measure\] > \.wall-now, [^{}]*\.wall-panel \.wall-col\[data-measure\] > \.panel\.wall-later \{ flex: none; min-height: 0; max-height: var\(--wall-max, none\); overflow: hidden; \}/);
  });
  // e o anel em todo cartão «X de Y»
  it("o Resumo dos Gráficos e do Relatório: o ícone em cada cartão e o anel nos que contam", async () => {
    const { render } = await import("./_lit.mjs");
    const { kpiTile } = await import("../frontend/src/screens/reports/charts.js");
    const ic = (n) => `[${n}]`;
    const with_ = render(kpiTile(ic, "pill", "80%", "Remédios", ["4 de 5 tomados", "mais 3 hoje"], [4, 5])).html;
    assert.match(with_, /class="g-kpi with-ring"><span class="g-kpi-ic">\[pill\]<\/span><b>80%<\/b><span class="g-kpi-t">Remédios<\/span>/);
    // O anel só com o desenho, e a conta embaixo, em palavras
    assert.match(with_, /<span class="g-kpi-ring"><span class="ring2 acc">[\s\S]*<\/svg>\s*<\/span><\/span><small>4 de 5 tomados<\/small><small>mais 3 hoje<\/small><\/div>/);
    const without = render(kpiTile(ic, "calendar-range", 12, "No período")).html;
    assert.doesNotMatch(without, /with-ring|ring2|<small>/, "sem quantos de quantos, sem o anel");
    assert.doesNotMatch(render(kpiTile(ic, "pill", "—", "Remédios", "Nenhum", [0, 0])).html, /ring2/, "sem nenhum, sem o anel");
    assert.doesNotMatch(render(kpiTile(ic, "pill", "90%", "Remédios", "120 de 133 tomados", [120, 133])).html, /120\/133|class="long"/, "nenhum número dentro do anel");
    assert.match(render(kpiTile(ic, "pill", "100%", "Remédios", "", [5, 5])).html, /ring2 ok/);
    // Os mesmos quatro nos Gráficos, no Relatório e no PDF
    const { summaryCards } = await import("../rootfs/app/reports/report-texts.js");
    assert.deepEqual(summaryCards({ total: 0, mediaDia: 0 }).map((c) => c.nome), ["Tudo na agenda", "Compromissos", "Rotinas", "Remédios"]);
    assert.equal((read("charts-report.js").match(/\$\{gSummary\(icon, st\)\}/g) || []).length, 2, "os Gráficos e o Relatório com os mesmos cartões");
  });
  it("as janelas de adicionar e de editar com o dobro da largura no computador; as outras como estão", () => {
    const itemList = read("cronologia-app.js").match(/export const WIDE_DIALOGS = new Set\((\[[^\]]*\])\);/);
    const WIDE_DIALOGS = new Set(JSON.parse(itemList[1]));
    for (const s of ["form", "todo", "pessoa", "demerit", "calendar", "prize", "extra"]) assert.ok(WIDE_DIALOGS.has(s), s);
    for (const s of ["event", "confirm", "scope", "who", "chat", "versions", "backups"]) assert.ok(!WIDE_DIALOGS.has(s), s);
    const app = read("cronologia-app.js");
    assert.match(app, /<div class="sheet \$\{WIDE_DIALOGS\.has\(this\._sheet\) && !speak \? "is-wide" : ""\} \$\{speak \? "speak" : ""\}/);
    assert.match(app, /semCorte\.observar\(this\.renderRoot, \{ botoes: "\.seg > button, \.btn, \.pick, \.chip, \.model" \}\)/, "o Tipo também numa linha");
    const st = read("styles.js");
    const desk = st.slice(st.indexOf("@media (min-width: 1000px)"));
    assert.match(desk, /\.sheet\.is-wide \{ max-width: min\(1280px, calc\(100vw - var\(--rv-side-w\) - 48px\)\); \}/);
    assert.match(st, /\.sheet \{ position: fixed; left: 0; right: 0; bottom: 0; z-index: 21; max-width: 640px;/, "no celular, como antes");
  });
  it("o Falar (e o Transcrevendo… depois dele) numa janela pequena, até 440 px, sem o .larga; nos outros passos, a de sempre", () => {
    const app = readFileSync(new URL("../frontend/src/core/cronologia-app.js", import.meta.url), "utf8").replace(/\r\n/g, "\n");
    const src = (sheet, form) => Object.assign(new (SpeakBase(class {}))(), { _sheet: sheet, _form: form })._stepSpeak();
    assert.equal(src("import", { step: "voice" }), true);
    assert.equal(src("import", { step: "loading", prevStep: "voice" }), true, "transcrevendo: ainda pequena");
    for (const f of [{ step: "pick" }, { step: "text" }, { step: "review" }, { step: "loading", prevStep: "text" }, undefined]) assert.equal(src("import", f), false, JSON.stringify(f));
    assert.equal(src("chat", { step: "voice" }), false, "outra janela");
    assert.match(app, /const speak = this\._stepSpeak\(\);\n    return html`/);
    assert.match(read("styles.js"), /\.sheet\.speak \{ max-width: 440px; \}/);
  });
});
