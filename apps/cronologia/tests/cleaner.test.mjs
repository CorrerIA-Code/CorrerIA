// O dia da diarista (services/cleaner-rules.js, services/cleaner.js): por onde começar, o que falta comprar, a mensagem do WhatsApp, o aviso da
// véspera, o pagamento em Contas a pagar e a guia do eSocial. Com o relógio parado. Tudo inventado.
import { at, makeLog, tmpDir } from "./helpers.mjs";
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { Home } from "../rootfs/app/services/home.js";
import { Store } from "../rootfs/app/data/store.js";
import { buildDescription } from "../rootfs/app/services/kinds.js";
import { CleaningList, whereToStart } from "../rootfs/app/services/cleaner.js";
import defaultValue from "../rootfs/app/tables/domestic-worker.json" with { type: "json" };
import { checkGuide, isHers, prettyPhone, cleanPhone, guideRule, cleanCleaner, cleanCleaning, zapLink, message, hasGuide, useGuide, dueGuide } from "../rootfs/app/services/cleaner-rules.js";
import { checkPhoneCodes, setCountry, usePhoneCodes } from "../rootfs/app/shared/phone-codes.js";

const PHONE_NUM = "5551999991234";
const [ANA, HOME] = ["calendar.ana", "calendar.casa"];
let dir;
beforeEach(() => {
  mock.timers.enable({ apis: ["setTimeout", "setInterval", "Date"], now: at(2026, 11, 2, 17, 0) });
  dir = tmpDir("cronologia-diarista-");
});
afterEach(() => {
  mock.timers.reset();
  fs.rmSync(dir, { recursive: true, force: true });
});
const day = (d, m = 11) => `2026-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
const comes = (d, extra = {}, m = 11) => ({ uid: `di-${m}-${d}`, summary: "Diarista", start: `${day(d, m)}T08:00:00-03:00`, end: `${day(d, m)}T16:00:00-03:00`, ...extra });
const routine = (name, room, d = 1) => ({ uid: `r-${name}`, summary: name, start: day(d), end: day(d + 1), rrule: "FREQ=DAILY", recurrence_id: day(d), description: buildDescription({ kind: "rotina", room: room }) });

function home({ eventos: events = [comes(3)], opcoes: options = {}, app = {}, produtos: products = ["Água sanitária", "Esponja"], gerencia = { ligado: false, contas: [] } } = {}) {
  const store = new Store(dir, makeLog());
  store.setApp({ diarista: { on: true, fone: PHONE_NUM, ...options }, ...app });
  const sent = [];
  const ha = { ready: true, send: async (msg) => (sent.push(msg), null), subscribe: () => ({ unsubscribe() {} }), on() {} };
  const states = new Map([[ANA, "Ana"], [HOME, "Casa"]].map(([id, n]) => [id, { state: "off", attributes: { friendly_name: n, supported_features: 7 } }]));
  const requests = [];
  const g = { state: gerencia, act: async (action, body) => (requests.push([action, body]), g.falha ? Promise.reject(new Error(g.falha)) : { id: "x" }) };
  const log = makeLog();
  const home = new Home({ ha, store, log, rest: "http://ha/api", token: "", calState: () => states, calReg: () => ({}), gerencia: g, odisseia: { state: {} }, todos: { state: { lists: [] }, items: () => [] }, onChange() {} });
  for (const id of [ANA, HOME]) home.tracked.set(id, { sub: null, poll: null, events: id === ANA ? events : [], day: "2026-11-02", lido: true });
  home.persons.set("person.ana", { id: "person.ana", name: "Ana", trackers: ["device_tracker.cel_ana"] });
  home.targets = new Set(["mobile_app_cel_ana"]);
  let times = 0;
  home.diarista.limpeza = products && { info: () => ({}), produtos: async () => (times++, typeof products === "string" ? Promise.reject(new Error(products)) : products) };
  home.rebuild();
  const moment = async (d, h, m = 0) => {
    mock.timers.setTime(at(2026, 11, d, h, m).getTime());
    await home.diarista.tick();
    home.rebuild();
  };
  return { store, home, g, log, pedidos: requests, em: moment, vezes: () => times, cartao: () => home.index.diarista, avisos: () => sent.filter((x) => x.domain === "notify").map((x) => x.service_data) };
}

describe("services/cleaner-rules.js", () => {
  it("o país da casa: fora do Brasil, o telefone sem código leva o dela; o que já estava guardado não muda", () => {
    const { data } = JSON.parse(fs.readFileSync(new URL("../../../shared/tables/phone-codes.json", import.meta.url), "utf8"));
    checkPhoneCodes(data);
    usePhoneCodes(data);
    try {
      assert.deepEqual(["+351 912 345 678", "+1 (415) 555-0123"].map(cleanPhone), ["+351912345678", "+14155550123"], "de fora, numa casa do Brasil");
      setCountry("PT");
      assert.deepEqual(["912 345 678", "351912345678", "+351912345678", PHONE_NUM, "123"].map(cleanPhone), ["+351912345678", "+351912345678", "+351912345678", PHONE_NUM, ""]);
      setCountry("US");
      const kept = cleanPhone("(415) 555-0123");
      assert.deepEqual([kept, cleanPhone(kept), cleanPhone(PHONE_NUM)], ["+14155550123", "+14155550123", PHONE_NUM], "lido de novo a cada abertura, fica igual");
      assert.equal(zapLink(kept, "Oi"), "https://wa.me/14155550123?text=Oi");
      assert.equal(prettyPhone(kept), "+14155550123");
    } finally {
      setCountry("BR");
    }
  });
  it("o telefone: com e sem o país, e o que não é telefone", () => {
    assert.deepEqual(["(51) 99999-1234", "+55 51 99999-1234", "051 99999 1234", "99999-1234", "", null, "1234567890123456"].map(cleanPhone), [PHONE_NUM, PHONE_NUM, PHONE_NUM, "", "", "", ""]);
    assert.equal(prettyPhone(PHONE_NUM), "(51) 99999-1234");
    assert.equal(prettyPhone(""), "");
  });
  it("as opções guardadas: só o que vale, e nada quando está tudo como no começo", () => {
    assert.deepEqual(cleanCleaner({ on: true }), { on: true, palavra: "Diarista", fone: "", avisar: false, conta: false, valor: 0 });
    assert.deepEqual(cleanCleaner({ palavra: "  Faxina   da casa ", valor: "180.505", conta: true, fone: "x" }), { on: false, palavra: "Faxina da casa", fone: "", avisar: false, conta: true, valor: 180.51 });
    assert.equal(cleanCleaner({ on: "sim", palavra: "…", valor: -3 }), null);
    assert.equal(cleanCleaner(null), null);
    assert.deepEqual(cleanCleaning({ guia: "2026-10", contas: { a: "2026-11-03", b: "ontem" } }), { guia: "2026-10", contas: { a: "2026-11-03" } });
    assert.deepEqual(cleanCleaning("x"), { guia: "", contas: {} });
  });
  it("o título que é dela", () => {
    assert.deepEqual(["Diarista", "diarista: Carla", "Dia da Diarista!", "Diaristas do bairro", "Dentista", ""].map((t) => isHers(t, "Diarista")), [true, true, true, false, false, false]);
    assert.ok(isHers("FAXINA da casa", "faxina"));
  });
  it("a mensagem e o link", () => {
    const rooms = [{ nome: "Banheiro", itens: ["Limpar o box", "TV do quarto"] }];
    assert.equal(message({ hora: "08:00", comodos: rooms, falta: ["Esponja"] }), "Oi! Tudo certo para amanhã, às 08:00?\n\nSe puder, comece por aqui:\n- Banheiro: limpar o box, TV do quarto\n\nProdutos que estão faltando:\n- Esponja");
    assert.equal(message({ hoje: true, hora: "08:00" }), "Oi! Tudo certo para hoje?\n\nA limpeza é a de sempre.");
    assert.equal(message({}), "Oi! Tudo certo para amanhã?\n\nA limpeza é a de sempre.");
    assert.equal(zapLink(PHONE_NUM, "Oi! A & B"), `https://wa.me/${PHONE_NUM}?text=Oi!%20A%20%26%20B`);
    assert.equal(zapLink("", "Oi"), "https://wa.me/?text=Oi");
  });
  it("a guia vence no dia 20 do mês seguinte; no fim de semana e no feriado, antes", () => {
    assert.equal(dueGuide("2026-09"), "2026-10-20");
    assert.equal(dueGuide("2024-03"), "2024-04-19", "o dia 20 é sábado");
    assert.equal(dueGuide("2026-10"), "2026-11-19", "o dia 20 é o feriado da Consciência Negra");
    assert.equal(dueGuide("2026-12"), "2027-01-20", "a virada do ano");
  });
  it("o dia que a pessoa pôs vale no lugar do da tabela, com a mesma regra do dia útil", () => {
    assert.equal(dueGuide("2026-09", 7), "2026-10-07");
    assert.equal(dueGuide("2026-10", 7), "2026-11-06", "o dia 7 é sábado");
    assert.deepEqual(cleanCleaner({ on: true, dia: 7 }).dia, 7);
    for (const day of [0, 29, -1, "7", 1.5, null]) assert.equal("dia" in cleanCleaner({ on: true, dia: day }), false);
  });
  it("a tabela nova muda o dia, o lado e os dias por semana, a partir do mês dela", (t) => {
    t.after(() => useGuide(defaultValue.data));
    const rows = [...defaultValue.data.regras, { desde: "2027-02", dia: 10, dia_util: "depois", mais_de_dias: 1 }];
    checkGuide({ regras: rows });
    useGuide({ regras: rows });
    assert.equal(dueGuide("2027-01"), "2027-02-19", "o mês de antes segue a regra de antes");
    assert.equal(dueGuide("2027-03"), "2027-04-12", "o dia 10 é sábado: a segunda");
    assert.equal(guideRule("2020-01").dia, 20, "antes da primeira linha, a primeira");
    assert.equal(hasGuide(["2027-03-01", "2027-03-03", "2027-03-08", "2027-03-10"]), true, "2 dias por semana já passam");
    assert.equal(hasGuide(["2027-01-04", "2027-01-06", "2027-01-11", "2027-01-13"]), false);
  });
  it("a tabela que não confere não entra", () => {
    checkGuide(defaultValue.data);
    const right = defaultValue.data.regras[0];
    for (const data of [null, {}, { regras: [] }, { regras: "x" }, ...[{ dia: 0 }, { dia: 31 }, { dia: "20" }, { desde: "2024-13" }, { desde: 2024 }, { dia_util: "nunca" }, { mais_de_dias: 7 }, { mais_de_dias: 1.5 }].map((x) => ({ regras: [{ ...right, ...x }] })), { regras: [null] }])
      assert.throws(() => checkGuide(data), /guia do eSocial/);
  });
  it("tem guia quem vem mais de 2 dias por semana, em pelo menos 2 semanas", () => {
    const d = (...l) => l.map((x) => day(x, 10));
    assert.equal(hasGuide(d(5, 7, 9, 12, 14, 16)), true);
    assert.equal(hasGuide(d(5, 7, 9, 12, 14)), false, "uma semana só");
    assert.equal(hasGuide(d(5, 5, 7, 12, 14, 14)), false, "o mesmo dia não conta duas vezes");
    assert.equal(hasGuide([]), false);
  });
});

