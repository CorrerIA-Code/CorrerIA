// data/deleted.js: o que a pessoa apaga pelo app fica 30 dias nos Apagados, e o Trazer de volta põe tudo de novo no calendário: a repetição com os
// dias tirados e os mudados, quem faz, os pontos, as notas, os anexos e o que já estava marcado. A casa é a inventada (tests/live-house.mjs).
import fs from "./_source.mjs";
import path from "node:path";
import { bankOf, stashes, kept, ymd, addDaysYmd, makeLog, tmpDir } from "./helpers.mjs";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { liveHome } from "./live-house.mjs";
import { Deleted } from "../rootfs/app/data/deleted.js";

const HOME = "calendar.casa";
const today = ymd(new Date());
const day = (n) => addDaysYmd(today, n);
const as = (d, h, m = 0) => new Date(+d.slice(0, 4), +d.slice(5, 7) - 1, +d.slice(8, 10), h, m).toISOString();
const PDF = Buffer.concat([Buffer.from("%PDF-1.4\n"), Buffer.alloc(64)]);
const garbage = (extra = {}) => ({ summary: "Tirar o lixo", start: as(day(-10), 20), end: as(day(-10), 20, 15), rrule: "FREQ=DAILY", description: "#rotina\nQuem faz: Ana\nPontos: 5\nLevar para a rua", location: "Garagem", ...extra });

/** A casa com os Apagados ligados, como o server.js faz. */
function homeOfThe(options = {}) {
  const home = liveHome(options);
  const opens = home.abre;
  home.relogio = 0;
  home.abre = () => {
    opens();
    home.apagados = home.home.trocas.apagados = new Deleted({ dir: home.dir, banco: home.store.banco, log: home.log, home: home.home, arquivos: home.arquivos, nome: (id) => home.modelo.calendars[id].name, agora: () => Date.now() + home.relogio, espera: 200 });
  };
  home.abre();
  home.apagar = (name, { quando: when = "", ...more } = {}) => {
    const raw = home.vez(name, when) || home.vez(name);
    return home.home.trocas.mudar({ cal: HOME, uid: raw.uid, raw, ...(more.rid ? { rid: raw.recurrence_id } : {}), ...(more.proximos ? { proximos: true } : {}) });
  };
  /** O que o calendário mostra, sem os uids: o Home Assistant dá outros aos eventos criados. */
  home.mostra = (id = HOME) => {
    home.sincroniza();
    return home.home.tracked.get(id).events.map((e) => [e.start, e.end, e.summary, e.rrule || "", e.description || "", e.location || ""].join(" · ")).sort();
  };
  home.anexar = (e) => home.arquivos.adicionar(`${HOME}|${e.uid}`, { tipo: "manutencao", nome: "nota.pdf", titulo: e.summary, buf: PDF }).id;
  return home;
}
const pointList = (home) => home.store.data.score.entries.map((e) => [e.key, e.who, e.points]);

