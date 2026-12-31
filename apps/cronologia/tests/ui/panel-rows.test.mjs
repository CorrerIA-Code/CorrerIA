// tests/ui: cada linha da Tela cheia (wall-panel.js: o _pnLine e o _pnBill), um caso de cada: o compromisso (o horário, o
// calendário, o lugar e quanto já passou), o remédio (atrasado em minutos ou em horas, na hora, o Tomei), a rotina (os
// pontos, o Quem fez rápido ou a marca), a tarefa do ResolvIA (venceu ontem, há dias, às tantas, hoje; os pontos com o
// Quem fez rápido para até 3 pessoas), a manutenção (o Feito, o Quem fez, ou nada quando não muda de data) e a conta
// (quando vence, o valor, o Paguei). E os quadros do CorrerIA (_pnList, _pnTime, _pnCards): as linhas com barras ou
// sem números, em colunas, em cartões, e a previsão do tempo com e sem o dia de hoje. Nomes inventados (Ana, Beto).
import { at } from "../helpers.mjs";
import "../_lit.mjs";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { html, nothing } from "../../frontend/vendor/lit-all.min.js";
import { text, render } from "../_lit.mjs";
import { WeatherMixin } from "../../frontend/src/screens/calendar/weather-ui.js";
import { PanelMixin } from "../../frontend/src/screens/now/wall-panel.js";
import { searchTasks, searchPanel } from "../../frontend/src/screens/now/panel-rules.js";
import { cleanBoard, cleanTime } from "../../frontend/src/screens/now/panel-cards.js";
import { HowMixin } from "../../frontend/src/screens/routines/how-to-ui.js";

const NOW = at(2026, 11, 17, 17, 20);
class Home {
  constructor({ placar: scoreboard = true, quemFez: whoDid = false, pessoas: peopleList = ["Ana", "Beto"] } = {}) {
    this.placar = scoreboard;
    this.quemFez = whoDid;
    this.pessoas = peopleList;
    this._dark = false;
  }
  requestUpdate() {}
  _ix() {
    return { people: [{ name: "Rex", pet: true }] };
  }
  _pColor() {
    return { id: "azul", fill: "#4dabf7", ink: "#1c7ed6" };
  }
  _colorOfEvent() {
    return { id: "verde", fill: "#8BD45F", ink: "#3F7A17" };
  }
  _scoreOn() {
    return this.placar;
  }
  _score() {
    return { participants: this.pessoas };
  }
  _pickWho() {
    return this.quemFez;
  }
  _renderQuickWho(name, n) {
    return html`<span class="qw">Quem fez ${name} (${n})</span>`;
  }
  _renderChk(it) {
    return html`<span class="chk">marca ${it.summary}</span>`;
  }
  _cal(id) {
    return id === "calendar.ana" ? { name: "Pessoal (Ana)" } : null;
  }
  _panelHead(ic, hue, title, sub, { extra } = {}) {
    return html`<h2 data-ic=${ic}>${title}${extra}</h2>`;
  }
  _doseVerb(who, longText) {
    return longText ? `Marcar que ${who} tomou` : "Tomei";
  }
}
const Panel = PanelMixin(HowMixin(WeatherMixin(Home)));
const cleaned = (t) => t.replace(/\s+/g, " ").trim();
const row = (p, x, o = {}) => cleaned(text(p._pnLine(x, NOW, o)));
const ev = (over = {}) => ({ kind: "evento", at: at(2026, 11, 17, 17, 0), ref: { summary: "Reunião", cal: "calendar.ana", uid: "r", start: at(2026, 11, 17, 17, 0), end: at(2026, 11, 17, 18, 0), location: "Escola", ...over } });
const dose = (over = {}) => ({ kind: "remedio", at: null, ref: { key: "d", summary: "Lecitina", who: "Ana", dose: "1", state: "atrasado", ...over } });

