// Os cantos da troca de evento (data/swap-event.js): o que fica no meio quando o Home Assistant cai, o que alguém apagou ou mudou enquanto isso, e o que é
// de cada evento (a vez, os anexos, a folha, as marcas), que não sai nem vai para o lugar errado. Com o relógio parado e a casa inventada.
import { at, addDaysYmd, isoLocal, ymd } from "./helpers.mjs";
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import { liveHome } from "./live-house.mjs";
import { buildDescription } from "../rootfs/app/services/kinds.js";

const [CAL, OTHER] = ["calendar.casa", "calendar.remedios"];
const NOW = at(2026, 12, 2, 14).getTime(); // quarta-feira
const TODAY = "2026-12-02";
const MIN = 60000;
const day = (n) => addDaysYmd(TODAY, n);
const hour = (n, h) => isoLocal(at(2026, 12, 2 + n, h));
const party = (more = {}) => ({ summary: "Festa", start: day(5), end: day(6), ...more });
const dose = (h, more = {}) => ({ summary: "Lecitina", start: hour(0, h), end: hour(0, h + 1), rrule: "FREQ=DAILY", description: buildDescription({ kind: "remedio", dose: "1 comprimido", who: "Ana" }), ...more });
const routine = (n, more = {}) => ({ summary: "Louça", start: day(n), end: day(n + 1), description: buildDescription({ kind: "rotina", points: 5, ...more.k }), ...(more.rrule ? { rrule: more.rrule } : {}) });
const PDF = Buffer.concat([Buffer.from("%PDF-1.4\n"), Buffer.alloc(64)]);

beforeEach(() => mock.timers.enable({ apis: ["Date"], now: NOW }));
afterEach(() => mock.timers.reset());

/** A casa, e atalhos para o que os testes pedem. */
function casa(google = true) {
  const h = liveHome({ google });
  h.swap = h.home.trocas;
  h.change = (raw, event, more = {}) => h.swap.mudar({ cal: CAL, uid: raw.uid, raw, event, ...more });
  h.remove = (raw, more = {}) => h.swap.mudar({ cal: CAL, uid: raw.uid, raw, ...more });
  h.attach = (e) => h.arquivos.adicionar(`${CAL}|${e.uid}`, { tipo: "remedio", nome: "receita.pdf", titulo: e.summary, buf: PDF }).id;
  h.files = (uid) => h.arquivos.lista(`${CAL}|${uid}`).length;
  h.days = (name, id = CAL) => h.home.tracked.get(id).events.filter((e) => e.summary === name).map((e) => ymd(new Date(e.start.length === 10 ? `${e.start}T12:00:00` : e.start))).sort();
  h.at = (min) => mock.timers.setTime(NOW + min * MIN);
  /** O Home Assistant volta, sem acabar nada ainda. */
  h.up = () => {
    h.falhar = () => {};
    h.ligado = h.ha.ready = true;
    h.sincroniza();
  };
  /** Cai na enésima ordem a partir de agora. */
  h.fails = (n, how) => {
    const base = h.mandadas.length;
    h.falhar = (_, k) => k === base + n && how;
  };
  return h;
}

