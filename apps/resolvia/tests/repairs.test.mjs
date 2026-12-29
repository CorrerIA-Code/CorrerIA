// O que o servidor guarda (consertos.js), o gasto no GerencIA (gerencia.js) e a tela (frontend/src/screens/who-repaired.js). Gente, valores e telefones
// inventados.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { text, click, fire, labels, controls, hostOf, render } from "./_lit.mjs"; // antes da tela: o Lit pede um HTMLElement
import { consertoOk, consertosOk, foneLimpo, paraOsApps, MAX_CONSERTOS } from "../rootfs/app/services/repairs.js";
import { Gerencia } from "../rootfs/app/integrations/gerencia.js";
import { Store, normalize } from "../rootfs/app/data/store.js";
import { ConsertosMixin, reaisDe, reaisBR, foneBR, zapDe, diaBR, garantiaQual, guarantees } from "../frontend/src/screens/who-repaired.js";
import { checkConsumerLaw, useConsumerLaw, warrantyDays } from "../rootfs/app/services/consumer-law.js";
import { ExternalMixin } from "../frontend/src/components/external.js";
import { DividirMixin } from "../frontend/src/components/split-tasks.js";
import { GuardaMixin } from "../frontend/src/shared/unsaved-changes.js";
import { addDays, ymd } from "../frontend/src/helpers/util.js";
import { html } from "../frontend/vendor/lit-all.min.js";
import { tmpDir, fakeLog, httpServer, closedPort, json } from "./_helpers.mjs";

const LAW = JSON.parse(fs.readFileSync(new URL("../../../shared/tables/consumer-law.json", import.meta.url), "utf8")).data;
useConsumerLaw(LAW);
const CASA = "todo.casa";
const HOJE = ymd(new Date());
const dia = (n) => ymd(addDays(new Date(), n));
const um = (m = {}) => ({ id: "aaaaaaaaaaaa", nome: "Carla Refrigeração", fone: "51999991234", valor: 250, data: "2026-11-10", garantia: "2027-02-08", oque: "Trocar a borracha", itens: ["geladeira_1"], gasto: "", em: 1, ...m });

describe("o prazo da lei", () => {
  it("vem da tabela, e a errada não entra", () => {
    checkConsumerLaw(LAW);
    for (const wrong of [null, [], {}, { ...LAW, reclamar_duravel: 0 }, { ...LAW, desistir: "7" }, { ...LAW, reclamar_nao_duravel: 1.5 }, { ...LAW, reclamar_duravel: 99999 }]) assert.throws(() => checkConsumerLaw(wrong), /o prazo/);
  });

  it("a tabela nova muda o botão e a conta", () => {
    useConsumerLaw({ ...LAW, reclamar_duravel: 120 });
    assert.deepEqual([warrantyDays(), guarantees()[0][1], guarantees()[0][2]("2026-08-31"), garantiaQual("2026-08-31", "2026-12-29")], [120, "120 dias", "2026-12-29", "lei"]);
    useConsumerLaw(LAW);
    assert.equal(guarantees()[0][1], "90 dias");
  });
});

