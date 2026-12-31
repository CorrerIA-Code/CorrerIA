// tests/ui: CronologIA: a seção Anexos na janela da conta, da manutenção e do remédio (e nada na rotina e no evento), no Editar e no Adicionar (os
// escolhidos vão depois de salvar), Baixar, Apagar com a confirmação, Ler com a IA (só com o Usar IA; as sugestões marcadas uma a uma, sem as
// observações), Mandar ao Gemini Notebook (só com o CorrerIA conectado; a receita só com a chave de Opções), o comprovante do Paguei e a chave de
// Opções › Anexos. Dados de uma casa inventada (Ana, Beto); arquivos de poucos bytes feitos aqui.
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
const { render, text, controls } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const { toEvent } = await import("../../frontend/src/core/events.js");
const { turnKey, dayOf, textSize, formatOf, notebookText, rejectedFile, suggestionsOf, LABELS } = await import("../../frontend/src/screens/routines/attachments-ui.js");
const waits = (ms) => new Promise((r) => setTimeout(r, ms));
const pdf = (name = "boleto.pdf") => new File([Buffer.from("%PDF-1.4\n%%EOF\n")], name, { type: "application/pdf" });
const photo = (name = "foto.jpg") => new File([Buffer.from([0xff, 0xd8, 0xff, 0xe0, 0, 0, 0, 0])], name, { type: "image/jpeg" });
const choose = (...files) => ({ target: { files, value: "x" } });

async function newApp() {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  await app._start();
  for (let i = 0; i < 100 && !app._ready; i++) await waits(10);
  app.toasts = [];
  const toast = app._showToast.bind(app);
  app._showToast = (t, a) => (app.toasts.push(t), toast(t, a));
  return app;
}
const ACCOUNT = toEvent("calendar.casa", { start: "2026-12-20", end: "2026-12-21", summary: "Conta de luz", uid: "u-luz", description: "#conta\nValor: R$ 180,50" });
const FILTER = toEvent("calendar.casa", { start: "2026-12-20", end: "2026-12-21", summary: "Trocar o filtro", uid: "u-filtro", description: "#manutenção\nA cada: 6 meses" });
const CALCIUM = toEvent("calendar.remedios", { start: "2026-12-20T08:00:00", end: "2026-12-20T08:15:00", summary: "Cálcio", uid: "u-calcio", description: "#remédio\nDose: 1 comprimido\nQuem toma: Ana" });
const WATER_PLANTS = toEvent("calendar.casa", { start: "2026-12-20", end: "2026-12-21", summary: "Regar", uid: "u-regar", description: "#rotina\nQuem faz: Beto" });
const DINNER = toEvent("calendar.casa", { start: "2026-12-20T20:00:00", end: "2026-12-20T21:00:00", summary: "Jantar", uid: "u-jantar" });
// A janela do item não tem mais os Anexos; a seção (a mesma do Editar) é desenhada sozinha, com o item da janela
const sheet = (app, e) => {
  app._sheet = "event";
  app._form = { ev: e };
  const ctx = app._eventAttachments(e);
  return ctx ? app._renderAttachments(ctx) : app._renderEventSheet();
};
const dialog = (app, e) => {
  app._sheet = "event";
  app._form = { ev: e };
  return app._renderEventSheet();
};
const finds = (tpl, re) => controls(tpl).find((c) => re.test(c.text || "") || re.test(c.aria || ""));

