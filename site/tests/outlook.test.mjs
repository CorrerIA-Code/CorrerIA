// A agenda do Outlook no site: os apps leem e mudam, e o Outlook de mentira guarda.
import assert from "node:assert/strict";
import { test } from "node:test";
import { paraCa, paraLa } from "../app/lib/outlook.js";
import { vezes } from "../app/lib/recurrence.js";
import { parede } from "../app/lib/calendar.js";
import { abrirFora } from "./_external.mjs";
import { ligarOutlook } from "./_outlook.mjs";

const CAL = "calendar.outlook_trabalho", LA = "AAMkCal/1=", SP = "E. South America Standard Time";
const as = (t) => ({ dateTime: `${t}:00`, timeZone: SP });
const ev = (subject, dia, de, ate, mais = {}) => ({ subject, start: as(`${dia}T${de}`), end: as(`${dia}T${ate}`), ...mais });
const toda = (startDate, pattern, range = {}) => ({ recurrence: { pattern: { interval: 1, ...pattern }, range: { type: "noEnd", startDate, ...range } } });
const conta = (g, mais = {}) => (c) => ({ outlook: { acesso: g.acesso, vale: c.hora + 3000000, itens: [{ la: LA, tipo: "agenda", nome: "Trabalho", grava: true }], ...mais } });
async function abrir(t, antes = () => {}, mais = {}) {
  const g = await ligarOutlook(mais.outlook);
  t.after(() => g.fechar());
  g.agendas[LA] = { pode: true };
  const r = antes(g), c = await abrirFora(t, { enderecos: { outlook: { base: g.url } }, contas: conta(g) });
  await c.traz();
  await c.parado();
  g.pedidos.length = 0;
  return { g, c, r };
}
const mudancas = (g) => g.pedidos.filter((p) => p.metodo !== "GET").map((p) => p.metodo);
const de = (g, id) => g.vezes(g.eventos.get(id), Date.UTC(2027, 1, 1)).map((x) => [new Date(x.ini - 3 * 3600000).toISOString().slice(0, 16), x.subject]);
const quando = (dia, a, b) => ({ dtstart: `${dia}T${a}:00-03:00`, dtend: `${dia}T${b}:00-03:00` });

test("a agenda do Outlook ao lado das do site", async (t) => {
  const { c, g } = await abrir(t, (x) => {
    x.poe(LA, ev("Dentista", "2026-12-29", "10:00", "11:00", { location: { displayName: "Centro" }, body: { contentType: "html", content: "Levar os <b>exames</b><br>e o cart&atilde;o".replace("&atilde;", "ã") } }));
    x.poe(LA, { subject: "Férias", isAllDay: true, start: as("2026-12-30T00:00"), end: as("2027-01-02T00:00") });
    x.poe(LA, ev("Recusado", "2026-12-29", "10:00", "11:00", { mais: { responseStatus: { response: "declined" } } }));
    x.poe(LA, ev("Cancelado", "2026-12-29", "10:00", "11:00", { mais: { isCancelled: true } }));
    x.poe(LA, ev("", "2026-12-31", "10:00", "11:00"));
    x.poe(LA, ev("De três anos atrás", "2023-12-29", "10:00", "11:00"));
  }, { outlook: { porPagina: 2 } });
  assert.deepEqual((await c.faz("config/entity_registry/list")).map((x) => [x.entity_id, x.platform]), [[CAL, "ms365_calendar"]]);
  assert.deepEqual(c.ver(CAL), [["2026-12-29T10:00", "Dentista"], ["2026-12-30", "Férias"], ["2026-12-31T10:00", "Sem título"]]);
  const [a, b] = c.entre(CAL, "2026-12-01", "2027-02-01");
  assert.deepEqual([a.description, a.location, b.start, b.end], ["Levar os exames\ne o cartão", "Centro", "2026-12-30", "2027-01-02"]);
  assert.ok(!c.registro.join().includes(g.acesso));
});