describe("each line of the Tela cheia", () => {
  it("an appointment: going on now (the bar of how much went by), as the next one, or until when", () => {
    const p = new Panel();
    assert.equal(row(p, ev(), { live: true }), "Reunião até 18:00 · Pessoal (Ana) · Escola");
    assert.match(render(p._pnLine(ev(), NOW, { live: true })).html, /wall-went[\s\S]*width:33%/, "20 of 60 minutes");
    assert.equal(row(p, ev(), { hero: true }), "Reunião 17:00 – 18:00 · Pessoal (Ana) · Escola");
    assert.equal(row(p, ev({ cal: "calendar.x", location: "" }), { time: true }), "17:00 Reunião até 18:00");
    assert.doesNotMatch(render(p._pnLine(ev(), NOW, { hero: true })).html, /wall-went/, "only what is going on has the bar");
  });

  it("a medicine: late in minutes or in hours, now, the dose; Tomei only when it is not later; whose dose", () => {
    const p = new Panel();
    assert.equal(row(p, dose({ late_min: 40 })), "Lecitina Dose: 1 · atrasado 40 min A Tomei");
    assert.equal(row(p, dose({ late_min: 150, dose: "" })), "Lecitina atrasado 2 h A Tomei");
    assert.equal(row(p, dose({ late_min: 0 })), "Lecitina Dose: 1 · atrasado A Tomei");
    assert.equal(row(p, dose({ state: "agora" })), "Lecitina Dose: 1 · hora de tomar A Tomei");
    assert.equal(row(p, dose({ state: "depois" }), { soon: true }), "Lecitina Dose: 1 A");
  });

  it("a task of the ResolvIA: when it was due; the points with Quem fez for up to 3 people, else Concluir", () => {
    const task = (over = {}) => ({ kind: "tarefa", at: null, ref: { key: "t", summary: "Regar", listName: "Casa", allDay: true, due: "2026-11-17", overdue: false, days: 0, points: 0, ...over } });
    const p = new Panel();
    assert.equal(row(p, task({ overdue: true, days: -1 })), "Regar venceu ontem · Casa · ResolvIA");
    assert.equal(row(p, task({ overdue: true, days: -4 })), "Regar venceu há 4 dias · Casa · ResolvIA");
    assert.equal(row(p, task({ overdue: true, allDay: false, due: at(2026, 11, 17, 9, 0).toISOString() })), "Regar venceu às 09:00 · Casa · ResolvIA");
    assert.equal(row(p, task({ overdue: true })), "Regar venceu hoje · Casa · ResolvIA");
    assert.equal(row(p, task({ allDay: false, due: at(2026, 11, 17, 19, 0).toISOString() })), "Regar até 19:00 · Casa · ResolvIA");
    const after = { ...task({ allDay: false, due: at(2026, 11, 17, 19, 0).toISOString() }), at: at(2026, 11, 17, 19, 0) };
    assert.equal(row(p, after, { soon: true, time: true }), "19:00 Regar Casa · ResolvIA", "later on: the time in front, no button");
    assert.equal(row(p, task({ points: 5 })), "Regar Casa · ResolvIA +5 Quem fez Regar (5)");
    const many = new Panel({ pessoas: ["Ana", "Beto", "Caio", "Duda"] });
    assert.equal(row(many, task({ points: 5 })), "Regar Casa · ResolvIA +5");
    assert.match(render(many._pnLine(task({ points: 5 }), NOW)).html, /aria-label="Concluir Regar"/);
  });

  it("a maintenance: when it was due; Feito, or Quem fez, or nothing when it does not move", () => {
    const maintenance = (over = {}) => ({ kind: "manutencao", at: null, ref: { key: "m", summary: "Filtro", days: 0, canMove: true, points: 0, who: "Beto", ...over } });
    const p = new Panel();
    assert.match(row(p, maintenance({ days: -3 })), /^Filtro venceu há 3 dias.*Feito$/);
    assert.match(row(p, maintenance({ days: -1 })), /^Filtro venceu ontem/);
    assert.match(row(p, maintenance()), /^Filtro é hoje/);
    assert.match(render(p._pnLine(maintenance({ days: -1 }), NOW)).html, /dose-btn atrasado/);
    assert.match(render(p._pnLine(maintenance(), NOW)).html, /dose-btn agora/);
    assert.doesNotMatch(row(p, maintenance({ canMove: false })), /Feito/);
    assert.match(row(new Panel({ quemFez: true }), maintenance({ points: 10 })), /\+10 Quem fez Filtro \(10\)$/);
  });

  it("a routine: the points and the mark, or Quem fez", () => {
    const routine = { kind: "rotina", at: null, ref: { key: "r", summary: "Louça", who: "Ana", points: 10, period: "noite", time: "", done: null, part: null } };
    assert.match(row(new Panel(), routine), /\+10 marca Louça$/);
    assert.match(row(new Panel({ quemFez: true }), routine), /\+10 Quem fez Louça \(10\)$/);
    assert.doesNotMatch(row(new Panel({ placar: false }), routine), /\+10/, "no placar: no points");
  });

  it("a bill: when it is due, the value, Paguei; from the GerencIA or from the calendar", () => {
    const p = new Panel();
    const account = (due, over = {}) => ({ id: "b", source: "gerencia", title: "Luz", value: 1245.9, due, paid: false, overdue: false, ...over });
    const t = (b) => cleaned(text(p._pnBill(b, NOW)));
    assert.match(t(account("2026-11-16", { overdue: true })), /^16 Luz · R\$\s1\.245,90 venceu ontem · GerencIA Paguei$/);
    assert.match(t(account("2026-11-10", { overdue: true })), /venceu há 7 dias/);
    assert.match(t(account("2026-11-17", { overdue: true })), /R\$\s1\.245,90 venceu · GerencIA/);
    assert.match(t(account("2026-11-17")), /vence hoje/);
    assert.match(t(account("2026-11-18")), /vence amanhã/);
    assert.match(t(account("2026-11-25", { value: null, source: "calendario", item: { summary: "Luz" } })), /^25 Luz vence em 8 dias Paguei$/);
    assert.match(render(p._pnBill(account("2026-11-17"), NOW)).html, /dose-btn agora/);
    assert.match(render(p._pnBill(account("2026-11-16", { overdue: true }), NOW)).html, /dose-btn atrasado/);
    // As outras atrasadas de mesmo nome, que vêm nesta linha
    assert.match(t(account("2026-11-10", { overdue: true, more: 2 })), /venceu há 7 dias · e mais 2 atrasadas · GerencIA/);
    // O dia em que vou pagar, ao lado do vencimento
    assert.match(t(account("2026-11-25", { plan: "2026-11-17" })), /vence em 8 dias · pagar hoje · GerencIA/);
  });
});