describe("os Anexos: as peças", () => {
  it("o key da vez, o tamanho, o formato, o estado no Gemini Notebook e o arquivo recusado", () => {
    assert.deepEqual(turnKey("calendar.casa|u-luz|2026-12-20"), { chave: "calendar.casa|u-luz", cal: "calendar.casa", dia: "2026-12-20" });
    assert.deepEqual(turnKey("calendar.casa|u-luz|20261220T080000"), { chave: "calendar.casa|u-luz", cal: "calendar.casa", dia: "2026-12-20" });
    assert.equal(turnKey("calendar.casa|u-cond|").dia, "");
    assert.equal(turnKey("nada"), null);
    assert.deepEqual([textSize(300), textSize(20480), textSize(3 * 1048576)], ["1 KB", "20 KB", "3,0 MB"]);
    assert.deepEqual(["application/pdf", "image/jpeg", "image/png", "image/webp"].map(formatOf), ["PDF", "JPG", "PNG", "WEBP"]);
    assert.equal(notebookText({ estado: "na_fila" }), "Na fila do Gemini Notebook");
    assert.equal(notebookText({ estado: "enviado", em: "2026-12-13T21:40:00-03:00" }), "Enviado ao Gemini Notebook em 13/12");
    assert.equal(notebookText({ estado: "repetido" }), "Já estava no Gemini Notebook");
    assert.equal(notebookText({ estado: "erro", motivo: "limite" }), "O Gemini Notebook não recebeu: limite");
    assert.equal(notebookText(null), "");
    assert.equal(rejectedFile(pdf()), "");
    assert.equal(rejectedFile(new File([Buffer.from("x")], "nota.docx", { type: "application/vnd.openxmlformats" })), "só PDF, JPG, PNG ou WebP");
    assert.equal(rejectedFile({ name: "grande.pdf", type: "application/pdf", size: 16 * 1024 * 1024 }), "grande demais (até 15 MB)");
    assert.equal(rejectedFile(null), "Nenhum arquivo");
    assert.deepEqual(Object.keys(LABELS), ["conta", "manutencao", "remedio"]);
    // Guardado às 02:00 em UTC, no relógio da casa (São Paulo) ainda é o dia anterior
    const nightTime = new Date(2026, 11, 26, 23, 30);
    assert.deepEqual([dayOf(nightTime.toISOString()), dayOf("2026-12-26"), dayOf(""), dayOf("xTx")], ["26/12/2026", "26/12/2026", "", ""]);
  });
  it("as sugestões: os campos do tipo, sem as observações; no Editar, a próxima vez; os lembretes da garantia e da receita", () => {
    const account = suggestionsOf("conta", { title: "Luz", value: 187.4, date: "2026-12-10", repeat: "monthly", notes: "Código 123" }, { titulo: "Luz" }, { mode: "edit", title: "Luz" });
    assert.deepEqual(account.map((x) => [x.label, x.texto]), [["Valor", "R$\u00a0187,40"], ["Vencimento", "10/12/2026"], ["Repete", "Todo mês"]]);
    assert.ok(!account.some((x) => x.muda && "notes" in x.muda), "o que está escrito no arquivo não vai para as observações");
    const m = suggestionsOf("manutencao", { title: "Trocar o filtro", every_n: 6, every_unit: "meses", last: "2026-06-01", warranty_until: "2028-01-10" }, { titulo: "Trocar o filtro" }, { mode: "edit", title: "Trocar o filtro", every: { n: 6, unit: "meses" } }, "2026-12-13");
    assert.deepEqual(m.map((x) => x.label), ["A cada", "Próxima vez", "Garantia até"]);
    assert.deepEqual(m[1].muda, { date: "2026-12-01" });
    assert.deepEqual(m[2].lembrete, { summary: "Fim da garantia: Trocar o filtro", date: "2028-01-10" });
    const newItem = suggestionsOf("manutencao", { title: "Filtro", every_n: 6, every_unit: "meses", last: "2026-06-01", warranty_until: "2026-01-01" }, {}, { mode: "add", title: "" }, "2026-12-13");
    assert.deepEqual(newItem.map((x) => x.label), ["Nome", "A cada", "Feito pela última vez"], "a garantia vencida: sem lembrete");
    const r = suggestionsOf("remedio", { title: "Cálcio", dose: "1 comprimido", times: ["08:00"], days: 30, valid_until: "2027-02-01" }, { titulo: "Cálcio" }, null, "2026-12-13");
    assert.deepEqual(r.map((x) => x.label), ["Dose", "Por quanto tempo", "Receita vale até"]);
    assert.equal(r[2].lembrete.summary, "Renovar a receita: Cálcio");
    assert.deepEqual(suggestionsOf("conta", null), []);
  });
});

