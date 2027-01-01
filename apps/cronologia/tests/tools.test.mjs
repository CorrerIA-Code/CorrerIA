// ai/tools.js: the tools of the CorrerIA (WhatsApp, Claude and Gemini) — the list (names, JSON Schema), the
// readings (resumo, agenda, cadastros, placar) and the writings (criar, editar, apagar, marcar feito, pular, pontos)
// with the same functions as the screen (a real Home and Store; Home Assistant and the calendars faked in memory).
// The errors say what is valid (400); an unknown tool is 404. People and places are made up (Ana, Beto).
import { at, makeLog, tmpDir, addDaysYmd } from "./helpers.mjs";
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { Home } from "../rootfs/app/services/home.js";
import { Store } from "../rootfs/app/data/store.js";
import { TOOLS, INSTRUCTIONS, itemList } from "../rootfs/app/ai/definitions.js";
import { parseDay, parseTime, repeatText, partsId, whenMs } from "../rootfs/app/ai/tool-values.js";
import { Tools } from "../rootfs/app/ai/tools.js";
import { parseKind } from "../rootfs/app/services/kinds.js";
import { TodoLists } from "../rootfs/app/integrations/todos.js";
import { useDayParts } from "../rootfs/app/services/kinds.js";

const NOW = at(2026, 11, 2, 14, 0); // Monday
let dir;
beforeEach(() => {
  mock.timers.enable({ apis: ["setTimeout", "setInterval", "Date"], now: NOW.getTime() });
  dir = tmpDir("cronologia-ferr-");
});
afterEach(() => {
  mock.timers.reset();
  fs.rmSync(dir, { recursive: true, force: true });
});

const ROUTINE = "#rotina\nQuem faz: Ana\nPontos: 10";
const BED = "#rotina\nQuem faz: Beto\nPontos: 5\nVolta: 2 dias depois de feita\nFeito em: 31/10/2026";
const FILTER = "#manutenção\nQuem faz: Ana\nA cada: 6 meses\nAvisar: 7 dias antes\nFeito em: 30/04/2026\nPontos: 30";

/** The calendars of a made-up house: events in memory, created, changed and deleted like Home Assistant does. */
function calendars() {
  return {
    "calendar.casa": [
      { uid: "lixo", summary: "Tirar o lixo", start: "2026-11-02", end: "2026-11-03", rrule: "FREQ=DAILY", recurrence_id: "20261102", description: ROUTINE },
      { uid: "cama", summary: "Arrumar a cama", start: "2026-11-02", end: "2026-11-03", description: BED },
      { uid: "vitd", summary: "Vitamina D", start: "2026-11-02T08:00:00-03:00", end: "2026-11-02T08:15:00-03:00", rrule: "FREQ=DAILY", recurrence_id: "20261102T080000", description: "#remédio\nDose: 1 gota\nQuem toma: Beto" },
      { uid: "net", summary: "Internet", start: "2026-11-04", end: "2026-11-05", description: "#conta\nValor: R$ 119,90" },
      { uid: "filtro", summary: "Trocar o filtro", start: "2026-10-30", end: "2026-10-31", description: FILTER },
    ],
    "calendar.pessoal": [
      { uid: "dent", summary: "Dentista", start: "2026-11-03T15:00:00-03:00", end: "2026-11-03T16:00:00-03:00", location: "Clínica Sorriso", description: "Levar o cartão" },
      { uid: "pil", summary: "Pilates", start: "2026-11-02T18:00:00-03:00", end: "2026-11-02T19:00:00-03:00", rrule: "FREQ=WEEKLY", recurrence_id: "20261102T180000" },
      { uid: "viagem", summary: "Viagem", start: "2026-11-02", end: "2026-11-05" },
    ],
    "calendar.feriados": [
      { uid: "fin", summary: "Finados", start: "2026-11-02", end: "2026-11-03" },
      { summary: "Sem uid", start: "2026-11-02T10:00:00-03:00", end: "2026-11-02T11:00:00-03:00" },
    ],
    "calendar.familia": [{ uid: "nat", summary: "Natação", start: "2026-11-02T07:00:00-03:00", end: "2026-11-02T08:00:00-03:00" }],
    "calendar.escondido": [{ uid: "seg", summary: "Segredo", start: "2026-11-02T09:00:00-03:00", end: "2026-11-02T10:00:00-03:00" }],
    "calendar.quebrado": [],
    "calendar.fora": [],
  };
}
const FEATURES = { "calendar.casa": 7, "calendar.pessoal": 7, "calendar.feriados": 0, "calendar.familia": 3, "calendar.escondido": 7, "calendar.quebrado": 7, "calendar.fora": 7 };
const OFFLINE = ["Fora", "Quebrado"]; // the unavailable one and the one whose reading fails, both named in the answers
const NAMES = { "calendar.casa": "Casa", "calendar.pessoal": "Pessoal", "calendar.feriados": "Feriados", "calendar.familia": "Família", "calendar.escondido": "Escondido", "calendar.quebrado": "Quebrado", "calendar.fora": "Fora" };
const msOf = (s) => (/^\d{4}-\d{2}-\d{2}$/.test(s) ? new Date(`${s}T00:00:00`).getTime() : Date.parse(s));

function setup({ app = {}, gerencia = null } = {}) {
  const store = new Store(dir, makeLog());
  store.setApp({ score: { enabled: true, participants: ["Ana", "Beto"] }, demerits: [{ id: "toalha", title: "Toalha molhada", points: 5 }], event_details: true, ...app });
  store.setCalendar("calendar.escondido", { hidden: true });
  store.setCalendar("calendar.pessoal", { name: "Pessoal da Ana" });
  const evs = calendars();
  let seq = 0;
  const model = {
    create(cal, ev) {
      const { dtstart, dtend, ...rest } = ev;
      evs[cal].push({ uid: `novo-${++seq}`, ...rest, start: ev.start || dtstart, end: ev.end || dtend });
    },
    update(cal, uid, ev, rid) {
      const { dtstart, dtend, ...rest } = ev;
      const i = evs[cal].findIndex((e) => e.uid === uid && (!rid || e.recurrence_id === rid));
      // one day of a series stays a day of the series
      evs[cal][i] = { ...(rid ? { recurrence_id: rid, rrule: evs[cal][i].rrule } : {}), uid, ...rest, start: ev.start || dtstart, end: ev.end || dtend };
    },
    remove(cal, uid, rid) {
      evs[cal] = evs[cal].filter((e) => !(e.uid === uid && (!rid || e.recurrence_id === rid)));
      if (cal === "calendar.casa") home.tracked.get(cal).events = evs[cal];
    },
  };
  const ha = { ready: true, sent: [], fail: null };
  ha.send = async (msg) => {
    ha.sent.push(msg);
    if (ha.fail && ha.fail(msg)) throw Object.assign(new Error(ha.failMessage || "falhou"), { code: ha.failCode || "failed" });
    if (msg.type === "calendar/event/create") model.create(msg.entity_id, msg.event);
    if (msg.type === "calendar/event/update") model.update(msg.entity_id, msg.uid, msg.event, msg.recurrence_id);
    if (msg.type === "calendar/event/delete") model.remove(msg.entity_id, msg.uid, msg.recurrence_id);
    return null;
  };
  ha.subscribe = () => ({ unsubscribe() {} });
  ha.on = () => {};
  const calStates = new Map(Object.keys(FEATURES).map((id) => [id, { state: id === "calendar.fora" ? "unavailable" : "off", attributes: { friendly_name: NAMES[id], supported_features: FEATURES[id] } }]));
  const g = gerencia || { state: { ligado: false, contas: [] } };
  g.calls = [];
  g.act = async (action, body) => g.calls.push([action, body]);
  const home = new Home({ ha, store, log: makeLog(), rest: "http://ha/api", token: "", calState: () => calStates, gerencia: g, todos: null, onChange: () => {} });
  home.tracked.set("calendar.casa", { sub: null, poll: null, events: evs["calendar.casa"], day: "2026-11-02" });
  home.trocas.casa = () => ({ ler: async (id) => evs[id], pode: (id) => FEATURES[id], mandar: (msg) => ha.send(msg), espera: async () => {}, log: makeLog() });
  home.persons.set("person.ana", { id: "person.ana", name: "Ana", user_id: "u-ana", trackers: [] });
  const calls = [];
  const log = makeLog();
  const f = new Tools({
    store,
    home,
    gerencia: g,
    gerenciaOn: () => store.data.app.gerencia_on === true,
    calStates: () => calStates,
    fetchEvents: async (cal, start, end) => {
      if (cal === "calendar.quebrado") throw new Error("HTTP 500");
      const a = Date.parse(start);
      const b = Date.parse(end);
      return evs[cal].filter((e) => msOf(e.start) < b && msOf(e.end) > a).map((e) => ({ ...e }));
    },
    createEvent: async (cal, ev, opts) => {
      calls.push(["create", cal, ev, ...(Object.keys(opts).length ? [opts] : [])]);
      model.create(cal, ev);
    },
    updateEvent: async (cal, uid, ev, opts) => {
      calls.push(["update", cal, uid, ev, opts]);
      if (!(FEATURES[cal] & 4)) return home.trocas.mudar({ cal, uid, event: ev, raw: opts.antes }); // (o do Google: data/swap-event.js)
      model.update(cal, uid, ev, opts.recurrence_id);
    },
    deleteEvent: async (cal, uid, opts) => {
      calls.push(["delete", cal, uid, opts]);
      model.remove(cal, uid, opts.recurrence_id);
    },
    // As folhas de um MemorIA de mentira
    acharFolha: async (v) => {
      if (!v.trim()) return null;
      const x = [{ id: "f1", titulo: "Limpar o filtro" }, { id: "f2", titulo: "Regar as plantas" }].find((y) => y.id === v || y.titulo.toLowerCase() === v.toLowerCase());
      if (!x) throw new Error(`não achei a folha "${v}" no MemorIA.`);
      return x;
    },
    log,
  });
  const ANA = { pessoa: { id: "person.ana", nome: "Ana" }, cliente: "Claude" };
  const call = (name, args = {}, who = ANA) => f.callFn(name, args, who, new Date());
  const read = async (name, args) => JSON.parse((await call(name, args)).texto);
  /** The message of a refused call (400). */
  const refused = async (name, args, re) => {
    await assert.rejects(call(name, args), (err) => {
      assert.equal(err.status, 400, err.message);
      if (re) assert.match(err.message, re);
      return true;
    });
  };
  return { f, store, home, ha, evs, calls, call, read, refused, gerencia: g, log };
}

// ------------------------------------------------------------------ the list

describe("the list of tools (the contract with the CorrerIA)", () => {
  it("5 to 100 tools (what the CorrerIA reads of each module), names [a-z0-9_] up to 40, a title, a description and a JSON Schema object each", () => {
    const l = itemList();
    assert.ok(l.length >= 5 && l.length <= 100, String(l.length));
    for (const t of l) {
      assert.match(t.nome, /^[a-z0-9_]{1,40}$/);
      assert.ok(t.titulo && t.descricao.length > 20, t.nome);
      assert.equal(t.entrada.type, "object");
      assert.equal(t.entrada.additionalProperties, false);
      for (const r of t.entrada.required) assert.ok(r in t.entrada.properties, `${t.nome}.${r}`);
      assert.equal(typeof t.grava, "boolean");
      assert.equal(typeof t.apaga, "boolean");
    }
    assert.deepEqual(l.filter((t) => t.apaga).map((t) => t.nome), ["apagar_compromisso", "copias_antigas", "mudar_extrato", "demeritos", "pessoas", "apagar_preparativos", "gerenciar_voo", "guardar_documento"]);
    assert.deepEqual(l.filter((t) => !t.grava).map((t) => t.nome), ["resumo", "agenda", "cadastros", "placar", "apagados", "ler_arquivo", "calendarios", "opcoes", "horario_livre", "mandar_compromisso", "remedios_da_viagem", "preparativos", "anexos", "indicadores", "feriados", "agora", "rotinas_esquecidas", "diarista", "voos", "jogos_do_time", "cotas", "vacinas", "documentos", "carros", "medidas", "informacoes_medicas", "como_usar"]); // Os anexos (só lista); Os indicadores; Voos e cotas; Informacoes_medicas; Apagados
    assert.equal(TOOLS[0].nome, "resumo");
    assert.match(INSTRUCTIONS, /cronologia_resumo/);
    assert.match(INSTRUCTIONS, /AAAA-MM-DD/);
  });
  it("1.192.0 (a revisão: «Sim, todos»): the list follows what is on (the toolList(on) of the ResolvIA)", async () => {
    const names = (on) => itemList(on).map((t) => t.nome);
    const props = (on, name) => Object.keys(itemList(on).find((t) => t.nome === name).entrada.properties);
    assert.deepEqual(names({ placar: true, resolvia: true, feriados: true, ia: true }), names());
    // the placar off: none of its tools, no pontos elsewhere; recompensas only turns it on
    const noScoreboard = names({ placar: false });
    for (const n of ["placar", "dar_pontos", "definir_premio", "premio_entregue", "mudar_extrato", "demeritos"]) assert.ok(!noScoreboard.includes(n), n);
    assert.ok(noScoreboard.includes("recompensas"));
    assert.deepEqual(props({ placar: false }, "recompensas"), ["ligado", "participantes"]);
    assert.match(itemList({ placar: false }).find((t) => t.nome === "recompensas").descricao, /desligado.*ligado true/);
    for (const n of ["criar_compromisso", "editar_compromisso", "alterar_rotinas"]) assert.ok(!props({ placar: false }, n).includes("pontos"), n);
    assert.ok(!props({ placar: false }, "mudar_opcoes").includes("placar_na_tela_cheia"));
    assert.ok(props({}, "criar_compromisso").includes("pontos"));
    // the ResolvIA off: no levar, no trazer, no options of its lists
    assert.deepEqual(names().filter((n) => !names({ resolvia: false }).includes(n)), ["levar_para_resolvia", "trazer_tarefas"]);
    assert.ok(!props({ resolvia: false }, "mudar_opcoes").includes("listas_de_fora"));
    // the Feriados off: no tool, no pular_feriados; Usar IA off: no ler_arquivo
    assert.deepEqual(names().filter((n) => !names({ feriados: false }).includes(n)), ["feriados"]);
    assert.ok(!props({ feriados: false }, "criar_compromisso").includes("pular_feriados"));
    assert.deepEqual(names().filter((n) => !names({ ia: false }).includes(n)), ["ler_arquivo"]);
    // the list of the app: by its switches (the placar on in setup; the ResolvIA off)
    const { f, store } = setup();
    assert.deepEqual(f.enabled(), { placar: true, notas: true, local: true, sair: false, carros: false, folhas: false, resolvia: false, feriados: true, ia: true, diarista: false, vacinas: false, medidas: false, documentos: false, preparos: false, livre: false, mandar: false, contagem: false, mala: false, copias: false, futebol: false, familia: false });
    assert.deepEqual(f.listItems().map((t) => t.nome), names({ carros: false, resolvia: false, copias: false, diarista: false, vacinas: false, medidas: false, documentos: false, preparos: false, livre: false, mandar: false, contagem: false, mala: false, futebol: false }));
    store.setApp({ score: { enabled: false, participants: ["Ana"] }, feriados: false, ai_off: true, resolvia_on: true });
    assert.deepEqual(f.enabled(), { placar: false, notas: true, local: true, sair: false, carros: false, folhas: false, resolvia: true, feriados: false, ia: false, diarista: false, vacinas: false, medidas: false, documentos: false, preparos: false, livre: false, mandar: false, contagem: false, mala: false, copias: false, futebol: false, familia: false });
    assert.ok(!f.listItems().some((t) => ["placar", "feriados", "ler_arquivo"].includes(t.nome)));
  });
  it("1.192.0: Opções › Feriados by the tools: opcoes shows it, mudar_opcoes turns it off and on, the tool refuses while off", async () => {
    const { store, read, call, refused } = setup();
    assert.equal((await read("opcoes")).opcoes.feriados, true);
    assert.match((await call("mudar_opcoes", { feriados: false })).texto, /sem os feriados/);
    assert.equal(store.data.app.feriados, false);
    assert.equal((await read("opcoes")).opcoes.feriados, false);
    await refused("feriados", {}, /feriados estão desligados.*feriados true/);
    await refused("mudar_opcoes", { feriados: "sim" }, /feriados: true ou false/);
    assert.match((await call("mudar_opcoes", { feriados: true })).texto, /os feriados aparecem/);
    assert.equal(store.data.app.feriados, undefined);
    assert.match((await call("feriados", { quantos: 1 })).texto, /\d{4}-\d{2}-\d{2}/);
  });
  it("1.110.0: ler_arquivo: the AI of the app reads the photo or the PDF of the conversation; nothing is created", async () => {
    const { f, calls } = setup();
    const def = itemList().find((t) => t.nome === "ler_arquivo");
    assert.deepEqual([def.grava, def.apaga, def.anexo], [false, false, ["image/jpeg", "image/png", "image/webp", "application/pdf"]]);
    const file = (kind = "image/jpeg", b64 = "data:image/jpeg;base64,/9j/AAAA") => ({ tipo: kind, nome: "convite.jpg", b64 });
    const bad = (attachment, re) => assert.rejects(f.callFn("ler_arquivo", {}, { anexo: attachment }), (err) => err.status === 400 && re.test(err.message));
    await bad(file(), /não está disponível/);
    let got = null;
    f.ler = async (x) => {
      got = x;
      return { provider: "IA de teste", events: [{ title: "Festa da Lia", date: "2026-12-05", start: "15:00", end: "18:00", end_date: "", location: "Buffet Alegria", notes: "Levar\npresente", repeat: "" }, { title: "Vacina", date: "2026-12-10", start: "", end: "", end_date: "", location: "", notes: "", repeat: "yearly" }] };
    };
    const out = await f.callFn("ler_arquivo", { dica: "o convite" }, { anexo: file() });
    assert.equal(out.grava, false);
    assert.equal(out.texto, "No arquivo (lido pela IA do CronologIA, IA de teste) há 2 compromissos:\n- Festa da Lia · 2026-12-05 15:00–18:00 · Buffet Alegria · observações: Levar presente\n- Vacina · 2026-12-10 · repete todo ano\nNada foi criado. Mostre à pessoa e crie com cronologia_criar_compromisso os que ela quiser.");
    assert.deepEqual(got, { text: "o convite", images: [{ data: "/9j/AAAA", mime: "image/jpeg" }] });
    assert.equal(calls.length, 0);
    f.ler = async () => ({ events: [] });
    assert.match((await f.callFn("ler_arquivo", {}, { anexo: file("application/pdf", "JVBERi0=") })).texto, /não achou nenhum compromisso/);
    await bad(null, /Falta o arquivo/);
    await bad(file("image/heic"), /lê foto \(JPG, PNG ou WebP\) ou PDF/);
    f.ler = async () => {
      throw new Error("a IA está desligada no CronologIA.");
    };
    await bad(file(), /não conseguiu ler o arquivo: a IA está desligada.*sem inventar/);
    // All the photos of the message go to the AI together
    f.ler = async (x) => {
      got = x;
      return { events: [{ title: "Aula", date: "2026-12-07", start: "", end: "", end_date: "", location: "", notes: "", repeat: "" }] };
    };
    const several = await f.callFn("ler_arquivo", {}, { anexo: file(), anexos: [file(), file("image/heic"), file("image/png", "data:image/png;base64,iVBO")] });
    assert.deepEqual(got.images, [{ data: "/9j/AAAA", mime: "image/jpeg" }, { data: "iVBO", mime: "image/png" }]);
    assert.match(several.texto, /^Nos 2 arquivos \(lido pela IA do CronologIA\) há 1 compromisso:/);
    await assert.rejects(f.callFn("ler_arquivo", {}, { anexos: [file("image/heic")] }), (err) => err.status === 400 && /lê foto/.test(err.message));
  });
  it("an unknown tool is 404; arguments that are not an object count as none", async () => {
    const { f, call } = setup();
    await assert.rejects(f.callFn("voar", {}), (err) => err.status === 404 && /Ferramenta desconhecida: voar/.test(err.message));
    await assert.rejects(f.callFn(undefined), (err) => err.status === 404);
    assert.ok((await f.callFn("cadastros", ["x"])).texto.startsWith("{"));
    assert.equal((await call("resumo")).grava, false);
  });
});

// ------------------------------------------------------------------ helpers

describe("dates, times and ids as the AI writes them", () => {
  const today = at(2026, 11, 2);
  it("days: AAAA-MM-DD, DD/MM/AAAA, DD/MM, hoje, amanhã, depois de amanhã, ontem; a day that doesn't exist is refused", () => {
    const d = (v) => {
      const t = parseDay(v, today);
      return `${t.getFullYear()}-${t.getMonth() + 1}-${t.getDate()}`;
    };
    assert.equal(d("2026-12-25"), "2026-12-25");
    assert.equal(d("25/12/2026"), "2026-12-25");
    assert.equal(d("5/1"), "2027-1-5"); // in November, the next January
    assert.equal(d("20/10"), "2026-10-20");
    assert.equal(d(""), "2026-11-2");
    assert.equal(d("Amanhã"), "2026-11-3");
    assert.equal(d("depois de amanhã"), "2026-11-4");
    assert.equal(d("ontem"), "2026-11-1");
    // DD/MM without the year, around the turn of the year: the nearest day
    for (const [v, now, correct] of [
      ["05/01", [2026, 11, 26], [2027, 0, 5]], ["30/12", [2027, 0, 2], [2026, 11, 30]], ["20/12", [2026, 11, 26], [2026, 11, 20]],
      ["10/09", [2026, 11, 26], [2026, 8, 10]], ["29/02", [2027, 11, 1], [2028, 1, 29]],
    ]) assert.equal(+parseDay(v, new Date(...now)), +new Date(...correct), `${v} em ${now}`);
    // the end of a period comes after its start; what was done is never ahead
    const christmas = at(2026, 12, 25);
    assert.equal(+parseDay("10/01", christmas, "ate", { desde: at(2026, 12, 20) }), +at(2027, 1, 10));
    assert.equal(+parseDay("31/12", christmas, "ate", { desde: at(2027, 1, 1) }), +at(2027, 12, 31));
    assert.equal(+parseDay("20/12", christmas, "ate", { desde: at(2026, 12, 20) }), +at(2026, 12, 20), "the same day");
    assert.equal(+parseDay("15/03", christmas, "ultima_vez", { limite: christmas }), +at(2026, 3, 15));
    assert.equal(+parseDay("30/12", at(2027, 1, 2), "ultima_vez", { limite: at(2027, 1, 2) }), +at(2026, 12, 30));
    assert.throws(() => parseDay("30/02", today), /inválida/);
    assert.throws(() => parseDay("10/13", today), /inválida/);
    assert.throws(() => parseDay("2026-02-30", today, "data"), /data: data inválida \(2026-02-30\)\. Use AAAA-MM-DD/);
    assert.throws(() => parseDay("sexta", today), /inválida/);
  });
  it("times: HH:MM, H:MM, 9h, 9h30, 14:00:00", () => {
    assert.equal(parseTime("9:05"), "09:05");
    assert.equal(parseTime("9h"), "09:00");
    assert.equal(parseTime("9h30"), "09:30");
    assert.equal(parseTime("14:00:00"), "14:00");
    assert.equal(parseTime("7"), "07:00");
    assert.throws(() => parseTime("25:00", "fim"), /fim: horário inválido \(25:00\)\. Use HH:MM/);
    assert.throws(() => parseTime("de tarde"), /inválido/);
  });
  it("the repetition in words, the until in the time of the house", () => {
    assert.equal(repeatText(""), "");
    assert.equal(repeatText("FREQ=DAILY"), "todo dia");
    assert.equal(repeatText("RRULE:FREQ=DAILY;INTERVAL=2"), "a cada 2 dias");
    assert.equal(repeatText("FREQ=WEEKLY;BYDAY=MO,WE"), "toda semana (seg, qua)");
    assert.equal(repeatText("FREQ=MONTHLY;COUNT=3"), "todo mês, 3 vezes");
    assert.equal(repeatText("FREQ=MONTHLY;BYDAY=MO,TU,WE,TH,FR;BYSETPOS=-1;UNTIL=20270331"), "todo mês (no último dia útil) até 31/03/2027");
    assert.equal(repeatText("FREQ=YEARLY;UNTIL=20271231"), "todo ano até 31/12/2027");
    assert.equal(repeatText("FREQ=YEARLY;BYMONTH=2;BYMONTHDAY=28,29;BYSETPOS=-1"), "todo ano (29/02; nos anos sem ele, 28/02)");
    // 23:59:59 of 15/12 here is 02:59:59 of 16/12 in UTC
    assert.equal(repeatText("FREQ=WEEKLY;UNTIL=20261216T025959Z"), "toda semana até 15/12/2026");
    assert.equal(repeatText("FREQ=HOURLY"), "repete");
  });
  it("ids: calendar|uid|when (the uid may have |); recurrence ids and starts", () => {
    assert.deepEqual(partsId("calendar.casa|a|b|2026-11-02"), { cal: "calendar.casa", uid: "a|b", quando: "2026-11-02" });
    assert.equal(partsId("calendar.casa"), null);
    assert.equal(partsId("calendar.casa||x"), null);
    assert.equal(partsId("calendar.casa|x|"), null);
    assert.equal(whenMs("20261102"), at(2026, 11, 2).getTime());
    assert.equal(whenMs("20261102T080000"), at(2026, 11, 2, 8).getTime());
    assert.equal(whenMs("20261102T110000Z"), at(2026, 11, 2, 8).getTime());
    assert.equal(whenMs("2026-11-02T08:00:00-03:00"), at(2026, 11, 2, 8).getTime());
    assert.ok(Number.isNaN(whenMs("ontem")));
    // O Google dá a ocorrência de um evento que se repete como <id do evento>_<a data>
    assert.equal(whenMs("abc123xyz_20261102T110000Z"), at(2026, 11, 2, 8).getTime());
    assert.equal(whenMs("abc123xyz_20261102"), at(2026, 11, 2).getTime());
  });
});

// ------------------------------------------------------------------ reading

describe("resumo", () => {
  it("today and tomorrow, the doses, the chores, the bills (GerencIA too), the maintenance, the placar and the default calendar", async () => {
    const gerencia = { state: { ligado: true, contas: [
      { id: "v:r1:2026-11", descricao: "Aluguel", valor: 1500, vencimento: "2026-11-05", pago: false },
      { id: "f:c1|2026-10-28", descricao: "Fatura do cartão", valor: 300, vencimento: "2026-10-28", pago: false },
      { id: "v:r2:2026-11", descricao: "Condomínio", valor: 800, vencimento: "2026-11-30", pago: false },
      { id: "v:r3:2026-11", descricao: "Luz", valor: 90, vencimento: "2026-11-03", pago: true },
    ] } };
    const { read } = setup({ app: { gerencia_on: true }, gerencia });
    const r = await read("resumo");
    assert.equal(r.agora, "2026-11-02 14:00 (segunda)");
    // plain events only (the models have their own lists), the hidden calendar left out, the broken one named
    assert.deepEqual(r.compromissos.hoje.map((e) => e.titulo), ["Finados", "Viagem", "Natação", "Sem uid", "Pilates"]);
    assert.deepEqual(r.compromissos.amanha.map((e) => e.titulo), ["Viagem", "Dentista"]);
    const journey = r.compromissos.hoje.find((e) => e.titulo === "Viagem");
    assert.deepEqual(journey, { id: "calendar.pessoal|viagem|2026-11-02", de: "Ana", titulo: "Viagem", data: "2026-11-02", dia_todo: true, ate: "2026-11-04", calendario: "Pessoal da Ana" });
    // De quem é: a pessoa do calendário; sem pessoa, a casa
    assert.ok(r.compromissos.hoje.every((e) => e.de === "Ana" || e.de === "casa"), JSON.stringify(r.compromissos.hoje.map((e) => [e.titulo, e.calendario, e.de])));
    const pillEl = r.compromissos.hoje.find((e) => e.titulo === "Pilates");
    assert.equal(pillEl.id, "calendar.pessoal|pil|20261102T180000");
    assert.equal(pillEl.repete, "toda semana");
    assert.equal(r.compromissos.amanha[1].local, "Clínica Sorriso");
    assert.equal(r.compromissos.amanha[1].notas, "Levar o cartão");
    assert.deepEqual(r.calendarios_sem_resposta, OFFLINE);
    assert.deepEqual(r.remedios_hoje, [{ id: "calendar.casa|vitd|20261102T080000", nome: "Vitamina D", hora: "08:00", dose: "1 gota", quem: "Beto", situacao: "atrasado (360 min)" }]);
    const labelText = Object.fromEntries(r.rotinas_hoje.map((x) => [x.nome, x]));
    assert.deepEqual(labelText["Tirar o lixo"], { id: "calendar.casa|lixo|20261102", nome: "Tirar o lixo", quando: "dia todo", quem: "Ana", pontos: 10, situacao: "a fazer" });
    assert.equal(labelText["Arrumar a cama"].volta, "2 dias depois de feita");
    assert.deepEqual(r.contas.map((c) => [c.nome, c.situacao, c.origem]), [
      ["Fatura do cartão", "atrasada", "GerencIA"],
      ["Internet", "a pagar", "calendário"],
      ["Aluguel", "a pagar", "GerencIA"],
    ]);
    assert.equal(r.contas[0].id, "gerencia|f:c1|2026-10-28");
    assert.deepEqual(r.manutencao, [{ id: "calendar.casa|filtro|2026-10-30", nome: "Trocar o filtro", proxima: "2026-10-30", situacao: "vencida há 3 dias", a_cada: "6 meses", quem: "Ana", ultima_vez: "2026-04-30", pontos: 30 }]);
    assert.deepEqual(r.placar, { periodo: "2 a 8 de nov", ate: "2026-11-08", pontos: { Ana: 0, Beto: 0 }, lider: "ninguém pontuou" });
    assert.equal(r.calendario_padrao, "Casa (calendar.casa)");
    assert.equal(r.ferias, undefined);
  });
  it("o que as férias deixaram em dois dias no calendário: o resumo diz qual sobra, como a tela", async () => {
    const { read, home } = setup();
    assert.equal((await read("resumo")).em_dois_dias, undefined);
    home.sobras = () => [{ cal: "calendar.casa", nome: "Trocar o filtro", sai: "2026-11-09", fica: "2026-11-12" }];
    const [x] = (await read("resumo")).em_dois_dias;
    assert.deepEqual([x.nome, x.calendario, x.sobra_em, x.vale_em], ["Trocar o filtro", "Casa", "2026-11-09", "2026-11-12"]);
    assert.match(x.porque, /não deixou tirar/);
    home.sobras = () => ["dois", "um"].map((duvida) => ({ cal: "calendar.casa", nome: "Trocar o filtro", sai: "2026-11-12", fica: "2026-11-09", duvida }));
    const { em_dois_dias: two, fora_do_dia: one } = await read("resumo");
    assert.deepEqual([two.length, two[0].sobra_em, one.length, one[0].esta_em, one[0].vale_em], [1, "2026-11-12", 1, "2026-11-12", "2026-11-09"]);
    for (const y of [two[0], one[0]]) assert.match(y.porque, /não tem certeza .* não mexe em nenhum/);
  });
  it("vacation: said with its rule; maintenance paused; no placar or points with the placar off; doses marked and skipped", async () => {
    const { read, store } = setup({ app: { away: { from: "2026-11-01", to: "2026-11-06" }, score: { enabled: false, participants: [] }, default_calendar: "calendar.pessoal" } });
    store.setCheck("calendar.casa|vitd|20261102T080000", { by: "Beto", kind: "remedio" });
    const r = await read("resumo");
    assert.deepEqual(r.ferias, { de: "2026-11-01", ate: "2026-11-06", agora: true, regra: "rotinas, tarefas e manutenção pausadas; remédios continuam" });
    assert.equal(r.manutencao[0].situacao, "pausada nas férias");
    assert.equal(r.manutencao[0].pontos, undefined);
    assert.deepEqual(r.rotinas_hoje, []);
    assert.equal(r.placar, undefined);
    assert.equal(r.remedios_hoje[0].situacao, "tomado");
    assert.equal(r.remedios_hoje[0].marcado_por, "Beto");
    assert.equal(r.calendario_padrao, "Pessoal da Ana (calendar.pessoal)");
    store.setCheck("calendar.casa|vitd|20261102T080000", { by: "Beto", kind: "remedio", skipped: true });
    assert.equal((await read("resumo")).remedios_hoje[0].situacao, "pulado");
  });
  it("the states of a dose and of a chore (on time, later, done by whom, skipped, late days, yesterday's)", async () => {
    const { read, evs, home, store } = setup();
    evs["calendar.casa"].push(
      { uid: "omega", summary: "Ômega 3", start: "2026-11-02T13:50:00-03:00", end: "2026-11-02T14:05:00-03:00", description: "#remédio\nQuem toma: Ana" },
      { uid: "jantar", summary: "Remédio da noite", start: "2026-11-02T21:00:00-03:00", end: "2026-11-02T21:15:00-03:00", description: "#remédio" },
      { uid: "plantas", summary: "Regar as plantas", start: "2026-11-01", end: "2026-11-02", rrule: "FREQ=DAILY", recurrence_id: "20261101", description: "#rotina\nPeríodo: manhã" },
      { uid: "louca", summary: "Lavar a louça", start: "2026-11-02T20:00:00-03:00", end: "2026-11-02T20:30:00-03:00", description: "#rotina\nPontos: 0" },
      { uid: "roupa", summary: "Lavar a roupa", start: "2026-10-30", end: "2026-10-31", description: "#rotina\nVolta: 3 dias depois de feita" },
      { uid: "manha", summary: "Abrir as janelas", start: "2026-11-02", end: "2026-11-03", description: "#rotina\nPeríodo: manhã" },
    );
    home.tracked.get("calendar.casa").events = evs["calendar.casa"];
    store.setCheck("calendar.casa|lixo|20261102", { by: "Ana", kind: "rotina" });
    store.setCheck("calendar.casa|louca|2026-11-02T20:00:00-03:00", { by: "Beto", kind: "rotina", skipped: true });
    const r = await read("resumo");
    const med = Object.fromEntries(r.remedios_hoje.map((x) => [x.nome, x.situacao]));
    assert.deepEqual(med, { "Vitamina D": "atrasado (360 min)", "Ômega 3": "na hora", "Remédio da noite": "mais tarde" });
    const labelText = Object.fromEntries(r.rotinas_hoje.map((x) => [x.nome, x]));
    assert.equal(labelText["Tirar o lixo"].situacao, "feita");
    assert.equal(labelText["Tirar o lixo"].feita_por, "Ana");
    assert.equal(labelText["Lavar a louça"].situacao, "pulada");
    assert.equal(labelText["Lavar a louça"].quando, "20:00");
    assert.equal(labelText["Lavar a louça"].feita_por, undefined);
    assert.equal(labelText["Regar as plantas"].situacao, "de ontem, não feita");
    assert.equal(labelText["Lavar a roupa"].situacao, "atrasada 3 dias");
    assert.equal(labelText["Abrir as janelas"].quando, "de manhã");
  });
});

describe("agenda", () => {
  it("from today to 7 days by default, every visible calendar, with the model of an event", async () => {
    const { read } = setup();
    const r = await read("agenda");
    assert.deepEqual(r.periodo, { de: "2026-11-02", ate: "2026-11-09" });
    assert.equal(r.encontrados, r.eventos.length);
    assert.ok(!r.eventos.some((e) => e.titulo === "Segredo"), "hidden calendar left out");
    const net = r.eventos.find((e) => e.titulo === "Internet");
    assert.equal(net.modelo, "Conta a pagar");
    assert.equal(net.valor, 119.9);
    const vit = r.eventos.find((e) => e.titulo === "Vitamina D");
    assert.deepEqual([vit.modelo, vit.dose, vit.quem, vit.inicio, vit.fim], ["Remédio", "1 gota", "Beto", "08:00", "08:15"]);
    const bed = r.eventos.find((e) => e.titulo === "Arrumar a cama");
    assert.equal(bed.volta, "2 dias depois de feita");
    assert.equal(bed.pontos, 5);
    assert.deepEqual(r.calendarios_sem_resposta, OFFLINE);
  });
  it("a search, one calendar (by name, even a hidden one), a limit; the maintenance says how often", async () => {
    const { read } = setup();
    let r = await read("agenda", { busca: "clínica" });
    assert.deepEqual(r.eventos.map((e) => e.titulo), ["Dentista"]);
    r = await read("agenda", { calendario: "escondido" });
    assert.deepEqual(r.eventos.map((e) => e.titulo), ["Segredo"]);
    r = await read("agenda", { de: "2026-10-30", ate: "2026-10-30", calendario: "calendar.casa" });
    assert.deepEqual(r.eventos.map((e) => [e.titulo, e.a_cada, e.notas]), [["Trocar o filtro", "6 meses", undefined]]);
    r = await read("agenda", { limite: 2 });
    assert.equal(r.mostrando, 2);
    assert.ok(r.encontrados > 2);
    assert.deepEqual(r.calendarios_sem_resposta, OFFLINE);
  });
  it("an event that ends after midnight says the day; one of several days says until when", async () => {
    const { read, evs } = setup();
    evs["calendar.pessoal"].push({ uid: "festa", summary: "Festa", start: "2026-11-04T22:00:00-03:00", end: "2026-11-05T02:00:00-03:00" });
    const r = await read("agenda", { calendario: "Pessoal da Ana", busca: "festa" });
    assert.deepEqual(r.eventos[0], { id: "calendar.pessoal|festa|2026-11-04T22:00:00-03:00", de: "Ana", titulo: "Festa", data: "2026-11-04", inicio: "22:00", fim: "02:00", termina: "2026-11-05", calendario: "Pessoal da Ana" });
  });
  it("a long period comes in parts: proximo says where the next one starts", async () => {
    const { read } = setup();
    const period = { de: "2026-11-01", ate: "2026-11-30" };
    const whole = await read("agenda", period);
    assert.ok(whole.encontrados > 2 && !("proximo" in whole));
    const got = [];
    for (let from = 1; from !== undefined; ) {
      const part = await read("agenda", { ...period, limite: 2, a_partir_de: from });
      assert.deepEqual([part.encontrados, part.mostrando], [whole.encontrados, part.eventos.length]);
      got.push(...part.eventos);
      from = part.proximo;
    }
    assert.deepEqual(got, whole.eventos);
  });
  it("refused: the end before the start, more than ten years, a day that doesn't exist, a calendar that isn't there", async () => {
    const { refused } = setup();
    await refused("agenda", { de: "2026-11-10", ate: "2026-11-01" }, /vem antes/);
    await refused("agenda", { de: "2026-01-01", ate: "2046-12-31" }, /3660 dias/);
    await refused("agenda", { de: "31/02/2026" }, /de: data inválida/);
    await refused("agenda", { calendario: "Trabalho" }, /Calendário não encontrado: Trabalho\. Os calendários: Casa \(calendar\.casa\), Escondido/);
  });
});