describe("o que a pessoa mudou chega inteiro", () => {
  it("só a repetição mudou: também é uma mudança", async () => {
    const h = casa();
    const raw = h.criar(routine(0, { rrule: "FREQ=DAILY" })) && h.vez("Louça");
    await h.change(raw, routine(0, { rrule: "FREQ=WEEKLY" }));
    assert.deepEqual(h.eventos().map((e) => e.rrule), ["FREQ=WEEKLY"]);
  });
  it("a série que muda de hora continua sem o dia tirado e com o dia mudado, também quando só há um dos dois", async () => {
    const made = (change) => {
      const h = casa();
      h.criar(dose(8));
      change(h, h.vez("Lecitina"));
      h.sincroniza();
      return h;
    };
    const gone = made((h, { uid }) => h.modelo.remove(CAL, { uid, recurrence_id: h.vez("Lecitina", day(2)).recurrence_id }));
    await gone.change(gone.vez("Lecitina"), dose(9));
    assert.deepEqual(gone.days("Lecitina").slice(0, 4), [day(0), day(1), day(3), day(4)]);
    const moved = made((h, { uid }) => {
      const { features } = h.modelo.calendars[CAL];
      h.modelo.calendars[CAL].features = 7;
      h.modelo.update(CAL, { uid, recurrence_id: h.vez("Lecitina", day(2)).recurrence_id, event: { ...dose(8), rrule: undefined, summary: "Lecitina com água", start: hour(2, 11), end: hour(2, 12) } });
      h.modelo.calendars[CAL].features = features;
    });
    await moved.change(moved.vez("Lecitina"), dose(9));
    assert.deepEqual([moved.days("Lecitina").slice(0, 3), moved.days("Lecitina com água")], [[day(0), day(1), day(3)], [day(2)]]);
  });
  it("«este e os próximos» na última vez da série: ela sai da antiga, e não fica em dobro", async () => {
    const h = casa();
    h.criar(dose(8, { rrule: "FREQ=DAILY;COUNT=3" }));
    const last = h.vez("Lecitina", day(2));
    await h.change(last, { ...dose(10), start: hour(2, 10), end: hour(2, 11), rrule: undefined }, { rid: last.recurrence_id, proximos: true });
    assert.deepEqual(h.days("Lecitina"), [day(0), day(1), day(2)]);
  });
  it("a vez que já foi para outro dia, levada a outro calendário", async () => {
    const h = casa(false);
    h.criar(dose(8));
    const { uid, recurrence_id: rid } = h.vez("Lecitina", day(1));
    h.modelo.update(CAL, { uid, recurrence_id: rid, event: { ...dose(8), rrule: undefined, start: hour(3, 20), end: hour(3, 21) } });
    h.sincroniza();
    const raw = h.home.tracked.get(CAL).events.find((e) => e.recurrence_id === rid);
    await h.change(raw, { ...dose(8), rrule: undefined, start: hour(3, 21), end: hour(3, 22) }, { rid, para: OTHER });
    assert.deepEqual([h.days("Lecitina", OTHER), h.days("Lecitina").slice(0, 4)], [[day(3)], [day(0), day(2), day(3), day(4)]]);
  });
});