describe("os Anexos na janela do item", () => {
  it("só na conta, na manutenção e no remédio; guardar, a lista, Baixar e Apagar com a confirmação", async () => {
    const app = await newApp();
    assert.doesNotMatch(text(sheet(app, WATER_PLANTS)), /Anexos/);
    assert.doesNotMatch(text(sheet(app, DINNER)), /Anexos/);
    for (const e of [ACCOUNT, FILTER, CALCIUM]) assert.doesNotMatch(text(dialog(app, e)), /Anexos|Escolher arquivo/, "1.202.0: só no Editar");
    let v = sheet(app, ACCOUNT);
    assert.match(text(v), /Anexos Carregando…/);
    await waits(5);
    v = sheet(app, ACCOUNT);
    assert.equal(text(v), "Anexos Escolher arquivo Tirar foto", "1.206.5: sem seletor de etiqueta");
    assert.match(render(v).html, /accept="application\/pdf,image\/jpeg,image\/png,image\/webp"/);
    assert.match(render(v).html, /capture="environment"/);
    await app._attChose(choose(pdf("fatura dezembro.pdf"), new File([Buffer.from("x")], "nota.docx", { type: "application/msword" })), app._eventAttachments(ACCOUNT));
    assert.ok(app.toasts.includes("nota.docx: só PDF, JPG, PNG ou WebP"));
    v = sheet(app, ACCOUNT);
    assert.match(text(v), /Anexos · 1 fatura dezembro\.pdf PDF · 1 KB · \d{2}\/\d{2}\/\d{4} Baixar Ler com a IA/);
    const [a] = (await app.api.anexos("calendar.casa|u-luz")).anexos;
    assert.equal(a.rotulo, undefined);
    assert.equal(a.dia, "2026-12-20");
    assert.match(render(v).html, /download="fatura dezembro\.pdf"/);
    // Apagar: pergunta antes
    finds(v, /^Apagar fatura dezembro\.pdf$/).on.click();
    v = sheet(app, ACCOUNT);
    assert.match(text(v), /Apagar fatura dezembro\.pdf\? Não volta\. Cancelar Apagar/);
    finds(v, /^Cancelar$/).on.click();
    assert.match(text(sheet(app, ACCOUNT)), /fatura dezembro\.pdf PDF/);
    finds(sheet(app, ACCOUNT), /^Apagar fatura dezembro\.pdf$/).on.click();
    await controls(sheet(app, ACCOUNT)).find((c) => c.text === "Apagar" && /danger/.test(c.attrs)).on.click();
    assert.deepEqual((await app.api.anexos("calendar.casa|u-luz")).anexos, []);
    assert.ok(app.toasts.includes("fatura dezembro.pdf: apagado"));
    // até 6
    for (let i = 0; i < 6; i++) await app._attChose(choose(photo(`foto ${i}.jpg`)), app._eventAttachments(ACCOUNT));
    v = sheet(app, ACCOUNT);
    assert.match(text(v), /Anexos · 6/);
    assert.equal(finds(v, /^Escolher arquivo$/), undefined, "cheio: sem o escolher");
    await app._attChose(choose(photo()), app._eventAttachments(ACCOUNT));
    assert.ok(app.toasts.includes("Até 6 anexos por item: apague um antes"));
  });

  it("Ler com a IA: só com o Usar IA; as sugestões marcadas uma a uma; Usar abre o Editar com elas; o lembrete vira evento", async () => {
    const app = await newApp();
    const ctx = app._eventAttachments(FILTER);
    app._attState(ctx);
    await waits(5);
    await app._attChose(choose(pdf("nota.pdf")), ctx);
    app.api.prefs.app.ai_off = true;
    app._prefs = { ...(app._prefs || {}), app: { ...((app._prefs || {}).app || {}), ai_off: true } };
    assert.doesNotMatch(text(sheet(app, FILTER)), /Ler com a IA/, "Usar IA desligado: sem o botão");
    app._prefs.app.ai_off = false;
    const read = finds(sheet(app, FILTER), /^Ler com a IA$/);
    assert.ok(read);
    await read.on.click();
    let v = sheet(app, FILTER);
    assert.match(text(v), /A IA sugere \(marque o que usar\): Nome Trocar o filtro de água A cada 6 meses Próxima vez .* Garantia até .* criar um lembrete no dia Agora não Usar a marcada/);
    assert.doesNotMatch(text(v), /Refil/, "sem as observações");
    const use = () => controls(sheet(app, FILTER)).find((c) => /^Usar/.test(c.text || ""));
    assert.match(use().attrs, /disabled/, "nada marcado: o Usar não vai");
    const speakers = controls(v).filter((c) => c.tag === "input" && /checkbox/.test(c.attrs));
    speakers[1].on.change({ target: { checked: true } });
    speakers[3].on.change({ target: { checked: true } });
    assert.match(text(sheet(app, FILTER)), /Usar as 2/);
    const createdList = [];
    app.api.createEvent = async (cal, ev) => createdList.push([cal, ev]);
    await use().on.click();
    assert.equal(createdList.length, 1);
    assert.equal(createdList[0][0], "calendar.casa");
    assert.match(createdList[0][1].summary, /^Fim da garantia: Trocar o filtro$/);
    assert.equal(app._sheet, "form", "o Editar, para conferir e salvar");
    assert.deepEqual(app._form.every, { n: 6, unit: "meses" });
    assert.ok(app.toasts.some((t) => /Lembrete criado; confira e salve/.test(t)));
  });

  it("Mandar ao Gemini Notebook: só com o CorrerIA conectado; a receita só com a chave de Opções › Anexos", async () => {
    const app = await newApp();
    const account = app._eventAttachments(ACCOUNT);
    app._attState(account);
    await waits(5);
    await app._attChose(choose(pdf()), account);
    assert.doesNotMatch(text(sheet(app, ACCOUNT)), /Mandar ao Gemini Notebook/);
    app.api.notebook = true;
    app._anxSt = null;
    sheet(app, ACCOUNT);
    await waits(5);
    const doSend = finds(sheet(app, ACCOUNT), /^Mandar ao Gemini Notebook$/);
    assert.ok(doSend);
    await doSend.on.click();
    assert.match(text(sheet(app, ACCOUNT)), /Na fila do Gemini Notebook/);
    // a receita
    const rem = app._eventAttachments(CALCIUM);
    app._attState(rem);
    await waits(5);
    await app._attChose(choose(photo("receita.jpg")), rem);
    let v = sheet(app, CALCIUM);
    assert.match(text(v), /Anexos · 1 receita\.jpg JPG/);
    assert.doesNotMatch(text(v), /Mandar ao Gemini Notebook/);
    assert.match(text(v), /Para mandar a receita ao Gemini Notebook: Mais › Configurações › Opções › Anexos\./);
    app.api.prefs.app.notebook_receitas = true;
    app._anxSt = null;
    sheet(app, CALCIUM);
    await waits(5);
    v = sheet(app, CALCIUM);
    assert.ok(finds(v, /^Mandar ao Gemini Notebook$/));
  });
});

