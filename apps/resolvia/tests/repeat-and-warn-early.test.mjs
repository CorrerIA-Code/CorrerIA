// As ideias da página que não têm um arquivo de testes só delas: repetir todo ano e a cada tantos meses, avisar alguns dias antes, os Apagados, o
// backup sozinho, Mais detalhes e o Adiar.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "./_source.mjs";
import path from "node:path";
import { pinned, nextOne, first, following, label, interval, firstMonth } from "../rootfs/app/services/repeat-types.js";
import { Recurring } from "../rootfs/app/services/recurring.js";
import { Store, normalize } from "../rootfs/app/data/store.js";
import { dueToday, dueText, alertSettings, DueAlert } from "../rootfs/app/services/due-alert.js";
import { Stored } from "../rootfs/app/data/deleted.js";
import { appDatabase } from "../rootfs/app/data/tables.js";
import { Backups } from "../rootfs/app/data/data.js";
import { hostOf, render, text, click, labels } from "./_lit.mjs";
import { DataMixin } from "../frontend/src/screens/data-panel.js";
import { screenOf } from "./_panel.mjs";
import { tmpDir, fakeLog, kept, local, flushPromises } from "./_helpers.mjs";

const F = { CREATE: 1, DELETE: 2, UPDATE: 4, DUE_DATE: 16 };
const YEAR = { tipo: "ano", dia: 10, mes: 1 };
const SIX = { tipo: "meses", cada: 6, dia: 10, desde: "2027-01" };

describe("Repetir todo ano e a cada tantos meses", () => {
  it("fixa: o que vale, e o que não vale diz o que vale", () => {
    assert.deepEqual(pinned("ano", null, "10", { mes: "1" }), YEAR);
    assert.deepEqual(pinned("ano", null, 29, { mes: 2 }), { tipo: "ano", dia: 29, mes: 2 });
    assert.throws(() => pinned("ano", null, 10), /mes: de 1 a 12/);
    assert.throws(() => pinned("ano", null, 31, { mes: 4 }), /dia: de 1 a 30/);
    assert.throws(() => pinned("ano", null, 0, { mes: 4 }), /dia: de 1 a 30/);
    assert.deepEqual(pinned("meses", null, "10", { cada: "6", desde: "2027-01" }), SIX);
    for (const each of [1, 121, 2.5]) assert.throws(() => pinned("meses", null, 10, { cada: each, desde: "2027-01" }), /cada: de 2 a 120 meses/);
    assert.throws(() => pinned("meses", null, 32, { cada: 6, desde: "2027-01" }), /dia: de 1 a 31/);
    for (const since of [undefined, "2027-13", "2027-01-10"]) assert.throws(() => pinned("meses", null, 10, { cada: 6, desde: since }), /desde: o mês da primeira vez/);
  });

  it("todo ano: o mesmo dia; o 29 de fevereiro cai no 28 nos anos sem ele", () => {
    assert.deepEqual(["2026-12-25", "2027-01-09", "2027-01-10"].map((d) => nextOne(YEAR, d)), ["2027-01-10", "2027-01-10", "2028-01-10"]);
    assert.equal(first(YEAR, "2027-01-10"), "2027-01-10");
    const leap = { tipo: "ano", dia: 29, mes: 2 };
    assert.deepEqual(["2027-01-01", "2027-02-28", "2028-02-29"].map((d) => nextOne(leap, d)), ["2027-02-28", "2028-02-29", "2029-02-28"]);
  });

  it("a cada seis meses: conta do mês da primeira vez; num mês curto, no último dia", () => {
    assert.deepEqual(["2026-12-25", "2027-01-10", "2027-07-09", "2027-07-10", "2031-03-01"].map((d) => nextOne(SIX, d)), ["2027-01-10", "2027-07-10", "2027-07-10", "2028-01-10", "2031-07-10"]);
    const end = { tipo: "meses", cada: 3, dia: 31, desde: "2026-11" };
    assert.deepEqual(["2026-11-01", "2026-11-30", "2027-02-28"].map((d) => nextOne(end, d)), ["2026-11-30", "2027-02-28", "2027-05-31"]);
    assert.equal(following(SIX, "2027-01-10", "2027-08-02"), "2028-01-10", "feita com meses de atraso: a próxima da conta");
    assert.deepEqual([firstMonth(10, "2026-12-05"), firstMonth(10, "2026-12-11"), firstMonth(31, "2027-02-01")], ["2026-12", "2027-01", "2027-02"]);
  });

  it("como se lê, e de quanto em quanto tempo para a CronologIA", () => {
    assert.deepEqual([YEAR, SIX].map(label), ["todo dia 10 de janeiro", "a cada 6 meses, no dia 10"]);
    assert.deepEqual([YEAR, SIX].map(interval), [365, 180]);
  });

  it("feita, volta com o próximo dia; trocar o jeito tira o que era do outro; o arquivo guarda tudo", async () => {
    const calls = [];
    const store = { rules: {}, prefs: { app: {}, lists: {} }, save() {}, dueFor: () => null };
    const clock = { t: local(2027, 1, 12, 9).getTime() };
    const states = new Map([["todo.casa", { attributes: { supported_features: F.CREATE | F.UPDATE | F.DELETE | F.DUE_DATE } }]]);
    const rec = new Recurring({ ha: { ready: true, send: async (m) => (calls.push(m), {}) }, store, log: fakeLog(), states, now: () => clock.t });
    rec.items.set("todo.casa", [{ uid: "u1", summary: "Trocar o filtro", status: "needs_action", due: "2027-01-10" }]);
    rec.setRule({ entity_id: "todo.casa", uid: "u1", summary: "Trocar o filtro", ...SIX });
    const r = Object.values(store.rules)[0];
    assert.deepEqual([r.tipo, r.cada, r.dia, r.desde, r.days], ["meses", 6, 10, "2027-01", null]);
    rec.process("todo.casa", [{ uid: "u1", summary: "Trocar o filtro", status: "completed", due: "2027-01-10" }]);
    assert.equal(r.next_due, "2027-07-10");
    assert.deepEqual(Object.values(normalize({ rules: { [r.id]: r } }, true).rules).map(({ tipo: kind, cada: each, dia: day, desde: since, next_due: nextDue }) => ({ tipo: kind, cada: each, dia: day, desde: since, next_due: nextDue })), [{ ...SIX, next_due: "2027-07-10" }]);
    rec.setRule({ entity_id: "todo.casa", uid: "u1", summary: "Trocar o filtro", ...YEAR });
    assert.deepEqual([r.tipo, r.mes, "cada" in r, "desde" in r], ["ano", 1, false, false]);
    rec.setRule({ entity_id: "todo.casa", uid: "u1", summary: "Trocar o filtro", days: 3 });
    assert.deepEqual([r.days, "tipo" in r, "mes" in r, "dia" in r], [3, false, false, false]);
    assert.deepEqual(normalize({ rules: { x: { ...r, tipo: "ano", dia: 40, mes: 1 } } }, true).rules, {}, "um arquivo com um dia que não existe");
    await flushPromises();
  });
});