describe("cadastros and placar", () => {
  it("cadastros: what each calendar allows and the default one, the models registered, the people, the placar", async () => {
    const { read, evs, home } = setup();
    evs["calendar.casa"].push({ uid: "unica", summary: "Consulta do Beto", start: "2026-11-20T10:00:00-03:00", end: "2026-11-20T10:15:00-03:00", description: "#remédio" });
    home.tracked.get("calendar.casa").events = evs["calendar.casa"];
    const r = await read("cadastros");
    const cal = Object.fromEntries(r.calendarios.map((c) => [c.id, c]));
    assert.deepEqual(cal["calendar.casa"], { id: "calendar.casa", nome: "Casa", pode: "criar, editar, apagar", padrao: true });
    assert.equal(cal["calendar.feriados"].pode, "só ler");
    assert.equal(cal["calendar.familia"].pode, "criar, editar, apagar");
    assert.equal(cal["calendar.escondido"].oculto, true);
    assert.equal(cal["calendar.fora"].fora_do_ar, true);
    const cad = Object.fromEntries(r.cadastrados.map((c) => [c.nome, c]));
    assert.deepEqual(cad["Trocar o filtro"], { id: "calendar.casa|filtro|2026-10-30", tipo: "Manutenção", nome: "Trocar o filtro", quando: "dia todo", repete: "a cada 6 meses", proxima: "2026-10-30", atrasada: true, quem: "Ana", pontos: 30, calendario: "Casa" });
    assert.equal(cad["Arrumar a cama"].repete, "volta 2 dias depois de feita");
    assert.equal(cad["Vitamina D"].repete, "todo dia");
    assert.equal(cad["Vitamina D"].dose, "1 gota");
    assert.equal(cad["Internet"].valor, 119.9);
    assert.equal(cad["Consulta do Beto"].repete, "uma vez");
    assert.ok(r.pessoas.includes("Ana (calendário Pessoal da Ana)"), "1.99.0: with the calendar, by the name");
    assert.deepEqual(r.placar, { participantes: ["Ana", "Beto"], demeritos: [{ nome: "Toalha molhada", pontos: 5 }] });
  });
  it("1.108.0: cadastros says the rooms and the items of a routine, and filters by room (the Ronda da casa of the CorrerIA)", async () => {
    const { read, evs, home } = setup();
    evs["calendar.casa"].push(
      { uid: "plantas", summary: "Regar as plantas", start: "2026-11-09", end: "2026-11-10", description: "#rotina\nQuem faz: Ana\nCômodo: Sala de estar; Varanda\nEquipamento: Regador" },
      { uid: "ar", summary: "Limpar o ar-condicionado", start: "2026-11-12", end: "2026-11-13", description: "#manutenção\nQuem faz: Beto\nA cada: 3 meses\nCômodo: Quarto" },
    );
    home.tracked.get("calendar.casa").events = evs["calendar.casa"];
    const everything = await read("cadastros");
    const cad = Object.fromEntries(everything.cadastrados.map((c) => [c.nome, c]));
    assert.deepEqual(cad["Regar as plantas"].comodos, ["Sala de estar", "Varanda"]);
    assert.deepEqual(cad["Regar as plantas"].equipamentos, ["Regador"]);
    assert.deepEqual(cad["Limpar o ar-condicionado"].comodos, ["Quarto"]);
    assert.equal(cad["Arrumar a cama"].comodos, undefined, "without a room, no field");
    const livingRoom = await read("cadastros", { comodo: " sala de ESTAR " });
    assert.deepEqual(livingRoom.cadastrados.map((c) => c.nome), ["Regar as plantas"], "by the name, without accents or capitals");
    assert.deepEqual((await read("cadastros", { comodo: "Cozinha" })).cadastrados, [], "a room with nothing");
    assert.ok(livingRoom.calendarios.length > 1, "the rest comes as always");
  });
  it("cadastros with the placar off; a pet is said", async () => {
    const { read } = setup({ app: { score: { enabled: false, participants: [] }, people: { Mimi: { pet: true } } } });
    const r = await read("cadastros");
    assert.equal(r.placar, "desligado");
    assert.ok(r.pessoas.includes("Mimi (pet)"));
    assert.equal(r.cadastrados.find((c) => c.nome === "Trocar o filtro").pontos, undefined);
  });
  it("placar: off says so; on: the points, the leader, the prizes, the Extrato with who and where from, the past periods", async () => {
    let s = setup({ app: { score: { enabled: false, participants: [] } } });
    assert.match((await s.call("placar")).texto, /placar está desligado/);
    s = setup();
    s.store.setPrizes("2026-11-02", "Pizza", {});
    s.store.setPrizes("2026-11-09", "", { Ana: "Cinema", Beto: "Sorvete" });
    s.store.data.score.history.push({ key: "2026-10-26", start: "2026-10-26", end: "2026-11-02", totals: { Ana: 30, Beto: 10 }, winner: "Ana", reward: "Jantar", delivered: true });
    s.store.data.score.history.push({ key: "2026-10-19", start: "2026-10-19", end: "2026-10-26", totals: { Ana: 0, Beto: 0 }, winner: null, reward: "" });
    await s.call("dar_pontos", { quem: "Beto", pontos: 15, motivo: "Lavou o carro" });
    await s.call("dar_pontos", { quem: "beto", demerito: "Toalha" });
    s.home.reassign((s.store.data.score.entries.find((e) => e.title === "Lavou o carro") || {}).key, "Ana");
    const r = JSON.parse((await s.call("placar", { limite: 2 })).texto);
    assert.deepEqual(r.periodo, { nome: "2 a 8 de nov", de: "2026-11-02", ate: "2026-11-08" });
    assert.deepEqual(r.pontos, { Ana: 15, Beto: -5 });
    assert.equal(r.lider, "Ana");
    assert.equal(r.premio, "Pizza");
    assert.equal(r.premio_do_proximo, "Ana: Cinema · Beto: Sorvete");
    assert.equal(r.extrato.length, 2);
    assert.equal(r.extrato_total, 3);
    assert.match(r.extrato[1].id, /^demerito\|/, "1.119.0: o id da linha, para cronologia_mudar_extrato");
    delete r.extrato[1].id;
    assert.deepEqual(r.extrato[1], { quando: "02/11/2026 14:00", tipo: "perdeu", pessoa: "Beto", pontos: -5, o_que: "Toalha molhada", por: "Ana", via: "Claude" });
    assert.equal(r.extrato[0].tipo, "trocou");
    assert.equal(r.extrato[0].de, "Beto");
    assert.deepEqual(r.anteriores, [
      { antes: 1, de: "2026-10-26", ate: "2026-11-01", vencedor: "Ana", pontos: { Ana: 30, Beto: 10 }, premio: "Jantar", entregue: true },
      { antes: 2, de: "2026-10-19", ate: "2026-10-25", vencedor: "empate", pontos: { Ana: 0, Beto: 0 } },
    ]);
    assert.deepEqual(r.demeritos, [{ nome: "Toalha molhada", pontos: 5 }]);
  });
  it("1.134.0: placar antes (a closed period with its Extrato) and anteriores (how many)", async () => {
    const s = setup();
    s.store.data.score.history.push({ key: "2026-10-26", start: "2026-10-26", end: "2026-11-02", totals: { Ana: 30, Beto: 10 }, winner: "Ana", reward: "Jantar", delivered: false });
    s.store.data.score.history.push({ key: "2026-10-19", start: "2026-10-19", end: "2026-10-26", totals: { Ana: 0, Beto: 0 }, winner: null, reward: "" });
    const r = JSON.parse((await s.call("placar", { antes: 1 })).texto);
    assert.deepEqual(r.periodo, { de: "2026-10-26", ate: "2026-11-01", antes: 1 });
    assert.deepEqual(r.pontos, { Ana: 30, Beto: 10 });
    assert.equal(r.vencedor, "Ana");
    assert.equal(r.premio, "Jantar");
    assert.equal(r.entregue, false);
    assert.deepEqual(r.extrato, []);
    assert.equal(r.extrato_total, 0);
    const r2 = JSON.parse((await s.call("placar", { antes: 2 })).texto);
    assert.equal(r2.vencedor, "ninguém pontuou");
    assert.equal(r2.entregue, undefined);
    const one = JSON.parse((await s.call("placar", { anteriores: 1 })).texto);
    assert.equal(one.anteriores.length, 1);
    assert.equal(one.anteriores_total, 2);
    await s.refused("placar", { antes: 3 }, /Há 2 períodos anteriores: antes vai de 1 a 2\./);
    await s.refused("placar", { antes: -1 }, /antes: um número inteiro de 0 a 104/);
    await s.refused("placar", { anteriores: 0 }, /anteriores: um número inteiro de 1 a 104/);
    s.store.data.score.history.length = 0;
    await s.refused("placar", { antes: 1 }, /Ainda não há período anterior/);
  });
  it("placar: a tie and nobody scored", async () => {
    const s = setup();
    assert.equal(JSON.parse((await s.call("placar")).texto).lider, "ninguém pontuou");
    await s.call("dar_pontos", { quem: "Ana", pontos: 5, motivo: "a" });
    await s.call("dar_pontos", { quem: "Beto", pontos: 5, motivo: "b" });
    assert.equal(JSON.parse((await s.call("placar")).texto).lider, "empate");
    assert.equal(JSON.parse((await s.call("resumo")).texto).placar.lider, "empate");
  });
});

// ------------------------------------------------------------------ creating

describe("1.235.0: o Avisar antes e o Tocar no silencioso", () => {
  it("criar e editar com avisar_antes; a leitura diz quando avisa", async () => {
    const s = setup();
    await s.call("criar_compromisso", { titulo: "Reunião", data: "amanhã", inicio: "9h", avisar_antes: "1 hora" });
    assert.equal(s.calls.at(-1)[3].avisar, 60);
    const dent = async () => (await s.read("agenda", { de: "2026-11-03", ate: "2026-11-03" })).eventos.find((e) => e.titulo === "Dentista");
    const { id } = await dent();
    await s.call("editar_compromisso", { id, avisar_antes: "10 minutos" });
    assert.equal(s.calls.at(-1)[4].avisar, 10);
    await s.call("editar_compromisso", { id, avisar_antes: "nao" });
    assert.equal(s.calls.at(-1)[4].avisar, null);
    await s.call("editar_compromisso", { id, local: "Clínica Nova" });
    assert.ok(!("avisar" in s.calls.at(-1)[4]), "sem o pedido, fica como estava");
    s.home.agenda.guarda("calendar.pessoal", "dent", 1440);
    assert.equal((await dent()).avisa, "1 dia antes");
  });
  it("o que não vale recusa, dizendo o que vale", async () => {
    const s = setup();
    const base = { titulo: "Reunião", data: "amanhã" };
    await s.refused("criar_compromisso", { ...base, inicio: "9h", avisar_antes: "logo" }, /avisar_antes inválido: logo\. Exemplos: 10 minutos/);
    await s.refused("criar_compromisso", { ...base, inicio: "9h", avisar_antes: "no dia" }, /só vale num compromisso de dia todo/);
    await s.refused("criar_compromisso", { ...base, avisar_antes: "10 minutos" }, /é em dias, ou no dia/);
    await s.refused("criar_compromisso", { ...base, tipo: "rotina", avisar_antes: "1 dia" }, /avisar_antes só vale para tipo compromisso/);
    assert.match((await s.call("mudar_calendario", { calendario: "Casa", ja_avisa_no_celular: true })).texto, /já avisa no celular por outro aplicativo/);
    assert.equal(JSON.parse((await s.call("calendarios")).texto).calendarios.find((c) => c.id === "calendar.casa").ja_avisa_no_celular, true);
    await s.refused("criar_compromisso", { ...base, inicio: "9h", calendario: "Casa", avisar_antes: "1 hora" }, /já avisa no celular por outro aplicativo/);
    await s.call("mudar_calendario", { calendario: "Casa", ja_avisa_no_celular: false });
    await s.call("criar_compromisso", { ...base, inicio: "9h", calendario: "Casa", avisar_antes: "1 hora" });
    assert.equal(s.calls.at(-1)[3].avisar, 60);
  });
  it("tocar_no_silencioso no remédio, na criação e na edição; e só nele", async () => {
    const s = setup();
    await s.call("criar_compromisso", { titulo: "Cálcio", tipo: "remedio", quem: "Ana", dose: "1 cápsula", inicio: "08:00", repete: "diario", calendario: "Casa", tocar_no_silencioso: true });
    assert.equal(parseKind(s.calls.at(-1)[2].description).alto, true);
    await s.refused("criar_compromisso", { titulo: "Reunião", inicio: "9h", tocar_no_silencioso: true }, /tocar_no_silencioso só vale para tipo remedio/);
  });
  it("avisos: a agenda, sozinha ou junto", async () => {
    const s = setup();
    assert.match((await s.call("avisos", { agenda: true })).texto, /cada pessoa sabe quando outra muda a agenda dela/);
    assert.equal(s.store.data.app.agenda_mudou, true);
    assert.equal((await s.read("opcoes")).avisos.agenda, true);
    await s.call("avisos", { agenda: false, atraso_minutos: 15 });
    assert.deepEqual([s.store.data.app.agenda_mudou, s.store.data.app.alerts.late], [undefined, 15]);
    await s.refused("avisos", { agenda: "sim" }, /agenda: true ou false/);
    await s.refused("avisos", {}, /mande remedios, atraso_minutos, adiar_minutos, quem_cuida, agenda, chuva, tempestade ou defesa_civil/);
  });
  it("1.238.0 (CR-N02): chegar, a hora de sair do compromisso com local", async () => {
    const s = setup();
    const base = { titulo: "Consulta", data: "amanhã", inicio: "15h", local: "Clínica Boa Vista" };
    await s.refused("criar_compromisso", { ...base, chegar: "na hora" }, /O EconomIA não está compartilhando o trânsito/);
    s.home.sair.tem = () => true;
    await s.refused("criar_compromisso", { ...base, chegar: "na hora" }, /A Hora de sair está desligada/);
    assert.equal((await s.call("mudar_opcoes", { hora_de_sair: true })).texto, "Opções mudadas: a hora de sair ligada.");
    assert.equal((await s.read("opcoes")).integracoes.hora_de_sair, true);
    await s.refused("criar_compromisso", { ...base, chegar: "logo" }, /chegar inválido: logo\. Exemplos: na hora/);
    await s.refused("criar_compromisso", { ...base, local: "", chegar: "na hora" }, /só vale num compromisso com horário e com o local/);
    await s.refused("criar_compromisso", { ...base, tipo: "rotina", chegar: "na hora" }, /chegar só vale para tipo compromisso/);
    await s.call("criar_compromisso", { ...base, chegar: "10 minutos antes" });
    const dent = async () => (await s.read("agenda", { de: "2026-11-03", ate: "2026-11-03" })).eventos.find((e) => e.titulo === "Dentista");
    const { id } = await dent();
    await s.call("editar_compromisso", { id, local: "Clínica Nova", chegar: "2 horas antes" });
    assert.equal(s.calls.at(-1)[4].sair, 120);
    await s.call("editar_compromisso", { id, chegar: "nao" });
    assert.equal(s.calls.at(-1)[4].sair, null);
    s.home.sair.guarda("calendar.pessoal", "dent", 0);
    assert.equal((await dent()).avisa_hora_de_sair, "para chegar na hora");
  });
  it("1.237.0 (CR-N04): a chuva na véspera, a região do INMET e o tempo no compromisso", async () => {
    const s = setup();
    const before = await s.read("opcoes");
    assert.deepEqual([before.integracoes.tempo, before.avisos.chuva, before.avisos.tempestade], [false, false, "nao"]);
    assert.match((await s.call("avisos", { chuva: true, tempestade: "norte goiano" })).texto, /avisa na véspera.*Norte Goiano/);
    assert.deepEqual([s.store.data.app.chuva_vespera, s.store.data.app.inmet], [true, "Norte Goiano"]);
    assert.equal((await s.read("opcoes")).avisos.tempestade, "Norte Goiano");
    assert.match((await s.call("avisos", { chuva: false, tempestade: "não" })).texto, /não avisa na véspera.*INMET não chegam/);
    assert.ok(!s.store.data.app.chuva_vespera && !s.store.data.app.inmet);
    await s.refused("avisos", { chuva: "sim" }, /chuva: true ou false/);
    // a Defesa Civil: a cidade é da região, e sai junto quando a região muda
    s.home.tempo.cities = async (region) => (region === "Norte Goiano" ? [{ ibge: "5221601", nome: "Uruaçu" }] : []);
    await s.refused("avisos", { defesa_civil: "Uruaçu" }, /mande junto a região, em tempestade/);
    assert.match((await s.call("avisos", { tempestade: "Norte Goiano", defesa_civil: "uruacu" })).texto, /Defesa Civil são os de Uruaçu/);
    assert.deepEqual(s.store.data.app.defesa, { ibge: "5221601", nome: "Uruaçu" });
    assert.equal((await s.read("opcoes")).avisos.defesa_civil, "Uruaçu");
    await s.refused("avisos", { defesa_civil: "Atlântida" }, /não achei essa cidade na região Norte Goiano/);
    await s.call("avisos", { tempestade: "Sul Goiano", remedios: false });
    assert.deepEqual([s.store.data.app.defesa, s.store.data.app.alerts.meds], [undefined, false]);
    assert.match((await s.call("avisos", { defesa_civil: "não", tempestade: "não" })).texto, /Defesa Civil não chegam/);
    await s.refused("avisos", { tempestade: "Atlântida" }, /a região do INMET com o nome inteiro/);
    assert.equal((await s.call("mudar_opcoes", { tempo: true })).texto, "Opções mudadas: o tempo aparece nos compromissos.");
    assert.equal(s.store.data.app.tempo_on, true);
    s.home.tempo.ofEvent = () => ({ hora: new Date(2026, 0, 1, 16).getTime(), chove: true, graus: 24 });
    assert.match((await s.call("agenda")).texto, /"tempo": ?"Chuva às 16h · 24°"/);
    // com Avisar na véspera ligado, a previsão continua lida; a agenda não diz o tempo, como a tela
    await s.call("mudar_opcoes", { tempo: false });
    await s.call("avisos", { chuva: true });
    assert.doesNotMatch((await s.call("agenda")).texto, /"tempo":/);
  });
});

describe("criar_compromisso", () => {
  it("a plain event: one hour by default, in the default calendar, with its id read back", async () => {
    const { call, calls, read } = setup();
    const r = await call("criar_compromisso", { titulo: "  Reunião   da escola ", data: "amanhã", inicio: "9h", local: "Escola", notas: "Levar o boletim" });
    assert.equal(r.grava, true);
    assert.deepEqual(calls[0], ["create", "calendar.casa", { summary: "Reunião da escola", description: "Levar o boletim", location: "Escola", start: "2026-11-03T09:00:00-03:00", end: "2026-11-03T10:00:00-03:00" }]);
    assert.equal(r.texto, "Criado: Reunião da escola · 03/11/2026 (terça) 09:00–10:00 · Casa. id: calendar.casa|novo-1|2026-11-03T09:00:00-03:00");
    assert.ok((await read("agenda", { busca: "escola" })).eventos.length === 1);
  });
  it("1.99.0: an appointment of a person (quem) goes to the calendar of the person: chosen, or the one with the name", async () => {
    let s = setup();
    let r = await s.call("criar_compromisso", { titulo: "Jantar", data: "2026-11-02", inicio: "21:10", quem: "ana" });
    assert.equal(s.calls[0][1], "calendar.pessoal", "Pessoal da Ana, by the name");
    assert.match(r.texto, /Pessoal da Ana/);
    await assert.rejects(s.call("criar_compromisso", { titulo: "Jantar", inicio: "21:10", quem: "Beto" }), /Beto não tem calendário \(escolha em Mais › Família › Pessoas e pets\) ou mande calendario\. Os que aceitam compromissos novos: .*Casa \(calendar\.casa\)/);
    // chosen in Mais › Avisos (it wins over the name); calendario wins over quem; none: not by the name
    s = setup({ app: { people: { Beto: { cal: "calendar.familia" }, Ana: { cal: false } } } });
    await s.call("criar_compromisso", { titulo: "Futebol", data: "2026-11-02", inicio: "19:00", quem: "beto" });
    assert.equal(s.calls[0][1], "calendar.familia");
    await s.call("criar_compromisso", { titulo: "Futebol", data: "2026-11-02", inicio: "19:00", quem: "Beto", calendario: "Casa" });
    assert.equal(s.calls[1][1], "calendar.casa");
    await assert.rejects(s.call("criar_compromisso", { titulo: "Jantar", inicio: "21:10", quem: "Ana" }), /Ana não tem calendário/);
    await assert.rejects(s.call("criar_compromisso", { titulo: "Conta", tipo: "conta", valor: 10, quem: "Ana" }), /quem só vale para tipo compromisso ou remedio ou rotina ou manutencao/);
  });
  it("in a calendar by name; an end after midnight goes to the next day; several days of all day", async () => {
    const { call, calls } = setup();
    await call("criar_compromisso", { titulo: "Show", data: "2026-11-07", inicio: "22:00", fim: "01:30", calendario: "pessoal" });
    assert.deepEqual(calls[0].slice(1), ["calendar.pessoal", { summary: "Show", start: "2026-11-07T22:00:00-03:00", end: "2026-11-08T01:30:00-03:00" }]);
    const r = await call("criar_compromisso", { titulo: "Praia", data: "2026-12-26", data_fim: "2026-12-30" });
    assert.deepEqual(calls[1][2], { summary: "Praia", start: "2026-12-26", end: "2026-12-31" });
    assert.match(r.texto, /26\/12\/2026 \(sábado\) a 30\/12\/2026, dia todo · Casa/);
  });
  it("DD/MM without the year crosses the turn of the year (1.232.3)", async () => {
    const { call, calls } = setup();
    await call("criar_compromisso", { titulo: "Praia", data: "28/12", data_fim: "05/01" });
    assert.deepEqual(calls[0][2], { summary: "Praia", start: "2026-12-28", end: "2027-01-06" });
    const r = await call("criar_compromisso", { titulo: "Dentista", data: "15/01", inicio: "10:00", repete: "mensal", repete_ate: "15/06" });
    assert.equal(calls[1][2].rrule, "FREQ=MONTHLY;UNTIL=20270616T025959Z");
    assert.match(r.texto, /15\/01\/2027/);
    await call("criar_compromisso", { titulo: "Filtro", tipo: "manutencao", a_cada: "1 ano", ultima_vez: "20/12" });
    assert.equal(calls[2][2].start, "2026-12-20", "the last time is never ahead of today: December of the year before");
    assert.match((await call("ferias", { de: "20/12", ate: "05/01" })).texto, /20\/12\/2026.*05\/01\/2027/);
  });
  it("repeating: every week until a day (the until of a timed event at 23:59 here, in UTC), every year", async () => {
    const { call, calls } = setup();
    let r = await call("criar_compromisso", { titulo: "Inglês", data: "2026-11-03", inicio: "19:00", fim: "20:30", repete: "semanal", repete_ate: "2026-12-15" });
    assert.equal(calls[0][2].rrule, "FREQ=WEEKLY;UNTIL=20261216T025959Z");
    assert.match(r.texto, /toda semana até 15\/12\/2026/);
    await call("criar_compromisso", { titulo: "Aniversário do Beto", data: "2027-03-10", repete: "anual", repete_ate: "2030-03-10" });
    assert.equal(calls[1][2].rrule, "FREQ=YEARLY;UNTIL=20300310");
  });
  it("a medicine: needs the time; daily by default; a time already gone today starts tomorrow (no late dose); the calendar named like it", async () => {
    const s = setup();
    s.store.setCalendar("calendar.pessoal", { name: "Remédios" });
    await s.refused("criar_compromisso", { titulo: "Lecitina", tipo: "remedio" }, /precisa do horário/);
    const r = await s.call("criar_compromisso", { titulo: "Lecitina", tipo: "remedio", inicio: "08:00", dose: "50 mg", quem: "Beto", notas: "Em jejum" });
    const ev = s.calls[0][2];
    assert.equal(s.calls[0][1], "calendar.pessoal");
    assert.deepEqual([ev.start, ev.end, ev.rrule], ["2026-11-03T08:00:00-03:00", "2026-11-03T08:15:00-03:00", "FREQ=DAILY"]);
    assert.deepEqual(parseKind(ev.description), { kind: "remedio", notes: "Em jejum", dose: "50 mg", who: "Beto", alert: true });
    assert.match(r.texto, /remédio \(50 mg, Beto\) · todo dia/);
    // later today stays today; once only, today even if gone
    await s.call("criar_compromisso", { titulo: "Dipirona", tipo: "remedio", inicio: "20:00", repete: "nao" });
    assert.equal(s.calls[1][2].start, "2026-11-02T20:00:00-03:00");
    assert.equal(s.calls[1][2].rrule, undefined);
    await s.call("criar_compromisso", { titulo: "Vacina", tipo: "remedio", inicio: "10:00", repete: "nao" });
    assert.equal(s.calls[2][2].start, "2026-11-02T10:00:00-03:00");
    // weekly, monthly, yearly: the next one of the rule
    for (const [repeats, start] of [["semanal", "2026-11-09"], ["mensal", "2026-12-02"], ["anual", "2027-11-02"]]) {
      await s.call("criar_compromisso", { titulo: `R ${repeats}`, tipo: "rotina", inicio: "07:00", repete: repeats });
      assert.equal(s.calls.at(-1)[2].start.slice(0, 10), start, repeats);
    }
  });
  it("1.219.0 (o Outro das frequências): a_cada, no lugar do repete, em qualquer modelo que se repete na agenda", async () => {
    const { call, calls, refused } = setup();
    let r = await call("criar_compromisso", { titulo: "Inglês", data: "2026-11-03", inicio: "19:00", a_cada: "2 semanas" });
    assert.equal(calls[0][2].rrule, "FREQ=WEEKLY;INTERVAL=2");
    assert.match(r.texto, /a cada 2 semanas/);
    r = await call("criar_compromisso", { titulo: "Feira", data: "2026-11-03", a_cada: "10 dias", repete_ate: "2026-12-31" });
    assert.equal(calls[1][2].rrule, "FREQ=DAILY;INTERVAL=10;UNTIL=20261231");
    assert.match(r.texto, /a cada 10 dias até 31\/12\/2026/);
    // a dose de hoje já passou: a primeira é a seguinte da regra
    await call("criar_compromisso", { titulo: "Vitamina", tipo: "remedio", inicio: "08:00", a_cada: "8 dias" });
    assert.deepEqual([calls[2][2].start, calls[2][2].rrule], ["2026-11-10T08:00:00-03:00", "FREQ=DAILY;INTERVAL=8"]);
    await call("criar_compromisso", { titulo: "Lavar a calçada", tipo: "rotina", inicio: "07:00", a_cada: "3 semanas" });
    assert.deepEqual([calls[3][2].start, calls[3][2].rrule], ["2026-11-23T07:00:00-03:00", "FREQ=WEEKLY;INTERVAL=3"]);
    await call("criar_compromisso", { titulo: "Seguro", tipo: "conta", valor: 300, data: "2026-11-10", a_cada: "3 meses" });
    assert.equal(calls[4][2].rrule, "FREQ=MONTHLY;INTERVAL=3");
    await call("criar_compromisso", { titulo: "Revisão", data: "2026-11-10", a_cada: "2 anos" });
    assert.equal(calls[5][2].rrule, "FREQ=YEARLY;INTERVAL=2");
    // com o repete da mesma unidade, os dois dizem o mesmo; de outra, não
    await call("criar_compromisso", { titulo: "Inglês", data: "2026-11-03", inicio: "19:00", repete: "semanal", a_cada: "2 semanas" });
    assert.equal(calls[6][2].rrule, "FREQ=WEEKLY;INTERVAL=2");
    await refused("criar_compromisso", { titulo: "x", repete: "mensal", a_cada: "2 semanas" }, /Mande a_cada ou repete, não os dois\./);
    await refused("criar_compromisso", { titulo: "x", repete: "nao", a_cada: "2 semanas" }, /Mande a_cada ou repete/);
    for (const every of ["400 dias", "60 semanas", "sempre", "0 dias", "1,5 dias", "-3 dias"]) await refused("criar_compromisso", { titulo: "x", a_cada: every }, /a_cada inválido: .*\. Exemplos: 10 dias, 2 semanas, 3 meses, 1 ano/);
    await refused("criar_compromisso", { titulo: "x", tipo: "rotina", volta_dias: 3, a_cada: "2 dias" }, /Rotina com volta_dias não usa a_cada\./);
    await refused("criar_compromisso", { titulo: "Luz", tipo: "conta", valor: 10, repete: "semanal" }, /nao, mensal ou anual \(ou a_cada\)/);
  });
  it("1.221.0: on the 31st (and on 29/02) the next one of the rule, the last day of a shorter month, and the rule of that day", async () => {
    mock.timers.setTime(at(2027, 1, 31, 14, 0).getTime());
    const s = setup();
    await s.call("criar_compromisso", { titulo: "Conta mensal", tipo: "rotina", inicio: "07:00", repete: "mensal" });
    assert.deepEqual([s.calls.at(-1)[2].start.slice(0, 10), s.calls.at(-1)[2].rrule], ["2027-02-28", "FREQ=MONTHLY;BYMONTHDAY=28,29,30,31;BYSETPOS=-1"], "a de 28/02 é a do dia 31");
    mock.timers.setTime(at(2028, 2, 29, 14, 0).getTime());
    await s.call("criar_compromisso", { titulo: "Bissexto", tipo: "rotina", inicio: "07:00", repete: "anual" });
    assert.deepEqual([s.calls.at(-1)[2].start.slice(0, 10), s.calls.at(-1)[2].rrule], ["2029-02-28", "FREQ=YEARLY;BYMONTH=2;BYMONTHDAY=28,29;BYSETPOS=-1"]);
  });
  it("1.221.0: a conta do dia 30 ou 31 vale o último dia nos meses curtos; mudar a de 28/02 não muda o dia dela, e em outra data ela é do dia novo", async () => {
    const { call, calls, evs } = setup();
    let r = await call("criar_compromisso", { titulo: "Aluguel", tipo: "conta", valor: 900, data: "2026-12-30" });
    assert.equal(calls[0][2].rrule, "FREQ=MONTHLY;BYMONTHDAY=28,29,30;BYSETPOS=-1");
    assert.match(r.texto, /todo mês \(dia 30; nos meses curtos, o último\)/);
    r = await call("criar_compromisso", { titulo: "Revisão", data: "2027-01-31", a_cada: "3 meses", repete_ate: "2028-01-31" });
    assert.equal(calls[1][2].rrule, "FREQ=MONTHLY;INTERVAL=3;UNTIL=20280131;BYMONTHDAY=28,29,30,31;BYSETPOS=-1");
    assert.match(r.texto, /a cada 3 meses \(dia 31; nos meses curtos, o último\) até 31\/01\/2028/);
    const DAY31 = "FREQ=MONTHLY;BYMONTHDAY=28,29,30,31;BYSETPOS=-1";
    // a regra gravada ao mudar, com este e os próximos, a vez de um dia
    const change = async (day, rrule, args) => {
      const rid = day.replaceAll("-", "");
      evs["calendar.pessoal"] = [{ uid: "luz", summary: "Luz", start: day, end: addDaysYmd(day, 1), description: "#conta\nValor: R$ 100,00", rrule, recurrence_id: rid }];
      await call("editar_compromisso", { id: `calendar.pessoal|luz|${rid}`, escopo: "este_e_proximos", ...args });
      return calls.at(-1)[3].rrule;
    };
    assert.equal(await change("2026-11-30", DAY31, { valor: 120 }), DAY31, "aberta na vez de 30/11, continua do dia 31");
    assert.equal(await change("2026-11-30", DAY31, { a_cada: "2 meses" }), "FREQ=MONTHLY;INTERVAL=2;BYMONTHDAY=28,29,30,31;BYSETPOS=-1");
    assert.equal(await change("2026-11-30", DAY31, { data: "2026-12-10" }), "FREQ=MONTHLY");
    assert.equal(await change("2026-11-30", DAY31, { data: "2026-12-29" }), "FREQ=MONTHLY;BYMONTHDAY=28,29;BYSETPOS=-1");
    assert.equal(await change("2026-10-31", "FREQ=MONTHLY", { valor: 120 }), DAY31, "a de antes da 1.221.0, que pulava os meses curtos");
    assert.equal(await change("2026-11-10", "FREQ=MONTHLY", { valor: 120 }), "FREQ=MONTHLY");
    // uma série que o calendário dá sem as vezes: no mesmo dia, a regra dela; no Google (sem mudar compromisso), ela recomeça
    evs["calendar.pessoal"] = [{ uid: "luz", summary: "Luz", start: "2026-10-31", end: "2026-11-01", description: "#conta\nValor: R$ 100,00", rrule: "FREQ=MONTHLY" }];
    await call("editar_compromisso", { id: "calendar.pessoal|luz|2026-10-31", valor: 120 });
    assert.equal(calls.at(-1)[3].rrule, "FREQ=MONTHLY", "as vezes que já foram não mudam");
    await call("editar_compromisso", { id: "calendar.pessoal|luz|2026-10-31", data: "2026-12-31" });
    assert.equal(calls.at(-1)[3].rrule, DAY31);
  });
  it("1.231.0: no último dia do mês e no último dia útil (no_mes): a data vai para o dia certo, e a repetição é a de todo mês", async () => {
    const { call, calls, refused } = setup();
    let r = await call("criar_compromisso", { titulo: "Aluguel", tipo: "conta", valor: 900, data: "2027-01-10", no_mes: "ultimo_dia_util" });
    assert.deepEqual([calls[0][2].start, calls[0][2].end, calls[0][2].rrule], ["2027-01-29", "2027-01-30", "FREQ=MONTHLY;BYDAY=MO,TU,WE,TH,FR;BYSETPOS=-1"]);
    assert.match(r.texto, /29\/01\/2027.* · todo mês \(no último dia útil\)/);
    r = await call("criar_compromisso", { titulo: "Fechar o caixa", tipo: "rotina", no_mes: "ultimo_dia", a_cada: "2 meses", repete_ate: "2027-12-31" });
    assert.deepEqual([calls[1][2].start, calls[1][2].rrule], ["2026-11-30", "FREQ=MONTHLY;INTERVAL=2;BYMONTHDAY=-1;UNTIL=20271231"]);
    assert.match(r.texto, /a cada 2 meses \(no último dia\) até 31\/12\/2027/);
    // sem o repete, a rotina é a de todo mês (e não a de todo dia); com «dia», é a de sempre
    await call("criar_compromisso", { titulo: "Fechar o caixa", tipo: "rotina", no_mes: "dia", data: "2026-12-10" });
    assert.deepEqual([calls[2][2].start, calls[2][2].rrule], ["2026-12-10", "FREQ=MONTHLY"]);
    // no último dia do mês, com a hora já passada: a primeira é a do mês que vem, no dia certo dele
    mock.timers.setTime(at(2026, 12, 31, 14, 0).getTime());
    await call("criar_compromisso", { titulo: "Fechar o caixa", tipo: "rotina", inicio: "09:00", no_mes: "ultimo_dia_util" });
    assert.equal(calls[3][2].start, "2027-01-29T09:00:00-03:00");
    await refused("criar_compromisso", { titulo: "x", no_mes: "primeiro" }, /no_mes: dia, ultimo_dia, ultimo_dia_util\./);
    await refused("criar_compromisso", { titulo: "x", repete: "semanal", no_mes: "ultimo_dia" }, /no_mes vale só na repetição de todo mês/);
    await refused("criar_compromisso", { titulo: "x", tipo: "conta", valor: 10, repete: "nao", no_mes: "ultimo_dia" }, /no_mes vale só na repetição de todo mês/);
    await refused("criar_compromisso", { titulo: "x", tipo: "manutencao", no_mes: "ultimo_dia" }, /Manutenção se repete pelo a_cada/);
  });
  it("1.231.0: mudar uma série para o fim do mês, dentro dele e de volta; num dia só, a data fica livre", async () => {
    const { call, calls, evs, refused } = setup();
    const FINAL_ONE = "FREQ=MONTHLY;BYMONTHDAY=-1";
    const UTIL = "FREQ=MONTHLY;BYDAY=MO,TU,WE,TH,FR;BYSETPOS=-1";
    const change = async (day, rrule, args, scope = "este_e_proximos") => {
      const rid = day.replaceAll("-", "");
      evs["calendar.pessoal"] = [{ uid: "luz", summary: "Luz", start: day, end: addDaysYmd(day, 1), description: "#conta\nValor: R$ 100,00", ...(rrule ? { rrule, recurrence_id: rid } : {}) }];
      const r = await call("editar_compromisso", { id: `calendar.pessoal|luz|${rrule ? rid : day}`, escopo: scope, ...args });
      const ev = calls.at(-1)[3];
      return [ev.start, ev.rrule, r.texto];
    };
    let [start, rrule, text] = await change("2026-12-10", "FREQ=MONTHLY", { no_mes: "ultimo_dia_util" }, "este");
    assert.deepEqual([start, rrule], ["2026-12-31", UTIL]);
    assert.match(text, /Alterado \(este e os próximos\): .*no último dia útil.* Antes: .*todo mês/);
    assert.deepEqual((await change("2027-01-29", UTIL, { no_mes: "ultimo_dia" })).slice(0, 2), ["2027-01-31", FINAL_ONE]);
    assert.deepEqual((await change("2027-01-31", FINAL_ONE, { no_mes: "dia", data: "2027-02-05" })).slice(0, 2), ["2027-02-05", "FREQ=MONTHLY"], "de volta para o dia da data");
    assert.deepEqual((await change("2027-01-31", `${FINAL_ONE};INTERVAL=2`, { no_mes: "ultimo_dia_util" })).slice(0, 2), ["2027-01-29", "FREQ=MONTHLY;INTERVAL=2;BYDAY=MO,TU,WE,TH,FR;BYSETPOS=-1"], "o «a cada 2» fica");
    // a data nova da série vai para o dia certo do mês dela; a de um dia só, não
    assert.deepEqual((await change("2026-12-31", FINAL_ONE, { data: "2027-02-10" })).slice(0, 2), ["2027-02-28", FINAL_ONE]);
    assert.deepEqual((await change("2026-12-31", FINAL_ONE, { data: "2026-12-28" }, "este")).slice(0, 2), ["2026-12-28", undefined]);
    assert.deepEqual((await change("2026-12-31", FINAL_ONE, { repete_ate: "2027-06-30" })).slice(0, 2), ["2026-12-31", `${FINAL_ONE};UNTIL=20270630`]);
    // o repete novo, sem o no_mes, é o do dia da data; e a que não se repetia passa a se repetir
    assert.deepEqual((await change("2026-11-30", FINAL_ONE, { repete: "mensal" })).slice(0, 2), ["2026-11-30", "FREQ=MONTHLY;BYMONTHDAY=28,29,30;BYSETPOS=-1"]);
    assert.deepEqual((await change("2026-12-10", "FREQ=WEEKLY", { no_mes: "ultimo_dia" })).slice(0, 2), ["2026-12-31", FINAL_ONE]);
    assert.deepEqual((await change("2026-12-10", "", { no_mes: "ultimo_dia" })).slice(0, 2), ["2026-12-31", FINAL_ONE]);
    evs["calendar.pessoal"] = [{ uid: "luz", summary: "Luz", start: "2026-12-10", end: "2026-12-11", rrule: "FREQ=WEEKLY", recurrence_id: "20261210" }];
    const id = "calendar.pessoal|luz|20261210";
    await refused("editar_compromisso", { id, no_mes: "dia" }, /no_mes vale só na repetição de todo mês/);
    await refused("editar_compromisso", { id, no_mes: "ultimo_dia", repete: "nao" }, /no_mes vale só na repetição de todo mês/);
    await refused("editar_compromisso", { id, no_mes: "ultimo_dia", a_cada: "3 semanas" }, /no_mes vale só na repetição de todo mês/);
    await refused("editar_compromisso", { id: "calendar.casa|filtro|2026-10-30", no_mes: "ultimo_dia" }, /Manutenção se repete pelo a_cada/);
    await refused("editar_compromisso", { id: "calendar.casa|cama|2026-11-02", no_mes: "ultimo_dia" }, /Rotina com volta_dias não usa no_mes\./);
  });
  it("a chore: all day with a part of the day, points; or one that comes back N days after done (no repetition rule)", async () => {
    const { call, calls, refused } = setup();
    await call("criar_compromisso", { titulo: "Regar as plantas", tipo: "rotina", periodo: "manha", pontos: 5, quem: "Ana" });
    let ev = calls[0][2];
    assert.equal(calls[0][1], "calendar.casa");
    assert.deepEqual([ev.start, ev.end, ev.rrule], ["2026-11-02", "2026-11-03", "FREQ=DAILY"]);
    assert.equal(ev.description, "#rotina\nQuem faz: Ana\nPontos: 5\nPeríodo: Manhã");
    await call("criar_compromisso", { titulo: "Trocar a roupa de cama", tipo: "rotina", volta_dias: 7 });
    ev = calls[1][2];
    assert.equal(ev.rrule, undefined);
    assert.equal(parseKind(ev.description).after.n, 7);
    await call("criar_compromisso", { titulo: "Tirar o lixo", tipo: "rotina", inicio: "19:00" });
    assert.deepEqual([calls[2][2].start, calls[2][2].end], ["2026-11-02T19:00:00-03:00", "2026-11-02T19:30:00-03:00"]);
    await refused("criar_compromisso", { titulo: "x", tipo: "rotina", periodo: "noite", inicio: "19:00" }, /sem horário/);
    await refused("criar_compromisso", { titulo: "x", tipo: "rotina", periodo: "madrugada" }, /periodo inválido: madrugada\. Use: manha, tarde, noite/);
    await refused("criar_compromisso", { titulo: "x", tipo: "rotina", volta_dias: 0 }, /volta_dias: de 1 a 365/);
    await refused("criar_compromisso", { titulo: "x", tipo: "rotina", volta_dias: 3, repete: "diario" }, /volta_dias não usa repete/);
  });
  it("a bill: all day, with the value, monthly by default; once or every year", async () => {
    const { call, calls, refused } = setup();
    const r = await call("criar_compromisso", { titulo: "Aluguel", tipo: "conta", valor: 1500, data: "2026-11-10" });
    assert.deepEqual([calls[0][2].start, calls[0][2].rrule, calls[0][2].description], ["2026-11-10", "FREQ=MONTHLY", parseKind(calls[0][2].description) && calls[0][2].description]);
    assert.equal(parseKind(calls[0][2].description).value, 1500);
    assert.match(r.texto, /conta a pagar \(R\$ 1\.500,00\) · todo mês/);
    await call("criar_compromisso", { titulo: "IPTU", tipo: "conta", valor: "R$ 1.234,56", repete: "anual" });
    assert.equal(parseKind(calls[1][2].description).value, 1234.56);
    await refused("criar_compromisso", { titulo: "Luz", tipo: "conta" }, /precisa do valor/);
    await refused("criar_compromisso", { titulo: "Luz", tipo: "conta", valor: 10, inicio: "10:00" }, /dia todo/);
    await refused("criar_compromisso", { titulo: "Luz", tipo: "conta", valor: 10, repete: "semanal" }, /nao, mensal ou anual/);
  });
  it("a maintenance: the next one is the last time plus the interval (6 months by default)", async () => {
    const { call, calls, refused } = setup();
    let r = await call("criar_compromisso", { titulo: "Limpar o ar", tipo: "manutencao", a_cada: "3 meses", ultima_vez: "2026-10-01", pontos: 20, quem: "Beto" });
    assert.deepEqual([calls[0][2].start, calls[0][2].end], ["2027-01-01", "2027-01-02"]);
    const k = parseKind(calls[0][2].description);
    assert.deepEqual([k.every, k.history, k.points, k.who, k.warn], [{ n: 3, unit: "meses" }, ["2026-10-01"], 20, "Beto", 7]);
    assert.match(r.texto, /manutenção \(Beto, a cada 3 meses, 20 pontos\)/);
    await call("criar_compromisso", { titulo: "Dedetizar", tipo: "manutencao" });
    assert.equal(calls[1][2].start, "2027-05-02");
    // Com data, a próxima vez é nela
    await call("criar_compromisso", { titulo: "Revisar o gás", tipo: "manutencao", data: "2026-12-20", a_cada: "1 ano" });
    assert.deepEqual([calls[2][2].start, parseKind(calls[2][2].description).history], ["2026-12-20", []]);
    await call("criar_compromisso", { titulo: "Revisar a porta", tipo: "manutencao", data: "2026-12-20", ultima_vez: "2026-10-01" });
    assert.deepEqual([calls[3][2].start, parseKind(calls[3][2].description).history], ["2026-12-20", ["2026-10-01"]]);
    await refused("criar_compromisso", { titulo: "x", tipo: "manutencao", data: "2026-12-20", inicio: "10:00" }, /dia todo \(sem inicio nem data_fim\)/);
    await refused("criar_compromisso", { titulo: "x", tipo: "manutencao", data: "2026-12-20", data_fim: "2026-12-22" }, /dia todo/);
    await refused("criar_compromisso", { titulo: "x", tipo: "manutencao", a_cada: "sempre" }, /a_cada inválido: sempre\. Exemplos/);
    await refused("criar_compromisso", { titulo: "x", tipo: "manutencao", ultima_vez: "2026-12-01" }, /depois de hoje/);
    await refused("criar_compromisso", { titulo: "x", tipo: "manutencao", repete: "mensal" }, /pelo a_cada/);
  });
  it("refused: no title, a wrong type, fields of another model, end without start, data_fim with a time, wrong repetition, calendars", async () => {
    const { refused, home, f } = setup();
    await refused("criar_compromisso", { titulo: "  " }, /Falta o titulo/);
    await refused("criar_compromisso", { titulo: "x", tipo: "festa" }, /tipo inválido: festa\. Use: compromisso, remedio, rotina, conta, manutencao/);
    await refused("criar_compromisso", { titulo: "x", valor: 10 }, /valor só vale para tipo conta/);
    await refused("criar_compromisso", { titulo: "x", tipo: "remedio", inicio: "08:00", pontos: 3 }, /pontos só vale para tipo rotina ou manutencao/);
    await refused("criar_compromisso", { titulo: "x", fim: "10:00" }, /fim sem inicio/);
    await refused("criar_compromisso", { titulo: "x", inicio: "10:00", data_fim: "2026-11-05" }, /data_fim é só para o dia todo/);
    await refused("criar_compromisso", { titulo: "x", data: "2026-11-05", data_fim: "2026-11-04" }, /data_fim vem antes/);
    await refused("criar_compromisso", { titulo: "x", repete: "sempre" }, /repete inválido: sempre/);
    await refused("criar_compromisso", { titulo: "x", repete_ate: "2026-12-01" }, /repete_ate sem repete/);
    await refused("criar_compromisso", { titulo: "x", repete: "diario", repete_ate: "2026-10-01" }, /repete_ate vem antes/);
    await refused("criar_compromisso", { titulo: "x", calendario: "Feriados" }, /O calendário Feriados não aceita compromissos novos\. Os que aceitam: Casa \(calendar\.casa\), Escondido/);
    await refused("criar_compromisso", { titulo: "x", calendario: "Trabalho" }, /Calendário não encontrado: Trabalho\. Os que aceitam compromissos novos: Casa/);
    // no calendar takes new events
    f.calStates = () => new Map([["calendar.feriados", { state: "off", attributes: { supported_features: 0 } }]]);
    await refused("criar_compromisso", { titulo: "x" }, /Nenhum calendário/);
    assert.ok(home);
  });
  it("the id stays out when the event can't be read back (it shows in the agenda)", async () => {
    const s = setup();
    s.f.fetchEvents = async () => {
      throw new Error("offline");
    };
    const r = await s.call("criar_compromisso", { titulo: "Feira", data: "2026-11-05" });
    assert.match(r.texto, /O id aparece em cronologia_agenda\.$/);
    assert.match(s.log.lines.at(-1)[1], /CorrerIA: Claude \(Ana\) criou Feira em calendar\.casa/);
  });
});