test("criar, mudar e apagar: só vai o que mudou, na hora da casa", async (t) => {
  const { c, g } = await abrir(t);
  await c.cria(CAL, { summary: "Reunião", description: "Pauta\nAta", location: "Sala 2", ...quando("2026-12-29", "14:00", "15:00") });
  const [e] = g.vivos(LA), { transactionId, ...corpo } = g.pedidos.find((p) => p.metodo === "POST").corpo;
  assert.deepEqual(corpo, { subject: "Reunião", body: { contentType: "text", content: "Pauta\nAta" }, location: { displayName: "Sala 2" }, isAllDay: false, start: as("2026-12-29T14:00"), end: as("2026-12-29T15:00") });
  assert.ok(transactionId);
  await c.passa();
  assert.deepEqual(c.entre(CAL, "2026-12-01", "2027-01-01").map((x) => [x.uid, x.start, x.description]), [[e.id, "2026-12-29T14:00:00-03:00", "Pauta\nAta"]], "o mesmo depois de ler de volta");
  g.pedidos.length = 0;
  await c.muda(CAL, e.id, { summary: "Reunião do bairro", description: "Pauta\nAta", location: "Sala 2", ...quando("2026-12-29", "14:00", "15:00") });
  await c.muda(CAL, e.id, { summary: "Reunião do bairro", dtstart: "2026-12-30", dtend: "2026-12-31" });
  assert.deepEqual(g.pedidos.filter((p) => p.metodo === "PATCH").map((p) => p.corpo), [{ subject: "Reunião do bairro" }, { isAllDay: true, start: as("2026-12-30T00:00"), end: as("2026-12-31T00:00") }]);
  await c.muda(CAL, e.id, { summary: "Reunião do bairro", dtstart: "2026-12-30", dtend: "2026-12-31" });
  assert.equal(g.pedidos.filter((p) => p.metodo === "PATCH").length, 2, "igual: nada vai");
  await c.passa();
  assert.deepEqual(c.ver(CAL), [["2026-12-30", "Reunião do bairro"]]);
  await c.apaga(CAL, e.id);
  assert.deepEqual([g.vivos(LA), c.ver(CAL)], [[], []]);
  await assert.rejects(c.apaga(CAL, e.id), { codigo: "not_found" });
});

test("de 5 em 5 minutos vão só as marcas; a leitura inteira é quando algo mudou, de hora em hora ou depois de uma mudança daqui", async (t) => {
  const { c, g } = await abrir(t, (x) => x.poe(LA, ev("Dentista", "2026-12-29", "10:00", "11:00")));
  const inteiras = () => g.pedidos.splice(0).filter((p) => p.q.$select && p.q.$select.includes("body")).length;
  await c.passa();
  assert.deepEqual([g.pedidos.length, inteiras()], [1, 0]);
  const longe = g.poe(LA, ev("Formatura", "2027-08-20", "19:00", "23:00"));
  await c.passa();
  assert.equal(inteiras(), 0);
  c.hora += 60 * 60000;
  await c.traz(), await c.parado(); // com outro acesso: o de antes já venceu
  assert.deepEqual([inteiras(), c.ver(CAL, "2027-08-01", "2027-09-01")], [1, [["2027-08-20T19:00", "Formatura"]]], "o de longe chega em uma hora");
  await c.passa();
  assert.equal(inteiras(), 0, "nada mudou: a hora conta de novo");
  g.poe(LA, ev("Almoço", "2026-12-30", "12:00", "13:00"));
  await c.passa();
  assert.deepEqual([inteiras(), c.ver(CAL).length], [1, 2]);
  g.falha((m) => m === "PATCH", { mudo: true });
  g.falha((m) => m === "PATCH", { mudo: true });
  await assert.rejects(c.muda(CAL, longe, { summary: "Festa" }), { codigo: "fora_mudo" });
  await c.passa();
  assert.ok(inteiras() >= 1, "não respondeu: pode ter mudado, e lê tudo");
});