describe("o cartão", () => {
  it("na véspera: por onde começar, o que falta e a mensagem; desligado, nada", async () => {
    const c = home({ eventos: [comes(3), routine("Limpar o box", "Banheiro"), routine("Lavar o piso", "Banheiro"), routine("Limpar o forno", "Cozinha"), routine("Regar", "")] });
    await c.em(2, 17);
    const { visita: v, tem: has, guia: guide } = c.cartao();
    assert.equal(has, true);
    assert.equal(guide, undefined);
    assert.deepEqual([v.titulo, v.quando, v.hoje, v.cal], ["Diarista", "amanhã às 08:00", false, ANA]);
    assert.deepEqual(v.comodos.map((x) => [x.nome, [...x.itens].sort()]), [["Banheiro", ["Lavar o piso", "Limpar o box"]], ["Cozinha", ["Limpar o forno"]]]);
    assert.deepEqual(v.falta, ["Água sanitária", "Esponja"]);
    assert.match(v.texto, /^Oi! Tudo certo para amanhã, às 08:00\?/);
    assert.ok(v.link.startsWith(`https://wa.me/${PHONE_NUM}?text=Oi!`));
    c.store.setApp({ diarista: null });
    c.home.rebuild();
    assert.equal(c.cartao(), null);
  });
  it("no dia vale até ela sair; o de hoje vem antes do de amanhã; o de dia todo, o dia inteiro", async () => {
    const c = home({ eventos: [comes(3), comes(4, { start: day(4), end: day(5) })], produtos: null });
    await c.em(3, 9);
    assert.deepEqual([c.cartao().tem, c.cartao().visita.hoje, c.cartao().visita.quando], [false, true, "hoje às 08:00"]);
    await c.em(3, 16, 1);
    assert.equal(c.cartao().visita.quando, "amanhã, o dia todo");
    assert.match(c.cartao().visita.texto, /^Oi! Tudo certo para amanhã\?/);
    await c.em(4, 22);
    assert.equal(c.cartao().visita.hoje, true);
    await c.em(5, 8);
    assert.equal(c.cartao().visita, undefined);
  });
  it("outro nome na agenda, a casa vazia e uma rotina com o nome dela", async () => {
    const c = home({ eventos: [comes(3, { summary: "Faxina: Carla" }), { ...routine("Diarista", "Sala", 3), uid: "outra" }] });
    assert.equal(c.cartao().visita, undefined);
    c.store.setApp({ diarista: { on: true, palavra: "faxina" } });
    c.home.rebuild();
    assert.equal(c.cartao().visita.titulo, "Faxina: Carla");
    c.store.setApp({ away: { from: "2026-11-03", to: "2026-11-05" } });
    c.home.rebuild();
    assert.equal(c.cartao().visita, undefined);
  });
  it("os cômodos: os que têm mais primeiro, sem repetir, e a manutenção vencida entra", () => {
    const ix = {
      routines: [{ kind: "rotina", summary: "Varrer", late: 1, rooms: ["Sala"] }, { kind: "rotina", summary: "varrer", yesterday: true, rooms: ["Sala"] }, { kind: "rotina", summary: "Feita", late: 1, done: {}, rooms: ["Sala"] }],
      maint: [{ kind: "manutencao", summary: "Limpar o filtro", state: "vencida", rooms: ["Cozinha"] }, { kind: "manutencao", summary: "Lavar a coifa", state: "vencida", rooms: ["Cozinha"] }, { kind: "manutencao", summary: "Em dia", state: "ok", rooms: ["Cozinha"] }],
    };
    assert.deepEqual(whereToStart(ix, Date.now()), [{ nome: "Cozinha", itens: ["Limpar o filtro", "Lavar a coifa"] }, { nome: "Sala", itens: ["Varrer"] }]);
  });
  it("os produtos: de 10 em 10 minutos, só com ela para vir; o erro fica no registro e o que ele disse continua", async () => {
    const c = home({ eventos: [comes(4)] });
    await c.em(2, 17);
    assert.equal(c.vezes(), 0);
    await c.em(3, 9);
    await c.em(3, 9, 5);
    assert.equal(c.vezes(), 1);
    c.home.diarista.limpeza.produtos = async () => Promise.reject(new Error("O EconomIA não respondeu."));
    await c.em(3, 9, 11);
    await c.em(3, 9, 22);
    assert.deepEqual(c.cartao().visita.falta, ["Água sanitária", "Esponja"]);
    assert.equal(c.log.lines.filter((l) => /não respondeu/.test(String(l))).length, 1);
  });
});