// Desligado, como no começo de toda casa: num compromisso, o Local e as Observações somem da tela, e daqui
describe("o Local e observações desligado", () => {
  const OFF = { event_details: null };
  const fieldsOf = (s, name) => s.f.listItems().find((t) => t.nome === name).entrada.properties;
  const dentist = (s) => s.evs["calendar.pessoal"].find((e) => e.uid === "dent");
  const DENT = "calendar.pessoal|dent|2026-11-03T15:00:00-03:00";

  it("as ferramentas não oferecem o local, e as notas só para os modelos; ligado, os dois voltam", () => {
    const s = setup({ app: OFF });
    for (const name of ["criar_compromisso", "editar_compromisso"]) {
      assert.equal("local" in fieldsOf(s, name), false, name);
      assert.match(fieldsOf(s, name).notas.description, /^Só de um remedio, rotina, conta ou manutencao/);
    }
    s.store.setApp({ sair_on: true });
    assert.ok("local" in fieldsOf(s, "criar_compromisso"), "a Hora de sair precisa do local, como na tela");
    assert.ok("chegar" in fieldsOf(s, "criar_compromisso"));
    s.store.setApp({ sair_on: null, event_details: true });
    assert.ok("local" in fieldsOf(s, "criar_compromisso"));
    assert.equal(fieldsOf(s, "criar_compromisso").notas.description, undefined);
  });
  it("criar e editar recusam, dizem qual opção ligar e não gravam nada", async () => {
    const s = setup({ app: OFF });
    for (const more of [{ local: "Escola" }, { notas: "Levar o boletim" }]) {
      await s.refused("criar_compromisso", { titulo: "Reunião", data: "amanhã", ...more }, /Local e observações está desligado no CronologIA \(ligue com cronologia_mudar_opcoes, local_e_notas true\)/);
      await s.refused("editar_compromisso", { id: DENT, ...more }, /Local e observações está desligado/);
    }
    await s.refused("editar_compromisso", { id: DENT, local: "" }, /Local e observações está desligado/);
    assert.deepEqual(s.calls, []);
    await s.call("criar_compromisso", { titulo: "Lecitina", tipo: "remedio", inicio: "08:00", notas: "Em jejum" });
    assert.match(s.calls[0][2].description, /Em jejum/, "o remédio tem as Observações dele, com a opção ligada ou não");
  });
  it("o que já está escrito continua à vista e não se perde quando a IA muda outra coisa; ligado de novo, muda", async () => {
    const s = setup({ app: OFF });
    Object.assign(dentist(s), { location: "Clínica Boa Vista", description: "Levar o exame" });
    const seen = async () => (await s.read("agenda", { de: "2026-11-03", ate: "2026-11-03" })).eventos.find((e) => e.titulo === "Dentista");
    assert.deepEqual([(await seen()).local, (await seen()).notas], ["Clínica Boa Vista", "Levar o exame"]);
    await s.call("editar_compromisso", { id: DENT, inicio: "16:30", local: "", notas: "" });
    assert.deepEqual([dentist(s).location, dentist(s).description, dentist(s).start], ["Clínica Boa Vista", "Levar o exame", "2026-11-03T16:30:00-03:00"]);
    await s.call("mudar_opcoes", { local_e_notas: true });
    await s.call("editar_compromisso", { id: (await seen()).id, notas: "Levar o raio-x", local: "" });
    assert.deepEqual([dentist(s).location, dentist(s).description], [undefined, "Levar o raio-x"]);
  });
});

// ------------------------------------------------------------------ changing and deleting

describe("editar_compromisso", () => {
  it("a new start keeps the length; new notes and place; the id follows the new start", async () => {
    const { call, calls } = setup();
    const r = await call("editar_compromisso", { id: "calendar.pessoal|dent|2026-11-03T15:00:00-03:00", inicio: "16:30", notas: "Levar o raio-x", local: "" });
    assert.deepEqual(calls[0], ["update", "calendar.pessoal", "dent", { summary: "Dentista", start: "2026-11-03T16:30:00-03:00", end: "2026-11-03T17:30:00-03:00", description: "Levar o raio-x" }, {}]);
    assert.equal(r.texto, "Alterado: Dentista · 03/11/2026 (terça) 16:30–17:30 · Pessoal da Ana. Antes: Dentista · 03/11/2026 (terça) 15:00–16:00 · Pessoal da Ana. id: calendar.pessoal|dent|2026-11-03T16:30:00-03:00");
  });
  it("a new day and end; all day and back to a time (a model gets its length)", async () => {
    const { call, calls, refused } = setup();
    await call("editar_compromisso", { id: "calendar.pessoal|dent|2026-11-03T15:00:00-03:00", data: "2026-11-05", fim: "15:20" });
    assert.deepEqual([calls[0][3].start, calls[0][3].end], ["2026-11-05T15:00:00-03:00", "2026-11-05T15:20:00-03:00"]);
    await call("editar_compromisso", { id: "calendar.pessoal|dent|2026-11-05T15:00:00-03:00", dia_todo: true });
    assert.deepEqual([calls[1][3].start, calls[1][3].end], ["2026-11-05", "2026-11-06"]);
    await call("editar_compromisso", { id: "calendar.pessoal|viagem|2026-11-02", data: "2026-11-10" });
    assert.deepEqual([calls[2][3].start, calls[2][3].end], ["2026-11-10", "2026-11-13"], "three days stay three days");
    await call("editar_compromisso", { id: "calendar.casa|net|2026-11-04", inicio: "10:00" });
    assert.deepEqual([calls[3][3].start, calls[3][3].end], ["2026-11-04T10:00:00-03:00", "2026-11-04T11:00:00-03:00"]);
    await call("editar_compromisso", { id: "calendar.casa|cama|2026-11-02", inicio: "21:00" });
    assert.equal(calls[4][3].end, "2026-11-02T21:30:00-03:00");
    await call("editar_compromisso", { id: "calendar.pessoal|viagem|2026-11-10", inicio: "23:30", fim: "00:30" });
    assert.equal(calls[5][3].end, "2026-11-11T00:30:00-03:00");
    await refused("editar_compromisso", { id: "calendar.pessoal|viagem|2026-11-10T23:30:00-03:00", dia_todo: true, inicio: "10:00" }, /escolha um/);
    // already at a time: dia_todo false changes nothing more
    await call("editar_compromisso", { id: "calendar.casa|net|2026-11-04T10:00:00-03:00", titulo: "Internet", dia_todo: false });
    assert.equal(calls[6][3].start, "2026-11-04T10:00:00-03:00");
  });
  it("all day: off needs the start; an end alone is refused", async () => {
    const { refused } = setup();
    await refused("editar_compromisso", { id: "calendar.pessoal|viagem|2026-11-02", dia_todo: false }, /mande o inicio/);
    await refused("editar_compromisso", { id: "calendar.pessoal|viagem|2026-11-02", fim: "10:00" }, /mande o inicio/);
  });
  it("a repeating event: only this day (no rule) or this and the next ones (the rule, THISANDFUTURE)", async () => {
    const { call, calls, refused } = setup();
    let r = await call("editar_compromisso", { id: "calendar.pessoal|pil|20261102T180000", titulo: "Pilates (sala 2)" });
    assert.deepEqual(calls[0][4], { recurrence_id: "20261102T180000" });
    assert.equal(calls[0][3].rrule, undefined);
    assert.match(r.texto, /^Alterado \(só este dia\): Pilates \(sala 2\)/);
    assert.match(r.texto, /id: calendar\.pessoal\|pil\|20261102T180000$/);
    r = await call("editar_compromisso", { id: "calendar.pessoal|pil|20261102T180000", inicio: "19:00", escopo: "este_e_proximos" });
    assert.deepEqual(calls[1][4], { recurrence_id: "20261102T180000", recurrence_range: "THISANDFUTURE" });
    assert.equal(calls[1][3].rrule, "FREQ=WEEKLY");
    assert.match(r.texto, /\(este e os próximos\)/);
    await refused("editar_compromisso", { id: "calendar.pessoal|pil|20261102T180000", titulo: "x", escopo: "todos" }, /escopo: este ou este_e_proximos/);
  });
  it("1.113.0: repete changes the repetition from this day on; nao ends the series on this day", async () => {
    const { call, calls, refused } = setup();
    let r = await call("editar_compromisso", { id: "calendar.pessoal|pil|20261102T180000", repete: "diario" });
    assert.equal(calls[0][3].rrule, "FREQ=DAILY");
    assert.deepEqual(calls[0][4], { recurrence_id: "20261102T180000", recurrence_range: "THISANDFUTURE" });
    assert.match(r.texto, /\(este e os próximos\)/);
    await call("editar_compromisso", { id: "calendar.pessoal|pil|20261102T180000", repete: "nao" });
    assert.match(calls[1][3].rrule, /^FREQ=DAILY;UNTIL=20261103T0[25]5959Z$/, "the series ends today (23:59 here)");
    await call("editar_compromisso", { id: "calendar.pessoal|dent|2026-11-03T15:00:00-03:00", repete: "mensal", repete_ate: "2027-03-31" });
    assert.match(calls[2][3].rrule, /^FREQ=MONTHLY;UNTIL=20270401T0[25]5959Z$/);
    assert.deepEqual(calls[2][4], {}, "one that did not repeat becomes a series");
    await refused("editar_compromisso", { id: "calendar.casa|net|2026-11-04", repete: "nao" }, /não se repete/);
    await refused("editar_compromisso", { id: "calendar.casa|net|2026-11-04", repete_ate: "2026-12-01" }, /Diga a repetição/);
    await refused("editar_compromisso", { id: "calendar.casa|net|2026-11-04", repete: "semanal", repete_ate: "2026-10-01" }, /antes deste dia/);
  });
  it("1.219.0: a_cada muda a repetição; só o repete_ate guarda a regra de agora (os dias da semana e o «a cada»)", async () => {
    const { call, calls, refused, evs } = setup();
    const PIL = "calendar.pessoal|pil|20261102T180000";
    let r = await call("editar_compromisso", { id: PIL, a_cada: "2 semanas" });
    assert.equal(calls[0][3].rrule, "FREQ=WEEKLY;INTERVAL=2");
    assert.deepEqual(calls[0][4], { recurrence_id: "20261102T180000", recurrence_range: "THISANDFUTURE" });
    assert.match(r.texto, /a cada 2 semanas/);
    evs["calendar.pessoal"].find((e) => e.uid === "pil").rrule = "FREQ=WEEKLY;INTERVAL=2;BYDAY=MO,WE;UNTIL=20270101T025959Z";
    await call("editar_compromisso", { id: PIL, repete_ate: "2027-03-31" });
    assert.match(calls[1][3].rrule, /^FREQ=WEEKLY;INTERVAL=2;BYDAY=MO,WE;UNTIL=20270401T0[25]5959Z$/, "o fim novo, e o resto fica");
    evs["calendar.pessoal"].find((e) => e.uid === "pil").rrule = "FREQ=WEEKLY;INTERVAL=2;BYDAY=MO,WE;COUNT=5";
    await call("editar_compromisso", { id: PIL, repete_ate: "" });
    assert.equal(calls[2][3].rrule, "FREQ=WEEKLY;INTERVAL=2;BYDAY=MO,WE", "vazio: para sempre");
    await call("editar_compromisso", { id: "calendar.pessoal|dent|2026-11-03T15:00:00-03:00", a_cada: "45 dias", repete_ate: "2027-12-31" });
    assert.match(calls[3][3].rrule, /^FREQ=DAILY;INTERVAL=45;UNTIL=/, "o que não se repetia vira uma série");
    await refused("editar_compromisso", { id: PIL, a_cada: "2 semanas", repete: "mensal" }, /não os dois/);
    await refused("editar_compromisso", { id: PIL, a_cada: "99 semanas" }, /a_cada inválido: 99 semanas/);
  });
  it("1.219.0: numa manutenção, o a_cada é o A cada dela (nunca uma regra da agenda); a rotina que volta depois de feita não usa", async () => {
    const { call, calls, refused } = setup();
    const r = await call("editar_compromisso", { id: "calendar.casa|filtro|2026-10-30", a_cada: "3 meses" });
    assert.deepEqual(parseKind(calls[0][3].description).every, { n: 3, unit: "meses" });
    assert.deepEqual([calls[0][3].rrule, calls[0][3].start, calls[0][4]], [undefined, "2026-10-30", {}], "a data fica, como na janela");
    assert.match(r.texto, /a cada 3 meses/);
    await call("editar_compromisso", { id: "calendar.casa|filtro|2026-10-30", a_cada: "a cada 400 dias" });
    assert.deepEqual(parseKind(calls[1][3].description).every, { n: 400, unit: "dias" }, "a manutenção vai até 999, como na janela");
    for (const every of ["sempre", "1,5 anos", "5000 dias"]) await refused("editar_compromisso", { id: "calendar.casa|filtro|2026-10-30", a_cada: every }, /a_cada inválido: .*\. Exemplos: 15 dias/);
    await refused("editar_compromisso", { id: "calendar.casa|filtro|2026-10-30", repete: "mensal" }, /Manutenção se repete pelo a_cada \(sem repete\)\./);
    for (const [field, value] of [["repete", "semanal"], ["a_cada", "2 dias"], ["repete_ate", "2026-12-31"]]) await refused("editar_compromisso", { id: "calendar.casa|cama|2026-11-02", [field]: value }, new RegExp(`Rotina com volta_dias não usa ${field}\\.`));
  });
  it("a model: dose, who, points and value in its description (the notes stay)", async () => {
    const { call, calls, refused } = setup();
    await call("editar_compromisso", { id: "calendar.casa|vitd|20261102T080000", dose: "2 gotas", quem: "Ana", notas: "Com comida", escopo: "este_e_proximos" });
    assert.deepEqual(parseKind(calls[0][3].description), { kind: "remedio", notes: "Com comida", dose: "2 gotas", who: "Ana", alert: true });
    await call("editar_compromisso", { id: "calendar.casa|net|2026-11-04", valor: 99.9 });
    assert.equal(parseKind(calls[1][3].description).value, 99.9);
    await call("editar_compromisso", { id: "calendar.casa|filtro|2026-10-30", pontos: 50 });
    const k = parseKind(calls[2][3].description);
    assert.deepEqual([k.points, k.history, k.every], [50, ["2026-04-30"], { n: 6, unit: "meses" }]);
    await call("editar_compromisso", { id: "calendar.casa|net|2026-11-04", valor: "R$ 89,90" });
    assert.equal(parseKind(calls[3][3].description).value, 89.9);
    await refused("editar_compromisso", { id: "calendar.casa|net|2026-11-04", valor: "grátis" }, /valor inválido/);
    await refused("editar_compromisso", { id: "calendar.casa|net|2026-11-04", dose: "1" }, /dose só vale em remédio; este é conta a pagar/);
    await refused("editar_compromisso", { id: "calendar.pessoal|dent|2026-11-03T15:00:00-03:00", quem: "Ana" }, /quem só vale em remédio ou rotina da casa ou manutenção\.$/);
  });
  it("a calendar that can't change events (Google): created again, and only then the old one deleted; a repeating one starts again on that day", async () => {
    const s = setup();
    const r = await s.call("editar_compromisso", { id: "calendar.familia|nat|2026-11-02T07:00:00-03:00", inicio: "06:30" });
    const types = s.ha.sent.map((m) => m.type);
    assert.deepEqual(types, ["calendar/event/create", "calendar/event/delete"]);
    assert.equal(s.ha.sent[0].event.dtstart, "2026-11-02T06:30:00-03:00");
    assert.match(r.texto, /^Alterado: Natação · 02\/11\/2026 \(segunda\) 06:30–07:30 · Família\. Antes: .*id: calendar\.familia\|novo-1\|2026-11-02T06:30:00-03:00$/);
    s.evs["calendar.familia"].push({ uid: "coral", summary: "Coral", start: "2026-11-02T20:00:00-03:00", end: "2026-11-02T21:00:00-03:00", rrule: "FREQ=WEEKLY", recurrence_id: "20261102T200000" });
    const r2 = await s.call("editar_compromisso", { id: "calendar.familia|coral|20261102T200000", inicio: "20:30" });
    assert.equal(s.ha.sent.at(-2).event.rrule, "FREQ=WEEKLY");
    assert.match(r2.texto, /a série recomeça neste dia/);
    // Um solto da mesma pessoa, com o mesmo nome e a mesma hora, no mesmo dia: a série saía e não voltava
    s.evs["calendar.familia"].push({ uid: "solto", summary: "Coral", start: "2026-11-02T20:30:00-03:00", end: "2026-11-02T21:30:00-03:00" });
    const series = s.evs["calendar.familia"].find((e) => e.rrule && e.summary === "Coral");
    await s.call("editar_compromisso", { id: `calendar.familia|${series.uid}|${series.recurrence_id || series.start}`, local: "Igreja" });
    assert.deepEqual(s.evs["calendar.familia"].filter((e) => e.summary === "Coral").map((e) => [e.rrule || "", e.location || ""]).sort(), [["", ""], ["FREQ=WEEKLY", "Igreja"]]);
  });
  it("refused: nothing to change, a read-only calendar, an event without uid, an id that isn't there or is wrong, a bill of the GerencIA", async () => {
    const { refused } = setup();
    await refused("editar_compromisso", { id: "calendar.pessoal|dent|2026-11-03T15:00:00-03:00" }, /Diga o que muda: titulo, data/);
    await refused("editar_compromisso", { id: "calendar.feriados|fin|2026-11-02", titulo: "x" }, /O calendário Feriados não deixa mudar compromissos/);
    await refused("editar_compromisso", { id: "calendar.feriados|Sem uid|2026-11-02T10:00:00-03:00", titulo: "x" }, /não dá um identificador/);
    await refused("editar_compromisso", { id: "calendar.pessoal|outro|2026-11-03T15:00:00-03:00", titulo: "x" }, /Compromisso não encontrado/);
    await refused("editar_compromisso", { id: "Dentista", titulo: "x" }, /Id inválido: Dentista/);
    await refused("editar_compromisso", { id: "calendar.trabalho|x|2026-11-03", titulo: "x" }, /Calendário não encontrado: calendar\.trabalho/);
    await refused("editar_compromisso", { id: "calendar.pessoal|dent|amanhã", titulo: "x" }, /Id inválido/);
    await refused("editar_compromisso", { id: "gerencia|v:r1|2026-11", titulo: "x" }, /conta do GerencIA/);
    await refused("editar_compromisso", { titulo: "x" }, /Id inválido: \(vazio\)/);
  });
  it("found by the same moment when the id was written another way", async () => {
    const { call, calls } = setup();
    await call("editar_compromisso", { id: "calendar.pessoal|dent|2026-11-03T18:00:00Z", titulo: "Dentista da Ana" });
    assert.equal(calls[0][2], "dent");
  });
});

/** O que o apagar pediu, fora como o evento era. */
const how = ([, , , { antes: before, ...opts }]) => opts;

describe("apagar_compromisso", () => {
  it("a single event; a repeating one: this day, this and the next ones, the whole series", async () => {
    const { call, calls, refused } = setup();
    let r = await call("apagar_compromisso", { id: "calendar.pessoal|dent|2026-11-03T15:00:00-03:00" });
    assert.deepEqual([calls[0].slice(0, 3), calls[0][3].antes.summary], [["delete", "calendar.pessoal", "dent"], "Dentista"]); // E como era, para os Apagados
    assert.equal(r.texto, "Apagado: Dentista · 03/11/2026 (terça) 15:00–16:00 · Pessoal da Ana.");
    r = await call("apagar_compromisso", { id: "calendar.pessoal|pil|20261102T180000" });
    assert.deepEqual(how(calls[1]), { recurrence_id: "20261102T180000" });
    assert.match(r.texto, /^Apagado \(só este dia\)/);
    const s2 = setup();
    r = await s2.call("apagar_compromisso", { id: "calendar.pessoal|pil|20261102T180000", escopo: "este_e_proximos" });
    assert.deepEqual(how(s2.calls[0]), { recurrence_id: "20261102T180000", recurrence_range: "THISANDFUTURE" });
    assert.match(r.texto, /este e os próximos/);
    const s3 = setup();
    r = await s3.call("apagar_compromisso", { id: "calendar.casa|lixo|20261102", escopo: "todos" });
    assert.deepEqual(how(s3.calls[0]), {});
    assert.match(r.texto, /^Apagado \(a série toda\): Tirar o lixo · 02\/11\/2026 \(segunda\), dia todo · Casa · rotina da casa \(Ana, 10 pontos\) · todo dia\.$/);
    await refused("apagar_compromisso", { id: "calendar.feriados|fin|2026-11-02" }, /não deixa apagar/);
    await refused("apagar_compromisso", { id: "calendar.feriados|Sem uid|2026-11-02T10:00:00-03:00" }, /identificador/);
    await refused("apagar_compromisso", { id: "calendar.pessoal|viagem|2026-11-02", escopo: "tudo" }, /escopo: este, este_e_proximos ou todos/);
  });

  it("1.174.1: a repeating event of the Google calendar (the uid with @ and the recurrence id <id>_<date>)", async () => {
    const s = setup();
    s.evs["calendar.familia"].push({ uid: "vit9xk2@google.com", summary: "Vitamina C", start: "2026-11-02T08:00:00-03:00", end: "2026-11-02T08:15:00-03:00", rrule: "FREQ=DAILY", recurrence_id: "vit9xk2_20261102T110000Z", description: "#remédio\nDose: 1 comprimido\nQuem toma: Beto" });
    const r = await s.call("apagar_compromisso", { id: "calendar.familia|vit9xk2@google.com|vit9xk2_20261102T110000Z", escopo: "este_e_proximos" });
    assert.deepEqual(how(s.calls[0]), { recurrence_id: "vit9xk2_20261102T110000Z", recurrence_range: "THISANDFUTURE" });
    assert.match(r.texto, /^Apagado \(este e os próximos\): Vitamina C/);
  });

  it("1.174.1: stopping a medicine is this and the next ones, said to the AI", () => {
    const t = TOOLS.find((x) => x.nome === "apagar_compromisso");
    assert.match(t.descricao, /não toma mais.*este_e_proximos/);
  });
});

describe("apagados e trazer_de_volta (1.231.0)", () => {
  /** A casa, com o que está nos Apagados; o que o Trazer de volta responde vem em volta. */
  const home = (items = [], back = {}) => {
    const s = setup();
    const requests = [];
    s.f.apagados = () => items;
    s.f.trazerDeVolta = async (...a) => (requests.push(a), { voltaram: 1, haviam: 0, calendario: "Casa", falhas: [], faltou: [], ...back });
    return { ...s, pedidos: requests };
  };
  const AT = new Date("2026-11-01T21:40:00-03:00").getTime();
  const GARBAGE = { id: "a1", em: AT, cal: "calendar.casa", calendario: "Casa", tipo: "rotina", summary: "Tirar o lixo", start: "2026-10-20", end: "2026-10-21", rrule: "FREQ=DAILY" };
  const PARTY = { id: "b2", em: AT, cal: "calendar.sumiu", calendario: "Clube", sem: true, tipo: "evento", summary: "Festa", start: "2026-11-10T16:00:00-03:00", end: "2026-11-10T20:00:00-03:00" };

  it("a lista: o que era, o que saiu, quando, e o calendário que não existe mais", async () => {
    assert.equal((await home().call("apagados")).texto, "Nada apagado.");
    const { read } = home([GARBAGE, { ...GARBAGE, id: "a2", rrule: undefined, escopo: "vez" }, { ...GARBAGE, id: "a3", escopo: "proximos" }, PARTY]);
    const l = (await read("apagados")).apagados;
    assert.deepEqual(l.map((x) => [x.id, x.tipo, x.saiu, x.apagado_em, !!x.sem_calendario]), [
      ["a1", "rotina", "a série toda", "2026-11-01 21:40", false],
      ["a2", "rotina", "só este dia", "2026-11-01 21:40", false],
      ["a3", "rotina", "este e os próximos", "2026-11-01 21:40", false],
      ["b2", "compromisso", undefined, "2026-11-01 21:40", true],
    ]);
    assert.match(l[0].evento, /^Tirar o lixo · 20\/10\/2026 \(terça\), dia todo · Casa/);
    assert.match(l[3].evento, /Festa · 10\/11\/2026.* · Clube/);
  });

  it("trazer de volta: no calendário de antes, ou em outro quando ele não existe mais", async () => {
    let s = home([GARBAGE, PARTY]);
    assert.match((await s.call("trazer_de_volta", { id: "a1" })).texto, /^De volta: Tirar o lixo · 20\/10\/2026 \(terça\), dia todo · Casa.*\.$/);
    await s.refused("trazer_de_volta", { id: "b2" }, /O calendário Clube não existe mais\. Diga outro em calendario: .*Pessoal da Ana/);
    await s.refused("trazer_de_volta", { id: "b2", calendario: "Nenhum" }, /Nenhum/);
    await s.refused("trazer_de_volta", { id: "zz" }, /Não está nos Apagados: já voltou, ou passou do prazo/);
    await s.call("trazer_de_volta", { id: "b2", calendario: "Pessoal da Ana" });
    assert.deepEqual(s.pedidos, [[["a1"], ""], [["b2"], "calendar.pessoal"]]);
    s = home([GARBAGE], { haviam: 1 });
    assert.match((await s.call("trazer_de_volta", { id: "a1" })).texto, /^Já estava lá: Tirar o lixo/);
    s = home([GARBAGE], { faltou: [{ motivo: "dia_igual", quais: ["Tirar o lixo em 05/11/2026"] }, { motivo: "dia_a_mais", quais: ["Tirar o lixo em 07/11/2026"] }] });
    assert.match((await s.call("trazer_de_volta", { id: "a1" })).texto, /Ficou como nos outros dias: Tirar o lixo em 05\/11\/2026\. Ficou a mais, e pode ser apagado: Tirar o lixo em 07\/11\/2026\.$/);
    s = home([GARBAGE], { voltaram: 0, falhas: [{ nome: "Tirar o lixo", erro: "O Home Assistant não respondeu." }] });
    await s.refused("trazer_de_volta", { id: "a1" }, /^O Home Assistant não respondeu\.$/);
  });

  it("copias_antigas: só aparece quando há alguma; mostra, e com tirar true tira", async () => {
    const s = setup();
    const has = () => s.f.listItems().some((t) => t.nome === "copias_antigas");
    assert.deepEqual([has(), (await s.call("copias_antigas")).texto], [false, "Nenhuma cópia antiga de rotina no calendário."]);
    const C = [{ key: "calendar.casa|c1|2026-10-24", cal: "calendar.casa", summary: "Regar as plantas", dia: "2026-10-24" }, { key: "calendar.casa|c2|2026-10-27", cal: "calendar.casa", summary: "Regar as plantas", dia: "2026-10-27" }];
    let back = { sairam: 2, faltam: 0, erro: "" };
    const requests = [];
    s.f.copias = () => C;
    s.f.tirarCopias = async (keys) => (requests.push(keys), back);
    assert.equal(has(), true);
    assert.deepEqual((await s.read("copias_antigas")).copias[0], { rotina: "Regar as plantas", dia: "2026-10-24", calendario: "Casa" });
    assert.deepEqual(requests, [], "sem o tirar, nada sai");
    assert.equal((await s.call("copias_antigas", { tirar: true })).texto, "2 cópias saíram do calendário.");
    assert.deepEqual(requests, [C.map((x) => x.key)]);
    back = { sairam: 1, faltam: 1, erro: "O Home Assistant não respondeu. Espere um pouco e tente de novo." };
    assert.equal((await s.call("copias_antigas", { tirar: true })).texto, "1 cópia saiu do calendário e 1 falta. O Home Assistant não respondeu. Espere um pouco e tente de novo.");
    back = { ...back, sairam: 0, faltam: 2 };
    await s.refused("copias_antigas", { tirar: true }, /^O Home Assistant não respondeu/);
  });

  it("apagar diz como desfazer, com o id de lá", async () => {
    const { f, call } = setup();
    f.deleteEvent = async () => ({ entity_id: "calendar.pessoal", uid: "dent", apagado: "abc123" });
    assert.match((await call("apagar_compromisso", { id: "calendar.pessoal|dent|2026-11-03T15:00:00-03:00" })).texto, /\. Para desfazer: cronologia_trazer_de_volta, id abc123\.$/);
    assert.deepEqual((await f.lote("apagar", ["calendar.casa|net|2026-11-04"], {}, new Date())).apagados, ["abc123"]);
  });
});