describe("o que o servidor guarda", () => {
  it("só com quem fez e o dia; o resto, conferido", () => {
    assert.deepEqual(consertoOk({ ...um(), nome: "  Carla   Refrigeração ", fone: "+55 (51) 99999-1234", valor: 249.999, itens: ["geladeira_1", "geladeira_1", "a b", 7] }), um());
    for (const ruim of [null, [], {}, um({ nome: " " }), um({ data: "2026-02-30" }), um({ data: "ontem" })]) assert.equal(consertoOk(ruim), null);
    const c = consertoOk({ nome: "Beto", data: "2026-11-10", garantia: "2026-11-09", valor: -3, fone: "123" });
    assert.deepEqual([c.garantia, c.valor, c.fone, c.itens, c.gasto], [null, null, "", [], ""], "a garantia de antes do conserto não vale");
    assert.match(c.id, /^[a-f0-9]{12}$/);
    assert.equal(foneLimpo("051 3333-1234"), "5133331234");
    assert.equal(foneLimpo("+351 912 345 678"), "351912345678");
    assert.equal(foneLimpo(null), "");
  });

  it("a lista, do mais novo para o mais antigo, sem repetir, até o limite", () => {
    const l = consertosOk([um({ id: "11111111" }), um({ id: "22222222", data: "2026-12-01", garantia: null }), um({ id: "11111111", nome: "Outro" }), {}, um({ id: "33333333", em: 5 })]);
    assert.deepEqual(l.map((c) => c.id), ["22222222", "33333333", "11111111"]);
    assert.deepEqual(consertosOk("x"), []);
    assert.equal(consertosOk(Array.from({ length: MAX_CONSERTOS + 5 }, () => ({ nome: "Ana", data: "2026-01-01" }))).length, MAX_CONSERTOS);
    assert.deepEqual(paraOsApps([um(), um({ itens: [] })]).map((c) => [c.nome, "gasto" in c, "em" in c]), [["Carla Refrigeração", false, false]], "para o InventarIA, só os de um item");
  });

  it("guarda, muda e apaga; o Começar do zero leva todos", () => {
    const s = new Store(tmpDir("resolvia-consertos-"), fakeLog());
    const c = s.setConserto({ nome: "Carla", data: "2026-11-10" });
    s.setConserto({ ...c, nome: "Carla Souza" });
    assert.deepEqual(s.consertos.map((x) => x.nome), ["Carla Souza"]);
    assert.throws(() => s.setConserto({ nome: "" }), /quem fez/);
    assert.equal(s.delConserto("ffffffff"), false);
    assert.equal(s.delConserto(c.id), true);
    s.setConserto(um());
    assert.equal(s.erase().consertos, 1);
    assert.deepEqual(s.consertos, []);
    assert.deepEqual(normalize({ consertos: { a: 1 } }).consertos, []);
    assert.equal(normalize({ consertos: [um()] }).consertos.length, 1);
  });
});

describe("o gasto no GerencIA", () => {
  const casa = (dados) => {
    const dir = tmpDir("resolvia-ge-");
    fs.mkdirSync(path.join(dir, "gerencia"));
    fs.writeFileSync(path.join(dir, "gerencia", "integracao.json"), typeof dados === "string" ? dados : JSON.stringify(dados));
    return new Gerencia({ shareDir: dir, log: fakeLog() });
  };

  it("lança pago, no dia do conserto e na categoria de manutenção da casa", async () => {
    const srv = await httpServer((req, res) => (req.method === "GET" ? json(res, 200, { contas: [], categorias: [{ id: "c1", nome: "Mercado" }, { id: "c2", nome: "Manutenção" }] }) : json(res, 200, { ok: true, id: "l77" })));
    try {
      const g = casa({ url: srv.url, chave: "segredo-inventado", recebimentos: "/api/integracao/nova" });
      assert.equal(await g.lancar(um(), "Geladeira"), "l77");
      const [ver, novo] = srv.requests;
      assert.equal(ver.url, "/api/integracao/contas?de=2026-11-10&ate=2026-11-10");
      assert.equal(novo.headers.authorization, "Bearer segredo-inventado");
      assert.deepEqual(JSON.parse(novo.body), { descricao: "Trocar a borracha · Carla Refrigeração", valor: 250, vencimento: "2026-11-10", pago: true, categoria: "c2", obs: "Geladeira" });
      assert.doesNotMatch(String(novo.body), /99999/, "o telefone não vai");
    } finally {
      await srv.close();
    }
  });

  it("sem a categoria, sem as contas ou com a recusa dele, o motivo certo", async () => {
    let recusa = false;
    const srv = await httpServer((req, res) => (req.method === "GET" ? json(res, 500, {}) : recusa ? json(res, 400, { erro: "Falta o valor." }) : json(res, 200, { ok: true })));
    try {
      const g = casa({ url: srv.url, chave: "x", recebimentos: "/api" });
      assert.equal(await g.lancar(um({ oque: "" })), "sim");
      assert.deepEqual([JSON.parse(srv.requests[1].body).categoria, JSON.parse(srv.requests[1].body).descricao], ["", "Conserto · Carla Refrigeração"]);
      recusa = true;
      await assert.rejects(g.lancar(um()), /Falta o valor/);
    } finally {
      await srv.close();
    }
  });

  it("o endereço que não abre passa para o outro; o que demorou, não: seria outro gasto", async () => {
    const srv = await httpServer((req, res) => json(res, 200, { ok: true, id: "l1", categorias: [] }));
    const fechado = `http://127.0.0.1:${await closedPort()}`;
    try {
      assert.equal(await casa({ url: fechado, ip_url: srv.url, chave: "x", recebimentos: "/" }).lancar(um()), "l1");
      assert.equal(srv.requests.filter((r) => r.method === "POST").length, 1);
      const g = casa({ url: srv.url, ip_url: srv.url, chave: "x", recebimentos: "/" });
      let n = 0;
      g.pedir = async (u, o) => {
        if (o.method === "GET") return { ok: true, json: async () => ({}) };
        n++;
        throw new Error("The operation was aborted due to timeout");
      };
      await assert.rejects(g.lancar(um()), /Confira lá se o gasto entrou/);
      assert.equal(n, 1);
    } finally {
      await srv.close();
    }
    await assert.rejects(casa({ url: fechado, chave: "x", recebimentos: "/" }).lancar(um()), /não respondeu/);
  });

  it("sem o GerencIA, com a ligação desligada lá ou com o arquivo pela metade: não há onde lançar", async () => {
    for (const d of ["{", {}, { url: "http://x", chave: "x" }]) assert.equal(casa(d).info(), null);
    await assert.rejects(casa({}).lancar(um()), /não está ligado/);
  });
});