describe("the quadros of the CorrerIA", () => {
  const p = new Panel();
  const html_ = (v) => render(v).html;
  it("the lines: bars from the numbers (the highlighted one without), none without numbers, in columns; ‹ › only with more lists", () => {
    const q = { titulo: "Energia", n: 1, de: 2, linhas: [{ nome: "Total", valor: "12 kWh", destaque: true, n: 12 }, { nome: "Geladeira", valor: "4 kWh", n: 4 }, { nome: "Forno", valor: "8 kWh", n: 8 }, { nome: "Nota", valor: "ok" }] };
    const h = html_(p._pnList(q, "esquerda"));
    assert.match(h, /data-ic="activity"/);
    assert.match(h, /<div class="big"><dt>Total<\/dt>/);
    assert.match(h, /wall-board-tile-bar"><dt>Geladeira[^]*width:33%/, "of the biggest number, the total too");
    assert.match(h, /wall-board-tile-bar"><dt>Forno[^]*width:67%/);
    assert.match(h, /<div class=""><dt>Nota<\/dt><dd>ok<\/dd>/, "no number: a plain line");
    assert.match(h, /1 de 2[^]*Lista anterior[^]*Próxima lista/);
    const without = html_(p._pnList({ titulo: "Portas", n: 1, de: 1, colunas: 2, linhas: [{ nome: "Sala", valor: "fechada" }] }, "meio"));
    assert.match(without, /<dl class="wall-board-tile cols" style="--c:2">/);
    assert.doesNotMatch(without, /wall-nav/);
    const zero = html_(p._pnList({ titulo: "Zeros", linhas: [{ nome: "A", valor: "0", n: 0 }] }, "meio"));
    assert.match(zero, /<dl class="wall-board-tile" style="">/, "all zero: no bars");
    // A linha com de vai na escala dela (a bateria de 0 a 100), sem passar da barra inteira
    const src = html_(p._pnList({ titulo: "Celulares", linhas: [{ nome: "Beto", valor: "40%", n: 40, de: 100 }, { nome: "Geladeira", valor: "200 W", n: 200 }, { nome: "Outro", valor: "150", n: 150, de: 100 }] }, "meio"));
    assert.match(src, /wall-board-tile-bar"><dt>Beto[^]*?width:40%/);
    assert.match(src, /wall-board-tile-bar"><dt>Geladeira[^]*?width:100%/);
    assert.match(src, /wall-board-tile-bar"><dt>Outro[^]*?width:100%/);
    const fromZero = html_(p._pnList({ titulo: "Zeros", linhas: [{ nome: "Ana", valor: "0%", n: 0, de: 100 }, { nome: "Casa", valor: "0", n: 0 }] }, "meio"));
    assert.match(fromZero, /<dl class="wall-board-tile bars" style="">/);
    assert.match(fromZero, /wall-board-tile-bar"><dt>Ana[^]*?width:2%/, "zero de 100: o mínimo");
    assert.match(fromZero, /<div class=""><dt>Casa<\/dt>/, "sem de e o maior zero: sem barra");
    assert.equal(p._pnList(null), nothing);
    assert.equal(p._pnList({ placar: true }), nothing);
  });
  it("in cards: the summary on top; the big text short, the long one small; the icon of the line, of the quadro or the sensor", () => {
    const q = { titulo: "Ar", estilo: "cartoes", ic: "ar", linhas: [{ nome: "Casa", valor: "24°", destaque: true }, { nome: "Sala", valor: "22°", cartao: { ic: "frio", titulo: "Frio" }, tom: "frio" }, { nome: "Quarto", valor: "desligado há duas horas" }, { nome: "Varanda", valor: "", cartao: { ic: "nada", grande: "30°", pequeno: "sol" } }] };
    const h = html_(p._pnList(q, "meio"));
    assert.match(h, /<p class="wall-card-summary"><span>Casa<\/span><b>24°<\/b><\/p>/);
    assert.match(h, /wall-cards" style="--c:2"/, "cards: two columns at first");
    assert.match(h, /wall-card ic-frio frio[^]*Sala[^]*wall-card-g">22°[^]*wall-card-t">Frio/);
    assert.match(h, /wall-card ic-ar [^]*Quarto[^]*wall-card-p">desligado há duas horas/);
    assert.doesNotMatch(h, /wall-card-g">desligado/);
    assert.match(h, /wall-card ic-ar [^]*Varanda[^]*wall-card-g">30°[^]*wall-card-p">sol/);
    const noIcon = html_(p._pnCards({ linhas: [{ nome: "X", valor: "1" }] }, 3));
    assert.match(noIcon, /wall-card ic-sensor/);
    assert.match(noIcon, /--c:3/);
  });
  it("the weather: now, today's max and min, the days; without today or other days, only now; an unknown sky: the cloud", () => {
    const t = (duration) => html_(p._pnList({ titulo: "Tempo", tempo: duration }, "esquerda"));
    const h = t({ un: "°C", agora: { cond: "rainy", temp: 21, texto: "Chuva" }, dias: [{ curto: "Hoje", cond: "rainy", max: 25, min: null, chuva: 80, texto: "Chuva" }, { curto: "Sex", cond: "?", max: null, min: 15, chuva: 10, texto: "?" }] });
    assert.match(h, /21<small>°C<\/small>/);
    assert.match(h, /aria-label="Máxima">[^]*25°<\/span><span class="mn" aria-label="Mínima">[^]*<\/span>/);
    assert.match(h, /--n:2/);
    assert.match(h, /<li class="raining">/);
    const so = t({ un: "°C", agora: { cond: "nada", temp: null, texto: "" }, dias: [{ curto: "Sáb", cond: "sunny", max: 30, min: 20 }] });
    assert.match(so, /<b>–<\/b>/, "no temperature now: a dash");
    assert.doesNotMatch(so, /wall-tp-today|wall-tp-days/);
    const noMax = t({ un: "°C", agora: { cond: "sunny", temp: 30, texto: "Sol" }, dias: [{ curto: "Hoje", cond: "sunny", max: null, min: null }] });
    assert.doesNotMatch(noMax, /wall-tp-today/, "today without max and min: nothing");
    const empty = t({ un: "°C", agora: { cond: "sunny", temp: 30, texto: "Sol" }, dias: [] });
    assert.doesNotMatch(empty, /wall-tp-today/);
  });
});

describe("O dia todo, at the end of Depois", () => {
  it("up to 4 chips, then +N; one of several days says until when; one that ends today does not", () => {
    const p = new Panel();
    const NOWD = new Date(2026, 10, 17, 12);
    const day = (summary, d1, d2, allDay = true) => ({ summary, cal: "calendar.casa", allDay, start: new Date(2026, 10, d1), end: new Date(2026, 10, d2) });
    assert.equal(p._pnAllDay([], NOWD), nothing);
    let t = text(p._pnAllDay([day("Viagem", 16, 20), day("Feriado", 17, 18), day("Plantão", 17, 18, false)], NOWD)).replace(/\s+/g, " ");
    assert.match(t, /O dia todo Viagem · até [^F]+Feriado Plantão/);
    assert.doesNotMatch(t, /Feriado ·/);
    t = text(p._pnAllDay([1, 2, 3, 4, 5].map((i) => day(`D${i}`, 17, 18)), NOWD)).replace(/\s+/g, " ");
    assert.match(t, /D1 D2 D3 \+2$/);
    t = text(p._pnAllDay([1, 2, 3, 4].map((i) => day(`D${i}`, 17, 18)), NOWD)).replace(/\s+/g, " ");
    assert.match(t, /D1 D2 D3 D4$/, "exactly 4: all of them");
  });
});

describe("the Procurar of the panel: the other things it finds", () => {
  const now = new Date(2026, 10, 17, 12);
  it("a medicine at a later time is the same; a task with a time; nothing to look in", () => {
    const ix = {
      catalog: [
        { kind: "remedio", summary: "Lecitina", cal: "c", who: "Ana", dose: "1", next: "2026-11-18", time: "08:00" },
        { kind: "remedio", summary: "Lecitina", cal: "c", who: "Ana", dose: "1", next: "2026-11-18", time: "20:00" },
        { kind: "rotina", summary: "Lavar louça" },
      ],
      todos: { items: [{ summary: "Lavar o carro", due: "2026-11-18T09:30:00-03:00", allDay: false }] },
    };
    const r = searchTasks(ix, "la");
    assert.deepEqual(r.lista.map((x) => [x.ref.summary, x.when, x.time]), [["Lavar o carro", "2026-11-18", "09:30"], ["Lavar louça", "", ""]]);
    assert.equal(searchTasks(ix, "lecitina").lista[0].time, "08:00", "one medicine: its first time");
    assert.equal(searchTasks(null, undefined), null);
    assert.deepEqual(searchPanel({}, "xx", now), { grupos: [], total: 0 });
  });
  it("an appointment going on since yesterday is today, now; without uid by its name; a bill without due date; a sheet with only its block", () => {
    const ix = {
      events: [
        { summary: "Plantão da feira", cal: "c", start: new Date(2026, 10, 16, 20), end: new Date(2026, 10, 17, 14) },
        { summary: "Feira", cal: "c", start: new Date(2026, 10, 19, 8), end: new Date(2026, 10, 19, 9), location: "" },
        { summary: "Feira", cal: "c", start: new Date(2026, 10, 26, 8), end: new Date(2026, 10, 26, 9) },
      ],
      gerencia: { contas: [{ id: 1, descricao: "Feira do mês", valor: 300 }, { id: 2, descricao: "Feira paga", pago: true }] },
      memo: [null, { bloco: "Feira", bloco_id: "b", inicio: "07:00", texto: "**Feira**\n☐ comprar pão na feira", amanha: true }],
    };
    const r = searchPanel(ix, "feira", now);
    const ev = r.grupos.find((g) => g.kind === "evento");
    assert.deepEqual(ev.lista.map((x) => [x.ref.summary, x.when, x.time, x.agora]), [["Plantão da feira", "2026-11-17", "", true], ["Feira", "2026-11-19", "08:00", false]]);
    const account = r.grupos.find((g) => g.kind === "conta");
    assert.deepEqual([account.total, account.lista[0].when], [1, ""]);
    const note = r.grupos.find((g) => g.kind === "anotacao").lista[0];
    assert.deepEqual([note.ref.summary, note.ref.linha, note.when], ["Feira", "comprar pão na feira", "2026-11-18"]);
  });
});

describe("what comes from the CorrerIA, cleaned: the other cases", () => {
  it("a line without name nor value goes; the tom only late or today; a card with only an unknown icon is none; the big text of a card", () => {
    const q = cleanBoard({ titulo: "Ar", n: 1, de: 1, linhas: [{ nome: "", valor: "" }, { nome: "Sala", valor: "22°", tom: "atrasado", cartao: { ic: "nada" } }, { nome: "Quarto", valor: "x", tom: "outro", cartao: { grande: "30°" } }] });
    assert.deepEqual(q.linhas.map((l) => [l.nome, l.tom, l.cartao]), [["Sala", "atrasado", undefined], ["Quarto", undefined, { grande: "30°" }]]);
  });
  it("the weather: no unit is °C; only a temperature now is enough; a sky unknown, none", () => {
    assert.deepEqual(cleanTime({ agora: { temp: 21.4, cond: "nada" } }), { un: "°C", agora: { cond: "", texto: "", temp: 21 }, dias: [] });
    assert.equal(cleanTime({ agora: { texto: " " } }), null);
    assert.equal(cleanTime({ agora: "sol" }), null);
  });
});
