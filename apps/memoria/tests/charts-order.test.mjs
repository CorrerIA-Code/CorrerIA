// MemorIA: a ordem dos cartões dos Gráficos e quais aparecem, nos ajustes do app (charts_order, charts_hidden). Saiu de Configurações › Opções e foi
// para o botão Ordem dos cartões no fim dos Gráficos, numa janela como a do Agora do ResolvIA. Uma casa inventada (Ana e Beto).
import { after, before, describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "./_source.mjs";
import os from "node:os";
import path from "node:path";
import { render, fire } from "./_lit.mjs"; // antes do lit: o _lit.mjs põe o HTMLElement de mentira
import { html } from "../frontend/vendor/lit-all.min.js";
import { CHART_CARDS, chartsSortOrder, renderChartsOrder, renderMemoryCharts, chartsStyles } from "../frontend/src/screens/charts.js";
import { dragCard } from "../frontend/src/shared/card-order.js";
import { Store, normalize, listIdList } from "../rootfs/app/data/store.js";
import { ICONS } from "../frontend/src/helpers/icons.js";
import { moveCard } from "../frontend/src/shared/card-order.js";

const ALL = CHART_CARDS.map((c) => c.id);
const icon = (n) => html`<i data-ic=${n}></i>`;
const host = (app = {}, extra = {}) => {
  const h = {
    saved: [],
    _data: {
      blocks: [{ id: "b1", name: "Receitas", color: "rosa", periods: [], times: [], created: 1, updated: 1 }],
      pages: [{ id: "p1", block: "b1", text: "Bolo", times: [], order: 0, created: new Date(2026, 11, 14, 9, 0).getTime(), updated: new Date(2026, 11, 14, 9, 0).getTime() }],
      app: { ...app },
    },
    _now: new Date(2026, 11, 15, 10, 0).getTime(),
    _app(k, d) {
      const v = this._data.app[k];
      return v === undefined ? d : v;
    },
    _ownersOn() {
      return this._data.app.owners_off !== true;
    },
    _saveSettings(c) {
      this.saved.push(c);
      Object.assign(this._data.app, c.app);
    },
    _secHead: (ic, t, lead) => html`<h2>${t}</h2>${lead ? html`<p>${lead}</p>` : ""}`,
    _sheetHead: (t, back, ic) => html`<h3 data-ic=${ic}>${t}</h3>`,
    _openSheet(name) {
      this.opened = name;
    },
    // O Filtros de Blocos e de Folhas (os de verdade, no charts-report.test.mjs)
    _me: () => "",
    _personColor: () => "",
    _haptic() {},
    _renderFilters: (id, key, val, body) => html`<div class="filters">${body}</div>`,
    _whoField: (options) => options.map(([, name, ic]) => html`<button class="pick">${icon(ic)}${name}</button>`),
    _renderArchivedToggle: () => html`<button class="pick">Incluir arquivados</button>`,
    _switch: (on, label, ev) => html`<input type="checkbox" aria-label=${label} .checked=${on} @change=${ev} />`,
    _renderHead: (t) => html`<h1>${t}</h1>`,
    _sideOn: () => false,
    _dataFailedToOpen: () => false,
    _openPage() {},
    _setArchived() {},
    requestUpdate() {},
    ...extra,
  };
  return h;
};
const rows = (h) => [...render(renderChartsOrder(h, icon)).html.matchAll(/data-card="([^"]+)"/g)].map((m) => m[1]);
const panels = (h) => [...render(renderMemoryCharts(h, icon)).html.matchAll(/class="panel(?: chart-full)?" id="mg-([a-z]+)"/g)].map((m) => m[1]);

describe("1.110.0 Gráficos: a ordem dos cartões", () => {
  it("sem nada guardado: a ordem de sempre (o Resumo, depois os gráficos)", () => {
    assert.deepEqual(chartsSortOrder(null), ALL);
    assert.deepEqual(ALL, ["resumo", "parados", "habito", "checklists", "ritmo", "pessoas"]);
  });
  it("a guardada primeiro; um id que não existe mais sai; repetido, só a primeira vez; um novo, no fim", () => {
    assert.deepEqual(chartsSortOrder(["ritmo", "sumiu", "ritmo", "resumo"]), ["ritmo", "resumo", "parados", "habito", "checklists", "pessoas"]);
    assert.deepEqual(chartsSortOrder("ritmo"), ALL);
    assert.deepEqual(chartsSortOrder(["b", "a"], ["a", "b", "novo"]), ["b", "a", "novo"]);
  });
  it("moverGrafico: o solto vai para o lugar do outro", () => {
    assert.deepEqual(moveCard(["a", "b", "c"], "c", "a"), ["c", "a", "b"]);
    assert.deepEqual(moveCard(["a", "b", "c"], "a", "b"), ["b", "a", "c"]);
    assert.deepEqual(moveCard(["a", "b"], "a", "a"), ["a", "b"]);
    assert.deepEqual(moveCard(["a", "b"], "x", "a"), ["a", "b"]);
  });
});

describe("1.110.0 os Gráficos seguem a ordem e os escondidos", () => {
  it("sem ajuste: a ordem de sempre", () => {
    assert.deepEqual(panels(host()), ALL);
  });
  it("na ordem guardada, sem os escondidos", () => {
    assert.deepEqual(panels(host({ charts_order: ["ritmo", "parados"], charts_hidden: ["resumo", "habito"] })), ["ritmo", "parados", "checklists", "pessoas"]);
  });
  it("sem o Controle por pessoa, o Quem escreve não aparece (nem na ordem guardada)", () => {
    assert.deepEqual(panels(host({ owners_off: true, charts_order: ["pessoas", "resumo"] })), ["resumo", "parados", "habito", "checklists", "ritmo"]);
  });
  it("todos escondidos: a grade vazia, sem erro", () => {
    assert.deepEqual(panels(host({ charts_hidden: ALL })), []);
  });
});

describe("1.110.2 Gráficos › Ordem dos cartões (o botão no fim da aba, a janela do Agora do ResolvIA)", () => {
  it("o botão Ordem dos cartões no fim dos Gráficos; ele abre a janela", () => {
    const h = host();
    const t = render(renderMemoryCharts(h, icon)).html;
    assert.match(t, /<button type="button" class="now-order"[^>]*>.*Ordem dos cartões<\/button>\s*<\/section>/s);
    assert.ok(t.lastIndexOf("chart-grid") < t.indexOf("now-order"), "depois dos cartões");
    fire(renderMemoryCharts(h, icon), "Ordem dos cartões");
    assert.equal(h.opened, "graficos");
    // Todos escondidos: a frase diz onde mostrar (ficava só o botão), e o botão fica
    assert.match(render(renderMemoryCharts(host({ charts_hidden: ALL }), icon)).html, /<p class="chart-empty">Todos os cartões estão escondidos\. Mostre algum em Ordem dos cartões\.<\/p>[\s\S]*Ordem dos cartões<\/button>/);
  });
  it("a janela: o título, a frase, uma linha por cartão com a alça e a chave Mostrar, sem Subir e Descer", () => {
    const h = render(renderChartsOrder(host(), icon)).html;
    assert.match(h, /<h3 data-ic="sliders-horizontal">Ordem dos cartões<\/h3>/);
    assert.match(h, /<p class="sheet-note top">A ordem dos Gráficos e quais cartões aparecem, para todos da casa\.<\/p>/);
    assert.match(h, /<ol class="now-cards">/);
    assert.deepEqual(rows(host()), ALL);
    assert.match(h, /aria-label="Arrastar Blocos parados" title="Arrastar para mudar a ordem"/);
    assert.match(h, /aria-label="Mostrar Ritmo de escrita"/);
    assert.ok(!/Subir|Descer/.test(h));
    assert.match(h, /<i data-ic="grip-vertical"><\/i>/);
    for (const n of new Set([...fs.readFileSync(new URL("../frontend/src/screens/charts.js", import.meta.url), "utf8").matchAll(/icon\("([a-z0-9-]+)"/g)].map((m) => m[1])))
      assert.ok(ICONS[n], `o ícone ${n} existe (a alça ficava sem o desenho em 1.110.0)`);
    // Sempre; na ordem de sempre, desativado
    assert.match(h, /<div class="sheet-actions"><button type="button" class="btn outline" disabled/, "na ordem de sempre, o Voltar desativado; 1.129.1: no pé da janela");
  });
  it("sem o Controle por pessoa, sem a linha do Quem escreve", () => {
    assert.deepEqual(rows(host({ owners_off: true })), ["resumo", "parados", "habito", "checklists", "ritmo"]);
  });
  it("o escondido aparece apagado (.off), com a chave desligada", () => {
    const h = render(renderChartsOrder(host({ charts_hidden: ["habito"] }), icon)).html;
    assert.match(h, /class="row nc-row off" data-card="habito"/);
    assert.match(h, /aria-label="Mostrar Hábito de escrita" checked="false"/);
  });
  it("a chave Mostrar: desligar guarda o escondido; ligar de novo tira (sem nenhum, apaga o ajuste)", () => {
    const h = host();
    fire(renderChartsOrder(h, icon), "Mostrar Hábito de escrita", "change", { target: { checked: false } });
    assert.deepEqual(h.saved.at(-1), { app: { charts_hidden: ["habito"] } });
    fire(renderChartsOrder(h, icon), "Mostrar Ritmo de escrita", "change", { target: { checked: false } });
    assert.deepEqual(h.saved.at(-1), { app: { charts_hidden: ["habito", "ritmo"] } });
    fire(renderChartsOrder(h, icon), "Mostrar Hábito de escrita", "change", { target: { checked: true } });
    fire(renderChartsOrder(h, icon), "Mostrar Ritmo de escrita", "change", { target: { checked: true } });
    assert.deepEqual(h.saved.at(-1), { app: { charts_hidden: null } });
  });
  it("com uma ordem própria (a guardada em Opções vale igual): o Voltar à ordem de sempre apaga a ordem", () => {
    const h = host({ charts_order: ["ritmo"] });
    assert.deepEqual(rows(h).slice(0, 2), ["ritmo", "resumo"]);
    assert.match(render(renderChartsOrder(h, icon)).html, /<button type="button" class="btn outline"\s+data-on-click/, "com uma ordem própria, ativo");
    fire(renderChartsOrder(h, icon), "Voltar à ordem de sempre");
    assert.deepEqual(h.saved.at(-1), { app: { charts_order: null } });
  });
  it("o estilo do botão, da lista e do arrastar (os nomes do ResolvIA e do CronologIA); saiu de Configurações › Opções", () => {
    const css = `${fs.readFileSync(new URL("../frontend/src/styles/styles.js", import.meta.url), "utf8")}${chartsStyles.cssText}`.replace(/\s+/g, " ");
    assert.match(css, /\.now-order \{[^}]*min-height: 50px;/);
    assert.doesNotMatch(css, /now-reset/, "1.129.1: o Voltar à ordem de sempre é um botão do pé, como o Salvar");
    assert.match(css, /\.now-cards \{ list-style: none;/);
    assert.match(css, /\.now-cards \.nc-row\.dragging \{/);
    assert.doesNotMatch(css, /g-ordem/);
    const app = fs.readFileSync(new URL("../frontend/src/core/memoria-app.js", import.meta.url), "utf8");
    assert.doesNotMatch(app, /\$\{renderChartsOrder\(this, icon\)\}/);
    assert.match(app, /this\._sheet === "graficos"\) body = renderChartsOrder\(this, icon\)/);
  });
});

describe("1.110.0 arrastar pela alça", () => {
  // os quadros da tela, à mão (o Node não tem): roda(n) roda n deles; espera() diz se há um esperando
  const earlier = [globalThis.requestAnimationFrame, globalThis.cancelAnimationFrame];
  let nxt = null;
  const waits = () => !!nxt;
  const runs = (n) => {
    for (let i = 0; i < n && nxt; i++) {
      const f = nxt;
      nxt = null;
      f();
    }
  };
  before(() => {
    globalThis.requestAnimationFrame = (f) => ((nxt = f), 1);
    globalThis.cancelAnimationFrame = () => (nxt = null);
  });
  after(() => ([globalThis.requestAnimationFrame, globalThis.cancelAnimationFrame] = earlier));
  // uma lista de mentira: 4 linhas de 50 px (ou os altos), uma embaixo da outra, numa janela vista de topo (o título) a fundo (o pé)
  const itemList = ({ ids = ["resumo", "parados", "habito", "ritmo"], altos: tops = ids.map(() => 50), topo: top = 0, fundo: background = tops.reduce((n, a) => n + a, 0) } = {}) => {
    const sheet = {
      scrollTop: 0,
      clientHeight: background - top,
      scrollHeight: Math.max(background - top, tops.reduce((n, a) => n + a, 0)),
      getBoundingClientRect: () => ({ top: top - 60, bottom: background + 80 }),
      querySelector: (q) => ({ getBoundingClientRect: () => (/sheet-head/.test(q) ? { bottom: top } : { top: background }) }),
    };
    const rows = ids.map((id, i) => {
      const cls = new Set();
      return {
        dataset: { card: id },
        style: {},
        closest: () => sheet,
        classList: { add: (...c) => c.forEach((x) => cls.add(x)), remove: (...c) => c.forEach((x) => cls.delete(x)), has: (c) => cls.has(c) },
        getBoundingClientRect: () => ({ top: top + tops.slice(0, i).reduce((n, a) => n + a, 0) - sheet.scrollTop, height: tops[i] }),
      };
    });
    const parent = { querySelectorAll: () => rows };
    rows.forEach((r) => (r.parentElement = parent));
    const on = {};
    const handle = (r) => ({
      closest: () => r,
      setPointerCapture() {},
      addEventListener: (t, f) => (on[t] = f),
      removeEventListener: (t) => delete on[t],
    });
    return { rows, on, alca: handle, sheet };
  };
  it("a linha do Ritmo levada ao alto: solta no lugar do Resumo", () => {
    const { rows, on, alca: handle } = itemList();
    const got = [];
    dragCard({ button: 0, preventDefault() {}, currentTarget: handle(rows[3]), clientY: 175, pointerId: 1 }, (id, to) => got.push([id, to]));
    assert.ok(rows[3].classList.has("dragging") && rows[0].classList.has("shifting"));
    on.pointermove({ clientY: 10 });
    assert.equal(rows[3].style.transform, "translateY(-165px)");
    assert.equal(rows[0].style.transform, "translateY(50px)", "as de cima descem para abrir espaço");
    on.pointerup();
    assert.deepEqual(got, [["ritmo", "resumo"]]);
    assert.equal(rows[3].style.transform, "");
    assert.ok(!rows[3].classList.has("dragging"));
  });
  it("para baixo, e solta no mesmo lugar: nada", () => {
    const { rows, on, alca: handle } = itemList();
    const got = [];
    dragCard({ button: 0, preventDefault() {}, currentTarget: handle(rows[0]), clientY: 25, pointerId: 1 }, (id, to) => got.push([id, to]));
    on.pointermove({ clientY: 130 });
    assert.equal(rows[1].style.transform, "translateY(-50px)", "as de baixo sobem");
    on.pointermove({ clientY: 30 });
    on.pointercancel();
    assert.deepEqual(got, []);
  });
  it("1.129.3: perto do título ou do pé, a janela rola sozinha: a última linha chega ao alto num gesto só", () => {
    const got = [];
    const grab = (l, i, clientY) => dragCard({ button: 0, preventDefault() {}, currentTarget: l.alca(l.rows[i]), clientY, pointerId: 1 }, (id, to) => got.push([id, to]));
    // 12 linhas de 40 px numa janela que mostra 260 px delas, do título (em 160) ao pé (em 420)
    const l = itemList({ ids: [...Array(12).keys()].map((k) => `c${k}`), altos: Array(12).fill(40), topo: 160, fundo: 420 });
    l.sheet.scrollTop = 220; // no fim
    grab(l, 11, 400);
    runs(3);
    assert.deepEqual([l.sheet.scrollTop, l.rows[11].style.transform], [220, undefined], "pegar a que já está na borda não rola");
    l.on.pointermove({ clientY: 300 });
    runs(3);
    assert.equal(l.sheet.scrollTop, 220, "no meio, nada rola");
    l.on.pointermove({ clientY: 190 }); // 18 px para dentro da borda: 3 px por vez, e a linha continua embaixo do dedo
    runs(1);
    assert.deepEqual([l.sheet.scrollTop, l.rows[11].style.transform], [217, "translateY(-213px)"]);
    l.on.pointermove({ clientY: 100 }); // em cima do título: no máximo 10 px por vez
    runs(1);
    assert.equal(l.sheet.scrollTop, 207);
    runs(40);
    assert.equal(l.sheet.scrollTop, 0, "até o começo");
    l.on.pointerup();
    assert.deepEqual([got, waits()], [[["c11", "c0"]], false], "solta no alto, e a janela para");
    // para baixo, em cima do pé: até o fim, sem a janela crescer
    grab(l, 0, 180);
    l.on.pointermove({ clientY: 460 });
    l.sheet.scrollHeight += 60;
    runs(60);
    assert.equal(l.sheet.scrollTop, 220);
    l.on.pointercancel();
    assert.deepEqual([got.at(-1), waits()], [["c0", "c11"], false]);
    // linhas de alturas diferentes (um nome em duas linhas): as outras abrem o espaço da que é levada
    const m = itemList({ altos: [40, 64, 40, 64] });
    grab(m, 3, 176);
    m.on.pointermove({ clientY: 10 });
    assert.deepEqual(m.rows.slice(0, 3).map((r) => r.style.transform), Array(3).fill("translateY(64px)"));
    m.on.pointerup();
    assert.deepEqual(got.at(-1), ["ritmo", "resumo"]);
  });
  it("o botão do meio ou o da direita não arrastam", () => {
    const { rows, alca: handle } = itemList();
    dragCard({ button: 2, preventDefault() {}, currentTarget: handle(rows[0]) }, () => assert.fail("arrastou"));
    assert.ok(!rows[0].classList.has("dragging"));
  });
});

describe("1.110.0 o servidor guarda a ordem e os escondidos", () => {
  it("listaIds: só ids curtos, sem repetir; vazia ou inválida, nada", () => {
    assert.deepEqual(listIdList(["ritmo", "ritmo", "Resumo", 3, "x-1"]), ["ritmo", "x-1"]);
    assert.equal(listIdList([]), undefined);
    assert.equal(listIdList("ritmo"), undefined);
  });
  it("salvar, apagar com null, e um backup importado leva a ordem junto", () => {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), "me-graf-"));
    const store = new Store(dir, { info() {}, warn() {}, error() {} });
    store.saveSettings({ app: { charts_order: ["ritmo", "resumo"], charts_hidden: ["habito"] } });
    assert.deepEqual(store.data.app.charts_order, ["ritmo", "resumo"]);
    assert.deepEqual(store.data.app.charts_hidden, ["habito"]);
    const back = normalize(JSON.parse(JSON.stringify(store.data)));
    assert.deepEqual(back.app.charts_order, ["ritmo", "resumo"]);
    assert.deepEqual(back.app.charts_hidden, ["habito"]);
    store.saveSettings({ app: { charts_order: null, charts_hidden: [] } });
    assert.equal(store.data.app.charts_order, undefined);
    assert.equal(store.data.app.charts_hidden, undefined);
    if (store.timer) clearTimeout(store.timer);
    fs.rmSync(dir, { recursive: true, force: true });
  });
});

describe("1.110.5 o filtro de pessoa com o ícone", () => {
  it("o Todos, o Da casa e cada pessoa têm o ícone antes do nome", () => {
    const h = host();
    h._data.blocks = [
      { id: "b1", name: "Receitas", color: "rosa", owner: "Ana", periods: [], times: [], created: 1, updated: 1 },
      { id: "b2", name: "Treino", color: "azul", owner: "Beto", periods: [], times: [], created: 1, updated: 1 },
    ];
    const t = render(renderMemoryCharts(h, icon)).html;
    const chips = [...t.matchAll(/<button class="pick">([\s\S]*?)<\/button>/g)].map((m) => m[1].split(/<!--[^>]*-->/).join("").trim());
    // Na ordem de Blocos e de Folhas, com o Todos no fim
    assert.deepEqual(chips, ['<i data-ic="user-round"></i>Ana', '<i data-ic="user-round"></i>Beto', '<i data-ic="house"></i>Da casa', '<i data-ic="users"></i>Todos']);
    for (const n of ["users", "house", "user-round"]) assert.ok(ICONS[n], n);
  });
});