// ------------------------------------------------------------------ done, skipped, points

describe("lembrar_alguem (1.234.0)", () => {
  it("uma rotina que falta, pelo nome da pessoa; o que não deu volta como está", async () => {
    const { f, home, call, refused } = setup();
    home.persons.set("person.beto", { id: "person.beto", name: "Beto Souza", user_id: "u-beto", trackers: [] });
    const wasDone = [];
    f.lembrar = async (...x) => {
      if (wasDone.length) throw Object.assign(new Error("Beto Souza recebeu este lembrete às 10:05."), { code: "wait" });
      wasDone.push(x);
      return { nome: "Tirar o lixo", para: "Beto Souza" };
    };
    const id = "calendar.casa|lixo|20261102";
    assert.equal((await call("lembrar_alguem", { id, pessoa: "beto" })).texto, "Lembrete enviado para o celular de Beto Souza: Tirar o lixo.");
    assert.deepEqual(wasDone, [[id, "person.beto", "Ana"]]);
    await refused("lembrar_alguem", { id, pessoa: "Beto Souza" }, /recebeu este lembrete/);
    await refused("lembrar_alguem", { id, pessoa: "Caio" }, /Não achei essa pessoa no Home Assistant: Caio\. Há: Ana, Beto Souza\./);
    await refused("lembrar_alguem", { id: "calendar.casa|nada|20261102", pessoa: "Ana" }, /Não achei essa rotina ou manutenção/);
  });
  it("paraLembrar: o que falta, com o dia; a feita, a pulada, a conta e a que saiu, não; o calendário por ler, ainda não se sabe", async () => {
    const { home, call } = setup();
    const id = "calendar.casa|lixo|20261102";
    const a = home.toRemember(id);
    assert.equal(a.nome, "Tirar o lixo");
    assert.match(a.mais, /^(Para|Era para) (hoje|ontem|amanhã|\d{2}\/\d{2})( às \d{2}:\d{2})?$/);
    await call("marcar_feito", { id });
    assert.equal(home.toRemember(id), null);
    await call("marcar_feito", { id, feito: false });
    assert.equal(home.toRemember(id).nome, "Tirar o lixo");
    await call("pular", { id });
    assert.equal(home.toRemember(id), null);
    assert.equal(home.toRemember("calendar.casa|net|2026-11-04"), null, "uma conta");
    assert.equal(home.toRemember("calendar.pessoal|x|20261102"), undefined, "um calendário que ninguém leu");
  });
});

describe("marcar_feito and pular", () => {
  it("a chore: done by the person using it (points to them), or by someone else; again says it already is; undone", async () => {
    const { call, store, refused } = setup();
    let r = await call("marcar_feito", { id: "calendar.casa|lixo|20261102" });
    assert.equal(r.texto, "Feita por Ana: Tirar o lixo; +10 pontos para Ana.");
    assert.equal(store.data.checks["calendar.casa|lixo|20261102"].by, "Ana");
    assert.deepEqual(store.data.score.log.at(-1), { ...store.data.score.log.at(-1), type: "ganhou", who: "Ana", by: "Ana", via: "Claude" });
    r = await call("marcar_feito", { id: "calendar.casa|lixo|20261102" });
    assert.equal(r.texto, "Já estava feita: Tirar o lixo.");
    r = await call("marcar_feito", { id: "calendar.casa|lixo|20261102", feito: false });
    assert.equal(r.texto, "Desfeito: Tirar o lixo voltou para a fazer.");
    assert.equal(store.pointsByKey("calendar.casa|lixo|20261102"), null);
    r = await call("marcar_feito", { id: "calendar.casa|lixo|20261102", feito: false });
    assert.equal(r.texto, "Tirar o lixo já estava a fazer.");
    r = await call("marcar_feito", { id: "calendar.casa|lixo|20261102", quem: "beto" });
    assert.equal(r.texto, "Feita por Beto: Tirar o lixo; +10 pontos para Beto.");
    await refused("marcar_feito", { id: "calendar.casa|lixo|20261102", quem: "Carla", feito: true }, /./);
  });
  it("1.91.0: feita em parte (25, 50 ou 75%): that part of the points, the rest tomorrow; what is left: the rest, done", async () => {
    const { call, store, refused } = setup();
    let r = await call("marcar_feito", { id: "calendar.casa|lixo|20261102", parte: 50, quem: "Beto" });
    assert.equal(r.texto, "Feita em parte (50%) por Beto: Tirar o lixo · +5; o resto (50%) fica para amanhã.");
    r = await call("resumo", {});
    const garbage = JSON.parse(r.texto.slice(r.texto.indexOf("{"))).rotinas_hoje.find((x) => x.nome === "Tirar o lixo");
    assert.equal(garbage.situacao, "feita em parte hoje (50%), o resto amanhã");
    r = await call("marcar_feito", { id: "calendar.casa|lixo|20261102", parte: 75 });
    assert.equal(r.texto, "Feita por Ana: Tirar o lixo (era o que faltava); +5 pontos para Ana.");
    assert.deepEqual(store.data.parts, {});
    r = await call("marcar_feito", { id: "calendar.casa|lixo|20261102", parte: 25 });
    assert.equal(r.texto, "Já estava feita: Tirar o lixo.");
    await refused("marcar_feito", { id: "calendar.casa|vitd|20261102T080000", parte: 50 }, /Só rotina se faz em parte/);
    await refused("marcar_feito", { id: "calendar.casa|lixo|20261102", parte: 50, feito: false }, /feito false sem parte/);
    await refused("marcar_feito", { id: "calendar.casa|lixo|20261102", parte: 30 }, /./);
  });
  it("the person who connected: by the person of Home Assistant (its id), else the name sent, else nobody", async () => {
    const s = setup();
    let r = await s.f.callFn("marcar_feito", { id: "calendar.casa|lixo|20261102" }, { pessoa: { id: "person.ana", nome: "Ana Maria" }, cliente: "Gemini" });
    assert.equal(r.texto, "Feita por Ana: Tirar o lixo; +10 pontos para Ana.");
    assert.equal(s.store.data.score.log.at(-1).via, "Gemini");
    r = await s.f.callFn("marcar_feito", { id: "calendar.casa|cama|2026-11-02" }, { pessoa: { id: "person.beto", nome: "Beto" } });
    assert.equal(r.texto, "Feita por Beto: Arrumar a cama; volta em 04/11/2026; +5 pontos para Beto.");
    assert.equal(s.store.data.score.log.at(-1).via, "CorrerIA");
    r = await s.f.callFn("marcar_feito", { id: "calendar.casa|net|2026-11-04" }, {});
    assert.equal(r.texto, "Paga: Internet.");
    assert.equal(s.store.data.checks["calendar.casa|net|2026-11-04"].by, "CorrerIA");
  });
  it("someone out of the placar for a chore with points is refused; for a dose it is only who takes it", async () => {
    const { call, refused } = setup();
    await refused("marcar_feito", { id: "calendar.casa|lixo|20261102", quem: "Carla" }, /Carla não está no placar\. No placar: Ana, Beto \(ou todos\)\./);
    const r = await call("marcar_feito", { id: "calendar.casa|vitd|20261102T080000", quem: "Mimi" });
    assert.equal(r.texto, "Tomado: Vitamina D (Beto).");
  });
  it("1.144.0: quem todos: each one of the placar gets the points, and the answer says so", async () => {
    const { call, store } = setup();
    const r = await call("marcar_feito", { id: "calendar.casa|lixo|20261102", quem: "todos" });
    assert.equal(store.data.checks["calendar.casa|lixo|20261102"].by, "Todos");
    const es = store.data.score.entries.filter((e) => e.key.startsWith("calendar.casa|lixo|20261102")).map((e) => e.who).sort();
    assert.deepEqual(es, ["Ana", "Beto"]);
    assert.match(r.texto, /para cada um: (Ana, Beto|Beto, Ana)/);
  });
  it("a dose: taken (and the alert cleared), undone; a bill paid", async () => {
    const { call, store } = setup();
    let r = await call("marcar_feito", { id: "calendar.casa|vitd|20261102T080000" });
    assert.equal(r.texto, "Tomado: Vitamina D (Beto).");
    assert.equal(store.data.checks["calendar.casa|vitd|20261102T080000"].kind, "remedio");
    r = await call("marcar_feito", { id: "calendar.casa|vitd|20261102T080000", feito: false });
    assert.equal(r.texto, "Desfeito: Vitamina D voltou para por tomar.");
    r = await call("marcar_feito", { id: "calendar.casa|vitd|20261102T080000", feito: false });
    assert.equal(r.texto, "Vitamina D já estava por tomar.");
    r = await call("marcar_feito", { id: "calendar.casa|net|2026-11-04" });
    assert.equal(r.texto, "Paga: Internet.");
    r = await call("marcar_feito", { id: "calendar.casa|net|2026-11-04", feito: false });
    assert.equal(r.texto, "Desfeito: Internet voltou para a pagar.");
    r = await call("marcar_feito", { id: "calendar.casa|net|2026-11-04", feito: false });
    assert.equal(r.texto, "Internet já estava a pagar.");
  });
  it("a maintenance: done moves it to its next date (points); undone within 30 minutes, by either id", async () => {
    const s = setup();
    let r = await s.call("marcar_feito", { id: "calendar.casa|filtro|2026-10-30" });
    assert.equal(r.texto, "Feita: Trocar o filtro (manutenção); a próxima ficou para 02/05/2027; +30 pontos para Ana.");
    const moved = s.evs["calendar.casa"].find((e) => e.uid === "filtro");
    assert.equal(moved.start, "2027-05-02");
    r = await s.call("marcar_feito", { id: "calendar.casa|filtro|2026-10-30", feito: false });
    assert.equal(r.texto, "Desfeito: a manutenção voltou para a data de antes.");
    assert.equal(s.evs["calendar.casa"].find((e) => e.uid === "filtro").start, "2026-10-30");
    await s.call("marcar_feito", { id: "calendar.casa|filtro|2026-10-30" });
    r = await s.call("marcar_feito", { id: "calendar.casa|filtro|2027-05-02", feito: false });
    assert.equal(r.texto, "Desfeito: Trocar o filtro voltou para a data de antes.");
    await s.refused("marcar_feito", { id: "calendar.casa|filtro|2026-10-30", feito: false }, /só dá para desfazer até 30 minutos depois/);
  });
  it("a maintenance that repeats by the calendar: a check like a chore", async () => {
    const s = setup();
    s.evs["calendar.casa"].push({ uid: "piscina", summary: "Limpar a piscina", start: "2026-11-02", end: "2026-11-03", rrule: "FREQ=WEEKLY", recurrence_id: "20261102", description: "#manutenção\nA cada: 1 semana" });
    s.home.tracked.get("calendar.casa").events = s.evs["calendar.casa"];
    const r = await s.call("marcar_feito", { id: "calendar.casa|piscina|20261102" });
    assert.equal(r.texto, "Feita por Ana: Limpar a piscina.");
  });
  it("a chore that comes back N days after done: it moves; then Desfazer by the id of the resumo brings it back", async () => {
    const s = setup();
    let r = await s.call("marcar_feito", { id: "calendar.casa|cama|2026-11-02" });
    assert.equal(r.texto, "Feita por Ana: Arrumar a cama; volta em 04/11/2026; +5 pontos para Ana.");
    assert.equal(s.evs["calendar.casa"].find((e) => e.uid === "cama").start, "2026-11-04");
    // the resumo now shows it done today, with the id of the check
    const labelText = JSON.parse((await s.call("resumo")).texto).rotinas_hoje.find((x) => x.nome === "Arrumar a cama");
    assert.equal(labelText.situacao, "feita");
    r = await s.call("marcar_feito", { id: labelText.id });
    assert.equal(r.texto, "Já estava feita: Arrumar a cama.");
    r = await s.call("marcar_feito", { id: labelText.id, feito: false });
    assert.equal(r.texto, "Desfeito: Arrumar a cama volta para 02/11/2026.");
    assert.equal(s.evs["calendar.casa"].find((e) => e.uid === "cama").start, "2026-11-02");
  });
  it("1.220.1: one already done today, asked again by its next date: it says so, whole or in part, with no other points", async () => {
    const s = setup();
    await s.call("marcar_feito", { id: "calendar.casa|cama|2026-11-02" });
    for (const part of [undefined, 50]) assert.equal((await s.call("marcar_feito", { id: "calendar.casa|cama|2026-11-04", ...(part ? { parte: part } : {}) })).texto, "Já estava feita hoje: Arrumar a cama.");
    assert.deepEqual(s.store.data.score.entries.map((e) => e.points), [5]);
    assert.equal(s.evs["calendar.casa"].find((e) => e.uid === "cama").start, "2026-11-04");
  });
  it("1.220.1: a mark of another time under the same id is not this one: feito, pular and mudar_dia go on; a copy left behind is out of the agenda", async () => {
    const id = "calendar.casa|cama|2026-11-02";
    const another = { by: "Ana", kind: "rotina", at: "2026-10-31T12:00:00.000Z", moved: { cal: "calendar.casa", uid: "cama", start: "2026-11-02", end: "2026-11-03", day: "2026-10-31", summary: "Arrumar a cama" } };
    for (const [name, args, text] of [["marcar_feito", {}, /^Feita por Ana: Arrumar a cama; volta em 04\/11\/2026/], ["pular", {}, /^Pulado: Arrumar a cama; volta em/], ["mudar_dia", { para: "amanha" }, /^Arrumar a cama: fica para amanhã/]]) {
      const s = setup();
      s.store.resetAll();
      s.store.setApp({ score: { enabled: true, participants: ["Ana", "Beto"] } });
      s.store.setCheck(id, another);
      assert.match((await s.call(name, { id, ...args })).texto, text, name);
    }
    const s = setup();
    s.evs["calendar.casa"].push({ uid: "velha", summary: "Arrumar a cama", start: "2026-11-01", end: "2026-11-02", description: BED.replace("31/10/2026", "29/10/2026") });
    s.evs["calendar.casa"].find((e) => e.uid === "cama").description = BED.replace("31/10/2026", "31/10/2026, 29/10/2026");
    s.home.rebuild();
    const beds = (await s.read("agenda", { de: "2026-11-01", ate: "2026-11-03", calendario: "Casa" })).eventos.filter((e) => e.titulo === "Arrumar a cama");
    assert.equal(beds.length, 1, JSON.stringify(beds));
  });
  it("the bills of the GerencIA: paid and undone there; off or not found is refused", async () => {
    const gerencia = { state: { ligado: true, contas: [{ id: "v:r1:2026-11", descricao: "Aluguel", valor: 1500, vencimento: "2026-11-05", pago: false }] } };
    const s = setup({ app: { gerencia_on: true }, gerencia });
    let r = await s.call("marcar_feito", { id: "gerencia|v:r1:2026-11" });
    assert.equal(r.texto, "Paga no GerencIA: Aluguel · R$ 1.500,00 · vence 05/11/2026.");
    r = await s.call("marcar_feito", { id: "gerencia|v:r1:2026-11", feito: false });
    assert.match(r.texto, /^Voltou para a pagar no GerencIA/);
    assert.deepEqual(s.gerencia.calls, [["pagar", { id: "v:r1:2026-11" }], ["desfazer", { id: "v:r1:2026-11" }]]);
    await s.refused("marcar_feito", { id: "gerencia|xx" }, /Conta do GerencIA não encontrada: xx/);
    s.store.setApp({ gerencia_on: null });
    await s.refused("marcar_feito", { id: "gerencia|v:r1:2026-11" }, /desligadas no CronologIA/);
  });
  it("1.230.0 (CR-R47): paga num dia que já passou, até 60 dias atrás, só com o GerencIA que guarda o dia", async () => {
    const account = { id: "v:r1:2026-11", descricao: "Aluguel", valor: 1500, vencimento: "2026-11-05", pago: false };
    const gerencia = { state: { ligado: true, paga_com_data: true, contas: [account] } };
    const s = setup({ app: { gerencia_on: true }, gerencia });
    const id = "gerencia|v:r1:2026-11";
    const r = await s.call("marcar_feito", { id, data: "2026-10-31" });
    assert.equal(r.texto, "Paga no GerencIA: Aluguel · R$ 1.500,00 · vence 05/11/2026 · paga em 31/10/2026.");
    await s.call("marcar_feito", { id, data: "ontem" });
    assert.deepEqual(s.gerencia.calls, [["pagar", { id: "v:r1:2026-11", data: "2026-10-31" }], ["pagar", { id: "v:r1:2026-11", data: "2026-11-01" }]]);
    await s.refused("marcar_feito", { id, data: "2026-11-03" }, /O dia do pagamento é hoje ou um dia que já passou/);
    await s.refused("marcar_feito", { id, data: "2026-09-02" }, /só aceita um pagamento de até 60 dias atrás/);
    gerencia.state.paga_sem_prazo = true;
    assert.match((await s.call("marcar_feito", { id, data: "2025-01-15" })).texto, /paga em 15\/01\/2025/);
    s.gerencia.calls.pop();
    await s.refused("marcar_feito", { id, data: "31/31" }, /data: data inválida/);
    await s.refused("marcar_feito", { id, feito: false, data: "2026-10-31" }, /Para desfazer, use feito false sem data/);
    await s.refused("marcar_feito", { id: "calendar.casa|cama|2026-11-02", data: "2026-10-31" }, /data: só numa conta do GerencIA/);
    gerencia.state.paga_com_data = undefined;
    await s.refused("marcar_feito", { id, data: "2026-10-31" }, /Este GerencIA não guarda o dia do pagamento/);
    assert.equal(s.gerencia.calls.length, 2, "nada foi pago no dia errado");
  });
  it("1.230.0 (CR-R47): mudar_dia numa conta do GerencIA diz o dia em que a pessoa vai pagar; nenhum tira", async () => {
    const accounts = [{ id: "luz", descricao: "Luz", valor: 231.4, vencimento: "2026-11-05", pago: false }, { id: "net", descricao: "Internet", valor: 119.9, vencimento: "2026-11-03", pago: true }];
    const s = setup({ app: { gerencia_on: true, pagar_em: { velha: "2026-10-20", agua: "2026-11-06" } }, gerencia: { state: { ligado: true, contas: accounts } } });
    assert.equal((await s.call("mudar_dia", { id: "gerencia|luz", para: "2026-11-09" })).texto, "Luz: a pagar em 09/11/2026 (vence 05/11/2026).");
    assert.deepEqual(s.store.data.app.pagar_em, { agua: "2026-11-06", luz: "2026-11-09" }, "a que já passou sai junto");
    assert.equal((await s.read("resumo")).contas.find((c) => c.id === "gerencia|luz").vai_pagar_em, "2026-11-09");
    assert.equal((await s.call("mudar_dia", { id: "gerencia|luz", para: "amanha" })).texto, "Luz: a pagar em 03/11/2026 (vence 05/11/2026).");
    assert.equal((await s.call("mudar_dia", { id: "gerencia|luz", para: "nenhum" })).texto, "Luz: sem dia para pagar (vence 05/11/2026).");
    assert.deepEqual(s.store.data.app.pagar_em, { agua: "2026-11-06" });
    assert.equal((await s.read("resumo")).contas.find((c) => c.id === "gerencia|luz").vai_pagar_em, undefined);
    await s.refused("mudar_dia", { id: "gerencia|luz", para: "2026-11-01" }, /para: de hoje em diante\. Uma conta que já foi paga: cronologia_marcar_feito, com data/);
    await s.refused("mudar_dia", { id: "gerencia|luz", para: "2028-01-10" }, /para: até um ano na frente/);
    await s.refused("mudar_dia", { id: "gerencia|luz" }, /para: data inválida/);
    await s.refused("mudar_dia", { id: "gerencia|net", para: "hoje" }, /Já está paga: Internet/);
    await s.refused("mudar_dia", { id: "gerencia|xx", para: "hoje" }, /Conta do GerencIA não encontrada: xx/);
    assert.deepEqual(s.gerencia.calls, [], "o vencimento de lá não muda");
  });
  it("refused: no id, an id of nothing followed", async () => {
    const { refused } = setup();
    await refused("marcar_feito", {}, /Falta o id/);
    await refused("marcar_feito", { id: "calendar.casa|nada|2026-11-02" }, /Não achei: calendar\.casa\|nada\|2026-11-02/);
    await refused("marcar_feito", { id: "Tirar o lixo" }, /Não achei/);
  });
  it("1.229.0: mudar_dia numa vez da série que já foi mudada de dia (o recurrence_id sem a regra) leva só ela", async () => {
    const s = setup();
    s.evs["calendar.casa"].push({ uid: "varrer", summary: "Varrer", start: "2026-11-02", end: "2026-11-03", recurrence_id: "20261031", description: ROUTINE });
    const r = await s.call("mudar_dia", { id: "calendar.casa|varrer|20261031", para: "amanha" });
    assert.equal(r.texto, "Varrer: fica para amanhã (03/11/2026).");
    const m = s.ha.sent.find((x) => x.type === "calendar/event/update");
    assert.deepEqual([m.uid, m.recurrence_id, m.recurrence_range], ["varrer", "20261031", undefined]);
  });

  it("mudar_dia (1.122.0): a late maintenance comes to today or goes to tomorrow; what it does not take", async () => {
    const s = setup();
    let r = await s.call("mudar_dia", { id: "calendar.casa|filtro|2026-10-30", para: "hoje" });
    assert.equal(r.texto, "Trocar o filtro: fica para hoje (02/11/2026).");
    r = await s.call("mudar_dia", { id: "calendar.casa|cama|2026-11-02", para: "amanha" });
    assert.equal(r.texto, "Arrumar a cama: fica para amanhã (03/11/2026).");
    const t = setup();
    await t.refused("mudar_dia", { id: "calendar.casa|cama|2026-11-02", para: "hoje" }, /Já é para hoje\./);
    // Para hoje numa que a agenda repete vai só esta vez (o recurrence_id); esta já é de hoje
    await t.refused("mudar_dia", { id: "calendar.casa|lixo|20261102", para: "hoje" }, /Já é para hoje\./);
    await t.refused("mudar_dia", { id: "calendar.casa|lixo|20261102", para: "amanha" }, /Esse se repete na agenda: use Pular\./);
    await t.refused("mudar_dia", { id: "calendar.casa|vitd|20261102T080000", para: "amanha" }, /Só uma rotina ou uma manutenção muda de dia assim; este é remédio/);
    await t.refused("mudar_dia", { para: "hoje" }, /Falta o id/);
    await t.refused("mudar_dia", { id: "calendar.casa|cama|2026-11-02", para: "sexta" }, /para: hoje ou amanha/);
    await t.refused("mudar_dia", { id: "calendar.casa|nada|2026-11-02", para: "hoje" }, /Não achei/);
    await t.call("marcar_feito", { id: "calendar.casa|cama|2026-11-02" });
    await t.refused("mudar_dia", { id: "calendar.casa|cama|2026-11-02", para: "amanha" }, /Já está feita ou pulada|Não achei/);
  });
  it("pular: a chore (no points), a dose, a maintenance; a chore that comes back N days after done goes to its next date", async () => {
    const s = setup();
    let r = await s.call("pular", { id: "calendar.casa|lixo|20261102" });
    assert.equal(r.texto, "Pulado: Tirar o lixo.");
    assert.equal(s.store.data.checks["calendar.casa|lixo|20261102"].skipped, true);
    await s.refused("pular", { id: "calendar.casa|lixo|20261102" }, /Já está pulada: Tirar o lixo\. Para desfazer, use cronologia_marcar_feito/);
    r = await s.call("marcar_feito", { id: "calendar.casa|lixo|20261102" });
    assert.match(r.texto, /^Feita por Ana/, "a skipped one can still be marked done");
    await s.refused("pular", { id: "calendar.casa|lixo|20261102" }, /Já está feita/);
    r = await s.call("pular", { id: "calendar.casa|vitd|20261102T080000" });
    assert.equal(r.texto, "Pulado: Vitamina D.");
    await s.refused("pular", { id: "calendar.casa|vitd|20261102T080000" }, /Já está pulado/);
    r = await s.call("pular", { id: "calendar.casa|cama|2026-11-02" });
    assert.equal(r.texto, "Pulado: Arrumar a cama; volta em 04/11/2026.");
    // Uma manutenção também: vai para a próxima vez, sem pontos nem histórico
    r = await s.call("pular", { id: "calendar.casa|filtro|2026-10-30" });
    assert.equal(r.texto, "Pulado: Trocar o filtro; volta em 30/04/2027.");
    await s.refused("pular", { id: "calendar.casa|net|2026-11-04" }, /Só rotina, manutenção ou remédio se pula; este é conta a pagar/);
    await s.refused("pular", { id: "calendar.casa|x|2026-11-04" }, /Não achei/);
    await s.refused("pular", {}, /Falta o id/);
  });
  it("a dose already taken can't be skipped", async () => {
    const s = setup();
    await s.call("marcar_feito", { id: "calendar.casa|vitd|20261102T080000" });
    await s.refused("pular", { id: "calendar.casa|vitd|20261102T080000" }, /Já está tomado/);
  });
});

describe("dar_pontos", () => {
  it("points by hand (or taken), a demerit of the list, with who did it and where from in the Extrato", async () => {
    const { call, store } = setup();
    let r = await call("dar_pontos", { quem: "Beto", pontos: 15, motivo: "Lavou o carro" });
    assert.equal(r.texto, "+15 pontos para Beto: Lavou o carro.");
    r = await call("dar_pontos", { quem: "Ana", pontos: -1, motivo: "Esqueceu a luz acesa" });
    assert.equal(r.texto, "−1 ponto para Ana: Esqueceu a luz acesa.");
    r = await call("dar_pontos", { quem: "Beto", demerito: "toalha" });
    assert.equal(r.texto, "Demérito para Beto: Toalha molhada (−5 pontos).");
    assert.deepEqual(store.data.score.entries.map((e) => [e.who, e.points, e.kind]), [["Beto", 15, "extra"], ["Ana", -1, "extra"], ["Beto", -5, "demerito"]]);
    assert.ok(store.data.score.log.every((l) => l.via === "Claude" && l.by === "Ana"));
  });
  it("1.159.0: a demerit for «todos»: each one of the placar loses the points; pontos by hand stay one person", async () => {
    const { call, store, refused } = setup();
    const r = await call("dar_pontos", { quem: "Todos", demerito: "toalha" });
    assert.equal(r.texto, "Demérito para todos (Ana, Beto): Toalha molhada (−5 pontos cada).");
    assert.deepEqual(store.data.score.entries.map((e) => [e.who, e.points, e.kind]), [["Ana", -5, "demerito"], ["Beto", -5, "demerito"]]);
    // Os pontos avulsos também
    const p = await call("dar_pontos", { quem: "todos", pontos: 5, motivo: "Mutirão" });
    assert.equal(p.texto, "+5 pontos para cada um (Ana, Beto): Mutirão.");
    assert.deepEqual(store.data.score.entries.slice(2).map((e) => [e.who, e.points, e.kind]), [["Ana", 5, "extra"], ["Beto", 5, "extra"]]);
    void refused;
  });
  it("refused: the placar off, someone out of it, both or neither, zero or too many points, no reason, a demerit not in the list", async () => {
    let s = setup({ app: { score: { enabled: false, participants: [] } } });
    await s.refused("dar_pontos", { quem: "Ana", pontos: 1, motivo: "x" }, /placar está desligado/);
    s = setup({ app: { demerits: [] } });
    await s.refused("dar_pontos", { quem: "Carla", pontos: 1, motivo: "x" }, /Carla não está no placar\. No placar: Ana, Beto/);
    await s.refused("dar_pontos", { quem: "", pontos: 1, motivo: "x" }, /\(vazio\) não está no placar/);
    await s.refused("dar_pontos", { quem: "Ana" }, /um dos dois/);
    await s.refused("dar_pontos", { quem: "Ana", pontos: 1, demerito: "x" }, /um dos dois/);
    await s.refused("dar_pontos", { quem: "Ana", pontos: 0, motivo: "x" }, /sem ser zero/);
    await s.refused("dar_pontos", { quem: "Ana", pontos: 500_000, motivo: "x" }, /um número inteiro, sem ser zero/);
    await s.refused("dar_pontos", { quem: "Ana", pontos: 5 }, /Diga o motivo/);
    await s.refused("dar_pontos", { quem: "Ana", demerito: "x" }, /Nenhum demérito cadastrado/);
    s = setup();
    await s.refused("dar_pontos", { quem: "Ana", demerito: "grito" }, /Demérito não encontrado: grito\. Os deméritos: Toalha molhada \(5 pontos\)/);
  });
  it("on vacation the points rest (the rule of the app, said as a wrong call)", async () => {
    const s = setup({ app: { away: { from: "2026-11-01", to: "2026-11-05", ferias: true } } }); // Com o De férias marcado
    await s.refused("dar_pontos", { quem: "Ana", pontos: 5, motivo: "x" }, /De férias: os pontos estão pausados/);
    await s.refused("dar_pontos", { quem: "Ana", demerito: "Toalha" }, /De férias: os deméritos estão pausados/);
  });
});

describe("errors of Home Assistant", () => {
  it("a calendar that refuses (not_supported) is a wrong call; a failure of Home Assistant is not (500 in the server)", async () => {
    const s = setup();
    s.ha.fail = (m) => m.type === "calendar/event/update";
    s.ha.failCode = "not_supported";
    s.ha.failMessage = "Calendar does not support this service";
    await s.refused("marcar_feito", { id: "calendar.casa|filtro|2026-10-30" }, /does not support/);
    s.ha.failCode = "home_assistant_error";
    await assert.rejects(s.call("marcar_feito", { id: "calendar.casa|filtro|2026-10-30" }), (err) => !err.status && /falhou|support/.test(err.message));
  });
});

describe("ferias (1.113.0)", () => {
  it("marks the days away, as Mais › Férias, and cancels; past days are refused", async () => {
    const { call, store, refused } = setup();
    let r = await call("ferias", { de: "2026-12-20", ate: "2027-01-05" });
    assert.equal(r.texto, "Férias de 20/12/2026 a 05/01/2027: as rotinas, as tarefas e a manutenção pausam; os remédios continuam.");
    assert.deepEqual(store.data.app.away, { from: "2026-12-20", to: "2027-01-05" });
    r = await call("ferias", { de: "2026-12-22", ate: "2026-12-30" });
    assert.match(r.texto, /Antes: de 20\/12\/2026 a 05\/01\/2027\.$/);
    r = await call("ferias", { cancelar: true });
    assert.match(r.texto, /^Férias canceladas \(eram de 22\/12\/2026 a 30\/12\/2026\)/);
    assert.equal(store.data.app.away || null, null);
    await refused("ferias", { cancelar: true }, /Não há férias marcadas/);
    await refused("ferias", { de: "2026-12-20" }, /Diga de e ate/);
    await refused("ferias", { de: "2026-12-20", ate: "2026-12-01" }, /não valem/);
    await refused("ferias", { de: "2026-10-01", ate: "2026-10-10" }, /já passaram/);
  });
  it("revisão: the days away and the demerits go through setApp (the open screens see them at once); without it, awaySync", async () => {
    const s = setup();
    let synced = 0;
    s.f.awaySync = () => synced++;
    await s.call("ferias", { de: "2026-12-20", ate: "2027-01-05" });
    assert.equal(synced, 1, "the default setApp (no screen) still syncs the days away");
    const applied = [];
    s.f.setApp = (p) => (applied.push(Object.keys(p)), s.store.setApp(p));
    await s.call("ferias", { cancelar: true });
    await s.call("demeritos", { acao: "novo", nome: "Louça na pia", pontos: 3 });
    assert.deepEqual(applied, [["away"], ["demerits"]]);
    assert.equal(synced, 1, "applyApp (the screen's) does the rest");
  });
});

describe("lote: Mais › Rotinas › Selecionar (1.114.0)", () => {
  it("muda quem, pontos e cômodos de vários deste em diante e devolve o de antes para o Desfazer", async () => {
    const s = setup();
    const r = await s.f.lote(
      "alterar",
      [
        { id: "calendar.casa|lixo|20261102", campos: { quem: "Beto", pontos: 20, comodos: ["Cozinha", "Sala", "cozinha"] } },
        { id: "calendar.casa|filtro|2026-10-30", campos: { quem: "", comodos: "Lavanderia; Área" } },
      ],
      { nome: "Ana" },
      new Date(),
    );
    assert.deepEqual([r.feitos, r.falhas], [2, []]);
    const k1 = parseKind(s.calls[0][3].description);
    assert.deepEqual([k1.who, k1.points, k1.rooms], ["Beto", 20, ["Cozinha", "Sala"]], "sem repetir o cômodo");
    assert.deepEqual(s.calls[0][4], { recurrence_id: "20261102", recurrence_range: "THISANDFUTURE" }, "deste em diante");
    const k2 = parseKind(s.calls[1][3].description);
    assert.deepEqual([k2.who || "", k2.points, k2.rooms], ["", 30, ["Lavanderia", "Área"]], "Ninguém tira quem; os pontos ficam");
    assert.deepEqual(r.desfazer, [
      { id: "calendar.casa|lixo|20261102", campos: { quem: "Ana", pontos: 10, comodos: [] } },
      { id: "calendar.casa|filtro|2026-10-30", campos: { quem: "Ana", comodos: [] } },
    ]);
    // o Desfazer manda o de antes: volta como era
    const d = await s.f.lote("alterar", r.desfazer, {}, new Date());
    assert.equal(d.feitos, 2);
    const k3 = parseKind(s.calls[2][3].description);
    assert.deepEqual([k3.who, k3.points, k3.rooms || []], ["Ana", 10, []]);
  });
  it("apaga deste em diante; o que o calendário recusa vem em falhas, com o nome", async () => {
    const s = setup();
    const r = await s.f.lote("apagar", ["calendar.casa|lixo|20261102", "calendar.casa|net|2026-11-04", "calendar.feriados|fin|2026-11-02", 7], {}, new Date());
    assert.equal(r.feitos, 2);
    assert.deepEqual(s.calls.map((c) => [c[0], c[2], how(c)]), [
      ["delete", "lixo", { recurrence_id: "20261102", recurrence_range: "THISANDFUTURE" }],
      ["delete", "net", {}],
    ]);
    assert.deepEqual(r.falhas.map((x) => x.nome), ["calendar.feriados|fin|2026-11-02", "?"]);
    assert.match(r.falhas[0].erro, /não deixa/);
    await assert.rejects(s.f.lote("mover", ["x"]), /acao: alterar ou apagar/);
    await assert.rejects(s.f.lote("apagar", []), /Nada selecionado/);
    const n = await s.f.lote("alterar", [{ id: "calendar.casa|lixo|20261102", campos: { titulo: "x" } }], {}, new Date());
    assert.deepEqual([n.feitos, n.falhas[0].erro], [0, "Nada para mudar."], "só quem, pontos e cômodos");
  });
  it("editar_compromisso: comodos só numa rotina ou manutenção", async () => {
    const { call, calls, refused } = setup();
    await call("editar_compromisso", { id: "calendar.casa|cama|2026-11-02", comodos: ["Quarto"] });
    assert.deepEqual(parseKind(calls[0][3].description).rooms, ["Quarto"]);
    await refused("editar_compromisso", { id: "calendar.casa|net|2026-11-04", comodos: ["Sala"] }, /comodos só vale em rotina da casa ou manutenção/);
  });
});

describe("o prêmio e o lote pelo CorrerIA (1.118.0)", () => {
  it("definir_premio: o mesmo para todos, um para cada pessoa, o do próximo período e tirar", async () => {
    const s = setup();
    assert.match((await s.call("definir_premio", { premio: "Escolher o filme" })).texto, /Prêmio deste período \(2 a 8 de nov\): Escolher o filme/);
    assert.equal(s.store.data.score.rewards["2026-11-02"], "Escolher o filme");
    assert.equal(JSON.parse((await s.call("placar")).texto).premio, "Escolher o filme");
    const t = (await s.call("definir_premio", { periodo: "proximo", por_pessoa: [{ pessoa: "ana", premio: "Cinema" }, { pessoa: "Beto", premio: "Sorvete" }] })).texto;
    assert.match(t, /Prêmios do próximo período .*Ana: Cinema; Beto: Sorvete/);
    assert.deepEqual(s.store.data.score.prizes["2026-11-09"], { Ana: "Cinema", Beto: "Sorvete" });
    assert.match((await s.call("definir_premio", { tirar: true })).texto, /tirado/);
    assert.equal(s.store.data.score.rewards["2026-11-02"], undefined);
    await s.refused("definir_premio", {}, /Mande o premio/);
    await s.refused("definir_premio", { premio: "a", por_pessoa: [{ pessoa: "Ana", premio: "b" }] }, /Um dos dois/);
    await s.refused("definir_premio", { por_pessoa: [{ pessoa: "Carla", premio: "b" }] }, /Carla não está no placar/);
    await s.refused("definir_premio", { tirar: true, premio: "a" }, /sem premio/);
    await s.refused("definir_premio", { periodo: "ontem", premio: "a" }, /este ou proximo/);
    await s.refused("definir_premio", { por_pessoa: "x" }, /uma lista/);
    const off = setup({ app: { score: { enabled: false, participants: [] } } });
    await off.refused("definir_premio", { premio: "a" }, /placar está desligado/);
    await off.refused("premio_entregue", {}, /placar está desligado/);
  });
  it("premio_entregue: o mais recente esperando, pelo período, desmarcar; o empate não leva", async () => {
    const s = setup();
    await s.refused("premio_entregue", {}, /Nenhum prêmio esperando/);
    s.store.data.score.history.push({ key: "2026-10-26", start: "2026-10-26", end: "2026-11-02", totals: { Ana: 30, Beto: 10 }, winner: "Ana", reward: "Jantar" });
    s.store.data.score.history.push({ key: "2026-10-19", start: "2026-10-19", end: "2026-10-26", totals: { Ana: 0, Beto: 0 }, winner: null, reward: "" });
    assert.match((await s.call("premio_entregue", {})).texto, /Entregue: o prêmio de Ana \(Jantar\), do período de 26\/10\/2026 a 01\/11\/2026/);
    assert.equal(s.store.data.score.history[0].delivered, true);
    assert.equal(JSON.parse((await s.call("placar")).texto).anteriores[0].entregue, true);
    assert.match((await s.call("premio_entregue", { periodo: "2026-10-28", entregue: false })).texto, /Ainda não entregue/);
    assert.equal(s.store.data.score.history[0].delivered, false);
    await s.refused("premio_entregue", { periodo: "2026-10-19" }, /empatado/);
    await s.refused("premio_entregue", { periodo: "2026-01-05" }, /Nenhum período fechado em 05\/01\/2026/);
  });
  it("alterar_rotinas: o lote da tela, com o que vier", async () => {
    const s = setup();
    const t = (await s.call("alterar_rotinas", { ids: ["calendar.casa|lixo|20261102", "nao-existe"], quem: "Beto", pontos: 20 })).texto;
    assert.match(t, /^1 cadastro mudado\. Não deu em 1: nao-existe: /);
    const k = parseKind(s.calls[0][3].description);
    assert.deepEqual([k.who, k.points], ["Beto", 20]);
    await s.refused("alterar_rotinas", { ids: ["calendar.casa|lixo|20261102"] }, /Mande o que mudar/);
    await s.refused("alterar_rotinas", { ids: [] }, /ids/);
  });
});