describe("os números da tela", () => {
  it("o valor, o telefone, o dia e a garantia", () => {
    assert.deepEqual(["1.250,50", "1250.5", "1250", "1.250", "R$ 80,9", "", "abc"].map(reaisDe), [1250.5, 1250.5, 1250, 1250, 80.9, 0, 0]);
    assert.equal(reaisBR(1250.5).replace(/\s/g, " "), "R$ 1.250,50");
    assert.equal(reaisBR(null), "");
    assert.deepEqual([foneBR("51999991234"), foneBR("5133331234"), foneBR("351912345678"), foneBR("")], ["(51) 99999-1234", "(51) 3333-1234", "351912345678", ""]);
    assert.deepEqual([zapDe("51999991234"), zapDe("351912345678")], ["https://wa.me/5551999991234", "https://wa.me/351912345678"]);
    assert.deepEqual([diaBR("2026-03-05", "2026"), diaBR("2027-03-05", "2026"), diaBR(null)], ["05/03", "05/03/2027", ""]);
    assert.deepEqual(guarantees().map(([, , f]) => f("2026-08-31")), ["2026-11-29", "2027-02-28", "2027-08-31"], "o mês curto fica no último dia dele");
    assert.deepEqual([garantiaQual("2026-08-31", "2026-11-29"), garantiaQual("2026-08-31", "2026-12-25"), garantiaQual("2026-08-31", null)], ["lei", "outra", "nao"]);
  });
});

const Tela = hostOf(GuardaMixin, ConsertosMixin, DividirMixin, ExternalMixin);
function tela(consertos = [um({ data: dia(-20), garantia: dia(70) })], { gerencia = true, on = true, equips = true } = {}) {
  const t = new Tela(null);
  const mandou = [];
  let no = structuredClone(consertos);
  Object.assign(t, {
    _prefs: { app: { consertos_on: on } },
    _consertos: { consertos: structuredClone(consertos), gerencia },
    _ext: { [CASA]: { "arrumar a geladeira": "Carla Refrigeração", "podar a arvore": true } },
    _sheet: null,
    _form: null,
    toasts: [],
    mandou,
    _app: (k, d) => t._prefs.app[k] ?? d,
    _equipsOn: () => equips,
    _equipItems: () => [{ id: "geladeira_1", nome: "Geladeira", roomName: "Cozinha" }, { id: "tv_1", nome: "TV", roomName: "Sala" }],
    _equipIdsOf: (l, s) => (s === "Arrumar a geladeira" ? ["geladeira_1"] : []),
    _openSheet: (s, f) => ((t._sheet = s), (t._form = f), t._guardaAbriu()),
    _closeSheet: () => ((t._sheet = null), (t._form = null)),
    _guardaSalvar: () => "_saveConserto",
    _setForm: (m) => (t._form = { ...t._form, ...m }),
    _showToast: (x, acao) => t.toasts.push({ x, acao }),
    _haptic() {},
    _oQueFalta: (c, x) => (t._falta === c ? x : null),
    _avisoSalvar: (f) => f.erro || null,
    _salvaDiz: (m) => t._setForm({ erro: "", ...m }),
    _icSalva: () => null,
    _secHead: (i, x) => html`<h2>${x}</h2>`,
    _renderCal: (v, pick) => html`<button @click=${() => pick(t.escolhe)}>dia do calendário</button>`,
    updateComplete: Promise.resolve(),
    renderRoot: { querySelector: () => null },
    hass: {
      resolvia: {},
      callWS: async (m) => {
        mandou.push(m);
        if (t.cai) throw t.cai;
        if (m.type.endsWith("/set")) no = [{ ...m.conserto, id: m.conserto.id || "bbbbbbbbbbbb", itens: m.conserto.itens || [], fone: String(m.conserto.fone).replace(/\D/g, "") }, ...no.filter((c) => c.id !== m.conserto.id)];
        if (m.type.endsWith("/del")) no = no.filter((c) => c.id !== m.conserto);
        return { consertos: structuredClone(no), gerencia, ...(t.falhou && m.gasto ? { falhou: t.falhou } : {}) };
      },
    },
  });
  return t;
}
const pausa = (ms = 0) => new Promise((r) => setTimeout(r, ms));
const item = (summary) => ({ uid: "u1", summary });

