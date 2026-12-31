// tests/ui: CronologIA 1.221.0, os consertos das telas: o título e a contagem dos cartões sem um por cima do outro, o nome com lugar ao lado dos
// botões de quem fez, os botões dos Voos dentro do cartão, os achados do Procurar da Tela cheia dentro da tela e a linha do voo. As medidas, no
// navegador: tests/e2e/cr_screens_overlap.py.
import { registerHooks } from "node:module";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "../_source.mjs";
import { contrast, mix, rgb, themeColors } from "../_theme-colors.mjs";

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
const { render, text } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { PALETTE } = await import("../../frontend/src/helpers/util.js");
const { findsLeft } = await import("../../frontend/src/screens/now/panel-rules.js");
const { PanelMixin } = await import("../../frontend/src/screens/now/wall-panel.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");

const css = (f) => readFileSync(new URL(`../../frontend/src/${f}`, import.meta.url), "utf8").replace(/\s+/g, " ");
const CAL = css("cal-styles.js");
const EST = css("styles.js");
async function newApp() {
  const app = new defs["cronologia-app"]();
  Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  await app._start();
  for (let i = 0; i < 100 && !app._ready; i++) await new Promise((r) => setTimeout(r, 10));
  return app;
}

describe("1.221.0: os consertos das telas", () => {
  it("CR-T04: o título e a contagem de um cartão dividem a linha no .sec-tx; sem lugar, a contagem desce", async () => {
    const app = await newApp();
    const h = render(app._panelHead("star", "accent", "Extrato", "12 marcações", { anel: [2, 5] })).html;
    assert.match(h, /<\/span><span class="sec-tx"><span class="overline">Extrato<\/span><small class=[^>]*>12 marcações<\/small><\/span><span class="head-ring"/);
    assert.match(render(app._panelHead("star", "accent", "Extrato")).html, /<span class="sec-tx"><span class="overline">Extrato<\/span><\/span>/);
    // o do MemorIA tem o mesmo desenho
    assert.match(css("memoria-card.js"), /<span class="sec-tx"><span class="overline">MemorIA<\/span><small>\$\{since\}<\/small><\/span>/);
    assert.match(CAL, /\.sec-tx \{ flex: 1; min-width: 0; display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between; gap: 2px 12px; \}/);
    // no celular, o Fechar tudo do Extrato tem a linha dele, e a seta fica na linha do título
    assert.match(CAL, /@media \(max-width: 699px\) \{ \.sec-head:has\(> \.fold-all-button:not\(\[hidden\]\)\) \{ display: grid; grid-template-columns: auto minmax\(0, 1fr\); row-gap: 0; \} \.sec-head:has\(> \.fold-all-button:not\(\[hidden\]\)\)::after \{ grid-row: 1 \/ 2; \} \.sec-head > \.fold-all-button \{ grid-column: 1 \/ -1; justify-self: end;/);
  });

  it("CR-T05: o nome com pelo menos 140 px ao lado dos botões de quem fez; sem lugar, eles descem", () => {
    assert.match(CAL, /\.ev-line \{ display: flex; flex-wrap: wrap;/);
    assert.match(CAL, /\.ev-line > \.ev-row \{ flex: 1 1 218px; min-width: 0; \}/); // 46 da hora, 4 da barra, os espaços e 140
    assert.match(CAL, /\.chore:has\(> \.qwho\), \.maint:has\(> \.qwho\) \{ flex-wrap: wrap;/);
    assert.match(CAL, /\.chore:has\(> \.qwho\) > \.chore-tx \{ flex-basis: 140px; \}/);
    assert.match(CAL, /\.maint:has\(> \.qwho\) > \.maint-main \{ flex-basis: 196px; \}/);
    assert.match(CAL, /\.dm-top \{ display: flex; flex-wrap: wrap;/);
    assert.match(CAL, /\.dm-tx \{ flex: 1 1 140px;/);
    assert.match(CAL, /\.qwho \{ flex: none; display: flex; gap: \d+px; margin-left: auto; flex-wrap: wrap;/, "à direita, também quando descem; muita gente passa para a linha de baixo");
  });

  it("CR-T06: os botões dos Voos, do tamanho dos outros cartões e dentro dele", async () => {
    const app = await newApp();
    app._voos = { tem_chave: true, cota: { usadas: 3, limite: 1000 }, voos: [] };
    const h = render(app._renderAirLabsPanel()).html;
    assert.match(h, /<div class="ai-actions"><button type="button" class="btn primary"[^>]*>.*?Salvar e testar<\/button><\/div>\s*<div class="ai-actions two">\s*<button type="button" class="btn outline"[^>]*>.*?Testar<\/button>\s*<button type="button" class="btn danger"[^>]*>.*?Apagar<\/button>\s*<\/div>/s);
    app._voos = { tem_chave: false, cota: null, voos: [] };
    assert.doesNotMatch(render(app._renderAirLabsPanel()).html, /ai-actions two/, "sem a chave, só o Salvar");
    assert.doesNotMatch(CAL + EST, /airlabs-acts/, "sem uma classe só dele");
    assert.match(EST, /\.ai-actions \.btn \{ flex: none; width: 280px; max-width: 100%; \}/);
    assert.match(EST, /\.ai-actions\.two \{ display: grid; grid-template-columns: repeat\(2, minmax\(0, 1fr\)\); gap: 8px;/);
  });

  it("CR-T07: os achados da Tela cheia abrem junto do campo; sem lugar à direita, para a esquerda; nunca fora da tela", () => {
    const field = (left, right) => ({ left, right });
    assert.equal(findsLeft(field(100, 420), 520, 1920), -1, "junto da borda esquerda (o campo tem 1 px de borda)");
    assert.equal(findsLeft(field(808, 1128), 520, 1280), 608 - 808 - 1, "junto da borda direita");
    assert.equal(findsLeft(field(200, 380), 520, 540), 16 - 200 - 1, "estreita: a 16 px da borda da tela");
    assert.equal(findsLeft(field(744, 1064), 520, 1280), -1, "cabe justo, com a margem");
    assert.equal(findsLeft(field(745, 1065), 520, 1280), 545 - 745 - 1, "um pixel a mais");
    assert.match(css("wall-panel.js"), /\.wall-findings \{ position: absolute; top: calc\(100% \+ 8px\); left: var\(--findings-x, -1px\);/);
    assert.match(css("cronologia-app.js"), /this\._scoreboardFits\(\); (\/\/ [^;]*?)?this\._findsFit\(\);/, "medido depois de desenhar e na largura nova");
    // o método: mede o campo e a lista e só escreve quando muda
    const app = new (PanelMixin(class {}))();
    app._findsFit(); // sem a tela
    app.renderRoot = { querySelector: () => null };
    app._findsFit(); // sem a lista
    const writtenTexts = [];
    const v = {};
    const itemList = { offsetWidth: 520, parentElement: { getBoundingClientRect: () => ({ left: 808, right: 1128 }) }, style: { getPropertyValue: (k) => v[k] || "", setProperty: (k, x) => (writtenTexts.push(x), (v[k] = x)) } };
    app.renderRoot = { querySelector: (s) => (s === "#wall-findings" ? itemList : null) };
    const before = document.documentElement.clientWidth;
    document.documentElement.clientWidth = 1280;
    try {
      app._findsFit();
      app._findsFit();
      assert.deepEqual(writtenTexts, ["-201px"]);
    } finally {
      document.documentElement.clientWidth = before;
    }
  });

  it("CR-T09: o voo numa linha curta: o código e a rota em cima; a observação, o dia e a situação embaixo", async () => {
    const app = await newApp();
    const flight = (v) => {
      app._voos = { tem_chave: true, cota: null, voos: [{ id: "v1", codigo: "LA3021", data: "2027-03-05", nota: "Ida", status: null, ...v }] };
      return render(app._renderFlightsBox()).html;
    };
    const s = { situacao: "scheduled", situacao_txt: "Programado", origem: "TST", destino: "EXM", partida_prev: "2027-03-05 14:30", partida_est: "2027-03-05 14:55", terminal_partida: "2", portao_partida: "14", atraso_min: 25 };
    const full = flight({ status: s });
    assert.match(full, /<div class="flight-title"><b>LA3021<\/b><span>TST → EXM<\/span><\/div>/);
    const meta = (h) => text(h.match(/<div class="flight-meta">([\s\S]*?)<\/div>/)[1]);
    const pure = (h) => h.match(/<div class="flight-meta">([\s\S]*?)<\/div>/)[1].split(/<[^>]*>/).join("").replace(/\s+/g, " ").trim();
    void meta;
    assert.match(pure(full), /^Ida · .*5.* · Programado · 14:55 · Terminal 2 · Portão 14 Atrasado 25 min$/);
    assert.match(pure(flight({ nota: "", status: { ...s, atraso_min: 5, terminal_partida: "", portao_partida: "", partida_est: "", partida_prev: "" } })), /^[^·]*5[^·]* · Programado$/, "sem observação, começa pelo dia");
    const waits = flight({});
    assert.match(waits, /<div class="flight-title"><b>LA3021<\/b><\/div>/);
    assert.match(pure(waits), /^Ida · .* · Aguardando dados do voo$/);
    // no celular, os botões na linha do código, o texto na largura toda; o atraso não quebra
    assert.match(CAL, /@media \(max-width: 699px\) \{ \.flight-row \{ display: grid; grid-template-columns: minmax\(0, 1fr\) auto; gap: 4px 10px; \} \.flight-ic \{ display: none; \} \.flight-info \{ display: contents; \} \.flight-acts \{ grid-area: 1 \/ 2;/);
    assert.match(CAL, /\.aw-flight-delay \{[^}]*white-space: nowrap;/);
    assert.match(CAL, /\.flights-head \.label \{ display: inline-flex; align-items: center; gap: 8px; font-size: 14px; font-weight: 500;/);
  });

  it("CR-T18: na grade de horas, o nome em linhas inteiras e a hora embaixo; num bloco estreito, só o nome", async () => {
    const app = await newApp();
    app._go("/calendario");
    app._setMode("dia");
    const day = new Date(app._cursor);
    const ev = (summary, h, min) => {
      const start = new Date(day.getFullYear(), day.getMonth(), day.getDate(), h);
      return { cal: "calendar.casa", uid: summary, key: summary, summary, start, end: new Date(start.getTime() + min * 60000), allDay: false, description: "", location: "" };
    };
    app._events = () => [ev("Buscar o Davi", 8, 30), ev("Ligar para o banco", 9, 45), ev("Reunião do condomínio", 10, 60), ev("Almoço com a equipe do projeto", 12, 90)];
    const blocks = [...render(app.render()).html.matchAll(/<button class="tg-ev ([^"]*)"[^>]*title="([^"]*)"[^>]*style="[^"]*--ln:(\d);--ls:(\d);[^>]*>([\s\S]*?)<\/button>/g)].map(([, className, name, ln, ls, inside]) => [name, /\bsingle\b/.test(className), ln, ls, /<small>\d\d:\d\d<\/small>/.test(inside)]);
    assert.deepEqual(blocks, [
      ["Buscar o Davi", true, "1", "1", false],
      ["Ligar para o banco", true, "1", "1", true],
      ["Reunião do condomínio", true, "1", "2", true],
      ["Almoço com a equipe do projeto", false, "2", "4", true],
    ]);
    assert.match(CAL, /\.tg-ev b \{ flex: none;[^}]*-webkit-line-clamp: var\(--ln, 1\);/, "o nome não encolhe embaixo da hora");
    assert.match(CAL, /\.tg-ev \{[^}]*container-type: inline-size;/);
    assert.match(CAL, /@container \(max-width: 52px\) \{ \.tg-ev b, \.tg-ev\.single b \{ display: block; max-height: calc\(var\(--ls, 1\) \* 14\.4px\);[^}]*\} \.tg-ev small \{ display: none; \} \.tg-ev\.med b \{ word-break: break-all; \} \.tg-ev\.med b \.i \{ width: 10px;/, "o ícone do remédio fica, com o nome ao lado");
  });

  it("a etiqueta Guardada das chaves se lê nas 11 cores, no claro e no escuro", () => {
    const rule = /\.airlabs-badge \{[^}]* color: ([^;]+);/.exec(css("styles/away.js"))[1];
    const share = Number(/^color-mix\(in srgb, var\(--rv-accent-ink\) (\d+)%, var\(--rv-text\)\)$/.exec(rule)?.[1] || 100) / 100;
    for (const dark of [false, true]) {
      const { color } = themeColors([EST, CAL].join("\n"), dark);
      for (const c of PALETTE) {
        const own = rule.includes("--rv-accent-ink") && !dark ? c.ink : (dark && c.claro) || c.fill;
        const letter = mix(rgb(own), color("--rv-text"), share); // as contas do style da raiz, no cronologia-app.js
        const ratio = contrast(letter, mix(rgb(c.fill), color("--rv-surface"), dark ? 0.18 : 0.14));
        assert.ok(ratio >= 4.5, `${dark ? "escuro" : "claro"}, ${c.label}: ${ratio.toFixed(2)}`);
      }
    }
  });

  it("CR-T22: as letras com 4,5 de contraste, no claro e no escuro; o cinza mais claro, só em ícones e riscos", () => {
    const noCode = (s) => s.replace(/\$\{[^}]*\}/g, "");
    for (const dark of [false, true]) {
      const { color, over } = themeColors([EST, CAL].join("\n"), dark);
      for (const behind of ["--rv-bg", "--rv-surface"])
        for (const [letter, soft] of [["ok-ink", "ok-soft"], ["late-ink", "late-soft"], ["warn", "warn-soft"], ["muted", null], ["text-2", null]]) {
          const ratio = contrast(color(`--rv-${letter}`), soft ? over(`--rv-${soft}`, color(behind)) : color(behind));
          assert.ok(ratio >= 4.5, `${dark ? "escuro" : "claro"}, --rv-${letter} em ${soft || behind}: ${ratio.toFixed(2)}`);
        }
    }
    // com a cor de cada pessoa ou calendário: a letra de quem fez, também numa linha atrasada, e as letras da linha que acontece agora
    const share = Number(/\.qw-btn \{[^}]*color: color-mix\(in srgb, var\(--ci, var\(--rv-text\)\) (\d+)%, var\(--rv-text\)\);/.exec([EST, CAL].join("\n"))[1]) / 100;
    assert.match(CAL, /\.ev-row\.live \{ background: var\(--cs\); --rv-muted: var\(--rv-text-2\);/);
    for (const dark of [false, true]) {
      const { color, over } = themeColors([EST, CAL].join("\n"), dark);
      const [paper, strength] = [color("--rv-surface"), dark ? 0.18 : 0.15]; // a força do --cs, no colorVars
      for (const c of PALETTE) {
        const letter = mix(rgb(dark ? c.claro || c.fill : c.ink), color("--rv-text"), share);
        const pairs = { "quem fez": [letter, mix(rgb(c.fill), over("--rv-late-soft", paper), strength)], "agora": [color("--rv-text-2"), mix(rgb(c.fill), paper, strength)] };
        for (const [name, [a, b]] of Object.entries(pairs)) assert.ok(contrast(a, b) >= 4.5, `${dark ? "escuro" : "claro"}, ${name}, ${c.label}: ${contrast(a, b).toFixed(2)}`);
      }
    }
    // nenhuma letra no cinza mais claro (2,3), e o verde das letras é o --rv-ok-ink
    const everything = ["styles.js", "cal-styles.js", "wall-panel.js", "memoria-card.js", "about.js", "now-summary.js", "charts-report.js"].map((f) => noCode(css(f))).join(" ");
    let lightColors = 0;
    for (const [, sel, body] of everything.matchAll(/([^{};]+) \{([^{}]*)\}/g)) {
      if (/(^|[; ])color: var\(--rv-faint\)/.test(body)) {
        lightColors++;
        assert.match(sel.replace(/\/\*.*?\*\//g, "").trim(), /(\.i|\.grip|\.ev-rep|\.gerencia-notice-chev|\.icon-btn\.mini)$/, `${sel}: só ícones`);
      }
      if (/(^|[; ])color: var\(--(ci, var\(--)?rv-ok[,)]/.test(body)) assert.match(sel.trim(), /(\.i|-ic|\.sec-ic\.ok)$/, `${sel}: o verde das letras é o --rv-ok-ink`);
    }
    assert.ok(lightColors >= 6);
    // a linha feita: as letras no cinza médio, inteiras; só a barra e os ícones ficam mais fracos
    assert.match(CAL, /\.ev-row\.done > \.ev-time > b \{ color: var\(--rv-muted\); \} \.ev-row\.done > \.ev-bar, \.ev-row\.done > \.ev-rep, \.ev-row\.done \.kind-ic \{ opacity: 0\.6; \}/);
    assert.match(css("wall-panel.js"), /\.wall-line\.soon \.wall-t, \.wall-line\.soon \.wall-tx b \{ color: var\(--rv-muted\); \} \.wall-line\.soon \.wall-dot, \.wall-line\.soon \.wall-ic \{ opacity: 0\.6; \}/);
  });

  it("CR-T23: o círculo de marcar, os botões de quem fez e os outros pequenos com 44 px de área do toque, sem mudar o desenho", () => {
    const area = /button\.chk::before, \.qw-btn::before, \.dose-done::before, \.hist-gift::before, \.statement-row \.icon-btn\.mini::before \{ content: ""; position: absolute; left: 50%; top: 50%; width: 44px; height: 44px; transform: translate\(-50%, -50%\); \}/;
    assert.match(CAL, area);
    assert.match(CAL, /button\.chk, \.qw-btn, \.dose-done, \.hist-gift, \.statement-row \.icon-btn\.mini \{ position: relative; \}/);
    assert.match(CAL, /\.chk \{ width: 30px; height: 30px;/, "o círculo é o mesmo");
    // entre os de quem fez, uma área acaba onde a outra começa: 38 + 6 = 44
    assert.match(CAL, /\.qwho \{ flex: none; display: flex; gap: 6px;/);
    assert.match(CAL, /\.qw-btn \{ width: 38px; height: 38px;/);
    // o Abrir tudo da janela, só com o ícone (22 px) numa tela estreita: 14 à esquerda e 8 à direita, antes do X (10 px)
    assert.match(EST, /\.sheet-head > \.fold-all-button\.dt-header, \.ev-head > \.fold-all-button\.dt-header \{ position: relative; min-height: 44px; margin-block: -2px; padding-right: 10px; margin-right: -8px; \}/);
    assert.match(EST, /\.sheet-head > \.fold-all-button\.dt-header::before, \.ev-head > \.fold-all-button\.dt-header::before \{ content: ""; position: absolute; inset: 0 0 0 -14px; \}/);
    assert.match(EST, /\.sheet-head \{ display: flex;[^}]*gap: 10px;/);
  });

  it("CR-T24: um nome para cada coisa, em toda janela: Rotina, Começa, Repete (Todo dia, Toda semana…) e Observações", async () => {
    const app = await newApp();
    for (let i = 0; i < 200 && !(app._home && app._todoLists().length); i++) await new Promise((r) => setTimeout(r, 10)); // o índice e as listas do ResolvIA
    app._app = ((before) => (k, d) => (k === "event_details" ? true : before.call(app, k, d)))(app._app); // Local e observações ligado
    const text = (v) => render(v).html.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();
    const fields = (v) => [...render(v).html.split(/\s*<svg[^]*?<\/svg>\s*/).join("").matchAll(/class="flabel"[^>]*>([^<]+)/g)].map((m) => m[1].replace(/\s*·.*$/, "").trim());
    const opens = async (kind) => { kind === "tarefa" ? (app._openTodoForm({}), app._setForm({ list: app._todoLists().find((l) => l.features & 64).id })) : kind ? app._openKindForm({ kind }) : app._openForm({}); await new Promise((r) => setTimeout(r, 0)); return app._renderFormSheet(); };
    const dialogs = {};
    for (const kind of ["", "tarefa", "remedio", "conta", "rotina", "manutencao"]) dialogs[kind || "evento"] = await opens(kind);
    const names = Object.fromEntries(Object.entries(dialogs).map(([k, v]) => [k, fields(v)]));
    for (const [k, c] of Object.entries(names)) {
      assert.doesNotMatch(text(dialogs[k]), /Repetir|Frequência|Diário|Semanal|Mensal|Anual|Notas|Quando/, k);
      if (k !== "conta") assert.ok(c.includes("Observações"), `${k}: Observações (${c})`);
    }
    for (const k of ["evento", "remedio", "rotina"]) assert.ok(c2(names[k]), `${k}: Começa e Repete (${names[k]})`);
    function c2(c) { return c.includes("Começa") && c.includes("Repete"); }
    assert.ok(names.conta.includes("Repete"));
    assert.deepEqual([names.rotina[1], names.tarefa[1], names.remedio[1], names.conta[1]], ["Rotina", "Tarefa", "Remédio", "Conta"], "o nome do que se cria é o do tipo");
    for (const p of ["Todo dia", "Todo mês"]) assert.ok(text(dialogs.evento).includes(p) && text(dialogs.rotina).includes(p), p);
    // o mesmo nos arquivos: nenhum outro nome volta por outra tela, nem no que a IA lê
    for (const f of ["cronologia-app.js", "models.js", "tasks.js", "attachments-ui.js"])
      assert.doesNotMatch(css(f).replace(/\/\*.*?\*\//g, ""), /flabel">(Repetir|Frequência|Notas|Quando|Data)\b|aria-label="(Repetir|Frequência|Notas)"|>Local e notas</, f);
    const lib = (f) => readFileSync(new URL(`../../rootfs/app/${f}`, import.meta.url), "utf8");
    for (const f of ["ai/chat.js", "ai/tools.js", "ai/medicine-info.js", "data/data.js"]) assert.doesNotMatch(lib(f), /Local e notas|[(· ]notas: \$|`Frequência:|"Notas"/, f);
  });

  it("o X de toda busca diz «Limpar a busca», e o título que abre uma lista (Tomados, Pausadas, Ver mais) fica fora do Tab", () => {
    const src = (f) => readFileSync(new URL(`../../frontend/src/${f}`, import.meta.url), "utf8");
    let xis = 0;
    let folds = 0;
    for (const f of ["cronologia-app.js", "models.js", "wall-panel.js", "search.js", "select-sheet.js", "rewards.js", "memoria-card.js", "off-fold.js", "tasks.js"]) {
      const s = src(f);
      assert.doesNotMatch(s, /aria-label="Limpar"/, f);
      xis += (s.match(/aria-label="Limpar a busca"/g) || []).length;
      for (const m of s.matchAll(/class="add-line done-fold[^"]*"([^>]{0,20})/g)) {
        folds++;
        assert.match(m[1], /^ tabindex="-1"/, `${f}: ${m[0]}`);
      }
    }
    assert.ok(xis >= 5 && folds >= 5, `${xis} e ${folds}`);
  });

  it("em 320 px, o «2 de 5 tomados» do cartão dos remédios com a letra da contagem, e não a do título", () => {
    assert.match(CAL, /@media \(max-width: 359px\) \{ \.meds-tt b \{ font-family: inherit; font-size: 15px; font-weight: 400; line-height: 1\.3; color: var\(--rv-muted\); \} \}/);
  });

  it("nas Recompensas de 320 px, o Entregue embaixo do nome de quem venceu, e o placar do Histórico inteiro", () => {
    assert.match(CAL, /@media \(max-width: 360px\) \{ \.result-card \{ flex-wrap: wrap; \} \.result-card > \.dose-btn \{ flex: 1 0 100%; \} \}/);
    assert.match(CAL, /\.hist-tx b \{ white-space: normal; \}/);
    assert.match(CAL, /\.result-score \{ white-space: nowrap; color: var\(--rv-text-2\); font-weight: 500; \}/, "o placar que desce não fica 4 px para dentro");
  });

  it("não gravou: o aviso, a janela com o que foi escrito, e ninguém diz que salvou", async () => {
    const app = await newApp();
    const notices = [];
    app._showToast = (t) => notices.push(t);
    const failure = () => Promise.reject(new Error("O CronologIA não respondeu."));
    app.api.setAppPrefs = failure;
    app.api.setCalendarPrefs = failure;
    const no = async (name, opens, saves, dialog) => {
      notices.length = 0;
      await opens();
      await saves();
      assert.deepEqual(notices, ["Não consegui salvar: O CronologIA não respondeu."], name);
      if (dialog) assert.equal(app._sheet, dialog, name);
      assert.ok(!app._form || !app._form.busy, `${name}: dá para tentar de novo`);
      if (app._sheet) await app._closeSheet();
    };
    const nothingVal = () => {};
    await no("Novo demérito", () => app._openDemeritForm(), () => (app._setForm({ title: "Toalha molhada na cama" }), app._saveDemeritForm()), "demerit");
    await no("Novo demérito, abrir outro", () => app._openDemeritForm(), () => (app._setForm({ title: "Louça suja na pia" }), app._saveDemeritForm(true)), "demerit");
    await no("a sugestão de demérito", nothingVal, () => app._addDemerit("Luz acesa sem ninguém", 2));
    await no("Apagar o demérito", () => (app._openDemeritForm({ id: "d1", title: "Toalha", points: 5 }), app._deleteDemerit()), () => app._form.run(), "confirm");
    await no("Nova pessoa", () => app._openSheet("pessoa", { name: "Beto", mode: "add" }), () => app._savePerson(), "pessoa");
    await no("Nova pessoa, abrir outra", () => app._openSheet("pessoa", { name: "Beto", mode: "add" }), () => app._savePerson(true), "pessoa");
    await no("Dias fora", () => app._openSheet("fora", { from: "2026-12-26", to: "2026-12-30" }), () => app._saveOutside({ from: "2026-12-26", to: "2026-12-30" }), "fora");
    await no("Calendário", () => app._openCalSheet(app._cals()[0]), () => app._saveCalSheet(), "calendar");
    await no("Passar a fala para texto", nothingVal, () => app._chooseVoice("stt.outra"));
    await no("IA do app", nothingVal, () => app._chooseAi("ai_task.outra"));
    await no("Pagar hoje", nothingVal, () => app._payWhen({ id: "b1", title: "Internet" }, "2026-12-08"));
    await no("Trechos do MemorIA", nothingVal, () => app._saveMemoryEntry(true));
  });

  it("dois toques no Adicionar: um demérito só", async () => {
    const app = await newApp();
    const requests = [];
    const goes = app.api.setAppPrefs.bind(app.api);
    app.api.setAppPrefs = (ch) => (requests.push(ch), goes(ch));
    app._openDemeritForm();
    app._setForm({ title: "Toalha molhada na cama" });
    await Promise.all([app._saveDemeritForm(), app._saveDemeritForm()]);
    assert.equal(requests.length, 1);
    app._openSheet("pessoa", { name: "Beto", mode: "add" });
    await Promise.all([app._savePerson(), app._savePerson()]);
    assert.equal(requests.length, 2);
  });

  it("o Restaurar que termina com outra janela aberta não mexe nela: o que a pessoa escreveu fica, e o que faltou abre quando ela fechar", async () => {
    const app = await newApp();
    app.toggleAttribute = app.setAttribute = app.removeAttribute = () => {};
    const notices = [];
    app._showToast = (t) => notices.push(t);
    const waits = async (isReady) => {
      for (let i = 0; i < 100 && !isReady(); i++) await new Promise((r) => setTimeout(r, 10));
      assert.ok(isReady());
    };
    /** Restaura, fecha a pergunta no meio, abre o Adicionar e escreve; só então o servidor responde. */
    const inTheMiddle = async (response) => {
      let answers;
      app.api.restoreBackup = () => new Promise((ok) => (answers = () => ok(response)));
      app._confirmRestoreBackup({ name: "cronologia.json", date: Date.now() });
      const end = app._form.run();
      assert.equal(app._form.andando, "Restaurando…");
      app._closeSheet();
      await waits(() => !app._sheet);
      app._openForm();
      await waits(() => app._sheet === "form");
      app._setForm({ title: "Aniversário do Beto", notes: "levar o bolo" });
      answers();
      await end;
      assert.deepEqual([app._sheet, app._form.title, app._form.notes], ["form", "Aniversário do Beto", "levar o bolo"]);
    };
    await inTheMiddle({ events: 3, faltou: [] });
    assert.deepEqual(notices, ["Backup restaurado. 3 compromissos voltaram aos calendários"]);
    app._leaveDiscard();
    await waits(() => !app._sheet);
    await inTheMiddle({ events: 3, faltou: [{ nome: "Casa", eventos: 1, motivo: "recusou", quais: ["Pia"] }] });
    assert.equal(notices.at(-1), "Backup restaurado. Nem tudo voltou: feche esta janela para ver.");
    app.updated(new Map());
    await new Promise((r) => setTimeout(r, 500));
    assert.equal(app._sheet, "form");
    app._leaveDiscard();
    await waits(() => !app._sheet);
    app.updated(new Map()); // a tela sem a janela
    await waits(() => app._sheet === "faltou");
    assert.match(render(app._renderWasMissing()).html, /Casa · 1 compromisso/);
  });

  it("o Placar compacto dos blocos do CorrerIA com o respiro de baixo igual ao de cima", () => {
    assert.match(CAL, /\.now-board\.is-compact \.ranking \{ gap: 6px; padding-bottom: 16px;/);
  });
});