describe("o que é de cada evento fica com ele", () => {
  it("apagar um dia só, ou mudar o texto, não tira a vez de quem se reveza; apagar a rotina, tira", async () => {
    const h = casa(false);
    h.criar(routine(0, { rrule: "FREQ=DAILY", k: { reveza: ["Ana", "Beto"] } }));
    const raw = h.vez("Louça");
    const id = `${CAL}|${raw.uid}`;
    h.store.setVez(id, { nome: "Beto", i: 1, rotina: "louca" });
    await h.remove(raw, { rid: h.vez("Louça", day(1)).recurrence_id });
    assert.equal(h.store.data.vez[id].nome, "Beto");
    await h.change(raw, routine(0, { rrule: "FREQ=DAILY", k: { reveza: ["Ana", "Beto"], notes: "Com o detergente azul" } }));
    assert.equal(h.store.data.vez[id].nome, "Beto");
    await h.remove(raw);
    assert.equal(h.store.data.vez[id], undefined);
  });
  it("a receita só vai para o outro horário quando o dela sai todo; e o horário que perdeu um dia ainda serve", async () => {
    const h = casa(false);
    h.criar(dose(8));
    h.criar(dose(20));
    const [a, b] = h.eventos().map((e) => h.home.tracked.get(CAL).events.find((x) => x.uid === e.uid));
    h.attach(a);
    await h.change(a, dose(8, { location: "Cozinha" }));
    await h.remove(a, { rid: a.recurrence_id });
    assert.deepEqual([h.files(a.uid), h.files(b.uid)], [1, 0]);
    await h.remove(b, { rid: b.recurrence_id });
    await h.remove(a);
    assert.deepEqual([h.files(a.uid), h.files(b.uid)], [0, 1]);
  });
  it("«este e os próximos» leva a folha do Como se faz para a parte nova; com o calendário atrasado, a mudança entra assim mesmo", async () => {
    for (const late of [false, true]) {
      const h = casa(false);
      h.criar(routine(0, { rrule: "FREQ=DAILY" }));
      const raw = h.vez("Louça", day(2));
      const sheet = { bloco: "b1", folha: "f1", titulo: "Como lavar" };
      h.home.como.copia = (src, to) => (h.copied = [src, to]);
      h.store.data.folhas = { [`${CAL}|${raw.uid}`]: sheet };
      h.quieto = late;
      await h.change(raw, routine(2, { rrule: "FREQ=DAILY", k: { points: 8 } }), { rid: raw.recurrence_id, proximos: true });
      const newUid = h.eventos().find((e) => e.uid !== raw.uid).uid;
      assert.deepEqual(h.copied, late ? undefined : [`${CAL}|${raw.uid}`, `${CAL}|${newUid}`]);
    }
  });
  it("a série que mudou de dia da semana: a marca do dia de antes não vai para o outro", async () => {
    const h = casa(false);
    h.criar(routine(0, { rrule: "FREQ=WEEKLY" }));
    const raw = h.vez("Louça");
    h.home.check(h.chave(raw), true, "App", "rotina", "Ana");
    await h.change(raw, routine(1, { rrule: "FREQ=WEEKLY" }));
    assert.deepEqual(Object.keys(h.store.data.checks), [h.chave(raw)]);
  });
  it("«este e os próximos» a partir de 3 dias atrás, noutra hora: a dose de hoje continua tomada", async () => {
    const h = casa();
    h.criar(dose(8, { start: hour(-5, 8), end: hour(-5, 9) }));
    const from = h.vez("Lecitina", day(-3));
    h.home.check(h.chave(h.vez("Lecitina", TODAY)), true, "App", "remedio", "Ana");
    await h.change(from, dose(9, { start: hour(-3, 9), end: hour(-3, 10) }), { rid: from.recurrence_id, proximos: true });
    const now = h.home.tracked.get(CAL).events.find((e) => e.start === hour(0, 9));
    assert.deepEqual(Object.keys(h.store.data.checks), [h.chave(now)]);
  });
  it("a dose de hoje levada para amanhã não leva a marca da dose de amanhã", async () => {
    const h = casa();
    h.criar(dose(8));
    const [now, next] = [h.vez("Lecitina", TODAY), h.vez("Lecitina", day(1))];
    h.home.check(h.chave(next), true, "App", "remedio", "Ana");
    await h.change(now, { ...dose(20), rrule: undefined, start: hour(1, 20), end: hour(1, 21) }, { rid: now.recurrence_id });
    assert.deepEqual(Object.keys(h.store.data.checks), [h.chave(next)]);
  });
  it("duas marcações da mesma rotina, no dia para onde ela foi e no de antes: a mais antiga fica com o dia dela", async () => {
    const h = casa();
    h.criar(routine(5, { k: { after: { n: 3, unit: "dias" } } }));
    const raw = h.vez("Louça");
    const key = (d) => `${CAL}|${raw.uid}|${d}`;
    const mark = (by, n) => ({ by, kind: "rotina", at: at(2026, 12, 2 + n, 10).toISOString(), moved: { cal: CAL, uid: raw.uid, day: day(n) } });
    h.store.setCheck(key(day(5)), mark("Beto", -1)); // a de agora é a mais nova
    h.store.setCheck(key(day(7)), mark("Ana", -4));
    await h.change(raw, routine(7, { k: { after: { n: 3, unit: "dias" } } }));
    const { uid } = h.vez("Louça");
    assert.deepEqual(Object.entries(h.store.data.checks).map(([k, c]) => [k, c.by]).sort(), [[`${CAL}|${uid}|${day(-4)}|${day(7)}`, "Ana"], [`${CAL}|${uid}|${day(7)}`, "Beto"]]);
  });
});

describe("a cópia que uma tentativa de antes deixou", () => {
  const AFTER = { after: { n: 3, unit: "dias" } };
  const does = (h) => h.home.check(h.chave(h.vez("Louça", TODAY)), true, "App", "rotina", "Ana");
  const withCopy = (original, copy) => {
    const h = casa();
    h.criar(routine(0, { k: { ...AFTER, history: original } }));
    h.criar(routine(3, { k: { ...AFTER, history: copy } }));
    return h;
  };
  it("com um «Feito em» que já está no novo, ou mais velho que os 8 dele, ela sai; com um dia que só ela tem, fica", async () => {
    const eight = [-3, -6, -9, -12, -15, -18, -21, -24].map(day); // com o de hoje, o -24 sai
    for (const [original, copy, left] of [[[day(-3)], [day(-3)], 1], [eight, [day(-30)], 1], [eight, [day(-20)], 2], [[day(-3)], [day(-30)], 2]]) {
      const h = withCopy(original, copy);
      await does(h);
      assert.equal(h.eventos().length, left, `${copy}`);
    }
  });
  it("a cópia igual serve de evento novo; se o de antes não sai, ela fica como estava", async () => {
    const h = withCopy([day(-3)], [TODAY, day(-3)]);
    const [old, copy] = h.eventos().map((e) => e.uid);
    h.falhar = (m) => m.type.endsWith("delete") && m.uid === old && "recusa";
    const moved = routine(3, { k: { ...AFTER, history: [TODAY, day(-3)] } });
    await assert.rejects(h.change(h.vez("Louça", TODAY), moved, { move: true }));
    assert.deepEqual([h.eventos().map((e) => e.uid), h.store.data.trocas], [[old, copy], []]);
  });
});

