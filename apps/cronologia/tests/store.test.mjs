// store.js: what the banco keeps (/data/cronologia.db) — calendar and app settings (validated), checks,
// alerts sent, the Recompensas points and Extrato, versions and imports.
import { bringOldAnswers } from "../rootfs/app/data/calendar-prefs.js";
import { at, stashes, kept, makeLog, tmpDir } from "./helpers.mjs";
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import fs from "./_source.mjs";
import path from "node:path";
import { Store, COLORS } from "../rootfs/app/data/store.js";
import { asActor } from "../rootfs/app/helpers/actor.js";
import { listVersions } from "../rootfs/app/data/data.js";

const NOW = at(2026, 11, 2, 14, 0).getTime();
const DAY = 86400000;
let dir;
let log;

beforeEach(() => {
  mock.timers.enable({ apis: ["setTimeout", "Date"], now: NOW });
  dir = tmpDir("cronologia-store-");
  log = makeLog();
});
afterEach(() => {
  mock.timers.reset();
  fs.rmSync(dir, { recursive: true, force: true });
});

const fresh = () => new Store(dir, log);
const file = () => path.join(dir, "cronologia.json");
const bank = () => path.join(dir, "cronologia.db");
const onDisk = () => kept(dir);
const writeRaw = (obj) => fs.writeFileSync(file(), JSON.stringify(obj));
const code = (fn) => {
  try {
    fn();
  } catch (e) {
    return e.code;
  }
  return null;
};

describe("Store: loading and saving", () => {
  it("starts empty when there is no file (and creates the folder)", () => {
    const sub = path.join(dir, "a", "b");
    const s = new Store(sub, log);
    assert.ok(fs.existsSync(sub));
    assert.deepEqual(s.data.calendars, {});
    assert.deepEqual(s.data.app, {});
    assert.deepEqual(s.data.checks, {});
    assert.deepEqual(s.data.kind_cals, []);
    assert.deepEqual(s.data.score.entries, []);
    assert.equal(s.data.score.current, null);
    assert.equal(log.lines.length, 0, "a missing file is not a warning");
  });
  it("revisão: a broken file stays saved beside it, and the app opens the newest previous version that opens", () => {
    fs.writeFileSync(file(), "{not json");
    const vers = path.join(dir, "versoes");
    fs.mkdirSync(vers);
    fs.writeFileSync(path.join(vers, "cronologia-20261101-100000-auto.json"), JSON.stringify({ app: { accent: "verde" }, calendars: {} }));
    fs.writeFileSync(path.join(vers, "cronologia-20261102-100000-auto.json"), "{também ruim");
    fs.writeFileSync(path.join(vers, "cronologia-20261102-110000-auto.json"), "{}"); // not a house
    const s = fresh();
    assert.equal(s.data.app.accent, "verde");
    assert.equal(s.nova, undefined, "not a new install");
    const bad = fs.readdirSync(dir).filter((f) => f.startsWith("cronologia.json.ilegivel-"));
    assert.deepEqual(bad, ["cronologia.json.ilegivel-20261102-140000"]);
    assert.equal(fs.readFileSync(path.join(dir, bad[0]), "utf8"), "{not json");
    assert.ok(log.lines.some((l) => /cronologia-20261101-100000-auto\.json/.test(l[1])));
    assert.equal(onDisk().app.accent, "verde", "written at once in its place");
    s.setApp({ view: "semana" });
    mock.timers.tick(400);
    assert.deepEqual(onDisk().app, { accent: "verde", view: "semana" }, "what is written is the house, not an empty one");
  });
  it("revisão: a broken file and no version that opens: the app starts empty and writes nothing over it until someone restores", () => {
    for (const bad of ["{not json", "null", "[]", null]) {
      fs.rmSync(dir, { recursive: true, force: true });
      fs.mkdirSync(dir);
      if (bad == null) fs.mkdirSync(file()); // a folder in its place: it can't even be copied
      else fs.writeFileSync(file(), bad);
      log.lines.length = 0;
      const s = fresh();
      assert.deepEqual(s.data.app, {});
      assert.equal(s.nova, undefined, "not a new install");
      assert.deepEqual(log.lines.map((l) => l[0]), ["warn"]);
      assert.match(log.lines[0][1], /Nenhuma versão anterior abre: nada é gravado por cima/);
      s.setApp({ view: "semana" });
      mock.timers.tick(60000);
      assert.deepEqual(fs.readdirSync(dir), ["cronologia.json"]);
      if (bad != null) assert.equal(fs.readFileSync(file(), "utf8"), bad);
      // the backup brings the alerts already sent and the tasks linked with the ResolvIA: this house has none
      s.replaceAll({ app: { accent: "verde" }, calendars: {}, sent: { dose: { targets: [], on: new Date(NOW).toISOString() } }, mirror: { "maint|calendar.casa|u1": { list: "todo.casa", uid: "t1" } } }, "antes-de-restaurar");
      assert.equal(onDisk().app.accent, "verde");
      assert.deepEqual([Object.keys(onDisk().sent), Object.keys(onDisk().mirror)], [["dose"], ["maint|calendar.casa|u1"]]);
      assert.equal(fs.readdirSync(dir).filter((f) => f.startsWith("cronologia.json.ilegivel-")).length, 1);
    }
  });
  it("save() writes 400 ms later, once, atomically; a new Store reads it back", () => {
    const s = fresh();
    s.setApp({ accent: "azul" });
    s.setApp({ view: "semana" });
    assert.equal(fs.existsSync(bank()), false, "not written yet");
    mock.timers.tick(399);
    assert.equal(fs.existsSync(bank()), false);
    mock.timers.tick(1);
    assert.deepEqual(onDisk().app, { accent: "azul", view: "semana" });
    assert.deepEqual(fs.readdirSync(dir), ["cronologia.db"], "one file, and nothing left beside it");
    const again = fresh();
    assert.deepEqual(again.prefs.app, { accent: "azul", view: "semana" });
  });
  it("prefs is {calendars, app}", () => {
    const s = fresh();
    s.setCalendar("calendar.casa", { color: "verde" });
    assert.deepEqual(s.prefs, { calendars: { "calendar.casa": { color: "verde" } }, app: {} });
  });
});

describe("Store: calendar settings", () => {
  it("name trimmed and cut, color from the palette, hidden only when true", () => {
    const s = fresh();
    s.setCalendar("calendar.casa", { name: `  ${"x".repeat(80)}  `, color: "verde", hidden: 1 });
    const c = s.data.calendars["calendar.casa"];
    assert.equal(c.name.length, 60);
    assert.equal(c.color, "verde");
    assert.equal(c.hidden, true);
  });
  it("null or an invalid value clears a field; nothing left removes the calendar", () => {
    const s = fresh();
    s.setCalendar("calendar.casa", { name: "Casa", color: "verde", hidden: true });
    s.setCalendar("calendar.casa", { color: "roxo-neon", hidden: false });
    assert.deepEqual(s.data.calendars["calendar.casa"], { name: "Casa" });
    s.setCalendar("calendar.casa", { name: "   " });
    assert.equal("calendar.casa" in s.data.calendars, false);
  });
  it("avisa: true, false or no answer", () => {
    const s = fresh();
    s.setCalendar("calendar.casa", { avisa: false });
    assert.deepEqual(s.data.calendars["calendar.casa"], { avisa: false });
    s.setCalendar("calendar.casa", { avisa: "sim" });
    assert.equal("calendar.casa" in s.data.calendars, false);
  });
  it("quem já usava: o Google e o Outlook vêm com o «já avisa», os outros sem, uma vez só", () => {
    const s = fresh();
    s.setCalendar("calendar.trabalho", { avisa: false });
    const reg = { "calendar.casa": { platform: "local_calendar" }, "calendar.ana": { platform: "google" }, "calendar.beto": { platform: "ms365_calendar" }, "calendar.trabalho": { platform: "google" } };
    assert.equal(bringOldAnswers(s, {}), false, "sem o registro, espera");
    assert.equal(bringOldAnswers(s, reg), true);
    assert.deepEqual(Object.keys(reg).map((id) => s.data.calendars[id].avisa), [false, true, true, false]);
    assert.equal(bringOldAnswers(s, { "calendar.novo": { platform: "google" } }), false);
    assert.equal("calendar.novo" in s.data.calendars, false, "o calendário novo ninguém responde pela pessoa");
    const newOne = fresh();
    newOne.setApp({ cal_perguntado: true });
    assert.equal(bringOldAnswers(newOne, reg), false, "a casa nova já nasce sem a migração");
  });
  it("fields not sent are kept", () => {
    const s = fresh();
    s.setCalendar("calendar.casa", { name: "Casa", color: "azul" });
    s.setCalendar("calendar.casa", { hidden: true });
    assert.deepEqual(s.data.calendars["calendar.casa"], { name: "Casa", color: "azul", hidden: true });
  });
  it("refuses what is not a calendar or not an object", () => {
    const s = fresh();
    assert.equal(code(() => s.setCalendar("light.sala", { name: "x" })), "invalid_format");
    assert.equal(code(() => s.setCalendar("calendar.Casa", { name: "x" })), "invalid_format");
    assert.equal(code(() => s.setCalendar("calendar.casa", null)), "invalid_format");
  });
  it("every color of the palette is accepted", () => {
    const s = fresh();
    for (const c of COLORS) {
      s.setCalendar("calendar.casa", { color: c });
      assert.equal(s.data.calendars["calendar.casa"].color, c);
    }
  });
});