describe("os Anexos no formulário e no Paguei", () => {
  it("no Adicionar: os escolhidos ficam na janela e vão depois de salvar, para o item novo", async () => {
    const app = await newApp();
    app._openKindForm({ kind: "conta" });
    Object.assign(app._form, { title: "IPTU", value: "300,00", cal: "calendar.casa", date: "2027-01-10" });
    app._attNew(choose(pdf("iptu.pdf")));
    assert.match(text(app._renderKindForm()), /Anexos · 1 iptu\.pdf 1 KB · vai junto ao salvar/);
    finds(app._renderKindForm(), /^Tirar iptu\.pdf$/).on.click();
    assert.deepEqual(app._form.anexosNovos, []);
    app._attNew(choose(pdf("pago.pdf")));
    assert.equal(app._form.anexosNovos[0].rotulo, "");
    const requests = [];
    const attach = app.api.anexar.bind(app.api);
    app.api.anexar = (q, f) => (requests.push(q), attach(q, f));
    await app._saveKindForm();
    for (let i = 0; i < 50 && !requests.length; i++) await waits(5);
    await waits(5);
    assert.equal(requests[0].cal, "calendar.casa");
    assert.equal(requests[0].titulo, "IPTU");
    assert.equal(requests[0].rotulo, "");
    assert.ok(app.toasts.includes("Anexo salvo"));
    // rotina: sem a seção
    app._openKindForm({ kind: "rotina" });
    assert.doesNotMatch(text(app._renderKindForm()), /Anexos/);
  });

  it("fechar com só o arquivo ou só o cômodo escolhido pergunta antes; tirado de novo, fecha direto", async () => {
    const app = await newApp();
    app._openKindForm({ kind: "conta" });
    app._attNew(choose(pdf("iptu.pdf")));
    app._requestClose();
    assert.deepEqual([app._sheet, app._leaving], ["form", true]);
    app._leaving = false;
    app._setForm({ anexosNovos: [] });
    assert.equal(app._hasChanged(), false);
    for (const opens of [() => app._openKindForm({ kind: "rotina" }), () => app._openKindForm({ ev: FILTER }), () => app._openTodoForm()]) {
      opens();
      assert.equal(app._hasChanged(), false);
      app._setForm({ rooms: ["sala"], room: "sala" });
      assert.equal(app._hasChanged(), true);
    }
    app._openTodoForm();
    app._setForm({ equips: ["ar"] });
    assert.equal(app._hasChanged(), true);
  });

  it("no Editar: a seção do item; mudar de calendário leva os anexos", async () => {
    const app = await newApp();
    app._openKindForm({ ev: FILTER });
    const ctx = app._formAttachments(app._form);
    assert.equal(ctx.chave, "calendar.casa|u-filtro");
    app._renderKindForm();
    await waits(5);
    await app._attChose(choose(pdf("manual.pdf")), ctx);
    assert.match(text(app._renderKindForm()), /Anexos · 1 manual\.pdf PDF/);
    // Quem leva é o servidor, na mesma ordem que muda o evento
    app.api.model.create("calendar.casa", { ...FILTER.raw, summary: "Trocar o filtro" });
    app.api.model.calendars["calendar.casa"].events.at(-1).uid = "u-filtro";
    app._setForm({ cal: "calendar.pessoal" });
    await app._saveKindForm();
    assert.equal(app.toasts.at(-1), "Manutenção movida para Pessoal");
    const { uid } = app.api.model.calendars["calendar.pessoal"].events.at(-1);
    assert.deepEqual([...app.api._att()].filter(([, l]) => l.some((a) => a.nome === "manual.pdf")).map(([k]) => k), [`calendar.pessoal|${uid}`]);
  });

  it("o Paguei de uma conta do calendário: anexar o comprovante? (Agora não pula)", async () => {
    const app = await newApp();
    await app._check({ key: "calendar.casa|u-luz|2026-12-20", summary: "Conta de luz" }, "conta");
    assert.equal(app._sheet, "comprovante");
    let v = app._renderReceiptSheet();
    assert.match(text(v), /Comprovante Conta de luz está paga\. Quer anexar o comprovante\? Escolher arquivo Tirar foto Agora não/);
    await app._attReceipt(choose(pdf("pix.pdf")));
    const [a] = (await app.api.anexos("calendar.casa|u-luz")).anexos;
    assert.deepEqual([a.nome, a.rotulo, a.dia], ["pix.pdf", "comprovante", "2026-12-20"]);
    assert.ok(app.toasts.includes("Comprovante anexado"));
    assert.notEqual(app._sheet, "comprovante");
    // o remédio não pergunta; Agora não fecha
    await app._check({ key: "calendar.casa|u-luz|2026-12-21", summary: "Conta de luz" }, "conta");
    v = app._renderReceiptSheet();
    await finds(v, /^Agora não$/).on.click();
    assert.notEqual(app._sheet, "comprovante");
  });

  it("Opções › Anexos: Permitir mandar receitas ao Gemini Notebook, desligado de início", async () => {
    const app = await newApp();
    const v = app._renderOptions();
    assert.match(text(v), /Anexos Permitir mandar receitas ao Gemini Notebook Envia a receita e a bula dos remédios ao Gemini Notebook, pelo CorrerIA\./);
    const key = controls(v).find((c) => c.tag === "input" && /aria-label="Permitir mandar receitas ao Gemini Notebook"/.test(c.attrs));
    assert.ok(key);
    const savedItems = [];
    app._saveAppPrefs = (p) => savedItems.push(p);
    key.on.change({ target: { checked: true } });
    key.on.change({ target: { checked: false } });
    assert.deepEqual(savedItems, [{ notebook_receitas: true }, { notebook_receitas: null }]);
  });
});

