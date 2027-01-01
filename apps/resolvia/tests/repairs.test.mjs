// O que o servidor guarda (consertos.js), o gasto no GerencIA (gerencia.js) e a tela (frontend/src/screens/who-repaired.js). Gente, valores e telefones
// inventados.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { Once } from "../rootfs/app/services/only-once.js";
import fs from "node:fs";
import path from "node:path";
import { text, click, fire, labels, controls, hostOf, render } from "./_lit.mjs"; // antes da tela: o Lit pede um HTMLElement
import { repairOk, repairsOk, cleanPhone, toApps } from "../rootfs/app/services/repairs.js";
import { Gerencia } from "../rootfs/app/integrations/gerencia.js";
import { Store, normalize } from "../rootfs/app/data/store.js";
import { readFileSync } from "node:fs";
import { checkPhoneCodes, houseDial, setCountry, useHouseDial, usePhoneCodes } from "../rootfs/app/shared/phone-codes.js";
import { RepairsMixin, brlOf, brlBR, brPhone, zapOf, brDay, whichWarranty, guarantees } from "../frontend/src/screens/who-repaired.js";
import { checkConsumerLaw, useConsumerLaw, warrantyDays } from "../rootfs/app/services/consumer-law.js";
import { ExternalMixin } from "../frontend/src/components/external.js";
import { SplitMixin } from "../frontend/src/components/split-tasks.js";
import { StoreMixin } from "../frontend/src/shared/unsaved-changes.js";
import { addDays, ymd } from "../frontend/src/helpers/util.js";
import { html } from "../frontend/vendor/lit-all.min.js";
import { tmpDir, fakeLog, httpServer, closedPort, json } from "./_helpers.mjs";

const LAW = JSON.parse(fs.readFileSync(new URL("../../../shared/tables/consumer-law.json", import.meta.url), "utf8")).data;
useConsumerLaw(LAW);
const HOME = "todo.casa";
const TODAY = ymd(new Date());
const day = (n) => ymd(addDays(new Date(), n));
const one = (m = {}) => ({ id: "aaaaaaaaaaaa", nome: "Carla Refrigeração", fone: "51999991234", valor: 250, data: "2026-11-10", garantia: "2027-02-08", oque: "Trocar a borracha", itens: ["geladeira_1"], gasto: "", em: 1, ...m });

describe("o prazo da lei", () => {
  it("vem da tabela, e a errada não entra", () => {
    checkConsumerLaw(LAW);
    for (const wrong of [null, [], {}, { ...LAW, reclamar_duravel: 0 }, { ...LAW, desistir: "7" }, { ...LAW, reclamar_nao_duravel: 1.5 }, { ...LAW, reclamar_duravel: 99999 }]) assert.throws(() => checkConsumerLaw(wrong), /o prazo/);
  });

  it("a tabela nova muda o botão e a conta", () => {
    useConsumerLaw({ ...LAW, reclamar_duravel: 120 });
    assert.deepEqual([warrantyDays(), guarantees()[0][1], guarantees()[0][2]("2026-08-31"), whichWarranty("2026-08-31", "2026-12-29")], [120, "120 dias", "2026-12-29", "lei"]);
    useConsumerLaw(LAW);
    assert.equal(guarantees()[0][1], "90 dias");
  });
});