describe("Store: app settings", () => {
  const set = (changes) => {
    const s = fresh();
    s.setApp(changes);
    return s.data.app;
  };
  it("Agora › Ordem dos cartões: each person their own, only the cards there are, every card in it; the default is not kept", () => {
    const o = set({ now_order: { Davi: ["todos", "meds", "nada", "todos"], Aurora: ["away", "search", "meds", "bills", "day", "memoria", "home", "todos"], "": ["day"], X: "todos", Y: [] } }).now_order;
    assert.deepEqual(o.Davi, ["away", "search", "todos", "meds", "bills", "gavisos", "now", "day", "contagem", "diarista", "vacinas", "medidas", "documentos", "preparos", "noite", "memoria", "home"], "the rest in the place they have by default");
    assert.equal("Aurora" in o || "" in o, false, "the order of always is not kept (also when it comes out the same)");
    assert.equal("X" in o || "Y" in o, false, "nothing valid: out");
    assert.equal(set({ now_order: null }).now_order, undefined);
    assert.equal(set({ now_order: "todos" }).now_order, undefined);
    // The hidden cards of Agora, each person their own (only the cards there are, no repeats; empty = unset)
    assert.deepEqual(set({ now_hidden: { Davi: ["home", "nada", "home", "meds"], Aurora: [], X: "todos" } }).now_hidden, { Davi: ["home", "meds"] });
    assert.equal(set({ now_hidden: { Aurora: ["nada"] } }).now_hidden, undefined);
    assert.equal(set({ now_hidden: null }).now_hidden, undefined);
  });
  it("1.180.0: Pagar hoje / Pagar amanhã: the id of the bill and a real day; null or nothing valid clears", () => {
    assert.deepEqual(set({ pagar_em: { "luz": "2026-11-18", "g:7": "2026-11-19", "ruim id!": "2026-11-18", data: "18/11", outra: 3 } }).pagar_em, { "luz": "2026-11-18", "g:7": "2026-11-19" });
    assert.equal(set({ pagar_em: { luz: "ontem" } }).pagar_em, undefined);
    assert.equal(set({ pagar_em: ["luz"] }).pagar_em, undefined);
    assert.equal(set({ pagar_em: "luz" }).pagar_em, undefined);
    const s = fresh();
    s.setApp({ pagar_em: { luz: "2026-11-18" } });
    s.setApp({ pagar_em: null });
    assert.equal(s.data.app.pagar_em, undefined);
  });
  it("Modo férias: two real days, the first not after the last; null clears; anything else is refused", () => {
    assert.deepEqual(set({ away: { from: "2026-11-03", to: "2026-11-07", extra: 1 } }).away, { from: "2026-11-03", to: "2026-11-07" });
    const s = fresh();
    s.setApp({ away: { from: "2026-11-03", to: "2026-11-07" } });
    s.setApp({ away: null });
    assert.equal(s.data.app.away, undefined);
    for (const away of [{ from: "2026-11-07", to: "2026-11-03" }, { from: "2026-02-30", to: "2026-03-01" }, { from: "2026-01-01", to: "2027-06-01" }, "sim"]) {
      assert.throws(() => fresh().setApp({ away }), /Datas das férias inválidas/, JSON.stringify(away));
    }
  });
  it("Cor do dia: on unless turned off (only false is kept)", () => {
    const s = fresh();
    s.setApp({ accent_daily: false });
    assert.equal(s.data.app.accent_daily, false);
    s.setApp({ accent: "azul", accent_daily: true });
    assert.deepEqual(s.data.app, { accent: "azul" }, "on is the default: nothing kept");
    s.setApp({ accent_daily: false });
    s.setApp({ accent_daily: null });
    assert.equal("accent_daily" in s.data.app, false);
    s.setApp({ accent_daily: "não" });
    assert.equal("accent_daily" in s.data.app, false);
  });
  it("simple choices are validated", () => {
    assert.deepEqual(set({ accent: "rosa", week_start: 0, view: "lista" }), { accent: "rosa", week_start: 0, view: "lista" });
    assert.deepEqual(set({ accent: "pink", week_start: 3, view: "ano" }), {});
    assert.deepEqual(set({ week_start: 1 }), { week_start: 1 });
    assert.deepEqual(set({ week_start: "1" }), {}, "only numbers");
  });
  it("as chaves que começam desligadas: só o true liga, e só ele fica guardado", () => {
    const keys = ["agenda_mudou", "tempo_on", "sair_on", "horario_livre", "mandar_on", "contagem_on", "folhas_on", "mala_on", "preparar_on", "carros_on", "chuva_vespera", "notebook_receitas"];
    for (const k of keys) assert.deepEqual([true, "sim", 1, false, null].map((v) => set({ [k]: v })), [{ [k]: true }, {}, {}, {}, {}], k);
  });
  it("entities: AI, default calendar, voice engine", () => {
    assert.deepEqual(set({ ai_entity: "ai_task.google_ai_task", default_calendar: "calendar.casa", voice_engine: "stt.home_assistant_cloud" }), {
      ai_entity: "ai_task.google_ai_task",
      default_calendar: "calendar.casa",
      voice_engine: "stt.home_assistant_cloud",
    });
    assert.deepEqual(set({ ai_entity: "conversation.x", default_calendar: "todo.x", voice_engine: "STT Cloud!" }), {});
    assert.deepEqual([set({ ai_photos: "ai_task.claude_leitura" }).ai_photos, set({ ai_photos: "conversation.x" }).ai_photos], ["ai_task.claude_leitura", undefined], "1.100.0: the AI for photos and PDFs");
    assert.deepEqual(set({ voice_engine: "" }), {}, "empty = the voice assistant's");
  });
  it("1.192.0: Opções › Feriados: on unless turned off (false; anything else removes it)", () => {
    assert.deepEqual(set({ feriados: false }), { feriados: false });
    assert.deepEqual(set({ feriados: true }), {});
    assert.deepEqual(set({ feriados: null }), {});
  });
  it("1.90.0: Placar na tela cheia: on unless turned off (false; anything else removes it)", () => {
    assert.deepEqual(set({ placar_cheia: false }), { placar_cheia: false });
    assert.deepEqual(set({ placar_cheia: true }), {});
    assert.deepEqual(set({ placar_cheia: 0 }), {}, "only false turns it off");
    const s = fresh();
    s.setApp({ placar_cheia: false });
    assert.equal(s.data.app.placar_cheia, false);
    s.setApp({ placar_cheia: null });
    assert.deepEqual(s.data.app, {});
  });
  it("on/off switches are true or removed", () => {
    const keys = ["hide_past", "gerencia_hidden", "event_details", "resolvia_on", "gerencia_on", "todo_off_calendar", "todo_undated", "todo_create_any", "who_pick", "ai_off", "sensors_on"];
    const on = set(Object.fromEntries(keys.map((k) => [k, 1])));
    for (const k of keys) assert.equal(on[k], true, k);
    const s = fresh();
    s.setApp(Object.fromEntries(keys.map((k) => [k, true])));
    s.setApp(Object.fromEntries(keys.map((k) => [k, false])));
    assert.deepEqual(s.data.app, {});
  });
  it("todo_hidden: only todo ids, no repeats, a long list whole", () => {
    assert.deepEqual(set({ todo_hidden: ["todo.casa", "todo.casa", "calendar.x", "todo.Bad", "todo.lista_2"] }).todo_hidden, ["todo.casa", "todo.lista_2"]);
    assert.equal(set({ todo_hidden: Array.from({ length: 150 }, (_, i) => `todo.l${i}`) }).todo_hidden.length, 150);
    assert.deepEqual(set({ todo_hidden: [] }), {});
    assert.deepEqual(set({ todo_hidden: "todo.casa" }), {});
  });
  it("todo_owner: list -> person name", () => {
    assert.deepEqual(set({ todo_owner: { "todo.tarefas_aurora": "  Aurora ", "todo.x": "", "light.y": "Davi" } }).todo_owner, { "todo.tarefas_aurora": "Aurora" });
    assert.deepEqual(set({ todo_owner: null }), {});
  });
  it("mirror: the list of the maintenance and the one of the routines (1.59.0; the old shape becomes the new one)", () => {
    assert.deepEqual(set({ mirror: { maint_list: "todo.casa", routine_list: "todo.rotinas" } }).mirror, { maint_list: "todo.casa", routine_list: "todo.rotinas" });
    assert.deepEqual(set({ mirror: { maint_list: "todo.casa", routine_list: "calendar.x" } }).mirror, { maint_list: "todo.casa", routine_list: null });
    assert.deepEqual(set({ mirror: { list: "todo.casa", maint: 1, routine: 0 } }).mirror, { maint_list: "todo.casa", routine_list: null });
    assert.deepEqual(set({ mirror: { list: "calendar.x", maint: true } }), {});
    assert.deepEqual(set({ mirror: { list: "bad" } }), {});
    assert.deepEqual(set({ mirror: null }), {});
  });
  it("people: pets, the person who gets the alerts of one without a phone, names trimmed; a phone of before 1.54.0 kept until migrated", () => {
    const people = set({ people: { " Aurora ": { notify: "mobile_app_celular_da_aurora" }, Mimi: { care: " Aurora ", pet: true }, Davi: { notify: "notify.x", care: 3 }, "": {}, Rex: { pet: "yes" } } }).people;
    assert.deepEqual(people, {
      Aurora: { notify: "mobile_app_celular_da_aurora" },
      Mimi: { care: "Aurora", pet: true },
      Davi: {},
      Rex: {},
    });
    assert.deepEqual(set({ people: {} }), {});
    // The calendar of the person (or false: none)
    assert.deepEqual(set({ people: { Ana: { cal: "calendar.pessoal_ana" }, Beto: { cal: false }, Davi: { cal: "sensor.x" }, Mimi: { cal: true } } }).people, { Ana: { cal: "calendar.pessoal_ana" }, Beto: { cal: false }, Davi: {}, Mimi: {} });
    assert.deepEqual([1, 3, 5, 10, "5", 0].map((n) => set({ memo_back: n }).memo_back), [1, undefined, 5, 10, undefined, undefined], "the minutes of a next sheet (3: by default)");
    assert.deepEqual([2, 45, 1440, 1441, 2.5].map((n) => set({ memo_back: n }).memo_back), [2, 45, 1440, undefined, undefined], "1.219.0: o Outro, até um dia");
  });
  it("score: participants, period, anchor, notify (on by default), manual", () => {
    const sc = set({ score: { enabled: 1, participants: [" Davi ", "Aurora", "Davi", "", ...Array.from({ length: 12 }, (_, i) => `P${i}`)], period: "quinzena", anchor: "2026-10-26", manual: 1 } }).score;
    assert.equal(sc.enabled, true);
    assert.equal(sc.participants.length, 14, "quantas pessoas a casa tiver");
    assert.deepEqual(sc.participants.slice(0, 3), ["Davi", "Aurora", "P0"]);
    assert.equal(sc.period, "quinzena");
    assert.equal(sc.anchor, "2026-10-26");
    assert.equal(sc.notify, true);
    assert.equal(sc.manual, true);
    // O Outro do O placar fecha, com o número e a unidade; com um que não vale, a semana
    const o = set({ score: { period: "outro", every: { n: "10", unit: "dias", x: 1 }, anchor: "2026-10-26" } }).score;
    assert.deepEqual([o.period, o.every, o.anchor], ["outro", { n: 10, unit: "dias" }, "2026-10-26"]);
    for (const every of [undefined, { n: 0, unit: "dias" }, { n: 25, unit: "meses" }, "10 dias"]) assert.equal(set({ score: { period: "outro", every } }).score.period, "semana");
    assert.equal("every" in set({ score: { period: "mes", every: { n: 10, unit: "dias" } } }).score, false);
    const d = set({ score: { period: "ano", anchor: "26/10/2026", notify: false } }).score;
    assert.deepEqual(d, { enabled: false, participants: [], period: "semana", anchor: null, notify: false, manual: false, remind: null, remind_to: null });
  });
  it("demerits: title, points from 1 up (sign dropped), stable ids, no repeated ids", () => {
    const list = set({
      demerits: [
        { id: "toalha1", title: " Toalha molhada na cama ", points: -5 },
        { id: "toalha1", title: "Repetido", points: 3 },
        { title: "Sem id", points: 2.6 },
        { title: "", points: 5 },
        { title: "Zero", points: 0 },
        { title: "Demais", points: 100_001 },
        null,
      ],
    }).demerits;
    assert.equal(list.length, 2);
    assert.deepEqual(list[0], { id: "toalha1", title: "Toalha molhada na cama", points: 5 });
    assert.equal(list[1].title, "Sem id");
    assert.equal(list[1].points, 3);
    assert.match(list[1].id, /^[a-z0-9]{4,16}$/);
  });
  it("alerts: meds on by default, late in minutes, caregivers are people (a phone of before 1.54.0 kept until migrated)", () => {
    assert.deepEqual(set({ alerts: { late: 45, caregivers: [" Ana ", "Ana", "mobile_app_celular_do_davi", "", 7] } }).alerts, { meds: true, late: 45, caregivers: ["Ana", "mobile_app_celular_do_davi"] });
    assert.deepEqual(set({ alerts: { meds: false, late: 17 } }).alerts, { meds: false, late: 17, caregivers: [] }, "1.219.0: o Outro, qualquer minuto");
    assert.deepEqual([1440, 1441, -1, 7.5, "x", null].map((late) => set({ alerts: { late } }).alerts.late), [1440, 30, 30, 30, 30, 0], "de 0 (não) a um dia; o resto, 30");
    assert.equal(set({ alerts: { late: "0" } }).alerts.late, 0);
  });
  it("unknown keys are ignored; null removes a key; not an object is refused", () => {
    const s = fresh();
    s.setApp({ accent: "azul", hacker: "x" });
    assert.deepEqual(s.data.app, { accent: "azul" });
    s.setApp({ accent: null });
    assert.deepEqual(s.data.app, {});
    assert.equal(code(() => s.setApp(null)), "invalid_format");
    assert.equal(code(() => s.setApp("x")), "invalid_format");
  });
});