describe("o que ficou no meio", () => {
  const starts = async (h, n, how = "cai") => {
    h.criar(party());
    h.fails(n, how);
    await h.change(h.vez("Festa"), party({ start: day(8), end: day(9) })).catch((err) => assert.equal(err.code, "termina"));
    assert.equal(h.store.data.trocas.length, 1);
    h.up();
  };
  it("há troca pela metade só enquanto falta criar ou apagar, ou com uma ordem andando", async () => {
    const h = casa();
    assert.equal(h.swap.pendente, false);
    h.criar(party());
    const going = h.change(h.vez("Festa"), party({ start: day(7), end: day(8) }));
    assert.equal(h.swap.pendente, true);
    await going;
    assert.equal(h.swap.pendente, false);
    h.store.data.trocas = [{ passo: "seguir" }];
    assert.equal(h.swap.pendente, false);
    h.store.data.trocas = [{ passo: "criar" }];
    assert.equal(h.swap.pendente, true);
    h.store.data.trocas = [];
  });
  it("alguém apagou o de antes enquanto isso: o app não o cria de novo", async () => {
    const h = casa();
    await starts(h, 1);
    h.modelo.remove(CAL, { uid: h.eventos()[0].uid });
    h.sincroniza();
    await h.swap.finish(true);
    assert.deepEqual(h.eventos(), []);
  });
  it("o novo já tinha entrado, e alguém o apagou: o de antes não sai", async () => {
    const h = casa();
    await starts(h, 2);
    const old = h.eventos()[0].uid;
    h.modelo.remove(CAL, { uid: h.eventos()[1].uid });
    h.sincroniza();
    await h.swap.finish(true);
    assert.deepEqual(h.eventos().map((e) => e.uid), [old]);
  });
  it("a troca parada de um evento não segura a mudança de outro", async () => {
    const h = casa();
    await starts(h, 1);
    h.modelo.remove(CAL, { uid: h.eventos()[0].uid });
    h.criar(party({ summary: "Dentista" }));
    await h.change(h.vez("Dentista"), party({ summary: "Dentista", start: day(6), end: day(7) }));
    assert.deepEqual(h.days("Dentista"), [day(6)]);
  });
  it("mudar de novo o que ficou no meio e já não está no calendário: a pessoa lê que não deu", async () => {
    const h = casa();
    await starts(h, 1);
    const { uid } = h.eventos()[0];
    h.modelo.remove(CAL, { uid });
    h.sincroniza();
    await assert.rejects(h.swap.mudar({ cal: CAL, uid, event: party({ start: day(9), end: day(10) }) }), { code: "ha_error" });
  });
  it("o calendário recusa a que ficou no meio: ela sai da fila, e a mudança nova entra", async () => {
    const h = casa();
    await starts(h, 1);
    h.fails(1, "recusa");
    await h.change(h.vez("Festa"), party({ start: day(10), end: day(11) }));
    assert.deepEqual([h.days("Festa"), h.store.data.trocas], [[day(10)], []]);
  });
  it("caiu sem responder: espera a resposta pelo tempo de sempre antes de criar outra vez, contado do último pedido", async () => {
    const h = casa();
    await starts(h, 1);
    h.swap.espera = 30000;
    const sent = () => h.mandadas.length;
    h.at(0.1);
    await h.swap.finish();
    assert.deepEqual([sent(), h.store.data.trocas.length], [1, 1], "6 segundos depois, ainda pode entrar");
    h.at(1);
    h.fails(1, "cai");
    await h.swap.finish(); // o segundo pedido também cai
    h.up();
    assert.equal(sent(), 2);
    h.at(1.2);
    await h.swap.finish();
    assert.equal(sent(), 2);
    h.at(2);
    await h.swap.finish();
    assert.deepEqual([h.days("Festa"), h.store.data.trocas], [[day(8)], []]);
    assert.ok(h.log.lines.some(([, m]) => /«Festa» que tinha ficado no meio terminou/.test(m)));
  });
  it("parada, olha o calendário de dois em dois minutos", async () => {
    const h = casa();
    await starts(h, 1);
    h.quieto = true; // o calendário não mostra nada
    h.home.tracked.get(CAL).events = [];
    let reads = 0;
    const { casa: house } = h.swap;
    h.swap.casa = () => ({ ...house(), perto: async () => (reads++, []) });
    for (const min of [0, 1, 1.9, 2, 3, 4]) {
      h.at(min);
      await h.swap.finish();
    }
    assert.equal(reads, 3);
  });
  it("a que falta criar ou apagar espera até 7 dias; a que só falta seguir, 1", async () => {
    for (const [passo, n, left] of [["criar", 2, 1], ["criar", 8, 0], ["seguir", 0.5, 1], ["seguir", 2, 0]]) {
      const h = casa();
      h.criar(party());
      const e = party({ start: day(8), end: day(9) });
      h.store.data.trocas = [{ em: new Date(NOW - n * 1440 * MIN).toISOString(), cal: CAL, uid: "sumiu", para: CAL, antes: party(), depois: e, havia: [], passo }];
      await h.swap.finish(true);
      assert.equal(h.store.data.trocas.length, left, `${passo}, ${n} dias`);
    }
  });
  it("para outro calendário onde já há um igual: o que já estava lá não é o novo", async () => {
    const h = casa();
    h.criar(party(), OTHER);
    h.criar(party({ location: "Salão" }));
    h.fails(1, "cai");
    await assert.rejects(h.change(h.vez("Festa"), party(), { para: OTHER }));
    await h.volta();
    assert.deepEqual([h.days("Festa"), h.days("Festa", OTHER)], [[], [day(5), day(5)]]);
  });
});