describe("Avisar alguns dias antes", () => {
  const L = (name) => ({ name, features: F.DUE_DATE | 1, prefs: {} });
  const lists = new Map([["todo.casa", L("Casa")]]);
  const itValue = (summary, due) => ({ uid: summary, summary, due, status: "needs_action" });
  const items = new Map([["todo.casa", [itValue("Pagar a luz", "2026-11-06"), itValue("Comprar presente", "2026-11-07"), itValue("Renovar o seguro", "2026-11-09"), itValue("Trocar o filtro", "2026-11-04")]]]);
  const NOW = new Date(2026, 10, 6, 8, 0);

  it("um aviso só: o de hoje, o de daqui a tantos dias (e só esse dia) e os atrasados", () => {
    const d = dueToday(lists, items, NOW, undefined, 1);
    assert.deepEqual([d.today, d.soon].map((x) => x.map((t) => t.summary)), [["Pagar a luz"], ["Comprar presente"]]);
    assert.deepEqual(dueText(d), { title: "📅 Vence hoje", message: "• Pagar a luz\n\nAmanhã:\n• Comprar presente\nE 1 atrasado." });
    assert.equal(dueText(dueToday(lists, items, NOW, undefined, 3)).message, "• Pagar a luz\n\nEm 3 dias:\n• Renovar o seguro\nE 1 atrasado.");
    assert.equal(dueToday(lists, items, NOW).soon.length, 0, "no dia: como sempre");
  });

  it("sem nada para hoje, o título diz quando", () => {
    const soon = [{ summary: "Comprar presente", time: null }];
    assert.deepEqual(dueText({ today: [], late: 0, soon, days: 1 }), { title: "📅 Vence amanhã", message: "• Comprar presente" });
    assert.equal(dueText({ today: [], late: 0, soon: [...soon, ...soon], days: 5 }).title, "📅 Vencem em 5 dias: 2");
  });

  it("a escolha: de 1 a 30 dias; fora disso, no dia; o aviso das 8:00 sai com a véspera mesmo sem nada para hoje", async () => {
    assert.deepEqual([1, 30, 0, 31, undefined].map((n) => alertSettings({ due_alert_days: n }).days), [1, 30, 0, 0, 0]);
    const store = new Store(tmpDir(), fakeLog());
    assert.equal(store.setAppPrefs({ due_alert: true, due_alert_days: 1 }).app.due_alert_days, 1);
    assert.equal(store.setAppPrefs({ due_alert_days: 45 }).app.due_alert_days, undefined);
    assert.throws(() => store.setAppPrefs({ due_alert_days: "1" }), /must be an integer/);
    const notesList = [];
    const ha = {
      ready: true,
      send: async (m) => {
        if (m.type === "get_states") return [{ entity_id: "person.ana", attributes: { friendly_name: "Ana", user_id: "u-ana", device_trackers: ["device_tracker.celular_da_ana"] } }];
        if (m.type === "get_services") return { notify: { mobile_app_celular_da_ana: {} } };
        if (m.domain === "notify") notesList.push(m.service_data);
        return {};
      },
    };
    const sent = {};
    const home = (dueAlertDays) => ({ prefs: { app: { due_alert: true, due_alert_days: dueAlertDays } }, alertSent: (k) => sent[k] || null, markAlert: (k, d) => (sent[k] = d) });
    const so = new Map([["todo.casa", [itValue("Comprar presente", "2026-11-07")]]]);
    const ofIt = (days) => new DueAlert({ ha, store: home(days), lists: () => lists, items: so, log: fakeLog() });
    await ofIt().tick(NOW);
    assert.equal(notesList.length, 0, "só no dia: nada vence hoje");
    delete sent.prazos;
    await ofIt(1).tick(NOW);
    assert.match(notesList[0].title, /Vence amanhã/);
    assert.deepEqual(await ofIt(1).test("u-ana", NOW), { sent: 1, today: 0, soon: 1 });
  });
});