describe("Store: Feito em parte (1.91.0)", () => {
  const iso = (d = NOW) => new Date(d).toISOString();
  it("setParts keeps 25/50/75% parts, adds them up; all done or nothing: gone", () => {
    const s = fresh();
    s.setParts("calendar.casa|name:Pano", { list: [{ frac: 0.25, entry: "e1", by: "Ana", points: 5, at: iso(), x: 1 }, { frac: 0.3, at: iso() }] });
    assert.deepEqual(s.data.parts["calendar.casa|name:Pano"], { done: 0.25, list: [{ frac: 0.25, entry: "e1", by: "Ana", points: 5, at: iso() }] });
    s.setParts("calendar.casa|name:Pano", { list: [{ frac: 0.5, at: iso() }, { frac: 0.5, at: iso() }] });
    assert.equal("calendar.casa|name:Pano" in s.data.parts, false, "100%: nothing left in part");
    s.setParts("x", { list: [{ frac: 0.75, at: iso() }] });
    s.setParts("x", null);
    assert.deepEqual(s.data.parts, {});
    assert.throws(() => s.setParts("", { list: [] }), /inválido/);
  });
  it("a part nobody finished in 30 days is forgotten", () => {
    const s = fresh();
    s.setParts("old", { list: [{ frac: 0.5, at: iso(NOW - 31 * 86400000) }] });
    s.setParts("new", { list: [{ frac: 0.5, at: iso() }] });
    assert.deepEqual(Object.keys(s.data.parts), ["new"]);
  });
  it("setCheck keeps the part and the parts (for Desfazer); a saved file brings them back; Começar do zero takes them", () => {
    const s = fresh();
    s.setCheck("k1", { by: "Ana", kind: "rotina", part: { frac: 0.5, entry: "k1|parte|1", id: "k1", x: 2 } });
    assert.deepEqual(s.data.checks.k1.part, { frac: 0.5, entry: "k1|parte|1", id: "k1" });
    s.setCheck("k2", { by: "Ana", kind: "rotina", part: { frac: 0.4 }, parts: { id: "k2", list: [{ frac: 0.75, entry: "e", by: "Ana", points: 15, at: iso() }] } });
    assert.equal("part" in s.data.checks.k2, false);
    assert.deepEqual(s.data.checks.k2.parts, { done: 0.75, list: [{ frac: 0.75, entry: "e", by: "Ana", points: 15, at: iso() }], id: "k2" });
    s.setParts("k1", { list: [{ frac: 0.5, entry: "k1|parte|1", by: "Ana", points: 10, at: iso() }] });
    s.flush();
    const again = fresh();
    assert.equal(again.data.parts.k1.done, 0.5);
    again.resetAll();
    assert.deepEqual(again.data.parts, {});
  });
});

