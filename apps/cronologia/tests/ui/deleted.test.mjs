// CronologIA 1.231.0, Mais › Configurações › Dados: os Apagados e as cópias antigas de rotinas no Google. A casa é inventada.
import { registerHooks } from "node:module";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
registerHooks({ load: (url, ctx, next) => (url.endsWith(".woff2") ? { format: "module", source: `export default ${JSON.stringify(url)};`, shortCircuit: true } : next(url, ctx)) });
globalThis.__APP_VERSION__ = "0.0.0";
const { render, text, click, controls, fakeApi, hostOf } = await import("../_lit.mjs");
const { html } = await import("../../frontend/vendor/lit-all.min.js");
const { HOME, HEALTH } = await import("./_h_models.mjs");
const { DataMixin } = await import("../../frontend/src/screens/settings/data-panel.js");
const { NoticeDataMixin } = await import("../../frontend/src/shared/data-notice.js");
const { DeletedMixin, whatItWas } = await import("../../frontend/src/screens/settings/deleted.js");
const { BackupsMixin } = await import("../../frontend/src/screens/settings/old-copies.js");

const AT = new Date(2026, 11, 20, 21, 40).getTime();
const GARBAGE = { id: "a1", em: AT, cal: HOME.id, calendario: "Casa", tipo: "rotina", summary: "Tirar o lixo", start: "2026-12-01T20:00:00", end: "2026-12-01T20:15:00", rrule: "FREQ=DAILY" };
const PARTY = { id: "b2", em: AT, cal: "calendar.clube", calendario: "Clube", sem: true, tipo: "evento", summary: "Festa da Carla", start: "2027-01-10T16:00:00", end: "2027-01-10T20:00:00" };
const CAME_BACK = { voltaram: 1, haviam: 0, calendario: "Casa", cals: [HOME.id], falhas: [], faltou: [] };

class Screen extends NoticeDataMixin(BackupsMixin(DeletedMixin(hostOf(DataMixin)))) {
  constructor(responses = {}, cals = [HOME, HEALTH]) {
    super(fakeApi({ apagados: () => [GARBAGE, PARTY], trazDeVolta: () => CAME_BACK, ...responses }));
    this.cals = cals;
    this.lidos = [];
    this.ix = {};
    this._entities = { [HOME.id]: { platform: "google" }, [HEALTH.id]: { platform: "google" } };
    this._store = { refresh: (c) => this.lidos.push(c) };
  }
  _ix() { return this.ix; }
  _writable() { return this.cals; }
  _cal(id) { return this.cals.find((c) => c.id === id) || null; }
  _defaultCal() { return this.cals[0].id; }
  _sheetHead(t, back) { return html`<h3>${t}</h3>${back ? html`<button aria-label="Voltar" @click=${back}></button>` : ""}`; }
  _manages() { return this.adm !== false; }
}
const requests = (t, name) => t.api.calls.filter((c) => c[0] === name).map((c) => c.slice(1));
const opened = async (...a) => {
  const t = new Screen(...a);
  await t._openDeleted();
  return t;
};

describe("Dados › Apagados: o cartão", () => {
  it("entre o Backup e o Importar, também para quem não administra; o Ver apagados abre a janela", async () => {
    const t = new Screen();
    const titleList = () => [...render(t._renderDataPanel()).html.matchAll(/<h2>([^<]*)/g)].map((m) => m[1]);
    assert.deepEqual(titleList(), ["Exportar", "Backup na pasta share", "Apagados", "Importar", "Versões anteriores", "Onde ficam os dados", "Começar do zero"]);
    assert.match(text(t._renderDataPanel()), /Apagados Os itens apagados ficam aqui por 30 dias\. Ver apagados/);
    t.adm = false;
    assert.deepEqual(titleList(), ["Exportar", "Backup na pasta share", "Apagados", "Onde ficam os dados"]);
    await click(t._renderDataPanel(), "Ver apagados");
    assert.deepEqual([t._sheet, t._form.list.length], ["apagados", 2]);
  });
});