describe("os Anexos quando algo falha, e os cantos", () => {
  it("o segundo toque no Apagar não diz que não apagou o que acabou de sair", async () => {
    const app = await newApp();
    const a = { id: "a1", nome: "manual.pdf" };
    app._anxSt = { lista: [a, { id: "a2", nome: "nota.pdf" }], apagar: "a1" };
    let there = true;
    app.api.apagarAnexo = async () => {
      await waits(5);
      if (!there) throw new Error("Esse anexo não existe mais");
      there = false;
    };
    await Promise.all([app._attDelete(a), app._attDelete(a)]);
    assert.deepEqual([app.toasts, app._anxSt.lista.map((x) => x.id), app._anxSt.apagar], [["manual.pdf: apagado"], ["a2"], null]);
    there = true;
    await app._attDelete({ id: "a2", nome: "nota.pdf" });
    assert.equal(app.toasts.at(-1), "nota.pdf: apagado", "o próximo apaga");
  });
  it("as peças com o que falta: sem tamanho, sem tipo, sem data, sem motivo", () => {
    assert.equal(textSize(undefined), "1 KB");
    assert.equal(formatOf(undefined), "");
    assert.equal(notebookText({ estado: "enviado" }), "Enviado ao Gemini Notebook");
    assert.equal(notebookText({ estado: "erro" }), "O Gemini Notebook não recebeu");
    assert.equal(turnKey(undefined), null);
    assert.equal(rejectedFile({ name: "receita.JPG", type: "", size: 10 }), "", "sem o tipo, vale o nome");
    assert.equal(rejectedFile({ name: "", type: "", size: 10 }), "só PDF, JPG, PNG ou WebP");
    const account = suggestionsOf("conta", { repeat: "yearly" }, {}, null);
    assert.deepEqual(account.map((x) => x.texto), ["Todo ano"]);
    const rem = suggestionsOf("remedio", { title: "Ômega", times: ["08:00", "20:00"], date: "2026-12-20" }, {}, { mode: "add" }, "2026-12-13");
    assert.deepEqual(rem.map((x) => x.label), ["Nome", "Horários", "Começa"]);
    const m = suggestionsOf("manutencao", { last: "2026-06-01" }, { every: { n: 1, unit: "anos" } }, { mode: "edit" }, "2026-12-13");
    assert.deepEqual(m.map((x) => [x.label, x.texto]), [["Próxima vez", "01/06/2027 (a última foi em 01/06/2026)"]]);
  });

  it("a lista que não vem, guardar, apagar, ler, usar e mandar que falham: a mensagem, e a janela segue", async () => {
    const app = await newApp();
    const ctx = app._eventAttachments(ACCOUNT);
    const failure = (msg, code) => async () => {
      const e = new Error(msg);
      if (code) e.code = code;
      throw e;
    };
    const attachments = app.api.anexos.bind(app.api);
    app.api.anexos = failure("sem rede");
    app._attState(ctx);
    await waits(5);
    assert.match(text(sheet(app, ACCOUNT)), /Anexos Não abri os anexos: sem rede Escolher arquivo/);
    app.api.anexos = attachments;
    app._anxSt = null;
    app._attState(ctx);
    app._anxSt = null; // a resposta chega para uma janela que já fechou: nada muda
    await waits(5);
    assert.equal(app._anxSt, null);
    app._attState(ctx);
    await waits(5);
    await app._attChose({ target: null }, ctx);
    await app._attChose(choose({ name: "", type: "text/plain", size: 3 }), ctx);
    assert.ok(app.toasts.includes("Arquivo: só PDF, JPG, PNG ou WebP"));
    const attach = app.api.anexar.bind(app.api);
    app.api.anexar = failure("cheio");
    await app._attChose(choose(pdf()), ctx);
    assert.ok(app.toasts.some((t) => /cheio/.test(t)));
    app.api.anexar = attach;
    await app._attChose(choose(pdf()), ctx);
    const [a] = app._anxSt.lista;
    app.api.apagarAnexo = failure("ocupado");
    await app._attDelete(a);
    assert.ok(app.toasts.includes("Não apaguei: ocupado"));
    assert.equal(app._anxSt.lista.length, 1);
    const readAttachment = app.api.lerAnexo.bind(app.api);
    app.api.lerAnexo = failure("desligada", "ai_off");
    await app._attRead(a, ctx);
    assert.ok(app.toasts.includes("A IA está desligada em Mais › Configurações › Integrações"));
    app.api.lerAnexo = failure("a IA não respondeu");
    await app._attRead(a, ctx);
    assert.ok(app.toasts.includes("Não li: a IA não respondeu"));
    app.api.lerAnexo = async () => ({ item: { notes: "só isto" } });
    await app._attRead(a, ctx);
    assert.ok(app.toasts.includes("Não achei nada para sugerir nesse arquivo"));
    app.api.anexoNotebook = failure("o CorrerIA não está conectado");
    await app._attSend(a);
    assert.ok(app.toasts.includes("Não consegui mandar ao Gemini Notebook: o CorrerIA não está conectado"));
    // a garantia que não vira lembrete
    app.api.lerAnexo = readAttachment;
    const filterSel = app._eventAttachments(FILTER);
    app._attState(filterSel);
    await waits(5);
    await app._attChose(choose(pdf("nota.pdf")), filterSel);
    app._prefs.app = { ...(app._prefs.app || {}), ai_off: false };
    await app._attRead(app._anxSt.lista[0], filterSel);
    const sug = app._anxSt.sug;
    const i = sug.itens.findIndex((x) => x.lembrete);
    sheet(app, FILTER);
    let v;
    const box = () => controls(sheet(app, FILTER)).filter((c) => c.tag === "input" && /checkbox/.test(c.attrs))[i];
    box().on.change({ target: { checked: true } });
    box().on.change({ target: { checked: false } });
    assert.equal(sug.marcados.size, 0, "desmarcar tira");
    box().on.change({ target: { checked: true } });
    app.api.createEvent = failure("calendário só de leitura");
    await controls(sheet(app, FILTER)).find((c) => /^Usar/.test(c.text || "")).on.click();
    assert.ok(app.toasts.includes("O lembrete não foi: calendário só de leitura"));
    // Agora não: as sugestões saem
    await app._attRead(app._anxSt.lista[0], filterSel);
    v = sheet(app, FILTER);
    finds(v, /^Agora não$/).on.click();
    assert.equal(app._anxSt.sug, null);
  });

  it("no formulário: o arquivo recusado, o sétimo, o anexo que não sobe, o comprovante que falha", async () => {
    const app = await newApp();
    app._openKindForm({ kind: "remedio" });
    app._attNew({ target: null });
    app._attNew(choose(new File([Buffer.from("x")], "bula.txt", { type: "text/plain" })));
    assert.ok(app.toasts.includes("bula.txt: só PDF, JPG, PNG ou WebP"));
    app._attNew(choose(...Array.from({ length: 7 }, (_, i) => photo(`r${i}.jpg`))));
    assert.equal(app._form.anexosNovos.length, 6);
    assert.ok(app.toasts.includes("Até 6 anexos por item"));
    assert.equal(finds(app._renderKindForm(), /^Escolher arquivo$/), undefined, "cheio: sem o escolher");
    assert.equal(app._form.anexosNovos[0].rotulo, "");
    // o anexo que não sobe
    const attach = app.api.anexar.bind(app.api);
    app.api.anexar = async () => {
      throw new Error("grande demais");
    };
    app._form.anexosNovos = app._form.anexosNovos.slice(0, 1);
    await app._attachNew(app._form, { summary: "Cálcio", start: "2026-12-20T08:00:00" });
    assert.ok(app.toasts.includes("Anexei 0 de 1: grande demais"));
    assert.equal(await app._attachNew({ anexosNovos: [] }, {}), 0);
    // o Editar sem anexos mostra a seção
    app.api.anexar = attach;
    app._openKindForm({ ev: FILTER });
    const ctx = app._formAttachments(app._form);
    app._renderKindForm();
    await waits(5);
    await app._attChose(choose(pdf("manual.pdf")), ctx);
    // o comprovante: na janela (o Paguei de dentro do app em janela) não pergunta; o arquivo recusado; o que falha
    app._dialog = true;
    app._requestReceipt({ key: "calendar.casa|u-luz|2026-12-20" });
    app._dialog = false;
    app._requestReceipt({ key: "nada" });
    assert.notEqual(app._sheet, "comprovante");
    app._closeSheet(); // com o Editar aberto, a pergunta não toma o lugar dele
    app._requestReceipt({ key: "calendar.casa|u-luz|2026-12-20" });
    assert.match(text(app._renderReceiptSheet()), /A conta está paga\./);
    await app._attReceipt({ target: { files: [] } });
    await app._attReceipt(choose({ name: "", type: "text/plain", size: 2 }));
    assert.ok(app.toasts.includes("Arquivo: só PDF, JPG, PNG ou WebP"));
    app.api.anexar = async () => {
      throw new Error("grande demais");
    };
    await app._attReceipt(choose(pdf()));
    assert.ok(app.toasts.includes("Não anexei: grande demais"));
    assert.equal(app._sheet, "comprovante");
    assert.equal(app._form.enviando, false);
  });
});

