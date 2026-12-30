// CronologIA, as telas: os três exemplos da lista vazia das Rotinas, o Outro dia da conta do GerencIA, o backup oferecido na instalação nova, a
// chave Criar backup sozinho, a Ordem dos cartões do Relatório e o arrastar que rola a janela. A casa é inventada.
import { registerHooks } from "node:module";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
registerHooks({ load: (url, ctx, next) => (url.endsWith(".woff2") ? { format: "module", source: `export default ${JSON.stringify(url)};`, shortCircuit: true } : next(url, ctx)) });
globalThis.__APP_VERSION__ = "0.0.0";
const defs = {};
globalThis.customElements = { define: (n, c) => (defs[n] = c), get: (n) => defs[n] };
globalThis.location = new URL("http://localhost:8099/");
globalThis.localStorage = { getItem: () => null, setItem() {}, removeItem() {} };
const { installDom } = await import("../_dom.mjs");
installDom();
for (const name of ["pushState", "replaceState", "back", "forward", "go"]) if (typeof history[name] !== "function") history[name] = () => {};
const { render, text, click, controls, fakeApi, hostOf } = await import("../_lit.mjs");
const { App, NOW, HOME, READING, tick } = await import("./_h_models.mjs");
const { DataMixin } = await import("../../frontend/src/screens/settings/data-panel.js");
const { NoticeDataMixin } = await import("../../frontend/src/shared/data-notice.js");
const { DeletedMixin } = await import("../../frontend/src/screens/settings/deleted.js");
const { BackupsMixin } = await import("../../frontend/src/screens/settings/old-copies.js");
const { html } = await import("../../frontend/vendor/lit-all.min.js");
const { renderCronologiaReport } = await import("../../frontend/src/screens/reports/charts-report.js");
const { renderReportOrder } = await import("../../frontend/src/screens/reports/card-order.js");
const { REPORT_CARDS } = await import("../../rootfs/app/reports/report-texts.js");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const Screen = defs["cronologia-app"];