test("as repetições vão e voltam iguais", () => {
  const terca = "2026-12-29T19:00:00";
  for (const [regra, tipo, volta] of [
    ["FREQ=DAILY", { type: "daily", interval: 1 }],
    ["FREQ=DAILY;INTERVAL=3;COUNT=5", { type: "daily", interval: 3 }],
    ["FREQ=WEEKLY", { type: "weekly", interval: 1, daysOfWeek: ["tuesday"], firstDayOfWeek: "monday" }, "FREQ=WEEKLY;BYDAY=TU"],
    ["FREQ=DAILY;BYDAY=MO,TU,WE,TH,FR", { type: "weekly", interval: 1, daysOfWeek: ["monday", "tuesday", "wednesday", "thursday", "friday"], firstDayOfWeek: "monday" }, "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR"],
    ["FREQ=WEEKLY;INTERVAL=2;BYDAY=TU,TH;WKST=SU", { type: "weekly", interval: 2, daysOfWeek: ["tuesday", "thursday"], firstDayOfWeek: "sunday" }],
    ["FREQ=MONTHLY", { type: "absoluteMonthly", interval: 1, dayOfMonth: 29 }, "FREQ=MONTHLY;BYMONTHDAY=28,29;BYSETPOS=-1"],
    ["FREQ=MONTHLY;BYMONTHDAY=28,29,30,31;BYSETPOS=-1", { type: "absoluteMonthly", interval: 1, dayOfMonth: 31 }],
    ["FREQ=MONTHLY;BYMONTHDAY=-1", { type: "absoluteMonthly", interval: 1, dayOfMonth: 31 }, "FREQ=MONTHLY;BYMONTHDAY=28,29,30,31;BYSETPOS=-1"],
    ["FREQ=MONTHLY;BYMONTHDAY=5", { type: "absoluteMonthly", interval: 1, dayOfMonth: 5 }],
    ["FREQ=MONTHLY;BYDAY=-1TU", { type: "relativeMonthly", interval: 1, daysOfWeek: ["tuesday"], index: "last" }],
    ["FREQ=MONTHLY;BYDAY=TU;BYSETPOS=4", { type: "relativeMonthly", interval: 1, daysOfWeek: ["tuesday"], index: "fourth" }, "FREQ=MONTHLY;BYDAY=4TU"],
    ["FREQ=MONTHLY;BYDAY=MO,TU,WE,TH,FR;BYSETPOS=-1", { type: "relativeMonthly", interval: 1, daysOfWeek: ["monday", "tuesday", "wednesday", "thursday", "friday"], index: "last" }],
    ["FREQ=YEARLY", { type: "absoluteYearly", interval: 1, dayOfMonth: 29, month: 12 }, "FREQ=YEARLY;BYMONTH=12;BYMONTHDAY=28,29;BYSETPOS=-1"],
    ["FREQ=YEARLY;BYMONTH=5;BYDAY=2SU", { type: "relativeYearly", interval: 1, daysOfWeek: ["sunday"], index: "second", month: 5 }],
    ["FREQ=YEARLY;BYMONTH=3;BYMONTHDAY=8;UNTIL=20300308T235959", { type: "absoluteYearly", interval: 1, dayOfMonth: 8, month: 3 }],
  ]) {
    const la = paraLa(regra, terca), v = paraCa(la, terca);
    assert.deepEqual([la.pattern, v], [tipo, volta || regra], regra);
    if (!/=-1$|MONTHLY$/.test(regra)) assert.deepEqual([...vezes(parede(terca), v, Date.UTC(2032, 0))], [...vezes(parede(terca), regra, Date.UTC(2032, 0))], regra);
  }
  assert.equal(paraCa(paraLa("FREQ=MONTHLY", "2026-12-07"), "2026-12-07"), "FREQ=MONTHLY");
  assert.equal(paraCa(paraLa("FREQ=YEARLY;UNTIL=20301207", "2026-12-07"), "2026-12-07"), "FREQ=YEARLY;UNTIL=20301207");
  for (const [regra, fim] of [["UNTIL=20270105T185959", "2027-01-04"], ["UNTIL=20270105T190000", "2027-01-05"], ["UNTIL=20270105T235959", "2027-01-05"]]) assert.equal(paraLa(`FREQ=DAILY;${regra}`, terca).range.endDate, fim, regra);
  for (const r of ["FREQ=MONTHLY;BYMONTHDAY=1,15", "FREQ=MONTHLY;BYDAY=5TU", "FREQ=MONTHLY;BYDAY=TU", "FREQ=MONTHLY;BYMONTHDAY=-2", "FREQ=WEEKLY;BYMONTH=1", "FREQ=DAILY;INTERVAL=2;BYDAY=MO", "FREQ=YEARLY;BYDAY=2SU", "FREQ=YEARLY;BYMONTH=1,7", "FREQ=MONTHLY;BYDAY=1MO,3MO"])
    assert.throws(() => paraLa(r, terca), { message: "O Outlook não aceita esta repetição. Escolha outra." }, r);
});