// Os caminhos que faltavam, cada um com o que
// a pessoa vê.
describe("os Anexos: os caminhos que faltavam", () => {
  it("o item sem dia, sem título e sem repetição; a lista que vem vazia; o rótulo que não é do tipo; sem a data", async () => {
    const app = await newApp();
    const noDay = app._eventAttachments({ kind: { kind: "conta" }, uid: "u-x", cal: "calendar.casa", summary: "Água", start: "2026-12-21T08:00:00" });
    assert.deepEqual([noDay.dia, noDay.every], ["2026-12-21", null]);
    assert.equal(app._eventAttachments({ kind: { kind: "conta" }, uid: "u-x", cal: "calendar.casa", summary: "Água" }).dia, "");
    assert.equal(app._eventAttachments({ kind: { kind: "conta" }, uid: "u-x", cal: "calendar.casa", day: "2026-12-22", start: new Date() }).dia, "2026-12-22");
    assert.deepEqual(app._formAttachments({ kind: "conta", mode: "edit", uid: "u-x", origCal: "calendar.casa", title: "Água" }), { chave: "calendar.casa|u-x", tipo: "conta", titulo: "Água", dia: "", cal: "calendar.casa", every: null });
    app.api.anexos = async () => ({});
    const ctx = { chave: "calendar.casa|u-x", tipo: "conta", cal: "calendar.casa" };
    app._attState(ctx);
    await waits(5);
    assert.deepEqual([app._anxSt.lista, app._anxSt.erro, app._anxSt.notebook], [[], "", false]);
    app._anxSt.lista = [{ id: "a1", hash: "h", nome: "velho.pdf", mime: "application/pdf", tamanho: 900, rotulo: "outro" }];
    app._aiOn = null; // sem o Usar IA: sem o Ler com a IA
    const t = text(app._renderAttachments(ctx));
    assert.match(t, /velho\.pdf PDF · 1 KB Baixar/, "sem o rótulo que não é do tipo e sem a data");
    assert.ok(!/Ler com a IA/.test(t));
    delete app._aiOn;
  });

  it("guardar antes de a lista chegar, sem dia nem título; o que falha sem nome; o Anexando…", async () => {
    const app = await newApp();
    const ctx = { chave: "calendar.casa|u-y", tipo: "conta", cal: "calendar.casa" };
    app._anxSt = { chave: ctx.chave, lista: null, notebook: false, receitas: false, rotulo: "boleto", apagar: null, lendo: null, sug: null, mandando: null, enviando: 0 };
    const requests = [];
    app.api.anexar = async (meta) => (requests.push(meta), { anexo: { id: "n1", hash: "h", nome: "x.pdf", mime: "application/pdf", tamanho: 10 } });
    await app._attChose(choose(pdf()), ctx);
    assert.deepEqual([requests[0].dia, requests[0].titulo, app._anxSt.lista.length], ["", "", 1]);
    app.api.anexar = async () => {
      throw new Error("sem espaço");
    };
    await app._attChose(choose({ name: "", type: "application/pdf", size: 5 }), ctx);
    assert.ok(app.toasts.includes("Não anexei o arquivo: sem espaço"));
    assert.match(text(app._attButtons(() => {}, true)), /Anexando… Tirar foto/);
  });

  it("apagar antes de a lista chegar; apagar o que tem as sugestões abertas (elas fecham) e o outro (elas ficam)", async () => {
    const app = await newApp();
    const ctx = { chave: "calendar.casa|u-z", tipo: "conta", cal: "calendar.casa" };
    app._anxSt = { chave: ctx.chave, lista: null, rotulo: "boleto", sug: null, enviando: 0 };
    app.api.apagarAnexo = async () => ({ ok: true });
    await app._attDelete({ id: "a1", nome: "a.pdf" });
    assert.deepEqual(app._anxSt.lista, []);
    app._anxSt.lista = [{ id: "a1", nome: "a.pdf" }, { id: "a2", nome: "b.pdf" }];
    app._anxSt.sug = { id: "a1", itens: [], marcados: new Set() };
    await app._attDelete({ id: "a2", nome: "b.pdf" });
    assert.equal(app._anxSt.sug.id, "a1", "as sugestões do outro ficam");
    await app._attDelete({ id: "a1", nome: "a.pdf" });
    assert.equal(app._anxSt.sug, null);
    assert.ok(app.toasts.includes("b.pdf: apagado"));
  });

  it("Usar: só lembretes (um e dois), os campos com dois lembretes; Mandar sem o estado de volta", async () => {
    const app = await newApp();
    const ctx = { chave: "calendar.casa|u-w", tipo: "manutencao", cal: "calendar.casa", ev: FILTER };
    const createdList = [];
    app.api.createEvent = async (cal, e) => createdList.push([cal, e.summary]);
    const use = async (items, f = null) => {
      app._anxSt = { chave: ctx.chave, lista: [], sug: { id: "a1", itens: items, marcados: new Set(items.map((_, i) => i)) } };
      await app._attUse(ctx, f);
    };
    const remindersIn = (n) => ({ label: "Garantia até", texto: "10/01/2028", lembrete: { summary: `Fim da garantia ${n}`, date: "2028-01-10" } });
    await use([remindersIn(1)]);
    assert.equal(app.toasts.at(-1), "Lembrete criado");
    await use([remindersIn(1), remindersIn(2)]);
    assert.equal(app.toasts.at(-1), "2 lembretes criados");
    await use([remindersIn(1), remindersIn(2), { label: "A cada", texto: "6 meses", muda: { every_n: 6 } }]);
    assert.equal(app.toasts.at(-1), "2 lembretes criados; confira e salve");
    await use([{ label: "A cada", texto: "6 meses", muda: { every_n: 6 } }]);
    assert.equal(app.toasts.at(-1), "confira e salve", "só os campos: sem lembrete");
    assert.equal(createdList.length, 5);
    app._anxSt = { lista: [], mandando: null };
    app.api.anexoNotebook = async () => ({});
    const a = { id: "a1", nome: "nota.pdf" };
    await app._attSend(a);
    assert.deepEqual(a.notebook, { estado: "na_fila" });
  });

  it("o Lendo… no botão; no Adicionar, o escolhido sem tipo e o de foto", async () => {
    const app = await newApp();
    const ctx = { chave: "calendar.casa|u-v", tipo: "conta", cal: "calendar.casa" };
    app._anxSt = { chave: ctx.chave, lista: [{ id: "a1", hash: "h", nome: "conta.pdf", mime: "application/pdf", tamanho: 10, em: "2026-12-10T10:00:00-03:00" }], notebook: false, receitas: false, rotulo: "boleto", apagar: null, lendo: "a1", sug: null, mandando: null, enviando: 0 };
    app._aiOn = () => true;
    assert.match(text(app._renderAttachments(ctx)), /Lendo…/);
    delete app._aiOn;
    const noKind = { name: "carne.pdf", type: "", size: 2048 };
    const t = text(app._renderNewAttachments({ kind: "conta", anexosNovos: [{ file: noKind, rotulo: "boleto" }, { file: photo("pix.jpg"), rotulo: "comprovante" }] }));
    assert.match(t, /carne\.pdf Boleto · 2 KB · vai junto ao salvar/);
    assert.match(t, /pix\.jpg Comprovante/);
  });

  it("depois do Salvar: nada escolhido; dois que vão para o mesmo item; o servidor sem a chave; um de dois que falha", async () => {
    const app = await newApp();
    const ev = { summary: "IPTU", start: "2027-02-10" };
    assert.equal(await app._attachNew({ kind: "conta", cal: "calendar.casa" }, ev), 0);
    const where = [];
    app.api.anexar = async (meta) => (where.push(meta.chave || `${meta.cal}+${meta.titulo}`), where.length === 1 ? { chave: "calendar.casa|u-iptu" } : {});
    const two = { kind: "conta", cal: "calendar.casa", anexosNovos: [{ file: pdf("a.pdf"), rotulo: "boleto" }, { file: pdf("b.pdf"), rotulo: "boleto" }, { file: pdf("c.pdf"), rotulo: "boleto" }] };
    assert.equal(await app._attachNew(two, ev), 3);
    assert.deepEqual(where, ["calendar.casa+IPTU", "calendar.casa|u-iptu", "calendar.casa|u-iptu"], "o segundo e o terceiro vão para o item achado");
    assert.equal(app.toasts.at(-1), "3 anexos salvos");
    app.api.anexar = async () => ({ chave: "calendar.casa|u-iptu" });
    await app._attachNew({ ...two, anexosNovos: two.anexosNovos.slice(0, 1) }, ev);
    assert.equal(app.toasts.at(-1), "Anexo salvo");
  });

  it("mudar de calendário com a janela ainda sem a lista dos anexos: eles vão junto (antes ficavam no item de antes)", async () => {
    const app = await newApp();
    app.api.model.create("calendar.casa", { ...FILTER.raw, summary: "Trocar o filtro" });
    app.api.model.calendars["calendar.casa"].events.at(-1).uid = "u-filtro";
    app.api._att().set("calendar.casa|u-filtro", [{ id: "a", nome: "nota.pdf" }]);
    app._openKindForm({ ev: FILTER });
    app._anxSt = null;
    app._setForm({ cal: "calendar.pessoal" });
    await app._saveKindForm();
    const { uid } = app.api.model.calendars["calendar.pessoal"].events.at(-1);
    assert.deepEqual([app.api._att().has("calendar.casa|u-filtro"), app.api._att().get(`calendar.pessoal|${uid}`).map((a) => a.nome)], [false, ["nota.pdf"]]);
  });

  it("o comprovante: sem lista aberta, a de outra conta e a da mesma (fechar a janela relê); a janela sem formulário", async () => {
    const app = await newApp();
    app.api.anexar = async () => ({ anexo: {} });
    for (const st of [null, { chave: "calendar.casa|u-agua", lista: [] }]) {
      app._requestReceipt({ key: "calendar.casa|u-luz|2026-12-20", summary: "Conta de luz" });
      app._anxSt = st;
      await app._attReceipt(choose(pdf("pix.pdf")));
      assert.deepEqual([app._anxSt, app._sheet], [null, null]);
    }
    app._requestReceipt({ key: "calendar.casa|u-luz|2026-12-20", summary: "Conta de luz" });
    app._anxSt = { chave: "calendar.casa|u-luz", lista: [] };
    await app._attReceipt(choose(pdf("pix.pdf")));
    assert.equal(app._anxSt, null);
    app._form = null;
    assert.match(text(app._renderReceiptSheet()), /A conta está paga\./);
  });
});
