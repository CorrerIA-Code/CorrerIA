// CronologIA. Cada janela desenhada aqui não tem um botão com texto sem o ícone (as letras dos dias, a bolinha de cor, o avatar e a pizza ficam de
// fora); nenhum CSS esconde o ícone por falta de lugar (só nas abas; o no-clipping.js tira, e só no fim). No app inteiro, com a MockApi da prévia; tudo
// inventado (Ana e Beto).
import { registerHooks } from "node:module";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "../_source.mjs";

registerHooks({ load: (url, ctx, next) => (url.endsWith(".woff2") ? { format: "module", source: `export default ${JSON.stringify(url)};`, shortCircuit: true } : next(url, ctx)) });
globalThis.__APP_VERSION__ = "0.0.0";
const defs = {};
globalThis.customElements = { define: (n, c) => (defs[n] = c), get: (n) => defs[n] };
globalThis.location = new URL("http://localhost:8099/");
const kept = {};
globalThis.localStorage = { getItem: (k) => (k in kept ? kept[k] : null), setItem: (k, v) => (kept[k] = String(v)), removeItem: (k) => delete kept[k] };
const { installDom } = await import("../_dom.mjs");
installDom();
for (const [name, fn] of Object.entries({ pushState: (s) => (history.state = s), replaceState: (s) => (history.state = s), back() {}, forward() {}, go() {} }))
  if (typeof history[name] !== "function") history[name] = fn;
const { text, render, labels } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const { ICONS } = await import("../../frontend/src/helpers/icons.js");
const { DatePick, quickIc } = await import("../../frontend/src/components/date-picker.js");
const { LABELS, LABEL_IC } = await import("../../frontend/src/screens/routines/attachments-ui.js");
const { FREQ_IC, DUR_IC } = await import("../../frontend/src/screens/routines/kind-form.js");
const { renderCronologiaCharts } = await import("../../frontend/src/screens/reports/charts.js");
const waits = (ms) => new Promise((r) => setTimeout(r, ms));
const read = (p) => readFileSync(new URL(`../../${p}`, import.meta.url), "utf8");

/** Os nomes dos botões com texto e sem o ícone. Ficam de fora as letras dos dias, a bolinha de cor, o avatar e a pizza, o
    campo de hora e de data (o .pickf, que é o campo, com o ícone no título) e a linha de uma lista com a caixa de marcar. */