describe("o Extrato e os deméritos pelo CorrerIA (1.119.0)", () => {
  it("mudar_extrato: tira uma linha ou passa os pontos para outra pessoa, pelo id do extrato", async () => {
    const s = setup();
    await s.call("dar_pontos", { quem: "Beto", pontos: 15, motivo: "Lavou o carro" });
    const row = JSON.parse((await s.call("placar")).texto).extrato[0];
    assert.ok(row.id, "a linha que vale tem o id");
    assert.equal((await s.call("mudar_extrato", { id: row.id, acao: "trocar", quem: "beto" })).texto, "Lavou o carro já é de Beto.");
    assert.equal((await s.call("mudar_extrato", { id: row.id, acao: "trocar", quem: "ana" })).texto, "Lavou o carro (+15) passou de Beto para Ana.");
    assert.deepEqual(JSON.parse((await s.call("placar")).texto).pontos, { Ana: 15, Beto: 0 });
    assert.equal((await s.call("mudar_extrato", { id: row.id, acao: "tirar" })).texto, "Tirado do placar: Lavou o carro (Ana, +15).");
    assert.deepEqual(JSON.parse((await s.call("placar")).texto).pontos, { Ana: 0, Beto: 0 });
    await s.refused("mudar_extrato", { id: row.id, acao: "tirar" }, /não está mais no placar/);
    await s.call("dar_pontos", { quem: "Beto", pontos: 5, motivo: "x" });
    const id = JSON.parse((await s.call("placar")).texto).extrato[0].id;
    await s.refused("mudar_extrato", { id, acao: "trocar", quem: "Carla" }, /Carla não está no placar/);
    await s.refused("mudar_extrato", { id, acao: "somar" }, /tirar, devolver ou trocar/);
    await setup({ app: { score: { enabled: false, participants: [] } } }).refused("mudar_extrato", { id: "x", acao: "tirar" }, /placar está desligado/);
  });
  it("demeritos: novo, mudar e apagar, com o que vale", async () => {
    const s = setup();
    assert.equal((await s.call("demeritos", { acao: "novo", nome: "Louça na pia", pontos: 3 })).texto, "Demérito criado: Louça na pia (3 pontos).");
    assert.deepEqual(s.store.data.app.demerits.map((d) => [d.title, d.points]), [["Toalha molhada", 5], ["Louça na pia", 3]]);
    assert.equal((await s.call("demeritos", { acao: "mudar", nome: "louca na pia", novo_nome: "Louça suja", pontos: 4 })).texto, "Demérito mudado: Louça suja (4 pontos).");
    assert.equal((await s.call("demeritos", { acao: "mudar", nome: "Louça suja", pontos: 1 })).texto, "Demérito mudado: Louça suja (1 ponto).");
    assert.match((await s.call("demeritos", { acao: "apagar", nome: "Louça suja" })).texto, /^Demérito apagado: Louça suja\./);
    assert.deepEqual(s.store.data.app.demerits.map((d) => d.title), ["Toalha molhada"]);
    await s.refused("demeritos", { acao: "novo", nome: "Toalha molhada", pontos: 2 }, /Já existe/);
    await s.refused("demeritos", { acao: "novo", nome: "Outro" }, /Faltam os pontos/);
    await s.refused("demeritos", { acao: "novo", nome: "Outro", pontos: 0 }, /de 1 para cima/);
    await s.refused("demeritos", { acao: "mudar", nome: "Nada", pontos: 2 }, /não encontrado: Nada\. Os deméritos: Toalha molhada/);
    await s.refused("demeritos", { acao: "mudar", nome: "Toalha molhada" }, /Diga o que muda/);
    await s.refused("demeritos", { acao: "x", nome: "Toalha molhada" }, /novo, mudar ou apagar/);
    await s.refused("demeritos", { acao: "novo", nome: " " }, /Falta o nome/);
  });
});

describe("os calendários pelo CorrerIA (1.120.0)", () => {
  it("calendarios: como o app os vê, com o de cada pessoa", async () => {
    const s = setup();
    const r = JSON.parse((await s.call("calendarios")).texto);
    const by = Object.fromEntries(r.calendarios.map((c) => [c.id, c]));
    assert.deepEqual(by["calendar.pessoal"], { id: "calendar.pessoal", nome: "Pessoal da Ana", aceita_novos: true, de_quem: "Ana" });
    assert.equal(by["calendar.escondido"].oculto, true);
    assert.equal(by["calendar.fora"].fora_do_ar, true);
    assert.equal(by["calendar.feriados"].aceita_novos, false);
    assert.equal(r.padrao, "calendar.casa");
  });
  it("mudar_calendario: oculto, nome, cor e de quem é", async () => {
    const s = setup();
    assert.equal((await s.call("mudar_calendario", { calendario: "feriados", oculto: true, cor: "verde" })).texto, "Feriados: oculto, cor verde.");
    assert.deepEqual(s.store.data.calendars["calendar.feriados"], { color: "verde", hidden: true });
    assert.equal((await s.call("mudar_calendario", { calendario: "calendar.feriados", oculto: false, nome: "Feriados do Brasil" })).texto, "Feriados do Brasil: à vista, nome Feriados do Brasil.");
    assert.equal((await s.call("mudar_calendario", { calendario: "Feriados do Brasil", nome: "" })).texto, "Feriados do Brasil: o nome do Home Assistant.");
    assert.equal((await s.call("mudar_calendario", { calendario: "casa", de_quem: "ana" })).texto, "Casa: é o calendário de Ana.");
    assert.equal(s.store.data.app.people.Ana.cal, "calendar.casa");
    assert.equal(JSON.parse((await s.call("calendarios")).texto).calendarios.find((c) => c.id === "calendar.casa").de_quem, "Ana");
    assert.equal((await s.call("mudar_calendario", { calendario: "casa", de_quem: "ninguém" })).texto, "Casa: não é mais o calendário de Ana.");
    assert.equal(s.store.data.app.people.Ana.cal, false);
    await s.refused("mudar_calendario", { calendario: "casa", de_quem: "ninguém" }, /já não é o calendário de ninguém/);
    await s.refused("mudar_calendario", { calendario: "nada" }, /Calendário não encontrado/);
    await s.refused("mudar_calendario", { calendario: "casa" }, /Diga o que muda/);
    await s.refused("mudar_calendario", { calendario: "casa", cor: "bege" }, /cor: vermelho/);
    await s.refused("mudar_calendario", { calendario: "casa", de_quem: "Carla" }, /Pessoa não encontrada/);
    await s.refused("mudar_calendario", { calendario: "feriados", de_quem: "Ana" }, /não aceita compromissos novos/);
    await s.refused("mudar_calendario", { calendario: "a", oculto: true }, /Mais de um calendário/);
  });
});

// A auditoria da tela contra as ferramentas: as opções, o placar, os avisos, as pessoas, o ResolvIA e o backup
describe("1.123.0: what only the screen did", () => {
  const fakeAll = (s) => {
    const items = [
      { uid: "t1", summary: "Regar as plantas", status: "needs_action" },
      { uid: "t2", summary: "Lavar o carro", status: "needs_action", description: "com cera" },
      { uid: "t3", summary: "Já feita", status: "completed" },
    ];
    s.home.todos = {
      states: new Map([["todo.casa", { state: "2", attributes: { friendly_name: "Casa", supported_features: 2 } }], ["todo.mercado", { state: "0", attributes: { friendly_name: "Mercado", supported_features: 2 } }]]),
      items: new Map([["todo.casa", items], ["todo.mercado", []]]),
      app: () => ({ repete: { "todo.casa": { t1: 3 } } }),
      pointsOf: () => 2,
      setDone: async () => {},
      refresh: () => {},
      index: () => ({ lists: [], items: [] }),
    };
  };
  it("1.230.0: o Criar backup sozinho", async () => {
    const s = setup();
    fakeAll(s);
    assert.equal((await s.call("mudar_opcoes", { backup_sozinho: false })).texto, "Opções mudadas: backup sozinho desligado.");
    assert.equal(s.store.data.app.backup_auto, false);
    assert.equal((await s.read("opcoes")).opcoes.backup_sozinho, false);
    assert.equal((await s.call("mudar_opcoes", { backup_sozinho: true })).texto, "Opções mudadas: backup sozinho ligado (um por semana).");
    assert.equal(s.store.data.app.backup_auto, undefined);
    assert.match((await s.call("mudar_opcoes", { backup_guardar: 0, versoes_guardar: 12 })).texto, /na pasta share: Todos; .*: 12 versões/);
    assert.deepEqual([s.store.data.app.backup_guardar, s.store.data.app.versoes_guardar, (await s.read("opcoes")).opcoes.backup_dias], [0, 12, 7]);
    s.store.setApp({ backup_livre: 10 });
    assert.equal(s.store.data.app.backup_livre, undefined, "fora da faixa, vale o de início");
  });
  it("1.232.0 (CR-R49): a noite no Agora liga e desliga pelo google_health; o sono de ninguém sai nas ferramentas", async () => {
    const s = setup();
    assert.equal(JSON.parse((await s.call("opcoes")).texto).integracoes.google_health, false);
    assert.equal((await s.call("mudar_opcoes", { google_health: true })).texto, "Opções mudadas: a noite de cada pessoa aparece no Agora.");
    assert.equal(s.store.data.app.sono_on, true);
    s.home.noites = { index: () => ({ ligado: true, noites: [{ quem: "Ana", dormiu: 432 }] }) };
    s.home.rebuild();
    assert.equal(s.home.index.sono.noites[0].dormiu, 432, "a tela tem");
    for (const name of ["resumo", "agora", "cadastros", "opcoes"]) assert.doesNotMatch((await s.call(name)).texto, /432|dormiu/i, name);
    assert.equal((await s.call("mudar_opcoes", { google_health: false })).texto, "Opções mudadas: sem a noite de cada pessoa no Agora.");
    assert.ok(!s.store.data.app.sono_on);
  });
  it("sensor_de_saude: a escolha pelo id ou pelo nome, sem dizer o número de ninguém", async () => {
    const s = setup();
    const options = { peso: [{ id: "sensor.balanca", nome: "Balança do banheiro", onde: "", agora: "62,4 kg" }], temperatura: [], dormiu: [{ id: "sensor.pulseira", nome: "Pulseira", onde: "", agora: "440 min" }] };
    s.home.medidas.sensoresPara = async () => ({ opcoes: options, sugestoes: {} });
    assert.equal((await s.call("mudar_opcoes", { sensor_de_saude: { pessoa: "ana", campo: "peso", sensor: "balança do banheiro" } })).texto, "Opções mudadas: Peso de Ana: Balança do banheiro.");
    await s.call("mudar_opcoes", { sensor_de_saude: { pessoa: "Ana", campo: "dormiu", sensor: "sensor.pulseira" } });
    assert.deepEqual([s.store.data.app.medidas.sensores, s.store.data.app.sono_sensores], [{ Ana: { peso: "sensor.balanca" } }, { Ana: { dormiu: "sensor.pulseira" } }]);
    const r = await s.call("opcoes");
    assert.deepEqual(JSON.parse(r.texto).opcoes.sensores_de_saude, { medidas: { Ana: { peso: "sensor.balanca" } }, sono: { Ana: { dormiu: "sensor.pulseira" } } });
    await assert.rejects(s.call("mudar_opcoes", { sensor_de_saude: { pessoa: "Ana", campo: "peso", sensor: "sensor.geladeira" } }), (e) => /não serve para Peso\. Servem: Balança do banheiro \(sensor\.balanca\)/.test(e.message) && !/62,4/.test(e.message));
    await assert.rejects(s.call("mudar_opcoes", { sensor_de_saude: { pessoa: "Ana", campo: "temperatura", sensor: "x" } }), /Nenhum sensor da casa serve para Temperatura/);
    await assert.rejects(s.call("mudar_opcoes", { sensor_de_saude: { pessoa: "Ana", campo: "altura", sensor: "x" } }), /campo desconhecido/);
    assert.match((await s.call("mudar_opcoes", { sensor_de_saude: { pessoa: "Ana", campo: "peso", sensor: "nenhum" } })).texto, /Peso de Ana: nenhum sensor/);
    assert.deepEqual(s.store.data.app.medidas.sensores, { Ana: {} });
  });

  it("opcoes e mudar_opcoes", async () => {
    const s = setup();
    fakeAll(s);
    let r = await s.read("opcoes");
    assert.deepEqual(r.opcoes, { semana_comeca: "segunda", local_e_notas: true, achar_horario_livre: false, mandar_para_fora: false, contar_os_dias: false, remedios_da_viagem: false, carro_pelos_quilometros: false, esconder_o_que_passou: false, tarefas_sem_prazo: false, tarefas_fora_do_calendario: false, listas_de_fora: [], esconder_contas: false, marcar_por_outros: false, placar_na_tela_cheia: true, calendario_padrao: null, sensores: false, sensores_de_saude: {}, feriados: true, backup_sozinho: true, backup_dias: 7, backup_guardar: 10, backup_livre: 2000, versoes_guardar: 3, uso_ia_dias: 120, apagados_dias: 30, historico_dias: 0, falar_minutos: 2, dia_da_diarista: false, vacinas: false, medidas: false, partes_do_dia: { manha: "05:00", tarde: "12:00", noite: "18:00" }, nao_avisar_entre: "22:00-07:00", documentos: false, preparar_compromissos: false, como_se_faz: false });
    assert.deepEqual(r.recompensas, { ligado: true, participantes: ["Ana", "Beto"], periodo: "semana", avisar_resultado: true, pontuar_a_mao: false, lembrete: "nao", lembrete_para: "todos", mesada: false });
    assert.deepEqual(r.avisos, { remedios: true, atraso_minutos: 30, adiar_minutos: 15, quem_cuida: [], agenda: false, chuva: false, chuva_hora: "18:00", tempestade: "nao", defesa_civil: "nao", leitura_minutos: 30 });
    assert.deepEqual(r.pessoas, [{ nome: "Ana" }]);
    const t = (await s.call("mudar_opcoes", { semana_comeca: "domingo", local_e_notas: true, placar_na_tela_cheia: false, listas_de_fora: ["mercado"], calendario_padrao: "casa", resolvia: true, marcar_por_outros: true })).texto;
    assert.equal(t, "Opções mudadas: a semana começa no domingo; Local e observações nos compromissos; o Feito pergunta quem fez; o placar sai da Tela cheia; integração com o ResolvIA ligada; de fora da agenda: Mercado; calendário padrão: Casa.");
    const app = s.store.data.app;
    assert.deepEqual([app.week_start, app.event_details, app.placar_cheia, app.todo_hidden, app.default_calendar, app.resolvia_on, app.who_pick], [0, true, false, ["todo.mercado"], "calendar.casa", true, true]);
    r = await s.read("opcoes");
    assert.deepEqual([r.opcoes.semana_comeca, r.opcoes.listas_de_fora, r.opcoes.calendario_padrao, r.integracoes.resolvia], ["domingo", ["Mercado"], "Casa", true]);
    assert.match((await s.call("mudar_opcoes", { listas_de_fora: [], calendario_padrao: "nenhum", placar_na_tela_cheia: true })).texto, /o placar aparece na Tela cheia; todas as listas do ResolvIA entram na agenda; sem calendário padrão\./);
    assert.deepEqual([s.store.data.app.todo_hidden, s.store.data.app.default_calendar, s.store.data.app.placar_cheia], [undefined, undefined, undefined]);
    await s.refused("mudar_opcoes", {}, /Nada a mudar/);
    await s.refused("mudar_opcoes", { semana_comeca: "terça" }, /domingo ou segunda/);
    await s.refused("mudar_opcoes", { sensores: "sim" }, /sensores: true ou false/);
    await s.refused("mudar_opcoes", { listas_de_fora: ["Nada"] }, /lista não encontrada: Nada\. As listas do ResolvIA: Casa \(todo\.casa\), Mercado/);
    await s.refused("mudar_opcoes", { listas_de_fora: "Casa" }, /a lista dos nomes/);
    await s.refused("mudar_opcoes", { calendario_padrao: "feriados" }, /não aceita compromissos novos/);
  });
  it("as opções gravam pelo caminho da tela (o setApp do servidor)", async () => {
    const s = setup();
    const seenItems = [];
    s.f.setApp = (p) => (seenItems.push(p), s.store.setApp(p));
    await s.call("mudar_opcoes", { sensores: true });
    await s.call("avisos", { remedios: false });
    assert.deepEqual(seenItems.map((p) => Object.keys(p)), [["sensors_on"], ["alerts"]]);
  });
  it("pessoas, recompensas e avisos", async () => {
    const s = setup();
    assert.equal((await s.call("pessoas", { acao: "nova", nome: " Beto " })).texto, "Pessoa adicionada: Beto.");
    assert.equal((await s.call("pessoas", { acao: "nova", nome: "Mimi", pet: true, cuida: "ana" })).texto, "Pet adicionado: Mimi (os avisos vão para Ana).");
    assert.deepEqual(s.store.data.app.people, { Beto: {}, Mimi: { pet: true, care: "Ana" } });
    assert.equal((await s.call("pessoas", { acao: "mudar", nome: "mimi", cuida: "Beto" })).texto, "Mimi: os avisos vão para Beto.");
    // O que ela não pode comer
    assert.equal((await s.call("pessoas", { acao: "mudar", nome: "Beto", alergias: ["gluten", "leite"], alergia_outra: "kiwi" })).texto, "Beto: não pode comer: Leite, Glúten, kiwi.");
    assert.equal((await s.call("pessoas", { acao: "mudar", nome: "Beto", alergias: ["leite"] })).texto, "Beto: não pode comer: Leite, kiwi.", "a Outra fica como está");
    assert.match((await s.call("opcoes", {})).texto, /"nao_pode_comer":\s*\[\s*"Leite",\s*"kiwi"\s*\]/);
    assert.equal((await s.call("pessoas", { acao: "mudar", nome: "Beto", alergias: [], alergia_outra: "" })).texto, "Beto: sem alergia marcada.");
    await s.refused("pessoas", { acao: "mudar", nome: "Mimi", alergias: ["leite"] }, /só das pessoas/);
    await s.refused("pessoas", { acao: "mudar", nome: "Beto", alergias: "leite" }, /uma lista/);
    assert.equal((await s.call("pessoas", { acao: "mudar", nome: "Mimi", cuida: "" })).texto, "Mimi: sem alguém escolhido para os avisos.");
    await s.refused("pessoas", { acao: "nova", nome: "ana" }, /Já existe Ana/);
    await s.refused("pessoas", { acao: "mudar", nome: "Ana", pet: true }, /pessoa do Home Assistant: não vira pet/);
    await s.refused("pessoas", { acao: "mudar", nome: "Beto", cuida: "Beto" }, /Quem cuida é outra pessoa/);
    await s.refused("pessoas", { acao: "mudar", nome: "Beto", cuida: "Mimi" }, /não é uma pessoa da casa/);
    await s.refused("pessoas", { acao: "mudar", nome: "Beto" }, /Diga o que muda/);
    await s.refused("pessoas", { acao: "apagar", nome: "Ana" }, /só sai por lá/);
    // Com cor, ou com quem cuida dela, ela continua sendo do Home Assistant (dizia «Tirado» e só perdia a cor)
    s.store.setApp({ people: { ...s.store.data.app.people, Ana: { cor: "azul", care: "Beto" } } });
    await s.refused("pessoas", { acao: "apagar", nome: "ana" }, /Ana é uma pessoa do Home Assistant: só sai por lá/);
    await s.refused("pessoas", { acao: "mudar", nome: "Ana", pet: true }, /pessoa do Home Assistant: não vira pet/);
    assert.deepEqual(s.store.data.app.people.Ana, { cor: "azul", care: "Beto" });
    await s.refused("pessoas", { acao: "apagar", nome: "Caio" }, /não está na lista\. Pessoas e pets: Ana, Beto, Mimi/);
    await s.refused("pessoas", { acao: "outra", nome: "Beto" }, /nova, mudar ou apagar/);
    await s.refused("pessoas", { acao: "nova", nome: " " }, /Falta o nome/);
    await s.refused("pessoas", { acao: "nova", nome: "Rex", pet: "sim" }, /pet: true ou false/);

    let t = (await s.call("recompensas", { periodo: "mes", lembrete: "20:00", lembrete_para: ["beto"], pontuar_a_mao: true, avisar_resultado: false })).texto;
    assert.equal(t, "Recompensas: período: o mês; o resultado não vai para os celulares; dá para pontuar à mão em Recompensas; lembrete do placar às 20:00; o lembrete vai para Beto.");
    assert.deepEqual(s.store.data.app.score, { enabled: true, participants: ["Ana", "Beto"], period: "mes", anchor: null, notify: false, manual: true, remind: "20:00", remind_to: ["Beto"] });
    t = (await s.call("recompensas", { participantes: ["Ana"], lembrete: "não" })).texto;
    assert.equal(t, "Recompensas: participam Ana; sem lembrete do placar.");
    assert.deepEqual([s.store.data.app.score.participants, s.store.data.app.score.remind, s.store.data.app.score.remind_to], [["Ana"], null, []]);
    await s.refused("recompensas", {}, /Nada a mudar/);
    await s.refused("recompensas", { participantes: ["Mimi"] }, /não é uma pessoa da casa/);
    await s.refused("recompensas", { participantes: [] }, /diga quem participa/);
    await s.refused("recompensas", { lembrete_para: ["Beto"] }, /Beto não participa do placar\. Participam: Ana\./);
    await s.refused("recompensas", { lembrete: "8 da noite" }, /HH:MM, ou nao/);
    await s.refused("recompensas", { periodo: "ano" }, /semana, quinzena, mes ou outro/);
    // O Outro do O placar fecha: conta do começo do período de agora, para os pontos dele ficarem
    s.store.data.score.current = { key: "2026-10-26", start: "2026-10-26", end: "2026-11-02" };
    t = (await s.call("recompensas", { cada: 10 })).texto;
    assert.equal(t, "Recompensas: período: a cada 10 dias.");
    assert.deepEqual([s.store.data.app.score.period, s.store.data.app.score.every, s.store.data.app.score.anchor], ["outro", { n: 10, unit: "dias" }, "2026-10-26"]);
    let op = await s.read("opcoes");
    assert.deepEqual([op.recompensas.periodo, op.recompensas.cada], ["outro", "10 dias"]);
    assert.equal((await s.call("recompensas", { periodo: "outro", cada: 3, unidade: "semanas" })).texto, "Recompensas: período: a cada 3 semanas.");
    assert.equal((await s.call("recompensas", { cada: 2 })).texto, "Recompensas: período: a cada 2 dias.", "sem a unidade: dias");
    assert.equal((await s.call("recompensas", { cada: 2, unidade: "meses" })).texto, "Recompensas: período: a cada 2 meses.");
    assert.equal((await s.call("recompensas", { unidade: "semanas" })).texto, "Recompensas: período: a cada 2 semanas.", "só a unidade: o número de agora");
    assert.equal((await s.call("recompensas", { periodo: "outro" })).texto, "Recompensas: período: a cada 2 semanas.", "só o outro: o de agora");
    assert.equal((await s.call("recompensas", { cada: 1, unidade: "anos" })).texto, "Recompensas: período: a cada 1 ano.");
    for (const each of [0, 400, 1.5]) await s.refused("recompensas", { periodo: "outro", cada: each }, /periodo outro: mande cada \(1 a 365 dias, 1 a 52 semanas, 1 a 24 meses ou 1 a 2 anos\) e a unidade/);
    await s.refused("recompensas", { periodo: "mes", cada: 2 }, /cada e unidade são do periodo outro\./);
    await s.call("recompensas", { periodo: "mes" });
    assert.deepEqual([s.store.data.app.score.period, "every" in s.store.data.app.score], ["mes", false]);
    op = await s.read("opcoes");
    assert.equal("cada" in op.recompensas, false);
    await s.refused("recompensas", { periodo: "outro" }, /periodo outro: mande cada/);
    await s.refused("recompensas", { ligado: "sim" }, /ligado: true ou false/);
    assert.equal((await s.call("recompensas", { ligado: false, participantes: [] })).texto, "Recompensas: ninguém participa; placar desligado.");

    t = (await s.call("avisos", { remedios: false, atraso_minutos: 60, quem_cuida: ["Ana", "beto", "ana"] })).texto;
    assert.equal(t, "Avisos: os remédios não avisam no celular; quem cuida é avisado com 60 minutos de atraso; quem cuida: Ana, Beto.");
    assert.deepEqual(s.store.data.app.alerts, { meds: false, late: 60, caregivers: ["Ana", "Beto"] });
    assert.equal((await s.call("avisos", { atraso_minutos: 0, quem_cuida: [] })).texto, "Avisos: quem cuida não é avisado do atraso; ninguém cuida.");
    await s.refused("avisos", {}, /Nada a mudar/);
    // Qualquer número de minutos, até 12 horas (o Outro da tela)
    assert.equal((await s.call("avisos", { atraso_minutos: 10 })).texto, "Avisos: quem cuida é avisado com 10 minutos de atraso.");
    assert.equal(s.store.data.app.alerts.late, 10);
    for (const n of [1441, -1, 7.5, "logo"]) await s.refused("avisos", { atraso_minutos: n }, /atraso_minutos: de 0 \(não avisa\) a 1440 \(um dia\)/);
    await s.refused("avisos", { remedios: 1 }, /true ou false/);
    await s.refused("avisos", { quem_cuida: "Ana" }, /a lista das pessoas/);
    assert.equal((await s.call("pessoas", { acao: "apagar", nome: "Beto" })).texto, "Tirado de Pessoas e pets: Beto. O que já foi marcado continua.");
  });
  it("levar_para_resolvia e trazer_tarefas", async () => {
    const s = setup();
    fakeAll(s);
    await s.refused("levar_para_resolvia", { rotinas: "Casa" }, /integração com o ResolvIA está desligada/);
    await s.refused("trazer_tarefas", { lista: "Casa" }, /integração com o ResolvIA está desligada/);
    s.store.setApp({ resolvia_on: true });
    assert.equal((await s.call("levar_para_resolvia", { manutencoes: "casa", rotinas: "todo.mercado" })).texto, "Levar para o ResolvIA: as manutenções vão para Casa; as rotinas vão para Mercado.");
    assert.deepEqual(s.store.data.app.mirror, { maint_list: "todo.casa", routine_list: "todo.mercado" });
    assert.equal((await s.call("levar_para_resolvia", { rotinas: "nenhuma" })).texto, "Levar para o ResolvIA: as rotinas não vão mais para o ResolvIA.");
    assert.deepEqual(s.store.data.app.mirror, { maint_list: "todo.casa", routine_list: null });
    await s.refused("levar_para_resolvia", {}, /Mande manutencoes/);
    await s.refused("levar_para_resolvia", { rotinas: "Nada" }, /rotinas: lista não encontrada/);

    await s.refused("trazer_tarefas", { lista: "Mercado", tarefas: ["todas"] }, /não tem tarefa para trazer/);
    await s.refused("trazer_tarefas", { lista: "Casa" }, /Diga as tarefas \(ou \["todas"\]\)\. Em Casa: Regar as plantas \(a cada 3 dias\); Lavar o carro\./);
    await s.refused("trazer_tarefas", { lista: "Casa", tarefas: ["Passear"] }, /Tarefa não encontrada em Casa: passear/);
    await s.refused("trazer_tarefas", { lista: "Casa", tarefas: ["regar"] }, /Diga o calendario onde criar/);
    const before = s.ha.sent.length;
    const t = (await s.call("trazer_tarefas", { lista: "Casa", tarefas: ["regar"], calendario: "casa", tirar_da_lista: false })).texto;
    assert.equal(t, "1 rotina criada em Casa, de Casa (as tarefas continuam na lista): Regar as plantas.");
    const created = s.ha.sent.slice(before).filter((m) => m.type === "calendar/event/create");
    assert.deepEqual(created.map((m) => [m.entity_id, m.event.summary]), [["calendar.casa", "Regar as plantas"]]);
    assert.match(created[0].event.description, /3/);
  });
  it("mudar_extrato devolver e fazer_backup", async () => {
    const s = setup();
    await s.call("dar_pontos", { quem: "Ana", pontos: 4, motivo: "Lavou o carro" });
    const id = (await s.read("placar")).extrato[0].id;
    await s.call("mudar_extrato", { id, acao: "tirar" });
    assert.equal(s.store.pointsByKey(id), null);
    assert.equal((await s.call("mudar_extrato", { id, acao: "devolver" })).texto, "De volta no placar: Lavou o carro (Ana, +4).");
    assert.ok(s.store.pointsByKey(id));
    await s.refused("mudar_extrato", { id, acao: "devolver" }, /Não dá mais para desfazer/);
    await s.refused("fazer_backup", {}, /não está disponível/);
    s.f.backup = async () => ({ folder: "share/cronologia", name: "cronologia-2026.zip" });
    assert.equal((await s.call("fazer_backup")).texto, "Backup salvo em share/cronologia/cronologia-2026.zip.");
    // O calendário que não respondeu
    for (const [outside, end] of [[["Casa"], "Sem os compromissos de Casa, que não respondeu: tente de novo mais tarde."], [["Casa", "Escola"], "Sem os compromissos de Casa, Escola, que não responderam: tente de novo mais tarde."]]) {
      s.f.backup = async () => ({ folder: "share/cronologia", name: "cronologia-2026.zip", fora: outside });
      assert.equal((await s.call("fazer_backup")).texto, `Backup salvo em share/cronologia/cronologia-2026.zip. ${end}`);
    }
  });
});

describe("1.126.0: agora, for the Agora of the CorrerIA", () => {
  it("agora: as vacinas atrasadas e os documentos vencidos só para quem pede, no meio dos atrasados", async () => {
    const { store, f, read } = setup();
    assert.ok(!f.enabled().familia);
    store.setApp({ vacinas: { on: true }, documentos: { on: true }, people: { ...store.data.app.people, Ana: { docs: [{ id: "dana1", t: "passaporte", vence: "2020-01-05" }] } } });
    assert.ok(f.enabled().familia);
    const has = (r) => r.linhas.filter((l) => ["vacina", "documento"].includes(l.tipo));
    const [before, asked] = [await read("agora"), await read("agora", { familia: true })];
    assert.deepEqual(has(before), [], "um CorrerIA de antes não pede, e a visita dele não vê");
    assert.deepEqual(has(asked), [{ texto: "Passaporte", detalhe: "venceu em 05/01/2020 · Ana", tom: "atrasado", tipo: "documento" }]);
    assert.equal(asked.total, before.total + 1);
    const late = asked.linhas.map((l) => l.tom === "atrasado");
    assert.ok(late.indexOf(true) <= late.lastIndexOf(true) && !late.slice(0, late.lastIndexOf(true)).includes(false), "os atrasados vêm na frente");
  });
  it("the late first, then what is due now, then the rest of today; and the placar", async () => {
    const { read, f } = setup();
    assert.ok(TOOLS.some((x) => x.nome === "agora" && !x.grava));
    const r = await read("agora");
    assert.deepEqual(r.linhas.slice(0, 2), [
      { texto: "Vitamina D", detalhe: "atrasado 6 h · Beto", tom: "atrasado", tipo: "remedio" },
      { texto: "Trocar o filtro", detalhe: "vencida há 3 dias", tom: "atrasado", tipo: "manutencao" },
    ]);
    const texts = r.linhas.map((l) => l.texto);
    assert.ok(texts.includes("Pilates") && texts.includes("Tirar o lixo"), texts.join(", "));
    assert.ok(!texts.includes("Natação") && !texts.includes("Dentista") && !texts.includes("Internet"), "what ended, tomorrow and a bill not due today stay out");
    assert.deepEqual(r.linhas.find((l) => l.texto === "Pilates"), { texto: "Pilates", detalhe: "às 18:00", tipo: "evento" });
    assert.equal(r.linhas.find((l) => l.texto === "Tirar o lixo").tipo, "rotina", "1.127.0: what each line is, for the icon");
    assert.equal(r.linhas.find((l) => l.texto === "Tirar o lixo").detalhe, "rotina · Ana");
    assert.ok(texts.indexOf("Pilates") < texts.indexOf("Tirar o lixo"), "the appointments before the routines of the day");
    assert.equal(r.total, r.linhas.length);
    assert.deepEqual(Object.keys(r.placar.pontos), ["Ana", "Beto"]);
    assert.equal(r.placar.lider, "ninguém pontuou");
    // a bill due today and the medicine of the hour
    mock.timers.setTime(at(2026, 11, 4, 8, 5).getTime());
    const h = await read("agora");
    assert.deepEqual(h.linhas.find((l) => l.texto === "Internet"), { texto: "Internet", detalhe: "vence hoje · R$ 119,90", tom: "hoje", tipo: "conta" });
    mock.timers.setTime(at(2026, 11, 2, 8, 5).getTime());
    assert.deepEqual((await read("agora")).linhas.find((l) => l.texto === "Vitamina D"), { texto: "Vitamina D", detalhe: "agora · Beto", tom: "hoje", tipo: "remedio" });
    mock.timers.setTime(at(2026, 11, 2, 7, 30).getTime());
    const early = (await read("agora")).linhas;
    assert.deepEqual(early.find((l) => l.texto === "Vitamina D"), { texto: "Vitamina D", detalhe: "às 08:00 · Beto", tipo: "remedio" });
    assert.deepEqual(early.find((l) => l.texto === "Natação"), { texto: "Natação", detalhe: "agora, até 08:00", tipo: "evento" });
    // without the placar, no placar
    f.store.setApp({ score: { enabled: false } });
    assert.equal((await read("agora")).placar, undefined);
  });

  it("os avisos de perigo do tempo vêm antes de tudo, no agora e no resumo", async () => {
    const { read, f, home } = setup();
    const storm = { id: "9", evento: "Tempestade", grau: 2, inicio: at(2026, 11, 2, 10, 0).getTime(), fim: at(2026, 11, 2, 18, 0).getTime(), texto: "Chuva forte e vento.", regioes: ["Norte Goiano"] };
    home.tempo.avisos = [storm, { ...storm, id: "10", evento: "Baixa umidade", grau: 1 }];
    home.tempo.alertas = { ibge: "5208707", lista: [{ ...storm, id: "d1", evento: "Vendaval", fonte: "defesa", quem: "Defesa Civil de Exemplo", inicio: at(2026, 11, 3, 9, 0).getTime(), fim: at(2026, 11, 3, 12, 0).getTime(), texto: "" }] };
    // desligados: a casa não escolheu a região, e nada muda para quem lê
    assert.equal((await read("resumo")).avisos_de_perigo, undefined);
    assert.ok(!(await read("agora")).linhas.some((l) => l.tipo === "aviso"));
    f.store.setApp({ inmet: "Norte Goiano", defesa: { ibge: "5208707", nome: "Goiânia" } });
    const now = await read("agora");
    assert.deepEqual(now.linhas.slice(0, 3), [
      { texto: "Tempestade: perigo", detalhe: "até hoje às 18:00", tom: "atrasado", tipo: "aviso" },
      { texto: "Vendaval: alerta da Defesa Civil", detalhe: "amanhã, das 09:00 às 12:00", tipo: "aviso" },
      { texto: "Vitamina D", detalhe: "atrasado 6 h · Beto", tom: "atrasado", tipo: "remedio" },
    ], "o perigo potencial fica de fora, como na tela");
    assert.equal(now.total, now.linhas.length);
    assert.deepEqual((await read("resumo")).avisos_de_perigo, [
      { aviso: "Tempestade: perigo", quando: "Até hoje às 18:00", texto: "Chuva forte e vento.", fonte: "INMET" },
      { aviso: "Vendaval: alerta da Defesa Civil", quando: "Amanhã, das 09:00 às 12:00", fonte: "Defesa Civil de Exemplo" },
    ]);
    // acabou: some sozinho
    mock.timers.setTime(at(2026, 11, 3, 12, 30).getTime());
    assert.equal((await read("resumo")).avisos_de_perigo, undefined);
  });
});