for (const google of [true, false]) {
  describe(`apagar e trazer de volta${google ? ", no calendário do Google" : ""}`, () => {
    it("a série inteira: os dias tirados, o mudado, os anexos, o Feito e os pontos", async () => {
      const home = homeOfThe({ google });
      home.criar(garbage());
      home.modelo.remove(HOME, { uid: home.eventos()[0].uid, recurrence_id: home.vez("Tirar o lixo", as(day(2), 20).slice(0, 10)).recurrence_id });
      home.modelo.calendars[HOME].features = 7;
      const other = home.vez("Tirar o lixo", as(day(3), 20).slice(0, 10));
      home.modelo.update(HOME, { uid: other.uid, recurrence_id: other.recurrence_id, event: { ...garbage(), rrule: undefined, start: as(day(3), 21), end: as(day(3), 21, 15) } });
      home.modelo.calendars[HOME].features = google ? 3 : 7;
      home.sincroniza();
      const was = home.eventos()[0].uid;
      const note = home.anexar({ uid: was, summary: "Tirar o lixo" });
      const occasion = home.vez("Tirar o lixo", as(today, 20).slice(0, 10));
      await home.home.check(home.chave(occasion), true, "App", "rotina", "Ana");
      const before = home.mostra();
      const wasDone = await home.apagar("Tirar o lixo");
      assert.match(wasDone.apagado, /^[a-f0-9]{12}$/);
      assert.deepEqual([home.mostra(), home.arquivos.contagens()], [[], {}], "saiu do calendário, e os anexos com ele");
      const [x] = home.apagados.lista();
      assert.deepEqual([x.id, x.summary, x.tipo, x.calendario, x.rrule, x.escopo, x.sem], [wasDone.apagado, "Tirar o lixo", "rotina", home.modelo.calendars[HOME].name, "FREQ=DAILY", undefined, undefined]);
      home.abre(); // o app reinicia: está no disco
      const r = await home.apagados.goBack([wasDone.apagado]);
      assert.deepEqual([r.voltaram, r.haviam, r.falhas, r.faltou, r.calendario], [1, 0, [], [], home.modelo.calendars[HOME].name]);
      assert.deepEqual(home.mostra(), before);
      const la = home.eventos().find((e) => e.rrule);
      assert.notEqual(la.uid, was);
      const key = home.chave(home.vez("Tirar o lixo", as(today, 20).slice(0, 10)));
      assert.ok(key.startsWith(`${HOME}|${la.uid}|`));
      assert.deepEqual([Object.keys(home.store.data.checks), pointList(home)], [[key], [[key, "Ana", 5]]]);
      assert.deepEqual(home.arquivos.lista(`${HOME}|${la.uid}`).map((a) => a.id), [note]);
      assert.deepEqual([home.apagados.lista(), fs.readdirSync(path.join(home.dir, "apagados"))], [[], []], "saiu dos Apagados");
      // o botão de um aviso que já está no celular tem a chave de antes
      assert.equal(home.home.trocas.chave(home.chave(occasion)), key);
      await assert.rejects(home.apagados.goBack([wasDone.apagado]), { code: "not_found", message: "Já voltou, ou passou dos 30 dias." });
    });

    it("um horário do remédio sai, e a receita, que é de todos, fica com os outros; com o último, ela sai", async () => {
      const home = homeOfThe({ google });
      const dose = (h) => ({ summary: "Vitamina D", start: as(day(0), h), end: as(day(0), h, 5), rrule: "FREQ=DAILY", description: "#remédio\nDose: 1\nQuem toma: Ana" });
      for (const h of [8, 14, 20]) home.criar(dose(h));
      home.sincroniza();
      const keys = home.eventos().filter((e) => e.rrule).map((e) => `${HOME}|${e.uid}`);
      const uids = [...new Set(keys)];
      assert.equal(uids.length, 3);
      const recipe = home.anexar({ uid: uids[0].split("|")[1], summary: "Vitamina D" });
      const remove = (key) => home.home.trocas.mudar({ cal: HOME, uid: key.split("|")[1], raw: home.eventos().find((e) => `${HOME}|${e.uid}` === key) });
      await remove(uids[0]);
      const now = Object.keys(home.arquivos.contagens());
      assert.equal(now.length, 1);
      assert.ok(uids.slice(1).includes(now[0]), "foi para um dos que continuam");
      assert.deepEqual(home.arquivos.lista(now[0]).map((a) => a.id), [recipe]);
      // os outros dois de uma vez: nunca volta para um que já saiu
      const last = uids.slice(1).find((k) => k !== now[0]);
      await remove(now[0]);
      assert.deepEqual(home.arquivos.lista(last).map((a) => a.id), [recipe]);
      await remove(last);
      assert.deepEqual(home.arquivos.contagens(), {}, "com o último, vai para os Apagados");
      assert.equal(home.apagados.lista().length, 3);
    });

    it("só um dia da série: volta como um evento só daquele dia, com o Feito dele e uma cópia dos anexos", async () => {
      const home = homeOfThe({ google });
      home.criar(garbage());
      home.anexar({ uid: home.eventos()[0].uid, summary: "Tirar o lixo" });
      const occasion = home.vez("Tirar o lixo", as(today, 20).slice(0, 10));
      await home.home.check(home.chave(occasion), true, "App", "rotina", "Beto");
      const howMany = home.mostra().length;
      const { apagado: deleted } = await home.apagar("Tirar o lixo", { quando: as(today, 20).slice(0, 10), rid: true });
      assert.equal(home.mostra().length, howMany - 1);
      const [x] = home.apagados.lista();
      assert.deepEqual([x.escopo, x.rrule, x.start], ["vez", undefined, occasion.start]);
      assert.equal(home.arquivos.contagens()[`${HOME}|${occasion.uid}`], 1, "os anexos continuam com a série");
      assert.equal((await home.apagados.goBack(deleted)).voltaram, 1);
      assert.equal(home.mostra().length, howMany);
      const loose = home.eventos().find((e) => e.uid !== occasion.uid);
      assert.deepEqual([loose.rrule || "", loose.summary, home.arquivos.contagens()[`${HOME}|${loose.uid}`]], ["", "Tirar o lixo", 1]);
      const key = home.chave(home.vez("Tirar o lixo", as(today, 20).slice(0, 10)));
      assert.deepEqual([Object.keys(home.store.data.checks), pointList(home)], [[key], [[key, "Beto", 5]]]);
      assert.ok(key.startsWith(`${HOME}|${loose.uid}|`), key);
      assert.equal(home.arquivos.contagens()[`${HOME}|${occasion.uid}`], 1);
    });

    it("a série inteira volta também com o que passou, mesmo com o app só com os dias de perto lidos", async () => {
      const home = homeOfThe({ google });
      home.criar(garbage({ start: as(day(-60), 20), end: as(day(-60), 20, 15) }));
      const before = home.mostra();
      const tracked = home.home.tracked.get(HOME);
      tracked.events = tracked.events.filter((e) => e.start >= as(day(-5), 0) && e.start < as(day(5), 0));
      const wasDone = await home.apagar("Tirar o lixo");
      assert.deepEqual(home.mostra(), []);
      await home.apagados.goBack([wasDone.apagado]);
      assert.deepEqual(home.mostra(), before);
    });

    it("um dia que já tinha mudado de lugar: volta onde estava, com o Feito e os pontos", async () => {
      const home = homeOfThe({ google });
      home.criar(garbage());
      const src = home.vez("Tirar o lixo", as(day(-2), 20).slice(0, 10));
      home.modelo.calendars[HOME].features = 7;
      home.modelo.update(HOME, { uid: src.uid, recurrence_id: src.recurrence_id, event: { ...garbage(), summary: "Lixo da festa", rrule: undefined, start: as(day(-1), 23), end: as(day(-1), 23, 15) } });
      home.modelo.calendars[HOME].features = google ? 3 : 7;
      home.sincroniza();
      const before = home.mostra();
      const moved = home.vez("Lixo da festa");
      await home.home.check(home.chave(moved), true, "App", "rotina", "Beto");
      const { apagado: id } = await home.apagar("Lixo da festa", { rid: true });
      assert.equal(home.mostra().length, before.length - 1);
      await home.apagados.goBack(id);
      assert.deepEqual(home.mostra(), before);
      const key = home.chave(home.vez("Lixo da festa"));
      assert.ok(!key.includes(`|${src.uid}|`), "é um evento à parte");
      assert.deepEqual([Object.keys(home.store.data.checks), pointList(home)], [[key], [[key, "Beto", 5]]]);
    });

    it("só um dia do remédio da Ana: o do Beto, com o mesmo nome e a mesma hora, não passa por ele", async () => {
      const home = homeOfThe({ google });
      const dose = (who) => ({ summary: "Vitamina D", start: as(day(-3), 8), end: as(day(-3), 8, 15), rrule: "FREQ=DAILY", description: `#remédio\nDose: 1 gota\nQuem toma: ${who}` });
      home.criar(dose("Beto"));
      home.criar(dose("Ana"));
      home.sincroniza();
      const before = home.mostra().length;
      const ana = home.home.tracked.get(HOME).events.find((e) => e.description.includes("Ana") && Date.parse(e.start) === Date.parse(as(day(1), 8)));
      const { apagado: id } = await home.home.trocas.mudar({ cal: HOME, uid: ana.uid, raw: ana, rid: ana.recurrence_id });
      assert.equal(home.mostra().length, before - 1);
      const r = await home.apagados.goBack([id]);
      assert.deepEqual([r.voltaram, r.haviam, r.falhas], [1, 0, []]);
      const back = home.mostra().filter((t) => t.startsWith(ana.start));
      assert.deepEqual(back.map((t) => /Quem toma: (\w+)/.exec(t)[1]).sort(), ["Ana", "Beto"]);
    });

    it("este e os próximos (o do Selecionar): volta de lá em diante, com o fim da série", async () => {
      const home = homeOfThe({ google });
      home.criar(garbage({ rrule: "FREQ=DAILY;COUNT=20" }));
      const before = home.mostra().map((l) => l.replace(/ · FREQ[^·]*/, ""));
      const readItems = [];
      const near = home.home.trocas.casa().perto;
      const theirs = home.home.trocas.casa;
      home.home.trocas.casa = () => ({ ...theirs(), perto: (...a) => (readItems.push(a), near(...a)) });
      const { apagado: deleted } = await home.apagar("Tirar o lixo", { quando: as(day(4), 20).slice(0, 10), rid: true, proximos: true });
      assert.deepEqual(readItems, [], "o que o app já tem lido basta");
      assert.equal(home.mostra().length, 14);
      const [x] = home.apagados.lista();
      assert.deepEqual([x.escopo, new Date(x.start).toISOString(), /UNTIL=/.test(x.rrule)], ["proximos", as(day(4), 20), true]);
      await home.apagados.goBack([deleted]);
      assert.deepEqual(home.mostra().map((l) => l.replace(/ · FREQ[^·]*/, "")), before);
      assert.equal(home.eventos().length, 2, "a parte de antes e a que voltou");
    });

    it("este e os próximos: o Feito de antes fica com a parte de antes, e o de depois segue com a que voltou", async () => {
      const home = homeOfThe({ google });
      home.criar(garbage());
      const on = (n) => home.vez("Tirar o lixo", as(day(n), 20).slice(0, 10));
      const was = home.eventos()[0].uid;
      for (const n of [-4, -1]) await home.home.check(home.chave(on(n)), true, "App", "rotina", "Ana");
      const { apagado: deleted } = await home.apagar("Tirar o lixo", { quando: as(day(-2), 20).slice(0, 10), rid: true, proximos: true });
      await home.apagados.goBack([deleted]);
      const [before, after] = [-4, -1].map((n) => home.chave(on(n)));
      assert.ok(before.startsWith(`${HOME}|${was}|`) && !after.startsWith(`${HOME}|${was}|`), `${before} e ${after}`);
      assert.deepEqual(pointList(home).sort(), [[before, "Ana", 5], [after, "Ana", 5]].sort());
      assert.deepEqual(Object.keys(home.store.data.checks).sort(), [before, after].sort());
    });

    it("de quem é a vez e a folha do Como se faz: voltam com a série inteira; um dia só não mexe nelas", async () => {
      const home = homeOfThe({ google });
      home.criar(garbage({ description: "#rotina\nQuem faz: Ana, Beto\nPontos: 5" }));
      const was = `${HOME}|${home.eventos()[0].uid}`;
      const sheet = { id: "folha12345", titulo: "O dia do lixo" };
      home.store.data.folhas[was] = sheet;
      home.store.setVez(was, { nome: "Ana", i: 0 });
      const { apagado: one } = await home.apagar("Tirar o lixo", { quando: as(day(1), 20).slice(0, 10), rid: true });
      home.store.setVez(was, { nome: "Beto", i: 1 });
      await home.apagados.goBack([one]);
      assert.deepEqual([home.store.data.vez[was].nome, home.store.data.folhas[was]], ["Beto", sheet], "a vez continua a de agora");
      const { apagado: whole } = await home.apagar("Tirar o lixo", { quando: as(day(2), 20).slice(0, 10) });
      delete home.store.data.folhas[was];
      home.store.setVez(was, null);
      await home.apagados.goBack([whole]);
      const now = home.eventos().filter((e) => e.rrule).map((e) => `${HOME}|${e.uid}`);
      assert.equal(now.length, 1);
      assert.notEqual(now[0], was);
      assert.deepEqual([home.store.data.vez[now[0]].nome, home.store.data.folhas[now[0]]], ["Beto", sheet]);
    });
  });
}