function stripIcon(view) {
  const outside = [];
  for (const [, attrs, inside] of render(view).html.matchAll(/<button\b((?:[^>"']|"[^"]*"|'[^']*')*)>([\s\S]*?)<\/button>/g)) {
    const name = text(inside);
    if (!name || /class="[^"]*\b(?:wdp|pickf)\b/.test(attrs) || /class="(?:dot|cat-dot|avatar[^"]*|pie|chk[^"]*)"/.test(inside)) continue;
    if (!/^\s*<svg\b/.test(inside) && !/<span class="avatar[^"]*">\s*<svg\b/.test(inside)) outside.push(name);
  }
  return outside;
}
/** Quantos botões com texto a janela tem (para o teste não passar por não achar nenhum). */
const withText = (view) => [...render(view).html.matchAll(/<button\b(?:[^>"']|"[^"]*"|'[^']*')*>([\s\S]*?)<\/button>/g)].filter(([, d]) => text(d)).length;

async function open() {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  await app._start();
  for (let i = 0; i < 100 && !app._ready; i++) await waits(10);
  assert.equal(app._ready, true, app._bootError || "the app opened");
  for (let i = 0; i < 100 && !app._home; i++) await waits(10); // o índice da Agora (o placar)
  app._showToast = () => {};
  return app;
}

describe("1.201.0: o ícone em todo botão e escolha", () => {
  it("o evento: o Repete (o Não com o x, os outros com o repeat), também o dia todo", async () => {
    const app = await open();
    app._openForm({ date: new Date(2026, 11, 20) });
    await waits(0);
    assert.deepEqual(stripIcon(app._renderFormSheet()), []);
    const rep = render(app._renderFormSheet()).html.match(/<div class="seg seg-grid rep-seg"[\s\S]*?<\/div>/)[0];
    assert.equal((rep.match(/role="radio"[^>]*>\s*<svg/g) || []).length, 6, "as seis do Repete com o ícone (1.219.0: com o Outro)");
    assert.deepEqual([...rep.matchAll(/<span>([^<]+)<\/span>/g)].map((m) => m[1]), ["Não", "Todo dia", "Toda semana", "Todo mês", "Todo ano", "Outro"], "1.221.0: as palavras da rotina, do remédio e da conta");
    app._setForm({ allDay: true });
    assert.deepEqual(stripIcon(app._renderFormSheet()), []);
  });

  it("os cadastros: Repete, Por quanto tempo e Até quando, os Horários, o A cada, o Mostrar antes", async () => {
    const app = await open();
    for (const kind of ["rotina", "remedio", "manutencao", "conta"]) {
      app._openKindForm({ kind });
      await waits(0);
      for (const dur of kind === "remedio" ? ["sempre", "dias", "ate"] : ["sempre", "ate"]) {
        app._setForm({ dur });
        const v = app._renderKindForm();
        assert.ok(withText(v) > 5, `${kind}: os botões desenhados`);
        assert.deepEqual(stripIcon(v), [], `${kind}, ${dur}`);
      }
    }
    app._openKindForm({ kind: "rotina" });
    await waits(0);
    assert.deepEqual(labels(app._renderKindForm()).filter((l) => /Todo dia|Dia sim|Dias da semana|A cada…|Todo mês|Depois de feita|Só uma vez/.test(l)), ["Todo dia", "Dia sim, dia não", "Dias da semana", "A cada…", "Todo mês", "Depois de feita", "Só uma vez"], "os nomes não mudam");
    app._openKindForm({ kind: "manutencao" });
    await waits(0);
    app._setForm({ everyOutro: true, warnOutro: true }); // A unidade fica na linha do Outro
    const h = render(app._renderKindForm()).html;
    assert.match(h, /<svg[^>]*>[\s\S]*?<\/svg><span>1 dia<\/span>/, "o Mostrar antes com o sino, antes do nome");
    assert.match(h, /<svg[^>]*>[\s\S]*?<\/svg><span>meses<\/span>/, "a unidade do A cada com o ícone");
  });

  it("no celular, as sete do Repete da rotina em três colunas (3 + 3 + 1), para o nome caber ao lado do ícone", async () => {
    const app = await open();
    app._openKindForm({ kind: "rotina" });
    await waits(0);
    assert.match(render(app._renderKindForm()).html, /<div class="seg seg-grid" role="radiogroup" aria-label="Repete" data-n="7" style="grid-template-columns:repeat\(4,1fr\)">/);
    app._openKindForm({ kind: "remedio" });
    await waits(0);
    assert.match(render(app._renderKindForm()).html, /<div class="seg seg-grid" role="radiogroup" aria-label="Repete" data-n="5" style="grid-template-columns:repeat\(3,1fr\)">/);
    assert.match(read("frontend/src/styles/styles.js"), /@media \(max-width: 560px\) \{\s*\.seg\.seg-grid\[data-n="7"\] \{\s*grid-template-columns: repeat\(3, 1fr\) !important;\s*\}\s*\.seg\.seg-grid\[data-n="7"\] > button:last-child \{\s*grid-column: 1 \/ -1 !important;/);
  });

  it("cada frequência e cada duração com um ícone que existe; o Só uma vez com o x, como o Não do Repete", () => {
    for (const k of ["diario", "alternado", "semana", "intervalo", "mensal", "depois", "uma"]) assert.ok(ICONS[FREQ_IC[k]], `frequência ${k}`);
    for (const k of ["sempre", "dias", "ate"]) assert.ok(ICONS[DUR_IC[k]], `duração ${k}`);
    assert.deepEqual([FREQ_IC.uma, FREQ_IC.diario, DUR_IC.dias, DUR_IC.ate], ["x", "repeat", "hourglass", "calendar"]);
  });

  it("o placar: o tipo de prêmio, os pontos do demérito e os pontos avulsos", async () => {
    const app = await open();
    app._openPrize("current");
    await waits(0);
    for (const mode of ["todos", "cada"]) {
      app._setForm({ mode });
      assert.deepEqual(stripIcon(app._renderPrizeSheet()), [], mode);
    }
    assert.match(render(app._renderPrizeSheet()).html, /<svg[^>]*>[\s\S]*?<\/svg><span>O mesmo para todos<\/span>[\s\S]*?<svg[^>]*>[\s\S]*?<\/svg><span>Um para cada pessoa<\/span>/);
    app._openDemeritForm();
    await waits(0);
    assert.deepEqual(stripIcon(app._renderDemeritSheet()), []);
    assert.match(text(app._renderDemeritSheet()), /−2 −3 −5 −10 −20 Outro/, "os nomes não mudam");
    app._openSheet("extra", { who: "Aurora", points: 10, title: "" });
    await waits(0);
    assert.deepEqual(stripIcon(app._renderExtraSheet()), []);
    assert.match(text(app._renderExtraSheet()), /\+5 \+10 \+20 \+30 \+50/);
  });

  it("Trazer do ResolvIA: o Marcar todas com o check e o Desmarcar todas com o x", async () => {
    const app = await open();
    const items = [
      { uid: "a1", summary: "Regar as plantas", date: "2026-12-20", every: 2 },
      { uid: "b2", summary: "Tirar o lixo", date: "2026-12-21" },
    ];
    app._form = { step: "review", preview: { name: "Casa", items }, chosen: [] };
    let h = render(app._renderBringSheet()).html;
    assert.match(h, /class="text-btn"[^>]*>\s*<svg[^>]*>[\s\S]*?<\/svg><span>Marcar todas<\/span>/);
    assert.deepEqual(stripIcon(app._renderBringSheet()), []);
    app._form = { ...app._form, chosen: ["a1", "b2"] };
    h = render(app._renderBringSheet()).html;
    assert.match(h, /class="text-btn"[^>]*>\s*<svg[^>]*>[\s\S]*?<\/svg><span>Desmarcar todas<\/span>/);
  });

  it("os anexos: o que é o arquivo, cada rótulo com o ícone dele", async () => {
    const app = await open();
    for (const [kind, itemList] of Object.entries(LABELS)) {
      const v = app._attLabels(kind, itemList[0][0], () => {});
      assert.equal(withText(v), itemList.length);
      assert.deepEqual(stripIcon(v), [], kind);
      for (const [k] of itemList) assert.ok(ICONS[LABEL_IC[k]], `${kind}: ${k}`);
    }
    assert.deepEqual([LABEL_IC.boleto, LABEL_IC.comprovante, LABEL_IC.garantia, LABEL_IC.manual, LABEL_IC.bula], ["receipt", "circle-check", "shield", "book-open", "pill"]);
  });

  it("o campo de data: os atalhos com o ícone do Prazo do ResolvIA, e o nenhuma data (Um dia) com o x", () => {
    const field = (props) => Object.assign(Object.create(DatePick.prototype), { value: "", kind: "futuro", min: "", max: "", weekStart: 1, bid: "", none: "", label: "Data", _month: null, _months: false }, props).render();
    for (const kind of ["futuro", "passado", "livre"]) assert.deepEqual(stripIcon(field({ kind })), [], kind);
    const v = field({ kind: "nenhum", none: "Um dia" });
    assert.deepEqual([withText(v), stripIcon(v)], [2, []], "o Um dia e o Outra data");
    assert.deepEqual(["Hoje", "Amanhã", "Ontem", "Sábado", "Próx. semana"].map(quickIc), ["sun", "sunrise", "undo-2", "calendar-days", "calendar-days"]);
    for (const n of ["sun", "sunrise", "undo-2", "calendar-days"]) assert.ok(ICONS[n], n);
    // o mesmo do ResolvIA (o quickIc de lá)
    const rv = (() => {
      try {
        return readFileSync(new URL("../../../resolvia/frontend/src/core/keys.js", import.meta.url), "utf8");
      } catch {
        return "";
      }
    })();
    if (rv) assert.match(rv, /const quickIc = \(label\) => \(\{ Hoje: "sun", "Amanhã": "sunrise", Ontem: "undo-2" \}\)\[label\] \|\| "calendar-days";/);
  });

  it("os Gráficos: cada período com o calendar-range e, 1.219.0, o Outro com o lápis", () => {
    localStorage.setItem("cronologia-graficos-filtros-fechado", "false"); // aberto (no celular, a primeira vez é fechado)
    const ic = (name) => `<svg data-ic="${name}"></svg>`;
    const host = {
      app: {},
      _desk: false,
      _grafData: null,
      _cals: () => [],
      _app(k, d) {
        return this.app[k] === undefined ? d : this.app[k];
      },
      _saveAppPrefs() {},
      _secHead: (i, t) => `<h3>${t}</h3>`,
      _renderHead: (t) => `<h1>${t}</h1>`,
      _loadReportChart() {},
      requestUpdate() {},
    };
    const h = render(renderCronologiaCharts(host, ic)).html;
    const row = h.match(/<div class="field per-field"[\s\S]*?<\/div>/)[0];
    assert.deepEqual([...row.matchAll(/<button[^>]*>\s*<svg data-ic="([\w-]+)"><\/svg><span>([^<]+)<\/span>/g)].map((m) => `${m[1]} ${m[2]}`), ["Esta semana", "Últimos 7 dias", "Este mês", "Mês passado", "Últimos 30 dias", "Últimos 3 meses", "Último ano"].map((n) => `calendar-range ${n}`));
    assert.match(row, /<button[^>]*>\s*<svg class="i "[^>]*>(?:(?!<\/button>)[\s\S])*<span>Outro<\/span><\/button>\s*<\/div>$/, "o Outro no fim, com o ícone");
  });

  it("o +N o dia todo da Agora e o +N da manutenção no placar com o ícone", () => {
    assert.match(read("frontend/src/core/cronologia-app.js"), /<button class="ad-chip more" @click=\$\{[^}]*\}>\$\{icon\("chevron-down"\)\}<span>\+\$\{allDay\.length - shownAllDay\.length\} o dia todo<\/span><\/button>/);
    assert.match(read("frontend/src/screens/score/rewards.js"), /<button class="pts btn-pts" @click=\$\{[^}]*\}>\$\{icon\("check"\)\}<span>\+\$\{m\.points\}<\/span><\/button>/);
    const css = read("frontend/src/styles/cal-styles.js");
    assert.match(css, /\.btn-pts \{\s*display: inline-flex;\s*align-items: center;\s*justify-content: center;\s*gap: 4px;/);
    assert.match(css, /\.ad-chip\.more > \.i \{\s*width: 16px;\s*height: 16px;/);
  });

  it("nenhum CSS esconde o ícone de um botão por falta de lugar: só nas abas (Configurações e as vistas do Calendário)", () => {
    const theyHide = [];
    for (const f of ["frontend/src/styles/styles.js", "frontend/src/styles/cal-styles.js", "frontend/src/screens/routines/attachments-ui.js", "frontend/src/screens/reports/charts-report.js"])
      for (const [, sel] of read(f).matchAll(/([^{}]+)\{\s*display:\s*none;?\s*\}/g)) {
        const s = sel.replace(/\/\*[\s\S]*?\*\//g, "").trim();
        if (/(^|[\s>])(\.i|svg)(\s*,|$)|> \.i$|\s\.i$/.test(s)) theyHide.push(s);
      }
    assert.deepEqual(theyHide.sort(), [".more-tabs .i"]); // As abas do Calendário com o ícone no celular
  });
});