describe("ao concluir um serviço externo", () => {
  it("pergunta quem fez, com o que já se sabe; a garantia começa nos 90 dias da lei", () => {
    const t = tela();
    t._perguntaConserto({ id: CASA }, item("Arrumar a geladeira"), null);
    assert.equal(t._sheet, "conserto");
    const f = t._form;
    assert.deepEqual([f.nome, f.fone, f.oque, f.equips, f.data, f.gar, f.garantia, f.gasto], ["Carla Refrigeração", "(51) 99999-1234", "Arrumar a geladeira", ["geladeira_1"], HOJE, "lei", dia(90), true]);
    const v = t._renderConserto();
    assert.match(text(v), /Quem consertou.*Quem fez.*Telefone.*Valor.*O que foi feito.*Equipamento.*Geladeira.*Quando.*Hoje.*Ontem.*Outra data.*Garantia do serviço.*90 dias.*6 meses.*1 ano.*Outra data.*Nenhuma.*prazo da lei/);
    assert.doesNotMatch(text(v), /Lançar no GerencIA/, "sem o valor, não há o que lançar");
  });

  it("não pergunta: a tarefa da casa, a que volta toda semana, com a opção desligada", () => {
    const t = tela();
    t._perguntaConserto({ id: CASA }, item("Lavar a louça"), null);
    t._perguntaConserto({ id: CASA }, item("Podar a árvore"), { tipo: "semana", dias: [1] });
    t._perguntaConserto({ id: CASA }, item("Podar a árvore"), { days: 7 });
    assert.equal(t._sheet, null);
    const off = tela([], { on: false });
    off._perguntaConserto({ id: CASA }, item("Podar a árvore"), null);
    assert.equal(off._sheet, null);
    t._perguntaConserto({ id: CASA }, item("Podar a árvore"), { days: 180 });
    assert.deepEqual([t._sheet, t._form.nome, t._form.fone], ["conserto", "", ""]);
  });

  it("com outra janela aberta (Quem fez?, dos pontos), espera ela fechar", async () => {
    const t = tela();
    t._sheet = "who";
    t._perguntaConserto({ id: CASA }, item("Podar a árvore"), null);
    assert.equal(t._sheet, "who");
    t._sheet = null;
    await pausa(500);
    assert.equal(t._sheet, "conserto");
  });

  it("Agora não: fecha sem guardar nada", async () => {
    const t = tela();
    t._perguntaConserto({ id: CASA }, item("Podar a árvore"), null);
    click(t._renderConserto(), "Agora não");
    assert.equal(t._sheet, null);
    assert.deepEqual(t.mandou.map((m) => m.type), ["resolvia/consertos/get"]);
  });
});