describe("o que volta, quando nem tudo é como antes", () => {
  it("um evento comum, só com o que a tela sabe dele: o calendário não respondeu a tempo", async () => {
    const home = homeOfThe({ google: false });
    home.criar({ summary: "Festa da Carla", start: as(day(500), 16), end: as(day(500), 20), location: "Salão", description: "Levar o bolo" });
    const [e] = home.eventos();
    const raw = { uid: e.uid, summary: "Festa da Carla", start: as(day(500), 16), end: as(day(500), 20), location: "Salão", description: "Levar o bolo" };
    const theirs = home.home.trocas.casa;
    home.home.trocas.casa = () => ({ ...theirs(), perto: () => new Promise(() => {}) });
    await home.home.trocas.mudar({ cal: HOME, uid: e.uid, raw });
    home.home.trocas.casa = () => ({ ...theirs(), perto: () => Promise.reject(new Error("caiu")) });
    const [x] = home.apagados.lista();
    assert.deepEqual([x.tipo, x.summary, x.start], ["evento", "Festa da Carla", raw.start]);
    home.home.trocas.casa = theirs;
    await home.apagados.goBack([x.id]);
    assert.deepEqual(home.eventos().map((v) => [v.summary, v.location, v.description]), [["Festa da Carla", "Salão", "Levar o bolo"]]);
  });

  it("ninguém sabe como ele era: sai do mesmo jeito, e os anexos com ele", async () => {
    const home = homeOfThe({ google: false });
    home.criar({ summary: "Sumido", start: as(day(500), 16), end: as(day(500), 17) });
    const [e] = home.eventos();
    const theirs = home.home.trocas.casa;
    home.home.trocas.casa = () => ({ ...theirs(), perto: async () => { throw new Error("caiu"); } });
    home.anexar(e);
    assert.deepEqual(await home.home.trocas.mudar({ cal: HOME, uid: e.uid }), { entity_id: HOME, uid: e.uid });
    assert.deepEqual([home.eventos(), home.apagados.lista(), home.arquivos.contagens()], [[], [], {}]);
    // nem um erro daqui segura o pedido
    home.criar({ summary: "Outro", start: as(day(1), 16), end: as(day(1), 17) });
    home.home.trocas.casa = theirs;
    home.home.eventosDe = () => { throw new Error("quebrou"); };
    await home.home.trocas.mudar({ cal: HOME, uid: home.eventos()[0].uid });
    assert.deepEqual([home.eventos(), home.apagados.lista(), home.log.lines.at(-1)[0]], [[], [], "warn"]);
  });

  it("o calendário recusou, ou o Home Assistant caiu: continua nos Apagados, com o porquê; depois volta uma vez só", async () => {
    const home = homeOfThe();
    home.criar(garbage());
    const { apagado: deleted } = await home.apagar("Tirar o lixo");
    for (const [how, why] of [["recusa", "o Home Assistant: failed"], ["cai", "o Home Assistant: disconnected"]]) {
      home.falhar = () => how;
      const r = await home.apagados.goBack([deleted]);
      assert.deepEqual([r.voltaram, r.falhas], [0, [{ nome: "Tirar o lixo", erro: why }]]);
      assert.equal(home.apagados.lista().length, 1);
      home.falhar = () => {};
      await home.volta();
    }
    // criou, e a resposta se perdeu: o toque de novo acha o que entrou
    home.falhar = () => "demora";
    const r = await home.apagados.goBack([deleted]);
    assert.deepEqual([r.voltaram, r.falhas, home.eventos().length, home.apagados.lista().length], [1, [], 1, 0]);
  });

  it("o calendário não existe mais: diz, e a pessoa escolhe outro", async () => {
    const home = homeOfThe();
    home.criar(garbage());
    home.anexar({ uid: home.eventos()[0].uid, summary: "Tirar o lixo" });
    const { apagado: deleted } = await home.apagar("Tirar o lixo");
    const name = home.modelo.calendars[HOME].name;
    const states = home.home.calState;
    home.home.calState = () => new Map([...states()].filter(([id]) => id !== HOME));
    const [x] = home.apagados.lista();
    assert.deepEqual([x.sem, x.calendario], [true, name]);
    assert.deepEqual((await home.apagados.goBack([deleted])).falhas, [{ nome: "Tirar o lixo", erro: `O calendário ${name} não está mais aqui. Escolha outro.` }]);
    const r = await home.apagados.goBack([deleted], "calendar.remedios");
    assert.deepEqual([r.voltaram, r.calendario, r.cals], [1, home.modelo.calendars["calendar.remedios"].name, ["calendar.remedios"]]);
    const [e] = home.eventos("calendar.remedios");
    assert.deepEqual([e.summary, home.arquivos.contagens()], ["Tirar o lixo", { [`calendar.remedios|${e.uid}`]: 1 }]);
    // o que só deixa ler também: não há onde criar
    home.home.calState = () => new Map([[HOME, { state: "off", attributes: { supported_features: 0 } }]]);
    assert.equal(home.apagados.isAccepted(HOME), false);
    home.home.calState = () => new Map();
    assert.equal(home.apagados.isAccepted(HOME), true, "o Home Assistant acabou de abrir: ainda não se sabe");
  });

  it("criou, e o calendário demora a mostrar: o Feito, os pontos e os anexos seguem quando ele mostrar", async () => {
    const home = homeOfThe();
    home.criar(garbage());
    const note = home.anexar({ uid: home.eventos()[0].uid, summary: "Tirar o lixo" });
    await home.home.check(home.chave(home.vez("Tirar o lixo", as(today, 20).slice(0, 10))), true, "App", "rotina", "Ana");
    const { apagado: deleted } = await home.apagar("Tirar o lixo");
    home.quieto = true;
    assert.equal((await home.apagados.goBack([deleted])).voltaram, 1);
    assert.deepEqual([home.apagados.lista(), home.store.data.trocas.map((t) => t.passo)], [[], ["seguir"]]);
    home.quieto = false;
    await home.volta();
    const [e] = home.eventos();
    const key = home.chave(home.vez("Tirar o lixo", as(today, 20).slice(0, 10)));
    assert.deepEqual([home.store.data.trocas, Object.keys(home.store.data.checks), pointList(home)], [[], [key], [[key, "Ana", 5]]]);
    assert.deepEqual(home.arquivos.lista(`${HOME}|${e.uid}`).map((a) => a.id), [note]);
  });

  it("o calendário demora a mostrar, e há outro com o mesmo nome: o Feito não vai para ele", async () => {
    const home = homeOfThe();
    const other = home.criar(garbage({ start: as(day(-10), 7), end: as(day(-10), 7, 15), description: "#rotina\nQuem faz: Beto\nPontos: 5" })).uid;
    home.criar(garbage());
    const find = () => home.home.tracked.get(HOME).events.find((e) => e.uid !== other && Date.parse(e.start) === Date.parse(as(today, 20)));
    const occasion = find();
    await home.home.check(home.chave(occasion), true, "App", "rotina", "Ana");
    const { apagado: deleted } = await home.home.trocas.mudar({ cal: HOME, uid: occasion.uid, raw: occasion });
    home.quieto = true;
    await home.apagados.goBack([deleted]);
    home.quieto = false;
    await home.volta();
    const key = home.chave(find());
    assert.ok(!key.startsWith(`${HOME}|${other}|`));
    assert.deepEqual([Object.keys(home.store.data.checks), pointList(home)], [[key], [[key, "Ana", 5]]]);
  });

  it("já está no calendário (um backup o trouxe, ou alguém o criou de novo): não entra em dobro", async () => {
    const home = homeOfThe();
    home.criar(garbage());
    const note = home.anexar({ uid: home.eventos()[0].uid, summary: "Tirar o lixo" });
    const { apagado: deleted } = await home.apagar("Tirar o lixo");
    home.criar(garbage());
    const r = await home.apagados.goBack([deleted]);
    assert.deepEqual([r.voltaram, r.haviam, home.eventos().length, home.arquivos.lista(`${HOME}|${home.eventos()[0].uid}`).map((a) => a.id)], [1, 1, 1, [note]]);
    // os anexos que não voltam (o disco) não seguram a série
    const without = await home.apagar("Tirar o lixo");
    home.apagados.arquivos = { porDe() { throw new Error("sem espaço"); } };
    assert.deepEqual([(await home.apagados.goBack([without.apagado])).voltaram, home.log.lines.some(([, l]) => /não voltaram: sem espaço/.test(l))], [1, true]);
    home.apagados.arquivos = home.arquivos;
    home.anexar({ uid: home.eventos()[0].uid, summary: "Tirar o lixo" });
    // um dia só
    const occasion = as(day(1), 20).slice(0, 10);
    const one = await home.apagar("Tirar o lixo", { quando: occasion, rid: true });
    home.criar(garbage({ rrule: undefined, start: as(day(1), 20), end: as(day(1), 20, 15) }));
    assert.deepEqual([(await home.apagados.goBack([one.apagado])).haviam, home.eventos().length], [1, 2]);
    // o mesmo, trazido por fora daqui (a lixeira do Google): o uid não mudou
    const was = home.eventos()[0];
    const { apagado: another } = await home.apagar("Tirar o lixo", { quando: as(day(5), 20).slice(0, 10) });
    home.modelo.calendars[HOME].events.push(was);
    home.sincroniza();
    assert.deepEqual([(await home.apagados.goBack([another])).haviam, home.arquivos.contagens()[`${HOME}|${was.uid}`]], [1, 1]);
  });

  it("um dia que saiu de uma série que depois trocou de uid: o Feito dele segue assim mesmo", async () => {
    const home = homeOfThe();
    home.criar(garbage());
    const occasion = home.vez("Tirar o lixo", as(today, 20).slice(0, 10));
    await home.home.check(home.chave(occasion), true, "App", "rotina", "Ana");
    const { apagado: deleted } = await home.apagar("Tirar o lixo", { quando: as(today, 20).slice(0, 10), rid: true });
    // no Google, mudar a série é criar outra
    const la = home.vez("Tirar o lixo", as(day(1), 20).slice(0, 10));
    await home.home.trocas.mudar({ cal: HOME, uid: la.uid, raw: la, event: garbage({ start: la.start, end: la.end, location: "Quintal" }) });
    await home.apagados.goBack([deleted]);
    const key = home.chave(home.vez("Tirar o lixo", as(today, 20).slice(0, 10)));
    assert.deepEqual([Object.keys(home.store.data.checks), pointList(home)], [[key], [[key, "Ana", 5]]]);
  });

  it("vários de uma vez (o Desfazer do Selecionar): uma leitura por calendário, e o que falhou fica", async () => {
    const home = homeOfThe({ google: false });
    const names = ["Regar as plantas", "Varrer a varanda", "Dar comida ao Rex"];
    for (const summary of names) home.criar(garbage({ summary }));
    const ids = [];
    for (const n of names) ids.push((await home.apagar(n)).apagado);
    assert.deepEqual(home.apagados.lista().map((x) => x.summary), [...names].reverse(), "o mais novo primeiro");
    home.falhar = (msg) => msg.type.endsWith("create") && msg.event.summary === "Varrer a varanda" && "recusa";
    const r = await home.apagados.goBack(ids);
    assert.deepEqual([r.voltaram, r.falhas.map((f) => f.nome), home.apagados.lista().map((x) => x.summary)], [2, ["Varrer a varanda"], ["Varrer a varanda"]]);
    assert.deepEqual(home.eventos().map((e) => e.summary).sort(), ["Dar comida ao Rex", "Regar as plantas"]);
  });

  it("um dia da série que não sai do calendário escolhido: é dito", async () => {
    const home = homeOfThe({ google: false });
    home.criar(garbage());
    home.modelo.remove(HOME, { uid: home.eventos()[0].uid, recurrence_id: home.vez("Tirar o lixo", as(day(2), 20).slice(0, 10)).recurrence_id });
    home.sincroniza();
    const { apagado: deleted } = await home.apagar("Tirar o lixo");
    home.modelo.calendars["calendar.remedios"].features = 1; // só cria
    const r = await home.apagados.goBack([deleted], "calendar.remedios");
    assert.deepEqual([r.voltaram, r.faltou.map((f) => [f.motivo, f.eventos, f.quais])], [1, [["dia_a_mais", 1, [`Tirar o lixo em ${day(2).split("-").reverse().join("/")}`]]]]);
  });
});

