// Os cartões Mais puladas e Esquecidas no fim de Mais › Rotinas, com Fazer hoje e Mudar a frequência em cada linha. Rotinas e pessoas inventadas.
import "../_lit.mjs";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "../_source.mjs";
import { text, render, controls, fakeApi } from "../_lit.mjs";
import { App, HOME, READING, tick } from "./_h_models.mjs";

const read = (f) => readFileSync(new URL(`../../frontend/src/${f}`, import.meta.url), "utf8").replace(/\s+/g, " ");
// NOW do _h_models: 18/11/2026, 10:00
const labelText = (summary, over = {}) => ({ key: `calendar.casa|u-${summary}|2026-11-22`, cal: "calendar.casa", uid: `u-${summary}`, rid: null, kind: "rotina", summary, who: "Ana", dose: "", location: "", rooms: [], equips: [], room: "", equip: "", next: "2026-11-22", late: false, rrule: null, after: { n: 30, unit: "dias" }, every: null, time: "", start: "2026-11-22", end: "2026-11-23", description: "#rotina\nQuem faz: Ana", period: "", points: 0, ...over });
const left = (name, over = {}) => ({ cal: "calendar.casa", uid: `u-${name}`, nome: name, quem: "Ana", freq: "A cada 30 dias", a_cada: 30, feita: "2026-07-18", nunca: false, sem_registro: false, desde: "2026-07-18", dias: 123, razao: 4.1, feitas: 0, esperadas: 3, puladas: 3, ...over });
const CATALOG = [
  labelText("Regar plantas", { rrule: "FREQ=WEEKLY", rid: "20261122", after: null }),
  labelText("Limpar filtro", { next: "2026-10-01", late: true, start: "2026-10-01", end: "2026-10-02" }),
  labelText("Varrer", { next: "2026-11-18", start: "2026-11-18", end: "2026-11-19" }),
  labelText("Podar", { cal: "calendar.feriados" }),
];
const ALL_LISTS = {
  // Com a taxa (puladas ÷ puladas + feitas), a maior primeiro
  puladas: [left("Regar plantas", { freq: "Toda semana", feita: "2026-11-08", dias: 10, razao: 1.4, puladas: 9, vezes: 10, taxa: 90 }), left("Varrer", { feita: "2026-11-15", dias: 3, razao: 0.1, puladas: 4, vezes: 5, taxa: 80 })],
  esquecidas: [left("Limpar filtro", { feitas: 1 }), left("Podar", { cal: "calendar.feriados", feita: null, nunca: true, dias: 70, razao: 2.3 }), left("Sumida")],
};
const app = (over = {}) => new App({ cals: [HOME, READING], home: { catalog: CATALOG, esquecidas: ALL_LISTS }, ...over });
const buttons = (view, name) => controls(view).filter((c) => c.text === name);