describe("a janela", () => {
  it("os campos, o equipamento, o dia e a garantia", () => {
    const t = tela();
    t._abreConserto();
    const v = () => t._renderConserto();
    assert.match(text(v()), /Novo conserto/);
    assert.doesNotMatch(text(v()), /Agora não/);
    click(v(), "Carla Refrigeração");
    assert.deepEqual([t._form.nome, t._form.fone], ["Carla Refrigeração", "(51) 99999-1234"], "quem já veio, com o telefone, num toque");
    const alvo = { value: "R$ 1.2x50,00" };
    controls(v()).filter((c) => c.on.input)[2].on.input({ target: alvo });
    assert.deepEqual([alvo.value, t._form.valor], ["1.250,00", "1.250,00"]);
    assert.match(text(v()), /Lançar no GerencIA/);
    click(v(), "Ontem");
    assert.deepEqual([t._form.data, t._form.garantia], [dia(-1), dia(89)], "a garantia acompanha o dia");
    click(v(), "1 ano");
    assert.equal(t._form.gar, "1a");
    click(v(), "Nenhuma");
    assert.deepEqual([t._form.gar, t._form.garantia], ["nao", null]);
    // Outra data da garantia, pelo calendário
    t._consertoCal("garantia");
    t.escolhe = dia(200);
    click(v(), "dia do calendário");
    assert.deepEqual([t._form.gar, t._form.garantia, t._form.calOpen], ["outra", dia(200), ""]);
    t._consertoCal("garantia");
    t.escolhe = dia(-9);
    click(v(), "dia do calendário");
    assert.equal(t._form.garantia, dia(-1), "nunca antes do conserto");
    // o dia do conserto não passa de hoje, e a garantia que ficou para trás volta à da lei
    t._consertoCal("data");
    t.escolhe = dia(5);
    click(v(), "dia do calendário");
    assert.deepEqual([t._form.data, t._form.gar], [HOJE, "lei"]);
    t._consertoCal("data");
    t._consertoCal("data");
    assert.equal(t._form.calOpen, "");
    // o equipamento
    t._setForm({ equipQ: "gela" });
    click(v(), /Geladeira/);
    assert.deepEqual(t._form.equips, ["geladeira_1"]);
    click(v(), "Tirar Geladeira");
    assert.deepEqual(t._form.equips, []);
  });

  it("salva; sem quem fez ou com o telefone sem o DDD, diz o que falta", async () => {
    const t = tela([]);
    t._abreConserto();
    await t._saveConserto();
    assert.equal(t._falta, "nome");
    assert.match(text(t._renderConserto()), /Escreva quem fez/);
    t._setForm({ nome: "Beto Chaveiro", fone: "9999-1234" });
    await t._saveConserto();
    assert.match(t._form.erro, /DDD/);
    t._setForm({ fone: "(51) 99999-1234", valor: "120" });
    await t._saveConserto();
    const m = t.mandou.at(-1);
    assert.deepEqual([m.type, m.gasto, m.conserto.nome, m.conserto.valor, m.conserto.garantia, "id" in m.conserto], ["resolvia/consertos/set", true, "Beto Chaveiro", 120, dia(90), false]);
    assert.equal(t._sheet, null);
    assert.match(t.toasts.at(-1).x, /foi para o GerencIA/);
  });

  it("o gasto que não foi: o conserto fica guardado, e o aviso diz por quê", async () => {
    const t = tela([]);
    t.falhou = "O GerencIA não respondeu.";
    t._abreConserto({ nome: "Beto" });
    t._setForm({ valor: "50" });
    await t._saveConserto();
    assert.equal(t.toasts.at(-1).x, "Conserto guardado, sem o gasto. O GerencIA não respondeu.");
  });

  it("sem conexão: a janela fica aberta, com o que foi escrito", async () => {
    const t = tela([], { gerencia: false });
    t._abreConserto({ nome: "Beto" });
    t._setForm({ valor: "50" });
    assert.doesNotMatch(text(t._renderConserto()), /Lançar no GerencIA/, "sem o GerencIA, nem a chave");
    t.cai = Object.assign(new Error("x"), { code: "disconnected" });
    await t._saveConserto();
    assert.deepEqual([t._sheet, t._form.nome, t._form.busy], ["conserto", "Beto", ""]);
    assert.ok(t._form.erro);
    t.cai = null;
    await t._saveConserto();
    assert.deepEqual([t.mandou.at(-1).gasto, t.toasts.at(-1).x], [false, "Conserto guardado"]);
  });

  it("editar: o que já foi para o GerencIA não vai de novo; apagar tem o Desfazer", async () => {
    const t = tela([um({ gasto: "l77" })]);
    t._abreConserto(t._consertosLista()[0]);
    assert.match(text(t._renderConserto()), /Editar conserto.*O gasto já foi para o GerencIA/);
    assert.equal(t._mudou(), false);
    t._consertoCal("data");
    assert.equal(t._mudou(), false, "abrir o calendário não é mudar");
    await t._saveConserto();
    assert.deepEqual([t.mandou.at(-1).gasto, t.mandou.at(-1).conserto.id], [false, "aaaaaaaaaaaa"]);
    t._consertos = { consertos: [um({ gasto: "l77" })], gerencia: true };
    t._abreConserto(t._consertosLista()[0]);
    click(t._renderConserto(), "Apagar");
    await pausa();
    assert.deepEqual([t._consertosLista().length, t.toasts.at(-1).x], [0, "Conserto apagado"]);
    await t.toasts.at(-1).acao.run();
    assert.deepEqual([t.mandou.at(-1).volta, t.mandou.at(-1).conserto.gasto, t._consertosLista().length], [true, "l77", 1]);
    t.cai = new Error("x");
    await t.toasts.at(-1).acao.run();
    assert.match(t.toasts.at(-1).x, /não voltou/);
    await t._apagaConserto("aaaaaaaaaaaa");
    assert.match(t.toasts.at(-1).x, /Não consegui apagar/);
    await t._apagaConserto("ffffffffffff");
  });
});