describe("Store: checks, alerts sent, calendars with models", () => {
  it("setCheck keeps at/by/kind, Pular (skipped) and where a routine was (moved)", () => {
    const s = fresh();
    s.setCheck("k1", { by: "Davi", kind: "rotina", skipped: true, moved: { cal: "calendar.casa", uid: "u1", start: "2026-11-02", end: "2026-11-03", day: "2026-11-02", summary: "Cama", recreated: true, extra: "x" } });
    assert.deepEqual(s.data.checks.k1, {
      at: new Date(NOW).toISOString(),
      by: "Davi",
      kind: "rotina",
      skipped: true,
      moved: { cal: "calendar.casa", uid: "u1", start: "2026-11-02", end: "2026-11-03", day: "2026-11-02", summary: "Cama", recreated: true },
    });
  });
  it("1.220.1: where it went (recreated), the day it was due and a copy; a mark under another key takes its points and lines", () => {
    const s = fresh();
    s.setApp({ score: { enabled: true, participants: ["Davi", "Aurora"] } });
    s.setCheck("c|u|1", { by: "Todos", kind: "rotina", moved: { cal: "c", uid: "u", start: "2026-11-02", end: "2026-11-03", day: "2026-11-02", summary: "Cama", recreated: true, next: "2026-11-04T08:00:00-03:00", who: "D".repeat(80), due: "2026-11-01", copy: 1 } });
    const { moved } = s.data.checks["c|u|1"];
    assert.deepEqual([moved.next, moved.who.length, moved.due, moved.copy], ["2026-11-04", 80, "2026-11-01", true]);
    s.setCheck("sem", { by: "x", moved: { cal: "c", uid: "u", recreated: true, who: "" } });
    assert.deepEqual([s.data.checks.sem.moved.who, "next" in s.data.checks.sem.moved, "due" in s.data.checks.sem.moved, "copy" in s.data.checks.sem.moved], ["", false, false, false], "nobody's is kept too");
    for (const k of ["c|u|1", "c|u|1|+1", "c|u|10"]) s.addPoints({ key: k, who: "Davi", points: 5, title: "Cama", kind: "rotina" });
    s.mudaChave("c|u|1", "c|u|ontem|1");
    assert.deepEqual([Object.keys(s.data.checks), s.data.checks["c|u|ontem|1"].by], [["sem", "c|u|ontem|1"], "Todos"]);
    assert.deepEqual(s.data.score.entries.map((e) => e.key), ["c|u|ontem|1", "c|u|ontem|1|+1", "c|u|10"]);
    assert.deepEqual(s.data.score.log.map((e) => e.key), ["c|u|ontem|1", "c|u|ontem|1|+1", "c|u|10"]);
    s.mudaChave("não há", "x");
    s.mudaChave("sem", "x".repeat(601));
    assert.deepEqual(Object.keys(s.data.checks), ["sem", "c|u|ontem|1"], "one that is not there, or a key too long: as it was");
  });
  it("setCheck without skipped/moved has none; a given time is kept; long values are cut", () => {
    const s = fresh();
    s.setCheck("k", { at: "2026-11-01T10:00:00.000Z", by: "x".repeat(100), kind: "remedio-muito-longo-mesmo" });
    const c = s.data.checks.k;
    assert.equal(c.at, "2026-11-01T10:00:00.000Z");
    assert.equal(c.by.length, 100);
    assert.equal(c.kind.length, 20);
    assert.equal("skipped" in c, false);
    assert.equal("moved" in c, false);
  });
  it("setCheck(null) removes it; bad keys are refused", () => {
    const s = fresh();
    s.setCheck("k", { by: "x" });
    s.setCheck("k", null);
    assert.equal("k" in s.data.checks, false);
    assert.equal(code(() => s.setCheck("", { by: "x" })), "invalid_format");
    assert.equal(code(() => s.setCheck(5, { by: "x" })), "invalid_format");
    assert.equal(code(() => s.setCheck("k".repeat(601), { by: "x" })), "invalid_format");
  });
  it("markSent adds the stage time and merges the phones", () => {
    const s = fresh();
    s.markSent("dose", "on", ["mobile_app_a"]);
    mock.timers.tick(60000);
    s.markSent("dose", "late", ["mobile_app_a", "mobile_app_b"]);
    assert.deepEqual(s.data.sent.dose, { targets: ["mobile_app_a", "mobile_app_b"], on: new Date(NOW).toISOString(), late: new Date(NOW + 60000).toISOString() });
  });
  it("o aviso que nenhum celular recebeu: de minuto em minuto, por meia hora desde a primeira vez", () => {
    const s = fresh();
    const tries = () => {
      s.markSent("dose", "on", ["mobile_app_a"]);
      return s.received("dose", 0);
    };
    assert.equal(s.wasSent("dose"), false);
    assert.equal(tries(), true);
    assert.deepEqual([s.wasSent("dose"), s.wasSent("dose", "late"), s.wasSent("dose", "on", NOW + 59_999), s.wasSent("dose", "on", NOW + 60_000)], [true, false, true, false]);
    mock.timers.tick(29 * 60_000); // 29 minutos depois da primeira: ainda tenta
    assert.equal(tries(), true);
    assert.deepEqual([s.wasSent("dose", "on", NOW + 30 * 60_000 - 1), s.wasSent("dose", "on", NOW + 30 * 60_000)], [true, true], "espera o minuto; e, na meia hora, desiste");
    mock.timers.tick(60_000);
    assert.equal(tries(), false);
    assert.equal(s.wasSent("dose", "on", NOW + 90 * 60_000), true);
  });
  it("o que chegou num celular não sai de novo; e um passo que falhou não mexe no outro", () => {
    const s = fresh();
    s.markSent("dose", "on", ["mobile_app_a"]);
    s.received("dose", 0);
    s.markSent("dose", "late", ["mobile_app_a"]);
    assert.equal(s.received("dose", 2, "late"), false);
    assert.deepEqual([s.wasSent("dose", "late", NOW + 5 * 60_000), s.wasSent("dose", "on", NOW + 5 * 60_000)], [true, false]);
    assert.equal(s.received("dose", 1), false);
    assert.deepEqual([s.wasSent("dose", "on", NOW + 5 * 60_000), "falhou" in s.data.sent.dose], [true, false]);
    assert.equal(s.received("outra", 0), false, "o que nunca foi mandado");
  });
  it("addKindCalendar once per valid calendar", () => {
    const s = fresh();
    assert.equal(s.addKindCalendar("calendar.casa"), true);
    assert.equal(s.addKindCalendar("calendar.casa"), false);
    assert.equal(s.addKindCalendar("todo.casa"), false);
    assert.deepEqual(s.data.kind_cals, ["calendar.casa"]);
  });
});

describe("Store: points and the Extrato", () => {
  const entry = (extra = {}) => ({ key: "k1", who: "Davi", points: 10, title: "Regar", kind: "rotina", ...extra });
  const types = (s) => s.data.score.log.map((l) => l.type);

  it("new points: ganhou (or perdeu when negative), with an increasing id", () => {
    const s = fresh();
    s.addPoints(entry());
    s.addPoints(entry({ key: "k2", points: -5, title: "Toalha", kind: "demerito" }));
    assert.deepEqual(types(s), ["ganhou", "perdeu"]);
    assert.deepEqual(
      s.data.score.log.map((l) => l.id),
      [1, 2],
    );
    assert.equal(s.data.score.log_seq, 2);
    assert.equal(s.data.score.log[1].points, -5);
    assert.equal(s.data.score.entries.length, 2);
  });
  it("the same key replaces: trocou (other person), ajuste (other value), nothing when equal", () => {
    const s = fresh();
    s.addPoints(entry());
    s.addPoints(entry());
    s.addPoints(entry({ who: "Aurora" }));
    s.addPoints(entry({ who: "Aurora", points: 15 }));
    assert.deepEqual(types(s), ["ganhou", "trocou", "ajuste"]);
    assert.equal(s.data.score.log[1].from, "Davi");
    assert.equal(s.data.score.log[2].points, 5, "ajuste logs the difference");
    assert.equal(s.data.score.entries.length, 1);
    assert.equal(s.pointsByKey("k1").who, "Aurora");
  });
  it("points are rounded; only a defect passes ±100,000; texts are cut", () => {
    const s = fresh();
    s.addPoints(entry({ points: 500_000, title: "t".repeat(200) }));
    s.addPoints(entry({ key: "k2", points: -300_000 }));
    s.addPoints(entry({ key: "k3", points: 2.6 }));
    s.addPoints(entry({ key: "k4", points: "abc" }));
    assert.deepEqual(
      s.data.score.entries.map((e) => e.points),
      [100_000, -100_000, 3, 0],
    );
    assert.equal(s.pointsByKey("k1").title.length, 200);
  });
  it("removePoints: desmarcou by default, tirou from the ×, negative points; false when missing", () => {
    const s = fresh();
    s.addPoints(entry());
    s.addPoints(entry({ key: "k2" }));
    assert.equal(s.removePoints("k1"), true);
    assert.equal(s.removePoints("k2", "tirou"), true);
    assert.equal(s.removePoints("k2"), false);
    assert.deepEqual(types(s), ["ganhou", "ganhou", "desmarcou", "tirou"]);
    assert.equal(s.data.score.log[2].points, -10);
    assert.equal(s.data.score.entries.length, 0);
    assert.equal(s.pointsByKey("k1"), null);
  });
  it("voltou: Desfazer of a removal keeps the original date", () => {
    const s = fresh();
    s.addPoints(entry({ at: "2026-10-30T12:00:00.000Z" }), "voltou");
    assert.deepEqual(types(s), ["voltou"]);
    assert.equal(s.pointsByKey("k1").at, "2026-10-30T12:00:00.000Z");
  });
  it("each line says who did it (asActor) and through what", () => {
    const s = fresh();
    asActor({ by: "Aurora", via: "ResolvIA" }, () => s.addPoints(entry()));
    s.addPoints(entry({ key: "k2" }));
    assert.equal(s.data.score.log[0].by, "Aurora");
    assert.equal(s.data.score.log[0].via, "ResolvIA");
    assert.equal("by" in s.data.score.log[1], false);
    assert.equal("via" in s.data.score.log[1], false);
    const long = "Aurora Maria Antonieta de Albuquerque e Vasconcelos";
    asActor({ by: long }, () => s.addPoints(entry({ key: "k3" })));
    assert.equal(s.data.score.log[2].by, long, "o nome comprido aparece inteiro no Extrato");
  });
  it("logPage: newest first, before an id, within [from, to), without the period closes", () => {
    const s = fresh();
    for (let i = 1; i <= 5; i++) {
      s.addPoints(entry({ key: `k${i}` }));
      mock.timers.tick(DAY);
    }
    s.closePeriod({ key: "2026-11-02", start: "2026-11-02", end: "2026-11-09", totals: {}, winner: "" }, null);
    const all = s.logPage(0, 40);
    assert.deepEqual(
      all.map((l) => l.id),
      [5, 4, 3, 2, 1],
    );
    assert.deepEqual(
      s.logPage(4, 2).map((l) => l.id),
      [3, 2],
    );
    const from = NOW + DAY; // the 2nd line on
    const to = NOW + 3 * DAY; // before the 4th
    assert.deepEqual(
      s.logPage(0, 40, from, to).map((l) => l.id),
      [3, 2],
    );
    assert.equal(s.logCount(), 5);
    assert.equal(s.logCount(from, to), 2);
    assert.equal(s.data.score.log.at(-1).type, "fechou");
  });
  it("o Extrato guarda todas as linhas: as de muito antes ficam à parte, e o período as acha", () => {
    const s = fresh();
    for (let i = 0; i < 3005; i++) s.logPoints({ type: "ganhou", points: 1 });
    s.flush();
    const again = fresh();
    assert.equal(again.data.score.log.length, 3000, "nos dados de todo dia, as últimas");
    assert.equal(again.logCount(), 3005);
    assert.deepEqual(again.logPage(8, 10).map((l) => l.id), [7, 6, 5, 4, 3, 2, 1], "o Ver mais chega à primeira");
  });
});