describe("1.191.0: Mais puladas e Esquecidas, no fim de Mais › Rotinas", () => {
  it("os dois cartões depois das seções, cada linha com o que diz e as ações", () => {
    const t = text(app()._renderCatalog());
    assert.ok(t.indexOf("Mais puladas") > t.indexOf("Contas a pagar"), "no fim");
    assert.match(t, /Mais puladas 2 Regar plantas pulada 9 de 10 vezes \(90%\) em 90 dias · feita há 10 dias Fazer hoje Mudar a repetição Varrer pulada 4 de 5 vezes \(80%\) em 90 dias · feita há 3 dias Mudar a repetição Esquecidas 2/);
    assert.match(t, /Esquecidas 2 Limpar filtro A cada 30 dias · feita há 4 meses 1\/3 Fazer hoje Mudar a repetição Podar A cada 30 dias · nunca feita 0\/3$/, "a do calendário que só lê, sem ações");
    assert.doesNotMatch(t, /Sumida/, "a que não está em Mais › Rotinas fica de fora");
    const h = render(app()._renderForgotten()).html;
    assert.match(h, /<span class="late">feita há 4 meses<\/span>/, "o atraso em vermelho");
    assert.match(h, /aria-label="Feita 1 de 3 vezes em 90 dias"/);
    assert.match(h, /class="panel cat-sec left-card" id="cat-puladas"/, "o Abrir tudo (.panel.cat-sec > .fold-head) e o fechar de cada uma");
    assert.match(h, /id="cat-esquecidas"/);
    assert.match(h, /class="left-grid"/, "1.191.1: as duas, uma embaixo da outra (no computador também)");
    assert.match(h, /class="left-actions two"/);
    assert.match(h, /class="left-actions "/, "a de hoje, só o Mudar a repetição");
  });

  it("Fazer hoje (só esta vez, na que a agenda repete), Mudar a repetição (o Editar) e o toque na linha (a ficha)", async () => {
    const api = fakeApi({ toTomorrow: { moved: true, next: "2026-11-18" } });
    const a = app({ api });
    const v = a._renderForgotten();
    buttons(v, "Fazer hoje")[0].on.click();
    await tick();
    assert.deepEqual(api.calls.at(-1), ["toTomorrow", "calendar.casa", "u-Regar plantas", true, "20261122"]);
    buttons(v, "Fazer hoje")[1].on.click();
    await tick();
    assert.deepEqual(api.calls.at(-1), ["toTomorrow", "calendar.casa", "u-Limpar filtro", true]);
    assert.match(a.toasts.at(-1), /Limpar filtro: fica para hoje/);
    buttons(v, "Mudar a repetição")[2].on.click();
    const [kind, o] = a.opened.at(-1);
    assert.equal(kind, "evento");
    assert.equal(o.ev.uid, "u-Limpar filtro");
    controls(v).find((c) => /^Varrer /.test(c.text)).on.click();
    assert.equal(a.opened.at(-1).uid, "u-Varrer");
  });

  it("só com alguma; o Procurar vale aqui; no Selecionar, não; nas férias, sem o Fazer hoje; a série com outra vez hoje, também sem", () => {
    assert.doesNotMatch(text(new App({ home: { catalog: CATALOG } })._renderCatalog()), /Mais puladas|Esquecidas/);
    assert.doesNotMatch(text(app({ home: { catalog: CATALOG, esquecidas: { puladas: [], esquecidas: [left("Sumida")] } } })._renderCatalog()), /Esquecidas/);
    const a = app();
    a._catQ = "filtro";
    const t = text(a._renderCatalog());
    assert.doesNotMatch(t, /Mais puladas/);
    assert.match(t, /Esquecidas 1 Limpar filtro/);
    assert.match(render(a._renderCatalog()).html, /class="left-grid">\s*<div class="panel cat-sec left-card" id="cat-esquecidas"/, "uma só: a largura toda, como as duas");
    // O Procurar acha como nas seções de cima, também por quem faz (antes, só pelo nome)
    const ana = app();
    ana._catQ = "ANA";
    assert.match(text(ana._renderCatalog()), /Mais puladas 2 Regar plantas .* Esquecidas 2 Limpar filtro/);
    ana._catQ = "Beto";
    assert.doesNotMatch(text(ana._renderCatalog()), /Mais puladas|Esquecidas/);
    const s = app();
    s._cselStart();
    assert.doesNotMatch(text(s._renderCatalog()), /Mais puladas|Esquecidas/);
    assert.equal(buttons(app({ away: { from: "2026-11-10", to: "2026-11-30" } })._renderForgotten(), "Fazer hoje").length, 0);
    const couple = app();
    couple._store = { query: () => [{ cal: "calendar.casa", uid: "u-Regar plantas", rid: "20261118", start: new Date(2026, 10, 18) }] };
    assert.equal(buttons(couple._renderForgotten(), "Fazer hoje").length, 1, "só a do Limpar filtro");
    const noRid = app({ home: { catalog: [labelText("Regar plantas", { rrule: "FREQ=WEEKLY", after: null })], esquecidas: { puladas: [ALL_LISTS.puladas[0]], esquecidas: [] } } });
    assert.equal(buttons(noRid._renderForgotten(), "Fazer hoje").length, 0);
  });

  it("no computador, cada uma na largura toda e as rotinas em duas colunas, com a linha em pé; a linha e os botões do mesmo tamanho", () => {
    const c = read("cal-styles.js");
    const media = c.slice(c.indexOf(".panel.cat-sec.left-card > .left-line {"));
    assert.match(media, /^\.panel\.cat-sec\.left-card > \.left-line \{ grid-column: auto; min-width: 0; \} \.panel\.cat-sec\.left-card > \.left-line:nth-child\(odd of \.left-line\) \{ padding-right: 12px; box-shadow: inset -1px 0 0 var\(--rv-line\); \} \.panel\.cat-sec\.left-card > \.left-line:nth-child\(even of \.left-line\) \{ padding-left: 12px; \} \.panel\.cat-sec\.left-card > \.left-line:nth-child\(2 of \.left-line\) \{ border-top: 0; \}/);
    assert.match(c, /@media \(min-width: 1000px\) \{/, "só no computador");
    assert.doesNotMatch(c, /\.left-grid \{|\.left-grid\.solo/, "sem os dois lado a lado");
    assert.match(c, /\.left-actions\.two \{ grid-template-columns: repeat\(2, minmax\(0, 1fr\)\); \}/);
    assert.match(c, /\.cat-sec \.chores-head \+ \.left-line \{ border-top: 0; \}/);
  });
});