describe("a janela dos Apagados", () => {
  it("o que era cada um, com o dia em que saiu", () => {
    const was = (x) => whatItWas({ ...GARBAGE, ...x });
    assert.equal(was({}), "Rotina · todo dia às 20:00");
    assert.equal(was({ rrule: undefined, escopo: "vez" }), "Rotina · só 01/12/2026 às 20:00");
    assert.equal(was({ escopo: "proximos" }), "Rotina · todo dia às 20:00, desde 01/12/2026");
    assert.equal(was({ tipo: "conta", start: "2026-12-31", end: "2027-01-01", rrule: "FREQ=MONTHLY;BYMONTHDAY=-1" }), "Conta · todo mês, no último dia");
    assert.equal(was({ tipo: "remedio" }), "Remédio · todo dia às 20:00");
    assert.equal(was({ tipo: "manutencao", rrule: undefined, start: "2026-12-05", end: "2026-12-06" }), "Manutenção · 05/12/2026");
    assert.equal(whatItWas(PARTY), "Compromisso · 10/01/2027 às 16:00");
  });

  it("lendo, a lista (apagada, apagado), vazia e sem resposta", async () => {
    const t = new Screen({ apagados: () => new Promise(() => {}) });
    t._openDeleted();
    assert.equal(text(t._renderDeleted()), "Apagados Carregando…");
    const v = (await opened({ apagados: () => ["rotina", "conta", "manutencao", "remedio", "evento"].map((kind) => ({ ...GARBAGE, tipo: kind, id: kind })) }))._renderDeleted();
    assert.deepEqual(text(v).match(/apagad[oa] em 20\/12\/2026/g), ["apagada em 20/12/2026", "apagada em 20/12/2026", "apagada em 20/12/2026", "apagado em 20/12/2026", "apagado em 20/12/2026"]);
    assert.equal(text((await opened({ apagados: () => [] }))._renderDeleted()), "Apagados Nada apagado nos últimos 30 dias.");
    const s = await opened({ apagados: () => { throw Object.assign(new Error("x"), { code: "unknown" }); } });
    assert.match(text(s._renderDeleted()), /O CronologIA não respondeu\. Tentar de novo/);
    s.api = fakeApi({ apagados: () => [GARBAGE] });
    await click(s._renderDeleted(), "Tentar de novo");
    assert.match(text(s._renderDeleted()), /Tirar o lixo Rotina · todo dia às 20:00 · apagada em 20\/12\/2026 Trazer de volta/);
    // fechada antes de a resposta chegar: não mexe na janela seguinte
    let arrives;
    const f = new Screen({ apagados: () => new Promise((r) => (arrives = r)) });
    const isOpening = f._openDeleted();
    f._openSheet("outra", { a: 1 });
    arrives([GARBAGE]);
    await isOpening;
    assert.deepEqual(f._form, { a: 1 });
  });

  it("Trazer de volta: um toque por vez, os calendários lidos de novo, o aviso e a lista como ficou", async () => {
    let release;
    const t = await opened({ trazDeVolta: () => new Promise((r) => (release = r)) });
    const wasDone = click(t._renderDeleted(), "Trazer de volta: Tirar o lixo");
    const buttons = controls(t._renderDeleted()).filter((c) => /^Trazer de volta:/.test(c.aria));
    assert.deepEqual(buttons.map((b) => [b.text, /\bdisabled/.test(b.attrs)]), [["Trazendo…", true], ["Trazer de volta", true]]);
    await click(t._renderDeleted(), "Trazer de volta: Tirar o lixo");
    assert.equal(requests(t, "trazDeVolta").length, 1, "o segundo toque, enquanto traz, não pede de novo");
    release(CAME_BACK);
    await wasDone;
    assert.deepEqual([requests(t, "trazDeVolta"), t.lidos, t.toasts, t.haptics, t._form.busy], [[[["a1"], ""]], [HOME.id], ["De volta no calendário Casa"], ["success"], ""]);
    assert.equal(requests(t, "apagados").length, 2);
  });

  it("o que o aviso diz: já estava lá, vários, o que falhou, os dias que não ficaram como eram, sem conexão", async () => {
    const says = async (r, ids = ["a1"]) => {
      const t = await opened({ trazDeVolta: r instanceof Error ? r : () => ({ ...CAME_BACK, ...r }) });
      await t._bringsBack(ids);
      return [t.toasts.at(-1), t.haptics.at(-1)];
    };
    assert.deepEqual(await says({ haviam: 1 }), ["Já estava no calendário Casa", "success"]);
    assert.deepEqual(await says({ voltaram: 3, haviam: 3 }), ["Já estavam no calendário Casa", "success"]);
    assert.deepEqual(await says({ voltaram: 3, haviam: 1 }), ["3 de volta no calendário Casa", "success"]);
    assert.deepEqual(await says({ voltaram: 2, cals: [HOME.id, HEALTH.id] }), ["2 de volta", "success"]);
    assert.deepEqual(await says({ cals: ["calendar.novo"], calendario: "Novo" }), ["De volta no calendário Novo", "success"]);
    const failure = { nome: "Regar as plantas", erro: "O Home Assistant não respondeu." };
    assert.deepEqual(await says({ voltaram: 0, falhas: [failure] }), ["O Home Assistant não respondeu.", "warning"]);
    assert.deepEqual(await says({ falhas: [failure] }), ["De volta no calendário Casa, menos “Regar as plantas”: O Home Assistant não respondeu.", "success"]);
    assert.deepEqual(await says({ falhas: [failure, failure] }), ["De volta no calendário Casa, menos 2 itens: O Home Assistant não respondeu.", "success"]);
    assert.match((await says({ faltou: [{ nome: "Casa", eventos: 1, motivo: "dia_a_mais", quais: ["Tirar o lixo em 05/12/2026"] }] }))[0], /^De volta no calendário Casa\. .*Tirar o lixo em 05\/12\/2026/);
    assert.equal((await says(new TypeError("Failed to fetch")))[0], "Sem conexão com o Home Assistant. Tente de novo.");
    assert.equal((await says(Object.assign(new Error("Já voltou, ou passou dos 30 dias."), { code: "not_found" })))[0], "Não consegui trazer de volta: Já voltou, ou passou dos 30 dias.");
  });

  it("o calendário que não existe mais: a pessoa escolhe outro, na mesma janela", async () => {
    const t = await opened();
    click(t._renderDeleted(), "Trazer de volta: Festa da Carla");
    const v = t._renderDeleted();
    assert.match(text(v), /^Trazer de volta O calendário Clube não está mais aqui\. Escolha outro para “Festa da Carla”\. Calendário Casa Saúde Trazer de volta$/);
    assert.match(controls(v).find((c) => c.text === "Casa").attrs, /pick list on/);
    click(v, "Voltar");
    assert.match(text(t._renderDeleted()), /^Apagados Tirar o lixo/);
    click(t._renderDeleted(), "Trazer de volta: Festa da Carla");
    click(t._renderDeleted(), "Saúde");
    t.api = fakeApi({ apagados: () => [GARBAGE], trazDeVolta: () => ({ ...CAME_BACK, cals: [HEALTH.id] }) });
    await click(t._renderDeleted(), "Trazer de volta");
    assert.deepEqual([requests(t, "trazDeVolta"), t.toasts], [[[["b2"], HEALTH.id]], ["De volta no calendário Saúde"]]);
    assert.match(text(t._renderDeleted()), /^Apagados Tirar o lixo/);
    // não deu: continua no passo, com a escolha
    const f = await opened({ trazDeVolta: () => ({ ...CAME_BACK, voltaram: 0, cals: [], falhas: [{ nome: "Festa da Carla", erro: "O Home Assistant não respondeu." }] }) });
    click(f._renderDeleted(), "Trazer de volta: Festa da Carla");
    await click(f._renderDeleted(), "Trazer de volta");
    assert.deepEqual([f._form.escolhe.id, f._form.cal, f.toasts], ["b2", HOME.id, ["O Home Assistant não respondeu."]]);
    // nenhum calendário deixa criar
    const n = await opened({}, []);
    click(n._renderDeleted(), "Trazer de volta: Festa da Carla");
    assert.equal(n._sheet, "nocal");
  });
});