describe("Store: prizes, periods", () => {
  it("setPrizes: shared and per person; prizeOf picks the winner's own, else the shared one", () => {
    const s = fresh();
    s.setPrizes("2026-11-02", " Pizza ", { Davi: "Jantar fora", Aurora: " Café na cama ", "": "x", Ninguem: "" });
    assert.equal(s.data.score.rewards["2026-11-02"], "Pizza");
    assert.deepEqual(s.data.score.prizes["2026-11-02"], { Davi: "Jantar fora", Aurora: "Café na cama" });
    assert.equal(s.prizeOf("2026-11-02", "Davi"), "Jantar fora");
    assert.equal(s.prizeOf("2026-11-02", "Outro"), "Pizza");
    assert.equal(s.prizeOf("2026-11-02", ""), "Pizza");
    assert.equal(s.prizeOf("2026-11-09", "Davi"), "");
    s.setPrizes("2026-11-02", "", {});
    assert.equal("2026-11-02" in s.data.score.rewards, false);
    assert.equal("2026-11-02" in s.data.score.prizes, false);
  });
  it("setPrizes updates the reward of a closed period (the winner's own)", () => {
    const s = fresh();
    s.closePeriod({ key: "2026-10-26", start: "2026-10-26", end: "2026-11-02", totals: { Davi: 30 }, winner: "Davi", reward: "" }, { key: "2026-11-02", start: "2026-11-02", end: "2026-11-09" });
    s.setPrizes("2026-10-26", "Pizza", { Davi: "Cinema" });
    assert.equal(s.data.score.history[0].reward, "Cinema");
    s.setPrizes("2026-10-26", "Pizza", {});
    assert.equal(s.data.score.history[0].reward, "Pizza");
  });
  it("setReward / setDelivered", () => {
    const s = fresh();
    s.closePeriod({ key: "2026-10-26", start: "2026-10-26", end: "2026-11-02", totals: {}, winner: "" }, null);
    s.setReward("2026-10-26", "  Sorvete ");
    assert.equal(s.data.score.history[0].reward, "Sorvete");
    s.setDelivered("2026-10-26", 1);
    assert.equal(s.data.score.history[0].delivered, true);
    assert.equal(code(() => s.setDelivered("2026-01-01", true)), "invalid_format");
    assert.equal(code(() => s.setReward("26/10", "x")), "invalid_format");
    assert.equal(code(() => s.setPrizes("x", "y")), "invalid_format");
  });
  it("setReward with no text removes the prize (this period and the closed one)", () => {
    const s = fresh();
    s.setReward("2026-11-02", "Cinema");
    assert.equal(s.data.score.rewards["2026-11-02"], "Cinema");
    s.setReward("2026-11-02", "   ");
    assert.equal("2026-11-02" in s.data.score.rewards, false);
    s.closePeriod({ key: "2026-10-26", start: "2026-10-26", end: "2026-11-02", totals: {}, winner: "Ana", reward: "Pizza" }, null);
    s.setReward("2026-10-26", "");
    assert.equal(s.data.score.history[0].reward, "");
  });
  it("closePeriod: newest first, the same key replaced, none goes away; logs fechou", () => {
    const s = fresh();
    for (let i = 0; i < 110; i++) s.closePeriod({ key: `2026-01-${String((i % 28) + 1).padStart(2, "0")}`, start: "x", end: "y", totals: {}, winner: "" }, null);
    assert.equal(s.data.score.history.length, 28, "same keys replaced");
    const t = fresh();
    for (let i = 0; i < 110; i++) {
      const d = new Date(2024, 0, 1 + i * 7);
      const key = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
      t.closePeriod({ key, start: key, end: key, totals: {}, winner: "" }, { key: "next" });
    }
    assert.equal(t.data.score.history.length, 110);
    assert.ok(t.data.score.history[0].key > t.data.score.history[1].key);
    assert.deepEqual(t.data.score.current, { key: "next" });
    const last = t.data.score.log.at(-1);
    assert.equal(last.type, "fechou");
    assert.equal(last.points, 0);
  });
});

describe("Store: pruning old data", () => {
  it("old points, Extrato lines and checks go to the old records, alerts sent go away; the prizes stay", () => {
    const iso = (ms) => new Date(ms).toISOString();
    writeRaw({
      checks: { recent: { at: iso(NOW - 10 * DAY) }, old: { at: iso(NOW - 121 * DAY) }, broken: { at: "never" }, nul: null },
      sent: { fresh: { on: iso(NOW - DAY), targets: [] }, stale: { on: iso(NOW - 4 * DAY), targets: [] }, snoozed: { on: iso(NOW - 5 * DAY), snooze_until: iso(NOW - 2 * DAY) }, none: { targets: [] } },
      score: {
        entries: [
          { key: "a", at: iso(NOW - 399 * DAY), who: "Davi", points: 1 },
          { key: "b", at: iso(NOW - 401 * DAY), who: "Davi", points: 1 },
        ],
        log: [
          { id: 1, type: "ganhou", at: iso(NOW - 401 * DAY), key: "b" },
          { id: 2, type: "ganhou", at: iso(NOW - 399 * DAY), key: "a" },
        ],
        log_seq: 2,
        rewards: { "2024-10-01": "velho", "2025-12-01": "novo" },
        prizes: { "2024-10-01": { Davi: "x" }, "2025-12-01": { Davi: "y" } },
      },
    });
    const s = fresh();
    assert.deepEqual(Object.keys(s.data.checks), ["recent"]);
    assert.deepEqual(Object.keys(s.data.sent).sort(), ["fresh", "snoozed"]);
    assert.deepEqual(
      s.data.score.entries.map((e) => e.key),
      ["a"],
    );
    assert.deepEqual(
      s.data.score.log.map((l) => l.id),
      [2],
    );
    assert.equal(s.data.score.log_seq, 2, "the sequence never goes back");
    assert.deepEqual(Object.keys(s.data.score.rewards), ["2024-10-01", "2025-12-01"]);
    assert.deepEqual(Object.keys(s.data.score.prizes), ["2024-10-01", "2025-12-01"]);
    assert.deepEqual([s.antigas.pointsFrom(NOW - 402 * DAY).map((e) => e.key), s.antigas.pointsFrom(NOW - 100 * DAY)], [["b"], []], "o Relatório de um período antigo conta com eles");
  });
});

describe("Store: o que um arquivo mexido traz de torto sai, e o resto fica", () => {
  it("as marcações sem dia, os pontos sem dono ou sem dia, as férias de outro lugar e quem não tem nome", () => {
    const when = new Date(NOW - DAY).toISOString();
    const point = { key: "k1", at: when, who: "Ana", points: 5 };
    const [split, moved] = [{ cal: "calendar.casa", starts: ["2026-11-01"] }, { cal: "calendar.casa", from: "2026-11-01", to: "2026-11-09" }];
    writeRaw({
      calendars: {},
      app: {},
      checks: { certa: { at: when, by: "Ana" }, vazia: null, texto: "feito", sem_dia: { by: "Ana" }, dia_torto: { at: "ontem" } },
      away_cal: { splits: [split, { ...split, cal: "todo.x" }, { cal: "calendar.casa" }, null], moved: [moved, { ...moved, cal: "x" }, { ...moved, to: "" }, null] },
      gente: ["Ana", " ", 7, null, " Beto "],
      score: {
        entries: [point, { ...point, key: "" }, { ...point, key: "k2", at: "ontem" }, { ...point, key: "k3", who: 9 }, null],
        prizes: { "2026-11-02": { Ana: "Cinema", Beto: " ", Davi: 3 }, "2026-11-09": { Ana: "" }, ontem: { Ana: "x" } },
      },
    });
    const { data } = fresh();
    assert.deepEqual(Object.keys(data.checks), ["certa"]);
    assert.deepEqual(data.away_cal, { splits: [split], moved: [moved] });
    assert.deepEqual(data.gente, ["Ana", "Beto"]);
    assert.deepEqual([data.score.entries.map((e) => e.key), data.score.prizes], [["k1"], { "2026-11-02": { Ana: "Cinema" } }]);
  });
  it("o que já foi avisado: 3 dias no comum, 33 no Avisar antes e 15 depois da dose na vacina", () => {
    const sent = (stage, days) => ({ targets: ["mobile_app_a"], [stage]: new Date(NOW - days * DAY).toISOString() });
    const shot = (n) => `vacina|Ana|febre|${new Date(NOW + n * DAY).toISOString().slice(0, 10)}`;
    writeRaw({
      calendars: {},
      app: {},
      sent: { novo: sent("on", 2.9), velho: sent("on", 3.1), antes_novo: sent("antes", 32.9), antes_velho: sent("antes", 33.1), [shot(-14)]: sent("on", 60), [shot(-16)]: sent("on", 60), [shot(20)]: sent("on", 60) },
    });
    assert.deepEqual(Object.keys(fresh().data.sent).sort(), ["antes_novo", "novo", shot(-14), shot(20)].sort());
  });
});

describe("Store: 1.232.4, a marca de quem fez antes do dia", () => {
  it("fica até 120 dias depois do dia dela: feita (ou paga) meses antes, não volta por fazer quando o dia chega", () => {
    const iso = (ms) => new Date(ms).toISOString();
    const day = (n) => iso(NOW + n * DAY).slice(0, 10);
    const done = { at: iso(NOW - 150 * DAY), by: "Ana" };
    writeRaw({
      checks: {
        [`calendar.casa|iptu|${day(-2)}`]: done,
        [`calendar.casa|vistoria|${day(-3)}T09:00:00-03:00`]: done,
        [`calendar.casa|velha|${day(-121)}`]: done,
        [`calendar.casa|serie|${day(0).replace(/-/g, "")}`]: done, // a vez de uma que se repete: o Home Assistant escreve 20261105
        [`calendar.casa|a-hora|${day(4).replace(/-/g, "")}T110000Z`]: done,
        [`calendar.casa|serie|${day(-122).replace(/-/g, "")}`]: done,
        "maint|calendar.casa|filtro|x": done,
      },
    });
    assert.deepEqual(Object.keys(fresh().data.checks).map((k) => k.split("|")[1]), ["iptu", "vistoria", "serie", "a-hora"]);
  });
});