describe("o que muda no caminho", () => {
  it("ligou no EconomIA: os produtos vêm na volta seguinte; desligou, saem", async () => {
    const c = home({ eventos: [comes(3, { end: undefined })] });
    c.home.diarista.limpeza.info = () => null;
    await c.em(2, 17);
    assert.deepEqual([c.cartao().tem, c.cartao().visita.falta, c.vezes()], [false, [], 0]);
    c.home.diarista.limpeza.info = () => ({});
    await c.em(2, 17, 1);
    assert.deepEqual([c.cartao().tem, c.cartao().visita.falta.length], [true, 2]);
    c.home.diarista.limpeza.info = () => null;
    await c.em(2, 17, 2);
    assert.deepEqual(c.cartao().visita.falta, []);
    c.home.diarista.busy = true;
    await c.em(2, 17, 3); // uma volta de cada vez
    assert.equal(c.vezes(), 1);
  });
  it("guarda as 60 contas mais novas; um GerencIA sem a lista também recebe a conta", async () => {
    const c = home({ opcoes: { conta: true, valor: 100 }, gerencia: { ligado: true } });
    c.store.data.faxina.contas = Object.fromEntries(Array.from({ length: 60 }, (_, i) => [`velha-${i}`, "2026-10-01"]));
    await c.em(3, 9);
    assert.equal(c.pedidos.length, 1);
    const l = Object.keys(c.store.data.faxina.contas);
    assert.deepEqual([l.length, l[0]], [60, "velha-1"]);
  });
});