describe("o que o servidor guarda", () => {
  it("só com quem fez e o dia; o resto, conferido", () => {
    assert.deepEqual(repairOk({ ...one(), nome: "  Carla   Refrigeração ", fone: "+55 (51) 99999-1234", valor: 249.999, itens: ["geladeira_1", "geladeira_1", "a b", 7] }), one());
    for (const bad of [null, [], {}, one({ nome: " " }), one({ data: "2026-02-30" }), one({ data: "ontem" })]) assert.equal(repairOk(bad), null);
    const c = repairOk({ nome: "Beto", data: "2026-11-10", garantia: "2026-11-09", valor: -3, fone: "123" });
    assert.deepEqual([c.garantia, c.valor, c.fone, c.itens, c.gasto], [null, null, "", [], ""], "a garantia de antes do conserto não vale");
    assert.match(c.id, /^[a-f0-9]{12}$/);
    assert.equal(cleanPhone("051 3333-1234"), "5133331234");
    assert.equal(cleanPhone("+351 912 345 678"), "351912345678");
    assert.equal(cleanPhone(null), "");
  });
  it("o código do telefone é o do país da casa", () => {
    usePhoneCodes(JSON.parse(readFileSync(new URL("../../../shared/tables/phone-codes.json", import.meta.url), "utf8")).data);
    assert.deepEqual([houseDial(), cleanPhone("+1 202 555 0123"), zapOf("+12025550123")], ["55", "+12025550123", "https://wa.me/12025550123"], "o de outro país com onze números não ganha o 55");
    setCountry("PT");
    assert.deepEqual([houseDial(), cleanPhone("912 345 678"), cleanPhone("+351 912 345 678"), zapOf("912345678")], ["351", "912345678", "912345678", "https://wa.me/351912345678"]);
    setCountry("XX");
    assert.equal(houseDial(), "55", "sem país conhecido, o Brasil");
    useHouseDial("351");
    assert.equal(zapOf("912345678"), "https://wa.me/351912345678", "na tela, o que o servidor disse");
    useHouseDial("");
  });
  it("a tabela dos códigos é conferida inteira", () => {
    const { data } = JSON.parse(readFileSync(new URL("../../../shared/tables/phone-codes.json", import.meta.url), "utf8"));
    checkPhoneCodes(data);
    for (const bad of [null, {}, { ...data, paises: { BR: "55" } }, { ...data, paises: { ...data.paises, BR: "54" } }, { ...data, paises: { ...data.paises, xx: "1" } }, { ...data, ddds: [] }, { ...data, ddds: [...data.ddds.slice(1), "1x"] }])
      assert.throws(() => checkPhoneCodes(bad));
  });

  it("a lista, do mais novo para o mais antigo, sem repetir e sem limite", () => {
    const l = repairsOk([one({ id: "11111111" }), one({ id: "22222222", data: "2026-12-01", garantia: null }), one({ id: "11111111", nome: "Outro" }), {}, one({ id: "33333333", em: 5 })]);
    assert.deepEqual(l.map((c) => c.id), ["22222222", "33333333", "11111111"]);
    assert.deepEqual(repairsOk("x"), []);
    const old = { nome: "Carla Refrigeração", fone: "(51) 3333-1234", data: "1999-01-01" };
    const all = repairsOk([old, ...Array.from({ length: 3000 }, () => ({ nome: "Ana", data: "2026-01-01" }))]);
    assert.deepEqual([all.length, all.at(-1).nome, all.at(-1).fone], [3001, "Carla Refrigeração", "5133331234"], "o conserto antigo continua lá, com o telefone");
    assert.deepEqual(toApps([one(), one({ itens: [] })]).map((c) => [c.nome, c.zap, "gasto" in c, "em" in c]), [["Carla Refrigeração", "5551999991234", false, false]], "para o InventarIA, só os de um item");
  });

  it("guarda, muda e apaga; o Começar do zero leva todos", () => {
    const s = new Store(tmpDir("resolvia-consertos-"), fakeLog());
    const c = s.setRepair({ nome: "Carla", data: "2026-11-10" });
    s.setRepair({ ...c, nome: "Carla Souza" });
    assert.deepEqual(s.consertos.map((x) => x.nome), ["Carla Souza"]);
    assert.throws(() => s.setRepair({ nome: "" }), /quem fez/);
    assert.equal(s.delRepair("ffffffff"), false);
    assert.equal(s.delRepair(c.id), true);
    s.setRepair(one());
    assert.equal(s.erase().consertos, 1);
    assert.deepEqual(s.consertos, []);
    assert.deepEqual(normalize({ consertos: { a: 1 } }).consertos, []);
    assert.equal(normalize({ consertos: [one()] }).consertos.length, 1);
  });
});