// Os casos de cada ferramenta das opções, um a um: o que ela muda e o que diz quando o pedido não vale.
describe("the edges of the tools of the options (what each one says)", () => {
  const folks = (n) => Object.fromEntries(Array.from({ length: n }, (_, i) => [`Pessoa ${i + 1}`, {}]));
  it("mudar_opcoes: the week from Sunday", async () => {
    const s = setup();
    assert.equal((await s.call("mudar_opcoes", { semana_comeca: "domingo" })).texto, "Opções mudadas: a semana começa no domingo.");
    assert.equal(s.store.data.app.week_start, 0);
  });

  it("recompensas: the people as a list, as many as the house has; the reminder for some of them or for all", async () => {
    const s = setup({ app: { people: { ...folks(11), Beto: {}, Carla: {} } } });
    await s.refused("recompensas", { participantes: "Ana" }, /participantes: a lista das pessoas/);
    await s.call("recompensas", { participantes: ["Beto", ...Object.keys(folks(11))] });
    assert.equal(s.store.data.app.score.participants.length, 12);
    await s.call("recompensas", { participantes: ["Ana", "Beto"] });
    await s.refused("recompensas", { lembrete_para: "Ana" }, /lembrete_para: a lista de quem recebe/);
    await s.refused("recompensas", { lembrete_para: ["Carla"] }, /Carla não participa do placar\. Participam: Ana, Beto\./);
    assert.equal((await s.call("recompensas", { lembrete_para: ["Ana"] })).texto, "Recompensas: o lembrete vai para Ana.");
    assert.deepEqual(s.store.data.app.score.remind_to, ["Ana"]);
    assert.equal((await s.call("recompensas", { lembrete_para: [] })).texto, "Recompensas: o lembrete vai para todos.");
    assert.equal(s.store.data.app.score.remind_to, null);
    // quem sai do placar sai também do lembrete
    await s.call("recompensas", { lembrete_para: ["Beto"] });
    assert.equal((await s.call("recompensas", { participantes: ["Ana", "Carla"] })).texto, "Recompensas: participam Ana, Carla.");
    assert.deepEqual(s.store.data.app.score.remind_to, []);
  });

  it("as horas da casa: as partes do dia, a hora e os dias de cada aviso, e o Adiar", async (t) => {
    t.after(() => useDayParts(null));
    const s = setup();
    const said = await s.call("mudar_opcoes", { partes_do_dia: { manha: "10:00", tarde: "14:00" }, vacinas: true, vacinas_hora: "20:00", vacinas_dias_antes: 30, documentos: true, documentos_dias_antes: [0, 180], documentos_hora: "19:00", diarista_hora: "20:30" });
    assert.equal(said.texto, "Opções mudadas: o aviso da diarista sai às 20:30; vacinas: sim; documentos que vencem: sim; a manhã começa às 10:00, a tarde às 14:00 e a noite às 18:00; o aviso das vacinas sai às 20:00; o aviso das vacinas sai 30 dias antes; o aviso dos documentos sai às 19:00; o aviso dos documentos sai 180 dias antes, no dia.");
    const { opcoes: o } = JSON.parse((await s.call("opcoes")).texto);
    assert.deepEqual([o.partes_do_dia, o.vacinas_hora, o.vacinas_dias_antes, o.documentos_hora, o.documentos_dias_antes], [{ manha: "10:00", tarde: "14:00", noite: "18:00" }, "20:00", 30, "19:00", [180, 0]]);
    assert.equal(s.store.data.app.diarista.hora, "20:30");
    await s.refused("mudar_opcoes", { partes_do_dia: { manha: "19:00" } }, /nesta ordem/);
    await s.refused("mudar_opcoes", { vacinas_hora: "8h" }, /vacinas_hora: o horário, HH:MM/);
    await s.refused("mudar_opcoes", { documentos_dias_antes: [] }, /documentos_dias_antes: de 0 a 730/);
    assert.equal((await s.call("avisos", { adiar_minutos: 60, chuva: true, chuva_hora: "20:00" })).texto, "Avisos: o Adiar avisa de novo em 1 hora; a chuva dos compromissos de amanhã avisa na véspera; o aviso da chuva sai às 20:00.");
    assert.deepEqual([s.store.data.app.alerts.snooze, s.store.data.app.chuva_hora], [60, "20:00"]);
    await s.refused("avisos", { adiar_minutos: 0 }, /adiar_minutos: de 1 a 720/);
  });

  it("avisos: the medicines stop warning on the phone", async () => {
    const s = setup();
    assert.equal((await s.call("avisos", { remedios: false })).texto, "Avisos: os remédios não avisam no celular.");
    assert.equal(s.store.data.app.alerts.meds, false);
  });

  it("dois calendários ou dois deméritos que servem para o que foi dito: pergunta qual, em vez de pegar o primeiro", async () => {
    const s = setup({ app: { demerits: [{ id: "cama", title: "Toalha na cama", points: 5 }, { id: "chao", title: "Toalha no chão", points: 3 }] } });
    s.store.setCalendar("calendar.familia", { name: "Agenda da Ana" });
    s.store.setCalendar("calendar.pessoal", { name: "Agenda do Beto" });
    await s.refused("criar_compromisso", { titulo: "Dentista", data: "2026-11-10", calendario: "agenda" }, /Mais de um calendário com esse nome: Agenda da Ana \(calendar\.familia\), Agenda do Beto \(calendar\.pessoal\)\. Mande o id\./);
    assert.match((await s.call("criar_compromisso", { titulo: "Dentista", data: "2026-11-10", calendario: "agenda do beto" })).texto, /Agenda do Beto/);
    await s.refused("dar_pontos", { quem: "Beto", demerito: "toalha" }, /Mais de um demérito com esse nome: Toalha na cama \(cama\), Toalha no chão \(chao\)/);
    assert.deepEqual(s.store.data.score.entries, []);
  });
  it("cadastros: com mais de 300, diz quantos são e dá o resto (paravam no 300 sem dizer)", async () => {
    const s = setup();
    const many = Array.from({ length: 304 }, (_, i) => ({ uid: `r${i}`, summary: `Rotina ${String(i).padStart(3, "0")}`, start: "2026-11-02", end: "2026-11-03", rrule: "FREQ=DAILY", recurrence_id: "20261102", description: "#rotina" }));
    s.home.tracked.get("calendar.casa").events = many;
    const first = JSON.parse((await s.call("cadastros")).texto);
    assert.deepEqual([first.cadastrados.length, first.cadastrados_ao_todo, first.proximo], [300, 304, 301]);
    const rest = JSON.parse((await s.call("cadastros", { a_partir_de: first.proximo })).texto);
    assert.deepEqual(rest.cadastrados.map((x) => x.nome), ["Rotina 300", "Rotina 301", "Rotina 302", "Rotina 303"]);
    assert.equal("proximo" in rest, false);
  });
  it("Selecionar mais de 200 cadastros: o Alterar e o Apagar passam por todos", async () => {
    const s = setup();
    const r = await s.f.lote("apagar", Array.from({ length: 230 }, (_, i) => `calendar.casa|nada${i}|2026-11-02`));
    assert.equal(r.feitos + r.falhas.length, 230);
  });
  it("quem vira pet sai do placar, como na tela", async () => {
    const s = setup({ app: { score: { enabled: true, participants: ["Ana", "Rex"], period: "semana" }, people: { Rex: {} } } });
    assert.equal((await s.call("pessoas", { acao: "mudar", nome: "rex", pet: true })).texto, "Rex: é um pet.");
    assert.deepEqual([s.store.data.app.people.Rex, s.store.data.app.score.participants], [{ pet: true }, ["Ana"]]);
  });
  it("pessoas: up to 40; who is not there; deleting who takes care of a pet; a person of the Home Assistant does not become a pet", async () => {
    const fullScreen = setup({ app: { people: folks(40) } });
    await fullScreen.refused("pessoas", { acao: "nova", nome: "Zeca" }, /Já são 40 pessoas e pets adicionados/);
    const s = setup({ app: { people: { Rex: { pet: true, care: "Bia" }, Bia: {} } } });
    await s.refused("pessoas", { acao: "mudar", nome: "Zeca", pet: true }, /Zeca não está na lista\. Pessoas e pets: .*Rex/);
    assert.equal((await s.call("pessoas", { acao: "apagar", nome: "Bia" })).texto, "Tirado de Pessoas e pets: Bia. O que já foi marcado continua.");
    assert.deepEqual(s.store.data.app.people.Rex, { pet: true }, "the pet has no one chosen for its warnings now");
    await s.refused("pessoas", { acao: "mudar", nome: "Ana", pet: true }, /Ana é uma pessoa do Home Assistant: não vira pet/);
    assert.equal((await s.call("pessoas", { acao: "mudar", nome: "Rex", pet: false })).texto, "Rex: não é um pet.");
    assert.deepEqual(s.store.data.app.people.Rex, {});
  });
});

// O id é o do compromisso certo
describe("1.232.4: o id do compromisso", () => {
  const idOf = (r) => (/ id: (.+)$/.exec(r.texto) || [])[1] || null;
  const CAR = { titulo: "Licenciamento do carro", data: "2027-02-10", calendario: "Casa" };
  const cars = (s, cal = "calendar.casa") => s.evs[cal].filter((e) => e.summary === CAR.titulo).map((e) => e.description || "");

  it("criar com outro igual no mesmo dia: o id é o do novo, e apagar por ele não tira o da pessoa", async () => {
    const s = setup();
    const ofAna = idOf(await s.call("criar_compromisso", { ...CAR, notas: "Levar o documento" }));
    const doEmail = idOf(await s.call("criar_compromisso", CAR));
    assert.match(ofAna, /^calendar\.casa\|novo-1\|/);
    assert.match(doEmail, /^calendar\.casa\|novo-2\|/);
    await s.call("apagar_compromisso", { id: doEmail });
    assert.deepEqual(cars(s), ["Levar o documento"]);
  });
  it("quando não dá para saber qual é o novo, nenhum id: nunca o do outro", async () => {
    const s = setup();
    await s.call("criar_compromisso", CAR);
    const read = s.f.fetchEvents;
    // o calendário demora a mostrar o novo
    const before = await read("calendar.casa", "2027-02-10T00:00:00-03:00", "2027-02-12T00:00:00-03:00");
    s.f.fetchEvents = async () => before;
    assert.match((await s.call("criar_compromisso", CAR)).texto, /O id aparece em cronologia_agenda\.$/);
    // o calendário não respondeu antes de criar: com um só no dia, é ele; com mais de um, não se sabe
    const failOnce = () => {
      let n = 0;
      s.f.fetchEvents = async (...a) => {
        if (!n++) throw new Error("HTTP 500");
        return read(...a);
      };
    };
    failOnce();
    assert.equal(idOf(await s.call("criar_compromisso", CAR)), null);
    failOnce();
    assert.match(idOf(await s.call("criar_compromisso", { ...CAR, titulo: "Renovar a CNH" })), /novo-4\|/);
  });
  it("mudou de dia ou de hora depois: o id de antes leva a ele", async () => {
    const s = setup();
    const inspection = idOf(await s.call("criar_compromisso", { titulo: "Vistoria anual", data: "2027-01-22", calendario: "Casa" }));
    const skill = idOf(await s.call("criar_compromisso", { titulo: "Perícia", data: "2027-01-27", inicio: "10:00", calendario: "Casa" }));
    await s.call("editar_compromisso", { id: inspection, data: "2027-04-25" });
    await s.call("editar_compromisso", { id: skill, inicio: "14:00" });
    assert.match((await s.call("apagar_compromisso", { id: inspection })).texto, /^Apagado: Vistoria anual/);
    assert.match((await s.call("apagar_compromisso", { id: skill })).texto, /^Apagado: Perícia/);
    assert.equal(s.evs["calendar.casa"].some((e) => ["Vistoria anual", "Perícia"].includes(e.summary)), false);
    // o que já saiu, e a vez de uma série que não está mais lá: nada é achado no lugar
    await s.refused("apagar_compromisso", { id: inspection }, /Compromisso não encontrado/);
    await s.refused("apagar_compromisso", { id: "calendar.pessoal|pil|20261109T180000" }, /Compromisso não encontrado/);
    assert.equal(s.evs["calendar.pessoal"].some((e) => e.uid === "pil"), true);
  });
  it("num calendário que só cria e apaga (o do Google), a mudança dá outro uid, e o id de antes segue", async () => {
    const s = setup();
    const id = idOf(await s.call("criar_compromisso", { titulo: "Vistoria anual", data: "2026-11-20", calendario: "Família" }));
    const newItem = idOf(await s.call("editar_compromisso", { id, data: "2026-12-15" }));
    assert.notEqual(newItem.split("|")[1], id.split("|")[1]);
    assert.match((await s.call("apagar_compromisso", { id })).texto, /^Apagado: Vistoria anual/);
    assert.equal(s.evs["calendar.familia"].some((e) => e.summary === "Vistoria anual"), false);
  });
  it("editar para o mesmo título e dia de outro: o id é o do que foi mudado", async () => {
    const s = setup();
    await s.call("criar_compromisso", { ...CAR, notas: "Levar o documento" });
    const other = idOf(await s.call("criar_compromisso", { ...CAR, titulo: "Carro" }));
    assert.match(idOf(await s.call("editar_compromisso", { id: other, titulo: CAR.titulo })), /novo-2\|/);
  });
});

// O agora com cada tipo de linha, um caso de cada, a partir do índice da Agora
describe("1.126.0: agora, each kind of line", () => {
  it("medicines, routines, bills and maintenance in each state; a line without a title; the placar tied, with the prizes of each one", async () => {
    const s = setup();
    const today = "2026-11-02";
    s.f.index = () => ({
      meds: [
        { summary: "Tomado", state: "tomado" },
        { summary: "Pulado", state: "pulado" },
        { summary: "Cálcio", state: "atrasado", late_min: 30, who: "" },
        { summary: "Inositol", state: "atrasado", late_min: 0, who: "Ana" },
        { summary: "Magnésio", state: "agora", who: "" },
        { summary: "Probiótico", state: "depois", time: "", who: "" },
      ],
      routines: [
        { summary: "Feita", done: { by: "Ana" } },
        { summary: "Lavar a louça", yesterday: true, who: "Beto" },
        { summary: "Regar", late: 2, who: "" },
        { summary: "Banheiro", period: "manha", time: "", who: "" },
        { summary: "", time: "", period: "", who: "" },
      ],
      bills: [
        { summary: "Paga", paid: true },
        { summary: "Água", overdue: true, value: null },
        { summary: "Aluguel", due: "2026-11-10", value: 1000 },
      ],
      maint: [
        { summary: "Calhas", state: "vencida", days: -2 },
        { summary: "Filtro", state: "perto", days: 0 },
        { summary: "Caixa", state: "perto", days: 5 },
      ],
    });
    s.f.eventos = async () => ({ lista: [] });
    s.home.scoreIndex = () => ({ current: { label: "esta semana", reward: "", prizes: { Ana: "Sorvete", Beto: "Cinema" } }, rows: [{ name: "Ana", points: 10 }, { name: "Beto", points: 10 }], leader: null });
    const r = await s.read("agora");
    const src = (t) => r.linhas.find((l) => l.texto === t);
    assert.equal(r.total, 11);
    assert.deepEqual(src("Cálcio"), { texto: "Cálcio", detalhe: "atrasado 30 min", tom: "atrasado", tipo: "remedio" });
    assert.equal(src("Inositol").detalhe, "atrasado 1 min · Ana", "late since this minute: 1 min");
    assert.deepEqual(src("Magnésio"), { texto: "Magnésio", detalhe: "agora", tom: "hoje", tipo: "remedio" });
    assert.equal(src("Lavar a louça").detalhe, "de ontem · Beto");
    assert.equal(src("Regar").detalhe, "atrasada 2 dias");
    assert.deepEqual(src("Água"), { texto: "Água", detalhe: "atrasada", tom: "atrasado", tipo: "conta" });
    assert.equal(src("Calhas").detalhe, "vencida há 2 dias");
    assert.deepEqual(src("Filtro"), { texto: "Filtro", detalhe: "vence hoje", tom: "hoje", tipo: "manutencao" });
    assert.equal(r.linhas.length, 11, "1.232.4: every line, up to 40 (it was 8)");
    assert.equal(r.linhas.findIndex((l) => l.tom !== "atrasado"), 6, "the late first");
    assert.ok(!src("Tomado") && !src("Pulado") && !src("Feita") && !src("Paga") && !src("Caixa"), "what is done, paid or far stays out");
    assert.deepEqual(r.placar, { periodo: { nome: "esta semana" }, pontos: { Ana: 10, Beto: 10 }, lider: "empate", premio: "Ana: Sorvete · Beto: Cinema" });
    const manyList = Array.from({ length: 45 }, (_, i) => ({ summary: `Tarefa ${i + 1}`, late: 1, who: "" }));
    s.f.index = () => ({ routines: manyList });
    let fullScreen = await s.read("agora");
    assert.deepEqual([fullScreen.linhas.length, fullScreen.total], [40, 45], "the total says how many there are");
    // 40 of each type (with 40 in all, the late routines hid the maintenance again)
    s.f.index = () => ({ routines: manyList, maint: [{ summary: "Calhas", state: "vencida", days: -2 }] });
    fullScreen = await s.read("agora");
    assert.deepEqual([fullScreen.linhas.length, fullScreen.total, fullScreen.linhas.filter((l) => l.tipo === "manutencao").map((l) => l.texto)], [41, 46, ["Calhas"]]);
    // the day, the bill of today, the line without a title
    s.f.index = () => ({ meds: [{ summary: "Probiótico", state: "depois", time: "", who: "" }], routines: [{ summary: "", time: "", period: "", who: "" }, { summary: "Banheiro", period: "manha", time: "", who: "" }], bills: [{ summary: "Luz", due: today, value: 99.5 }], maint: [] });
    const r2 = await s.read("agora");
    assert.deepEqual(r2.linhas.map((l) => l.texto), ["Luz", "Probiótico", "(sem título)", "Banheiro"], "what is due now first, then the rest of the day");
    assert.deepEqual(r2.linhas[0], { texto: "Luz", detalhe: "vence hoje · R$ 99,50", tom: "hoje", tipo: "conta" });
    assert.equal(r2.linhas[1].detalhe, "hoje", "a medicine without a time: today");
    assert.equal(r2.linhas[2].detalhe, "rotina");
    assert.match(r2.linhas[3].detalhe, /^rotina · ./, "the part of the day of the routine");
    // on vacation, the maintenance rests; an index without lists: nothing
    s.f.index = () => ({ away: true, maint: [{ summary: "Calhas", state: "vencida", days: -2 }] });
    assert.deepEqual((await s.read("agora")).linhas, []);
  });
});

// O resumo com cada situação, a partir do índice da Agora
describe("resumo, each situation", () => {
  it("doses, routines (skipped, done in part, of yesterday, late, with its part left), bills, maintenance; the placar tied with prizes", async () => {
    const s = setup({ app: { gerencia_on: true } });
    s.f.index = () => ({
      meds: [
        { key: "m1", summary: "Inositol", time: "", state: "tomado", taken: { by: "Ana" } },
        { key: "m2", summary: "Vitamina D", time: "08:00", dose: "1 gota", who: "Beto", state: "pulado" },
        { key: "m3", summary: "Cálcio", time: "09:00", state: "atrasado", late_min: 45 },
        { key: "m4", summary: "Magnésio", time: "14:00", state: "agora" },
      ],
      routines: [
        { key: "r1", summary: "Regar", done: { skipped: true, by: "Ana" } },
        { key: "r2", summary: "Varrer", period: "manha", points: 10, done: { part: { frac: 0.5 }, by: "Beto" }, part: { done: 0.5, points: 5 } },
        { key: "r3", summary: "Banheiro", done: { part: { frac: 0.25 } } },
        { key: "r4", summary: "Louça", yesterday: true, who: "Ana" },
        { key: "r5", summary: "Lixo", late: 2 },
        { key: "r6", summary: "Camas", points: 8, part: { done: 0.25, points: 2 }, after: { n: 2, unit: "dias" } },
        { key: "r7", summary: "Plantas", time: "18:00" },
      ],
      bills: [
        { key: "b1", summary: "Água", value: 80, due: "2026-11-01", paid: true },
        { key: "b2", summary: "Luz", value: 120, due: "2026-11-01", overdue: true },
      ],
      maint: [{ key: "x1", summary: "Filtro", due: "2026-11-10", state: "perto", days: 8, every: { n: 6, unit: "meses" }, who: "Ana", history: ["2026-05-10"], points: 30 }],
    });
    s.gerencia.state = { ligado: true, contas: [{ id: 7, descricao: "Internet", valor: 119.9, vencimento: "2026-11-05" }, { id: 8, descricao: "Paga", pago: true, vencimento: "2026-11-03" }, { id: 9, descricao: "Longe", vencimento: "2026-12-30" }, { id: 10, descricao: "Antiga", vencimento: "2026-10-30" }] };
    s.home.scoreIndex = () => ({ current: { label: "esta semana", end: "2026-11-09", reward: "", prizes: { Ana: "Sorvete" } }, rows: [{ name: "Ana", points: 0 }, { name: "Beto", points: 0 }], leader: null });
    const r = await s.read("resumo");
    const rem = (id) => r.remedios_hoje.find((x) => x.id === id);
    assert.deepEqual(rem("m1"), { id: "m1", nome: "Inositol", hora: "dia todo", situacao: "tomado", marcado_por: "Ana" });
    assert.deepEqual(rem("m2"), { id: "m2", nome: "Vitamina D", hora: "08:00", dose: "1 gota", quem: "Beto", situacao: "pulado" });
    assert.equal(rem("m3").situacao, "atrasado (45 min)");
    assert.equal(rem("m4").situacao, "na hora");
    const labelText = (id) => r.rotinas_hoje.find((x) => x.id === id);
    assert.equal(labelText("r1").situacao, "pulada");
    assert.equal(labelText("r1").feita_por, undefined, "a skipped one has no one who did it");
    assert.equal(labelText("r2").situacao, "feita em parte hoje (50%), o resto amanhã");
    assert.equal(labelText("r2").feita_por, "Beto");
    assert.equal(labelText("r3").situacao, "feita em parte hoje (25%), o resto amanhã", "the part from the Feito when the index has none");
    assert.equal(labelText("r4").situacao, "de ontem, não feita");
    assert.equal(labelText("r5").situacao, "atrasada 2 dias");
    assert.equal(labelText("r6").falta, "75% (+6)");
    assert.match(labelText("r6").volta, /depois de feita$/);
    assert.equal(labelText("r7").quando, "18:00");
    assert.deepEqual(r.contas.map((c) => [c.nome, c.situacao, c.origem]), [["Antiga", "atrasada", "GerencIA"], ["Água", "paga", "calendário"], ["Luz", "atrasada", "calendário"], ["Internet", "a pagar", "GerencIA"]]);
    assert.deepEqual(r.manutencao[0], { id: "x1", nome: "Filtro", proxima: "2026-11-10", situacao: "vence em 8 dias", a_cada: r.manutencao[0].a_cada, quem: "Ana", ultima_vez: "2026-05-10", pontos: 30 });
    assert.equal(r.placar.lider, "ninguém pontuou");
    assert.equal(r.placar.premio, "Ana: Sorvete");
    assert.equal(r.placar.ate, "2026-11-08");
  });

  it("on vacation: the maintenance rests; without the placar, no placar and no points", async () => {
    const s = setup({ app: { away: { from: "2026-11-01", to: "2026-11-05" }, score: { enabled: false } } });
    s.f.index = () => ({ away: true, meds: [], routines: [{ key: "r", summary: "Regar", points: 5, part: { done: 0.5, points: 2 } }], bills: [], maint: [{ key: "x", summary: "Filtro", due: "2026-11-10", days: 8, state: "perto" }] });
    const r = await s.read("resumo");
    assert.deepEqual(r.ferias, { de: "2026-11-01", ate: "2026-11-05", agora: true, regra: "rotinas, tarefas e manutenção pausadas; remédios continuam" });
    assert.equal(r.manutencao[0].situacao, "pausada nas férias");
    assert.equal(r.rotinas_hoje[0].pontos, undefined);
    assert.equal(r.rotinas_hoje[0].falta, "50%");
    assert.equal(r.placar, undefined);
  });
});

// Os cadastros com cada tipo de linha
describe("cadastros, each kind of line", () => {
  it("when, how it repeats, late, who, dose, value, points, rooms, equipments, the calendar (or its id); a room; the people and the pets", async () => {
    const s = setup({ app: { people: { Rex: { pet: true } } } });
    s.f.index = () => ({
      catalog: [
        { key: "c1", kind: "manutencao", summary: "Filtro", time: "", period: "", every: { n: 6, unit: "meses" }, next: "2026-11-10", late: true, who: "Ana", points: 30, rooms: ["Cozinha"], equips: ["Filtro de água"], cal: "calendar.casa" },
        { key: "c2", kind: "rotina", summary: "Camas", time: "", period: "manha", after: { n: 2, unit: "dias" }, next: "2026-11-03", cal: "calendar.sumiu" },
        { key: "c3", kind: "rotina", summary: "Lixo", time: "20:00", rrule: "FREQ=DAILY", next: "2026-11-02", rooms: ["Sala"], cal: "calendar.casa" },
        { key: "c4", kind: "remedio", summary: "Inositol", time: "", period: "", dose: "1 sachê", next: "2026-11-02", cal: "calendar.casa" },
        { key: "c5", kind: "conta", summary: "Luz", time: "", period: "", value: 0, next: "2026-11-10", cal: "calendar.casa" },
      ],
      people: [{ name: "Ana" }, { name: "Rex", pet: true }],
    });
    const r = await s.read("cadastros");
    const c = (id) => r.cadastrados.find((x) => x.id === id);
    assert.deepEqual(c("c1"), { id: "c1", tipo: c("c1").tipo, nome: "Filtro", quando: "dia todo", repete: c("c1").repete, proxima: "2026-11-10", atrasada: true, quem: "Ana", pontos: 30, comodos: ["Cozinha"], equipamentos: ["Filtro de água"], calendario: "Casa" });
    assert.match(c("c1").repete, /^a cada /);
    assert.match(c("c2").repete, /^volta .* depois de feita$/);
    assert.equal(c("c2").calendario, "calendar.sumiu", "a calendar that left: its id");
    assert.notEqual(c("c2").quando, "dia todo", "the part of the day");
    assert.equal(c("c3").quando, "20:00");
    assert.equal(c("c4").dose, "1 sachê");
    assert.equal(c("c4").repete, "uma vez");
    assert.equal(c("c5").valor, 0, "a value of zero is a value");
    assert.ok(r.pessoas.includes("Rex (pet)"));
    assert.ok(r.pessoas.some((p) => p.startsWith("Ana")));
    const livingRoom = await s.read("cadastros", { comodo: "SALA" });
    assert.deepEqual(livingRoom.cadastrados.map((x) => x.id), ["c3"], "only of that room (no accents nor capitals)");
  });
});

// O placar com os casos de cada linha e dos períodos anteriores
describe("placar, the edges", () => {
  it("the lines of the Extrato (from, by, via, the id while it counts); the prize of now and of the next one; a tied past one", async () => {
    const s = setup();
    s.home.scoreIndex = () => ({ current: { label: "esta semana", start: "2026-11-02", end: "2026-11-09", reward: "", prizes: { Ana: "Sorvete" } }, next: { reward: "Cinema" }, rows: [{ name: "Ana", points: 5 }, { name: "Beto", points: 5 }], leader: null, log_count: 2 });
    s.home.scoreLog = () => [
      { at: "2026-11-02T10:00:00-03:00", type: "feito", who: "Ana", points: 5, title: "Regar", from: "Beto", by: "Ana", via: "ResolvIA", key: "k1" },
      { at: "2026-11-02T11:00:00-03:00", type: "extra", who: "Beto", points: 5, key: "k-sumiu" },
    ];
    s.store.pointsByKey = (k) => (k === "k1" ? [{}] : null);
    s.store.data.score.history = [{ start: "2026-10-26", end: "2026-11-02", totals: { Ana: 3, Beto: 3 } }, { start: "2026-10-19", end: "2026-10-26", totals: { Ana: 0, Beto: 0 } }];
    s.store.logCount = () => 0;
    const r = await s.read("placar", { anteriores: 1 });
    assert.equal(r.lider, "empate");
    assert.equal(r.premio, "Ana: Sorvete");
    assert.equal(r.premio_do_proximo, "Cinema");
    assert.deepEqual(r.extrato[0], { quando: "02/11/2026 10:00", tipo: "feito", pessoa: "Ana", pontos: 5, o_que: "Regar", de: "Beto", por: "Ana", via: "ResolvIA", id: "k1" });
    assert.deepEqual(r.extrato[1], { quando: "02/11/2026 11:00", tipo: "extra", pessoa: "Beto", pontos: 5, o_que: "" }, "the line that no longer counts: no id");
    assert.deepEqual(r.anteriores, [{ antes: 1, de: "2026-10-26", ate: "2026-11-01", vencedor: "empate", pontos: { Ana: 3, Beto: 3 } }]);
    assert.equal(r.anteriores_total, 2);
    const p1 = await s.read("placar", { antes: 1 });
    assert.equal(p1.vencedor, "empate");
    const p2 = await s.read("placar", { antes: 2 });
    assert.equal(p2.vencedor, "ninguém pontuou");
    assert.equal(p2.entregue, undefined, "without a winner, nothing to deliver");
    await s.refused("placar", { antes: 3 }, /Há 2 períodos anteriores: antes vai de 1 a 2/);
    await s.refused("placar", { antes: 1.5 }, /antes: um número inteiro de 0 a 104/);
    s.store.data.score.history = [];
    await s.refused("placar", { antes: 1 }, /Ainda não há período anterior/);
    s.home.scoreIndex = () => ({ current: { label: "esta semana", start: "2026-11-02", end: "2026-11-09" }, next: {}, rows: [{ name: "Ana", points: 0 }], leader: null, log_count: 0 });
    const empty = await s.read("placar");
    assert.equal(empty.lider, "ninguém pontuou");
    assert.equal(empty.premio, undefined);
  });
});

describe("what the refusals say with nothing to choose from", () => {
  it("no person, no list, no calendar with that name", async () => {
    const s = setup();
    s.home.persons.clear();
    await s.refused("recompensas", { participantes: ["Zeca"] }, /participantes: Zeca não é uma pessoa da casa\. As pessoas: nenhuma\./);
    await s.refused("recompensas", { participantes: [""] }, /participantes: \(vazio\) não é uma pessoa da casa/);
    await s.refused("mudar_opcoes", { listas_de_fora: ["Mercado"] }, /listas_de_fora: lista não encontrada: Mercado\. As listas do ResolvIA: nenhuma\./);
    await s.refused("mudar_opcoes", { listas_de_fora: [""] }, /lista não encontrada: \(vazio\)/);
    await s.refused("mudar_calendario", { calendario: "Nada", oculto: true }, /Calendário não encontrado: Nada\. Os calendários: .*Casa \(calendar\.casa\)/);
    await s.refused("mudar_calendario", { calendario: "", oculto: true }, /Calendário não encontrado: \(vazio\)/);
  });
});

describe("marcar_feito em parte: what the Home answers, each case", () => {
  it("nothing back; moved with the next date; a part without points", async () => {
    const s = setup();
    const ID = "calendar.casa|lixo|20261102";
    s.home.part = async () => null;
    assert.equal((await s.call("marcar_feito", { id: ID, parte: 50 })).texto, "Feita por Ana: Tirar o lixo (era o que faltava).");
    s.home.part = async () => ({ moved: true, next: "2026-11-04" });
    assert.equal((await s.call("marcar_feito", { id: ID, parte: 50 })).texto, "Feita por Ana: Tirar o lixo (era o que faltava); volta em 04/11/2026.");
    s.home.part = async () => ({ points: 0, done: 0.25 });
    assert.equal((await s.call("marcar_feito", { id: ID, parte: 25 })).texto, "Feita em parte (25%) por Ana: Tirar o lixo; o resto (75%) fica para amanhã.");
  });
});

describe("the Extrato, the calendars and the demerits: the other answers", () => {
  it("devolver: a line back with points taken, or nothing found; a calendar of nobody; the demerits", async () => {
    const s = setup();
    s.home.restorePoints = () => {};
    s.store.pointsByKey = (k) => (k === "k1" ? { title: "Toalha molhada", who: "Beto", points: -5 } : null);
    assert.equal((await s.call("mudar_extrato", { acao: "devolver", id: "k1" })).texto, "De volta no placar: Toalha molhada (Beto, -5).");
    assert.equal((await s.call("mudar_extrato", { acao: "devolver" })).texto, "De volta no placar.");
    await s.refused("mudar_calendario", { calendario: "Família", de_quem: "ninguém" }, /Família já não é o calendário de ninguém/);
    s.home.persons.clear();
    await s.refused("mudar_calendario", { calendario: "Família", de_quem: "Zeca" }, /Pessoa não encontrada: Zeca\. As pessoas: nenhuma\./);
    await s.refused("demeritos", { acao: "mudar", nome: "Nada" }, /Demérito não encontrado: Nada\. Os deméritos: Toalha molhada\./);
    await s.refused("demeritos", { acao: "trocar", nome: "Toalha molhada" }, /acao: novo, mudar ou apagar/);
    assert.equal((await s.call("demeritos", { acao: "mudar", nome: "Toalha molhada", pontos: 3 })).texto, "Demérito mudado: Toalha molhada (3 pontos).");
    assert.equal((await s.call("demeritos", { acao: "apagar", nome: "Toalha molhada" })).texto, "Demérito apagado: Toalha molhada. O que já foi descontado continua no placar.");
    await s.refused("demeritos", { acao: "mudar", nome: "Toalha molhada" }, /Nenhum demérito cadastrado/);
  });
});

describe("opcoes and recompensas: the people and the placar, the other cases", () => {
  it("a pet with who takes care, a person added here; nobody in the placar; a pet refused", async () => {
    const s = setup({ app: { people: { Rex: { pet: true, care: "Ana" }, Bia: {} }, score: { enabled: false, participants: [] }, alerts: { late: 45 } } });
    const r = await s.read("opcoes");
    assert.deepEqual(r.pessoas, [{ nome: "Ana" }, { nome: "Rex", pet: true, cuida: "Ana", adicionada_aqui: true }, { nome: "Bia", adicionada_aqui: true }]);
    assert.equal(r.avisos.atraso_minutos, 45);
    await s.refused("recompensas", { participantes: ["Rex"] }, /Rex não é uma pessoa da casa/);
    s.store.data.app.people.Rex = { pet: true };
    await s.refused("recompensas", { lembrete_para: ["Ana"] }, /Ana não participa do placar\. Participam: ninguém\./);
    assert.equal((await s.call("recompensas", { participantes: [], periodo: "mes", lembrete: "07:30" })).texto, "Recompensas: ninguém participa; período: o mês; lembrete do placar às 07:30.");
    assert.equal((await s.call("recompensas", { lembrete: "nao", avisar_resultado: false, pontuar_a_mao: true })).texto, "Recompensas: o resultado não vai para os celulares; dá para pontuar à mão em Recompensas; sem lembrete do placar.");
    await s.refused("recompensas", { lembrete: "7h" }, /lembrete: HH:MM, ou nao/);
    await s.refused("recompensas", { periodo: "ano" }, /semana, quinzena, mes ou outro/);
    await s.refused("recompensas", { ligado: true }, /diga quem participa/);
    await s.refused("recompensas", {}, /Nada a mudar/);
  });
});

describe("ler_arquivo: the other answers", () => {
  it("one appointment of several days with a repetition the app does not name; nothing back; a file without a type", async () => {
    const { f } = setup();
    f.ler = async () => ({ events: [{ title: "Viagem", date: "2026-12-20", start: "", end: "", end_date: "2026-12-27", location: "", notes: "", repeat: "biweekly" }] });
    const file = { tipo: "IMAGE/PNG", b64: "iVBORw0K" };
    assert.equal((await f.callFn("ler_arquivo", { dica: 3 }, { anexo: file })).texto, "No arquivo (lido pela IA do CronologIA) há 1 compromisso:\n- Viagem · 2026-12-20 até 2026-12-27 · repete biweekly\nNada foi criado. Mostre à pessoa e crie com cronologia_criar_compromisso os que ela quiser.");
    f.ler = async () => null;
    assert.match((await f.callFn("ler_arquivo", {}, { anexo: file })).texto, /não achou nenhum compromisso/);
    await assert.rejects(f.callFn("ler_arquivo", {}, { anexo: { b64: "iVBORw0K" } }), /lê foto/);
    await assert.rejects(f.callFn("ler_arquivo", {}, { anexo: "iVBORw0K" }), /Falta o arquivo/);
  });
});

describe("trazer_tarefas: the other answers", () => {
  it("all of them to the default calendar, taken off the list; a task said twice comes once", async () => {
    const s = setup({ app: { resolvia_on: true, default_calendar: "calendar.casa" } });
    s.home.todos = { states: new Map([["todo.casa", { state: "2", attributes: { friendly_name: "Casa" } }], ["todo.x", null]]) };
    s.home.bringPreview = () => ({ canDelete: true, items: [{ uid: "a", summary: "Regar" }, { uid: "b", summary: "Varrer", every: 1 }] });
    const requests = [];
    s.home.bring = async (p) => (requests.push(p), { created: p.uids.length, removed: p.remove });
    assert.equal((await s.call("trazer_tarefas", { lista: "Casa", tarefas: ["todas"] })).texto, "2 rotinas criadas em Casa, de Casa (tiradas da lista): Regar; Varrer.");
    assert.equal((await s.call("trazer_tarefas", { lista: "todo.casa", tarefas: ["regar", "Regar", ""] })).texto, "1 rotina criada em Casa, de Casa (tiradas da lista): Regar.");
    assert.deepEqual(requests.map((p) => [p.calendar, p.uids, p.remove]), [["calendar.casa", ["a", "b"], true], ["calendar.casa", ["a"], true]]);
    await s.refused("trazer_tarefas", { lista: "Casa", tarefas: "todas" }, /Em Casa: Regar; Varrer \(a cada 1 dia\)\./);
  });
  it("1.232.5: a que tem anexo fica na lista com todas, e vem pelo nome; a resposta diz as duas coisas", async () => {
    const s = setup({ app: { resolvia_on: true, default_calendar: "calendar.casa" } });
    s.home.todos = { states: new Map([["todo.casa", { state: "2", attributes: { friendly_name: "Casa" } }]]) };
    let items = [{ uid: "a", summary: "Regar", anexos: 0 }, { uid: "b", summary: "Varrer", anexos: 1 }];
    s.home.bringPreview = () => ({ canDelete: true, items });
    const requests = [];
    s.home.bring = async (p) => (requests.push(p.uids), { created: p.uids.length, removed: p.remove });
    assert.equal((await s.call("trazer_tarefas", { lista: "Casa", tarefas: ["todas"] })).texto, "1 rotina criada em Casa, de Casa (tiradas da lista): Regar. Ficaram na lista, porque o anexo não vai junto: Varrer. Para trazer mesmo assim, diga o nome.");
    assert.equal((await s.call("trazer_tarefas", { lista: "Casa", tarefas: ["Varrer"] })).texto, "1 rotina criada em Casa, de Casa (tiradas da lista): Varrer. Sem o anexo: Varrer.");
    assert.deepEqual(requests, [["a"], ["b"]]);
    items = [items[1]];
    await s.refused("trazer_tarefas", { lista: "Casa", tarefas: ["todas"] }, /Nenhuma trazida: o anexo não vai junto, e todas têm um\. .*: Varrer\./);
  });
});

describe("lote: the other cases", () => {
  it("an item without campos or without a known row; a row without points; the name of a failure; the default client", async () => {
    const s = setup();
    s.f.index = () => ({ catalog: [{ key: "calendar.casa|cama|2026-11-02", summary: "Arrumar a cama", who: "Beto" }] });
    const r = await s.f.lote("alterar", [null, { id: "calendar.casa|lixo|20261102" }, { id: "calendar.casa|cama|2026-11-02", campos: { pontos: 7 } }, { id: "calendar.pessoal|dent|x", campos: { pontos: 3 } }], { cliente: "" }, new Date());
    assert.equal(r.feitos, 1);
    assert.deepEqual(r.desfazer, [{ id: "calendar.casa|cama|2026-11-02", campos: { pontos: 0 } }], "no points before: 0");
    assert.deepEqual(r.falhas.map((x) => [x.nome, x.erro]), [["?", "Item inválido."], ["calendar.casa|lixo|20261102", "Nada para mudar."], ["calendar.pessoal|dent|x", r.falhas[2].erro]]);
    s.f.index = () => ({});
    const n = await s.f.lote("apagar", ["calendar.feriados|fin|2026-11-02"]);
    assert.equal(n.falhas[0].nome, "calendar.feriados|fin|2026-11-02");
  });
});