describe("Store: reading a saved file (normalize)", () => {
  it("drops invalid parts and keeps the rest as is", () => {
    writeRaw({
      calendars: { "calendar.casa": { color: "whatever-was-saved" } },
      app: { anything: 1 },
      kind_cals: ["calendar.casa", "todo.x", 5],
      longe: { "calendar.casa": { dias: ["2029-12-24", "24/12/2029", 5], varrido: "ontem", outro: 1 }, "todo.x": { dias: [] }, "calendar.ruim": "x" },
      checks: [],
      score: {
        entries: [{ key: "a", at: new Date(NOW).toISOString(), who: "Davi", points: 5 }, { key: "", at: "x", who: "D" }, { key: "c", at: new Date(NOW).toISOString(), who: 5 }],
        history: [{ key: "2026-10-26" }, { key: "bad" }],
        current: { key: "2026-11-02", start: "2026-11-02", end: "2026-11-09" },
        prizes: { "2026-11-02": { Davi: "  Jantar ", Aurora: "", Num: 5 }, bad: { Davi: "x" }, "2026-11-09": {} },
        log: [],
      },
    });
    const s = fresh();
    // not strict: what was saved by the app itself is trusted
    assert.deepEqual(s.data.calendars, { "calendar.casa": { color: "whatever-was-saved" } });
    assert.deepEqual(s.data.app, { anything: 1 });
    assert.deepEqual(s.data.kind_cals, ["calendar.casa"]);
    assert.deepEqual(s.data.longe, { "calendar.casa": { dias: ["2029-12-24"], varrido: "" } }, "1.221.0: the days of the maintenance far ahead");
    assert.deepEqual(s.data.checks, {});
    assert.deepEqual(
      s.data.score.entries.map((e) => e.key),
      ["a"],
    );
    assert.deepEqual(
      s.data.score.history.map((h) => h.key),
      ["2026-10-26"],
    );
    assert.equal(s.data.score.current.key, "2026-11-02");
    assert.deepEqual(s.data.score.prizes, { "2026-11-02": { Davi: "Jantar" } });
  });
  it("before the Extrato (no log): it starts with the points already on the placar, oldest first", () => {
    const iso = (h) => new Date(NOW - h * 3600000).toISOString();
    writeRaw({ score: { entries: [{ key: "b", at: iso(1), who: "Davi", points: -3, title: "Toalha" }, { key: "a", at: iso(5), who: "Aurora", points: 10, title: "Lixo", kind: "rotina" }] } });
    const s = fresh();
    assert.deepEqual(
      s.data.score.log.map((l) => [l.id, l.type, l.key, l.who, l.points]),
      [
        [1, "ganhou", "a", "Aurora", 10],
        [2, "perdeu", "b", "Davi", -3],
      ],
    );
    assert.equal(s.data.score.log_seq, 2);
  });
  it("1.19.0 lines without a key get the key of the entry with the same person, title and time", () => {
    const t = new Date(NOW - 3600000).toISOString();
    const t2 = new Date(NOW - 3600000 + 2000).toISOString();
    writeRaw({
      score: {
        entries: [{ key: "rot|1", at: t, who: "Davi", points: 5, title: "Regar" }],
        log: [
          { id: 7, type: "ganhou", at: t2, who: "Davi", title: "Regar", points: 5 },
          { id: 8, type: "ganhou", at: t2, who: "Aurora", title: "Regar", points: 5 },
          { id: 9, type: "fechou", at: t2, points: 0 },
          { id: "x", type: "ganhou", at: t2 },
          { id: 10, type: "inventado", at: t2 },
        ],
        log_seq: 3,
      },
    });
    const s = fresh();
    assert.deepEqual(
      s.data.score.log.map((l) => [l.id, l.key || null]),
      [
        [7, "rot|1"],
        [8, null],
        [9, null],
      ],
    );
    assert.equal(s.data.score.log_seq, 9, "never behind the newest line");
  });
});