describe("o gasto no GerencIA", () => {
  const home = (data) => {
    const dir = tmpDir("resolvia-ge-");
    fs.mkdirSync(path.join(dir, "gerencia"));
    fs.writeFileSync(path.join(dir, "gerencia", "integracao.json"), typeof data === "string" ? data : JSON.stringify(data));
    return new Gerencia({ shareDir: dir, log: fakeLog() });
  };

  it("lança pago, no dia do conserto e na categoria de manutenção da casa", async () => {
    const srv = await httpServer((req, res) => (req.method === "GET" ? json(res, 200, { contas: [], categorias: [{ id: "c1", nome: "Mercado" }, { id: "c2", nome: "Manutenção" }] }) : json(res, 200, { ok: true, id: "l77" })));
    try {
      const g = home({ url: srv.url, chave: "segredo-inventado", recebimentos: "/api/integracao/nova" });
      assert.equal(await g.postEntry(one(), "Geladeira"), "l77");
      const [view, newItem] = srv.requests;
      assert.equal(view.url, "/api/integracao/contas?de=2026-11-10&ate=2026-11-10");
      assert.equal(newItem.headers.authorization, "Bearer segredo-inventado");
      assert.deepEqual(JSON.parse(newItem.body), { descricao: "Trocar a borracha · Carla Refrigeração", valor: 250, vencimento: "2026-11-10", pago: true, categoria: "c2", obs: "Geladeira" });
      assert.doesNotMatch(String(newItem.body), /99999/, "o telefone não vai");
    } finally {
      await srv.close();
    }
  });

  it("o texto comprido vai até os 200 que o GerencIA guarda: encolhe o que foi feito, nunca quem fez, e o inteiro vai nas observações", async () => {
    const srv = await httpServer((req, res) => (req.method === "GET" ? json(res, 200, { categorias: [] }) : json(res, 200, { id: "l1" })));
    try {
      const g = home({ url: srv.url, chave: "x", recebimentos: "/api/integracao/nova" });
      const sent = async (repair, room) => {
        await g.postEntry(one(repair), room);
        const { descricao, obs } = JSON.parse(srv.requests.at(-1).body);
        return { descricao, obs };
      };
      const fits = "Trocar a borracha da porta e regular as dobradiças, ".repeat(3).trim(); // passava dos 120
      assert.deepEqual(await sent({ oque: fits }, "Geladeira"), { descricao: `${fits} · Carla Refrigeração`, obs: "Geladeira" });
      const long = "Trocar a borracha da porta, regular as dobradiças e limpar o condensador. ".repeat(5).trim();
      const cut = await sent({ oque: long }, "Geladeira");
      assert.match(cut.descricao, /^Trocar a borracha.*… · Carla Refrigeração$/);
      assert.ok(cut.descricao.length <= 200 && cut.descricao.length > 195, String(cut.descricao.length));
      assert.equal(cut.obs, `${long} · Geladeira`);
      const both = await sent({ oque: long, nome: "Oficina ".repeat(25).trim() }, "");
      assert.match(both.descricao, /^Trocar a borracha.*… · Oficina Oficina.*…$/);
      assert.equal(both.descricao.length <= 200, true);
      assert.equal((await sent({ oque: "a".repeat(4000) }, "Geladeira")).obs.length, 4000);
    } finally {
      await srv.close();
    }
  });

  it("sem a categoria, sem as contas ou com a recusa dele, o motivo certo", async () => {
    let refusal = false;
    const srv = await httpServer((req, res) => (req.method === "GET" ? json(res, 500, {}) : refusal ? json(res, 400, { erro: "Falta o valor." }) : json(res, 200, { ok: true })));
    try {
      const g = home({ url: srv.url, chave: "x", recebimentos: "/api" });
      assert.equal(await g.postEntry(one({ oque: "" })), "sim");
      assert.deepEqual([JSON.parse(srv.requests[1].body).categoria, JSON.parse(srv.requests[1].body).descricao], ["", "Conserto · Carla Refrigeração"]);
      refusal = true;
      await assert.rejects(g.postEntry(one()), /Falta o valor/);
    } finally {
      await srv.close();
    }
  });

  it("o endereço que não abre passa para o outro; o que demorou, não: seria outro gasto", async () => {
    const srv = await httpServer((req, res) => json(res, 200, { ok: true, id: "l1", categorias: [] }));
    const closed = `http://127.0.0.1:${await closedPort()}`;
    try {
      assert.equal(await home({ url: closed, ip_url: srv.url, chave: "x", recebimentos: "/" }).postEntry(one()), "l1");
      assert.equal(srv.requests.filter((r) => r.method === "POST").length, 1);
      const g = home({ url: srv.url, ip_url: srv.url, chave: "x", recebimentos: "/" });
      let n = 0;
      g.pedir = async (u, o) => {
        if (o.method === "GET") return { ok: true, json: async () => ({}) };
        n++;
        throw new Error("The operation was aborted due to timeout");
      };
      await assert.rejects(g.postEntry(one()), /Confira lá se o gasto entrou/);
      assert.equal(n, 1);
    } finally {
      await srv.close();
    }
    await assert.rejects(home({ url: closed, chave: "x", recebimentos: "/" }).postEntry(one()), /não respondeu/);
  });

  it("sem o GerencIA, com a ligação desligada lá ou com o arquivo pela metade: não há onde lançar", async () => {
    for (const d of ["{", {}, { url: "http://x", chave: "x" }]) assert.equal(home(d).info(), null);
    await assert.rejects(home({}).postEntry(one()), /não está ligado/);
  });
});

