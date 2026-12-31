// CronologIA 1.219.0, o Outro em toda escolha de tempo: o botão, a linha com o número e a unidade, o que grava na hora (o placar, o Avisar de novo),
// as datas de um período, o Repete do compromisso e o período do Exportar. Tudo inventado.
import { registerHooks } from "node:module";
import { describe, it, mock, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";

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
const { render, click, fire, controls, text } = await import("../_lit.mjs");
const { nothing } = await import("../../frontend/vendor/lit-all.min.js");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const { toEvent } = await import("../../frontend/src/core/events.js");
const { ICONS } = await import("../../frontend/src/helpers/icons.js");
const { howMuch, isValid, band, otherButton, otherRow, otherRightThen, otherCloses, otherExits, untilOf, datesText, datesLine } = await import("../../frontend/src/screens/now/other-number.js");
const waits = (ms) => new Promise((r) => setTimeout(r, ms));

const NUMBER = "De quanto em quanto tempo";
const writesText = (view, value, label = NUMBER) => fire(view, label, "input", { target: { value } });
const leaves = (view, label = NUMBER) => fire(view, label, "change");
/** Os botões marcados, pelo texto. */
const markedItems = (view) => controls(view).filter((c) => /aria-(checked|pressed)="true"/.test(c.attrs)).map((c) => c.text);

describe("o Outro: o número e a unidade", () => {
  it("quanto: uma e várias; com o número apagado, as reticências", () => {
    assert.deepEqual(
      [{ n: 10, unit: "dias" }, { n: 1, unit: "meses" }, { n: "1", unit: "horas" }, { n: 0, unit: "minutos" }, { n: "", unit: "dias" }].map(howMuch),
      ["10 dias", "1 mês", "1 hora", "0 minutos", "… dias"],
    );
  });

  it("vale: um número inteiro, dentro da faixa da unidade", () => {
    const max = { dias: 365, semanas: 52 };
    for (const [n, unit, yes] of [[1, "dias", true], ["365", "dias", true], [366, "dias", false], [0, "dias", false], ["", "dias", false], ["1.5", "dias", false], [-2, "dias", false], ["52", "semanas", true], [53, "semanas", false], [3, "meses", false]])
      assert.equal(isValid({ n, unit }, max), yes, `${n} ${unit}`);
    assert.equal(isValid({ n: 3, unit: "dias" }, max, 5), false, "o mínimo");
    assert.equal(band({ n: "", unit: "dias" }, max), "De 1 a 365 dias");
    assert.equal(band({ n: "", unit: "semanas" }, max, 2), "De 2 a 52 semanas");
  });

  it("o botão: o lápis e «Outro»; marcado, leva o escolhido, que o campo fechado mostra no lugar de «Outro»", () => {
    let didOpen = 0;
    const bar = otherButton({ seg: true, on: true, dito: "10 dias", abre: () => didOpen++ });
    assert.match(render(bar).html, /^<button type="button" class="on" role="radio" aria-checked="true" data-valor="10 dias"/);
    click(bar, "Outro");
    assert.equal(didOpen, 1);
    const pick = render(otherButton({ on: false, dito: "10 dias", abre() {} })).html;
    assert.match(pick, /^<button type="button" class="pick " aria-pressed="false" data-valor=""/, "solto, sem o valor");
    assert.match(pick, /<svg class="i "[\s\S]*<span>Outro<\/span>/);
    assert.match(render(otherButton({ on: true, abre() {} })).html, /class="pick on" aria-pressed="true" data-valor=""/, "marcado, com o número pela metade");
  });

  it("a linha: «A cada [10] dias semanas meses»; o número só com algarismos, e a mudança chega inteira", () => {
    const seenItems = [];
    const row = (e, o = {}) => otherRow({ e, max: { dias: 365, semanas: 52, meses: 24 }, antes: "A cada", rotulo: NUMBER, muda: (x) => seenItems.push(x), ...o });
    const v = row({ n: 10, unit: "dias" });
    assert.equal(text(v), "A cada dias semanas meses");
    const h = render(v).html;
    assert.match(h, /^<div class="time-row other-row" data-do-outro>/);
    assert.match(h, /inputmode="numeric" maxlength="3" class="num-input" aria-label="De quanto em quanto tempo" aria-invalid="false" value="10"/);
    assert.doesNotMatch(h, /type="number"|other-strip/);
    assert.deepEqual(markedItems(v), ["dias"]);
    writesText(v, "1a2");
    click(v, "semanas");
    assert.deepEqual(seenItems, [{ n: "12", unit: "dias" }, { n: 10, unit: "semanas" }]);
    leaves(v); // sem o que gravar ao sair: nada
    const outside = row({ n: 60, unit: "semanas" });
    assert.equal(text(outside), "A cada dias semanas meses De 1 a 52 semanas.");
    assert.match(render(outside).html, /aria-invalid="true"[\s\S]*class="field-hint other-strip" role="status"/);
  });

  it("com uma unidade só, ela é o texto ao lado do número", () => {
    const row = (n, o) => text(otherRow({ e: { n, unit: "dias" }, max: { dias: 365 }, rotulo: "Dias antes da data", muda() {}, ...o }));
    assert.equal(row(45, { depois: "antes" }), "dias antes");
    assert.equal(row(1, { depois: "antes" }), "dia antes");
    assert.equal(row(3, { antes: "Depois de" }), "Depois de dias");
  });

  it("os minutos e as horas com o relógio; os dias em diante com o calendário", () => {
    const drawn = (max) => [...render(otherRow({ e: { n: 1, unit: Object.keys(max)[0] }, max, rotulo: "x", muda() {} })).html.matchAll(/<svg[^>]*>(.*?)<\/svg>/gs)].map((m) => m[1]);
    assert.deepEqual([drawn({ minutos: 720, horas: 12 }), drawn({ dias: 365, semanas: 52 })], [[ICONS.clock, ICONS.clock], [ICONS.calendar, ICONS.calendar]], "um ícone em cada unidade");
  });
});

describe("o Outro que grava na hora (as configurações)", () => {
  beforeEach(() => mock.timers.enable({ apis: ["setTimeout"] }));
  afterEach(() => mock.timers.reset());

  /** Uma tela com um Outro: o que ela gravou, e v() como ela está. */
  const screen = (o = {}) => {
    const host = { gravou: [], pintou: 0, requestUpdate: () => host.pintou++ };
    const v = (now = {}) =>
      otherRightThen(host, "placar", { seg: true, pronta: true, atual: { n: 7, unit: "dias" }, max: { dias: 365, semanas: 52 }, antes: "A cada", rotulo: NUMBER, base: "2026-12-14", grava: (e, base) => host.gravou.push([e, base]), ...o, ...now });
    return { host, v };
  };

  it("abre com o que estava guardado, sem gravar; o número grava um instante depois da última tecla, uma vez só", () => {
    const { host, v } = screen();
    assert.deepEqual([v().on, v().linha], [false, nothing]);
    click(v().botao, "Outro");
    assert.equal(v().on, true);
    assert.match(render(v().linha).html, /value="7"/);
    assert.match(render(v().botao).html, /data-valor="7 dias"/);
    click(v().botao, "Outro"); // de novo: continua aberto
    mock.timers.tick(5000);
    assert.deepEqual(host.gravou, [], "abrir não muda nada");
    writesText(v().linha, "1");
    mock.timers.tick(500);
    writesText(v().linha, "10");
    mock.timers.tick(699);
    assert.deepEqual(host.gravou, [], "o 1 do caminho não grava");
    mock.timers.tick(1);
    assert.deepEqual(host.gravou, [[{ n: 10, unit: "dias" }, "2026-12-14"]]);
    leaves(v().linha);
    mock.timers.tick(5000);
    assert.equal(host.gravou.length, 1, "o mesmo número não grava de novo");
    assert.ok(host.pintou > 0);
  });

  it("a base é a de quando ele abriu, também depois de gravar (o placar conta do começo do período que estava aberto)", () => {
    const { host, v } = screen();
    click(v().botao, "Outro");
    writesText(v().linha, "10");
    mock.timers.tick(700);
    writesText(v({ base: "2026-12-20" }).linha, "12");
    mock.timers.tick(700);
    assert.deepEqual(host.gravou.map(([e, base]) => [e.n, base]), [[10, "2026-12-14"], [12, "2026-12-14"]]);
  });

  it("trocar a unidade ou sair do número grava na hora", () => {
    const { host, v } = screen();
    click(v().botao, "Outro");
    writesText(v().linha, "2");
    click(v().linha, "semanas");
    assert.deepEqual(host.gravou.map(([e]) => howMuch(e)), ["2 semanas"], "o 2 dias do caminho não");
    writesText(v().linha, "3");
    leaves(v().linha);
    assert.deepEqual(host.gravou.map(([e]) => howMuch(e)), ["2 semanas", "3 semanas"]);
    mock.timers.tick(5000);
    assert.equal(host.gravou.length, 2);
  });

  it("o que não vale fica na tela, com a faixa, e nada grava", () => {
    const { host, v } = screen();
    click(v().botao, "Outro");
    for (const n of ["", "0", "999"]) {
      writesText(v().linha, n);
      mock.timers.tick(700);
      leaves(v().linha);
      assert.match(text(v().linha), /De 1 a 365 dias\.$/, `«${n}»`);
      assert.match(render(v().botao).html, /data-valor=""/, "o fechado não diz um número que não vale");
    }
    assert.deepEqual(host.gravou, []);
  });

  it("com o Não guardado, abre com o do começo e já grava", () => {
    const { host, v } = screen({ atual: null, inicio: { n: 45, unit: "minutos" }, max: { minutos: 720, horas: 12 } });
    click(v().botao, "Outro");
    assert.deepEqual(host.gravou, [[{ n: 45, unit: "minutos" }, "2026-12-14"]]);
  });

  it("um guardado fora das prontas abre marcado, e sair do número sem mexer não grava", () => {
    const { host, v } = screen({ pronta: false, atual: { n: 10, unit: "dias" }, dito: (e) => `A cada ${howMuch(e)}` });
    assert.equal(v().on, true);
    assert.match(render(v().botao).html, /data-valor="A cada 10 dias"/);
    leaves(v().linha);
    click(v().botao, "Outro");
    assert.deepEqual(host.gravou, []);
  });

  it("outroFecha: uma das prontas fecha o Outro, e o número que ia gravar não grava", () => {
    const { host, v } = screen();
    click(v().botao, "Outro");
    writesText(v().linha, "10");
    otherCloses(host, "placar");
    mock.timers.tick(5000);
    assert.deepEqual([v().on, host.gravou], [false, []]);
    const another = { requestUpdate() {} };
    otherCloses(another, "placar"); // sem nenhum aberto: nada
    assert.deepEqual(another._outros, {});
  });

  it("outroSai: ao sair da tela, o que a pessoa acabou de escrever grava, e na volta ele abre com o guardado", () => {
    const { host, v } = screen();
    otherExits(host); // nenhum aberto
    click(v().botao, "Outro");
    writesText(v().linha, "10");
    otherExits(host);
    assert.deepEqual(host.gravou.map(([e]) => howMuch(e)), ["10 dias"]);
    mock.timers.tick(5000);
    assert.equal(host.gravou.length, 1);
    assert.equal(v().on, false);
  });
});

describe("o Outro de um período: De e Até", () => {
  beforeEach(() => mock.timers.enable({ apis: ["Date"], now: new Date(2026, 11, 23, 12).getTime() }));
  afterEach(() => mock.timers.reset());

  it("o Até acompanha o De: nunca antes dele nem depois do limite", () => {
    assert.equal(untilOf("2026-12-01", "2026-12-10", 365), "2026-12-10");
    assert.equal(untilOf("2026-12-20", "2026-12-10", 365), "2026-12-20");
    assert.equal(untilOf("2026-12-20", "", 365), "2026-12-20");
    assert.equal(untilOf("2026-01-01", "2027-12-10", 365), "2027-01-01");
  });

  it("as datas por extenso, curtas; com o ano, quando não é o de agora", () => {
    assert.equal(datesText("2026-12-01", "2026-12-15"), "1 a 15 de dez");
    assert.equal(datesText("2026-12-01", "2026-12-31"), "Dezembro");
    assert.equal(datesText("2026-11-20", "2026-12-05"), "20 nov a 5 dez");
    assert.equal(datesText("2026-12-05", "2026-12-05"), "5 de dez");
    assert.equal(datesText("2025-12-23", "2026-01-05"), "23 dez 2025 a 5 jan");
    assert.equal(datesText("2025-12-05", "2025-12-05"), "5 dez 2025");
  });

  it("o De empurra o Até; o Até vai do De ao limite; no limite, a frase", () => {
    const seenItems = [];
    const row = (src, until) => datesLine({ de: src, ate: until, max: 365, limite: "Até 1 ano por vez.", semana: 0, bid: "rel", muda: (d) => seenItems.push(d) });
    const v = row("2026-12-01", "2026-12-10");
    const [src, until] = controls(v).filter((c) => c.tag === "date-pick");
    assert.match(src.attrs, /bid="rel-from"/);
    assert.match(until.attrs, /min="2026-12-01" max="2027-12-01" weekStart="0" bid="rel-until"/);
    src.on.pick({ detail: { value: "2026-12-20" } });
    until.on.pick({ detail: { value: "2026-12-31" } });
    src.on.pick({ detail: { value: "" } });
    until.on.pick({ detail: { value: "" } });
    assert.deepEqual(seenItems, [{ de: "2026-12-20", ate: "2026-12-20" }, { de: "2026-12-01", ate: "2026-12-31" }], "uma data vazia não muda nada");
    assert.equal(text(v), "De Até");
    assert.equal(text(row("2026-12-01", "2027-12-01")), "De Até Até 1 ano por vez.");
  });
});

/** O app inteiro, com a MockApi da prévia. */
async function newApp() {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  await app._start();
  for (let i = 0; i < 100 && !app._ready; i++) await waits(10);
  return app;
}

describe("o Repete do compromisso com o Outro", () => {
  const REPEATS = "De quanto em quanto tempo se repete";
  // O Avisar antes também tem o seu Outro; o do Repete é o da barra
  const otherRepeat = (app) => controls(app._renderFormSheet()).find((c) => c.text === "Outro" && /role="radio"/.test(c.attrs)).on.click();
  const repeat = (app) => /<div class="seg seg-grid rep-seg"[\s\S]*?<\/div>/.exec(render(app._renderFormSheet()).html)[0];

  it("abre com a unidade da que estava, guarda os dias da semana e volta a uma pronta sem o «a cada»", async () => {
    const app = await newApp();
    app._openForm({ date: new Date(2026, 11, 20) });
    await waits(0);
    const v = () => app._renderFormSheet();
    otherRepeat(app);
    assert.deepEqual([app._form.cada, app._form.repeat, app._form.rrule], [{ n: 2, unit: "semanas" }, "WEEKLY", "FREQ=WEEKLY;INTERVAL=2"], "do Não: a cada 2 semanas");
    assert.match(repeat(app), /class="on" role="radio" aria-checked="true" data-valor=""[\s\S]*<span>Outro<\/span>/);
    assert.match(text(v()), /Repete · A cada 2 semanas Não Todo dia Toda semana Todo mês Todo ano Outro A cada dias semanas meses anos/);
    otherRepeat(app); // já aberto: fica como está
    // os dias da semana, com o a cada 2
    const dom = controls(v()).find((c) => c.aria === "ter" || c.aria === "Ter" || /^T Terça$/.test(c.text));
    dom.on.click();
    assert.match(app._form.rrule, /^FREQ=WEEKLY;INTERVAL=2;BYDAY=/);
    const days = /BYDAY=[^;]*/.exec(app._form.rrule)[0];
    writesText(v(), "3", REPEATS);
    assert.equal(app._form.rrule, `FREQ=WEEKLY;INTERVAL=3;${days}`, "os dias ficam");
    // um número que não vale: a regra de antes fica, e o Salvar recusa
    writesText(v(), "99", REPEATS);
    assert.equal(app._form.rrule, `FREQ=WEEKLY;INTERVAL=3;${days}`);
    assert.match(text(v()), /De 1 a 52 semanas\./);
    assert.throws(() => app._eventFromForm({ ...app._form, title: "Jantar" }), /^Error: Repete a cada: de 1 a 52 semanas$/);
    writesText(v(), "2", REPEATS);
    click(v(), "Toda semana");
    assert.deepEqual([app._form.cada, app._form.repeat, app._form.rrule], [null, "WEEKLY", `FREQ=WEEKLY;${days}`]);
    // de outra pronta, a unidade dela
    click(v(), "Todo mês");
    otherRepeat(app);
    assert.deepEqual([app._form.cada, app._form.repeat, app._form.rrule], [{ n: 2, unit: "meses" }, "MONTHLY", "FREQ=MONTHLY;INTERVAL=2"], "os dias da semana saem com a unidade");
    const ev = app._eventFromForm({ ...app._form, title: "Jantar" });
    assert.equal(ev.rrule, "FREQ=MONTHLY;INTERVAL=2");
  });

  it("1.221.0: do dia 29 em diante, o último dia nos meses curtos, e a janela diz", async () => {
    const app = await newApp();
    const END31 = ";BYMONTHDAY=28,29,30,31;BYSETPOS=-1";
    const saves = (change = {}) => app._eventFromForm({ ...app._form, title: "Fechamento", ...change }).rrule;
    app._openForm({ date: new Date(2026, 11, 31) });
    await waits(0);
    assert.equal(saves(), undefined);
    click(app._renderFormSheet(), "Todo mês");
    assert.equal(saves(), `FREQ=MONTHLY${END31}`);
    assert.match(text(app._renderFormSheet()), /Outro Nos meses curtos, no último dia\./);
    click(app._renderFormSheet(), "Todo ano");
    assert.equal(saves(), "FREQ=YEARLY");
    assert.doesNotMatch(text(app._renderFormSheet()), /meses curtos/);
    // a vez de 28 de fevereiro de um compromisso do dia 31: abre no Todo mês e continua dele; noutra data, é do dia novo
    app._openForm({ ev: toEvent("calendar.casa", { start: "2027-02-28", end: "2027-03-01", summary: "Fechamento", uid: "f", recurrence_id: "20270228", rrule: `FREQ=MONTHLY${END31}` }) });
    await waits(0);
    assert.deepEqual([app._form.repeat, app._form.cada, saves()], ["MONTHLY", null, `FREQ=MONTHLY${END31}`]);
    assert.equal(saves(app._repeatEvery(app._form, { n: 2, unit: "meses" })), `FREQ=MONTHLY;INTERVAL=2${END31}`);
    assert.equal(saves({ date: "2027-03-10" }), "FREQ=MONTHLY");
    assert.equal(app._form.raw.rrule, `FREQ=MONTHLY${END31}`, "o de antes, que vai com o pedido");
  });

  it("um «a cada 1» é a pronta da unidade; o fim da repetição fica", async () => {
    const app = await newApp();
    const f = { rrule: "FREQ=DAILY;UNTIL=20270131", repeat: "DAILY" };
    assert.deepEqual(app._repeatEvery(f, { n: "1", unit: "meses" }), { cada: { n: "1", unit: "meses" }, repeat: "MONTHLY", rrule: "FREQ=MONTHLY;UNTIL=20270131" });
    assert.deepEqual(app._repeatEvery(f, { n: "", unit: "dias" }), { cada: { n: "", unit: "dias" }, repeat: "DAILY", rrule: "FREQ=DAILY;UNTIL=20270131" });
    assert.deepEqual(app._readyRepeat({ rrule: "FREQ=WEEKLY;INTERVAL=2;BYDAY=MO", repeat: "WEEKLY" }, "WEEKLY"), { repeat: "WEEKLY", cada: null, rrule: "FREQ=WEEKLY;BYDAY=MO" });
    assert.deepEqual(app._readyRepeat({ rrule: "FREQ=WEEKLY;INTERVAL=2", repeat: "WEEKLY" }, ""), { repeat: "", cada: null }, "de outra unidade, a regra não muda aqui");
    assert.deepEqual(app._readyRepeat({ rrule: "FREQ=WEEKLY", repeat: "WEEKLY" }, "WEEKLY"), { repeat: "WEEKLY", cada: null });
  });

  it("com o número fora da faixa, a frase da regra some: ela diria a de antes", async () => {
    const app = await newApp();
    app._openForm({ date: new Date(2026, 11, 20) });
    await waits(0);
    const v = () => text(app._renderFormSheet());
    click(app._renderFormSheet(), "Toda semana");
    assert.match(v(), /Toda semana \(/, "o Toda semana diz os dias");
    otherRepeat(app);
    assert.match(v(), /A cada 2 semanas \(/, "o Outro das semanas, também");
    for (const n of ["", "0", "99"]) {
      writesText(app._renderFormSheet(), n, REPEATS);
      assert.match(v(), /De 1 a 52 semanas\./, `«${n}»`);
      assert.doesNotMatch(v(), /Toda semana \(|A cada \d+ semanas \(/, `«${n}»: sem a frase da regra de antes`);
    }
    // das outras unidades: a frase só aparece quando diz mais do que os botões (o fim da repetição)
    app._setForm({ cada: { n: "3", unit: "dias" }, repeat: "DAILY", rrule: "FREQ=DAILY;INTERVAL=3;UNTIL=20270131" });
    assert.match(v(), /até 31/, "com o fim, a frase");
    writesText(app._renderFormSheet(), "999", REPEATS);
    assert.doesNotMatch(v(), /até 31/);
    writesText(app._renderFormSheet(), "4", REPEATS);
    assert.match(v(), /até 31/);
  });
});

describe("as janelas: o nome primeiro e sempre aberto, as chaves em Opções", () => {
  it("em cada tipo, o nome vem antes do Trazer de mensagem ou foto; o Pular feriados é da rotina, no último campo", async () => {
    const app = await newApp();
    app._ai = { ...app._ai, ready: true, images: true };
    const dialogs = { evento: () => app._openForm({ date: new Date(2026, 11, 20) }), tarefa: () => app._openTodoForm() };
    for (const kind of ["remedio", "conta", "rotina", "manutencao"]) dialogs[kind] = () => app._openKindForm({ kind });
    for (const [kind, opens] of Object.entries(dialogs)) {
      opens();
      await waits(0);
      const h = render(app.render()).html;
      const name = h.indexOf("ev-title-input"), bring = h.indexOf("Trazer de mensagem ou foto");
      assert.ok(name > 0 && bring > name, `${kind}: o nome primeiro (${name}, ${bring})`);
      assert.equal(/data-f="opcoes"/.test(h), ["rotina", "remedio"].includes(kind), `${kind}: o Opções (1.232.0: o Tenho em casa do remédio)`);
      assert.equal(/Informações médicas/.test(h), kind === "remedio", `${kind}: as Informações médicas são do remédio`);
      if (kind === "rotina") {
        const dialog = h.slice(h.indexOf("ev-title-input"), h.indexOf("sheet-actions", h.indexOf("ev-title-input")));
        const fields = dialog.split(/<(?:div|label) class="field/).slice(1);
        assert.match(fields.at(-1), /data-f="opcoes"[\s\S]*Opções[\s\S]*aria-label="Pular feriados"/, "o último campo da janela");
      }
      await app._closeSheet();
    }
  });

  it("sem a chave Feriados das Configurações, o Opções da rotina só tem a etiqueta (1.236.0)", async () => {
    const app = await newApp();
    app._saveAppPrefs({ feriados: false });
    app._openKindForm({ kind: "rotina" });
    await waits(0);
    const { html } = render(app.render());
    assert.match(html, /data-f="opcoes"[\s\S]*Etiqueta de encostar/);
    assert.doesNotMatch(html, /Pular feriados/);
  });
});

describe("o período do Exportar agenda com o Outro", () => {
  it("os próximos 3 e 12 meses vão até o mesmo dia, inteiro, também no fim do mês", async (c) => {
    const app = await newApp();
    c.after(() => mock.timers.reset());
    for (const [today, three, year, back] of [
      [new Date(2026, 11, 31, 15), new Date(2027, 3, 1), new Date(2028, 0, 1), new Date(2025, 11, 1)],
      [new Date(2026, 10, 30, 9), new Date(2027, 2, 1), new Date(2027, 11, 1), new Date(2025, 10, 1)], // 28/02, o último dia
      [new Date(2027, 0, 15), new Date(2027, 3, 16), new Date(2028, 0, 16), new Date(2026, 0, 1)],
    ]) {
      mock.timers.reset();
      mock.timers.enable({ apis: ["Date"], now: today.getTime() });
      const start = new Date(today.getFullYear(), today.getMonth(), today.getDate());
      assert.deepEqual(app._exportRange("3m"), [start, three]);
      assert.deepEqual(app._exportRange("12m"), [start, year]);
      assert.deepEqual(app._exportRange("year"), [back, year]);
    }
  });
  it("abre com as datas do que estava marcado e vai do De ao fim do Até", async () => {
    const app = await newApp();
    app._openExport();
    const v = () => app._renderExportSheet();
    assert.match(text(v()), /Próximos 3 meses Próximos 12 meses Do ano passado ao ano que vem Outro O que se repete vai uma vez só, com a repetição\./);
    click(v(), "Próximos 3 meses");
    const [a, b] = app._exportRange("3m");
    click(v(), "Outro");
    const ymd = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
    const end = new Date(b.getFullYear(), b.getMonth(), b.getDate() - 1);
    assert.deepEqual([app._form.range, app._form.de, app._form.ate], ["outro", ymd(a), ymd(end)]);
    assert.match(render(v()).html, /data-valor="[^"]+"[\s\S]*<span>Outro<\/span>[\s\S]*class="per-dates" data-do-outro/);
    click(v(), "Outro"); // já aberto: as datas ficam
    controls(v()).filter((c) => c.tag === "date-pick")[0].on.pick({ detail: { value: "2026-01-01" } });
    controls(v()).filter((c) => c.tag === "date-pick")[1].on.pick({ detail: { value: "2026-06-30" } });
    assert.deepEqual(app._exportRange(app._form.range, app._form).map(ymd), ["2026-01-01", "2026-07-01"], "o último dia inteiro");
    click(v(), "Do ano passado ao ano que vem");
    assert.doesNotMatch(render(v()).html, /per-dates/);
  });
});