describe("Store: versions and replaceAll (import, restore)", () => {
  const versions = () => fs.readdirSync(path.join(dir, "versoes")).sort();

  it("the first save copies the previous file to versoes, then at most every 10 minutes", () => {
    const s = fresh();
    s.setApp({ accent: "azul" });
    mock.timers.tick(400); // first write: nothing to copy yet
    assert.equal(fs.existsSync(path.join(dir, "versoes")), false);
    s.setApp({ accent: "rosa" });
    mock.timers.tick(400);
    assert.equal(versions().length, 1);
    assert.match(versions()[0], /^cronologia-20261102-1400\d\d-auto\.json$/);
    assert.equal(JSON.parse(fs.readFileSync(path.join(dir, "versoes", versions()[0]), "utf8")).app.accent, "azul");
    s.setApp({ accent: "verde" });
    mock.timers.tick(400);
    assert.equal(versions().length, 1, "not again within 10 minutes");
    mock.timers.tick(10 * 60000);
    s.setApp({ accent: "lilas" });
    mock.timers.tick(400);
    assert.equal(versions().length, 2);
  });
  it("only the 3 newest versions of before are kept", () => {
    const s = fresh();
    s.setApp({ accent: "azul" });
    s.flush();
    for (let i = 0; i < 5; i++) {
      mock.timers.tick(1000);
      assert.ok(s.version(`r${i}`, true));
    }
    assert.deepEqual(
      versions().map((n) => n.replace(/^cronologia-\d{8}-\d{6}-/, "")),
      ["r2.json", "r3.json", "r4.json"],
    );
  });
  const reasons = () => versions().map((n) => n.replace(/^cronologia-\d{8}-\d{6}-?/, "").replace(/\.json$/, ""));
  it("1.176.16: an automatic copy never pushes out the copy of before Começar do zero", () => {
    const s = fresh();
    s.setApp({ accent: "azul" });
    s.flush();
    assert.ok(s.version("antes-de-zerar", true));
    for (let i = 0; i < 6; i++) {
      mock.timers.tick(1000);
      assert.ok(s.version("auto", true));
    }
    assert.deepEqual(reasons(), ["antes-de-zerar", "auto", "auto", "auto"]);
  });
  it("1.176.16: the 3 newest automatic and, apart, the 3 newest of before (importar, restaurar, zerar)", () => {
    const s = fresh();
    s.setApp({ accent: "azul" });
    s.flush();
    const made = [];
    for (const r of ["auto", "antes-de-importar", "auto", "antes-de-restaurar", "auto", "antes-de-zerar", "auto", "antes-de-importar", "auto"]) {
      mock.timers.tick(1000);
      made.push(s.version(r, true));
    }
    assert.deepEqual(versions(), [made[3], made[4], made[5], made[6], made[7], made[8]], "4 of each made: the oldest of each goes");
    assert.deepEqual(reasons(), ["antes-de-restaurar", "auto", "antes-de-zerar", "auto", "antes-de-importar", "auto"]);
    // the list (Ver versões) shows them all, newest first
    assert.deepEqual(
      listVersions(path.join(dir, "versoes")).map((v) => v.reason),
      ["auto", "antes-de-importar", "auto", "antes-de-zerar", "auto", "antes-de-restaurar"],
    );
  });
  it("1.176.16: a copy of an older install without the reason (or with another name) counts as automatic", () => {
    const s = fresh();
    s.setApp({ accent: "azul" });
    s.flush();
    const vdir = path.join(dir, "versoes");
    fs.mkdirSync(vdir, { recursive: true });
    for (const n of ["cronologia-20261101-090000.json", "cronologia-20261101-100000.json", "cronologia-velha.json", "cronologia-20261101-110000-antes-de-importar.json"]) fs.writeFileSync(path.join(vdir, n), "{}");
    s.trimVersions();
    assert.equal(versions().length, 4, "3 automatic and 1 of before: nothing goes");
    mock.timers.tick(1000);
    s.version("auto", true);
    assert.deepEqual(versions(), ["cronologia-20261101-100000.json", "cronologia-20261101-110000-antes-de-importar.json", versions()[2], "cronologia-velha.json"]);
    assert.match(versions()[2], /^cronologia-20261102-\d{6}-auto\.json$/);
  });
  it("o relógio estava adiantado e foi acertado: a versão de agora fica, e a do futuro sai primeiro", () => {
    const s = fresh();
    s.setApp({ accent: "azul" });
    s.flush();
    const vdir = path.join(dir, "versoes");
    fs.mkdirSync(vdir, { recursive: true });
    for (const n of [1, 2, 3]) fs.writeFileSync(path.join(vdir, `cronologia-2099010${n}-090000-auto.json`), "{}");
    const name = s.version("auto", true);
    assert.deepEqual(versions(), [name, "cronologia-20990102-090000-auto.json", "cronologia-20990103-090000-auto.json"]);
  });
  it("duas cópias de antes no mesmo segundo: sai a mais velha, e não a que acabou de ser feita", () => {
    const s = fresh();
    s.setApp({ accent: "azul" });
    s.flush();
    const before = () => versions().filter((f) => f.includes("-antes-de-"));
    s.version("antes-de-importar", true);
    mock.timers.tick(1000);
    s.version("antes-de-restaurar", true);
    mock.timers.tick(1000);
    const reset = s.version("antes-de-zerar", true);
    const last = s.version("antes-de-restaurar", true);
    assert.equal(before().length, 3);
    assert.ok(before().includes(reset) && before().includes(last), before().join(", "));
  });
  it("trimVersions without the versoes folder (a new install, at start) does nothing", () => {
    const s = fresh();
    s.trimVersions();
    assert.equal(fs.existsSync(path.join(dir, "versoes")), false);
  });
  it("a version that can't be copied (versoes is not a folder): warned, null, and the save still happens", () => {
    const s = fresh();
    s.setApp({ accent: "azul" });
    s.flush();
    fs.writeFileSync(path.join(dir, "versoes"), "um arquivo no lugar da pasta");
    assert.equal(s.version("manual", true), null);
    assert.match(log.lines.at(-1)[1], /Não consegui guardar uma versão/);
    s.setApp({ accent: "rosa" });
    s.flush();
    assert.equal(onDisk().app.accent, "rosa");
  });
  it("a save that fails (the folder is gone) is logged as an error, and the data stays in memory", () => {
    const s = fresh();
    s.setApp({ accent: "azul" });
    fs.rmSync(dir, { recursive: true, force: true });
    fs.writeFileSync(dir, "um arquivo no lugar da pasta");
    s.flush({ version: false });
    assert.equal(log.lines.at(-1)[0], "error");
    assert.match(log.lines.at(-1)[1], /Não consegui salvar .*cronologia\.db/);
    assert.equal(s.data.app.accent, "azul");
    fs.rmSync(dir);
    fs.mkdirSync(dir, { recursive: true });
    s.flush({ version: false });
    assert.equal(onDisk().app.accent, "azul", "the next save works again");
  });
  it("version() with nothing saved gives null", () => {
    assert.equal(fresh().version("x", true), null);
  });
  it("replaceAll: strict checks, keeps the alerts sent and the ResolvIA links, copies the old file first", () => {
    const s = fresh();
    s.setApp({ accent: "azul" });
    s.markSent("dose", "on", ["mobile_app_a"]);
    s.data.mirror = { "maint|calendar.casa|u1": { list: "todo.casa", uid: "t1" } };
    s.data.longe = { "calendar.casa": { dias: ["2029-12-24"], varrido: "2026-12-24" } };
    s.flush();
    const out = s.replaceAll(
      {
        calendars: { "calendar.casa": { name: "Casa", color: "laranja", junk: 1 }, "calendar.bad": "x", "light.x": { name: "L" }, "calendar.vazio": { color: "nope" } },
        app: { accent: "rosa", view: "nope", people: { Ana: { notify: "mobile_app_x" } } },
        checks: { k: { at: new Date(NOW).toISOString(), by: "Ana" } },
        sent: { other: { on: new Date(NOW).toISOString() } },
        mirror: {},
        score: { entries: [{ key: "a", at: new Date(NOW).toISOString(), who: "Ana", points: 3 }] },
      },
      "antes-de-importar",
    );
    assert.equal(out, s.data);
    assert.deepEqual(s.data.calendars, { "calendar.casa": { name: "Casa", color: "laranja" } });
    assert.deepEqual(s.data.app, { accent: "rosa", people: { Ana: { notify: "mobile_app_x" } } });
    assert.deepEqual(Object.keys(s.data.sent), ["dose"], "alerts already sent stay sent");
    assert.deepEqual(Object.keys(s.data.mirror), ["maint|calendar.casa|u1"]);
    assert.deepEqual(s.data.longe, { "calendar.casa": { dias: ["2029-12-24"], varrido: "2026-12-24" } }, "1.221.0: they are of the calendars here, not of the file");
    assert.equal(s.data.score.entries.length, 1);
    assert.equal(onDisk().app.accent, "rosa", "written right away");
    const v = versions();
    assert.equal(v.length, 1);
    assert.match(v[0], /-antes-de-importar\.json$/);
    assert.equal(JSON.parse(fs.readFileSync(path.join(dir, "versoes", v[0]), "utf8")).app.accent, "azul");
  });
  it("1.254.0: a folha do Como se faz e os carros que saíram: gravados, conferidos ao abrir e apagados no Começar do zero", () => {
    const s = fresh();
    const hasLeft = new Date(Date.now() - 86400000).toISOString();
    const solaris = { id: "c2", nome: "Solaris", sensor: "", por_mes: 1000, leituras: [{ em: "2026-10-01", km: 9000 }] };
    const sheets = { "calendar.casa|u1": { id: "f1", titulo: "Limpar o filtro" } };
    s.setApp({ folhas_on: true, carros_on: true });
    s.data.folhas = { ...sheets, torta: 1 };
    s.data.carros = [{ ...solaris, id: "c1", nome: "Carro da Ana" }];
    s.data.carros_saidos = [{ ...solaris, saiu: hasLeft, pos: 1 }, { ...solaris, id: "c3", saiu: "2020-01-01T00:00:00.000Z", pos: 0 }];
    s.save();
    s.flush();
    const another = new Store(dir, makeLog());
    assert.deepEqual([another.data.app.folhas_on, another.data.folhas, another.data.carros_saidos], [true, sheets, [{ ...solaris, saiu: hasLeft, pos: 1 }]]);
    another.resetAll();
    assert.deepEqual([another.data.folhas, another.data.carros_saidos], [{}, []]);
    assert.deepEqual([another.data.app.folhas_on, another.data.carros.length], [true, 1], "as configurações ficam");
    assert.equal(another.setApp({ folhas_on: "sim" }).folhas_on ?? null, null);
  });
  it("1.255.0: os remédios da viagem: gravados, conferidos ao abrir, no arquivo trazido, e apagados no Começar do zero", () => {
    const s = fresh();
    const packings = { fora: { de: "2027-01-22", ate: "2027-01-29", reserva: 3, na: { "calcio|ana": 10 } } };
    s.setApp({ mala_on: true });
    s.data.malas = { ...packings, torta: 1 };
    s.save();
    s.flush();
    const another = new Store(dir, makeLog());
    assert.deepEqual([another.data.app.mala_on, another.data.malas], [true, packings]);
    another.resetAll();
    assert.deepEqual([another.data.app.mala_on, another.data.malas], [true, {}]);
    another.replaceAll({ version: 1, app: {}, malas: packings }, "antes-de-importar");
    assert.deepEqual(another.data.malas, packings);
    assert.equal(another.setApp({ mala_on: "sim" }).mala_on ?? null, null);
  });
  it("resetAll (Começar do zero, 1.64.0): the marks and the placar go; calendars, settings, alerts sent and vacation stay; a copy first", () => {
    const s = fresh();
    s.setCalendar("calendar.casa", { name: "Casa", color: "laranja" });
    s.setApp({ accent: "azul", demerits: [{ id: "toalha01", title: "Toalha molhada", points: 5 }] });
    s.markSent("dose", "on", ["mobile_app_a"]);
    s.data.checks = { k: { at: new Date(NOW).toISOString(), by: "Ana" } };
    s.data.away_cal = { splits: [{ cal: "calendar.casa", uid: "u1", starts: ["20261101"] }], moved: [] };
    s.data.score.entries = [{ key: "a", at: new Date(NOW).toISOString(), who: "Ana", points: 3, title: "Lixo" }];
    s.data.score.history = [{ key: "2026-10-26", winner: "Ana" }];
    s.flush();
    const out = s.resetAll();
    assert.equal(out, s.data);
    assert.deepEqual([s.data.checks, s.data.score.entries, s.data.score.history, s.data.score.log], [{}, [], [], []]);
    assert.deepEqual(s.data.calendars, { "calendar.casa": { name: "Casa", color: "laranja" } });
    assert.equal(s.data.app.accent, "azul");
    assert.equal(s.data.app.demerits.length, 1, "the deméritos are settings: they stay");
    assert.deepEqual(Object.keys(s.data.sent), ["dose"]);
    assert.equal(s.data.away_cal.splits.length, 1, "what the vacation changed in the calendars stays, to bring it back");
    // o Restaurar de um backup de antes das férias também: sem a anotação, os dias tirados não voltavam nunca
    const split = { cal: "calendar.casa", uid: "de_antes", starts: ["20260701"] };
    s.replaceAll({ app: {}, away_cal: { splits: [], moved: [] } }, "antes-de-restaurar");
    assert.deepEqual(s.data.away_cal.splits.map((x) => x.uid), ["u1"]);
    s.replaceAll({ app: {}, away_cal: { splits: [split], moved: [] } }, "antes-de-restaurar");
    assert.deepEqual(s.data.away_cal.splits.map((x) => x.uid), ["u1"], "a do arquivo é de outro dia");
    s.data.away_cal = { splits: [], moved: [] };
    s.replaceAll({ app: {}, away_cal: { splits: [split], moved: [] } }, "antes-de-restaurar");
    assert.deepEqual(s.data.away_cal.splits.map((x) => x.uid), ["de_antes"], "numa casa sem nenhuma, a do arquivo");
    const v = versions();
    assert.match(v[v.length - 1], /-antes-de-zerar\.json$/);
    assert.equal(JSON.parse(fs.readFileSync(path.join(dir, "versoes", v[v.length - 1]), "utf8")).score.entries.length, 1, "the copy has the old placar");
    assert.deepEqual(onDisk().checks, {}, "written right away");
  });
  it("1.232.4: a rotina de uma vez por fazer volta a de 7 dias antes de atualizar em diante; sem as marcas, só a de hoje", () => {
    const brand = { "calendar.casa|a|2026-10-30": { at: new Date(NOW - 3 * DAY).toISOString(), kind: "rotina" } };
    assert.equal(fresh().data.uma_vez, "2026-11-02", "uma instalação nova");
    writeRaw({ version: 1, app: {}, calendars: {}, checks: brand });
    const s = fresh();
    assert.equal(s.data.uma_vez, "2026-10-26");
    s.flush();
    mock.timers.setTime(NOW + 5 * DAY);
    const after = fresh();
    assert.equal(after.data.uma_vez, "2026-10-26", "o dia não anda");
    after.resetAll();
    assert.deepEqual([after.data.uma_vez, onDisk().uma_vez], ["2026-11-07", "2026-11-07"], "sem as marcas, as já feitas voltariam");
    after.replaceAll({ version: 1, app: {}, calendars: {}, checks: brand }, "antes-de-importar");
    assert.equal(after.data.uma_vez, "2026-10-31", "um arquivo de antes");
    after.replaceAll({ version: 1, app: {}, calendars: {}, checks: brand, uma_vez: "2026-09-30" }, "antes-de-importar");
    assert.equal(after.data.uma_vez, "2026-09-30", "o dia do arquivo");
  });

  it("resetAll(extra) (1.128.0): the copy of before keeps the events taken out of the calendars", () => {
    const s = fresh();
    s.setApp({ accent: "azul" });
    s.flush();
    const events = [{ entity_id: "calendar.casa", events: [{ uid: "u1", summary: "Lixo", start: "2026-11-02", end: "2026-11-03", rrule: "FREQ=WEEKLY" }] }];
    s.resetAll({ events });
    const v = versions();
    const copy = JSON.parse(fs.readFileSync(path.join(dir, "versoes", v[v.length - 1]), "utf8"));
    assert.deepEqual([copy.app.accent, copy.events], ["azul", events]);
    assert.equal("events" in s.data, false, "the events are not app data");
  });
  // Os eventos só saem dos calendários com a cópia deles guardada
  const events = [{ entity_id: "calendar.casa", name: "Casa", events: [{ uid: "u1", summary: "Lixo", start: "2026-11-02", end: "2026-11-03", rrule: "FREQ=WEEKLY" }] }];
  it("resetAll(extra) in an app just reinstalled (no file on the disk yet): the copy with the events is made too", () => {
    const s = fresh();
    assert.equal(fs.existsSync(bank()), false);
    s.resetAll({ events: events });
    const v = versions();
    assert.equal(v.length, 1);
    assert.deepEqual(JSON.parse(fs.readFileSync(path.join(dir, "versoes", v[0]), "utf8")).events, events);
  });
  it("without the copy of before (a full disk), nothing is swapped nor erased, and it says what to do (1.222.0: in Restaurar and Importar too)", () => {
    const s = fresh();
    s.setCheck("k", { by: "Ana" });
    s.flush();
    fs.writeFileSync(path.join(dir, "versoes"), "um arquivo no lugar da pasta");
    const noCopy = { code: "no_copy", message: "Não consegui guardar a cópia de antes. Confira se há espaço livre e tente de novo." };
    for (const swap of [() => s.resetAll({ events: events }), () => s.resetAll(), () => s.replaceAll({ app: {}, calendars: {} }, "antes-de-restaurar"), () => s.previousBackup("antes-de-importar")]) assert.throws(swap, noCopy);
    assert.deepEqual([Object.keys(s.data.checks), Object.keys(onDisk().checks)], [["k"], ["k"]]);
  });
  it("1.222.0: the copy of before is made first, takes the attachments and what was marked until the swap, and they leave with it", () => {
    const s = fresh();
    s.setCheck("k", { by: "Ana" });
    const requests = [];
    s.anexos = { copiarPara: (folder) => (requests.push(path.basename(folder)), fs.mkdirSync(folder, { recursive: true }), fs.writeFileSync(path.join(folder, "indice.json"), "{}")) };
    const name = s.previousBackup("antes-de-restaurar");
    s.setCheck("k2", { by: "Beto" }); // na hora em que os eventos voltavam
    s.replaceAll({ app: {}, calendars: {} }, "antes-de-restaurar", null, null, name);
    const versions = () => fs.readdirSync(path.join(dir, "versoes")).filter((f) => !/-auto\.json$/.test(f)).sort();
    assert.deepEqual([versions(), requests], [[name.replace("json", "anexos"), name], Array(2).fill(name.replace("json", "anexos"))]);
    assert.deepEqual([Object.keys(JSON.parse(fs.readFileSync(path.join(dir, "versoes", name), "utf8")).checks), s.data.checks], [["k", "k2"], {}]);
    for (const n of [1, 2, 3]) fs.writeFileSync(path.join(dir, "versoes", `cronologia-2999010${n}-000000-antes-de-zerar.json`), "{}");
    s.trimVersions();
    assert.equal(versions().length, 3, "a mais antiga saiu, com os anexos dela");
    // a cópia que não coube não deixa os anexos para trás, e a troca já começada segue com a primeira
    s.anexos.copiarPara = (folder) => { fs.mkdirSync(folder, { recursive: true }); throw new Error("ENOSPC"); };
    assert.throws(() => s.previousBackup("antes-de-importar"), { code: "no_copy" });
    assert.equal(versions().length, 3);
    assert.equal(s.previousBackup("antes-de-importar", null, "a-primeira.json"), "a-primeira.json");
  });
  it("replaceAll with the events that came back with another uid: the marks and the points follow them", () => {
    const s = fresh();
    const at = new Date(NOW).toISOString();
    const raw = { checks: { "calendar.casa|velho|20261102": { at, by: "Ana" }, "calendar.casa|outro|20261102": { at } }, score: { entries: [{ key: "calendar.casa|velho|20261102", at, who: "Ana", points: 3 }] } };
    const swaps = new Map([["calendar.casa|velho", { para: "calendar.casa|novo", vezes: new Map([["2026-11-02", "calendar.casa|novo|20261102T000000"]]) }]]);
    s.replaceAll(raw, "antes-de-restaurar", null, swaps);
    assert.deepEqual(Object.keys(s.data.checks), ["calendar.casa|novo|20261102T000000", "calendar.casa|outro|20261102"]);
    assert.equal(s.data.score.entries[0].key, "calendar.casa|novo|20261102T000000");
    assert.deepEqual(Object.keys(onDisk().checks), Object.keys(s.data.checks), "written right away");
  });
  it("replaceAll with garbage gives an empty app (but never throws)", () => {
    const s = fresh();
    s.setApp({ accent: "azul" });
    s.flush();
    s.replaceAll({ calendars: [], app: "x", score: 5 }, "restore");
    assert.deepEqual(s.data.app, {});
    assert.deepEqual(s.data.calendars, {});
  });
});