describe("o Desfazer de quem acabou de apagar", () => {
  it("traz de volta o que o servidor guardou, sem abrir a janela; sem nada guardado, não há Desfazer", async () => {
    const t = new Screen({ trazDeVolta: () => ({ ...CAME_BACK, voltaram: 2 }) });
    assert.deepEqual([t._undoDelete(), t._undoDelete([]), t._undoDelete([undefined, ""])], [null, null, null]);
    const d = t._undoDelete(["a1", undefined, "b2"]);
    assert.equal(d.label, "Desfazer");
    await d.run();
    assert.deepEqual([requests(t, "trazDeVolta"), t.toasts, t._sheet, requests(t, "apagados").length], [[[["a1", "b2"], ""]], ["2 de volta no calendário Casa"], null, 0]);
  });
});

describe("as cópias antigas de rotinas no Google", () => {
  const C = [
    { key: `${HOME.id}|c1|2026-10-24`, cal: HOME.id, summary: "Regar as plantas", dia: "2026-10-24" },
    { key: `${HOME.id}|c2|2026-11-02`, cal: HOME.id, summary: "Trocar os lençóis", dia: "2026-11-02" },
  ];
  const with_ = (responses = {}, itemList = C, cals) => {
    const t = new Screen({ copias: () => itemList, tirarCopias: () => ({ sairam: itemList.length, faltam: 0, erro: "" }), ...responses }, cals);
    t.ix = { copias: itemList.map((x) => x.key) };
    return t;
  };
  const card = (t) => text(t._copiesCard());

  it("o cartão só aparece quando há alguma que dá para tirar", () => {
    const without = new Screen();
    assert.deepEqual([card(without), /Limpeza/.test(text(without._renderDataPanel()))], ["", false]);
    assert.equal(card(with_()), "Limpeza do Google 2 cópias antigas de rotinas no Google. Ver as cópias Tirar do Google");
    assert.match(card(with_({}, C.slice(0, 1))), /1 cópia antiga de uma rotina no Google\./);
    assert.match(text(with_()._renderDataPanel()), /Ver apagados Limpeza do Google .* Tirar do Google Importar/);
    // num calendário que não deixa apagar, elas só ficam escondidas
    assert.equal(card(with_({}, C, [{ ...HOME, canDelete: false }])), "");
    // fora do Google, a frase não diz Google
    const other = with_();
    other._entities = { [HOME.id]: { platform: "ms365_calendar" } };
    assert.equal(card(other), "Limpeza do calendário 2 cópias antigas de rotinas no calendário. Ver as cópias Tirar do calendário");
  });

  it("Ver as cópias: o nome e o dia; o calendário, só quando há mais de um", async () => {
    const opens = async (t) => (await click(t._copiesCard(), "Ver as cópias"), text(t._renderBackupCopies()));
    assert.equal(await opens(with_()), "Cópias antigas Ficaram no Google quando a rotina mudou de dia. O CronologIA já esconde todas. Regar as plantas 24/10/2026 Trocar os lençóis 02/11/2026");
    assert.match(await opens(with_({}, [C[0], { ...C[1], cal: HEALTH.id }])), /Regar as plantas 24\/10\/2026 · Casa Trocar os lençóis 02\/11\/2026 · Saúde$/);
    assert.equal(await opens(with_({ copias: () => [] })), "Cópias antigas Nenhuma cópia antiga.");
    const f = with_({ copias: () => { throw new TypeError("Failed to fetch"); } });
    assert.match(await opens(f), /Sem conexão com o Home Assistant\. Tentar de novo/);
    f.api = fakeApi({ copias: () => C });
    await click(f._renderBackupCopies(), "Tentar de novo");
    assert.match(text(f._renderBackupCopies()), /Regar as plantas/);
    const isReading = with_({ copias: () => new Promise(() => {}) });
    isReading._openBackupCopies();
    assert.equal(text(isReading._renderBackupCopies()), "Cópias antigas Carregando…");
  });

  it("Tirar do Google: a confirmação diz quantas; depois, quantas saíram, e quantas faltam se parou no meio", async () => {
    const strip = async (r) => {
      const t = with_(r === undefined ? {} : { tirarCopias: r instanceof Error ? r : () => r });
      click(t._copiesCard(), "Tirar do Google");
      const f = t._form;
      assert.deepEqual([t._sheet, f.title, f.label, f.danger], ["confirm", "Tirar 2 cópias do Google?", "Tirar do Google", true]);
      assert.equal(f.text, "As rotinas de verdade e o que já foi feito ficam como estão.");
      const isGoing = t._form.run();
      assert.equal(t._form.andando, "Tirando…");
      await isGoing;
      return [t.toasts.at(-1), t._sheet, requests(t, "tirarCopias")];
    };
    assert.deepEqual(await strip(), ["2 cópias saíram do Google", null, [[C.map((x) => x.key)]]]);
    assert.equal((await strip({ sairam: 1, faltam: 1, erro: "O Home Assistant não respondeu. Espere um pouco e tente de novo." }))[0], "1 cópia saiu e 1 falta. O Home Assistant não respondeu. Espere um pouco e tente de novo.");
    assert.equal((await strip({ sairam: 0, faltam: 0, erro: "" }))[0], "As cópias já saíram do Google");
    const [notice, dialog] = await strip(new TypeError("Failed to fetch"));
    assert.deepEqual([notice, dialog], ["Sem conexão com o Home Assistant. Tente de novo.", "confirm"]);
    // fechada no meio: o aviso vem, e a janela que a pessoa abriu fica
    let release;
    const t = with_({ tirarCopias: () => new Promise((r) => (release = r)) });
    click(t._copiesCard(), "Tirar do Google");
    const isGoing = t._form.run();
    t._openSheet("outra", { a: 1 });
    release({ sairam: 2, faltam: 0, erro: "" });
    await isGoing;
    assert.deepEqual([t._sheet, t._form, t.toasts], ["outra", { a: 1 }, ["2 cópias saíram do Google"]]);
  });
});
