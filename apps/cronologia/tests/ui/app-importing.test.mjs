// tests/ui: o Trazer compromissos no app inteiro (com a MockApi da prévia): o arquivo .ics, o texto de espera da leitura e o Colar (o aparelho recusa: o
// aviso e o Colar some; nada copiado; o texto copiado vai para o campo).
import { registerHooks } from "node:module";
import { describe, it } from "node:test";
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
const { text, controls } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const { toICS } = await import("../../rootfs/app/helpers/events.js");
const { seriesOf } = await import("../../rootfs/app/data/series.js");
const waits = (ms) => new Promise((r) => setTimeout(r, ms));

async function open() {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  await app._start();
  for (let i = 0; i < 100 && !app._ready; i++) await waits(10);
  assert.equal(app._ready, true, app._bootError || "the app opened");
  return app;
}

const ICS = "BEGIN:VCALENDAR\r\nBEGIN:VEVENT\r\nUID:1\r\nSUMMARY:Festa da Lia\r\nDTSTART:20261205T150000\r\nDTEND:20261205T180000\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n";
const file = (text, name = "agenda.ics") => ({ target: { value: "x", files: text == null ? [] : [{ name, text: async () => text }] } });

describe("Trazer compromissos", () => {
  it("an .ics file: none chosen, no events (a warning), or the review with each event on", async () => {
    const app = await open();
    const notices = [];
    app._showToast = (t) => notices.push(t);
    const nothingVal = file(null);
    await app._onIcsFile(nothingVal);
    assert.equal(nothingVal.target.value, "", "the same file can be chosen again");
    await app._onIcsFile(file("isto não é um calendário"));
    assert.deepEqual(notices, ["Não encontrei compromissos nesse arquivo .ics"]);
    await app._onIcsFile(file(ICS));
    assert.equal(app._sheet, "import");
    assert.equal(app._form.step, "review");
    assert.equal(app._form.provider, "ics");
    assert.equal(app._form.fileName, "agenda.ics");
    assert.deepEqual(app._form.items.map((i) => [i.title, i.on]), [["Festa da Lia", true]]);
  });

  it("1.221.0: a repetição do arquivo vai como está nele; mudando a data na revisão, ela é do dia novo", async () => {
    const app = await open();
    const end = ";BYMONTHDAY=28,29,30,31;BYSETPOS=-1";
    const event = (uid, name, day, ruleDef) => `BEGIN:VEVENT\r\nUID:${uid}\r\nSUMMARY:${name}\r\nDTSTART;VALUE=DATE:${day}\r\nRRULE:${ruleDef}\r\nEND:VEVENT\r\n`;
    await app._onIcsFile(file(`BEGIN:VCALENDAR\r\n${event("1", "Aluguel", "20301231", `FREQ=MONTHLY${end}`)}${event("2", "Fechamento", "20301231", "FREQ=MONTHLY")}END:VCALENDAR\r\n`));
    const ruleList = () => app._form.items.map((it) => app._itemEvent(it).rrule);
    assert.deepEqual(ruleList(), [`FREQ=MONTHLY${end}`, "FREQ=MONTHLY"], "o de outro app pode pular os meses curtos de propósito");
    app._setItem(0, { date: "2030-12-10" });
    app._setItem(1, { date: "2030-12-30" });
    assert.deepEqual(ruleList(), ["FREQ=MONTHLY", "FREQ=MONTHLY;BYMONTHDAY=28,29,30;BYSETPOS=-1"]);
    // A do último dia útil continua dele, e a data vai para o dia certo do mês escolhido
    await app._onIcsFile(file(`BEGIN:VCALENDAR\r\n${event("3", "Fechar o caixa", "20301231", "FREQ=MONTHLY;BYDAY=MO,TU,WE,TH,FR;BYSETPOS=-1")}END:VCALENDAR\r\n`));
    app._setItem(0, { date: "2031-08-05" });
    assert.deepEqual([app._form.items[0].date, ruleList()], ["2031-08-29", ["FREQ=MONTHLY;BYDAY=MO,TU,WE,TH,FR;BYSETPOS=-1"]]);
    // o que a IA leu («todo mês»), no dia 31
    assert.equal(app._itemEvent({ title: "Aluguel", date: "2030-12-31", repeat: "monthly" }).rrule, `FREQ=MONTHLY${end}`);
  });

  it("the waiting text of the reading: the PDF, several photos, one photo; more photos on the review keep the others", async () => {
    const app = await open();
    const readItems = [];
    app._runExtract = (o) => readItems.push(o);
    app._readImages([{ url: "a" }]);
    assert.equal(readItems.length, 0, "only in Trazer compromissos");
    await app._openImport("pick");
    app._readImages([]);
    app._readImages([{ pdf: true }], false);
    assert.equal(app._form.loadingText, "Lendo o PDF com IA…");
    app._readImages([{ url: "a" }, { url: "b" }], false);
    assert.equal(app._form.loadingText, "Lendo 2 fotos com IA…");
    app._readImages([{ url: "c" }], true);
    assert.equal(app._form.loadingText, "Lendo a foto com IA…");
    assert.equal(app._form.images.length, 3);
    assert.equal(app._form.prevStep, "review");
    assert.equal(readItems.length, 3);
  });

  it("Colar: refused (a warning, and no Colar from now on), nothing copied, or the text copied", async () => {
    const app = await open();
    await app._openImport("pick");
    const notices = [];
    app._showToast = (t) => notices.push(t);
    app._focusSheetText = () => {};
    const area = (readText) => Object.defineProperty(globalThis, "navigator", { value: { clipboard: { readText } }, configurable: true, writable: true });
    area(async () => Promise.reject(new Error("não")));
    await app._pasteClipboard();
    assert.equal(app._clipFailed, true);
    area(async () => "");
    await app._pasteClipboard();
    area(async () => "Dentista sexta 15h");
    await app._pasteClipboard();
    assert.equal(app._form.text, "Dentista sexta 15h");
    assert.match(notices[0], /não deixa o CronologIA ler o que foi copiado/);
    assert.equal(notices[1], "Não há nada copiado.");
  });
});

