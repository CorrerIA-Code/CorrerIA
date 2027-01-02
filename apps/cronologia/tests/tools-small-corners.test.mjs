// Pedaços pequenos: quem assina o que vem da conversa, os preparativos e as tarefas pelo nome, o .zip do Mac, as regiões do INMET e os celulares de antes.
import { afterEach, beforeEach, describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import { at } from "./helpers.mjs";
import { liveTools } from "./live-tools.mjs";
import { parseImport, zipEntries } from "../rootfs/app/data/data.js";
import { REGIONS, checkRegions, readNotices, stripHtml, whenNotice } from "../rootfs/app/integrations/inmet.js";
import { makeZip } from "../rootfs/app/shared/zip.js";

const NOW = at(2026, 11, 3, 10, 0);
beforeEach(() => mock.timers.enable({ apis: ["Date"], now: NOW.getTime() }));
afterEach(() => mock.timers.reset());
const SCORE = { score: { enabled: true, participants: ["Ana", "Beto"] } };
const house = (o = {}) => liveTools({ now: () => NOW, ...o });

describe("Quem assina o que vem da conversa", () => {
  const signed = async (person) => {
    const h = house({ app: SCORE });
    await h.tools.callFn("dar_pontos", { quem: "Ana", pontos: 2, motivo: "Lavou o carro" }, { pessoa: person, cliente: "Claude" }, NOW);
    const { by, via } = h.store.data.score.log.at(-1);
    return [by || "", via];
  };
  it("a pessoa ligada à conta vale mais que o nome que veio; quem não joga assina pelo nome; e sem ninguém, só de onde veio", async () => {
    assert.deepEqual(await signed({ id: "person.beto", nome: "Outro nome" }), ["Beto", "Claude"]);
    assert.deepEqual(await signed({ nome: "Davi" }), ["Davi", "Claude"]);
    assert.deepEqual(await signed({ id: 7, nome: "Ana" }), ["Ana", "Claude"]);
    assert.deepEqual(await signed(null), ["", "Claude"]);
    assert.deepEqual(await signed("Ana"), ["", "Claude"]);
  });
  it("mudar as férias pela conversa acerta os calendários; mudar outra coisa, não", async () => {
    let synced = 0;
    const h = house({ awaySync: () => synced++ });
    await h.ask("mudar_opcoes", { documentos: true });
    assert.equal(synced, 0);
    await h.ask("ferias", { de: "2026-11-10", ate: "2026-11-12" });
    assert.equal(synced, 1);
  });
});

describe("As ferramentas que a casa vê", () => {
  // o que cada opção traz quando é ligada sozinha: as ferramentas dela e nada das outras
  const BY_OPTION = {
    resolvia_on: ["levar_para_resolvia", "trazer_tarefas"], carros_on: ["anotar_quilometros", "carros"], horario_livre: ["horario_livre"], mandar_on: ["mandar_compromisso"],
    contagem_on: ["contar_os_dias"], mala_on: ["remedios_da_viagem"], sair_on: [], folhas_on: [], event_details: [],
  };
  const listed = (app = {}) => house({ app }).tools.listItems();
  const names = (app) => listed(app).map((t) => t.nome);
  it("cada opção ligada traz só as ferramentas dela", () => {
    const base = new Set(names());
    for (const [key, mine] of Object.entries(BY_OPTION)) assert.deepEqual(names({ [key]: true }).filter((n) => !base.has(n)).sort(), mine, key);
    assert.deepEqual(names({ resolvia_on: true, preparar_on: true }).filter((n) => !names({ resolvia_on: true }).includes(n)).sort(), ["apagar_preparativos", "preparar_compromisso", "preparativos"]);
    assert.equal(names({ preparar_on: true }).includes("preparativos"), false, "os preparativos precisam do ResolvIA");
    for (const [key, name] of [["vacinas", "vacinas"], ["medidas", "medidas"], ["documentos", "documentos"]]) {
      assert.equal(base.has(name), false);
      assert.equal(names({ [key]: { on: true } }).includes(name), true);
    }
    assert.equal(base.has("feriados"), true);
    assert.equal(names({ feriados: false }).includes("feriados"), false);
  });
  it("e cada campo: o local, o chegar, o como se faz e a família", () => {
    const has = (app, tool, field) => field in listed(app).find((t) => t.nome === tool).entrada.properties;
    assert.deepEqual([{}, { event_details: true }, { sair_on: true }].map((app) => has(app, "criar_compromisso", "local")), [false, true, true]);
    assert.deepEqual([{}, { event_details: true }, { sair_on: true }].map((app) => has(app, "criar_compromisso", "chegar")), [false, false, true]);
    assert.deepEqual([{}, { folhas_on: true }].map((app) => has(app, "criar_compromisso", "como_se_faz")), [false, true]);
    assert.deepEqual([{}, { vacinas: { on: true } }, { documentos: { on: true } }].map((app) => has(app, "agora", "familia")), [false, true, true]);
  });
  it("um argumento que não existe: a recusa diz os que valem, só os do que está ligado", async () => {
    await assert.rejects(house().ask("criar_compromisso", { cor: "azul" }), (err) => /Argumento desconhecido: cor\. Valem: .*titulo/.test(err.message) && !/chegar/.test(err.message));
    await assert.rejects(house({ app: { sair_on: true } }).ask("criar_compromisso", { cor: "azul" }), /Valem: .*chegar/);
  });
});

describe("O que pede atenção agora", () => {
  const now = async (ix, events = []) => {
    const h = house({ fetchEvents: async (cal) => (cal === "calendar.casa" ? events : []) });
    const base = h.tools.index(NOW);
    h.tools.index = () => ({ ...base, ...ix });
    return (await h.ask("agora")).linhas.map((l) => [l.texto, l.detalhe, l.tom]);
  };
  it("o atraso em minutos até 59, e em horas a partir de 60", async () => {
    const med = (late_min) => ({ summary: `R${late_min}`, state: "atrasado", late_min });
    assert.deepEqual((await now({ meds: [med(59), med(60), med(0), med(125)] })).map((l) => l[1]), ["atrasado 59 min", "atrasado 1 h", "atrasado 1 min", "atrasado 2 h"]);
  });
  it("o que tem hora vem na ordem dela, e o sem hora depois", async () => {
    const med = (summary, time) => ({ summary, state: "depois", time });
    assert.deepEqual((await now({ meds: [med("sem hora", ""), med("noite", "20:00"), med("tarde", "15:00")] })).map((l) => l[0]), ["tarde", "noite", "sem hora"]);
  });
  it("o remédio que acaba hoje é urgente; o que acaba em três dias é de hoje; o que já está na lista não aparece", async () => {
    const lines = await now({ estoque: [{ nome: "Três", quem: "Ana", acaba: "2026-11-06", dias: 3, resta: 3 }, { nome: "Hoje", quem: "Ana", acaba: "2026-11-03", dias: 0, resta: 0 }, { nome: "Na lista", acaba: "2026-11-03", dias: 0, na_lista: true }] });
    assert.deepEqual(lines.map((l) => [l[0], l[2]]), [["Hoje", "atrasado"], ["Três", "hoje"]]);
  });
  it("um dia de atraso já é atraso", async () => {
    const routine = (late) => ({ summary: `L${late}`, late, key: `L${late}` });
    assert.deepEqual((await now({ routines: [routine(0), routine(1)] })).map((l) => [l[0], l[2]]), [["L1", "atrasado"], ["L0", undefined]]);
  });
  it("os compromissos de hoje que ainda não acabaram: o que começa agora já é agora, e o de amanhã à meia-noite não é de hoje", async () => {
    const t = (d, h) => `2026-11-0${d}T${h}:00-03:00`;
    const ev = (summary, start, end) => ({ uid: summary, summary, start, end });
    const lines = await now({}, [ev("acabou", t(3, "09:00"), t(3, "10:00")), ev("começa", t(3, "10:00"), t(3, "11:00")), ev("lembrete", t(3, "10:00"), t(3, "10:00")), ev("depois", t(3, "10:01"), t(3, "12:00")), ev("meia-noite", t(4, "00:00"), t(4, "01:00"))]);
    assert.deepEqual(lines.map((l) => [l[0], l[1]]), [["começa", "agora, até 11:00"], ["lembrete", "agora, até 10:00"], ["depois", "às 10:01"]]);
  });
});

describe("Os preparativos e as tarefas pelo nome", () => {
  const LISTS = [{ id: "todo.casa", name: "Casa", features: 127, hidden: false }];
  const prepared = (o = {}) => {
    const h = house({ app: { resolvia_on: true, preparos: { on: true } } });
    const tasks = ["Mala", "Passagem", "Hotel"].map((nome) => ({ nome, prazo: "2026-11-08" }));
    const asked = [];
    h.tools._prepsEnabled = () => {};
    h.tools.findEvent = async () => ({ cal: { id: "calendar.casa" }, raw: { uid: "v", summary: "Viagem" } });
    h.home.todos = { index: (_now, hidden) => (asked.push(hidden), { lists: LISTS }), states: new Map(), items: new Map() };
    const key = "calendar.casa|v";
    h.home.preparos = {
      indice: () => ({ casa: { m1: { nome: "Passeio curto", tarefas: [{ id: "t", nome: "Mala", dias: 2 }] }, m2: { nome: "Bolo da Aurora", tarefas: [{ id: "t", nome: "Bolo", dias: 1 }] } }, feitos: {} }),
      feitos: { [key]: { lista: "todo.casa", tarefas: tasks } },
      criar: async (_raw, v) => (asked.push(v.tarefas.map((t) => t.nome)), { chave: key, criadas: 1, faltam: 1, ...o }),
    };
    return { h, asked };
  };
  it("o modelo vale pelo nome ou pelo id, e a resposta diz só o que entrou agora", async () => {
    for (const [modelo, first] of [["Bolo da Aurora", "Bolo"], ["m2", "Bolo"], ["passeio CURTO", "Mala"]]) {
      const { h, asked } = prepared();
      const said = await h.ask("preparar_compromisso", { id: "x", modelo });
      assert.equal(asked.find((a) => a.length)[0], first);
      assert.deepEqual(asked[0], [], "sem lista escondida, a busca é em todas");
      assert.match(said, /: Passagem \(2026-11-08\); Hotel \(2026-11-08\)\./);
      assert.doesNotMatch(said, /Mala/);
    }
  });
  it("trazer uma tarefa: o nome inteiro vale mesmo com outra que o contém; só um pedaço, com duas, pergunta", async () => {
    const brought = [];
    const h = house({ app: { resolvia_on: true, default_calendar: "calendar.casa" } });
    h.tools._lista = () => ({ id: "todo.casa", nome: "Casa" });
    h.home.bringPreview = () => ({ items: [{ uid: "1", summary: "Lavar o carro da Ana" }, { uid: "2", summary: "Lavar o carro" }, { uid: "3", summary: "Pagar o IPVA" }], canDelete: true });
    h.home.bring = async ({ uids }) => (brought.push(uids), { created: uids.length, removed: 0, items: [] });
    await h.ask("trazer_tarefas", { lista: "Casa", tarefas: ["lavar o carro"] }).catch(() => {});
    assert.deepEqual(brought, [["2"]]);
    await assert.rejects(h.ask("trazer_tarefas", { lista: "Casa", tarefas: ["lavar"] }), /Mais de uma tarefa/);
    await h.ask("trazer_tarefas", { lista: "Casa", tarefas: ["ipva"] }).catch(() => {});
    assert.deepEqual(brought[1], ["3"]);
  });
});

describe("O .zip do backup", () => {
  const DATA = JSON.stringify({ app_name: "CronologIA", app: { accent: "verde" }, calendars: {}, checks: { a: { at: "2026-11-01T10:00:00Z" } } });
  const file = (name, text) => ({ name, data: Buffer.from(text) });
  it("as entradas de um .zip; um .json ou um quebrado, nenhuma", () => {
    assert.deepEqual(zipEntries(makeZip([file("anexos/indice.json", "{}")])).map((e) => e.name), ["anexos/indice.json"]);
    for (const bad of [DATA, "PK", "PK\u0003\u0004quebrado", "Px que não é zip", "xK também não", ""]) assert.deepEqual(zipEntries(Buffer.from(bad)), [], bad);
  });
  it("o .zip feito no Mac traz arquivos a mais, que não são o backup", () => {
    for (const extra of ["__MACOSX/cronologia.json", "._cronologia.json", "pasta/._cronologia.json"]) {
      const zip = makeZip([file(extra, "lixo do Mac"), file("cronologia.json", DATA)]);
      assert.equal(parseImport(zip, "backup.zip").app.accent, "verde", extra);
      const other = makeZip([file(extra, "lixo do Mac"), file("outro-nome.json", DATA)]);
      assert.equal(parseImport(other, "backup.zip").app.accent, "verde", extra);
    }
    assert.equal(parseImport(makeZip([file("cronologia.json", DATA)]), "sem-extensao").app.accent, "verde");
    assert.equal(parseImport(Buffer.from(DATA), "backup.json").app.accent, "verde");
  });
});

describe("Os avisos do INMET", () => {
  it("o aviso começa agora: até quando; o de amanhã das 00:00 às 23:00, o dia todo; até as 22:59, com as horas", () => {
    const t = (d, h, m = 0) => at(2026, 11, d, h, m).getTime();
    const say = (a, b, now) => whenNotice({ inicio: a, fim: b }, now);
    assert.equal(say(t(3, 10), t(3, 18), t(3, 10)), "Até hoje às 18:00");
    assert.equal(say(t(4, 0), t(4, 23), t(3, 10)), "Amanhã, o dia todo");
    assert.equal(say(t(4, 0), t(4, 22, 59), t(3, 10)), "Amanhã, das 00:00 às 22:59");
  });
  it("o aviso que acaba na mesma hora em que começa não é aviso", () => {
    const row = (th, td) => `<tr><th align="left">${th}</th><td>${td}</td></tr>`;
    const item = (end) => `<item><link>https://x/avisos/rss/1</link><description><![CDATA[<table>${row("Status", "Alert")}${row("Evento", "Tempestade")}${row("Severidade", "Perigo")}${row("Início", "2026-12-28 14:00:00.0")}${row("Fim", end)}${row("Descrição", "Chuva.")}${row("Área", "Áreas: Sul Goiano")}</table>]]></description></item>`;
    assert.equal(readNotices(item("2026-12-28 15:00:00.0")).length, 1);
    assert.equal(readNotices(item("2026-12-28 14:00:00.0")).length, 0);
  });
  it("as marcas do HTML saem do texto", () => {
    assert.equal(stripHtml("Chuva <b>forte</b>"), "Chuva forte");
  });
  it("a tabela das regiões: de 2 a 60 nomes em cada um dos 27 estados", () => {
    const table = (uf, names) => ({ regioes: { ...structuredClone(REGIONS), ...(uf ? { [uf]: names } : {}) } });
    const names = (n) => Array.from({ length: n }, (_, i) => `Região ${"abcdefghij"[i % 10]}${"abcdefghij"[Math.floor(i / 10)]}`);
    checkRegions(table());
    checkRegions(table("GO", names(60)));
    checkRegions(table("GO", names(2)));
    for (const bad of [names(61), names(1), "Goiás", null]) assert.throws(() => checkRegions(table("GO", bad)), /as regiões dos avisos do INMET/);
    const wrong = structuredClone(REGIONS);
    delete wrong.GO;
    assert.throws(() => checkRegions({ regioes: { ...wrong, goias: names(3) } }), /as regiões dos avisos do INMET: goias/);
    for (const bad of [null, {}, { regioes: null }, { regioes: "x" }]) assert.throws(() => checkRegions(bad), /as regiões dos avisos do INMET/);
  });
});

describe("Os celulares escolhidos antes de a pessoa existir", () => {
  const old = (app, phones) => {
    const h = house({ app: {} });
    Object.assign(h.store.data.app, app);
    h.home.ownPhones = (n) => phones[n] || [];
    h.home.migratePhones();
    return h.store.data.app;
  };
  const PHONES = { Ana: ["mobile_app_ana"], Beto: ["mobile_app_beto"] };
  it("quem cuida, guardado pelo celular, vira a pessoa; o celular de ninguém sai", () => {
    const app = old({ alerts: { caregivers: ["mobile_app_ana", "Ana", "mobile_app_perdido", "Beto"] } }, PHONES);
    assert.deepEqual(app.alerts.caregivers, ["Ana", "Beto"]);
  });
  it("só o celular de uma pessoa guardado do jeito de antes também é acertado", () => {
    const app = old({ people: { Davi: { notify: "mobile_app_beto" }, Ana: { notify: "mobile_app_ana" }, Aurora: { pet: true } } }, PHONES);
    assert.deepEqual(app.people, { Davi: { care: "Beto" }, Ana: {}, Aurora: { pet: true } });
  });
});