describe("Apagados dos últimos 30 dias", () => {
  const X = (summary) => ({ item: { summary, description: "", due: null, status: "needs_action" }, tinha: { points: 0 } });
  const nobody = () => [];

  it("guarda o mais novo primeiro, no banco; volta dele; faz 30 dias e sai", () => {
    const dir = tmpDir();
    const clock = { t: local(2026, 11, 2).getTime() };
    const g = new Stored(appDatabase(dir, fakeLog()), fakeLog(), { agora: () => clock.t });
    g.didDelete("todo.casa", "Casa", []);
    assert.deepEqual(fs.readdirSync(dir), [], "nada apagado: nada gravado");
    g.didDelete("todo.casa", "Casa", [X("Pagar a luz")]);
    clock.t += 86400000;
    g.didDelete("todo.mercado", "Mercado", [X("Pão"), X("Leite")]);
    const other = new Stored(appDatabase(dir, fakeLog()), fakeLog(), { agora: () => clock.t });
    assert.deepEqual(other.fora(nobody).map((x) => [x.item.summary, x.nome]), [["Pão", "Mercado"], ["Leite", "Mercado"], ["Pagar a luz", "Casa"]]);
    assert.deepEqual(other.fora((l) => (l === "todo.mercado" ? [{ summary: "Pao" }] : [])).map((x) => x.item.summary), ["Leite", "Pagar a luz"], "o que está de novo na lista não aparece");
    clock.t += 29 * 86400000;
    assert.deepEqual(other.fora(nobody).map((x) => x.item.summary), ["Pão", "Leite"]);
    other.limpa();
    assert.equal(kept(dir, "apagados").itens.length, 2);
    other.limpa();
  });

  it("o que voltou sai; a lista que troca de nome no Home Assistant leva os dela; Começar do zero esvazia; todas ficam", () => {
    const g = new Stored(appDatabase(tmpDir(), fakeLog()), fakeLog());
    g.didDelete("todo.casa", "Casa", [X("Pão"), X("Água")]);
    g.voltou("todo.mercado", "Pão");
    g.voltou("todo.casa", "pao");
    assert.deepEqual(g.itens.map((x) => x.item.summary), ["Água"]);
    g.replaceIds({ "todo.outra": "todo.nova" });
    g.replaceIds({ "todo.casa": "todo.lar" });
    assert.equal(g.itens[0].lista, "todo.lar");
    g.didDelete("todo.casa", "Casa", Array.from({ length: 2000 }, (_, i) => X(`Item ${i}`)));
    assert.equal(g.itens.length, 2001, "quem apaga uma lista grande não perde os primeiros");
    const names = () => [];
    g.agora = () => Date.now() + 60 * 86400000;
    assert.equal(g.fora(names).length, 0, "30 dias, o de início");
    g.options = () => ({ apagados_dias: 90 });
    assert.equal(g.fora(names).length, 2001);
    g.agora = () => Date.now() + 9000 * 86400000;
    g.options = () => ({ apagados_dias: 0 });
    assert.equal(g.fora(names).length, 2001, "com o Sempre, nenhum sai");
    g.didDelete("todo.casa", "Casa", [{ ...X("Com foto"), tinha: { photos: ["00112233445566aa.jpg"] } }]);
    assert.deepEqual([...g.files()], ["00112233445566aa.jpg"], "a foto espera com a tarefa");
    g.zerar();
    g.zerar();
    assert.deepEqual(g.itens, []);
  });

  it("duas com o mesmo nome: volta só a escolhida, e a outra continua aqui", () => {
    const due = (summary, day) => ({ ...X(summary), item: { ...X(summary).item, due: day } });
    const days = (g, here = []) => g.fora(() => here.map((summary) => ({ summary }))).map((x) => x.item.due);
    const withThree = () => {
      const g = new Stored(appDatabase(tmpDir(), fakeLog()), fakeLog());
      for (const day of ["2026-11-02", "2026-11-09T10:00:00-03:00", null]) g.didDelete("todo.casa", "Casa", [due("Ligar para a mãe", day)]);
      return g;
    };
    const [a, b] = ["2026-11-02", "2026-11-09T10:00:00-03:00"];
    // o Trazer de volta diz qual é; a que está na lista é outra
    let g = withThree();
    assert.equal(g.voltou("todo.casa", "Ligar para a mãe", { id: g.itens[2].id }).item.due, a);
    assert.deepEqual(days(g, ["Ligar para a mãe"]), [null, b]);
    assert.deepEqual(days(g, ["Ligar para a mãe", "ligar para a mae"]), [], "mais uma, posta fora do app: já está lá");
    // o Desfazer e a escrita outra vez: a do mesmo prazo ou, sem nenhuma, a mais nova
    g = withThree();
    g.voltou("todo.casa", "Ligar para a mãe", { due: "2026-11-09 10:00:00" });
    assert.deepEqual(days(g), [null, a]);
    g.voltou("todo.casa", "Ligar para a mãe", { due: "2027-01-01" });
    assert.deepEqual(days(g, ["Ligar para a mãe", "Ligar para a mãe"]), [a]);
    // uma das duas da lista sai de novo
    g.didDelete("todo.casa", "Casa", [{ ...due("Ligar para a mãe", b), outras: 1 }]);
    assert.deepEqual(days(g, ["Ligar para a mãe"]), [b, a]);
    assert.equal(g.voltou("todo.casa", "Outra"), null);
  });

  it("duas iguais apagadas, uma depois da outra: escrita de novo por fora, as duas saem daqui; a de mesmo nome de outra lista fica", () => {
    const g = new Stored(appDatabase(tmpDir(), fakeLog()), fakeLog());
    const here = { "todo.casa": ["Pilhas"], "todo.mercado": ["Pilhas"] };
    const shown = () => g.fora((l) => here[l].map((summary) => ({ summary }))).map((x) => x.lista);
    g.didDelete("todo.mercado", "Mercado", [{ ...X("Pilhas"), outras: 1 }]);
    g.didDelete("todo.casa", "Casa", [{ ...X("Pilhas"), outras: 1 }]);
    assert.deepEqual(shown(), ["todo.casa", "todo.mercado"]);
    here["todo.casa"] = [];
    g.didDelete("todo.casa", "Casa", [X("Pilhas")]);
    assert.deepEqual(shown(), ["todo.casa", "todo.casa", "todo.mercado"]);
    here["todo.casa"] = ["Pilhas"];
    assert.deepEqual(shown(), ["todo.mercado"]);
  });

  it("uma lista que troca de nome no Home Assistant leva só os dela", () => {
    const g = new Stored(appDatabase(tmpDir(), fakeLog()), fakeLog());
    g.didDelete("todo.casa", "Casa", [X("Água")]);
    g.didDelete("todo.mercado", "Mercado", [X("Pão")]);
    g.replaceIds({ "todo.casa": "todo.lar" });
    assert.deepEqual(g.itens.map((x) => [x.lista, x.item.summary]), [["todo.mercado", "Pão"], ["todo.lar", "Água"]]);
  });

  it("um arquivo de antes estragado ou um cartão que falha só vai para o registro, e o que não se leu não é gravado por cima", () => {
    const dir = tmpDir();
    fs.writeFileSync(path.join(dir, "apagados.json"), "{estragado");
    const log = fakeLog();
    const bank = appDatabase(dir, log);
    const g = new Stored(bank, log);
    assert.deepEqual(g.itens, []);
    assert.match(log.of("warn")[0], /o apagados\.json não abriu .* em antes-do-sqlite/);
    const { ler: read, gravar: write } = bank;
    bank.gravar = () => {
      throw new Error("ENOSPC");
    };
    g.didDelete("todo.casa", "Casa", [X("Pão")]);
    assert.equal(g.itens.length, 1);
    assert.match(log.of("warn").at(-1), /^Não consegui gravar os apagados: ENOSPC/);
    bank.gravar = write;
    bank.gravar("apagados", { itens: [{ id: 1 }, null, { id: "a", em: Date.now(), lista: "todo.casa", item: { summary: "x" }, tinha: {} }] });
    assert.equal(new Stored(bank, log).itens.length, 1, "só os inteiros");
    // não leu ao abrir: junta antes de gravar
    bank.ler = () => {
      throw Object.assign(new Error("EIO: de mentira"), { code: "EIO" });
    };
    const n = new Stored(bank, log);
    assert.match(log.of("warn").at(-1), /^Não consegui ler os apagados: EIO.*Tento de novo antes de gravar\.$/);
    n.didDelete("todo.casa", "Casa", [X("Leite")]);
    assert.deepEqual(kept(dir, "apagados").itens.map((x) => x && x.id), [1, null, "a"], "nada por cima");
    bank.ler = read;
    n.gravar();
    assert.deepEqual(kept(dir, "apagados").itens.map((x) => x.item.summary), ["Leite", "x"]);
    // o banco refeito recebe o que está na memória
    write.call(bank, "apagados", {});
    for (const f of bank.aoRefazer) f();
    assert.equal(kept(dir, "apagados").itens.length, 2);
    // Começar do zero vale também para o que não se leu
    bank.ler = () => {
      throw new Error("EIO");
    };
    const z = new Stored(bank, log);
    z.zerar();
    bank.ler = read;
    assert.deepEqual(kept(dir, "apagados").itens, []);
  });

  it("na tela: a lista, o Trazer de volta com tudo o que ele tinha, e o que a lista não aceita", async () => {
    const Screen = hostOf(DataMixin);
    const x = { id: "a1", em: local(2026, 11, 2, 10).getTime(), lista: "todo.casa", nome: "Casa", ...X("Pagar a luz"), tinha: { points: 5, rooms: ["sala"], regra: { days: 7 } } };
    const without = { ...x, id: "a2", lista: "todo.foi", nome: "Feira" };
    let itemList = [x, without];
    const cameBack = [];
    const notices = [];
    const p = Object.assign(new Screen({ resolvia: { data: { apagados: async () => itemList } } }), {
      _openSheet(name, form) { this._sheet = name; this._form = form; },
      _setForm(m) { this._form = { ...this._form, ...m }; },
      _list: (id) => (id === "todo.casa" ? { id, name: "Casa", features: F.CREATE } : null),
      _dateTime: () => "02/11/2026 10:00",
      _saveStarts(which) { this._setForm({ busy: which }); return { faltou: [] }; },
      _saveEnd: () => p.falta || null,
      _saveHere: () => true,
      _icSave: () => "",
      _haptic() {},
      _givesBack: async (y) => (cameBack.push(y), p.falta !== "nao"),
      _showToast: (t) => notices.push(t),
    });
    await p._openDeleted();
    assert.match(text(p._renderDeleted()), /Apagados.*Pagar a luz Casa · 02\/11\/2026 10:00 Trazer de volta.*Pagar a luz A lista Feira não está mais aqui · 02\/11\/2026 10:00/);
    assert.equal(labels(p._renderDeleted()).filter((l) => l === "Trazer de volta").length, 1);
    itemList = [];
    await p._bringsBack(p._form.list[0]);
    assert.deepEqual([cameBack[0].l.id, cameBack[0].tinha.room, cameBack[0].tinha.regra], ["todo.casa", "sala", { days: 7 }]);
    assert.deepEqual(notices, ["De volta em Casa"]);
    assert.match(text(p._renderDeleted()), /Nada apagado\./);
    p.falta = { oque: "os pontos", porque: "Sem conexão." };
    await p._bringsBack(p._form.list[0] || { ...x });
    assert.match(notices[1], /“Pagar a luz” voltou, mas faltou salvar os pontos\./);
    p._givesBack = async () => false;
    await p._bringsBack({ ...x });
    assert.equal(notices[2], "Sem conexão.");
    p._setForm({ busy: "a1" });
    await p._bringsBack({ ...x });
    assert.equal(notices.length, 3, "um de cada vez");
    p.hass.resolvia.data.apagados = async () => { throw new Error("caiu"); };
    await p._openDeleted();
    assert.match(text(p._renderDeleted()), /O ResolvIA não respondeu\. Tentar de novo$/); // Dizia «O undefined não respondeu.»
  });
});