describe("1.221.0: trazer de novo o .ics de um calendário não dobra o que já está nele (antes, cada dia de uma rotina virava outro cadastro)", () => {
  const fromHere = (n) => {
    const t = new Date();
    return new Date(t.getFullYear(), t.getMonth(), t.getDate() + n);
  };
  const day = (n) => `${fromHere(n).getFullYear()}-${String(fromHere(n).getMonth() + 1).padStart(2, "0")}-${String(fromHere(n).getDate()).padStart(2, "0")}`;
  const event = (uid, name, d, ruleDef = "") => `BEGIN:VEVENT\r\nUID:${uid}\r\nSUMMARY:${name}\r\nDTSTART;VALUE=DATE:${d.replace(/-/g, "")}\r\n${ruleDef ? `RRULE:${ruleDef}\r\n` : ""}END:VEVENT\r\n`;
  const ics = (...x) => `BEGIN:VCALENDAR\r\n${x.join("")}END:VCALENDAR\r\n`;
  const doApp = async (app, id) => {
    const { events } = await app.api.listEvents(id, fromHere(-60).toISOString(), fromHere(200).toISOString());
    return toICS([{ name: "Casa", series: seriesOf(events) }]);
  };
  const topEdge = (app) => text(app._renderImportSheet());

  it("o que o próprio app exportou: tudo já está no calendário, nada marcado; o que a pessoa marca ou muda vai", async () => {
    const app = await open();
    await app._openImport("pick");
    app._form.target = "calendar.casa";
    await app._onIcsFile(file(await doApp(app, "calendar.casa"), "casa.ics"));
    const f = app._form;
    assert.ok(f.items.length >= 8, `${f.items.length} cadastros, um por série`);
    assert.deepEqual([...new Set(f.items.map((i) => `${i.la} ${i.on}`))], ["true false"]);
    assert.match(topEdge(app), /\d+ compromissos encontrados · do arquivo casa\.ics\. Todos já estão no calendário Casa\./);
    assert.match(topEdge(app), / · já está no calendário /);
    assert.match(controls(app._renderImportSheet()).find((c) => c.text === "Nada marcado").attrs, /disabled/);
    app._setItem(0, { on: true, mexido: true });
    app._setItem(1, { title: "Outro nome" });
    assert.deepEqual(app._form.items.slice(0, 3).map((i) => [i.la, i.on]), [[true, true], [false, true], [true, false]]);
    // trocar o calendário confere de novo; o que a pessoa tocou fica como ela deixou
    app._setItem(2, { on: false, mexido: true });
    app._form.target = "calendar.pessoal";
    await app._icsCheck();
    assert.deepEqual(app._form.items.slice(0, 4).map((i) => [i.la, i.on]), [[false, true], [false, true], [false, false], [false, true]]);
    assert.doesNotMatch(topEdge(app), /já está/);
  });

  it("o que veio sem nome e entrou como «Evento», numa versão de antes, não entra de novo", async () => {
    const app = await open();
    await app._openImport("pick");
    app._form.target = "calendar.pessoal";
    const [there, isNew] = [day(4), day(9)];
    await app.api.createEvent("calendar.pessoal", { summary: "Evento", start: there, end: day(5) });
    await app._onIcsFile(file(ics(event("a", "", there), event("b", "", isNew))));
    assert.deepEqual(app._form.items.map((i) => [i.title, i.date, !!i.la, i.on]), [["Compromisso", there, true, false], ["Compromisso", isNew, false, true]]);
  });

  it("um de dois já está, um só que já está, e o aniversário de 1950 que se repete", async () => {
    const app = await open();
    await app._openImport("pick");
    app._form.target = "calendar.pessoal";
    await app.api.createEvent("calendar.pessoal", { summary: "Aniversário da vó", start: "1950-03-10", end: "1950-03-11", rrule: "FREQ=YEARLY" });
    await app.api.createEvent("calendar.pessoal", { summary: "Remédio da vó", start: "1990-03-10", end: "1990-03-11", rrule: "FREQ=DAILY" });
    await app._onIcsFile(file(ics(event("a", "Aniversário da vó", "1950-03-10", "FREQ=YEARLY"), event("b", "Remédio da vó", "1990-03-10", "FREQ=DAILY"), event("c", "Festa da Lia", day(3)))));
    assert.deepEqual(app._form.items.map((i) => [i.title, !!i.la, i.on]), [["Festa da Lia", false, true], ["Aniversário da vó", true, false], ["Remédio da vó", true, false]].sort((x, y) => app._form.items.findIndex((i) => i.title === x[0]) - app._form.items.findIndex((i) => i.title === y[0])));
    assert.match(topEdge(app), /3 compromissos encontrados · do arquivo agenda\.ics\. 2 já estão no calendário/);
    app._setForm({ items: app._form.items.filter((i) => i.title !== "Remédio da vó") });
    assert.match(topEdge(app), /2 compromissos encontrados · do arquivo agenda\.ics\. 1 já está no calendário/);
    app._setForm({ items: app._form.items.filter((i) => i.la) });
    assert.match(topEdge(app), /1 compromisso encontrado · do arquivo agenda\.ics\. Já está no calendário/);
  });

  it("o calendário que não responde: tudo marcado, e a tela diz para conferir; enquanto lê, o Adicionar espera", async () => {
    const app = await open();
    await app._openImport("pick");
    app._form.target = "calendar.casa";
    app.api.listEvents = async () => Promise.reject(new Error("HTTP 500"));
    await app._onIcsFile(file(ics(event("a", "Festa da Lia", day(3)))));
    assert.deepEqual(app._form.items.map((i) => i.on), [true]);
    assert.match(topEdge(app), /Não consegui ver o que já está no calendário Casa\. Confira antes de adicionar\./);
    let drop;
    app.api.listEvents = () => new Promise((r) => (drop = () => r({ events: [] })));
    const isReading = app._icsCheck();
    const waits = controls(app._renderImportSheet()).filter((c) => /Conferindo|Adicionar e abrir/.test(c.text));
    assert.deepEqual(waits.map((c) => c.text), ["Adicionar e abrir outro", "Conferindo o calendário…"]);
    for (const c of waits) assert.match(c.attrs, /disabled/);
    const sentItems = [];
    app.api.createEvent = async (id, ev) => sentItems.push([id, ev]);
    await app._importAdd();
    assert.equal(sentItems.length, 0);
    drop();
    await isReading;
    assert.equal(app._form.conferindo, false);
    app._done = () => {};
    await app._importAdd();
    assert.deepEqual(sentItems.map(([id, ev]) => [id, ev.summary]), [["calendar.casa", "Festa da Lia"]]);
  });

  describe("1.222.0: um que não entra não some atrás dos que entraram", () => {
    const threeItems = async (failure) => {
      const app = await open();
      await app._openImport("pick");
      app._form.target = "calendar.casa";
      app.api.listEvents = async () => ({ events: [] });
      await app._onIcsFile(file(ics(event("a", "Consulta", day(3)), event("b", "Vacina do Téo", day(4)), event("c", "Reunião", day(5)))));
      const [notices, sentItems] = [[], []];
      app._showToast = (t) => notices.push(t);
      app.api.createEvent = async (id, ev, more) => {
        sentItems.push([id, ev.summary, more]);
        const error = failure(ev.summary, sentItems.length);
        if (error) throw error;
      };
      return { app, avisos: notices, mandados: sentItems, nomes: () => (app._form ? app._form.items.map((i) => i.title) : null) };
    };
    const refused = (name) => /Vacina/.test(name) && new Error("O calendário recusou");

    it("o calendário recusa um: a janela fica com ele e o porquê, e o aviso diz quantos entraram; o segundo toque só manda o que faltou", async () => {
      let why = refused;
      const { app, avisos: notices, mandados: sentItems, nomes: names } = await threeItems((n) => why(n));
      await app._importAdd();
      assert.deepEqual(notices, ["2 de 3 compromissos adicionados em Casa"]);
      assert.deepEqual([app._sheet, app._form.step, app._form.adding, names()], ["import", "review", false, ["Vacina do Téo"]]);
      const screen = text(app._renderImportSheet()).replace(/\s+/g, " ");
      assert.match(screen, /1 compromisso não entrou\./);
      assert.match(screen, /O calendário recusou/);
      why = () => null;
      await app._importAdd();
      assert.deepEqual([app._sheet, notices.at(-1)], [null, "1 compromisso adicionado em Casa"]);
      assert.deepEqual(sentItems.map((m) => m[1]), ["Consulta", "Vacina do Téo", "Reunião", "Vacina do Téo"]);
      // o mesmo pedido de novo: se a resposta é que se perdeu, o servidor acha o que entrou em vez de criar outro
      const [, first, , monday] = sentItems.map((m) => m[2]);
      assert.deepEqual([first.deNovo, monday.deNovo, monday.pedido === first.pedido], [false, true, true]);
      assert.equal(new Set(sentItems.map((m) => m[2].pedido)).size, 3, "cada evento, um número");
    });

    it("nenhum entra: a janela fica com todos e diz por quê; em outro calendário, o porquê de antes sai", async () => {
      const { app, avisos: notices, nomes: names } = await threeItems(() => new Error("Esse calendário não deixa criar compromissos"));
      await app._importAdd(true);
      assert.deepEqual([app._sheet, names(), notices], ["import", ["Consulta", "Vacina do Téo", "Reunião"], ["Não consegui adicionar: Esse calendário não deixa criar compromissos"]]);
      const other = controls(app._renderImportSheet()).find((c) => c.on.click && /Pessoal/.test(c.text));
      other.on.click();
      assert.deepEqual(app._form.items.map((i) => i.erro), ["", "", ""]);
    });

    it("ninguém responde: para ali, e o que faltou fica para tentar de novo; o Adicionar e abrir outro também espera", async () => {
      const fell = Object.assign(new Error("O Home Assistant não respondeu"), { code: "disconnected" });
      const { app, avisos: notices, mandados: sentItems, nomes: names } = await threeItems((_, n) => n === 2 && fell);
      await app._importAdd(true);
      assert.deepEqual([app._sheet, names(), sentItems.length, notices], ["import", ["Vacina do Téo", "Reunião"], 2, ["1 de 3 compromissos adicionados em Casa"]]);
      assert.match(text(app._renderImportSheet()), /Sem conexão com o Home Assistant\. Tente de novo\./);
      const { app: nothingVal, avisos: otherItems } = await threeItems(() => fell);
      await nothingVal._importAdd();
      assert.deepEqual([otherItems, nothingVal._form.items.length], [["Sem conexão com o Home Assistant. Tente de novo."], 3]);
    });

    it("com a janela já fechada, o aviso diz o nome do que não entrou", async () => {
      const { app, avisos: notices } = await threeItems((name) => {
        app._sheet = null;
        app._form = null;
        return refused(name);
      });
      await app._importAdd();
      assert.deepEqual([app._sheet, notices], [null, ["2 de 3 compromissos adicionados em Casa. Não entrou: Vacina do Téo"]]);
    });
  });

  it("outro calendário no meio da leitura vale a última; um tirado no meio lê de novo; a janela fechada não muda nada", async () => {
    const app = await open();
    await app._openImport("pick");
    app._form.target = "calendar.casa";
    await app._onIcsFile(file(ics(event("a", "Festa da Lia", day(3)), event("b", "Festa do Téo", day(4)))));
    const waits = [];
    app.api.listEvents = (id) => new Promise((r) => waits.push([id, r]));
    const first = app._icsCheck();
    app._form.target = "calendar.pessoal";
    const monday = app._icsCheck();
    waits[0][1]({ events: [{ uid: "a", summary: "Festa da Lia", start: day(3), end: day(4) }] });
    await first;
    assert.deepEqual([app._form.conferindo, app._form.items.map((i) => !!i.la)], [true, [false, false]], "a de antes não vale mais");
    app._setForm({ items: app._form.items.slice(1) });
    waits[1][1]({ events: [] });
    await new Promise((r) => setTimeout(r, 5));
    assert.equal(waits.length, 3, "leu de novo, com um a menos");
    waits[2][1]({ events: [{ uid: "b", summary: "Festa do Téo", start: day(4), end: day(5) }] });
    await monday;
    assert.deepEqual(app._form.items.map((i) => [i.title, i.la, i.on]), [["Festa do Téo", true, false]]);
    const third = app._icsCheck();
    app._sheet = null;
    waits[3][1]({ events: [] });
    await third;
    assert.equal(app._form.items[0].la, true);
  });

  it("sem título, sem calendário para escrever: nada quebra", async () => {
    const app = await open();
    await app._openImport("pick");
    app._form.target = "calendar.casa";
    await app._onIcsFile(file(ics(event("a", "", day(3)), event("b", "Festa da Lia", day(3)))));
    app._setItem(0, { title: "", date: "" });
    await app._icsCheck();
    assert.equal(app._form.conferindo, false);
    app._form.target = "";
    app.api.listEvents = () => assert.fail("não há calendário para ler");
    await app._icsCheck();
  });

  // As correções da revisão se perdiam ao fechar, sem a pergunta das outras janelas
  it("fechar com correções na revisão pergunta: Salvar adiciona, Descartar sai, e a seta volta para as opções; sem correção, fecha", async () => {
    const app = await open();
    const sentItems = [];
    app.api.listEvents = async () => ({ events: [] });
    app.api.createEvent = async (id, ev) => void sentItems.push(ev.summary);
    const review = async () => {
      await app._openImport("pick");
      await app._onIcsFile(file(ics(event("a", "Consulta", day(3)), event("b", "Vacina do Téo", day(4)))));
      assert.equal(app._form.step, "review");
    };
    const asks = () => /Salvar as mudanças\?/.test(text(app._renderLeave()));
    const press = (view, name) => controls(view).find((c) => c.text === name || c.aria === name).on.click();
    await review();
    app._requestClose();
    assert.equal(app._sheet, null, "só lido, sem correção: fecha");
    // o X pergunta; tocar fora da pergunta continua; o Descartar fecha
    await review();
    app._setItem(0, { title: "Consulta do Beto" });
    press(app._renderImportSheet(), "Fechar");
    assert.deepEqual([app._sheet, asks()], ["import", true]);
    app._leaving = false;
    assert.equal(app._form.items[0].title, "Consulta do Beto");
    app._requestClose();
    press(app._renderLeave(), "Descartar");
    assert.deepEqual([app._sheet, sentItems], [null, []]);
    // a seta também pergunta, e o Descartar dela volta para as opções
    await review();
    press(app._renderImportSheet(), "Tirar item");
    press(app._renderImportSheet(), "Voltar");
    assert.deepEqual([app._form.step, asks()], ["review", true]);
    press(app._renderLeave(), "Descartar");
    assert.deepEqual([app._sheet, app._form.step, asks()], ["import", "pick", false]);
    app._requestClose();
    assert.equal(app._sheet, null, "nas opções, fecha sem perguntar");
    // o Salvar é o Adicionar
    await review();
    app._setItem(0, { title: "Consulta do Beto" });
    app._requestClose();
    app._form.conferindo = true;
    const notices = [];
    app._showToast = (t) => notices.push(t);
    await app._leaveSave();
    assert.deepEqual([app._sheet, sentItems, notices.length], ["import", [], 1], "ainda conferindo: avisa e espera");
    app._form.conferindo = false;
    app._requestClose();
    await app._leaveSave();
    assert.deepEqual([app._sheet, sentItems], [null, ["Consulta do Beto", "Vacina do Téo"]]);
    // nada marcado: não há o que salvar
    await review();
    for (const i of [0, 1]) app._setItem(i, { on: false });
    app._requestClose();
    assert.equal(app._sheet, null);
  });
  it("aberta de dentro do Novo, o Descartar volta para ele, com o que já estava escrito", async () => {
    const app = await open();
    app.api.listEvents = async () => ({ events: [] });
    app._openForm({});
    app._setForm({ title: "Aniversário" });
    await app._openImport("pick", {}, true);
    await app._onIcsFile(file(ics(event("a", "Consulta", day(3)))));
    app._setItem(0, { title: "Consulta da Ana" });
    const { state } = history;
    history.state = { ...state, rvSheet: true, rvSub: true };
    app._requestClose();
    assert.deepEqual([app._sheet, app._leaving], ["import", true]);
    app._leaveDiscard();
    history.state = state;
    assert.deepEqual([app._sheet, app._form.title], ["form", "Aniversário"]);
  });

  it("a rotina que teve um dia tirado e outro mudado vai com a repetição e as exceções", async () => {
    const app = await open();
    const sentItems = [];
    app.api.createEvent = async (id, ev) => sentItems.push(ev);
    app._done = () => {};
    await app._openImport("pick");
    app._form.target = "calendar.pessoal";
    const [d1, d2] = [day(2), day(3)].map((x) => x.replace(/-/g, ""));
    await app._onIcsFile(file(ics(
      `BEGIN:VEVENT\r\nUID:p\r\nSUMMARY:Pilates\r\nDTSTART:${day(1).replace(/-/g, "")}T080000\r\nDTEND:${day(1).replace(/-/g, "")}T090000\r\nRRULE:FREQ=DAILY\r\nEXDATE:${d1}T080000\r\nEND:VEVENT\r\n`,
      `BEGIN:VEVENT\r\nUID:p\r\nRECURRENCE-ID:${d2}T080000\r\nSUMMARY:Pilates\r\nDTSTART:${d2}T100000\r\nDTEND:${d2}T110000\r\nEND:VEVENT\r\n`,
    )));
    await app._importAdd();
    assert.equal(sentItems.length, 1);
    const [ev] = sentItems;
    assert.deepEqual([ev.summary, ev.rrule, ev.fora, ev.mudadas.map((m) => [m.de, m.summary, m.start.slice(0, 16), m.end.slice(0, 16)])], ["Pilates", "FREQ=DAILY", [day(2)], [[day(3), "Pilates", `${day(3)}T10:00`, `${day(3)}T11:00`]]]);
  });
});

