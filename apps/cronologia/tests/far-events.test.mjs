// data/far-events.js: a manutenção e a rotina que volta depois de feita fora dos dias que o app acompanha (de 200 atrás a 800 à frente): antes, a de 3 em
// 3 anos sumia da lista logo depois do Feito, e a vencida, aos 200 dias.
import { makeLog, flushPromises } from "./helpers.mjs";
import { describe, it, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import { FarEvents } from "../rootfs/app/data/far-events.js";
import { ymdOf } from "../rootfs/app/services/kinds.js";

const CAL = "calendar.casa";
const today = new Date();
const day = (n) => ymdOf(new Date(today.getFullYear(), today.getMonth(), today.getDate() + n));
const EXTINGUISHER = "#manutenção\nA cada: 3 anos";
const maintenance = (n, over = {}) => ({ uid: "extintor", summary: "Trocar extintor", start: day(n), end: day(n + 1), description: EXTINGUISHER, ...over });
const inHA = ({ start, end, ...e }) => ({ ...e, dtstart: start, dtend: end });
const waits = (ms = 5) => new Promise((r) => setTimeout(r, ms));
afterEach(() => mock.timers.reset());

/** Um calendário de mentira (os eventos podem mudar) e o Longe dele; varrido: a procura já foi feita. */
function home({ eventos: events = [], dias: days = [], varrido: scanned = "2026-12-01", store = null, pausa: pause = 0, aberta: isOpen } = {}) {
  const c = { eventos: events, lidas: [], cai: null, mudou: 0, log: makeLog(), store: store || { data: { longe: { [CAL]: { dias: days, varrido: scanned } } }, saves: 0, save: () => c.store.saves++ } };
  c.ler = async (cal, src, until) => {
    c.lidas.push([ymdOf(src), ymdOf(until)]);
    if (c.cai && c.cai(ymdOf(src))) throw new Error("HTTP 502");
    return c.eventos.filter((e) => e.start < ymdOf(until) && e.end > ymdOf(src)).map((e) => ({ ...e }));
  };
  c.longe = new FarEvents({ store: c.store, log: c.log, pausa: pause, aberta: isOpen, ler: (...a) => c.ler(...a), mudou: () => c.mudou++ });
  /** A janela do dia n chega, com os eventos dela. */
  c.chega = (n = 0, before = []) => {
    const [src, until] = [day(n - 200), day(n + 800)];
    return c.longe.chegou(CAL, { de: src, ate: until, antes: before, eventos: c.eventos.filter((e) => e.start < until && e.end > src) });
  };
  c.lista = () => c.longe.eventos(CAL).map((e) => [e.uid, e.start.slice(0, 10)]);
  c.dias = () => c.store.data.longe[CAL].dias;
  c.searched = async () => {
    while (!c.longe.sabe(CAL)) await waits();
  };
  return c;
}

describe("Longe: a próxima vez fora da janela", () => {
  it("o Feito leva para daqui a 3 anos: na lista já, sem esperar leitura nenhuma; e de novo quando o app reabre", async () => {
    const c = home({ eventos: [maintenance(0), maintenance(2, { uid: "festa", description: "Levar o bolo" }), maintenance(3, { uid: "toda", rrule: "FREQ=YEARLY" })] });
    await c.chega();
    assert.deepEqual([c.lista(), c.dias(), c.lidas, c.longe.sabe(CAL)], [[], [day(0)], [], true], "só as que esperam o Feito");
    c.eventos = [maintenance(1095, { description: `${EXTINGUISHER}\nFeito em: 24/12/2026` })];
    c.longe.mandou({ type: "calendar/event/update", entity_id: CAL, uid: "extintor", event: inHA(c.eventos[0]) });
    assert.deepEqual([c.lista(), c.dias(), c.mudou, c.lidas], [[["extintor", day(1095)]], [day(0), day(1095)], 1, []]);
    await c.chega(); // o calendário avisa que mudou: ela não está mais na janela
    assert.deepEqual([c.lista(), c.dias(), c.lidas], [[["extintor", day(1095)]], [day(1095)], [[day(1095), day(1096)]]]);
    const after = home({ eventos: c.eventos, store: c.store });
    await after.chega();
    assert.deepEqual([after.lista(), after.lidas, after.longe.sabe(CAL)], [[["extintor", day(1095)]], [[day(1095), day(1096)]], true], "um dia só é lido");
  });

  it("a conta em aberto há mais de 200 dias continua, cada vez da série é uma; paga, sai", async () => {
    const bill = (n) => ({ uid: "luz", summary: "Luz", start: day(n), end: day(n + 1), rrule: "FREQ=MONTHLY", recurrence_id: day(n), description: "#conta" });
    const open = new Set([day(-199), day(-170)]);
    const c = home({ eventos: [bill(-199), bill(-170), bill(-140), bill(10)], aberta: (cal, e) => open.has(e.start) });
    await c.chega();
    const before = [...c.eventos];
    const reading = c.chega(2, before);
    assert.deepEqual(c.lista(), [["luz", day(-199)]], "não pisca enquanto o dia é lido");
    await reading;
    assert.deepEqual([c.lista(), c.dias()], [[["luz", day(-199)]], [day(-199), day(-170)]]);
    await c.chega(40, before);
    assert.deepEqual(c.lista(), [["luz", day(-199)], ["luz", day(-170)]], "as duas, com a série ainda na janela");
    open.delete(day(-199));
    await c.longe.reread(CAL);
    assert.deepEqual(c.lista(), [["luz", day(-170)]]);
  });

  it("a vencida que completa 200 dias continua na lista, sem piscar; e a que volta para a janela sai da de longe", async () => {
    const c = home({ eventos: [maintenance(-199)] });
    await c.chega();
    const before = [...c.eventos];
    const isReading = c.chega(2, before);
    assert.deepEqual(c.lista(), [["extintor", day(-199)]], "antes mesmo da leitura");
    await isReading;
    assert.deepEqual([c.lista(), c.mudou], [[["extintor", day(-199)]], 0]);
    c.eventos = [maintenance(5)]; // Fazer noutro dia, num app de fora
    await c.chega(2, []);
    assert.deepEqual([c.lista(), c.dias()], [[], [day(-199), day(5)]], "a janela diz onde ela está");
  });

  it("criada já longe, ou recriada (o Google não muda eventos): lida no dia dela, com o uid novo; apagada, sai na hora", async () => {
    const c = home();
    await c.chega();
    c.eventos = [maintenance(1000, { uid: "novo", start: `${day(1000)}T09:00:00-03:00`, end: `${day(1000)}T10:00:00-03:00` })];
    c.longe.mandou({ type: "calendar/event/create", entity_id: CAL, event: inHA({ ...c.eventos[0], uid: undefined }) });
    await c.longe.fila;
    assert.deepEqual([c.lista(), c.mudou], [[["novo", day(1000)]], 2]);
    c.longe.mandou({ type: "calendar/event/delete", entity_id: CAL, uid: "novo", recurrence_id: "x" });
    c.longe.mandou({ type: "call_service", entity_id: CAL, uid: "novo" });
    assert.equal(c.lista().length, 1, "um dia só de um que se repete, ou outro pedido: nada muda");
    c.longe.mandou({ type: "calendar/event/delete", entity_id: CAL, uid: "novo" });
    assert.deepEqual([c.lista(), c.dias(), c.mudou], [[], [], 3]);
    // num calendário que o app nem seguia: o dia fica anotado, para quando a janela dele chegar
    const s = home({ eventos: [maintenance(1000)], dias: [] });
    s.longe.mandou({ type: "calendar/event/create", entity_id: CAL, event: inHA(maintenance(1000)) });
    assert.deepEqual([s.dias(), s.lidas], [[day(1000)], []]);
    await s.chega();
    assert.deepEqual(s.lista(), [["extintor", day(1000)]]);
  });

  it("sem resposta, nada sai da lista: lê de novo em 5 minutos; e dois avisos seguidos do calendário não leem duas vezes", async () => {
    mock.timers.enable({ apis: ["setTimeout", "Date"], now: Date.now() });
    const c = home({ eventos: [maintenance(1095), maintenance(-300, { uid: "caldeira" })], dias: [day(-300), day(1095)] });
    await c.chega();
    assert.deepEqual(c.lista(), [["caldeira", day(-300)], ["extintor", day(1095)]]);
    await c.chega();
    assert.equal(c.lidas.length, 2, "os mesmos dias, só depois de 5 minutos");
    c.cai = (d) => d === day(1095);
    mock.timers.tick(5 * 60000);
    await flushPromises();
    assert.deepEqual([c.lidas.length, c.lista().length, c.longe.sabe(CAL)], [4, 2, false]);
    assert.match(JSON.stringify(c.log.lines || c.log), /calendar\.casa não respondeu \(HTTP 502\)/);
    // Uma linha no registro por queda, com quantos dias e quantas leituras forem
    const notices = () => (JSON.stringify(c.log.lines || c.log).match(/não respondeu/g) || []).length;
    c.cai = () => true;
    mock.timers.tick(5 * 60000);
    await flushPromises();
    assert.deepEqual([c.lidas.length, notices()], [6, 1]);
    c.lidas.length = 4;
    c.cai = null;
    mock.timers.tick(5 * 60000);
    await flushPromises();
    assert.deepEqual([c.lidas.length, c.lista().length, c.longe.sabe(CAL), c.dias()], [6, 2, true, [day(-300), day(1095)]]);
    c.cai = () => true;
    await c.longe.reread(CAL);
    assert.equal(notices(), 2, "voltou a responder e caiu de novo: outra linha");
  });

  it("um Feito no meio de uma leitura vale mais do que ela", async () => {
    const c = home({ eventos: [maintenance(-300)], dias: [day(-300)] });
    let release;
    const { ler: read } = c;
    c.ler = async (...a) => {
      const before = await read(...a);
      if (!release) await new Promise((r) => (release = r));
      return before;
    };
    const isReading = c.chega();
    await flushPromises();
    c.eventos = [maintenance(1095)];
    c.longe.mandou({ type: "calendar/event/update", entity_id: CAL, uid: "extintor", event: inHA(c.eventos[0]) });
    release();
    await isReading;
    assert.deepEqual(c.lista(), [["extintor", day(1095)]]);
  });
});

describe("Longe: a procura das que já tinham sumido", () => {
  it("uma vez por calendário, de 3 anos atrás a 10 à frente, em pedaços de 200 dias, sem reler a janela", async () => {
    const c = home({ varrido: "", eventos: [maintenance(-900, { uid: "caldeira" }), maintenance(3), maintenance(3600, { uid: "telhado", description: "#manutenção\nA cada: 10 anos" }), maintenance(1500, { uid: "sofa", description: "#rotina\nVolta: 5 anos depois de feita" }), maintenance(1500, { uid: "bodas", description: "" })] });
    await c.chega();
    assert.deepEqual([c.lista(), c.longe.sabe(CAL)], [[], false]);
    await c.searched();
    assert.deepEqual(c.lista(), [["caldeira", day(-900)], ["sofa", day(1500)], ["telhado", day(3600)]]);
    assert.deepEqual([c.longe.sabe(CAL), c.store.data.longe[CAL].varrido, c.dias()], [true, day(0), [day(-900), day(3), day(1500), day(3600)]]);
    const chunks = c.lidas.slice(0, -3);
    assert.ok(chunks.length < 25 && chunks.every(([src, until]) => (until <= day(-200) || src >= day(800)) && (Date.parse(until) - Date.parse(src)) / 86400000 <= 201));
    assert.ok(chunks[0][0] < day(-1000) && chunks.at(-1)[1] > day(3650));
    const n = c.lidas.length;
    await c.chega(1);
    await waits(50);
    assert.equal(c.lidas.length, n + 3, "depois, só os dias delas");
  });

  it("outro app a mudou de dia ou apagou: procura uma vez para onde foi", async () => {
    const c = home({ eventos: [maintenance(1095)], dias: [day(1095)] });
    await c.chega();
    c.eventos = [maintenance(1300)];
    await c.chega(1);
    assert.deepEqual(c.lista(), []);
    await c.searched();
    assert.deepEqual([c.lista(), c.dias()], [[["extintor", day(1300)]], [day(1300)]]);
    c.eventos = [];
    await c.chega(2);
    await c.searched();
    const n = c.lidas.length;
    assert.deepEqual([c.lista(), c.dias(), c.longe.sabe(CAL)], [[], [], true], "apagada: saiu, e não procura para sempre");
    await c.chega(3);
    await waits(100);
    assert.equal(c.lidas.length, n);
  });

  it("o backup não espera: procura na hora, sem as pausas; sem resposta, tenta de novo em 1 hora", async () => {
    const c = home({ varrido: "", pausa: 60000, eventos: [maintenance(-400)] });
    assert.equal(await c.longe.ensures(CAL), true);
    await c.longe.procura(CAL);
    assert.equal(c.lidas.length, 0, "um calendário que o app não acompanha");
    await c.chega();
    assert.deepEqual(await Promise.all([c.longe.ensures(CAL), c.longe.ensures(CAL)]), [true, true]);
    assert.deepEqual(c.lista(), [["extintor", day(-400)]]);
    const n = c.lidas.length;
    await c.longe.ensures(CAL);
    assert.equal(c.lidas.length, n, "já procurou");
    mock.timers.enable({ apis: ["setTimeout"] });
    const f = home({ varrido: "", eventos: [maintenance(-400)] });
    f.cai = () => true;
    await f.chega();
    assert.equal(await f.longe.ensures(CAL), false, "1.222.0: quem pediu fica sabendo que falta");
    assert.deepEqual([f.lista(), f.longe.sabe(CAL), f.store.data.longe[CAL].varrido], [[], false, ""]);
    assert.match(JSON.stringify(f.log.lines || f.log), /não consegui procurar em calendar\.casa/);
  });
});