describe("os números da tela", () => {
  it("o valor, o telefone, o dia e a garantia", () => {
    assert.deepEqual(["1.250,50", "1250.5", "1250", "1.250", "R$ 80,9", "", "abc"].map(brlOf), [1250.5, 1250.5, 1250, 1250, 80.9, 0, 0]);
    assert.equal(brlBR(1250.5).replace(/\s/g, " "), "R$ 1.250,50");
    assert.equal(brlBR(null), "");
    assert.deepEqual([brPhone("51999991234"), brPhone("5133331234"), brPhone("351912345678"), brPhone("")], ["(51) 99999-1234", "(51) 3333-1234", "351912345678", ""]);
    assert.deepEqual([zapOf("51999991234"), zapOf("351912345678")], ["https://wa.me/5551999991234", "https://wa.me/351912345678"]);
    assert.deepEqual([brDay("2026-03-05", "2026"), brDay("2027-03-05", "2026"), brDay(null)], ["05/03", "05/03/2027", ""]);
    assert.deepEqual(guarantees().map(([, , f]) => f("2026-08-31")), ["2026-11-29", "2027-02-28", "2027-08-31"], "o mês curto fica no último dia dele");
    assert.deepEqual([whichWarranty("2026-08-31", "2026-11-29"), whichWarranty("2026-08-31", "2026-12-25"), whichWarranty("2026-08-31", null)], ["lei", "outra", "nao"]);
  });
});