describe("Apagar an event and the ways into Trazer compromissos", () => {
  it("Apagar: a single event asks, then Desfazer brings it back (1.231.0: from the Apagados); one of a series asks which", async () => {
    const app = await open();
    const e = { summary: "Dentista", cal: "calendar.x", uid: "d1", start: new Date(2026, 10, 17, 15), end: new Date(2026, 10, 17, 16), location: "Clínica", description: "Levar o cartão", raw: { start: "2026-11-17T15:00:00-03:00", end: "2026-11-17T16:00:00-03:00" } };
    app._cal = () => null;
    const requests = [];
    let toast;
    app._showToast = (t, a) => (toast = { t, a });
    app.api.deleteEvent = async (...a) => (requests.push(a), { apagado: "x1" });
    app.api.trazDeVolta = async (...a) => (requests.push(a), { voltaram: 1, haviam: 0, calendario: "X", cals: ["calendar.x"], falhas: [], faltou: [] });
    app._askDelete(e);
    assert.equal(app._sheet, "confirm");
    assert.match(app._form.text, /O compromisso sai do calendário \./, "no calendar name: empty");
    await app._form.run();
    assert.equal(toast.t, "Compromisso apagado");
    await toast.a.run();
    assert.deepEqual(requests, [["calendar.x", "d1", { antes: e.raw }], [["x1"], ""]]);
    assert.equal(toast.t, "De volta no calendário X");
    // o servidor não guardou (não soube como ele era): sem Desfazer
    app.api.deleteEvent = async () => null;
    app._askDelete(e);
    await app._form.run();
    assert.deepEqual([toast.t, toast.a], ["Compromisso apagado", null]);
    app._sheet = null;
    app._askDelete({ ...e, rid: "20261117" });
    assert.equal(app._sheet, "scope");
    assert.equal(app._form.action, "delete");
  });
  it("Trazer compromissos: without a calendar to create, says so; by photos, the .ics or the text, opens on its step", async () => {
    const app = await open();
    const done = [];
    app._pickFiles = (k) => done.push(k);
    app._focusSheetText = () => done.push("texto");
    app._defaultCal = () => null;
    await app._openImport("photos");
    assert.equal(app._sheet, "nocal");
    app._sheet = null;
    app._defaultCal = () => "calendar.casa";
    await app._openImport("photos");
    app._sheet = null;
    await app._openImport("ics");
    app._sheet = null;
    await app._openImport("text");
    assert.equal(app._form.step, "text");
    assert.deepEqual(done, ["photos", "ics", "texto"]);
  });
});