describe("Criar backup sozinho", () => {
  it("falta quando não há nenhum dos últimos 7 dias, e nunca numa pasta que não grava", (t) => {
    t.mock.timers.enable({ apis: ["Date"], now: local(2026, 11, 2, 9) });
    const share = tmpDir("resolvia-share-");
    const b = new Backups({ dir: share });
    assert.equal(b.falta(), true);
    const f = path.join(share, "resolvia-2026-11-02-0900.zip");
    fs.writeFileSync(f, "x");
    const when = local(2026, 11, 2, 9).getTime();
    fs.utimesSync(f, when / 1000, when / 1000);
    assert.equal(b.falta(when + 6 * 86400000), false);
    assert.equal(b.falta(when + 8 * 86400000), true);
    assert.equal(new Backups({ dir: path.join(f, "nada") }).falta(), false);
  });
});

describe("A janela do item e o Agora", () => {
  const ALL_LISTS = () => ({
    "todo.casa": { nome: "Casa", itens: [{ summary: "Pagar a luz", due: "2026-11-01" }, { summary: "Levar o carro", due: "2026-11-02T08:00:00" }] },
    "todo.mercado": { nome: "Mercado", itens: [] },
  });
  const withScreen = (more = [], app = {}, prefs = {}) => {
    const p = screenOf(ALL_LISTS(), { prefs, app: { repeat_on: true, ...app }, mais: ["_notesOn", "_renderItemSheet", "_renderDetails", "_detailsSays", "_togglesDetails", "_setRepMode", "_setRepDate", "_repDate", "_renderSnoozeSheet", "_toggleCal", "_renderCal", ...more] });
    return Object.assign(p, { _canImport: () => false, _whatIsMissing: () => null, _timeBox: () => null, _haptic() {}, _openSheet: (n, f) => { p._sheet = n; p._form = f; } });
  };
  const titleList = (h) => [...h.matchAll(/class="flabel"[^>]*>(?:<svg[^>]*><\/svg>)?([^<]+)</g)].map((m) => m[1].trim());

  it("a lista de compras é a do carrinho, escolhido ou pelo nome (o dela aqui ou no Home Assistant); as outras têm tarefas", () => {
    const shopping = (prefs) => Object.fromEntries(withScreen([], {}, prefs)._L.map((l) => [l.id, l.shopping]));
    assert.deepEqual(shopping({}), { "todo.casa": false, "todo.mercado": true });
    assert.deepEqual(shopping({ "todo.casa": { icon: "shopping-cart" }, "todo.mercado": { icon: "house" } }), { "todo.casa": true, "todo.mercado": false });
    assert.deepEqual(shopping({ "todo.casa": { name: "Feira", icon: "sem" }, "todo.mercado": { name: "Da Ana" } }), { "todo.casa": true, "todo.mercado": true });
  });

  it("a Nova tarefa: a Tarefa, a Lista e o Prazo; o resto em Mais detalhes, que o aparelho lembra e que fechado diz o que há", () => {
    const p = withScreen();
    p._openAdd("todo.casa");
    let h = render(p._renderItemSheet()).html;
    const [outside, inside] = h.split("detail-fields");
    assert.deepEqual(titleList(outside), ["Tarefa", "Lista", "Prazo"]);
    assert.match(h, /<\/svg>Nova tarefa<\/h3>/);
    p._setForm({ target: "todo.mercado" }); // a lista de compras, escolhida na mesma janela
    assert.match(render(p._renderItemSheet()).html, /<\/svg>Novo item<\/h3>[\s\S]*<\/svg>Item<\/span>/);
    p._setForm({ target: "todo.casa" });
    assert.ok(titleList(inside).includes("Repete") && titleList(inside).includes("Observações"), titleList(inside).join(", "));
    assert.match(h, /detail-line"[^>]*aria-expanded="?false/);
    p._setForm({ rmodo: "ano", rdia: 10, rmes: 1, description: "ver o boleto", points: 1 });
    assert.match(text(p._renderItemSheet()), /Mais detalhes · Repete todo dia 10 de janeiro/);
    const row = { getAttribute: () => "false", setAttribute(k, v) { this[k] = v; }, nextElementSibling: { hidden: true } };
    p._togglesDetails(row);
    assert.deepEqual([row["aria-expanded"], row.nextElementSibling.hidden], ["true", false]);
    h = render(p._renderItemSheet()).html;
    assert.match(h, /detail-line"[^>]*aria-expanded="?true/);
    p._togglesDetails({ ...row, getAttribute: () => "true" });
    p.edits("todo.casa", "Pagar a luz");
    assert.doesNotMatch(render(p._renderItemSheet()).html, /detail-line/, "no Editar, os campos como sempre");
    assert.equal(p._renderDetails({}, []), p._renderDetails({}, []), "sem campos, sem a linha");
  });

  it("Repete sem o dia: o Salvar não vai, e embaixo do campo diz o que falta", async () => {
    const p = withScreen(["_toggleRepDay", "_setRepDay"]);
    let saved = 0;
    Object.assign(p, { _saveRight: () => saved++, _whatIsMissing: (field, says) => (p._missing === field ? says : null), _refuse: (field) => (p._missing = field) });
    const tries = async (mode, clear, says) => {
      p._missing = "";
      p._openAdd("todo.casa");
      p._setForm({ summary: "Pôr o lixo" });
      p._setRepMode(mode, 127);
      clear();
      await p._saveItem();
      assert.deepEqual([saved, p._missing], [0, "repete"], mode);
      const h = render(p._renderItemSheet()).html;
      assert.ok(h.includes(says), `${mode}: ${says}`);
      assert.match(h, /data-obrigatorio="?repete/, "é para lá que a tela rola");
    };
    await tries("semana", () => p._form.rdias.forEach((d) => p._toggleRepDay(d, 127)), "Escolha o dia da semana.");
    await tries("mes", () => p._setRepDay(NaN, 127), "Escreva o dia.");
    await tries("ano", () => p._setRepDate({ rdia: NaN }, 127), "Escreva o dia.");
    await tries("meses", () => p._setRepDate({ rcada: NaN }, 127), "Escreva de quantos em quantos meses.");
    await tries("depois", () => p._setForm({ repeatCustom: true, repeat: 0 }), "Escreva de quantos em quantos dias.");
    p._setForm({ repeat: 4 });
    assert.ok(!render(p._renderItemSheet()).html.includes("Escreva de quantos"), "escrito, o aviso sai");
    await p._saveItem();
    p._setRepMode("nao", 127);
    await p._saveItem();
    assert.equal(saved, 2, "com o dia ou sem repetir, salva");
  });

  it("Repete: Todo ano e De meses em meses partem do prazo escolhido; mudou de quantos em quantos, conta de novo", () => {
    const p = withScreen();
    p._openAdd("todo.casa");
    p._setForm({ date: "2027-01-10" });
    p._setRepMode("ano", 127);
    assert.deepEqual(p._repSpec(p._form), YEAR);
    p._setRepDate({ rmes: 2 }, 127);
    p._setRepDate({ rdia: 31 }, 127);
    assert.deepEqual(p._repSpec(p._form), { tipo: "ano", dia: 29, mes: 2 });
    assert.match(text(p._renderItemSheet()), /Nos anos sem 29 de fevereiro, no dia 28\./);
    p._setRepDate({ rdia: 10 }, 127);
    p._setRepMode("meses", 127);
    assert.deepEqual(p._repSpec(p._form), SIX);
    p._setRepDate({ rcada: 1 }, 127);
    assert.deepEqual(p._repSpec(p._form), { tipo: "mes", dia: 10 }, "de um em um é todo mês");
    p._setRepDate({ rcada: 0 }, 127);
    assert.equal(p._repSpec(p._form), null, "o campo vazio não repete");
    // uma regra que já existe: outro prazo à mão não muda a conta; outro número de meses conta do prazo de agora
    p._form = { ...p._form, date: "2027-02-20", dateAuto: false, ...p._repForm(SIX) };
    assert.deepEqual(p._repSpec(p._form), SIX);
    p._setRepDate({ rcada: 4 }, 127);
    assert.deepEqual(p._repSpec(p._form), { ...SIX, cada: 4, desde: "2027-02" });
    assert.deepEqual([YEAR, SIX, { ...SIX, uteis: true }].map((r) => p._ruleSpec({ id: "r1", summary: "x", days: null, ...r })), [YEAR, SIX, { ...SIX, uteis: true }]);
  });

  it("sem prazo, a primeira vez é a próxima que o dia chega, já no Prazo", (t) => {
    t.mock.timers.enable({ apis: ["Date"], now: local(2026, 11, 12, 9) });
    const p = withScreen();
    p._openAdd("todo.casa");
    p._setRepMode("meses", 127);
    assert.deepEqual([p._form.date, p._form.dateAuto, p._repSpec(p._form).desde], ["2026-11-12", true, "2026-11"]);
    p._setRepDate({ rdia: 5 }, 127);
    assert.deepEqual([p._form.date, p._repSpec(p._form).desde], ["2026-12-05", "2026-12"]);
  });

  it("Adiar: só nos Atrasados, o prazo muda na hora com o horário de antes, e o Desfazer devolve", async () => {
    const p = withScreen();
    const l = p._list("todo.casa");
    const it0 = p.item("todo.casa", "Levar o carro");
    assert.doesNotMatch(text(p._renderItem(l, it0, {})), /Adiar/);
    const row = p._renderItem(l, it0, { adiar: true });
    click(row, "Adiar");
    assert.equal(p._sheet, "adiar");
    const names = labels(p._renderSnoozeSheet());
    assert.ok(names.includes("Amanhã") && names.includes("Outra data") && !names.includes("Hoje"), names.join(", "));
    await p._postpone("2026-11-09");
    assert.deepEqual(p.pedidos.at(-1), ["update_item", { item: "todo.casa-1", due_datetime: "2026-11-09 08:00:00" }]);
    assert.equal(p.item("todo.casa", "Levar o carro").due, "2026-11-09T08:00:00");
    assert.match(p.toasts.at(-1), /^Adiado para /);
    await p.undos.at(-1).run();
    assert.deepEqual(p.pedidos.at(-1), ["update_item", { item: "todo.casa-1", due_datetime: "2026-11-02 08:00:00" }]);
    assert.equal(p.item("todo.casa", "Levar o carro").due, "2026-11-02T08:00:00");
  });

  it("Adiar: a tarefa da CronologIA, a lista que não muda e o prazo desligado ficam sem o botão; a que saiu diz", async () => {
    const p = withScreen();
    const l = p._list("todo.casa");
    const it0 = p.item("todo.casa", "Pagar a luz");
    assert.equal(p._canSnooze(l, it0), true);
    assert.equal(p._canSnooze({ ...l, features: 127 & ~F.UPDATE }, it0), false);
    const m = p._mirrored;
    p._mirrored = () => true;
    assert.equal(p._canSnooze(l, it0), false);
    p._mirrored = m;
    p._openSnooze(l, it0);
    p.recusa = (kind) => (kind === "update_item" ? new Error("não quis") : null);
    await p._postpone("2026-11-09");
    assert.equal(p.item("todo.casa", "Pagar a luz").due, "2026-11-01", "não foi: o de antes");
    p._openSnooze(l, { uid: "sumiu", summary: "Sumiu" });
    const before = p.pedidos.length;
    await p._postpone("2026-11-09");
    assert.equal(p.pedidos.length, before);
    assert.equal(p.toasts.at(-1), "Essa tarefa não está mais na lista.");
  });
});