const Screen = hostOf(StoreMixin, RepairsMixin, SplitMixin, ExternalMixin);
function screen(repairs = [one({ data: day(-20), garantia: day(70) })], { gerencia = true, on = true, equips = true } = {}) {
  const t = new Screen(null);
  const didSend = [];
  let no = structuredClone(repairs);
  Object.assign(t, {
    _prefs: { app: { consertos_on: on } },
    _consertos: { consertos: structuredClone(repairs), gerencia },
    _ext: { [HOME]: { "arrumar a geladeira": "Carla Refrigeração", "podar a arvore": true } },
    _sheet: null,
    _form: null,
    toasts: [],
    mandou: didSend,
    _app: (k, d) => t._prefs.app[k] ?? d,
    _equipsOn: () => equips,
    _equipItems: () => [{ id: "geladeira_1", nome: "Geladeira", roomName: "Cozinha" }, { id: "tv_1", nome: "TV", roomName: "Sala" }],
    _equipIdsOf: (l, s) => (s === "Arrumar a geladeira" ? ["geladeira_1"] : []),
    _openSheet: (s, f) => ((t._sheet = s), (t._form = f), t._storeOpened()),
    _closeSheet: () => ((t._sheet = null), (t._form = null)),
    _storeSave: () => "_saveRepair",
    _setForm: (m) => (t._form = { ...t._form, ...m }),
    _showToast: (x, action) => t.toasts.push({ x, acao: action }),
    _haptic() {},
    _whatIsMissing: (c, x) => (t._missing === c ? x : null),
    _noticeSave: (f) => f.erro || null,
    _saveSays: (m) => t._setForm({ erro: "", ...m }),
    _icSave: () => null,
    _secHead: (i, x) => html`<h2>${x}</h2>`,
    _renderCal: (v, pick) => html`<button @click=${() => pick(t.escolhe)}>dia do calendário</button>`,
    updateComplete: Promise.resolve(),
    renderRoot: { querySelector: () => null },
    hass: {
      resolvia: {},
      callWS: async (m) => {
        didSend.push(m);
        if (t.cai) throw t.cai;
        if (m.type.endsWith("/set")) no = [{ ...m.conserto, id: m.conserto.id || "bbbbbbbbbbbb", itens: m.conserto.itens || [], fone: String(m.conserto.fone).replace(/\D/g, "") }, ...no.filter((c) => c.id !== m.conserto.id)];
        if (m.type.endsWith("/del")) no = no.filter((c) => c.id !== m.conserto);
        return { consertos: structuredClone(no), gerencia, ...(t.falhou && m.gasto ? { falhou: t.falhou } : {}) };
      },
    },
  });
  return t;
}
const pause = (ms = 0) => new Promise((r) => setTimeout(r, ms));
const item = (summary) => ({ uid: "u1", summary });

describe("ao concluir um serviço externo", () => {
  it("pergunta quem fez, com o que já se sabe; a garantia começa nos 90 dias da lei", () => {
    const t = screen();
    t._askRepair({ id: HOME }, item("Arrumar a geladeira"), null);
    assert.equal(t._sheet, "conserto");
    const f = t._form;
    assert.deepEqual([f.nome, f.fone, f.oque, f.equips, f.data, f.gar, f.garantia, f.gasto], ["Carla Refrigeração", "(51) 99999-1234", "Arrumar a geladeira", ["geladeira_1"], TODAY, "lei", day(90), true]);
    const v = t._renderRepair();
    assert.match(text(v), /Quem consertou.*Quem fez.*Telefone.*Valor.*O que foi feito.*Equipamento.*Geladeira.*Quando.*Hoje.*Ontem.*Outra data.*Garantia do serviço.*90 dias.*6 meses.*1 ano.*Outra data.*Nenhuma.*prazo da lei/);
    assert.doesNotMatch(text(v), /Lançar no GerencIA/, "sem o valor, não há o que lançar");
  });

  it("não pergunta: a tarefa da casa, a que volta toda semana, com a opção desligada", () => {
    const t = screen();
    t._askRepair({ id: HOME }, item("Lavar a louça"), null);
    t._askRepair({ id: HOME }, item("Podar a árvore"), { tipo: "semana", dias: [1] });
    t._askRepair({ id: HOME }, item("Podar a árvore"), { days: 7 });
    assert.equal(t._sheet, null);
    const off = screen([], { on: false });
    off._askRepair({ id: HOME }, item("Podar a árvore"), null);
    assert.equal(off._sheet, null);
    t._askRepair({ id: HOME }, item("Podar a árvore"), { days: 180 });
    assert.deepEqual([t._sheet, t._form.nome, t._form.fone], ["conserto", "", ""]);
  });

  it("com outra janela aberta (Quem fez?, dos pontos), espera ela fechar", async () => {
    const t = screen();
    t._sheet = "who";
    t._askRepair({ id: HOME }, item("Podar a árvore"), null);
    assert.equal(t._sheet, "who");
    t._sheet = null;
    await pause(500);
    assert.equal(t._sheet, "conserto");
  });

  it("Agora não: fecha sem guardar nada", async () => {
    const t = screen();
    t._askRepair({ id: HOME }, item("Podar a árvore"), null);
    click(t._renderRepair(), "Agora não");
    assert.equal(t._sheet, null);
    assert.deepEqual(t.mandou.map((m) => m.type), ["resolvia/consertos/get"]);
  });
});