test("toda semana: uma vez só, esta e as seguintes, tudo", async (t) => {
  const { c, g } = await abrir(t);
  await c.cria(CAL, { summary: "Inglês", rrule: "FREQ=WEEKLY;BYDAY=TU,TH", ...quando("2026-12-01", "19:00", "20:00") });
  const [{ id }] = g.vivos(LA), ver = () => c.ver(CAL, "2026-12-01", "2027-01-16").map(([d, n]) => `${d.slice(8)} ${n}`);
  await c.passa();
  assert.equal(ver().length, 14);
  // uma vez: outra hora, outro nome; outra: tirada
  await c.muda(CAL, id, { summary: "Inglês", ...quando("2026-12-10", "18:00", "19:00") }, "20261210T190000");
  await c.muda(CAL, id, { summary: "Prova", ...quando("2026-12-15", "19:00", "20:00") }, "20261215T190000");
  await c.apaga(CAL, id, "20261224T190000");
  await c.apaga(CAL, id, "20270107T190000");
  const certo = ["01T19:00 Inglês", "03T19:00 Inglês", "08T19:00 Inglês", "10T18:00 Inglês", "15T19:00 Prova", "17T19:00 Inglês", "22T19:00 Inglês", "29T19:00 Inglês", "31T19:00 Inglês", "05T19:00 Inglês", "12T19:00 Inglês", "14T19:00 Inglês"];
  assert.deepEqual(ver(), certo);
  await c.passa();
  assert.deepEqual(ver(), certo, "o mesmo depois de ler de volta");
  await assert.rejects(c.muda(CAL, id, { summary: "Inglês", ...quando("2026-12-30", "19:00", "20:00") }, "20261222T190000"), { message: "O Outlook não deixa um dia da repetição passar por cima de outro." });
  await c.parado();
  // o nome de todas: a mudada à mão com nome próprio fica com o dela
  g.pedidos.length = 0;
  await c.muda(CAL, id, { summary: "Inglês", description: "Livro 3" });
  assert.deepEqual(g.pedidos.filter((p) => p.metodo !== "GET").map((p) => p.corpo), [{ body: { contentType: "text", content: "Livro 3" } }]);
  // desta em diante, noutra hora: o que foi tirado e mudado antes e depois continua, mesmo que o Outlook esqueça
  await c.muda(CAL, id, { summary: "Inglês", rrule: "FREQ=WEEKLY;BYDAY=TU,TH", ...quando("2026-12-22", "20:00", "21:00") }, "20261222T190000", true);
  const depois = [...certo.slice(0, 6), "22T20:00 Inglês", "29T20:00 Inglês", "31T20:00 Inglês", "05T20:00 Inglês", "12T20:00 Inglês", "14T20:00 Inglês"];
  assert.deepEqual(ver(), depois);
  await c.passa();
  assert.deepEqual(ver(), depois, "lá também");
  assert.equal(g.vivos(LA).length, 2);
  // apagar desta em diante
  await c.apaga(CAL, id, "20261215T190000", true);
  await c.passa();
  assert.deepEqual(ver(), [...depois.slice(0, 4), ...depois.slice(6)]);
  assert.equal(g.eventos.get(id).recurrence.range.endDate, "2026-12-14");
  // da primeira em diante é tudo
  await c.apaga(CAL, id, "20261201T190000", true);
  assert.deepEqual([g.vivos(LA).length, ver().length], [1, 6]);
});

test("a hora da série muda, e os dias tirados e mudados à mão continuam", async (t) => {
  const { c, g } = await abrir(t);
  await c.cria(CAL, { summary: "Natação", rrule: "FREQ=DAILY;COUNT=6", ...quando("2026-12-28", "07:00", "08:00") });
  const [{ id }] = g.vivos(LA);
  await c.passa();
  await c.apaga(CAL, id, "20261230T070000");
  await c.muda(CAL, id, { summary: "Natação na praia", ...quando("2026-12-31", "10:00", "11:00") }, "20261231T070000");
  await c.muda(CAL, id, { summary: "Natação", ...quando("2026-12-28", "06:00", "07:00") });
  const certo = [["2026-12-28T06:00", "Natação"], ["2026-12-29T06:00", "Natação"], ["2026-12-31T10:00", "Natação na praia"], ["2027-01-01T06:00", "Natação"], ["2027-01-02T06:00", "Natação"]];
  assert.deepEqual([de(g, id), c.ver(CAL)], [certo, certo]);
  await c.passa();
  assert.deepEqual(c.ver(CAL), certo);
  // o que não repete mais
  await c.muda(CAL, id, { summary: "Natação", rrule: "", ...quando("2026-12-28", "06:00", "07:00") });
  await c.passa();
  assert.deepEqual([g.eventos.get(id).recurrence, c.ver(CAL)], [null, [["2026-12-28T06:00", "Natação"]]]);
});