describe("o aviso da véspera", () => {
  it("às 18h, uma vez, com o WhatsApp no aviso; desligado, nada", async () => {
    const c = home({ opcoes: { avisar: true }, eventos: [comes(3), routine("Limpar o box", "Banheiro")] });
    await c.em(2, 17, 59);
    assert.equal(c.avisos().length, 0);
    await c.em(2, 18);
    await c.em(2, 18, 1);
    const [a, ...more] = c.avisos();
    assert.equal(more.length, 0);
    assert.match(a.title, /🧹 Diarista, amanhã às 08:00/);
    assert.equal(a.message, "Começar por: Banheiro.\nFalta: Água sanitária, Esponja.");
    assert.deepEqual(a.data.actions.map((x) => [x.action, x.title]), [["URI", "Mandar no WhatsApp"]]);
    assert.ok(a.data.actions[0].uri.startsWith("https://wa.me/"));
    const d = home({});
    await d.em(2, 18);
    assert.equal(d.avisos().length, 0);
  });
  it("sem nada atrasado e sem produto, a frase curta", async () => {
    const c = home({ opcoes: { avisar: true }, produtos: [] });
    await c.em(2, 19);
    assert.equal(c.avisos()[0].message, "Nenhum cômodo atrasado.");
  });
});

describe("o pagamento em Contas a pagar", () => {
  const pays = { conta: true, valor: 180 };
  it("no dia, uma vez; na véspera e sem o valor, nada", async () => {
    const c = home({ opcoes: pays, gerencia: { ligado: true, contas: [] } });
    await c.em(2, 20);
    assert.deepEqual(c.pedidos, []);
    await c.em(3, 0, 1);
    await c.em(3, 9);
    assert.deepEqual(c.pedidos, [["nova", { descricao: "Diarista", valor: 180, vencimento: "2026-11-03", repete: "nao" }]]);
    assert.deepEqual(Object.values(c.store.data.faxina.contas), ["2026-11-03"]);
    const d = home({ opcoes: { conta: true }, gerencia: { ligado: true, contas: [] } });
    await d.em(3, 9);
    assert.deepEqual(d.pedidos, []);
  });
  it("o GerencIA sem resposta: tenta de novo em 5 minutos; se a conta já está lá, não faz outra", async () => {
    const c = home({ opcoes: pays, gerencia: { ligado: true, contas: [] } });
    c.g.falha = "sem resposta";
    await c.em(3, 9);
    await c.em(3, 9, 1);
    assert.equal(c.pedidos.length, 1);
    await c.em(3, 9, 6);
    assert.equal(c.pedidos.length, 2);
    c.g.state.contas = [{ descricao: "diarista", vencimento: "2026-11-03" }];
    await c.em(3, 9, 12);
    assert.equal(c.pedidos.length, 2);
    assert.equal(Object.keys(c.store.data.faxina.contas).length, 1);
    c.g.state = { ligado: false, contas: [] };
    c.store.data.faxina.contas = {};
    await c.em(3, 9, 30);
    assert.equal(c.pedidos.length, 2, "o GerencIA desligado");
  });
});