describe("o que entra e o que sai dos Apagados", () => {
  it("o que o app apaga por conta própria não entra: a troca do Feito e a do Salvar, no Google", async () => {
    const home = homeOfThe();
    home.criar({ summary: "Arrumar a cama", start: today, end: day(1), description: `#rotina\nQuem faz: Ana\nVolta: 2 dias depois de feita` });
    await home.home.check(home.chave(home.vez("Arrumar a cama")), true, "App", "rotina", "Ana");
    const e = home.vez("Arrumar a cama");
    await home.home.trocas.mudar({ cal: HOME, uid: e.uid, raw: e, event: { ...e, summary: "Arrumar as camas" } });
    assert.equal(home.mandadas.filter((m) => m.type.endsWith("delete")).length, 2);
    assert.deepEqual([home.apagados.lista(), home.store.banco.lerSe("apagados")], [[], {}]);
  });

  it("o calendário não deixou apagar: não entra", async () => {
    const home = homeOfThe();
    home.criar(garbage());
    home.falhar = () => "recusa";
    await assert.rejects(home.apagar("Tirar o lixo"));
    assert.deepEqual([home.apagados.lista(), home.eventos().length], [[], 1]);
  });

  it("30 dias, os 300 mais novos, o Restaurar e o Começar do zero", async () => {
    const home = homeOfThe();
    home.criar(garbage());
    home.anexar({ uid: home.eventos()[0].uid, summary: "Tirar o lixo" });
    const was = home.eventos()[0].uid;
    const { apagado: deleted } = await home.apagar("Tirar o lixo");
    const folder = path.join(home.dir, "apagados");
    fs.mkdirSync(path.join(folder, "de-ninguem"));
    home.apagados.limpa();
    assert.deepEqual([home.apagados.lista().length, fs.readdirSync(folder).sort()], [1, [deleted, "de-ninguem"].sort()], "a pasta sem dono espera os mesmos 30 dias");
    home.relogio = 30 * 86400000 + 1000;
    assert.deepEqual(home.apagados.lista(), []);
    await assert.rejects(home.apagados.goBack([deleted]), { code: "not_found" });
    home.apagados.limpa();
    assert.deepEqual([home.apagados.itens, fs.readdirSync(folder)], [[], []]);
    home.relogio = 0;
    // o Restaurar trouxe a série: ela sai daqui; o dia que saiu dela, não
    home.apagados.saiu({ cal: HOME, uid: was, series: [garbage()] });
    home.apagados.saiu({ cal: HOME, uid: was, rid: "20261225", escopo: "vez", series: [garbage({ rrule: undefined })] });
    home.apagados.voltou(new Map([[`${HOME}|${was}`, {}]]));
    assert.deepEqual(home.apagados.lista().map((x) => x.escopo), ["vez"]);
    fs.mkdirSync(path.join(folder, "de-ninguem"));
    home.apagados.zerar();
    assert.deepEqual([kept(home.dir, "apagados"), fs.readdirSync(folder)], [{ versao: 1, itens: [] }, []]);
    for (let i = 0; i < 905; i++) home.apagados.itens.push({ id: `x${i}`, em: Date.now(), cal: HOME, uid: "u", series: [garbage()] });
    home.apagados.saiu({ cal: HOME, uid: was, series: [garbage({ summary: "O mais novo" })] });
    assert.deepEqual([home.apagados.lista().length, home.apagados.lista()[0].summary], [906, "O mais novo"]);
  });

  it("o arquivo estragado e o que não parece um item: só no log, e os anexos ficam", () => {
    const dir = tmpDir();
    const log = makeLog();
    const home = { calState: () => new Map(), features: () => 7 };
    fs.mkdirSync(path.join(dir, "apagados", "abc"), { recursive: true });
    fs.writeFileSync(path.join(dir, "apagados.json"), "{estragado");
    const a = new Deleted({ dir, banco: bankOf(dir, log), log, home });
    assert.deepEqual(a.lista(), []);
    a.limpa();
    assert.ok(fs.existsSync(path.join(dir, "apagados", "abc")));
    assert.match(log.lines.filter(([how]) => how === "warn")[0][1], /apagados\.json não abriu/);
    const item = { id: "c", em: Date.now(), cal: HOME, uid: "u", series: [{ summary: "X", start: today, end: day(1) }] };
    stashes(dir, "apagados", { itens: [null, { id: "a" }, { id: "b", em: Date.now(), cal: HOME, uid: "u", series: [] }, item] });
    const b = new Deleted({ dir, banco: bankOf(dir), log, home });
    assert.deepEqual(b.lista().map((x) => [x.id, x.calendario, x.tipo]), [["c", HOME, "evento"]]);
  });

  it("o banco não respondeu ou não gravou: só no log; o que havia nele fica, e as pastas também", () => {
    const dir = tmpDir();
    const log = makeLog();
    const home = { calState: () => new Map(), features: () => 7 };
    const series = { summary: "X", start: today, end: day(1) };
    stashes(dir, "apagados", { itens: [{ id: "antes", em: Date.now(), cal: HOME, uid: "u", series: [series] }] });
    for (const d of ["antes", "outra"]) fs.mkdirSync(path.join(dir, "apagados", d), { recursive: true });
    const bank = bankOf(dir);
    const { lerSe: readIf, gravar: write } = bank;
    bank.lerSe = () => {
      throw new Error("EIO: de mentira");
    };
    const a = new Deleted({ dir, banco: bank, log, home, agora: () => Date.now() + 1000 });
    const newItem = a.saiu({ cal: HOME, uid: "v", series: [series] });
    a.limpa();
    assert.deepEqual([a.lista().map((x) => x.id), fs.readdirSync(path.join(dir, "apagados")).sort(), log.lines.length], [[newItem], ["antes", "outra"], 2]);
    bank.lerSe = readIf;
    a.gravar();
    assert.deepEqual([a.lista().map((x) => x.id), kept(dir, "apagados").itens.map((x) => x.id)], [[newItem, "antes"], [newItem, "antes"]]);
    // o disco cheio: a lista de antes está no banco, e a pasta do que saiu espera
    bank.gravar = () => {
      throw new Error("ENOSPC: de mentira");
    };
    a.itens = a.itens.filter((x) => x.id === "antes");
    a.agora = () => Date.now() + 30 * 86400000 + 5000;
    a.limpa();
    assert.deepEqual([a.lista(), fs.readdirSync(path.join(dir, "apagados")).sort()], [[], ["antes", "outra"]]);
    bank.gravar = write;
    a.limpa();
    assert.deepEqual(fs.readdirSync(path.join(dir, "apagados")), []);
    // o Começar do zero apaga até o que não deu para ler
    stashes(dir, "apagados", { itens: [{ id: "antes", em: Date.now(), cal: HOME, uid: "u", series: [series] }] });
    bank.lerSe = () => {
      throw new Error("EIO: de mentira");
    };
    new Deleted({ dir, banco: bank, log, home }).zerar();
    assert.deepEqual(kept(dir, "apagados").itens, []);
    // a pasta dos anexos que não é uma pasta, e os anexos que não vêm
    bank.lerSe = readIf;
    const b = new Deleted({ dir, banco: bank, log, home });
    b.pastas = path.join(dir, "cronologia.db");
    log.lines.length = 0;
    b.limpa();
    b.arquivos = { tirarPara() { throw new Error("sem espaço"); }, porDe() { throw new Error("sem espaço"); } };
    assert.ok(b.saiu({ cal: HOME, uid: "u", series: [series] }));
    assert.equal(log.lines.filter(([how]) => how === "warn").length, 2, JSON.stringify(log.lines));
  });
});