describe("the readings of a house that just began", () => {
  it("no demerits, no history, no calendar preferences: empty lists, not errors", async () => {
    const s = setup();
    delete s.store.data.app.demerits;
    s.store.data.score.history = [];
    delete s.store.data.calendars;
    const c = await s.read("cadastros");
    assert.deepEqual(c.placar.demeritos, []);
    const p = await s.read("placar");
    assert.deepEqual(p.demeritos, []);
    await s.refused("placar", { antes: 1 }, /Ainda não há período anterior/);
    const r = (await s.call("resumo")).texto;
    assert.match(r, /remedios_hoje/);
  });
});

describe("repeteTexto and quandoMs: the other inputs", () => {
  it("a weekday the app does not name; an UNTIL that is no date; a recurrence id with only the day; nothing", () => {
    assert.equal(repeatText("FREQ=WEEKLY;BYDAY=MO,XX"), "toda semana (seg, XX)");
    assert.equal(repeatText("FREQ=DAILY;UNTIL=nunca"), "todo dia");
    assert.equal(repeatText("FREQ=HOURLY"), "repete");
    assert.equal(repeatText("RRULE:FREQ=MONTHLY;INTERVAL=2;COUNT=1"), "a cada 2 meses, 1 vez");
    assert.equal(whenMs("20261108"), new Date(2026, 10, 8).getTime());
    assert.equal(whenMs("20261108T190000Z"), Date.UTC(2026, 10, 8, 19));
    assert.ok(Number.isNaN(whenMs(undefined)));
    assert.equal(partsId(undefined), null);
  });
});

describe("evento, donos and calendario: the other inputs", () => {
  it("an event without title, end or kind notes; a routine with its notes; a pet owns no calendar; a calendar refused", async () => {
    const s = setup({ app: { people: { Rex: { pet: true, cal: "calendar.casa" } } } });
    const cal = { id: "calendar.casa", nome: "Casa" };
    const without = s.f.evento({ cal, e: { uid: "x", start: "2026-11-02T10:00:00-03:00" }, s: Date.parse("2026-11-02T10:00:00-03:00"), f: Date.parse("2026-11-02T10:00:00-03:00") }, false, new Map());
    assert.deepEqual(without, { id: without.id, titulo: "(sem título)", data: "2026-11-02", de: "casa", inicio: "10:00", fim: "10:00" });
    const labelText = s.f.evento({ cal, e: { uid: "r", summary: "Cama", start: "2026-11-02", end: "2026-11-03", description: "#rotina\nTrocar o lençol" }, s: new Date(2026, 10, 2).getTime(), f: new Date(2026, 10, 3).getTime() });
    assert.equal(labelText.notas, "Trocar o lençol");
    assert.equal(labelText.pontos, undefined, "no points: not said");
    s.home.index = { ...s.home.index, people: [{ name: "Rex", pet: true }] };
    s.f.index = () => s.home.index;
    assert.equal(s.f.donos().size, 0);
    assert.throws(() => s.f.calendario("Feriados", true), /O calendário Feriados não aceita compromissos novos\. Os que aceitam: /);
    assert.throws(() => s.f.calendario("Nada"), /Calendário não encontrado: Nada\. Os calendários: /);
  });
});

describe("the demerits, the calendars, the placar off and the rotinas: the other answers", () => {
  it("40 demerits; a name already there; a new name only; no calendars at all; the placar off", async () => {
    const s = setup({ app: { demerits: Array.from({ length: 40 }, (_, i) => ({ id: `d${i}`, title: `D${i}`, points: 1 })) } });
    await s.refused("demeritos", { acao: "novo", nome: "Outro", pontos: 2 }, /Já são 40 deméritos/);
    await s.refused("demeritos", { acao: "mudar", nome: "D1", novo_nome: "d2" }, /Já existe o demérito d2/);
    assert.equal((await s.call("demeritos", { acao: "mudar", nome: "D1", novo_nome: "Toalha" })).texto, "Demérito mudado: Toalha (1 ponto).");
    s.f.calendarios = () => [];
    assert.equal((await s.call("calendarios")).texto, "Nenhum calendário no Home Assistant.");
    const off = setup({ app: { score: { enabled: false, participants: [] } } });
    await off.refused("demeritos", { acao: "novo", nome: "X", pontos: 1 }, /O placar está desligado/);
    await off.refused("alterar_rotinas", { ids: [7, ""] }, /ids: a lista dos ids/);
  });
});

describe("editar_compromisso: the other inputs", () => {
  it("an empty title keeps the name; a routine of the whole day given a time lasts 30 minutes; points that are no number are 0; the rooms as text; a repetition the app does not know", async () => {
    const s = setup();
    // Arrumar a cama is a routine of the whole day
    let t = (await s.call("editar_compromisso", { id: "calendar.casa|cama|2026-11-02", titulo: "  ", inicio: "07:00", pontos: "muitos", comodos: "Quarto; quarto;Sala" })).texto;
    const bed = s.calls.at(-1)[3];
    assert.equal(bed.summary, "Arrumar a cama");
    assert.equal(Date.parse(bed.end) - Date.parse(bed.start), 30 * 60000, "a routine: 30 minutes");
    assert.deepEqual([parseKind(bed.description).points, parseKind(bed.description).rooms], [0, ["Quarto", "Sala"]]);
    assert.match(t, /^Alterado/);
    await s.refused("editar_compromisso", { id: "calendar.casa|net|2026-11-04", repete: "quinzenal" }, /repete: /);
    await s.refused("editar_compromisso", { id: "calendar.casa|net|2026-11-04", repete_ate: "2026-12-01" }, /Diga a repetição: repete/);
    await s.refused("editar_compromisso", { id: "calendar.casa|net|2026-11-04", valor: "nada" }, /valor inválido/);
    await s.refused("editar_compromisso", { id: "calendar.casa|net|2026-11-04", dia_todo: false }, /Para tirar do dia todo, mande o inicio/);
  });
});

describe("feriados e pular_feriados", () => {
  it("feriados: os próximos (hoje é Finados) ou os de um período", async () => {
    const { call, refused } = setup();
    let r = await call("feriados", {});
    assert.equal(r.grava, false);
    assert.equal(r.texto.split("\n")[0], "2026-11-02 (segunda): Finados");
    assert.equal(r.texto.split("\n").length, 5);
    r = await call("feriados", { quantos: 2 });
    assert.equal(r.texto, "2026-11-02 (segunda): Finados\n2026-11-15 (domingo): Proclamação da República");
    r = await call("feriados", { de: "2026-12-01", ate: "2026-12-31" });
    assert.equal(r.texto, "2026-12-25 (sexta): Natal");
    assert.match((await call("feriados", { de: "2027-01-01" })).texto, /^2027-01-01 \(sexta\): Confraternização mundial/);
    assert.match((await call("feriados", { ate: "2026-11-10" })).texto, /^2026-11-02 \(segunda\): Finados$/);
    assert.equal((await call("feriados", { de: "2026-12-26", ate: "2026-12-31" })).texto, "Nenhum feriado nacional nesse período.");
    await refused("feriados", { de: "2026-12-31", ate: "2026-12-01" }, /ate antes de de/);
    await refused("feriados", { de: "2026-01-01", ate: "2046-01-01" }, /grande demais/);
  });
  it("criar_compromisso e editar_compromisso: pular_feriados só na rotina", async () => {
    const { call, calls, refused } = setup();
    await call("criar_compromisso", { titulo: "Regar", tipo: "rotina", pular_feriados: true });
    assert.match(calls[0][2].description, /\nFeriados: pular$/);
    await call("criar_compromisso", { titulo: "Varrer", tipo: "rotina", pular_feriados: false });
    assert.doesNotMatch(calls[1][2].description, /Feriados/);
    await refused("criar_compromisso", { titulo: "Conta", tipo: "conta", valor: 10, pular_feriados: true }, /pular_feriados só vale para tipo rotina/);
    await call("editar_compromisso", { id: "calendar.casa|cama|2026-11-02", pular_feriados: true });
    assert.equal(parseKind(calls[2][3].description).skipHolidays, true);
    await call("editar_compromisso", { id: "calendar.casa|cama|2026-11-02", pular_feriados: false });
    assert.equal(parseKind(calls[3][3].description).skipHolidays, undefined);
    await refused("editar_compromisso", { id: "calendar.casa|net|2026-11-04", pular_feriados: true }, /pular_feriados só vale para rotina/);
  });
});

describe("1.191.0: rotinas_esquecidas, and the worst one in resumo and agora", () => {
  /** Regar plantas: todo domingo, pulada 4 vezes e feita em 25/10 (80%); Limpar filtro: a cada 30 dias, feita em 10/07. */
  const home = (s, { carro: car = true } = {}) => {
    const ev = s.evs["calendar.casa"];
    for (let d = "2026-09-06"; d <= "2026-11-29"; d = addDaysYmd(d, 7)) ev.push({ uid: "regar", summary: "Regar plantas", start: d, end: addDaysYmd(d, 1), rrule: "FREQ=WEEKLY", recurrence_id: d.replaceAll("-", ""), description: ROUTINE });
    ev.push({ uid: "filtro2", summary: "Limpar filtro", start: "2026-08-09", end: "2026-08-10", description: "#rotina\nQuem faz: Beto\nVolta: 30 dias depois de feita\nFeito em: 10/07/2026" });
    // Lavar o carro: toda quarta, desde 02/09, nunca feita (a de quarta passada não é de ontem)
    if (car) for (let d = "2026-09-02"; d <= "2026-11-25"; d = addDaysYmd(d, 7)) ev.push({ uid: "carro", summary: "Lavar o carro", start: d, end: addDaysYmd(d, 1), rrule: "FREQ=WEEKLY;BYDAY=WE", recurrence_id: d.replaceAll("-", ""), description: "#rotina\nPontos: 5" });
    const brand = (d, extra = {}) => s.store.setCheck(`calendar.casa|regar|${d.replaceAll("-", "")}`, { at: new Date(`${d}T12:00:00-03:00`).toISOString(), by: "Ana", kind: "rotina", ...extra });
    for (const d of ["2026-09-27", "2026-10-04", "2026-10-11", "2026-10-18"]) brand(d, { skipped: true });
    brand("2026-10-25");
  };

  it("nothing behind: says so", async () => {
    const s = setup();
    assert.equal((await s.call("rotinas_esquecidas")).texto, "Nenhuma rotina esquecida, nem pulada em 80% ou mais das vezes nos últimos 90 dias.");
    assert.equal((await s.read("resumo")).rotina_mais_esquecida, undefined);
  });

  it("the most skipped and the forgotten, with the id of the next time (for mudar_dia and editar_compromisso)", async () => {
    const s = setup();
    home(s);
    const r = await s.read("rotinas_esquecidas");
    assert.deepEqual(r, {
      janela_dias: 90,
      mais_puladas: [{ id: "calendar.casa|regar|20261108", nome: "Regar plantas", quem: "Ana", frequencia: "Toda semana", ultima_vez: "feita há 8 dias", feita_em: "2026-10-25", puladas: 4, vezes: 5, taxa: "80%" }],
      esquecidas: [
        { id: "calendar.casa|carro|20261104", nome: "Lavar o carro", frequencia: "Toda semana (qua)", ultima_vez: "nunca feita", atraso: "8,7 vezes a frequência", feitas_nos_ultimos_90_dias: "0 de 9" },
        { id: "calendar.casa|filtro2|2026-08-09", nome: "Limpar filtro", quem: "Beto", frequencia: "A cada 30 dias", ultima_vez: "feita há 3 meses", feita_em: "2026-07-10", atraso: "3,8 vezes a frequência", feitas_nos_ultimos_90_dias: "0 de 3" },
      ],
    });
    // the resumo: the worst one; the agora: a line at the end
    const res = await s.read("resumo");
    const { feitas_nos_ultimos_90_dias: _, ...worst } = r.esquecidas[0];
    assert.deepEqual(res.rotina_mais_esquecida, { ...worst, outras_esquecidas: 1 });
    // the agora: a line at the end, after what is due
    const ag = await s.read("agora");
    assert.ok(ag.linhas.length > 8);
    assert.deepEqual(ag.linhas.at(-1), { texto: "Lavar o carro", detalhe: "esquecida · toda semana (qua) · nunca feita", tom: "atrasado", tipo: "rotina" });
  });

  it("agora: the worst one already late today is not repeated; on vacation, none", async () => {
    const s = setup();
    home(s, { carro: false });
    const ag = await s.read("agora");
    assert.equal(ag.linhas.filter((l) => l.texto === "Limpar filtro").length, 1);
    assert.match(ag.linhas.find((l) => l.texto === "Limpar filtro").detalhe, /^atrasada/);
    const v = setup({ app: { away: { from: "2026-11-01", to: "2026-11-10" } } });
    home(v);
    assert.ok(!(await v.read("agora")).linhas.some((l) => /esquecida/.test(l.detalhe || "")));
  });

  it("one not found in Mais › Rotinas goes without an id; never done, without who", async () => {
    const s = setup();
    s.f.index = () => ({ catalog: [], esquecidas: { puladas: [{ cal: "calendar.casa", nome: "Podar", quem: "", freq: "Todo mês", feita: null, nunca: true, dias: 40, razao: 1.3, feitas: 0, esperadas: 1, puladas: 2, vezes: 2, taxa: 100 }], esquecidas: [] } });
    assert.deepEqual(await s.read("rotinas_esquecidas"), { janela_dias: 90, mais_puladas: [{ nome: "Podar", frequencia: "Todo mês", ultima_vez: "nunca feita", puladas: 2, vezes: 2, taxa: "100%" }], esquecidas: [] });
  });
});

// Os caminhos que faltavam nas ferramentas novas.
describe("indicadores e anexos: os caminhos que faltavam", () => {
  it("indicadores: sem o servidor por trás, a mensagem; o graficos em texto também vale", async () => {
    const { f, read, refused } = setup();
    f.indicadores = null;
    await refused("indicadores", {}, /Os indicadores não estão disponíveis agora/);
    const requests = [];
    f.indicadores = async (o) => (requests.push(o), { app: "cronologia", itens: [] });
    assert.deepEqual(await read("indicadores", { graficos: "true" }), { app: "cronologia", itens: [] });
    await read("indicadores", {});
    assert.deepEqual(requests.map((p) => p.graficos), [true, false]);
    // Com o ano, só ele vai: nada de ler a agenda
    await read("indicadores", { ano: 2026 });
    assert.deepEqual(requests.pop(), { ano: 2026 });
    for (const year of [26, "abc", 2026.5]) await refused("indicadores", { ano: year }, /4 números/);
    // Os compromissos de hoje até daqui a 7 dias, lidos na hora: sem os modelos, sem o calendário oculto e sem o que já acabou (o Natação das 7 h e
    // o das 10 h, às 14 h); o que começou antes e não acabou fica; o que não respondeu
    assert.deepEqual(requests[0].compromissos, [
      { titulo: "Finados", dia: "2026-11-02", hora: "" },
      { titulo: "Viagem", dia: "2026-11-02", hora: "" },
      { titulo: "Pilates", dia: "2026-11-02", hora: "18:00" },
      { titulo: "Dentista", dia: "2026-11-03", hora: "15:00" },
    ]);
    assert.deepEqual(requests[0].semResposta, OFFLINE);
  });

  it("anexos: sem a pasta, nada; o item fora da agenda sem título; o arquivo sem rótulo; a busca que não acha", async () => {
    const { f, call, read } = setup();
    f.arquivos = null;
    assert.equal((await call("anexos", {})).texto, "Nenhum anexo no CronologIA.");
    f.arquivos = {
      ler: () => ({
        itens: {
          h1: { chave: "calendar.casa|u-sumiu", tipo: "conta", arquivos: [{ nome: "velho.png", mime: "image/png", tamanho: 300, em: "2026-11-01T10:00:00-03:00" }] },
        },
      }),
    };
    assert.deepEqual(await read("anexos", {}), [{ item: "(fora da agenda)", tipo: "Conta a pagar", anexos: 1 }]);
    const [one] = await read("anexos", { item: "calendar.casa|u-sumiu" });
    assert.deepEqual(one.anexos[0].formato, "PNG");
    assert.equal(one.anexos[0].rotulo, undefined);
    assert.equal((await call("anexos", { item: "Geladeira" })).texto, "Nenhum item com anexos parecido com «Geladeira».");
  });
});

describe("recompensas e placar: a mesada pelos pontos (1.240.0)", () => {
  const WITH = { state: { ligado: true, contas: [], cofrinhos: [{ nome: "Ana", saldo: 10, quer: "Patins", custa: 60, falta: 50 }] } };
  it("os valores ligam a mesada, um de cada vez, e o placar diz quanto já dá", async () => {
    const { call, read, store } = setup({ app: { gerencia_on: true }, gerencia: { state: structuredClone(WITH.state) } });
    assert.equal((await call("recompensas", { valores: [{ pessoa: "Ana", por_periodo: 5, por_ponto: 0.5 }] })).texto.replaceAll("\u00a0", " "), "Recompensas: a mesada de Ana: R$ 5,00 por período e R$ 0,50 por ponto.");
    await call("recompensas", { valores: [{ pessoa: "Ana", por_ponto: 1 }] });
    assert.deepEqual(store.data.app.score.mesada, { on: true, pessoas: { Ana: { fixo: 5, ponto: 1 } } });
    assert.deepEqual((await read("opcoes")).recompensas.valores, [{ pessoa: "Ana", por_periodo: 5, por_ponto: 1 }]);
    assert.deepEqual((await read("placar")).mesada, [{ pessoa: "Ana", ate_agora: 5, no_cofrinho: 10, quer_comprar: "Patins", custa: 60, falta: 50 }]);
    await call("recompensas", { avisar_resultado: false });
    assert.equal(store.data.app.score.mesada.on, true, "mudar outra coisa não apaga a mesada");
    assert.equal((await call("recompensas", { mesada: false })).texto, "Recompensas: mesada pelos pontos desligada.");
    assert.deepEqual(store.data.app.score.mesada, { on: false, pessoas: { Ana: { fixo: 5, ponto: 1 } } });
    assert.equal("mesada" in (await read("placar")), false);
  });
  it("o período que fechou diz a mesada dele; sem o cofrinho, só o valor", async () => {
    const { read, store } = setup({ app: { gerencia_on: true, score: { enabled: true, participants: ["Ana"], mesada: { on: true, pessoas: { Ana: { fixo: 5, ponto: 0 } } } } } });
    store.data.score.history.push({ key: "2026-10-26", start: "2026-10-26", end: "2026-11-02", totals: { Ana: 30 }, winner: "Ana", reward: "", mesada: { Ana: 5 } });
    const p = await read("placar");
    assert.deepEqual([p.mesada, p.anteriores[0].mesada], [[{ pessoa: "Ana", ate_agora: 5 }], { Ana: 5 }]);
  });
  it("o que não dá", async () => {
    const without = setup();
    await without.refused("recompensas", { mesada: true }, /precisa do GerencIA: ligue a integração/);
    const stale = setup({ app: { gerencia_on: true }, gerencia: { state: { ligado: true, contas: [] } } });
    await stale.refused("recompensas", { mesada: true }, /GerencIA 1\.209\.0/);
    const { refused } = setup({ app: { gerencia_on: true, people: { Beto: {} } }, gerencia: { state: structuredClone(WITH.state) } });
    await refused("recompensas", { mesada: "sim" }, /mesada: true ou false/);
    await refused("recompensas", { valores: [{ pessoa: "Ana", por_ponto: -1 }] }, /por_ponto: um valor em reais/);
    await refused("recompensas", { participantes: ["Beto"], valores: [{ pessoa: "Ana", por_ponto: 1 }] }, /Ana não participa do placar/);
  });
});

describe("1.242.0 (FA-S02): o dia da diarista", () => {
  const VISIT = { titulo: "Diarista", quando: "amanhã às 08:00", comodos: [{ nome: "Banheiro", itens: ["Limpar o box"] }], falta: ["Esponja"], texto: "Oi!", link: "https://wa.me/5551999991234?text=Oi!" };
  it("mudar_opcoes liga e muda; opcoes mostra; a ferramenta só aparece ligada", async () => {
    const { f, call, read, store, home, refused } = setup({ app: { gerencia_on: true } });
    assert.ok(!f.listItems().some((t) => t.nome === "diarista"));
    const t = (await call("mudar_opcoes", { dia_da_diarista: true, diarista_nome: "Faxina", diarista_whatsapp: "(51) 99999-1234", diarista_avisar: true, diarista_valor: 180 })).texto.replaceAll("\u00a0", " ");
    assert.match(t, /o dia da diarista ligado.*«Faxina».*\(51\) 99999-1234.*aviso na véspera da diarista.*Contas a pagar: R\$ 180,00/);
    assert.deepEqual(store.data.app.diarista, { on: true, palavra: "Faxina", fone: "5551999991234", avisar: true, conta: true, valor: 180 });
    assert.deepEqual((await read("opcoes")).opcoes.diarista, { nome: "Faxina", hora_do_aviso: "18:00", whatsapp: "(51) 99999-1234", avisar: true, valor: 180, dia_da_guia: 20 });
    assert.ok(f.listItems().some((x) => x.nome === "diarista"));
    home.index = { ...home.index, diarista: { tem: true } };
    assert.equal((await call("diarista")).texto, "Nenhum compromisso «Faxina» hoje nem amanhã.");
    await call("mudar_opcoes", { diarista_nome: " ", diarista_whatsapp: "", diarista_avisar: false, diarista_valor: 0 });
    assert.deepEqual((await read("opcoes")).opcoes.diarista, { nome: "Diarista", hora_do_aviso: "18:00", whatsapp: "nao", avisar: false, valor: 0, dia_da_guia: 20 });
    assert.match((await call("mudar_opcoes", { diarista_dia_da_guia: 7 })).texto, /a guia do eSocial vence no dia 7/);
    assert.deepEqual([store.data.app.diarista.dia, (await read("opcoes")).opcoes.diarista.dia_da_guia], [7, 7]);
    assert.match((await call("mudar_opcoes", { diarista_dia_da_guia: 0 })).texto, /no dia da lei/);
    assert.equal("dia" in store.data.app.diarista, false);
    for (const day of [29, -1, 1.5]) await refused("mudar_opcoes", { diarista_dia_da_guia: day }, /de 1 a 28/);
    await call("mudar_opcoes", { dia_da_diarista: false });
    assert.equal((await read("opcoes")).opcoes.dia_da_diarista, false);
  });
  it("a mensagem, o link e a guia; a guia paga e de volta", async () => {
    const { call, read, refused, store, home } = setup({ app: { diarista: { on: true } } });
    home.index = { ...home.index, diarista: { tem: true, visita: VISIT, guia: { mes: "2026-10", vence: "2026-11-19", dias: 5 } } };
    assert.deepEqual(await read("diarista"), { compromisso: "Diarista", quando: "amanhã às 08:00", comecar_por: [{ comodo: "Banheiro", atrasado: ["Limpar o box"] }], falta_comprar: ["Esponja"], mensagem: "Oi!", abrir_no_whatsapp: VISIT.link, guia_do_esocial: { mes: "2026-10", vence: "2026-11-19" } });
    assert.match((await call("mudar_opcoes", { diarista_guia_paga: true })).texto, /guia do eSocial de 10\/2026 paga/);
    assert.equal(store.data.faxina.guia, "2026-10");
    assert.match((await call("mudar_opcoes", { diarista_guia_paga: false })).texto, /guia do eSocial de 10\/2026 em aberto/);
    await refused("mudar_opcoes", { diarista_guia_paga: false }, /Nenhuma guia do eSocial marcada como paga/);
    home.index = { ...home.index, diarista: { tem: true } };
    await refused("mudar_opcoes", { diarista_guia_paga: true }, /Nenhuma guia do eSocial perto de vencer/);
  });
  it("o que não dá", async () => {
    const { refused } = setup();
    await refused("diarista", {}, /desligado no CronologIA.*dia_da_diarista true/);
    await refused("mudar_opcoes", { dia_da_diarista: "sim" }, /dia_da_diarista: true ou false/);
    await refused("mudar_opcoes", { diarista_whatsapp: "1234" }, /o telefone inteiro, com o DDD/);
    await refused("mudar_opcoes", { diarista_valor: -1 }, /de 0 a 10000/);
    await refused("mudar_opcoes", { diarista_valor: 100 }, /integração com o GerencIA ligada/);
  });
});

describe("1.245.0 (CR-S03): os documentos que vencem", () => {
  const PEOPLE = { Ana: { docs: [{ id: "dpass", t: "passaporte", vence: "2027-01-05" }, { id: "dcnh1", t: "habilitacao", vence: "2031-03-10" }] }, Mimi: { pet: true } };
  const turnsOn = (more = {}) => setup({ app: { documentos: { on: true }, people: PEOPLE, ...more } });
  it("mudar_opcoes liga e avisa; as ferramentas só aparecem ligadas", async () => {
    const { f, call, read, refused, store } = setup();
    assert.ok(!f.listItems().some((t) => /documento/.test(t.nome)));
    await refused("documentos", {}, /Documentos que vencem estão desligados.*documentos true/);
    await refused("guardar_documento", { pessoa: "Ana", documento: "passaporte" }, /estão desligados/);
    await refused("mudar_opcoes", { documentos: "sim" }, /documentos: true ou false/);
    assert.match((await call("mudar_opcoes", { documentos: true, documentos_avisar: true })).texto, /documentos que vencem: sim.*aviso dos documentos: sim/);
    assert.deepEqual(store.data.app.documentos, { on: true, avisar: true });
    assert.equal((await read("opcoes")).opcoes.documentos_avisar, true);
    assert.equal(f.listItems().filter((t) => /documento/.test(t.nome)).length, 2);
  });
  it("documentos: a validade de cada um; com um voo marcado, o que não vale até a volta", async () => {
    const { f, read } = turnsOn({ away: { from: "2027-01-02", to: "2027-01-10" } });
    const r = await read("documentos", { pessoa: "Ana" });
    assert.deepEqual(r.pessoas[0].documentos.map((d) => [d.id, d.documento, d.vence]), [["dpass", "Passaporte", "2027-01-05"], ["dcnh1", "Habilitação", "2031-03-10"]]);
    assert.equal(r.na_viagem, undefined);
    f.voos = { estado: () => ({ voos: [{ data: "2099-01-01" }] }) };
    assert.match((await read("documentos")).na_viagem[0], /Passaporte de Ana v/);
  });
  it("guardar_documento: entra, muda a validade, entra mais um, apaga; o que não serve", async () => {
    const { call, refused, store } = turnsOn();
    const docs = (n = "Ana") => (store.data.app.people[n] || {}).docs || [];
    assert.equal((await call("guardar_documento", { pessoa: "Ana", documento: "CNH", vence: "2032-04-01" })).texto, "Ana: Habilitação, vence em 01/04/2032.");
    assert.equal(docs().length, 2, "a mesma, com a validade nova");
    await call("guardar_documento", { pessoa: "Ana", documento: "passaporte", vence: "2036-01-01", novo: true });
    assert.equal(docs().length, 3);
    assert.match((await call("guardar_documento", { pessoa: "Ana", documento: "seguro", nome: "Seguro do carro", vence: "2027-06-01" })).texto, /Seguro do carro, vence em 01\/06\/2027/);
    await call("guardar_documento", { pessoa: "Ana", documento: "Seguro do carro", vence: "2028-06-01" });
    assert.deepEqual(docs().find((d) => d.t === "seguro").vence, "2028-06-01");
    assert.match((await call("guardar_documento", { pessoa: "Ana", documento: "Carteirinha do clube", vence: "nao_vence" })).texto, /Carteirinha do clube, não vence/);
    assert.match((await call("guardar_documento", { pessoa: "Ana", documento: "Carteirinha do clube", apagar: true })).texto, /apagado/);
    assert.ok(!docs().some((d) => d.t === "outro"));
    await refused("guardar_documento", { pessoa: "Ana", documento: "visto", apagar: true }, /Não achei visto/);
    await refused("guardar_documento", { pessoa: "Ana", documento: "visto" }, /AAAA-MM-DD, ou nao_vence/);
    await refused("guardar_documento", { pessoa: "Ana", documento: "visto", vence: "2027-02-30" }, /AAAA-MM-DD/);
    await refused("guardar_documento", { pessoa: "Ana", documento: "outro", vence: "2027-02-03" }, /diga o nome/);
    await refused("guardar_documento", { pessoa: "Mimi", documento: "cnh", vence: "2027-02-03" }, /Num pet: passaporte, seguro, outro/);
    store.setApp({ people: { Ana: { docs: Array.from({ length: 60 }, (_, i) => ({ id: `d${1000 + i}`, t: "seguro", nome: `S${i}`, vence: "" })) } } });
    await call("guardar_documento", { pessoa: "Ana", documento: "passaporte", vence: "2027-02-03" });
    assert.equal(docs().length, 61, "quantos documentos a pessoa tiver");
  });
  it("anexos: a foto de um documento não aparece", async () => {
    const { f, call } = turnsOn();
    f.arquivos = { ler: () => ({ itens: { a: { chave: "documento|dpass", tipo: "documento", arquivos: [{ nome: "passaporte.jpg" }] } } }) };
    assert.equal((await call("anexos")).texto, "Nenhum anexo no CronologIA.");
  });
});