describe("a guia do eSocial", () => {
  const october = [5, 7, 9, 12, 14, 16].map((d) => comes(d, {}, 10));
  it("aparece 7 dias antes, avisa na véspera e sai quando paga; o Desfazer traz de volta", async () => {
    const c = home({ eventos: october, opcoes: { avisar: true } });
    await c.em(11, 9);
    assert.equal(c.cartao().guia, undefined);
    await c.em(12, 9);
    assert.deepEqual(c.cartao().guia, { mes: "2026-10", vence: "2026-11-19", dias: 7 });
    await c.em(17, 18);
    assert.equal(c.avisos().length, 0);
    await c.em(18, 18);
    await c.em(18, 18, 1);
    assert.equal(c.avisos().length, 1);
    assert.equal(c.avisos()[0].message, "É a de 10/2026. Depois de pagar, marque no Agora.");
    await c.em(25, 9);
    assert.equal(c.cartao().guia.dias, -6, "vencida");
    c.home.diarista.guidePaid("2026-10");
    c.home.rebuild();
    assert.equal(c.cartao().guia, undefined);
    c.home.diarista.guidePaid("2026-10", false);
    c.home.rebuild();
    assert.equal(c.cartao().guia.mes, "2026-10");
    assert.throws(() => c.home.diarista.guidePaid("ontem"), /Mês inválido/);
    await c.em(30, 9);
    assert.equal(c.cartao().guia, undefined, "10 dias depois, sai sozinha");
  });
  it("com o dia da pessoa: no começo do mês, a guia aparece ainda no mês trabalhado", async () => {
    const c = home({ eventos: october, opcoes: { dia: 3 } });
    await c.em(1, 9);
    assert.deepEqual(c.cartao().guia, { mes: "2026-10", vence: "2026-11-03", dias: 2 });
    assert.equal(c.cartao().diaDaTabela, 20);
    assert.equal(c.cartao().diasSemGuia, 2, "a tela diz os dias da tabela");
    const d = home({ eventos: [2, 4, 6, 9, 11, 13].map((x) => comes(x)), opcoes: { dia: 1 } });
    await d.em(27, 9);
    assert.deepEqual(d.cartao().guia, { mes: "2026-11", vence: "2026-12-01", dias: 4 });
  });
  it("quem vem 2 dias por semana não tem guia", async () => {
    const c = home({ eventos: [5, 7, 12, 14, 19, 21].map((d) => comes(d, {}, 10)) });
    await c.em(16, 9);
    assert.equal(c.cartao().guia, undefined);
  });
});