describe("a janela", () => {
  it("os campos, o equipamento, o dia e a garantia", () => {
    const t = screen();
    t._openRepair();
    const v = () => t._renderRepair();
    assert.match(text(v()), /Novo conserto/);
    assert.doesNotMatch(text(v()), /Agora não/);
    click(v(), "Carla Refrigeração");
    assert.deepEqual([t._form.nome, t._form.fone], ["Carla Refrigeração", "(51) 99999-1234"], "quem já veio, com o telefone, num toque");
    const target = { value: "R$ 1.2x50,00" };
    controls(v()).filter((c) => c.on.input)[2].on.input({ target: target });
    assert.deepEqual([target.value, t._form.valor], ["1.250,00", "1.250,00"]);
    assert.match(text(v()), /Lançar no GerencIA/);
    click(v(), "Ontem");
    assert.deepEqual([t._form.data, t._form.garantia], [day(-1), day(89)], "a garantia acompanha o dia");
    click(v(), "1 ano");
    assert.equal(t._form.gar, "1a");
    click(v(), "Nenhuma");
    assert.deepEqual([t._form.gar, t._form.garantia], ["nao", null]);
    // Outra data da garantia, pelo calendário
    t._repairCal("garantia");
    t.escolhe = day(200);
    click(v(), "dia do calendário");
    assert.deepEqual([t._form.gar, t._form.garantia, t._form.calOpen], ["outra", day(200), ""]);
    t._repairCal("garantia");
    t.escolhe = day(-9);
    click(v(), "dia do calendário");
    assert.equal(t._form.garantia, day(-1), "nunca antes do conserto");
    // o dia do conserto não passa de hoje, e a garantia que ficou para trás volta à da lei
    t._repairCal("data");
    t.escolhe = day(5);
    click(v(), "dia do calendário");
    assert.deepEqual([t._form.data, t._form.gar], [TODAY, "lei"]);
    t._repairCal("data");
    t._repairCal("data");
    assert.equal(t._form.calOpen, "");
    // o equipamento
    t._setForm({ equipQ: "gela" });
    click(v(), /Geladeira/);
    assert.deepEqual(t._form.equips, ["geladeira_1"]);
    click(v(), "Tirar Geladeira");
    assert.deepEqual(t._form.equips, []);
  });

  it("salva; sem quem fez ou com o telefone sem o DDD, diz o que falta", async () => {
    const t = screen([]);
    t._openRepair();
    await t._saveRepair();
    assert.equal(t._missing, "nome");
    assert.match(text(t._renderRepair()), /Escreva quem fez/);
    t._setForm({ nome: "Beto Chaveiro", fone: "9999-1234" });
    await t._saveRepair();
    assert.match(t._form.erro, /DDD/);
    t._setForm({ fone: "(51) 99999-1234", valor: "120" });
    await t._saveRepair();
    const m = t.mandou.at(-1);
    assert.deepEqual([m.type, m.gasto, m.conserto.nome, m.conserto.valor, m.conserto.garantia], ["resolvia/consertos/set", true, "Beto Chaveiro", 120, day(90)]);
    assert.match(m.conserto.id, /^[a-f0-9]{20}$/, "o novo já vai com o número dele");
    assert.equal(t._sheet, null);
    assert.match(t.toasts.at(-1).x, /foi para o GerencIA/);
  });

  it("o gasto que não foi: o conserto fica guardado, e o aviso diz por quê", async () => {
    const t = screen([]);
    t.falhou = "O GerencIA não respondeu.";
    t._openRepair({ nome: "Beto" });
    t._setForm({ valor: "50" });
    await t._saveRepair();
    assert.equal(t.toasts.at(-1).x, "Conserto guardado, sem o gasto. O GerencIA não respondeu.");
  });

  it("sem conexão: a janela fica aberta, com o que foi escrito", async () => {
    const t = screen([], { gerencia: false });
    t._openRepair({ nome: "Beto" });
    t._setForm({ valor: "50" });
    assert.doesNotMatch(text(t._renderRepair()), /Lançar no GerencIA/, "sem o GerencIA, nem a chave");
    t.cai = Object.assign(new Error("x"), { code: "disconnected" });
    await t._saveRepair();
    assert.deepEqual([t._sheet, t._form.nome, t._form.busy], ["conserto", "Beto", ""]);
    assert.ok(t._form.erro);
    t.cai = null;
    await t._saveRepair();
    assert.deepEqual([t.mandou.at(-1).gasto, t.toasts.at(-1).x], [false, "Conserto guardado"]);
  });

  it("a resposta que se perdeu: o Salvar de novo não guarda o conserto nem lança o gasto em dobro", async () => {
    const t = screen([]);
    const once = new Once();
    const spent = [];
    const answers = t.hass.callWS;
    let lost = true;
    t.hass.callWS = async (m) => {
      const r = await once.faz(m.n, () => (m.gasto && spent.push(m.conserto.valor), answers(m)));
      if (lost) throw Object.assign(new Error("x"), { code: "disconnected" });
      return r;
    };
    t._openRepair({ nome: "Beto" });
    t._setForm({ valor: "350" });
    await t._saveRepair();
    assert.equal(t._sheet, "conserto", "a tela não sabe que foi");
    lost = false;
    await t._saveRepair();
    assert.deepEqual([spent, t._consertos.consertos.length, t._sheet], [[350], 1, null]);
  });

  it("a resposta que se perdeu e o conserto editado depois: vai com o mesmo número, e é um conserto só", async () => {
    const t = screen([]);
    t.cai = Object.assign(new Error("x"), { code: "disconnected" });
    t._openRepair({ nome: "Beto" });
    t._setForm({ valor: "350" });
    await t._saveRepair();
    t.cai = null;
    t._setForm({ valor: "380" });
    await t._saveRepair();
    const sent = t.mandou.filter((m) => m.type === "resolvia/consertos/set").map((m) => m.conserto);
    assert.deepEqual([sent.map((x) => x.valor), sent[0].id === sent[1].id], [[350, 380], true]);
    t._openRepair({ nome: "Ana" });
    t._setForm({ valor: "10" });
    await t._saveRepair();
    assert.notEqual(t.mandou.at(-1).conserto.id, sent[0].id, "outra janela, outro conserto");
  });

  it("o gasto que já tinha ido com outro valor: o aviso manda mudar no GerencIA", async () => {
    const t = screen([]);
    const answers = t.hass.callWS;
    t.hass.callWS = async (m) => ({ ...(await answers(m)), ...(m.type === "resolvia/consertos/set" ? { valor_mudou: true } : {}) });
    t._openRepair({ nome: "Beto" });
    t._setForm({ valor: "380" });
    await t._saveRepair();
    assert.equal(t.toasts.at(-1).x, "Conserto guardado. O gasto já estava no GerencIA com o valor de antes: mude lá também.");
  });

  it("editar: o que já foi para o GerencIA não vai de novo; apagar tem o Desfazer", async () => {
    const t = screen([one({ gasto: "l77" })]);
    t._openRepair(t._repairsList()[0]);
    assert.match(text(t._renderRepair()), /Editar conserto.*O gasto já foi para o GerencIA/);
    assert.equal(t._hasChanged(), false);
    t._repairCal("data");
    assert.equal(t._hasChanged(), false, "abrir o calendário não é mudar");
    await t._saveRepair();
    assert.deepEqual([t.mandou.at(-1).gasto, t.mandou.at(-1).conserto.id], [false, "aaaaaaaaaaaa"]);
    t._consertos = { consertos: [one({ gasto: "l77" })], gerencia: true };
    t._openRepair(t._repairsList()[0]);
    click(t._renderRepair(), "Apagar");
    await pause();
    assert.deepEqual([t._repairsList().length, t.toasts.at(-1).x], [0, "Conserto apagado"]);
    await t.toasts.at(-1).acao.run();
    assert.deepEqual([t.mandou.at(-1).volta, t.mandou.at(-1).conserto.gasto, t._repairsList().length], [true, "l77", 1]);
    t.cai = new Error("x");
    await t.toasts.at(-1).acao.run();
    assert.match(t.toasts.at(-1).x, /não voltou/);
    await t._deletesRepair("aaaaaaaaaaaa");
    assert.match(t.toasts.at(-1).x, /Não consegui apagar/);
    await t._deletesRepair("ffffffffffff");
  });
});

