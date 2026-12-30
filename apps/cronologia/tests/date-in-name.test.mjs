// O que é data e o que é do nome (frontend/src/shared/date-in-name.js, igual no ResolvIA), e o Adicionar que segue o que a pessoa escreve
// (title-date.js). O dia dos testes: sábado, 26/12/2026, 9h.
import "./_lit.mjs";
import { after, before, describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import { html } from "../frontend/vendor/lit-all.min.js";
import { findDate, markedBackground, scrollBackground, brandStyles } from "../frontend/src/shared/date-in-name.js";
import { render, text } from "./_lit.mjs";
import { durationOf, dayNoSentence, TitleDateMixin } from "../frontend/src/screens/calendar/title-date.js";
import { at as local } from "./helpers.mjs";

const now = local(2026, 12, 26, 9);
const finds = (t, o = {}) => findDate(t, { now, ...o });

const YES = [
  ["Ligar para o dentista sexta às 10h", "2027-01-01", "10:00", "Ligar para o dentista"],
  ["Pagar o boleto até sexta", "2027-01-01", null, "Pagar o boleto"],
  ["Amanhã ligar para a Ana", "2026-12-27", null, "Ligar para a Ana"],
  ["Comprar pão amanhã cedo", "2026-12-27", null, "Comprar pão cedo"],
  ["Buscar o Davi hoje às 18:30", "2026-12-26", "18:30", "Buscar o Davi"],
  ["Buscar o Davi às 18h30 hoje", "2026-12-26", "18:30", "Buscar o Davi"],
  ["Reunião na segunda com o Beto", "2026-12-28", null, "Reunião com o Beto"],
  ["Segunda-feira levar o carro", "2026-12-28", null, "Levar o carro"],
  ["Sexta: ligar para o banco", "2027-01-01", null, "Ligar para o banco"],
  ["Entregar o relatório dia 15", "2027-01-15", null, "Entregar o relatório"],
  ["Entregar o relatório até o dia 28", "2026-12-28", null, "Entregar o relatório"],
  ["Pagar o IPTU 15/01", "2027-01-15", null, "Pagar o IPTU"],
  ["Pagar o IPTU em 5/2", "2027-02-05", null, "Pagar o IPTU"],
  ["Pagar o IPTU 15/01/2027", "2027-01-15", null, "Pagar o IPTU"],
  ["Festa da Ana 15 de fevereiro às 3 da tarde", "2027-02-15", "15:00", "Festa da Ana"],
  ["Festa da Ana 1º de março", "2027-03-01", null, "Festa da Ana"],
  ["Trocar o filtro daqui a 2 semanas", "2027-01-09", null, "Trocar o filtro"],
  ["Trocar o filtro daqui a três dias", "2026-12-29", null, "Trocar o filtro"],
  ["Ver o seguro na semana que vem", "2026-12-28", null, "Ver o seguro"],
  ["Ver o seguro mês que vem", "2027-01-01", null, "Ver o seguro"],
  ["Lavar o carro no fim de semana", "2026-12-26", null, "Lavar o carro"],
  ["Fechar as contas até o fim do mês", "2026-12-31", null, "Fechar as contas"],
  ["Tomar o remédio às 8 da noite", "2026-12-26", "20:00", "Tomar o remédio"],
  ["Tomar o remédio às 8h", "2026-12-27", "08:00", "Tomar o remédio"],
  ["Almoço com a Carla domingo ao meio-dia", "2026-12-27", "12:00", "Almoço com a Carla"],
  ["Comprar gelo sábado que vem", "2027-01-02", null, "Comprar gelo"],
  ["Dentista terça, 14h", "2026-12-29", "14:00", "Dentista"],
  ["Dentista terça às 14", "2026-12-29", "14:00", "Dentista"],
  ["Dentista quarta de manhã", "2026-12-30", null, "Dentista de manhã"],
  ["Dentista quarta à noite às 8h", "2026-12-30", "20:00", "Dentista"],
  ["Ligar para a escola depois de amanhã", "2026-12-28", null, "Ligar para a escola"],
  ["Levar o Davi na quinta para a escola", "2026-12-31", null, "Levar o Davi para a escola"],
  ["Reservar o hotel para o próximo sábado", "2027-01-02", null, "Reservar o hotel"],
  ["Consulta às 10h de quinta", "2026-12-31", "10:00", "Consulta"],
  ["Pagar a luz, amanhã.", "2026-12-27", null, "Pagar a luz."],
];
const NO = [
  "Pão de segunda",
  "Segunda via do boleto",
  "Pagar a segunda parcela",
  "Conferir a reunião de sexta",
  "Regar as plantas toda sexta",
  "Colocar 1/2 xícara de açúcar",
  "Comprar tubo de 3/4 de polegada",
  "Comprar cano 3/4",
  "Ver a nota fiscal de 10/11/2026",
  "Fazer o almoço de amanhã",
  "Hoje",
  "Amanhã às 10h",
  "Ligar hoje ou amanhã",
  "Abrir das 8h às 18h",
  "Comprar 10 ovos",
  "Buscar as 3 caixas",
  "Comprar 2h de estacionamento",
  "Terça parte da herança",
  "Quinta da Ana",
  "Sexta edição do livro",
  "Trocar a quarta lâmpada",
  "Férias de 10/01 a 20/01",
  "Férias dia 10 a 20",
  "Rever o que faço hoje em dia",
  "Ler Uma sexta-feira muito louca",
  "Comprar 24/7",
  "Hotel a 2h de São Paulo",
  "Pagar o IPTU 15/01/2020",
  "Conta do dia 15",
  "Todo dia 5 pagar a luz",
  "Pôr na segunda gaveta",
  "Consertar a 2ª porta"
];

describe("a data escrita no nome", () => {
  for (const [t, date, time, name] of YES) {
    it(`«${t}»`, () => {
      const a = finds(t);
      assert.deepEqual(a && [a.date, a.time, a.nome], [date, time, name]);
      assert.equal(t.slice(a.ini, a.fim), a.trecho, "o trecho marcado é o do texto da pessoa");
    });
  }
  it("o que é do nome fica no nome", () => {
    for (const t of NO) assert.equal(finds(t), null, t);
  });
  it("na sexta, «sexta» é a da outra semana; a data que já passou é a do ano que vem", () => {
    const friday = local(2027, 1, 1, 9);
    assert.equal(finds("Ligar sexta", { now: friday }).date, "2027-01-08");
    assert.equal(finds("Ligar 20/12", { now: friday }).date, "2027-12-20");
    assert.equal(finds("Festa 29/02", { now: friday }).date, "2028-02-29");
    assert.equal(finds("Pagar dia 31", { now: local(2027, 2, 3) }).date, "2027-03-31", "o próximo mês que tem o dia 31");
    assert.equal(finds("Revisar daqui a um mês", { now: local(2027, 1, 31) }).date, "2027-02-28");
    assert.equal(finds("Lavar o carro no fim de semana", { now: local(2027, 1, 3) }).date, "2027-01-03", "no domingo, é hoje");
    for (const t of ["Ligar 31/02", "Ligar 10/13", "Ligar dia 45", "Ligar daqui a 0 dias"]) assert.equal(finds(t), null, t);
  });
  it("a hora: a de tarde sem dizer, a madrugada escrita, e o que não é hora", () => {
    const h = (t) => (finds(t) || {}).time;
    assert.deepEqual([h("Ligar hoje às 3"), h("Ligar hoje às 03:00"), h("Ligar hoje às 3 da manhã"), h("Ligar hoje às 9 e meia")], ["15:00", "03:00", "03:00", "09:30"]);
    assert.equal(finds("Ligar hoje às 27h").time, null);
    assert.equal(finds("Ligar às 25h"), null);
  });
  it("com duas datas, vale a última; uma lista sem hora fica com ela no nome", () => {
    assert.equal(finds("Amanhã confirmar o dentista para sexta").date, "2027-01-01");
    const a = finds("Dentista sexta às 10h", { hora: false });
    assert.deepEqual([a.date, a.time, a.nome], ["2027-01-01", null, "Dentista às 10h"]);
    assert.equal(finds("Remédio às 10h", { hora: false }), null);
  });
  it("o trecho desfeito não volta, nem mais comprido", () => {
    assert.equal(finds("Filme Sexta", { nao: "Sexta" }), null);
    assert.equal(finds("Filme Sexta às 10h", { nao: "Sexta" }), null);
    assert.equal(finds("Filme Sexta amanhã", { nao: "Sexta" }).date, "2026-12-27", "outra data, sim");
    for (const t of ["", null, undefined]) assert.equal(finds(t), null);
  });
  it("o fundo do campo: o mesmo texto, com o trecho pintado", () => {
    const t = "Ligar sexta às 10h";
    const v = render(markedBackground(html, t, finds(t))).html;
    assert.match(v, /Ligar <mark>sexta às 10h<\/mark>/);
    assert.equal(text(markedBackground(html, t, null)), "");
    const background = { scrollTop: 0 };
    scrollBackground({ target: { scrollTop: 12, previousElementSibling: background } });
    scrollBackground({ target: { scrollTop: 12, previousElementSibling: null } });
    assert.equal(background.scrollTop, 12);
    assert.match(brandStyles({ cor: "red", fundo: "blue", canto: "3px" }), /mark \{[^}]*background: red/);
  });
});

describe("o Adicionar com a data no nome", () => {
  const opens = (f, dueDate = { hora: true }) => {
    const p = new (TitleDateMixin(class {}))();
    p._listDueDate = () => dueDate;
    p._setForm = (c) => (p._form = { ...p._form, ...c });
    p._form = p._withStart({ mode: "add", title: "", ...f });
    p.writesText = (t) => (p._setForm(p._dateFromTitle(t)), p._form);
    return p;
  };
  const event = (more = {}) => opens({ date: "2026-12-26", endDate: "", start: "10:00", end: "11:30", allDay: false, ...more });
  const task = (dueDate) => opens({ kind: "tarefa", list: "todo.casa", date: "2026-12-26", noDue: false, timed: false, time: "09:00" }, dueDate);
  const grab = (f, ...c) => c.map((k) => f[k]);
  before(() => mock.timers.enable({ apis: ["Date"], now }));
  after(() => mock.timers.reset());

  it("aberto depois das 22h, o evento novo vai das 23:00 às 23:59: a hora do nome ganha 1 hora, não 59 minutos", () => {
    const p = event({ start: "23:00", end: "23:59" });
    p.writesText("Dentista amanhã às 15h");
    assert.deepEqual(grab(p._form, "date", "start", "end"), ["2026-12-27", "15:00", "16:00"]);
    assert.deepEqual([durationOf("22:00", "23:59"), durationOf("23:00", "00:30"), durationOf("10:00", "10:00"), durationOf("10:00", "10:45")], [120, 90, 60, 45]);
  });
  it("no evento, o dia e a hora, com a duração que ele tinha", () => {
    const p = event();
    p.writesText("Dentista sexta");
    assert.deepEqual(grab(p._form, "date", "start", "end"), ["2027-01-01", "10:00", "11:30"], "só o dia: as horas ficam");
    p.writesText("Dentista sexta às 15h");
    assert.deepEqual(grab(p._form, "date", "start", "end", "allDay"), ["2027-01-01", "15:00", "16:30", false]);
    assert.match(text(p._titleField("Título", "Ex.")), /Começa: sexta, 1 de jan de 2027, 15:00/);
    assert.equal(dayNoSentence(p._form), "2026-12-26", "o dia que segue para o próximo é o de antes");
    p._stripSentence();
    assert.deepEqual(grab(p._form, "title", "date", "start"), ["Dentista", "2027-01-01", "15:00"]);
    assert.equal(p._stripSentence().title, "Dentista", "de novo, nada muda");
  });
  it("de dia todo, a hora do nome tira o Dia todo e dura 1 hora; tarde da noite, passa da meia-noite", () => {
    assert.deepEqual(grab(event({ allDay: true, endDate: "2026-12-28" }).writesText("Festa amanhã às 20h"), "allDay", "endDate", "start", "end"), [false, "", "20:00", "21:00"]);
    assert.deepEqual(grab(event().writesText("Festa amanhã às 23h"), "start", "end"), ["23:00", "00:30"]);
  });
  it("aberto num dia do calendário, só a hora fica nesse dia; o dia escrito vale mais", () => {
    assert.deepEqual(grab(event({ date: "2027-01-20" }).writesText("Dentista às 15h"), "date", "start"), ["2027-01-20", "15:00"]);
    assert.equal(event({ date: "2027-01-20" }).writesText("Dentista amanhã às 15h").date, "2026-12-27");
    assert.equal(event().writesText("Dentista às 8h").date, "2026-12-27", "hoje, a hora que já passou é a de amanhã");
  });
  it("o dia que a pessoa escolheu nos botões não muda; editar e duplicar, também não", () => {
    const p = event();
    p._setForm({ date: "2027-02-02" });
    assert.equal(p.writesText("Dentista sexta").date, "2027-02-02");
    assert.equal(p._sentenceFor(p._form), null);
    const e = event();
    e._form = { ...e._form, mode: "edit" };
    assert.equal(e.writesText("Dentista sexta").date, "2026-12-26");
    const d = event();
    delete d._form.inicio; // o Duplicar não passa pelo _withStart
    assert.equal(d.writesText("Dentista sexta").date, "2026-12-26");
  });
  it("apagada do nome, a data volta à de antes; trocada nos botões, fica a trocada", () => {
    const p = event();
    p.writesText("Dentista sexta às 15h");
    p.writesText("Dentista s");
    assert.deepEqual(grab(p._form, "date", "start", "frase", "title"), ["2026-12-26", "10:00", null, "Dentista s"]);
    p.writesText("Dentista sexta");
    p._setForm({ date: "2027-01-02" });
    assert.equal(p.writesText("Dentista sexta!").date, "2027-01-02", "o mesmo trecho não desfaz a troca");
    assert.equal(p.writesText("Dentista").date, "2027-01-02");
  });
  it("um toque no que o app entendeu desfaz, e a data fica no nome", () => {
    const p = event();
    p.writesText("Filme Sexta");
    const v = render(p._titleField("Título", "Ex.")); // os toques do campo: rolar, escrever, teclar, desfazer
    assert.match(v.html, /<mark>Sexta<\/mark>/);
    v.fns.at(-1)({ preventDefault() {} });
    assert.deepEqual(grab(p._form, "date", "frase", "title"), ["2026-12-26", null, "Filme Sexta"]);
    assert.equal(p.writesText("Filme Sexta 2").date, "2026-12-26", "desfeito, não volta");
    assert.equal(p._stripSentence().title, "Filme Sexta 2");
  });
  it("na tarefa, o prazo que a lista guarda: com hora, sem hora ou nenhum", () => {
    assert.deepEqual(grab(task().writesText("Ligar amanhã às 10h"), "date", "timed", "time"), ["2026-12-27", true, "10:00"]);
    assert.deepEqual(grab(task().writesText("Ligar amanhã"), "date", "timed", "time"), ["2026-12-27", false, "09:00"]);
    const s = task({ hora: false });
    s.writesText("Ligar amanhã às 10h");
    assert.deepEqual([s._form.date, s._form.timed, s._stripSentence().title], ["2026-12-27", false, "Ligar às 10h"]);
    assert.equal(task(null).writesText("Ligar amanhã").frase, undefined);
    const p = task();
    p.writesText("Ligar amanhã às 10h");
    assert.match(text(p._titleField("Tarefa", "Ex.")), /Prazo: amanhã, 10:00/);
    p._setForm({ noDue: true });
    assert.equal(p._stripSentence().title, "Ligar amanhã às 10h", "com o Sem prazo, a data é do nome");
  });
  it("na conta, o vencimento, sem hora; na rotina e no remédio, nada", () => {
    const c = opens({ kind: "conta", date: "2026-12-26" });
    assert.equal(c.writesText("Conta de luz dia 15").date, "2027-01-15");
    assert.match(text(c._titleField("Conta", "Ex.")), /Vence: sexta, 15 de jan de 2027/);
    for (const kind of ["rotina", "remedio", "manutencao"]) assert.deepEqual(grab(opens({ kind, date: "2026-12-26" }).writesText("Lavar sexta"), "date", "frase"), ["2026-12-26", undefined]);
  });
  it("o Enter salva só onde a janela pede; com o Shift, quebra a linha", () => {
    const p = event();
    let hasSaved = 0;
    const keyName = (enter, e) => render(p._titleField("Título", "Ex.", enter)).fns.at(-1)({ key: "Enter", preventDefault() {}, ...e });
    keyName(() => hasSaved++, {});
    keyName(() => hasSaved++, { shiftKey: true });
    keyName(null, {});
    assert.equal(hasSaved, 1);
  });
});