// A lista de tarefas que muda de id no Home Assistant (Configurações › Entidades)
describe("Store: the to-do lists by their id", () => {
  it("renameLists: the Levar and its tasks, the lists out of Agora, whose each one is and the points go to the new id", () => {
    const s = fresh();
    s.setApp({ mirror: { maint_list: "todo.casa", routine_list: "todo.rotinas" }, todo_hidden: ["todo.compras", "todo.casa"], todo_owner: { "todo.casa": "Ana", "todo.beto": "Beto" } });
    s.data.mirror = { a: { list: "todo.casa", uid: "t1" }, b: { list: "todo.rotinas", uid: "t2" } };
    s.data.ids = { r1: "todo.casa", r2: "todo.compras" };
    s.addPoints({ key: "resolvia|todo.casa|t9|2026-11-02", who: "Ana", points: 5, title: "Regar", kind: "tarefa" });
    s.addPoints({ key: "calendar.casa|todo.casa|2026-11-02", who: "Ana", points: 5, title: "Outra", kind: "rotina" });
    s.flush();
    assert.equal(s.renameLists({ "todo.outra": "todo.nova" }), false);
    // two that changed at once, one with the id the other had
    assert.equal(s.renameLists({ "todo.casa": "todo.rotinas", "todo.rotinas": "todo.dia" }), true);
    const { app, mirror, score } = s.data;
    assert.deepEqual(app.mirror, { maint_list: "todo.rotinas", routine_list: "todo.dia" });
    assert.deepEqual([app.todo_hidden, app.todo_owner], [["todo.compras", "todo.rotinas"], { "todo.rotinas": "Ana", "todo.beto": "Beto" }]);
    assert.deepEqual([mirror.a, mirror.b], [{ list: "todo.rotinas", uid: "t1" }, { list: "todo.dia", uid: "t2" }]);
    assert.deepEqual(s.data.ids, { r1: "todo.rotinas", r2: "todo.compras" });
    const keys = ["resolvia|todo.rotinas|t9|2026-11-02", "calendar.casa|todo.casa|2026-11-02"];
    assert.deepEqual([score.entries.map((e) => e.key), score.log.map((l) => l.key)], [keys, keys]);
    mock.timers.tick(500);
    assert.equal(onDisk().app.mirror.maint_list, "todo.rotinas", "saved");
    assert.equal(fresh().renameLists({ "todo.nada": "todo.x" }), false, "nothing of it here");
  });
  it("setIds: kept on the disk, checked when read, and they are of this Home Assistant (a restored file does not bring its own)", () => {
    const s = fresh();
    s.setIds({ r1: "todo.casa", r2: "todo.compras" });
    s.setIds({ r2: "todo.compras", r3: "todo.casa" }); // r1 went, and another one has its name
    assert.deepEqual(s.data.ids, { r2: "todo.compras", r3: "todo.casa" });
    s.setIds({ r2: "todo.compras" });
    assert.deepEqual(s.data.ids, { r2: "todo.compras", r3: "todo.casa" }, "one that is out for a moment stays");
    s.replaceAll({ ids: { r9: "todo.velha" }, app: {} }, "antes-de-restaurar");
    assert.deepEqual(onDisk().ids, { r2: "todo.compras", r3: "todo.casa" });
    stashes(dir, "dados", { ids: { r1: "todo.casa", "id ruim": "todo.x", r2: "calendar.casa", r3: 5 } });
    assert.deepEqual(fresh().data.ids, { r1: "todo.casa" });
  });
});