describe("quem chamar de novo", () => {
  it("na tarefa: os nomes de quem já veio e o conserto do mesmo equipamento, com o WhatsApp", () => {
    const t = screen();
    t._form = { ext: true, equips: ["geladeira_1"] };
    const v = t._renderExternalField(t._form);
    assert.match(text(v), /Quem já consertou aqui|Carla Refrigeração/);
    assert.match(render(v).html, /https:\/\/wa\.me\/5551999991234/);
    assert.match(text(v), /Na garantia até/);
    click(v, "Carla Refrigeração");
    assert.equal(t._form.ext, "Carla Refrigeração");
    t._form = { ext: "carla refrigeracao", equips: [] };
    assert.match(text(t._renderExternalField(t._form)), /Trocar a borracha/, "pelo nome de quem faz");
    t._form = { ext: "Beto", equips: ["tv_1"] };
    assert.doesNotMatch(text(t._renderExternalField(t._form)), /WhatsApp/);
    const off = screen(undefined, { on: false });
    off._form = { ext: true, equips: ["geladeira_1"] };
    assert.doesNotMatch(text(off._renderExternalField(off._form)), /Carla/);
  });

  it("Mais › Consertos: cada um com o valor, a garantia e o WhatsApp; o toque abre o Editar", () => {
    const t = screen([one({ data: day(-20), garantia: day(70) }), one({ id: "22222222", nome: "Beto Chaveiro", fone: "", valor: null, oque: "", itens: [], garantia: day(-1), data: day(-91) })]);
    const v = t._renderRepairs();
    assert.match(text(v).replace(/\s+/g, " "), /Carla Refrigeração Trocar a borracha Geladeira · .* R\$ 250,00 Na garantia até .* WhatsApp Beto Chaveiro .* A garantia acabou em/);
    assert.equal(t._repairsStatus().text, "2 consertos · 1 na garantia");
    assert.equal(controls(v).filter((c) => /WhatsApp/.test(c.text || c.aria || "")).length <= 1, true);
    click(v, /Beto Chaveiro/);
    assert.deepEqual([t._sheet, t._form.nome, t._form.gar], ["conserto", "Beto Chaveiro", "lei"]);
    click(v, "Novo conserto");
    assert.equal(t._form.id, "");
    const empty = screen([]);
    assert.match(text(empty._renderRepairs()), /Nenhum conserto guardado/);
    assert.equal(empty._repairsStatus(), null);
    empty._consertos = null;
    assert.match(text(empty._renderRepairs()), /Carregando/);
    assert.match(text(screen(undefined, { equips: false })._renderRepairs()), /Trocar a borracha/);
  });

  it("lê do servidor; sem ele, fica o que tinha", async () => {
    const t = screen([one()]);
    t._consertos = null;
    await t._loadRepairs();
    assert.equal(t._repairsList().length, 1);
    t.cai = new Error("x");
    await t._loadRepairs();
    assert.equal(t._repairsList().length, 1);
    t._consertos = null;
    await t._loadRepairs();
    assert.equal(t._consertos, null);
    delete t.hass.resolvia;
    await t._loadRepairs();
  });

  it("a chave, embaixo dos Serviços externos: ligada e desligada", () => {
    const t = screen([], { on: false });
    const hasSaved = [];
    t._saveAppPrefs = (m) => hasSaved.push(m);
    const sw = (on, name, onChange) => html`<input type="checkbox" .checked=${on} aria-label=${name} @change=${onChange} />`;
    fire(t._renderExternalOption(sw), "Quem consertou", "change", { target: { checked: true } });
    fire(t._renderExternalOption(sw), "Quem consertou", "change", { target: { checked: false } });
    assert.deepEqual(hasSaved, [{ consertos_on: true }, { consertos_on: null }]);
    t._prefs.app.ext_off = true;
    assert.doesNotMatch(labels(t._renderExternalOption(sw), "change").join(), /Quem consertou/);
  });
});