describe("CR-R45: três exemplos na lista vazia das Rotinas", () => {
  const blank = (extra = {}) => Object.assign(new App({ home: { catalog: [] }, ...extra }), { guardou: 0, _storeOpened() { this.guardou++; } });
  /** Toca num exemplo e devolve o formulário que abriu e o evento que o Salvar criaria. */
  const opens = (name) => {
    const a = blank();
    click(a._renderCatalog(), name);
    assert.equal(a._sheet, "form", name);
    assert.equal(a.guardou, 1, "fechar sem mudar nada não pergunta");
    return { f: a._form, ev: a._kindEvents(a._form)[0] };
  };

  it("o primeiro passo e os três, cada um com a frase que diz o que acontece", () => {
    const v = blank()._renderCatalog();
    assert.match(text(v), /Cadastre a primeira rotina Os exemplos abrem já preenchidos\. Adicionar Tirar o lixo Trocar o filtro Vitamina D/);
    assert.equal(render(v).html.match(/btn primary/g).length, 1, "um botão cheio só");
  });
  it("Tirar o lixo: rotina na segunda, na quarta e na sexta", () => {
    const { f, ev } = opens("Tirar o lixo");
    assert.deepEqual([f.kind, f.title, f.freq, f.byday, f.mode], ["rotina", "Tirar o lixo", "semana", [1, 3, 5], "add"]);
    assert.equal(ev.rrule, "FREQ=WEEKLY;BYDAY=MO,WE,FR");
    assert.ok([1, 3, 5].includes(new Date(`${ev.start}T12:00:00`).getDay()), `começa num dos dias dela (${ev.start})`);
    assert.match(ev.description, /^#rotina/);
  });
  it("Trocar o filtro: manutenção a cada 6 meses; Vitamina D: remédio uma vez por dia", () => {
    const m = opens("Trocar o filtro");
    assert.deepEqual([m.f.kind, m.f.title, m.f.every], ["manutencao", "Trocar o filtro", { n: 6, unit: "meses" }]);
    assert.match(m.ev.description, /^#manutenção[\s\S]*A cada: 6 meses/);
    const r = opens("Vitamina D");
    assert.deepEqual([r.f.kind, r.f.title, r.f.times, r.f.freq], ["remedio", "Vitamina D", ["08:00"], "diario"]);
    assert.equal(r.ev.rrule, "FREQ=DAILY");
  });
  it("um exemplo não muda o outro nem o próximo", () => {
    const a = blank();
    click(a._renderCatalog(), "Tirar o lixo");
    a._form.byday.push(6);
    a._sheet = null;
    click(a._renderCatalog(), "Tirar o lixo");
    assert.deepEqual(a._form.byday, [1, 3, 5]);
  });
  it("nunca numa busca sem resultado, nem com algo cadastrado, nem sem um calendário onde criar", () => {
    const search = blank();
    search._catQ = "nada disso";
    assert.doesNotMatch(text(search._renderCatalog()), /Tirar o lixo/);
    const so = blank({ cals: [{ ...READING, canCreate: false }] });
    const t = text(so._renderCatalog());
    assert.match(t, /Cadastre a primeira rotina Adicionar/);
    assert.doesNotMatch(t, /exemplos|Tirar o lixo/);
  });
});

describe("CR-R47: Outro dia na conta do GerencIA", () => {
  const account = (extra = {}) => ({ id: "gas", descricao: "Gás", valor: 100, vencimento: "2026-11-25", tipo: "conta", categoria: "Casa", pago: false, ...extra });
  const newOne = ({ paga_com_data: paidWithDate = true, app = {}, c = account() } = {}) => {
    const a = new App({ home: { gerencia: { ligado: true, contas: [c], ...(paidWithDate ? { paga_com_data: paidWithDate } : {}) } }, form: { b: { id: c.id } }, app, api: fakeApi({ payBill: null, unpayBill: null }) });
    a._sheet = "bill";
    return a;
  };
  const days = (v) => controls(v).filter((c) => /^\d{1,2}$/.test(c.text));
  const plays = async (a, who) => (await click(a._renderBillSheet(), who), await tick());

  it("abre o mês embaixo; um dia que vem marca o dia de pagar e fecha o mês, com o Desfazer", async () => {
    const a = newOne();
    assert.match(render(a._renderBillSheet()).html, /aria-expanded="false"/);
    assert.equal(days(a._renderBillSheet()).length, 0);
    await plays(a, "Outro dia");
    assert.match(render(a._renderBillSheet()).html, /aria-expanded="true"/);
    assert.ok(days(a._renderBillSheet()).length >= 28, "o mês aberto");
    await plays(a, "24");
    assert.deepEqual(a.prefs.at(-1), { pagar_em: { gas: "2026-11-24" } });
    assert.equal(a.toasts.at(-1), "Gás: pagar terça, 24 de nov");
    assert.equal(a._sheet, "bill", "a janela continua aberta");
    assert.equal(days(a._renderBillSheet()).length, 0, "o mês fechou");
    const v = a._renderBillSheet();
    assert.match(text(v), /Pagar hoje Pagar amanhã Terça, 24 de nov Paguei/, "o botão diz o dia");
    assert.match(render(v).html, /pagar-quando on" aria-pressed="true"/);
    await a.undos.at(-1).run();
    assert.equal(a._app_.pagar_em, null);
    assert.match(text(a._renderBillSheet()), /Pagar amanhã Outro dia Paguei/);
  });
  it("um dia que já passou dá baixa nele, no GerencIA, com o Desfazer", async () => {
    const a = newOne();
    await plays(a, "Outro dia");
    assert.match(text(a._renderBillSheet()), /Se a conta já foi paga, toque no dia do pagamento\./);
    await plays(a, "14");
    assert.deepEqual(a.api.calls, [["payBill", "gas", 0, "2026-11-14"]]);
    assert.equal(a.toasts.at(-1), "Gás: paga sábado, 14 de nov");
    assert.deepEqual([a._sheet, a.prefs], [null, []], "a janela fecha e nenhum dia fica marcado");
    await a.undos.at(-1).run();
    assert.deepEqual(a.api.calls.at(-1), ["unpayBill", "gas"]);
  });
  it("com um GerencIA que não guarda o dia, os que passaram não dão para escolher", async () => {
    const a = newOne({ paga_com_data: false });
    await plays(a, "Outro dia");
    const v = a._renderBillSheet();
    assert.doesNotMatch(text(v), /já passou/);
    assert.match(render(v).html, /disabled[^>]*>\s*(<[^>]+>\s*)*17\b/, "ontem apagado");
    assert.doesNotMatch(render(v).html, /disabled[^>]*>\s*(<span[^>]*>\s*)*19\b/, "amanhã, não");
  });
  it("de novo no mesmo dia tira; e de novo no botão fecha o mês", async () => {
    const a = newOne({ app: { pagar_em: { gas: "2026-11-24" } } });
    const name = "Terça, 24 de nov";
    await plays(a, name);
    assert.ok(a._form.mes, "o mês do dia marcado");
    await plays(a, name);
    assert.equal(a._form.mes, null);
    await plays(a, name);
    await plays(a, "24");
    assert.equal(a._app_.pagar_em, null);
    assert.equal(a.toasts.at(-1), "Gás: sem dia para pagar");
  });
  it("um dia do ano que vem, no botão, sem o ano (cabe numa linha); o calendário vai até um ano na frente", async () => {
    const a = newOne({ app: { pagar_em: { gas: "2027-01-06" } } });
    assert.match(text(a._renderBillSheet()), /Pagar amanhã Quarta, 6 de jan Paguei/);
    a._form = { ...a._form, mes: "2027-11" };
    const { html: h } = render(a._renderBillSheet());
    assert.match(h, /disabled[^>]*>\s*(<[^>]+>\s*)*18\b/, "daqui a um ano, apagado");
    assert.doesNotMatch(h, /disabled[^>]*>\s*(<[^>]+>\s*)*17\b/);
  });
  it("à vista ao abrir: a janela rola até o mês", async () => {
    const a = newOne();
    const scrolled = [];
    a.found = { scrollIntoView: (o) => scrolled.push(o.block) };
    await plays(a, "Outro dia");
    assert.deepEqual([scrolled, a.asked], [["nearest"], ".pagar-mes"]);
  });
  it("a conta paga não tem o Outro dia", () => {
    const a = newOne({ c: account({ pago: true }) });
    assert.doesNotMatch(text(a._renderBillSheet()), /Outro dia/);
  });
});

describe("CR-R46 e CR-R42: o backup na instalação nova e o que se cria sozinho", () => {
  const CARD_ITEM = "Vamos começar Os calendários já têm rotinas do CronologIA. Um backup traz de volta as marcações, os pontos e as configurações. Restaurar um backup Agora não";
  const now = ({ de_antes: fromBefore = "tinha", administra: manages = true } = {}) => {
    const done = [];
    const a = Object.assign(Object.create(Screen.prototype), { _prefs: { app: { de_antes: fromBefore } }, _manages: () => manages, _openBackups: () => done.push("backups"), _saveAppPrefs: (p) => done.push(p) });
    return { a, feitos: done };
  };
  it("o cartão do Agora: Restaurar um backup e o Agora não, que vale para a casa toda", () => {
    const { a, feitos: done } = now();
    const v = a._renderFromBefore();
    assert.equal(text(v), CARD_ITEM);
    click(v, "Restaurar um backup");
    click(v, "Agora não");
    assert.deepEqual(done, ["backups", { de_antes: null }]);
  });
  it("só para quem administra, e só enquanto o servidor pergunta", () => {
    for (const x of [{ administra: false }, { de_antes: "ver" }, { de_antes: null }]) assert.equal(text(now(x).a._renderFromBefore()), "", JSON.stringify(x));
  });
  it("no Agora de verdade, logo embaixo do título, no celular e no computador; e some ao dispensar", async () => {
    for (const width of [390, 1280]) {
      globalThis.innerWidth = width;
      const app = new Screen();
      if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
      app.api = new MockApi();
      await app._start();
      for (let i = 0; i < 200 && !app._ready; i++) await new Promise((r) => setTimeout(r, 10));
      assert.equal(app._ready, true, app._bootError);
      app._path = "";
      assert.doesNotMatch(text(app.render()), /Um backup traz de volta/, "numa casa de sempre, nunca");
      await app._saveAppPrefs({ de_antes: "tinha" });
      const { html: h } = render(app.render());
      const i = h.indexOf("Um backup traz de volta");
      assert.ok(i > 0, `${width} px`);
      assert.ok(i < h.indexOf("now-hero") || h.indexOf("now-hero") < 0, `${width} px: antes dos cartões`);
      await click(app.render(), "Agora não");
      assert.doesNotMatch(text(app.render()), /Um backup traz de volta/);
    }
  });

  const Data = class extends NoticeDataMixin(hostOf(DataMixin, DeletedMixin, BackupsMixin)) {
    _writable() { return [HOME]; }
    _ix() { return {}; }
    _sheetHead(t) { return html`<h3>${t}</h3>`; }
    _go(p) { (this.foi ||= []).push(p); }
  };
  it("a janela dos backups vazia diz onde procurar; na casa de sempre, o Criar backup", () => {
    const d = new Data();
    d._backups = { available: true, backups: [] };
    assert.equal(text(d._renderBackups()), "Backups Nenhum backup. Toque em Criar backup.");
    d._app_.de_antes = "tinha";
    assert.equal(text(d._renderBackups()), "Backups Nenhum backup na pasta share. Se você tem o arquivo, importe. Importar backup");
    click(d._renderBackups(), "Importar backup");
    assert.deepEqual(d.foi, ["/config/dados"]);
  });
  it("Criar backup sozinho: ligado de início; desligar e ligar guardam", async () => {
    const d = new Data();
    d._backups = { available: true, backups: [] };
    const v = d._renderDataPanel();
    assert.match(text(v), /Criar backup sozinho Um por semana\. Ficam os 10 últimos\./);
    const ofKey = () => /Criar backup sozinho[\s\S]*?checked="(\w+)"/.exec(render(d._renderDataPanel()).html)[1];
    assert.equal(ofKey(), "true");
    const { html: h, fns } = render(v);
    const change = fns[Number(/Criar backup sozinho[\s\S]*?data-on-change="(\d+)"/.exec(h)[1])];
    await change({ target: { checked: false } });
    assert.deepEqual([d.prefs.at(-1), ofKey()], [{ backup_auto: false }, "false"]);
    await change({ target: { checked: true } });
    assert.deepEqual([d.prefs.at(-1), ofKey()], [{ backup_auto: null }, "true"]);
  });
  it("com pouco espaço livre, a tela diz que o backup sozinho está parado; com ele desligado, não", () => {
    const STOPPED = "O backup sozinho está parado: há menos de 2 GB livres no Home Assistant. Libere espaço.";
    const says = (withoutSpace, app = {}) => {
      const d = new Data();
      Object.assign(d._app_, app);
      d._backups = { available: true, backups: [], ...(withoutSpace ? { sem_espaco: withoutSpace } : {}) };
      return text(d._renderDataPanel()).includes(STOPPED);
    };
    assert.deepEqual([says(true), says(true, { backup_auto: false }), says(false)], [true, false, false]);
  });
});

describe("a Ordem dos cartões: arrastar até a borda rola a janela (como no ResolvIA 2.185.0)", () => {
  /** A janela com as linhas (c0, c1…, uma embaixo da outra), vista do título (top) ao pé (bottom), que ficam presos. */
  const dialogOf = (tops, top, bottom) => {
    const whole = tops.reduce((n, a) => n + a, 0);
    const dialog = {
      scrollTop: 0,
      clientHeight: bottom - top,
      scrollHeight: Math.max(bottom - top, whole),
      getBoundingClientRect: () => ({ top: top - 60, bottom: bottom + 80 }),
      querySelector: (q) => ({ getBoundingClientRect: () => (/sheet-head/.test(q) ? { bottom: top } : { top: bottom }) }),
    };
    const parent = { querySelectorAll: () => rows };
    const rows = tops.map((height, k) => ({
      dataset: { card: `c${k}` },
      style: {},
      parentElement: parent,
      closest: () => dialog,
      classList: { add() {}, remove() {} },
      getBoundingClientRect: () => ({ top: top + tops.slice(0, k).reduce((n, a) => n + a, 0) - dialog.scrollTop, height }),
    }));
    return { janela: dialog, linhas: rows };
  };
  /** Os quadros da tela, à mão (o Node não tem): roda(n) faz n; espera() diz se há um pedido. */
  const boards = (t) => {
    const before = [globalThis.requestAnimationFrame, globalThis.cancelAnimationFrame];
    let nxt = null;
    globalThis.requestAnimationFrame = (f) => ((nxt = f), 1);
    globalThis.cancelAnimationFrame = () => (nxt = null);
    t.after(() => ([globalThis.requestAnimationFrame, globalThis.cancelAnimationFrame] = before));
    const runs = (n) => {
      for (let f = nxt; n-- > 0 && f; f = nxt) {
        nxt = null;
        f();
      }
    };
    return { roda: runs, espera: () => !!nxt };
  };
  /** Segura a alça da linha; solta() acaba o gesto (o pointerup). soltos: o que foi solto e no lugar de quem. */
  const grab = (row, clientY, loose) => {
    const on = {};
    const handle = { closest: () => row, setPointerCapture() {}, addEventListener: (n, f) => (on[n] = f), removeEventListener: (n) => delete on[n] };
    Screen.prototype._cardDragStart.call({}, { button: 0, preventDefault() {}, currentTarget: handle, clientY, pointerId: 1 }, (id, no) => loose.push([id, no]));
    return { leva: (y) => on.pointermove({ clientY: y }), solta: () => on.pointerup() };
  };

  it("a última linha chega ao alto num gesto só; pegar a que já está na borda não rola nada", (t) => {
    const q = boards(t);
    const loose = [];
    // 12 linhas de 40 px numa janela que mostra 260 px delas, do título (em 160) ao pé (em 420)
    const { janela: dialog, linhas: rows } = dialogOf(Array(12).fill(40), 160, 420);
    dialog.scrollTop = 220; // no fim
    let g = grab(rows[11], 400, loose);
    q.roda(3);
    assert.deepEqual([dialog.scrollTop, rows[11].style.transform], [220, undefined], "encostada no pé, parada");
    g.leva(300);
    q.roda(3);
    assert.equal(dialog.scrollTop, 220, "no meio, nada rola");
    g.leva(190);
    q.roda(1);
    assert.deepEqual([dialog.scrollTop, rows[11].style.transform], [217, "translateY(-213px)"], "18 px dentro da borda: 3 por quadro, e a linha embaixo do dedo");
    g.leva(100);
    q.roda(1);
    assert.equal(dialog.scrollTop, 207, "em cima do título: no máximo 10");
    q.roda(40);
    assert.equal(dialog.scrollTop, 0);
    g.solta();
    assert.deepEqual([loose, q.espera()], [[["c11", "c0"]], false], "solta no alto, e a janela para");
    // para baixo, em cima dos botões do pé: até o fim de antes (a linha que passa do pé faria a janela crescer)
    g = grab(rows[0], 180, loose);
    g.leva(460);
    dialog.scrollHeight += 60;
    q.roda(60);
    assert.equal(dialog.scrollTop, 220);
    g.solta();
    assert.deepEqual(loose.at(-1), ["c0", "c11"]);
  });
  it("os outros abrem o espaço da altura da linha levada, não o do vizinho", (t) => {
    boards(t);
    const loose = [];
    const { linhas: rows } = dialogOf([40, 64, 40, 64], 0, 208);
    const g = grab(rows[3], 176, loose);
    g.leva(10);
    assert.deepEqual(rows.slice(0, 3).map((l) => l.style.transform), Array(3).fill("translateY(64px)"));
    g.solta();
    assert.deepEqual(loose, [["c3", "c0"]]);
  });
});

describe("a Ordem dos cartões do Relatório", () => {
  const ic = (n) => html`<i data-ic=${n}></i>`;
  const st = (extra = {}) => ({
    periodo: { startYmd: "2026-12-01", startBr: "01/12/2026", endBr: "31/12/2026", dias: 31, semana: 1 },
    notas: [],
    resumo: { total: 3, mediaDia: 0.1, eventos: 1, eventosRealizados: 1, eventosPct: 100, rotinasTotal: 1, rotinasFeitas: 1, rotinasPct: 100, remediosTotal: 1, remediosTomados: 1, remediosPct: 100, pontosTotal: 0 },
    remedios: [{ nome: "Lecitina", quem: "Ana", dose: "", horarios: ["08:00"], tomadas: 1, previstas: 1, pct: 100 }],
    rotinas: [{ nome: "Regar as plantas", tipo: "rotina", quem: "Ana", comodos: [], feitas: 1, previstas: 1, pct: 100 }],
    compromissos: [{ nome: "Aula de inglês", calendario: "Casa", local: "", quando: "05/12 · 10:00", realizados: 1, total: 1, pct: 100 }],
    compromissosTotal: 1,
    pontos: [],
    ...extra,
  });
  const home = (app = {}, data = st()) => {
    const h = {
      abriu: [], salvou: [], _app_: app, _now: NOW.getTime(), _desk: true, _relData: data, _cals: () => [], _scoreOn: () => false, _loadReportChart() {}, requestUpdate() {},
      _secHead: (i, t, sub = "") => html`<h2>${t}</h2><p>${sub}</p>`, _renderHead: (t) => html`<h1>${t}</h1>`, _sheetHead: (t) => html`<h3>${t}</h3>`,
      _app: (k, d) => h._app_[k] ?? d, _openSheet: (n) => h.abriu.push(n), _saveAppPrefs: (p) => (h.salvou.push(p), Object.assign(h._app_, p)),
      renderRoot: { querySelector: () => null, querySelectorAll: () => [] },
    };
    return h;
  };
  const times = (v) => ["cr-resumo", "cr-eventos", "cr-rotinas", "cr-remedios"].map((id) => [id, render(v).html.indexOf(`id="${id}"`)]).filter(([, i]) => i >= 0).sort((a, b) => a[1] - b[1]).map(([id]) => id);

  it("na ordem de sempre, com o botão no fim, que abre a janela", () => {
    const h = home();
    const v = renderCronologiaReport(h, ic);
    assert.deepEqual(times(v), ["cr-resumo", "cr-eventos", "cr-rotinas", "cr-remedios"]);
    click(v, "Ordem dos cartões");
    assert.deepEqual(h.abriu, ["relatorio"]);
  });
  it("na ordem da pessoa, sem os escondidos", () => {
    const v = renderCronologiaReport(home({ relatorio_ordem: ["remedios", "resumo"], relatorio_ocultos: ["rotinas"] }), ic);
    assert.deepEqual(times(v), ["cr-remedios", "cr-resumo", "cr-eventos"]);
  });
  it("com o Resumo escondido, a nota do período fica no alto; com tudo escondido, a tela diz onde mostrar", () => {
    const note = "Remédios não respondeu.";
    const v = renderCronologiaReport(home({ relatorio_ocultos: ["resumo"] }, st({ notas: [note] })), ic);
    const { html: h } = render(v);
    assert.ok(h.indexOf(note) > 0 && h.indexOf(note) < h.indexOf('id="cr-eventos"'));
    const allItems = REPORT_CARDS.map((c) => c.id);
    const t = text(renderCronologiaReport(home({ relatorio_ocultos: allItems }), ic));
    assert.match(t, /Todos os cartões estão escondidos\. Mostre algum em Ordem dos cartões\./);
    assert.match(t, /Ordem dos cartões$/);
  });
  it("a janela: os nove, a chave Mostrar guarda o escondido, e a ordem de sempre volta", () => {
    const h = home({ relatorio_ordem: ["remedios"] });
    const v = renderReportOrder(h, ic);
    const t = text(v);
    assert.match(t, /A ordem do Relatório e do PDF e quais cartões aparecem, para todos da casa\./);
    for (const c of REPORT_CARDS) assert.ok(t.includes(c.titulo), c.titulo);
    assert.ok(t.indexOf("Remédios") < t.indexOf("Resumo"), "na ordem guardada");
    const keys = controls(v).filter((c) => c.on.change);
    assert.equal(keys.length, REPORT_CARDS.length);
    keys[1].on.change({ target: { checked: false } });
    assert.deepEqual(h.salvou.at(-1), { relatorio_ocultos: ["resumo"] });
    keys[1].on.change({ target: { checked: true } });
    assert.deepEqual(h.salvou.at(-1), { relatorio_ocultos: null });
    click(v, "Voltar à ordem de sempre");
    assert.deepEqual(h.salvou.at(-1), { relatorio_ordem: null });
  });
});