describe("o nascimento e a idade de cada um", () => {
  const INFO = { nome: "Vitamina D", resumo: "Ajuda os ossos." };
  const house = () => setup({ app: { people: { Davi: { nasc: "2026-02-02", perfil: "crianca" }, Mimi: { pet: true, perfil: "gato", care: "Ana" } } } });
  it("pessoas: grava, troca e tira, com as vacinas desligadas; num pet também; nunca depois de hoje", async () => {
    const { call, refused, store } = house();
    const people = () => store.data.app.people;
    assert.equal((await call("pessoas", { acao: "nova", nome: "Lia", nascimento: "1954-03-07" })).texto, "Pessoa adicionada: Lia (nascimento em 07/03/1954).");
    assert.deepEqual(people().Lia, { nasc: "1954-03-07" });
    assert.equal((await call("pessoas", { acao: "nova", nome: "Rex", pet: true, cuida: "Ana", nascimento: "2026-07-02" })).texto, "Pet adicionado: Rex (nascimento em 02/07/2026; os avisos vão para Ana).");
    assert.equal((await call("pessoas", { acao: "mudar", nome: "mimi", nascimento: "2012-01-01" })).texto, "Mimi: nascimento em 01/01/2012.");
    assert.deepEqual(people().Mimi, { pet: true, perfil: "gato", care: "Ana", nasc: "2012-01-01" }, "o resto fica");
    assert.equal((await call("pessoas", { acao: "mudar", nome: "Ana", nascimento: "1986-02-10" })).texto, "Ana: nascimento em 10/02/1986.", "a do Home Assistant também");
    assert.equal((await call("pessoas", { acao: "mudar", nome: "Lia", nascimento: "" })).texto, "Lia: sem data de nascimento.");
    assert.equal(people().Lia.nasc, undefined);
    for (const nascimento of ["2026-11-03", "1986", "10/02/1986"]) await refused("pessoas", { acao: "mudar", nome: "Davi", nascimento }, /nascimento: AAAA-MM-DD, até hoje/);
    assert.equal(people().Davi.nasc, "2026-02-02");
  });
  it("opcoes, cadastros e informacoes_medicas dão a idade; sem a data, nada muda; o como_usar não a leva", async () => {
    const { call, read, f, store } = house();
    const person = async (name) => (await read("opcoes")).pessoas.find((p) => p.nome === name);
    assert.deepEqual(await person("Davi"), { nome: "Davi", nascimento: "2026-02-02", idade: "9 meses", adicionada_aqui: true });
    assert.deepEqual(await person("Mimi"), { nome: "Mimi", pet: true, cuida: "Ana", adicionada_aqui: true });
    assert.doesNotMatch(await f._opcoes(), /nascimento|idade"/, "é o que o como_usar lê");
    await call("pessoas", { acao: "mudar", nome: "Mimi", nascimento: "2012-01-01" });
    const list = (await read("cadastros")).pessoas;
    assert.ok(list.includes("Davi (9 meses)") && list.includes("Mimi (pet, 14 anos)") && list.some((p) => /^Ana( \(calendário|$)/.test(p)), list.join(" | "));
    store.setMedInfo("vitamina d|davi", { ...INFO, quem: "Davi", perfil: "crianca" });
    store.setMedInfo("vitamina d|ana", { ...INFO, quem: "Ana" });
    const { remedios } = await read("informacoes_medicas");
    assert.deepEqual(remedios.map((r) => [r.quem, r.idade]), [["Davi", "9 meses"], ["Ana", undefined]]);
  });
});

describe("1.243.0 (CR-S01): as vacinas", () => {
  const PEOPLE = { Ana: { nasc: "1986-02-10", vac: { dt: ["2019-03-01"] } }, Mimi: { pet: true, perfil: "gato", vac: { raiva: ["2026-01-10"] } } };
  const setupVac = (more = {}) => setup({ app: { vacinas: { on: true }, people: { ...PEOPLE, ...more } } });
  it("mudar_opcoes liga e avisa; opcoes mostra; as ferramentas só aparecem ligadas", async () => {
    const { f, call, read, refused, store } = setup();
    assert.ok(!f.listItems().some((t) => ["vacinas", "marcar_vacina"].includes(t.nome)));
    await refused("vacinas", {}, /Vacinas estão desligadas.*vacinas true/);
    await refused("marcar_vacina", { pessoa: "Ana" }, /Vacinas estão desligadas/);
    await refused("mudar_opcoes", { vacinas: "sim" }, /vacinas: true ou false/);
    assert.match((await call("mudar_opcoes", { vacinas: true, vacinas_avisar: true })).texto, /vacinas: sim.*aviso das vacinas: sim/);
    assert.deepEqual(store.data.app.vacinas, { on: true, avisar: true });
    assert.equal((await read("opcoes")).opcoes.vacinas_avisar, true);
    assert.equal(f.listItems().filter((t) => ["vacinas", "marcar_vacina"].includes(t.nome)).length, 2);
    await call("mudar_opcoes", { vacinas_avisar: false });
    assert.equal((await read("opcoes")).opcoes.vacinas_avisar, false);
  });
  it("vacinas: o que falta, as próximas e as tomadas, de todos ou de um", async () => {
    const { read, refused, store } = setupVac({ Beto: {} });
    const r = await read("vacinas");
    assert.equal(r.calendario, "SUS, outubro de 2026");
    const src = (n) => r.pessoas.find((p) => p.nome === n);
    assert.equal(src("Beto").falta, "a data de nascimento");
    assert.equal(src("Ana").nascimento, "1986-02-10");
    assert.ok(src("Ana").tomadas.some((d) => d.id === "dt" && d.data === "2019-03-01"));
    assert.ok(src("Mimi").pet && src("Mimi").tomadas[0].data === "2026-01-10");
    assert.deepEqual((await read("vacinas", { pessoa: "mimi" })).pessoas.map((p) => p.nome), ["Mimi"]);
    await refused("vacinas", { pessoa: "Zé" }, /Zé não está na lista. Pessoas e pets: /);
    // as próximas, todas: paravam na 12ª, sem dizer
    store.setApp({ people: { ...store.data.app.people, Mimi: { pet: true, vacx: Array.from({ length: 14 }, (_, i) => ({ id: `x${i + 1}`, nome: `Reforço ${i + 1}`, para: "2027-03-01" })) } } });
    assert.equal((await read("vacinas", { pessoa: "mimi" })).pessoas[0].proximas.length, 14);
  });
  it("marcar_vacina: tomou, sem o dia, não precisa, desmarcar, o nascimento e a de fora da lista", async () => {
    const { call, read, store } = setupVac({ Beto: {} });
    const p = (n) => store.data.app.people[n];
    assert.equal((await call("marcar_vacina", { pessoa: "Beto", nascimento: "1990-05-05" })).texto, "Beto: nascimento em 05/05/1990.");
    assert.match((await call("marcar_vacina", { pessoa: "Beto", vacina: "Hepatite B, 1ª dose", data: "2020-01-02" })).texto, /Hepatite B \(1ª dose\): tomada em 02\/01\/2020/);
    assert.equal(p("Beto").vac["hb:1"], "2020-01-02");
    assert.match((await call("marcar_vacina", { pessoa: "Beto", vacina: "hb:2", data: "nao_sei" })).texto, /tomada, sem o dia/);
    assert.match((await call("marcar_vacina", { pessoa: "Beto", vacina: "hb:3", situacao: "nao_precisa" })).texto, /não precisa/);
    assert.match((await call("marcar_vacina", { pessoa: "Beto", vacina: "hb:3", situacao: "desmarcar" })).texto, /desmarcada/);
    assert.deepEqual([p("Beto").vac["hb:2"], p("Beto").vac["hb:3"]], ["sim", undefined]);
    assert.match((await call("marcar_vacina", { pessoa: "Mimi", vacina: "V4", nova: true, cada_meses: 12, data: "nao_sei" })).texto, /V4: tomada\./);
    await call("marcar_vacina", { pessoa: "Mimi", vacina: "Giárdia", nova: true });
    assert.deepEqual(p("Mimi").vacx.map((x) => [x.id, x.nome, x.cada]), [["x1", "V4", { n: 12, unit: "meses" }], ["x2", "Giárdia", undefined]]);
    assert.ok((await read("vacinas", { pessoa: "Beto" })).pessoas[0].tomadas.some((d) => d.id === "hb:2" && !("data" in d)));
  });
  it("marcar_vacina: o que não dá", async () => {
    const { call, refused } = setupVac({ Beto: {} });
    await refused("marcar_vacina", { pessoa: "Ana" }, /Diga a vacina ou o nascimento/);
    assert.equal((await call("marcar_vacina", { pessoa: "Mimi", nascimento: "2020-01-01" })).texto, "Mimi: nascimento em 01/01/2020.", "um pet também tem");
    await refused("marcar_vacina", { pessoa: "Ana", nascimento: "2090-01-01" }, /nascimento: AAAA-MM-DD, até hoje/);
    await refused("marcar_vacina", { pessoa: "Ana", vacina: "gripe", data: "ontem" }, /data: AAAA-MM-DD/);
    await refused("marcar_vacina", { pessoa: "Ana", vacina: "Penta", situacao: "talvez" }, /tomou, nao_precisa ou desmarcar/);
    await refused("marcar_vacina", { pessoa: "Beto", vacina: "Penta" }, /Não achei Penta entre as que faltam de Beto.*falta a data de nascimento/);
    await refused("marcar_vacina", { pessoa: "Ana", vacina: "Penta", situacao: "desmarcar" }, /entre as tomadas de Ana/);
    await refused("marcar_vacina", { pessoa: "Mimi", vacina: "V4", nova: true, cada_meses: 500 }, /cada_meses/);
    await refused("marcar_vacina", { pessoa: "Mimi", vacina: " ", nova: true }, /Falta o nome/);
    await refused("marcar_vacina", { pessoa: "Mimi", vacina: "V4", nova: true, situacao: "nao_precisa" }, /a situacao é tomou/);
  });
});

describe("1.244.0 (CR-S02): peso, pressão e temperatura", () => {
  const setupMed = () => setup({ app: { medidas: { on: true }, people: { Ana: {}, Mimi: { pet: true, perfil: "gato" } } } });
  const HAS = ["medidas", "anotar_medida"];
  it("mudar_opcoes liga e traz do celular; opcoes mostra; as ferramentas só aparecem ligadas", async () => {
    const { f, call, read, refused, store } = setup();
    assert.ok(!f.listItems().some((t) => HAS.includes(t.nome)));
    await refused("medidas", {}, /desligado.*medidas true/);
    await refused("anotar_medida", { pessoa: "Ana" }, /desligado/);
    await refused("mudar_opcoes", { medidas: "sim" }, /medidas: true ou false/);
    await call("mudar_opcoes", { medidas: true, medidas_do_celular: true });
    assert.deepEqual(store.data.app.medidas, { on: true, celular: true });
    assert.equal((await read("opcoes")).opcoes.medidas_do_celular, true);
    assert.equal(f.listItems().filter((t) => HAS.includes(t.nome)).length, 2);
    await call("mudar_opcoes", { medidas_do_celular: false });
    assert.deepEqual([(await read("opcoes")).opcoes.medidas, (await read("opcoes")).opcoes.medidas_do_celular], [true, false]);
  });
  it("anotar, ler de todos ou de um, só um tipo, e apagar", async () => {
    const { call, read } = setupMed();
    const nbsp = (s) => s.replaceAll("\u00a0", " ");
    assert.match(nbsp((await call("anotar_medida", { pessoa: "ana", tipo: "peso", valor: 62.4 })).texto), /^Ana: peso 62,4 kg, hoje às /);
    assert.match(nbsp((await call("anotar_medida", { pessoa: "Ana", tipo: "pressao", valor: 12, minima: 8, quando: "2020-01-02 08:00" })).texto), /^Ana: pressão 120\/80, 02\/01\/2020 às 08:00\.$/);
    await call("anotar_medida", { pessoa: "Mimi", tipo: "temperatura", valor: 38.5 });
    const r = await read("medidas");
    assert.equal(r.dias, 90);
    const src = (n) => r.pessoas.find((p) => p.nome === n).medidas;
    assert.deepEqual([src("Ana").map((x) => x.tipo), src("Mimi").map((x) => nbsp(x.medida))], [["peso"], ["38,5 °C"]], "a de 2020 é antiga");
    const everything = await read("medidas", { pessoa: "Ana", dias: 3650 });
    assert.deepEqual(everything.pessoas.map((p) => p.medidas.length), [2]);
    const [p] = (await read("medidas", { pessoa: "Ana", tipo: "pressao", dias: 3650 })).pessoas;
    assert.deepEqual(p.medidas.map((x) => x.medida), ["120/80"]);
    assert.match((await call("anotar_medida", { pessoa: "Ana", apagar: p.medidas[0].id })).texto, /^Ana: apagada a medida 120\/80\.$/);
    assert.equal((await read("medidas", { pessoa: "Ana", dias: 3650 })).pessoas[0].medidas.length, 1);
  });
  it("muitas: as 60 mais novas e quantas ficaram de fora", async () => {
    const { store, read } = setupMed();
    store.data.medidas = { Ana: Array.from({ length: 65 }, (_, i) => ({ id: `m${i}`, t: "peso", v: 60 + i / 10, em: new Date(Date.UTC(2020, 0, 1 + i)).toISOString() })) };
    const [p] = (await read("medidas", { pessoa: "Ana", dias: 3650 })).pessoas;
    assert.deepEqual([p.medidas.length, p.ha_mais, p.medidas[0].id], [60, 5, "m64"]);
  });
  it("o que não dá", async () => {
    const { refused } = setupMed();
    await refused("medidas", { dias: 0 }, /dias: de 1 a 3650/);
    await refused("medidas", { tipo: "altura" }, /tipo: peso, pressao, temperatura/);
    await refused("medidas", { pessoa: "Zé" }, /Zé não está na lista/);
    await refused("anotar_medida", { pessoa: "Ana", tipo: "peso", valor: 9999 }, /Peso: de/);
    await refused("anotar_medida", { pessoa: "Ana", tipo: "peso", valor: 60, quando: "ontem" }, /quando: AAAA-MM-DD HH:MM/);
    await refused("anotar_medida", { pessoa: "Ana", apagar: "nada" }, /./);
  });
});

describe("1.249.0 (RE-S02): os preparativos da festa e da viagem", () => {
  /** As listas de mentira, com o Todos de verdade por cima: Casa e Trabalho aceitam prazo; Mercado, não. */
  function setupPrep({ listas: allLists = { "todo.casa": ["Casa", 127], "todo.trabalho": ["Trabalho", 127], "todo.mercado": ["Mercado", 7] } } = {}) {
    const s = setup({ app: { resolvia_on: true, preparar_on: true } });
    const items = {};
    let n = 0;
    const ha = {
      ready: true,
      subscribe: () => ({ unsubscribe() {} }),
      send: async (m) => {
        const id = m.target.entity_id;
        const d = m.service_data;
        if (m.service === "add_item") items[id].push({ uid: `t${++n}`, summary: d.item, status: "needs_action", due: d.due_date, description: d.description || "" });
        if (m.service === "remove_item") items[id] = items[id].filter((i) => !d.item.includes(i.uid));
        allItems.items.set(id, items[id].map((i) => ({ ...i })));
        return {};
      },
    };
    const allItems = new TodoLists({ ha, log: makeLog(), onChange() {}, readApp: () => null });
    for (const [id, [name, features]] of Object.entries(allLists)) {
      items[id] = [];
      allItems.states.set(id, { entity_id: id, state: "0", attributes: { friendly_name: name, supported_features: features } });
      allItems.items.set(id, []);
    }
    s.home.todos = allItems;
    s.home.preparos.todos = allItems;
    s.home.preparos.ligado = () => s.store.data.app.preparar_on === true;
    s.home.tracked.set("calendar.pessoal", { sub: null, poll: null, events: s.evs["calendar.pessoal"], day: "2026-11-02" });
    s.itens = items;
    const deletes = s.f.deleteEvent; // como o server.js: quem apaga avisa os preparativos
    s.f.deleteEvent = async (cal, uid, opts) => (await deletes(cal, uid, opts), s.home.preparos.apagou(cal, uid, opts));
    s.advances = async () => (mock.timers.tick(1600), await new Promise((r) => setImmediate(r)));
    return s;
  }
  const DENT = "calendar.pessoal|dent";
  const EV = `${DENT}|2026-11-03T15:00:00-03:00`;

  it("desligado: as ferramentas não saem, e a resposta diz como ligar", async () => {
    const s = setupPrep();
    assert.ok(s.f.listItems().some((t) => t.nome === "preparar_compromisso"));
    assert.equal((await s.call("mudar_opcoes", { preparar_compromissos: false })).texto, "Opções mudadas: Preparar festas e viagens desligado.");
    assert.ok(!s.f.listItems().some((t) => ["preparativos", "preparar_compromisso", "apagar_preparativos"].includes(t.nome)));
    await s.refused("preparativos", {}, /ligue com cronologia_mudar_opcoes, preparar_compromissos true/);
    assert.equal((await s.call("mudar_opcoes", { preparar_compromissos: true })).texto, "Opções mudadas: Preparar festas e viagens ligado.");
    assert.equal((await s.read("opcoes")).opcoes.preparar_compromissos, true);
    s.store.setApp({ resolvia_on: null });
    await s.refused("preparativos", {}, /integração com o ResolvIA está desligada/);
  });

  it("os modelos, o Preparar por um deles ou com as tarefas ditas, e somar mais", async () => {
    const s = setupPrep();
    let r = await s.read("preparativos");
    assert.deepEqual([r.modelos.map((m) => m.nome), r.preparados], [["Festa", "Viagem", "Volta às aulas"], []]);
    assert.ok(r.modelos[1].tarefas.includes("Arrumar as malas (na véspera)"));
    await s.refused("preparar_compromisso", { id: EV, modelo: "Casamento" }, /Não achei o modelo Casamento\. Os modelos: Festa, Viagem, Volta às aulas\./);
    await s.refused("preparar_compromisso", { id: EV }, /Diga o modelo ou as tarefas/);
    await s.refused("preparar_compromisso", { id: EV, modelo: "festa" }, /Diga a lista: Casa, Trabalho\./);
    await s.refused("preparar_compromisso", { id: EV, modelo: "festa", lista: "Mercado" }, /não aceita tarefa com prazo/);
    let t = (await s.call("preparar_compromisso", { id: EV, lista: "casa", tarefas: [{ nome: "Separar os exames", dias_antes: 1 }] })).texto;
    assert.equal(t, `Preparativos de Dentista, em Casa: Separar os exames (2026-11-02). Id: ${DENT}.`);
    await s.advances();
    t = (await s.call("preparar_compromisso", { id: EV, tarefas: [{ nome: "Pôr gasolina", dias_antes: 0 }] })).texto;
    assert.equal(t, `Preparativos de Dentista, em Casa: Pôr gasolina (2026-11-03). Id: ${DENT}.`, "já preparado: soma, na mesma lista");
    await s.advances();
    s.itens["todo.casa"][0].status = "completed";
    s.home.todos.items.set("todo.casa", s.itens["todo.casa"]);
    r = await s.read("preparativos");
    assert.deepEqual(r.preparados, [{ id: DENT, compromisso: "Dentista", dia: "2026-11-03", lista: "Casa", tarefas: [{ tarefa: "Separar os exames", prazo: "2026-11-02", feita: true }, { tarefa: "Pôr gasolina", prazo: "2026-11-03" }] }]);
    assert.deepEqual(s.store.data.preparos.modelos, {}, "pela conversa, o modelo fica como está");
  });

  it("com uma lista só, não precisa dizer; apagar tira as abertas", async () => {
    const s = setupPrep({ listas: { "todo.casa": ["Casa", 127] } });
    const t = (await s.call("preparar_compromisso", { id: EV, modelo: "Viagem" })).texto;
    assert.match(t, /^Preparativos de Dentista, em Casa: Conferir os documentos \(2026-11-02\); /);
    assert.equal(s.home.preparos.feitos[DENT].modelo, "Viagem");
    await s.advances();
    await s.refused("apagar_preparativos", { id: "calendar.pessoal|nada" }, /Não achei esses preparativos/);
    assert.equal((await s.call("apagar_preparativos", { id: DENT })).texto, "Preparativos de Dentista: 7 tarefas saíram da lista.");
    assert.equal(s.itens["todo.casa"].length, 0);
    await s.refused("apagar_preparativos", { id: DENT }, /Não achei esses preparativos/);
  });

  it("nenhuma lista com prazo: diz", async () => {
    const so = setupPrep({ listas: { "todo.mercado": ["Mercado", 7] } });
    await so.refused("preparar_compromisso", { id: EV, modelo: "Viagem" }, /Nenhuma lista do ResolvIA aceita tarefa com prazo/);
  });

  it("apagar o compromisso diz quantas tarefas ficaram e como tirar", async () => {
    const s = setupPrep();
    await s.call("preparar_compromisso", { id: EV, lista: "Casa", tarefas: [{ nome: "Separar os exames", dias_antes: 1 }] });
    await s.advances();
    const t = (await s.call("apagar_compromisso", { id: EV })).texto;
    assert.match(t, /1 tarefa dos preparativos continua no ResolvIA: pergunte se saem também \(cronologia_apagar_preparativos, id calendar\.pessoal\|dent\)\.$/);
    assert.equal((await s.call("apagar_preparativos", { id: DENT })).texto, "Preparativos de Dentista: 1 tarefa saiu da lista.");
  });
});

describe("1.250.0: o horário livre para todos (CR-P03) e o Mandar para quem é de fora (CR-P05)", () => {
  const app = { horario_livre: true, mandar_on: true, people: { Ana: { cal: "calendar.pessoal" } } };

  it("horario_livre: em dias diferentes, sem o que está na agenda da pessoa nem na da casa; a viagem ocupa, o dia todo de um dia só acompanha", async () => {
    const s = setup({ app });
    let r = await s.read("horario_livre", { de: "2026-11-02", ate: "2026-11-08", parte: "noite", minutos: 120 });
    assert.deepEqual([r.pessoas, r.minutos], [["Ana"], 120]);
    assert.deepEqual(r.horarios.map((x) => [x.data, x.dia, x.inicio, x.fim]), [["2026-11-05", "quinta", "19:00", "21:00"], ["2026-11-06", "sexta", "19:00", "21:00"], ["2026-11-07", "sábado", "19:00", "21:00"]]);
    assert.deepEqual(r.calendarios_sem_resposta, ["Fora", "Quebrado"]);
    s.evs["calendar.pessoal"].push({ uid: "niver", summary: "Aniversário da Carla", start: "2026-11-06", end: "2026-11-07" }, { uid: "jantar", summary: "Jantar", start: "2026-11-05T19:00:00-03:00", end: "2026-11-05T22:30:00-03:00" });
    r = await s.read("horario_livre", { pessoas: ["ana"], de: "2026-11-05", ate: "2026-11-06", parte: "noite", minutos: 90, quantos: 1 });
    assert.deepEqual(r.horarios, [{ data: "2026-11-06", dia: "sexta", inicio: "19:00", fim: "20:30", no_dia: ["Aniversário da Carla"] }]);
    s.store.setApp({ away: { from: "2026-11-05", to: "2026-11-08" } });
    r = await s.read("horario_livre", {});
    assert.deepEqual([r.horarios, /Nenhum horário livre/.test(r.aviso)], [[], true], "com ninguém em casa, nada");
  });

  it("horario_livre: recusa o que não serve; desligado, sai da lista e diz como ligar", async () => {
    const s = setup({ app });
    const refusal = (args, re) => assert.rejects(s.call("horario_livre", args), re);
    await refusal({ pessoas: ["Zeca"] }, /Zeca não tem calendário no CronologIA\. Têm: Ana\./);
    await refusal({ minutos: 5 }, /minutos: de 15 a 1440/);
    await refusal({ parte: "madrugada" }, /manha, tarde ou noite/);
    await refusal({ de: "2026-11-05", ate: "2026-11-04" }, /antes do começo/);
    await refusal({ de: "2026-11-05", ate: "2028-11-04" }, /até 366 dias/);
    s.store.setApp({ people: null });
    s.store.setCalendar("calendar.pessoal", { name: "Pessoal" });
    await refusal({}, /Nenhuma pessoa tem calendário/);
    assert.match((await s.call("mudar_opcoes", { achar_horario_livre: false, mandar_para_fora: false })).texto, /Achar um horário livre desligado; Mandar para quem é de fora desligado/);
    await refusal({}, /está desligado no CronologIA/);
    assert.ok(!s.f.listItems().some((t) => ["horario_livre", "mandar_compromisso"].includes(t.nome)));
    await assert.rejects(s.call("mandar_compromisso", { id: "x" }), /está desligado no CronologIA/);
  });

  it("mandar_compromisso: a mensagem com o mapa e o link da agenda; as observações só quando a pessoa quer", async () => {
    const s = setup({ app });
    const id = (await s.read("agenda", { de: "2026-11-03", ate: "2026-11-03", busca: "dentista" })).eventos[0].id;
    const r = await s.read("mandar_compromisso", { id });
    assert.match(r.mensagem, /^\*Dentista\*\nTerça, 3 de novembro, das 15:00 às 16:00\nClínica Sorriso\n\nMapa: https:\/\/www\.google\.com\/maps/);
    assert.ok(!r.mensagem.includes("Levar o cartão") && /tem observações/.test(r.aviso));
    assert.equal(decodeURIComponent(r.abrir_whatsapp.split("?text=")[1]), r.mensagem);
    const with_ = await s.read("mandar_compromisso", { id, com_observacoes: true });
    assert.ok(with_.mensagem.includes("\n\nLevar o cartão\n\n") && !with_.aviso);
    const labelText = (await s.read("agenda", { de: "2026-11-02", ate: "2026-11-02", busca: "lixo" })).eventos[0].id;
    await assert.rejects(s.call("mandar_compromisso", { id: labelText }), /Só um compromisso/);
  });
});

describe("os remédios da viagem (1.255.0, CR-V02)", () => {
  // hoje, na casa de mentira: 2/11/2026, uma segunda; o Beto toma 1 gota por dia (8h) e a Mel, a cápsula do domingo
  const dose = (uid, summary, who, day, time, more = {}) => ({ uid, summary, start: `${day}T${time}:00-03:00`, end: `${day}T${time.slice(0, 2)}:59:00-03:00`, recurrence_id: `${uid}-${day}`, rrule: "FREQ=DAILY", description: `#remédio\nDose: 1 cápsula\nQuem toma: ${who}`, ...more });
  const home = (on = true) => {
    const s = setup({ app: { mala_on: on || null, people: { Beto: {}, Mel: { pet: true }, Rex: { pet: true } } } });
    const l = s.evs["calendar.casa"];
    for (let d = 3; d <= 30; d++) l.push(dose("ome", "Ômega 3", "Ana", `2026-11-${String(d).padStart(2, "0")}`, "08:00"));
    l.push(dose("art", "Condroitina", "Mel", "2026-11-08", "10:00"), dose("dip", "Dipirona", "Ana", "2026-10-20", "10:00", { recurrence_id: undefined, rrule: undefined }));
    s.evs["calendar.pessoal"].push({ uid: "praia", summary: "Praia", start: "2026-11-06T14:00:00-03:00", end: "2026-11-09T12:00:00-03:00" });
    s.store.setStock("omega 3|ana", { nome: "Ômega 3", quem: "Ana", tem: 5 });
    return s;
  };
  it("a viagem pelo id: quem vai, quanto levar, quanto falta e os de vez em quando", async () => {
    const s = home();
    const id = (await s.read("agenda", { de: "2026-11-06", ate: "2026-11-06", busca: "praia" })).eventos[0].id;
    const r = await s.read("remedios_da_viagem", { id });
    assert.deepEqual([r.viagem, r.saida, r.volta, r.dias, r.dias_de_reserva], ["Praia", "2026-11-06 14:00", "2026-11-09 12:00", 4, 2]);
    // o calendário é da Ana (o nome dele): só ela. 3, 4, 5 e 6 antes da saída; 7, 8 e 9 na viagem; 10 e 11 de reserva
    assert.deepEqual(r.pessoas, [{ nome: "Ana", remedios: [{ remedio: "Ômega 3", leve: "3 cápsulas, e 2 de reserva", doses: 3, doses_de_reserva: 2, em_casa: "Em casa na saída: 1", faltam: 4, aviso: "Faltam 4" }] }]);
    assert.deepEqual(r.de_vez_em_quando, [{ remedio: "Dipirona", quem: "Ana" }]);
    const other = await s.read("remedios_da_viagem", { id, pessoas: ["mel", "Beto", "rex"], reserva: 0 });
    // só a Mel tem dose nos dias 8 e 9, e quem foi pedida é a Ana: nada da Mel na resposta
    s.evs["calendar.casa"].splice(0, 99, ...s.evs["calendar.casa"].filter((x) => x.uid === "art"));
    const so = await s.read("remedios_da_viagem", { id, pessoas: ["Ana"] });
    assert.deepEqual([so.pessoas, so.sem_dose_na_viagem, so.de_vez_em_quando], [[], ["Ana"], undefined]);
    assert.deepEqual([other.pessoas, other.sem_dose_na_viagem, other.de_vez_em_quando], [[{ nome: "Mel", remedios: [{ remedio: "Condroitina", leve: "1 cápsula", doses: 1, doses_de_reserva: 0 }] }], ["Beto", "Rex"], undefined]);
  });
  it("o que a pessoa marcou na janela vale, e a ferramenta não muda nada", async () => {
    const s = home();
    const { malas: packings } = s.home;
    packings.guarda(packings.ofEvent("calendar.pessoal", s.evs["calendar.pessoal"].at(-1)), { quem: ["Ana", "Mel"], reserva: 0 });
    packings.guarda(packings.ofEvent("calendar.pessoal", s.evs["calendar.pessoal"].at(-1)), { item: "omega 3|ana", total: 3 });
    packings.guarda(packings.ofEvent("calendar.pessoal", s.evs["calendar.pessoal"].at(-1)), { item: "dipirona|ana", total: 0 });
    const before = JSON.stringify(packings.todas);
    const id = "calendar.pessoal|praia|2026-11-06T14:00:00-03:00";
    const r = await s.read("remedios_da_viagem", { id });
    assert.deepEqual(r.pessoas.map((p) => [p.nome, p.remedios[0].na_mala]), [["Ana", true], ["Mel", undefined]]);
    assert.deepEqual([r.dias_de_reserva, r.de_vez_em_quando[0].na_mala], [0, true]);
    assert.equal((await s.read("remedios_da_viagem", { id, reserva: 1 })).pessoas[0].remedios[0].na_mala, undefined, "com reserva, o que foi não chega");
    assert.equal(JSON.stringify(packings.todas), before);
  });
  it("de e ate, ou os Dias fora; os dias inteiros", async () => {
    const s = home();
    const r = await s.read("remedios_da_viagem", { de: "2026-11-07", ate: "2026-11-09", reserva: 1 });
    assert.deepEqual([r.viagem, r.saida, r.volta, r.dias, r.pessoas.map((p) => p.nome), r.pessoas[0].remedios[0].leve], ["Viagem", "2026-11-07", "2026-11-09", 3, ["Ana", "Mel"], "3 cápsulas, e 1 de reserva"]);
    await s.refused("remedios_da_viagem", {}, /Não há Dias fora marcados/);
    s.store.setApp({ away: { from: "2026-11-08", to: "2026-11-10", ferias: true } });
    assert.deepEqual([(await s.read("remedios_da_viagem")).viagem, (await s.read("remedios_da_viagem")).dias], ["Férias", 3]);
  });
  it("o que não vale é dito, e desligada ela sai da lista", async () => {
    const s = home();
    for (const [a, re] of [[{ de: "2026-11-07" }, /Diga de e ate/], [{ de: "2026-11-07", ate: "2026-11-03" }, /vem antes da saída/], [{ de: "2026-10-01", ate: "2026-10-05" }, /já passou/], [{ de: "2026-11-07", ate: "2026-11-09", reserva: 40 }, /de 0 a 30/], [{ de: "2026-11-07", ate: "2026-11-09", pessoas: [] }, /quem vai/], [{ de: "2026-11-07", ate: "2026-11-09", pessoas: ["Zeca"] }, /não é uma pessoa da casa/]]) await s.refused("remedios_da_viagem", a, re);
    assert.equal((await s.call("mudar_opcoes", { remedios_da_viagem: false })).texto, "Opções mudadas: Remédios da viagem desligados.");
    assert.ok(!s.f.listItems().some((t) => t.nome === "remedios_da_viagem"));
    await s.refused("remedios_da_viagem", {}, /estão desligados no CronologIA/);
    assert.equal((await s.call("mudar_opcoes", { remedios_da_viagem: true })).texto, "Opções mudadas: Remédios da viagem ligados.");
    assert.equal((await s.read("opcoes")).opcoes.remedios_da_viagem, true);
  });
});

describe("contar os dias (1.253.0, CR-L02)", () => {
  // hoje, na casa de mentira: 2/11/2026; o relógio do Contagens também
  const home = (on = true) => {
    const s = setup({ app: { contagem_on: on } });
    s.home.contagem.hoje = () => "2026-11-02";
    return s;
  };
  it("põe, troca a figura, aparece no resumo e para", async () => {
    const s = home();
    const id = (await s.read("agenda", { de: "2026-11-03", ate: "2026-11-03", busca: "dentista" })).eventos[0].id;
    assert.equal((await s.call("contar_os_dias", { id })).texto, "Contando os dias para Dentista (2026-11-03, Especial): Falta 1 dia");
    assert.match((await s.call("contar_os_dias", { id, figura: "festa" })).texto, /Festa/);
    s.home.index = null;
    const { contagens: countdowns } = await s.read("resumo");
    assert.deepEqual(countdowns.map((c) => [c.nome, c.data, c.falta]), [["Dentista", "2026-11-03", "Falta 1 dia"]]);
    assert.equal((await s.call("contar_os_dias", { id, parar: true })).texto, "Parou de contar os dias para Dentista.");
    assert.equal((await s.call("contar_os_dias", { id, parar: true })).texto, "Dentista já não estava contando os dias.");
  });
  it("recusa uma rotina; desligado, sai da lista e diz como ligar", async () => {
    const s = home();
    const labelText = (await s.read("agenda", { de: "2026-11-02", ate: "2026-11-02", busca: "lixo" })).eventos[0].id;
    await assert.rejects(s.call("contar_os_dias", { id: labelText }), /só dos compromissos/);
    assert.match((await s.call("mudar_opcoes", { contar_os_dias: false })).texto, /Contar os dias desligado/);
    assert.ok(!s.f.listItems().some((t) => t.nome === "contar_os_dias"));
    await assert.rejects(s.call("contar_os_dias", { id: labelText }), /está desligado no CronologIA/);
  });
});

describe("carro pelos quilômetros (1.251.0, CR-P04)", () => {
  // hoje, na casa de mentira: 2/11/2026
  const setupCar = () => setup({ app: { carros_on: true } });
  const BY_CAR = ["carros", "anotar_quilometros"];
  const withCar = async (s) => {
    await s.call("anotar_quilometros", { carro: "Carro da Ana", km: 44000, novo: true });
    s.store.data.carros[0].leituras = [{ em: "2026-10-03", km: 42000 }, { em: "2026-11-02", km: 44000 }];
  };

  it("desligado: nem as ferramentas nem os campos; a opção liga", async () => {
    const s = setup();
    const props = (name) => Object.keys(s.f.listItems().find((t) => t.nome === name).entrada.properties);
    assert.ok(!s.f.listItems().some((t) => BY_CAR.includes(t.nome)));
    assert.ok(!props("criar_compromisso").includes("a_cada_km") && !props("marcar_feito").includes("km"));
    await s.refused("carros", {}, /ligue com cronologia_mudar_opcoes, carro_pelos_quilometros true/);
    assert.equal((await s.call("mudar_opcoes", { carro_pelos_quilometros: true })).texto, "Opções mudadas: o carro pelos quilômetros ligado.");
    assert.equal((await s.read("opcoes")).opcoes.carro_pelos_quilometros, true);
    assert.ok(BY_CAR.every((n) => s.f.listItems().some((t) => t.nome === n)));
    assert.ok(["a_cada_km", "carro", "km_ultima_vez"].every((n) => props("criar_compromisso").includes(n) && props("editar_compromisso").includes(n)));
    assert.ok(props("marcar_feito").includes("km"));
    assert.equal((await s.call("mudar_opcoes", { carro_pelos_quilometros: false })).texto, "Opções mudadas: o carro pelos quilômetros desligado.");
  });

  it("anotar: o carro novo, a leitura de cada dia, apagar e o que não vale", async () => {
    const s = setupCar();
    await s.refused("anotar_quilometros", { km: 5 }, /Nenhum carro cadastrado/);
    await s.refused("anotar_quilometros", { km: 5, novo: true }, /Diga o nome do carro novo/);
    await s.refused("anotar_quilometros", { carro: "Solaris", novo: true }, /Diga os quilômetros do painel do carro novo/);
    await s.refused("anotar_quilometros", { carro: "Solaris", km: -1, novo: true }, /km|painel/);
    assert.equal((await s.call("anotar_quilometros", { carro: "Carro da Ana", km: 44000, novo: true })).texto, "Carro da Ana: carro novo, com 44.000\u00a0km.");
    assert.equal((await s.call("anotar_quilometros", { km: 43000, dia: "2026-10-20" })).texto, "Carro da Ana: 43.000\u00a0km em 20/10/2026.");
    await s.refused("anotar_quilometros", { km: 42000 }, /Em 20\/10\/2026 o painel marcava 43\.000/);
    await s.refused("anotar_quilometros", { carro: "Solaris", km: 1 }, /Qual carro\? Os da casa: Carro da Ana/);
    await s.refused("anotar_quilometros", { km: 45000, dia: "2026-11-20" }, /dia/);
    assert.equal((await s.call("anotar_quilometros", { dia: "2026-10-20", apagar: true })).texto, "Carro da Ana: apagada a leitura de 20/10/2026, 43.000\u00a0km.");
    await s.refused("anotar_quilometros", { dia: "2026-10-20", apagar: true }, /já não está na lista/);
    await s.refused("anotar_quilometros", { carro: "Carro da Ana", km: 1, novo: true }, /Já existe um carro/);
  });

  it("a manutenção: criada pelo que vier primeiro, vista, editada e feita com os quilômetros", async () => {
    const s = setupCar();
    await s.refused("criar_compromisso", { titulo: "Troca de óleo", tipo: "manutencao", a_cada_km: 10000 }, /Nenhum carro cadastrado/);
    await withCar(s);
    const newItem = { titulo: "Troca de óleo", tipo: "manutencao", a_cada: "1 ano", ultima_vez: "2026-10-03", carro: "carro da ana" };
    await s.refused("criar_compromisso", newItem, /carro e km_ultima_vez vão com o a_cada_km/);
    await s.refused("criar_compromisso", { ...newItem, a_cada_km: 50 }, /a_cada_km/);
    await s.refused("criar_compromisso", { ...newItem, a_cada_km: 10000, carro: "Solaris" }, /Qual carro/);
    await s.call("criar_compromisso", { ...newItem, a_cada_km: 10000 });
    const e = Object.values(s.evs).flat().find((x) => x.summary === "Troca de óleo");
    assert.equal(e.start, "2027-03-02", "42.000 mais 10.000, a 2.000 por mês, chega antes de um ano");
    assert.match(e.description, /Quilômetros: 10\.000 km\nCarro: Carro da Ana\nFeita com: 42\.000 km/);
    s.home.tracked.get("calendar.casa").events = s.evs["calendar.casa"];
    s.home.rebuild();
    const cal = Object.keys(s.evs).find((c) => s.evs[c].includes(e));
    const id = `${cal}|${e.uid}|2027-03-02`;
    const c = (await s.read("carros")).carros[0];
    assert.deepEqual([c.nome, c.quilometros, c.lidos_em, c.hoje_cerca_de], ["Carro da Ana", 44000, "2026-11-02", 44000]);
    if (cal === "calendar.casa") {
      assert.deepEqual(c.manutencoes, [{ nome: "Troca de óleo", proxima: "2027-03-02", a_cada: "1 ano ou 10.000 km", ate_km: 52000, faltam_km: 8000, vence_pelos: "quilômetros" }]);
      const r = (await s.read("resumo")).manutencao.find((m) => m.nome === "Troca de óleo");
      assert.deepEqual([r.a_cada, r.carro, r.faltam_km, r.vence_pelos], ["1 ano ou 10.000 km", "Carro da Ana", 8000, "quilômetros"]);
    }
    await s.refused("editar_compromisso", { id, carro: "Solaris" }, /Qual carro/);
    await s.call("editar_compromisso", { id, a_cada_km: 5000 });
    const now = () => Object.values(s.evs).flat().find((x) => x.uid === e.uid);
    assert.equal(now().start, "2026-12-17");
    await s.refused("marcar_feito", { id: `${cal}|${e.uid}|2026-12-17`, km: 10 }, /o painel marcava/);
    await s.call("marcar_feito", { id: `${cal}|${e.uid}|2026-12-17`, km: 44100 });
    assert.match(now().description, /Feita com: 44\.100 km/);
    assert.ok(now().start > "2027-01-01" && now().start < "2027-02-01", now().start);
    const day = now().start;
    await s.call("editar_compromisso", { id: `${cal}|${e.uid}|${day}`, a_cada_km: 0 });
    assert.doesNotMatch(now().description, /Quilômetros/);
    assert.equal(now().start, "2027-11-02", "só o tempo: um ano depois da última vez");
    await s.refused("marcar_feito", { id: `${cal}|${e.uid}|2027-11-02`, km: 44200 }, /não conta os quilômetros/);
  });
});

describe("o carro que saiu da lista (1.254.0, o «Vendeu?» do InventarIA)", () => {
  const leaves = /^(.+): fora da lista\..* Para desfazer: cronologia_anotar_quilometros, carro ([a-z0-9]+), voltar_carro true\.$/;
  it("tira com o caminho de volta, volta pelo id ou pelo nome, e pergunta qual quando dois têm o mesmo", async () => {
    const s = setup({ app: { carros_on: true } });
    await s.refused("anotar_quilometros", { tirar_carro: true }, /Diga qual carro sai/);
    await s.refused("anotar_quilometros", { voltar_carro: true }, /Nenhum carro que saiu da lista nos últimos 30 dias/);
    const strip = async () => {
      await s.call("anotar_quilometros", { carro: "Solaris", km: 9000, novo: true });
      const { texto: text } = await s.call("anotar_quilometros", { carro: "solaris", tirar_carro: true });
      assert.match(text, leaves);
      return leaves.exec(text)[2];
    };
    const one = await strip();
    const ids = () => s.store.data.carros.map((x) => x.id);
    assert.deepEqual(ids(), []);
    await s.refused("anotar_quilometros", { carro: "Carro da Ana", voltar_carro: true }, /Não achei Carro da Ana entre os carros que saíram da lista nos últimos 30 dias\. Cadastre de novo com novo true/);
    assert.equal((await s.call("anotar_quilometros", { carro: "solaris", voltar_carro: true })).texto, "Solaris: de volta na lista, com as leituras.");
    assert.deepEqual([ids(), s.store.data.carros[0].leituras[0].km], [[one], 9000]);
    await s.call("anotar_quilometros", { carro: one, tirar_carro: true });
    const two = await strip();
    await s.refused("anotar_quilometros", { carro: "Solaris", voltar_carro: true }, new RegExp(`Qual deles volta\\? Solaris, que saiu em 02/11/2026 \\(id ${one}\\); Solaris, que saiu em 02/11/2026 \\(id ${two}\\)\\. Mande o id em carro`));
    await s.call("anotar_quilometros", { carro: one, voltar_carro: true });
    assert.deepEqual(ids(), [one]);
    await s.refused("anotar_quilometros", { carro: two, voltar_carro: true }, /Já existe um carro com o nome Solaris/);
  });
});

describe("Como se faz (1.254.0, ME-Q02)", () => {
  const props = (s, name) => Object.keys(s.f.listItems().find((t) => t.nome === name).entrada.properties);
  const ofRecord = async (s, name) => (await s.read("cadastros")).cadastrados.find((x) => x.nome === name);
  it("desligado, o campo some das ferramentas e é recusado; a opção liga", async () => {
    const s = setup();
    assert.ok(!props(s, "criar_compromisso").includes("como_se_faz") && !props(s, "editar_compromisso").includes("como_se_faz"));
    assert.ok(props(s, "mudar_opcoes").includes("como_se_faz"), "aqui ele é a opção que liga");
    await s.refused("criar_compromisso", { titulo: "Regar", tipo: "rotina", como_se_faz: "f2" }, /O Como se faz está desligado no CronologIA \(ligue com cronologia_mudar_opcoes, como_se_faz true\)/);
    assert.equal((await s.call("mudar_opcoes", { como_se_faz: true })).texto, "Opções mudadas: Como se faz ligado.");
    assert.equal((await s.read("opcoes")).opcoes.como_se_faz, true);
    assert.ok(props(s, "criar_compromisso").includes("como_se_faz") && props(s, "editar_compromisso").includes("como_se_faz"));
    assert.equal((await s.call("mudar_opcoes", { como_se_faz: false })).texto, "Opções mudadas: Como se faz desligado.");
  });
  it("criar manda a folha; o compromisso e a conta não têm; a que não existe é dita", async () => {
    const s = setup({ app: { folhas_on: true } });
    const { texto: text } = await s.call("criar_compromisso", { titulo: "Regar a horta", tipo: "rotina", calendario: "casa", como_se_faz: "regar as plantas" });
    assert.match(text, / Como se faz: Regar as plantas\./);
    await s.refused("criar_compromisso", { titulo: "Cinema", tipo: "compromisso", data: "2026-11-05", como_se_faz: "f1" }, /como_se_faz/);
    await s.refused("criar_compromisso", { titulo: "Varrer", tipo: "rotina", calendario: "casa", como_se_faz: "Trocar a lâmpada" }, /como_se_faz: não achei a folha "Trocar a lâmpada" no MemorIA/);
  });
  it("editar só a folha não mexe na agenda; as leituras dizem qual é", async () => {
    const s = setup({ app: { folhas_on: true } });
    const r = (await s.read("cadastros")).cadastrados.find((x) => x.tipo === "Rotina da casa" && x.id.startsWith("calendar.casa|"));
    const before = s.calls.length;
    assert.match((await s.call("editar_compromisso", { id: r.id, como_se_faz: "f1" })).texto, /^Alterado: .* Como se faz: Limpar o filtro\. id: /);
    assert.equal(s.calls.length, before, "a agenda fica como está");
    assert.equal((await ofRecord(s, r.nome)).como_se_faz, "Limpar o filtro");
    assert.match((await s.call("editar_compromisso", { id: r.id, como_se_faz: "" })).texto, /Sem o Como se faz\. id: /);
    assert.equal((await ofRecord(s, r.nome)).como_se_faz, undefined);
    assert.match((await s.call("editar_compromisso", { id: r.id, como_se_faz: "f2", notas: "devagar" })).texto, /Como se faz: Regar as plantas\./);
    assert.deepEqual(s.calls.at(-1)[4].folha, { id: "f2", titulo: "Regar as plantas" }, "com outra mudança, vai no mesmo pedido");
  });
});