describe("o Adicionar, sem resposta", () => {
  const twice = async (h, first, second, cal = CAL, request = "") => {
    h.fails(1, "cai_depois");
    await assert.rejects(h.swap.criar(CAL, first, request));
    h.up();
    await h.swap.criar(cal, second, request, !!request);
    h.sincroniza();
  };
  it("outro evento no mesmo calendário não é o de antes de novo", async () => {
    const h = casa();
    await twice(h, party(), party({ summary: "Dentista" }));
    assert.deepEqual(h.eventos().map((e) => e.summary), ["Festa", "Dentista"]);
  });
  it("a mesma janela com outro texto muda o que entrou, e com outro calendário, leva para ele", async () => {
    const h = casa();
    await twice(h, party(), party({ location: "Salão" }), CAL, "janela-1");
    assert.deepEqual(h.eventos().map((e) => e.location), ["Salão"]);
    const other = casa();
    await twice(other, party(), party(), OTHER, "janela-1");
    assert.deepEqual([other.eventos().length, other.eventos(OTHER).length], [0, 1]);
  });
  it("a série igual que já está lá não é o evento de uma vez só que faltou entrar", async () => {
    const h = casa();
    h.criar(party({ rrule: "FREQ=WEEKLY" }));
    h.fails(1, "cai");
    await assert.rejects(h.swap.criar(CAL, party(), "janela-1"));
    h.up();
    await h.swap.criar(CAL, party(), "janela-1", true);
    assert.equal(h.eventos().length, 2);
  });
  it("a série que entrou e voltou com a regra escrita de outro jeito é a mesma", async () => {
    const h = casa();
    h.fails(1, "cai_depois");
    await assert.rejects(h.swap.criar(CAL, party({ rrule: "FREQ=WEEKLY" }), "janela-1"));
    h.eventos()[0].rrule = "FREQ=WEEKLY;INTERVAL=1";
    h.up();
    await h.swap.criar(CAL, party({ rrule: "FREQ=WEEKLY" }), "janela-1", true);
    assert.equal(h.eventos().length, 1);
  });
  it("o texto mudado no segundo toque, e a resposta se perde de novo: na janela aberta de novo, não cria outro", async () => {
    const h = casa();
    h.fails(1, "cai_depois");
    await assert.rejects(h.swap.criar(CAL, party(), "janela-1"));
    h.up();
    const changed = party({ location: "Salão" });
    h.fails(1, "cai");
    await assert.rejects(h.swap.criar(CAL, changed, "janela-1", true));
    await h.volta();
    await h.swap.criar(CAL, changed);
    assert.deepEqual(h.eventos().map((e) => e.location), ["Salão"]);
  });
});