test("a série que já era do Outlook: o dia todo, o último dia útil e a de outro fuso", async (t) => {
  const { c, g, r: [aluguel, , call] } = await abrir(t, (x) => [
    x.poe(LA, { subject: "Aluguel", isAllDay: true, start: as("2026-01-31T00:00"), end: as("2026-02-01T00:00"), ...toda("2026-01-31", { type: "absoluteMonthly", dayOfMonth: 31 }) }),
    x.poe(LA, ev("Salário", "2026-11-30", "09:00", "09:30", toda("2026-11-30", { type: "relativeMonthly", daysOfWeek: ["monday", "tuesday", "wednesday", "thursday", "friday"], index: "last" }))),
    x.poe(LA, ev("Call", "2026-12-28", "22:00", "23:00", toda("2026-12-28", { type: "daily" }, { type: "numbered", numberOfOccurrences: 4 }))),
  ]);
  const so = (n, a = "2026-12-01", b = "2027-04-01") => c.entre(CAL, a, b).filter((e) => e.summary === n).map((e) => e.start.slice(0, 16));
  assert.deepEqual(so("Aluguel"), ["2026-12-31", "2027-01-31", "2027-02-28", "2027-03-31"]);
  assert.deepEqual(so("Salário"), ["2026-12-31T09:00", "2027-01-29T09:00", "2027-02-26T09:00", "2027-03-31T09:00"]);
  assert.deepEqual(so("Call").length, 4);
  await c.apaga(CAL, aluguel, "20270131");
  await c.muda(CAL, aluguel, { summary: "Aluguel", dtstart: "2027-03-30", dtend: "2027-03-31" }, "20270331");
  await c.passa();
  assert.deepEqual(so("Aluguel"), ["2026-12-31", "2027-02-28", "2027-03-30"]);
  // quem criou mora noutro lugar, com horário de verão: valem os dias que o Outlook conta, e a hora da série muda lá
  const m = g.eventos.get(call), vezesDe = g.vezes;
  g.vezes = (e, ate) => vezesDe(e, ate).map((x) => (e.id === call && x.d > "2026-12-29" ? { ...x, ini: x.ini + 3600000, fim: x.fim + 3600000 } : x));
  m.changeKey = "outra";
  await c.passa();
  assert.deepEqual(so("Call"), ["2026-12-28T22:00", "2026-12-29T22:00", "2026-12-30T23:00", "2026-12-31T23:00"]);
  await assert.rejects(c.muda(CAL, call, { summary: "Call", ...quando("2026-12-28", "20:00", "21:00") }), { codigo: "not_supported", message: /só o Outlook muda/ });
  await assert.rejects(c.muda(CAL, call, { summary: "Call", ...quando("2026-12-29", "20:00", "21:00") }, "20261229T220000", true), { codigo: "not_supported" });
  await c.muda(CAL, call, { summary: "Call da equipe" });
  await c.passa();
  assert.equal(so("Call da equipe").length, 4);
});

test("a parte nova leva os convidados e a descrição com figura; se a de antes não aceita o fim, a nova sai", async (t) => {
  const { c, g, r: id } = await abrir(t, (x) => x.poe(LA, ev("Reunião", "2026-12-07", "09:00", "10:00", {
    ...toda("2026-12-07", { type: "weekly", daysOfWeek: ["monday"] }), attendees: [{ emailAddress: { address: "beto@exemplo.com" }, type: "required" }], categories: ["Trabalho"], body: { contentType: "html", content: "<img src=logo>Pauta" } })));
  const muda = () => c.muda(CAL, id, { summary: "Reunião", description: "Pauta", ...quando("2026-12-28", "10:00", "11:00") }, "20261228T090000", true);
  g.falha((m) => m === "PATCH", { codigo: 400, razao: "ErrorInvalidRequest" });
  await assert.rejects(muda(), { message: "O Outlook não aceitou esta mudança." });
  assert.deepEqual([g.vivos(LA).length, mudancas(g)], [1, ["POST", "PATCH", "DELETE"]]);
  await c.parado();
  await muda();
  const nova = g.vivos(LA).find((e) => e.id !== id);
  assert.deepEqual([nova.attendees[0].emailAddress.address, nova.categories, /<img src=logo>/.test(nova.html), nova.recurrence.range.startDate], ["beto@exemplo.com", ["Trabalho"], true, "2026-12-28"]);
  assert.equal(g.eventos.get(id).recurrence.range.endDate, "2026-12-27");
});