describe("quem chamar de novo", () => {
  it("na tarefa: os nomes de quem já veio e o conserto do mesmo equipamento, com o WhatsApp", () => {
    const t = tela();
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
    const off = tela(undefined, { on: false });
    off._form = { ext: true, equips: ["geladeira_1"] };
    assert.doesNotMatch(text(off._renderExternalField(off._form)), /Carla/);
  });

  it("Mais › Consertos: cada um com o valor, a garantia e o WhatsApp; o toque abre o Editar", () => {
    const t = tela([um({ data: dia(-20), garantia: dia(70) }), um({ id: "22222222", nome: "Beto Chaveiro", fone: "", valor: null, oque: "", itens: [], garantia: dia(-1), data: dia(-91) })]);
    const v = t._renderConsertos();
    assert.match(text(v).replace(/\s+/g, " "), /Carla Refrigeração Trocar a borracha Geladeira · .* R\$ 250,00 Na garantia até .* WhatsApp Beto Chaveiro .* A garantia acabou em/);
    assert.equal(t._consertosStatus().text, "2 consertos · 1 na garantia");
    assert.equal(controls(v).filter((c) => /WhatsApp/.test(c.text || c.aria || "")).length <= 1, true);
    click(v, /Beto Chaveiro/);
    assert.deepEqual([t._sheet, t._form.nome, t._form.gar], ["conserto", "Beto Chaveiro", "lei"]);
    click(v, "Novo conserto");
    assert.equal(t._form.id, "");
    const vazio = tela([]);
    assert.match(text(vazio._renderConsertos()), /Nenhum conserto guardado/);
    assert.equal(vazio._consertosStatus(), null);
    vazio._consertos = null;
    assert.match(text(vazio._renderConsertos()), /Carregando/);
    assert.match(text(tela(undefined, { equips: false })._renderConsertos()), /Trocar a borracha/);
  });

  it("lê do servidor; sem ele, fica o que tinha", async () => {
    const t = tela([um()]);
    t._consertos = null;
    await t._loadConsertos();
    assert.equal(t._consertosLista().length, 1);
    t.cai = new Error("x");
    await t._loadConsertos();
    assert.equal(t._consertosLista().length, 1);
    t._consertos = null;
    await t._loadConsertos();
    assert.equal(t._consertos, null);
    delete t.hass.resolvia;
    await t._loadConsertos();
  });

  it("a chave, embaixo dos Serviços externos: ligada e desligada", () => {
    const t = tela([], { on: false });
    const salvou = [];
    t._saveAppPrefs = (m) => salvou.push(m);
    const sw = (on, nome, onChange) => html`<input type="checkbox" .checked=${on} aria-label=${nome} @change=${onChange} />`;
    fire(t._renderExternalOption(sw), "Quem consertou", "change", { target: { checked: true } });
    fire(t._renderExternalOption(sw), "Quem consertou", "change", { target: { checked: false } });
    assert.deepEqual(salvou, [{ consertos_on: true }, { consertos_on: null }]);
    t._prefs.app.ext_off = true;
    assert.doesNotMatch(labels(t._renderExternalOption(sw), "change").join(), /Quem consertou/);
  });
});