describe("os produtos de limpeza do EconomIA", () => {
  it("só com o endereço no arquivo de lá; a chave e o nome do app vão no pedido", async () => {
    const seenItems = [];
    const srv = http.createServer((req, res) => {
      seenItems.push([req.method, req.url, req.headers["x-app"], req.headers.authorization]);
      res.setHeader("content-type", "application/json");
      res.end(JSON.stringify({ produtos: [" Água   sanitária ", "Esponja", "Esponja", "", null] }));
    });
    await new Promise((r) => srv.listen(0, "127.0.0.1", r));
    try {
      const l = new CleaningList({ shareDir: dir, log: makeLog() });
      const writes = (j) => (fs.mkdirSync(path.join(dir, "economia"), { recursive: true }), fs.writeFileSync(path.join(dir, "economia", "integracao.json"), JSON.stringify({ chave: "k", url: `http://127.0.0.1:${srv.address().port}`, ...j })));
      writes({ compras: "/api/integracao/compras", compras_de: ["CronologIA"] });
      assert.equal(l.info(), null, "um EconomIA de antes");
      writes({ limpeza: "/api/integracao/limpeza" });
      mock.timers.reset();
      assert.deepEqual(await l.produtos(), ["Água sanitária", "Esponja"]);
      assert.deepEqual(seenItems, [["GET", "/api/integracao/limpeza", "CronologIA", "Bearer k"]]);
    } finally {
      srv.close();
    }
  });
});