test("sem resposta no meio de criar: não cria dois, e diz o que ver", async (t) => {
  const { c, g } = await abrir(t);
  g.falha((m) => m === "POST", { mudo: true, depois: true });
  await c.cria(CAL, { summary: "Médico", ...quando("2026-12-29", "08:00", "09:00") });
  assert.equal(g.vivos(LA).length, 1);
  assert.equal(c.entre(CAL, "2026-12-28", "2026-12-31")[0].uid, g.vivos(LA)[0].id);
  g.falha((m) => m === "POST", { mudo: true, depois: true });
  await c.cria(CAL, { summary: "Yoga", rrule: "FREQ=DAILY;COUNT=3", ...quando("2026-12-29", "06:00", "07:00") });
  assert.ok(g.eventos.has(c.entre(CAL, "2026-12-28", "2026-12-31").find((e) => e.summary === "Yoga").uid), "o id é o da série, não o da primeira vez");
  for (let i = 0; i < 2; i++) g.falha((m) => m === "POST", { mudo: true });
  await assert.rejects(c.cria(CAL, { summary: "Outro", ...quando("2026-12-29", "08:00", "09:00") }), { codigo: "fora_mudo", message: "O Outlook não respondeu. Veja se o compromisso entrou na agenda antes de criar de novo." });
});

test("os erros dizem o que fazer, a cópia continua e nada é apagado porque voltou vazio", async (t) => {
  const { c, g } = await abrir(t, (x) => {
    for (let i = 1; i < 9; i++) x.poe(LA, ev(`Dia ${i}`, `2027-01-0${i}`, "10:00", "11:00"));
  });
  const erro = () => c.estado(CAL).erro;
  g.falha(() => true, { codigo: 429, razao: "ApplicationThrottled" });
  await c.passa();
  assert.equal(erro(), "O Outlook pediu para esperar. Tente de novo em um minuto.");
  g.pedidos.length = 0;
  await c.passa(1);
  assert.equal(g.pedidos.length, 0, "espera os 2 minutos que ele pediu");
  await c.passa();
  assert.equal(erro(), "");
  g.acesso = "outro";
  await c.passa();
  assert.deepEqual([erro(), c.fora.estado().pede], ["O Outlook está sem acesso agora. Tente de novo em um minuto.", ["outlook"]]);
  await c.traz({ outlook: { ...conta(g)(c).outlook, acesso: "", parou: true } });
  await assert.rejects(c.cria(CAL, { summary: "x", ...quando("2026-12-29", "08:00", "09:00") }), { message: "O Outlook pede para entrar de novo: no CorrerIA, em Configurações › Integrações › Conta do Outlook." });
  await c.traz();
  await c.parado();
  assert.equal(c.ver(CAL).length, 8, "a cópia continua à vista");
  const guardados = new Map(g.eventos);
  g.eventos.clear();
  await c.passa();
  assert.equal(c.ver(CAL).length, 8, "voltou vazio uma vez: não vale");
  for (const [k, v] of guardados) g.eventos.set(k, v);
  await c.passa();
  assert.equal(c.ver(CAL).length, 8);
  g.eventos.clear();
  for (let i = 0; i < 4; i++) await c.passa(2);
  assert.deepEqual([c.ver(CAL), mudancas(g)], [[], []], "três vezes: esvaziaram lá");
});

test("até 4 pedidos de uma vez, e o acesso só vai para o endereço do Outlook", async (t) => {
  const { g, c } = await abrir(t, (x) => {
    x.demora = 40; // numa máquina lenta, uma resposta na hora saía antes de o quarto pedido chegar
    for (let i = 1; i < 10; i++) x.poe(LA, ev(`Série ${i}`, `2026-12-0${i}`, "10:00", "11:00", toda(`2026-12-0${i}`, { type: "absoluteMonthly", dayOfMonth: i })));
  });
  assert.equal(g.maxAbertos, 4);
  g.demora = 1;
  assert.equal(c.ver(CAL, "2026-12-01", "2027-01-01").length, 9);
  const url = g.url;
  g.porPagina = 3;
  g.url = "http://127.0.0.1:9/v1.0";
  c.hora += 61 * 60000;
  await c.traz(), await c.parado();
  assert.equal(c.estado(CAL).erro, "O Outlook respondeu de um jeito que não entendi.");
  g.url = url;
  // apagar a última vez que havia apaga o compromisso
  await c.passa();
  await c.cria(CAL, { summary: "Duas vezes", rrule: "FREQ=DAILY;COUNT=2", ...quando("2026-12-28", "21:00", "22:00") });
  const { id } = g.vivos(LA).at(-1);
  await c.apaga(CAL, id, "20261228T210000");
  await c.apaga(CAL, id, "20261229T210000");
  assert.ok(!g.eventos.has(id));
});
