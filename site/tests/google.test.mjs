// O Google Agenda e o Google Tasks no site: os apps leem e mudam, e o Google de mentira guarda.
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { test } from "node:test";
import { stripHTML } from "../app/lib/google.js";
import { openOutside, until } from "./_external.mjs";
import { connectGoogle } from "./_google.mjs";

const SP = "America/Sao_Paulo", CAL = "calendar.google_familia", ITEM_LIST = "todo.google_mercado", LA = "familia@group.calendar.google.com";
const as = (day, time, timezone = SP) => ({ dateTime: `${day}T${time}:00-03:00`, timeZone: timezone });
const ev = (id, day, src, until, more = {}) => ({ id, summary: id, start: as(day, src), end: as(day, until), ...more });
const account = (g, more = {}) => (c) => ({
  google: { acesso: g.acesso, vale: c.hora + 3000000, itens: [{ la: LA, tipo: "agenda", nome: "Família", grava: true }, { la: "L1", tipo: "lista", nome: "Mercado", grava: true }], ...more },
});
async function open(t, before = () => {}, more = {}) {
  const g = await connectGoogle(more.google);
  t.after(() => g.fechar());
  g.agendas[LA] = { eventos: new Map(), pode: true };
  g.listas.L1 = [];
  before(g);
  const c = await openOutside(t, { enderecos: { google: { base: g.url, tarefas: g.url } }, contas: account(g), ...more });
  if (!more.sem) await c.brings(), await c.parado();
  g.pedidos.length = 0;
  return { g, ...c, c };
}
const changes = (g) => g.pedidos.filter((p) => p.metodo !== "GET").map((p) => [p.metodo, p.caminho.split("/").at(-1)]);

test("as agendas do Google ao lado das do site, com o que cada uma deixa fazer", async (t) => {
  const { c, g } = await open(t, (x) => x.put(LA, ev("jantar", "2026-12-29", "19:00", "21:00", { location: "Casa da Carla" })));
  c.casa.criar("agenda", "Família");
  await c.pede("subscribe_events", { event_type: "entity_registry_updated" });
  const r = await c.faz("config/entity_registry/list");
  assert.deepEqual(r.map((x) => [x.entity_id, x.platform, x.original_name]), [["calendar.site_familia", "local_calendar", "Família"], [CAL, "google", "Família"], [ITEM_LIST, "google_tasks", "Mercado"]]);
  assert.deepEqual((await c.faz("get_states")).map((e) => [e.entity_id, e.attributes.supported_features]), [["calendar.site_familia", 7], [CAL, 7], [ITEM_LIST, 95]]);
  const [, l] = await c.pedir("GET", `/calendars/${CAL}?start=2026-12-28T00:00:00-03:00&end=2026-12-31T00:00:00-03:00`);
  assert.deepEqual(l, [{ start: { dateTime: "2026-12-29T19:00:00-03:00" }, end: { dateTime: "2026-12-29T21:00:00-03:00" }, summary: "jantar", description: null, location: "Casa da Carla", uid: "jantar", recurrence_id: null, rrule: null }]);
  assert.deepEqual((await c.pedir("GET", "/calendars"))[1].map((x) => x.entity_id), ["calendar.site_familia", CAL]);
  assert.deepEqual(c.casa.summary().map((x) => x.id), ["calendar.site_familia"], "Administrar o site mostra só as dele");
  // só para ver
  await c.brings({ google: { ...account(g)(c).google, itens: [{ la: LA, tipo: "agenda", nome: "Casa toda", grava: false }] } });
  assert.deepEqual((await c.faz("get_states")).slice(1).map((e) => [e.entity_id, e.attributes.friendly_name, e.attributes.supported_features]), [[CAL, "Casa toda", 0]], "o nome acompanha o de lá, e o id fica");
  await assert.rejects(c.creates(CAL, { summary: "x", dtstart: "2026-12-30", dtend: "2026-12-31" }), { codigo: "not_supported", message: /só para ver/ });
  assert.deepEqual(changes(g), []);
  assert.deepEqual(c.veio.filter((x) => x.type === "event").map((x) => [x.event.data.action, x.event.data.entity_id]), [["remove", ITEM_LIST], ["update", CAL]]);
  // desmarcada: some daqui com a cópia, e lá fica como está
  await c.brings({});
  assert.deepEqual((await c.faz("get_states")).map((e) => e.entity_id), ["calendar.site_familia"]);
  assert.deepEqual(fs.readdirSync(path.join(c.pasta, "casa", "fora")), []);
  assert.equal(g.vivos(LA).length, 1);
});

test("o acesso não fica no disco, nem volta, nem vai para o registro", async (t) => {
  const { c, g } = await open(t);
  g.falha(() => true, { codigo: 400 });
  await assert.rejects(c.creates(CAL, { summary: "Segredo da Ana", dtstart: "2026-12-30", dtend: "2026-12-31" }), { message: "O Google não aceitou esta mudança." });
  const everything = [];
  const advances = (p) => fs.statSync(p).isDirectory() ? fs.readdirSync(p).forEach((x) => advances(path.join(p, x))) : everything.push(fs.readFileSync(p, "utf8"));
  advances(c.pasta);
  const [, e] = await c.pedir("GET", "/correria/agendas");
  assert.equal(e.base, "site");
  assert.ok(![...everything, JSON.stringify(e), ...c.registro].some((x) => x.includes(g.acesso) || x.includes("Segredo")), "nem o acesso, nem o nome do compromisso");
  assert.equal(c.registro.length, 1);
  assert.equal((await c.pedir("POST", "/correria/agendas", "nada"))[0], 400);
  assert.equal((await c.pedir("POST", "/correria/agendas", {}))[0], 400);
  assert.equal(c.fora.itens.length, 2, "um pedido estragado não tira nada");
});

test("com a base no Home Assistant, nada disto aparece; só com os aparelhos nele, aparece", async (t) => {
  const { c, g } = await open(t, () => {}, { sem: true });
  c.ponte.ligar("http://127.0.0.1:9", "x", "ha");
  assert.equal((await c.brings()).base, "ha");
  await c.parado();
  assert.deepEqual([c.casa.todas, g.pedidos], [[], []]);
  c.ponte.ligar("http://127.0.0.1:9", "x", "site");
  await c.passes();
  assert.deepEqual([c.ponte.modo(), c.casa.todas.map((x) => x.id)], ["aparelhos", [CAL, ITEM_LIST]]);
});

test("o que muda no Google chega aqui, só o que mudou, e quem acompanha recebe", async (t) => {
  const { c, g } = await open(t, (x) => {
    for (let i = 10; i < 20; i++) x.put(LA, ev(`dia${i}`, `2026-12-${i}`, "08:00", "09:00"));
    x.put(LA, ev("escritorio", "2026-12-28", "08:00", "18:00", { eventType: "workingLocation" }));
    x.put(LA, ev("recusado", "2026-12-28", "08:00", "18:00", { attendees: [{ self: true, responseStatus: "declined" }] }));
    x.put(LA, { id: "semnome", start: { date: "2026-12-30" }, end: { date: "2026-12-31" } });
  }, { google: { porPagina: 4 } });
  assert.equal(c.view(CAL).length, 11, "em várias páginas; onde a pessoa trabalha e o que ela recusou não são compromissos");
  assert.deepEqual(c.view(CAL).at(-1), ["2026-12-30", "Sem título"]);
  await c.pede("calendar/event/subscribe", { entity_id: CAL, start: "2026-12-01T00:00:00-03:00", end: "2027-01-01T00:00:00-03:00" });
  g.put(LA, ev("novo", "2026-12-25", "12:00", "15:00", { description: "Levar a <b>sobremesa</b><br>e o suco &amp; gelo" }));
  g.tira(LA, "dia10");
  g.pedidos.length = 0;
  await c.passes();
  const came = c.veio.filter((x) => x.type === "event" && x.event.events).at(-1).event.events;
  assert.deepEqual([came.length, came.find((x) => x.uid === "novo").description], [11, "Levar a sobremesa\ne o suco & gelo"]);
  assert.ok(g.pedidos.filter((p) => p.caminho.includes("calendar")).every((p) => p.q.syncToken), "não leu tudo de novo");
  // nada mudou: ninguém é avisado
  const before = c.veio.length;
  await c.passes();
  assert.equal(c.veio.length, before);
  // a marca venceu: lê inteira
  g.vence = g.conta + 1;
  g.put(LA, ev("depois", "2026-12-26", "12:00", "15:00"));
  g.vence = g.conta;
  g.pedidos.length = 0;
  await c.passes();
  assert.ok(c.view(CAL).some((x) => x[1] === "depois"));
  assert.deepEqual([...new Set(g.pedidos.filter((p) => p.caminho.includes("calendar")).map((p) => (p.q.syncToken ? "marca" : "inteira")))], ["marca", "inteira"]);
  // e uma vez por dia, para as vezes contadas andarem com o tempo
  g.pedidos.length = 0;
  c.hora += 1441 * 60000;
  await c.brings();
  await c.parado();
  assert.ok(g.pedidos.some((p) => p.caminho.includes("calendar") && !p.q.syncToken), "inteira");
  assert.ok(!g.pedidos.some((p) => p.q.timeMin), "desde o começo: o compromisso de anos atrás também aparece na busca");
});

test("quem abre uma agenda parada há mais de um minuto faz ler de novo", async (t) => {
  const { c, g } = await open(t);
  g.put(LA, ev("agora", "2026-12-29", "08:00", "09:00"));
  c.view(CAL);
  await c.parado();
  assert.deepEqual(c.view(CAL), [], "lida agora mesmo");
  c.hora += 61000;
  c.view(CAL);
  await c.parado();
  assert.deepEqual(c.view(CAL), [["2026-12-29T08:00", "agora"]]);
});

test("criar, mudar e apagar um compromisso", async (t) => {
  const { c, g } = await open(t);
  await c.creates(CAL, { summary: "Dentista do Davi", dtstart: "2026-12-29T14:00:00", dtend: "2026-12-29T15:00:00", description: "Levar o exame", location: "Rua Um, 10" });
  const [e] = g.vivos(LA);
  assert.deepEqual([e.summary, e.description, e.location, e.start, e.end], ["Dentista do Davi", "Levar o exame", "Rua Um, 10", { dateTime: "2026-12-29T14:00:00-03:00", timeZone: SP }, { dateTime: "2026-12-29T15:00:00-03:00", timeZone: SP }]);
  assert.deepEqual(c.view(CAL), [["2026-12-29T14:00", "Dentista do Davi"]], "os apps já veem");
  // só o que mudou vai
  const integer = { summary: "Dentista do Davi", dtstart: "2026-12-29T16:00:00", dtend: "2026-12-29T17:00:00", description: "Levar o exame", location: "Rua Um, 10" };
  await c.muda(CAL, e.id, integer);
  assert.deepEqual(Object.keys(g.pedidos.at(-1).corpo), ["start", "end"]);
  g.pedidos.length = 0;
  await c.muda(CAL, e.id, integer);
  assert.deepEqual(g.pedidos, [], "nada mudou: nada vai");
  // com hora → o dia todo → com hora
  await c.muda(CAL, e.id, { ...integer, dtstart: "2026-12-30", dtend: "2026-12-31" });
  assert.deepEqual(g.vivos(LA)[0].start, { date: "2026-12-30" });
  await c.muda(CAL, e.id, integer);
  assert.deepEqual(g.vivos(LA)[0].start, { dateTime: "2026-12-29T16:00:00-03:00", timeZone: SP });
  await c.passes();
  assert.deepEqual(c.view(CAL), [["2026-12-29T16:00", "Dentista do Davi"]], "e a leitura diz o mesmo");
  await c.deletes(CAL, e.id);
  assert.deepEqual([g.vivos(LA), c.view(CAL)], [[], []]);
  // apagado lá antes: aqui também some, sem erro
  g.put(LA, ev("some", "2026-12-29", "08:00", "09:00"));
  await c.passes();
  g.tira(LA, "some");
  await c.deletes(CAL, "some");
  assert.deepEqual(c.view(CAL), []);
  await assert.rejects(c.deletes(CAL, "nunca"), { codigo: "not_found" });
  // o que os apps não aceitam nem vai
  g.pedidos.length = 0;
  await assert.rejects(c.creates(CAL, { summary: "", dtstart: "2026-12-30", dtend: "2026-12-31" }), { codigo: "invalid_format" });
  assert.deepEqual(changes(g), []);
});

test("a descrição com as marcas do Google fica como estava quando a pessoa muda outra coisa", async (t) => {
  const html = 'Ver <a href="https://exemplo.com/x">o mapa</a><ul><li>pão</li><li>leite</li></ul>';
  const { c, g } = await open(t, (x) => x.put(LA, ev("e", "2026-12-29", "08:00", "09:00", { description: html })));
  const [e] = c.between(CAL, "2026-12-29", "2026-12-30");
  assert.equal(e.description, "Ver o mapa (https://exemplo.com/x)• pão\n• leite");
  await c.muda(CAL, "e", { summary: "outro nome", description: e.description, dtstart: "2026-12-29T08:00:00", dtend: "2026-12-29T09:00:00" });
  assert.deepEqual([g.vivos(LA)[0].description, g.vivos(LA)[0].summary], [html, "outro nome"]);
  assert.equal(stripHTML("1 < 2 e 3 > 2"), "1 < 2 e 3 > 2", "um texto comum fica como está");
  assert.equal(stripHTML('<a href="https://x.com">https://x.com</a>'), "https://x.com");
});

const WEEK = { recurrence: ["RRULE:FREQ=WEEKLY;BYDAY=TU", "EXDATE;TZID=America/Sao_Paulo:20261215T190000"] };
const TUESDAYS = (x) => x.put(LA, ev("ingles", "2026-12-01", "19:00", "20:00", { ...WEEK, colorId: "5", attendees: [{ email: "beto@exemplo.com" }] }));
const days = (l) => l.map((x) => x[0].slice(5));

test("uma série: só um dia muda ou some, e os outros ficam", async (t) => {
  const { c, g } = await open(t, (x) => {
    TUESDAYS(x);
    const v = x.vezes(LA, "ingles").find((y) => y.start.dateTime.startsWith("2026-12-22"));
    x.put(LA, { ...v, summary: "inglês na casa do Beto", start: as("2026-12-23", "10:00"), end: as("2026-12-23", "11:00") });
  });
  assert.deepEqual(c.view(CAL, "2026-12-01", "2027-01-13"), [["2026-12-01T19:00", "ingles"], ["2026-12-08T19:00", "ingles"], ["2026-12-23T10:00", "inglês na casa do Beto"], ["2026-12-29T19:00", "ingles"], ["2027-01-05T19:00", "ingles"], ["2027-01-12T19:00", "ingles"]]);
  const occasion = "20261229T190000";
  assert.ok(c.between(CAL, "2026-12-29", "2026-12-30").every((e) => e.recurrence_id === occasion && e.rrule === "FREQ=WEEKLY;BYDAY=TU"));
  await c.muda(CAL, "ingles", { summary: "prova de inglês", dtstart: "2026-12-29T18:00:00", dtend: "2026-12-29T20:00:00" }, occasion);
  assert.deepEqual(changes(g), [["PATCH", "ingles_20261229T220000Z"]]);
  await c.deletes(CAL, "ingles", "20270105T190000");
  await c.muda(CAL, "ingles", { summary: "na casa da Carla" }, "20261222T190000"); // já mudada: nem procura
  assert.deepEqual(g.pedidos.slice(-1).map((p) => [p.metodo, p.corpo]), [["PATCH", { summary: "na casa da Carla" }]]);
  const wants = [["2026-12-01T19:00", "ingles"], ["2026-12-08T19:00", "ingles"], ["2026-12-23T10:00", "na casa da Carla"], ["2026-12-29T18:00", "prova de inglês"], ["2027-01-12T19:00", "ingles"]];
  assert.deepEqual(c.view(CAL, "2026-12-01", "2027-01-13"), wants);
  c.fora.itens.forEach((x) => (c.fora._alive(x).d.marca = "")); // lida inteira de novo, diz o mesmo
  await c.passes();
  assert.deepEqual(c.view(CAL, "2026-12-01", "2027-01-13"), wants);
  assert.equal(g.vivos(LA).length, 1);
  await assert.rejects(c.muda(CAL, "ingles", { summary: "x" }, "20261230T190000"), { codigo: "not_found" });
});

test("uma série: este e os seguintes viram outra, e a de antes acaba na véspera", async (t) => {
  const { c, g } = await open(t, (x) => {
    TUESDAYS(x);
    const v = x.vezes(LA, "ingles").find((y) => y.start.dateTime.startsWith("2027-01-19"));
    x.put(LA, { ...v, summary: "prova", start: as("2027-01-20", "19:00"), end: as("2027-01-20", "20:00") });
  });
  await c.deletes(CAL, "ingles", "20270112T190000");
  await c.muda(CAL, "ingles", { summary: "inglês novo", description: null, location: null, dtstart: "2026-12-29T18:00:00", dtend: "2026-12-29T19:00:00", rrule: "FREQ=WEEKLY;BYDAY=TU" }, "20261229T190000", true);
  const [stale, newOne] = g.vivos(LA);
  assert.deepEqual(stale.recurrence, ["RRULE:FREQ=WEEKLY;BYDAY=TU;UNTIL=20261229T215959Z", "EXDATE;TZID=America/Sao_Paulo:20261215T190000"]);
  assert.deepEqual([newOne.summary, newOne.recurrence, newOne.colorId, newOne.attendees], ["inglês novo", ["RRULE:FREQ=WEEKLY;BYDAY=TU", "EXDATE;TZID=America/Sao_Paulo:20270112T180000"], "5", [{ email: "beto@exemplo.com" }]]);
  const wants = [["2026-12-08T19:00", "ingles"], ["2026-12-22T19:00", "ingles"], ["2026-12-29T18:00", "inglês novo"], ["2027-01-05T18:00", "inglês novo"], ["2027-01-20T19:00", "prova"], ["2027-01-26T18:00", "inglês novo"]];
  await c.parado();
  assert.deepEqual(c.view(CAL, "2026-12-02", "2027-01-31"), wants, "o dia tirado continua fora, e o mudado à mão continua mudado");
  await c.deletes(CAL, newOne.id, "20270119T180000", true);
  await c.parado();
  assert.deepEqual(c.view(CAL, "2026-12-02", "2027-01-31"), wants.slice(0, 4));
  // da primeira em diante é a série toda
  await c.deletes(CAL, newOne.id, "20261229T180000", true);
  assert.deepEqual(g.vivos(LA).map((e) => e.id), ["ingles"]);
  await c.muda(CAL, "ingles", { summary: "Inglês", dtstart: "2026-12-01T17:00:00", dtend: "2026-12-01T18:00:00", rrule: "FREQ=WEEKLY;UNTIL=20261229T215959Z;BYDAY=TU" }, "20261201T190000", true);
  assert.equal(g.vivos(LA).length, 1);
  assert.match(g.vivos(LA)[0].recurrence[1], /^EXDATE;TZID=America\/Sao_Paulo:20261215T170000/, "os dias tirados acompanham a hora nova");
  await c.parado();
  assert.deepEqual(days(c.view(CAL)), ["12-01T17:00", "12-08T17:00", "12-22T17:00", "12-29T17:00"]);
});

test("dez vezes, mudado na quarta: a parte nova tem as que faltam; se a de antes não acaba, a nova sai", async (t) => {
  const { c, g } = await open(t, (x) => x.put(LA, { id: "remedio", summary: "remédio", start: { date: "2026-12-20" }, end: { date: "2026-12-21" }, recurrence: ["RRULE:FREQ=DAILY;COUNT=10"] }));
  const change = () => c.muda(CAL, "remedio", { summary: "remédio novo", dtstart: "2026-12-23", dtend: "2026-12-24", rrule: "FREQ=DAILY;COUNT=10" }, "20261223", true);
  g.falha((m, u, d) => m === "PATCH" && d.recurrence, { codigo: 403, razao: "forbidden" });
  await assert.rejects(change(), { message: "O Google não deixa: só quem criou pode mudar." });
  assert.deepEqual(g.vivos(LA).map((e) => e.recurrence[0]), ["RRULE:FREQ=DAILY;COUNT=10"]);
  await c.parado();
  assert.equal(c.view(CAL).length, 10);
  await change();
  assert.deepEqual(g.vivos(LA).map((e) => e.recurrence[0]), ["RRULE:FREQ=DAILY;UNTIL=20261222", "RRULE:FREQ=DAILY;COUNT=7"]);
  await c.parado();
  assert.deepEqual(c.view(CAL).map((x) => x[1]), [...Array(3).fill("remédio"), ...Array(7).fill("remédio novo")]);
});

test("um compromisso que passa a repetir, e um que deixa de repetir", async (t) => {
  const { c, g } = await open(t);
  const base = { summary: "Feira", dtstart: "2026-12-26T08:00:00", dtend: "2026-12-26T09:00:00" };
  await c.creates(CAL, base);
  const { id } = g.vivos(LA)[0];
  await c.muda(CAL, id, { ...base, rrule: "FREQ=WEEKLY;UNTIL=20270110" });
  assert.deepEqual(g.vivos(LA)[0].recurrence, ["RRULE:FREQ=WEEKLY;UNTIL=20270111T025959Z"], "o fim vai na hora de Greenwich");
  await c.parado();
  assert.deepEqual(days(c.view(CAL)), ["12-26T08:00", "01-02T08:00", "01-09T08:00"]);
  await c.muda(CAL, id, { ...base, rrule: "" });
  assert.equal(g.vivos(LA)[0].recurrence, undefined);
  await c.creates(CAL, { ...base, summary: "Academia", rrule: "FREQ=MONTHLY;BYDAY=1SA" });
  await c.parado();
  assert.deepEqual(c.view(CAL), [["2026-12-26T08:00", "Feira"], ["2026-12-26T08:00", "Academia"], ["2027-01-02T08:00", "Academia"]].filter((x) => x[0] !== "2026-12-26T08:00" || x[1] === "Feira"));
});

test("a série que o site não sabe contar: valem as vezes que o Google conta", async (t) => {
  const { c } = await open(t, (x) => {
    x.put(LA, { id: "reuniao", summary: "reunião de Lisboa", start: { dateTime: "2026-12-07T09:00:00Z", timeZone: "Europe/Lisbon" }, end: { dateTime: "2026-12-07T10:00:00Z", timeZone: "Europe/Lisbon" }, recurrence: ["RRULE:FREQ=WEEKLY;UNTIL=20270104T100000Z"] });
    x.put(LA, ev("datas", "2026-12-10", "08:00", "09:00", { recurrence: ["RDATE;TZID=America/Sao_Paulo:20261224T080000"] }));
  });
  assert.deepEqual(c.view(CAL).filter((x) => x[1] === "datas"), [["2026-12-10T08:00", "datas"], ["2026-12-24T08:00", "datas"]]);
  assert.deepEqual(days(c.view(CAL).filter((x) => x[1] !== "datas")), ["12-07T06:00", "12-14T06:00", "12-21T06:00", "12-28T06:00", "01-04T06:00"]);
  const isEqual = { dtstart: "2026-12-07T06:00:00", dtend: "2026-12-07T07:00:00", rrule: "FREQ=WEEKLY;UNTIL=20270104T100000Z" };
  await c.muda(CAL, "reuniao", { summary: "Lisboa", ...isEqual });
  await c.muda(CAL, "reuniao", { summary: "Lisboa cedo", dtstart: "2026-12-21T05:00:00", dtend: "2026-12-21T06:00:00" }, "20261221T060000");
  await c.deletes(CAL, "reuniao", "20261228T060000");
  await assert.rejects(c.muda(CAL, "reuniao", { summary: "Lisboa", ...isEqual, dtstart: "2026-12-07T07:00:00", dtend: "2026-12-07T08:00:00" }), { codigo: "not_supported", message: /mude a hora e a repetição lá/ });
  await assert.rejects(c.muda(CAL, "reuniao", { summary: "Lisboa", ...isEqual }, "20261221T060000", true), { codigo: "not_supported" });
  await c.deletes(CAL, "reuniao", "20270104T060000", true);
  await c.parado();
  const wants = [["2026-12-07T06:00", "Lisboa"], ["2026-12-14T06:00", "Lisboa"], ["2026-12-21T05:00", "Lisboa cedo"]];
  assert.deepEqual(c.view(CAL).filter((x) => x[1] !== "datas"), wants);
});

test("o Google não responde: vale a última cópia, e a mudança é recusada na hora", async (t) => {
  const { c, g } = await open(t, (x) => x.put(LA, ev("a", "2026-12-29", "08:00", "09:00")));
  const fell = () => true;
  for (let i = 0; i < 6; i++) g.falha(fell, i % 2 ? { mudo: true } : { codigo: 503 });
  await c.passes(); // cada leitura tenta duas vezes: a da agenda e as duas da lista
  assert.equal(c.estado(CAL).erro, "O Google não respondeu. Tente de novo daqui a pouco.");
  assert.deepEqual(c.view(CAL), [["2026-12-29T08:00", "a"]]);
  g.falhas.length = 0;
  g.falha((m) => m === "PATCH", { mudo: true });
  g.falha((m) => m === "PATCH", { mudo: true });
  await assert.rejects(c.muda(CAL, "a", { summary: "b" }), { codigo: "fora_mudo", message: "O Google não respondeu. Tente de novo daqui a pouco." });
  await c.parado();
  assert.deepEqual([c.view(CAL), c.estado(CAL).erro], [[["2026-12-29T08:00", "a"]], ""]);
  // criou, e a resposta se perdeu: o segundo pedido não cria outro
  g.falha((m) => m === "POST", { mudo: true, depois: true });
  await c.creates(CAL, { summary: "uma vez", dtstart: "2026-12-30", dtend: "2026-12-31" });
  assert.equal(g.vivos(LA).filter((e) => e.summary === "uma vez").length, 1);
  // desligado e ligado de novo: a cópia está no disco
  const { ExternalAccess } = await import("../app/lib/external.js");
  const f = new ExternalAccess(c.pasta);
  t.after(() => f.fechar());
  assert.equal(f.lista.length, 2);
  assert.equal(Object.keys(f.dentro(CAL).eventos).length, 2);
});

test("o acesso venceu, o Google pediu para esperar, a permissão falta", async (t) => {
  const { c, g } = await open(t, (x) => x.put(LA, ev("a", "2026-12-29", "08:00", "09:00")));
  g.acesso = "outro";
  await assert.rejects(c.muda(CAL, "a", { summary: "b" }), { codigo: "fora_sem_acesso", message: "O Google está sem acesso agora. Tente de novo em um minuto." });
  assert.deepEqual((await c.pedir("GET", "/correria/agendas"))[1].pede, ["google"]);
  const r = await c.brings({ google: { ...account(g)(c).google, acesso: "", parou: true } });
  assert.deepEqual([r.pede, r.itens.length], [["google"], 2]);
  await assert.rejects(c.muda(CAL, "a", { summary: "b" }), { message: "O Google pede para entrar de novo: no CorrerIA, em Configurações › Integrações › Conta do Google." });
  assert.deepEqual(c.view(CAL), [["2026-12-29T08:00", "a"]], "a cópia continua à vista");
  assert.deepEqual((await c.brings()).pede, []);
  await c.muda(CAL, "a", { summary: "b" });
  g.falha((m) => m === "PATCH", { codigo: 403, razao: "rateLimitExceeded" });
  await assert.rejects(c.muda(CAL, "a", { summary: "c" }), { codigo: "fora_espera" });
  g.pedidos.length = 0;
  await assert.rejects(c.muda(CAL, "a", { summary: "c" }), { codigo: "fora_espera" });
  assert.deepEqual(g.pedidos, [], "espera de verdade");
  c.hora += 61000;
  await c.muda(CAL, "a", { summary: "c" });
  for (const [failure, sentence] of [
    [{ codigo: 403, razao: "accessNotConfigured" }, /Falta ativar isto no Google/],
    [{ codigo: 403, razao: "x", mais: { details: [{ reason: "SERVICE_DISABLED" }] } }, /Falta ativar isto no Google/],
    [{ codigo: 403, razao: "insufficientPermissions" }, /Falta permitir isto/],
    [{ codigo: 403, razao: "forbidden" }, /só quem criou pode mudar/],
  ]) {
    g.falha((m) => m === "PATCH", failure);
    await assert.rejects(c.muda(CAL, "a", { summary: "d" }), { message: sentence });
  }
  g.falha((m) => m === "PATCH", { codigo: 403, razao: "quotaExceeded" });
  await assert.rejects(c.muda(CAL, "a", { summary: "d" }), { codigo: "fora_espera" });
  c.hora += 61000;
  g.falha((m) => m === "PATCH", { codigo: 429 });
  await assert.rejects(c.pedir("POST", "/services/todo/add_item", { entity_id: ITEM_LIST, item: "x" }).then(() => c.muda(CAL, "a", { summary: "d" })), { codigo: "fora_espera" });
  assert.deepEqual(await c.pedir("POST", "/services/todo/add_item", { entity_id: ITEM_LIST, item: "y" }), [503, { message: "O Google pediu para esperar. Tente de novo em um minuto." }]);
});

test("voltou vazia, ou com muito menos: só vale na terceira leitura, e nada é apagado lá", async (t) => {
  const { c, g } = await open(t, (x) => {
    for (let i = 0; i < 6; i++) x.tarefa("L1", { title: `item ${i}` });
  });
  const items = () => c.casa.dentro(ITEM_LIST).itens.length, everyOne = g.listas.L1;
  g.listas.L1 = everyOne.slice(0, 2);
  await c.passes();
  await c.passes(1);
  assert.equal(items(), 6);
  await c.passes(1);
  assert.equal(items(), 2);
  g.listas.L1 = [];
  await c.passes();
  assert.equal(items(), 2);
  g.listas.L1 = everyOne;
  await c.passes(1);
  assert.equal(items(), 6, "era um engano: voltou");
  assert.deepEqual(changes(g), []);
});

test("quem muda no meio de uma leitura: vale a mudança", async (t) => {
  const { c, g } = await open(t, (x) => x.put(LA, ev("a", "2026-12-29", "08:00", "09:00")));
  let release;
  const stuck = new Promise((ok) => (release = ok));
  g.antes = async (m, u) => {
    if (m === "GET" && u.searchParams.has("syncToken") && !g.presa) {
      g.presa = true;
      await stuck;
    }
  };
  g.put(LA, ev("b", "2026-12-30", "08:00", "09:00"));
  c.hora += 6 * 60000;
  c.fora.minute();
  await until(() => g.presa);
  await c.muda(CAL, "a", { summary: "mudado aqui" });
  release();
  await c.parado();
  assert.deepEqual(c.view(CAL), [["2026-12-29T08:00", "mudado aqui"]]);
  await c.passes(1);
  assert.deepEqual(c.view(CAL), [["2026-12-29T08:00", "mudado aqui"], ["2026-12-30T08:00", "b"]]);
});

const read = async (c) => (await c.faz("todo/item/list", { entity_id: ITEM_LIST })).items;
const names = (l) => l.map((x) => x.summary ?? x.title);

test("Google Tasks: a lista na ordem de lá, com as de dentro e todas as concluídas", async (t) => {
  const { c, g } = await open(t, (x) => {
    x.tarefa("L1", { title: "pão", notes: "integral", due: "2026-12-30T00:00:00.000Z" });
    const party = x.tarefa("L1", { title: "festa" });
    x.tarefa("L1", { title: "leite" });
    x.tarefa("L1", { title: "bolo", parent: party });
    x.tarefa("L1", { title: " " });
    x.tarefa("L1", { title: "ovos", status: "completed", completed: "2026-12-27T10:00:00.000Z", hidden: true });
    x.tarefa("L1", { title: "de 2020", status: "completed", completed: "2020-12-27T10:00:00.000Z", hidden: true });
  }, { google: { porPagina: 2 } });
  const l = await read(c);
  assert.deepEqual(names(l), ["pão", "festa", "bolo", "leite", "ovos", "de 2020"], "as concluídas antigas, no fim");
  assert.deepEqual(l[0], { summary: "pão", uid: l[0].uid, status: "needs_action", due: "2026-12-30", description: "integral" });
  assert.equal(l[4].status, "completed");
  assert.equal(c.casa.estado(ITEM_LIST).state, "4");
  // as antigas são lidas uma vez por dia; entre uma leitura e outra, a que sai por aqui não volta
  const old = () => g.pedidos.filter((p) => p.q.completedMax).length, first = old();
  g.tarefa("L1", { title: "café" });
  await c.passes();
  assert.deepEqual([names(await read(c)).length, old()], [7, first]);
  await c.servico("remove_item", ITEM_LIST, { item: "de 2020" });
  await c.passes();
  assert.deepEqual([names(await read(c)).includes("de 2020"), old()], [false, first]);
  g.tarefa("L1", { title: "de 2019", status: "completed", completed: "2019-12-27T10:00:00.000Z", hidden: true });
  c.hora += 1441 * 60000;
  await c.brings();
  await c.parado();
  assert.ok(names(await read(c)).includes("de 2019"), "no dia seguinte, lê de novo");
});

test("Google Tasks: pôr, mudar, concluir, tirar e mover", async (t) => {
  const { c, g } = await open(t);
  for (const item of ["pão", "leite", "ovos"]) await c.servico("add_item", ITEM_LIST, { item });
  assert.deepEqual([names(await read(c)), names(g.listas.L1)], [["pão", "leite", "ovos"], ["pão", "leite", "ovos"]], "no fim da lista, como nas do site");
  await c.servico("update_item", ITEM_LIST, { item: "leite", rename: "leite sem lactose", description: "dois", due_datetime: "2026-12-31T18:00:00-03:00" });
  let la = g.listas.L1[1];
  assert.deepEqual([la.title, la.notes, la.due], ["leite sem lactose", "dois", "2026-12-31T00:00:00.000Z"]);
  assert.equal((await read(c))[1].due, "2026-12-31", "o Google só guarda o dia");
  g.pedidos.length = 0;
  await c.servico("update_item", ITEM_LIST, { item: la.id, rename: "leite sem lactose", description: "dois", due_date: "2026-12-31", status: "needs_action" });
  assert.deepEqual(changes(g), [], "nada mudou");
  await c.servico("update_item", ITEM_LIST, { item: la.id, description: null, due_date: null });
  la = g.listas.L1[1];
  assert.deepEqual([la.notes, la.due], [undefined, undefined]);
  await c.servico("update_item", ITEM_LIST, { item: "pão", status: "completed" });
  assert.equal(g.listas.L1[0].status, "completed");
  await c.passes();
  assert.deepEqual((await read(c)).map((x) => [x.summary, x.status]), [["pão", "completed"], ["leite sem lactose", "needs_action"], ["ovos", "needs_action"]]);
  await c.servico("update_item", ITEM_LIST, { item: "pão", status: "needs_action" });
  assert.deepEqual([g.listas.L1[0].status, g.listas.L1[0].completed], ["needsAction", undefined]);
  const [bread, milk, eggs] = g.listas.L1.map((x) => x.id);
  await c.faz("todo/item/move", { entity_id: ITEM_LIST, uid: bread, previous_uid: eggs });
  await c.faz("todo/item/move", { entity_id: ITEM_LIST, uid: eggs });
  assert.deepEqual([g.listas.L1.map((x) => x.id), (await read(c)).map((x) => x.uid)], [[eggs, milk, bread], [eggs, milk, bread]]);
  await c.servico("update_item", ITEM_LIST, { item: milk, status: "completed" });
  await c.servico("update_item", ITEM_LIST, { item: eggs, status: "completed" });
  await c.servico("remove_completed_items", ITEM_LIST);
  assert.deepEqual([names(g.listas.L1), names(await read(c))], [["pão"], ["pão"]]);
  await c.servico("remove_item", ITEM_LIST, { item: ["pão"] });
  assert.deepEqual([g.listas.L1, await read(c)], [[], []]);
  await assert.rejects(c.servico("remove_item", ITEM_LIST, { item: ["pão"] }), { codigo: "not_found" });
});

test("Google Tasks: mover com as de dentro, e a que não respondeu não é posta duas vezes", async (t) => {
  const { c, g } = await open(t, (x) => {
    const party = x.tarefa("L1", { title: "festa" });
    x.tarefa("L1", { title: "bolo", parent: party });
    x.tarefa("L1", { title: "pão" });
    x.tarefa("L1", { title: "leite" });
  });
  const uid = Object.fromEntries((await read(c)).map((x) => [x.summary, x.uid])), move = (src, to) => c.faz("todo/item/move", { entity_id: ITEM_LIST, uid: uid[src], previous_uid: uid[to] });
  await move("pão", "bolo");
  assert.equal(g.listas.L1.find((x) => x.title === "pão").parent, uid.festa, "depois de uma de dentro, entra junto");
  await move("festa", "leite");
  await c.parado();
  assert.deepEqual(names(await read(c)), ["leite", "festa", "bolo", "pão"]);
  g.falha((m) => m === "POST", { mudo: true, depois: true });
  await assert.rejects(c.servico("add_item", ITEM_LIST, { item: "suco" }), { message: /Veja se entrou na lista/ });
  await c.parado();
  assert.deepEqual([g.listas.L1.filter((x) => x.title === "suco").length, names(await read(c)).includes("suco")], [1, true]);
});

test("o convite recusado e o lugar de trabalho não aparecem; o fuso de outro lugar só conta aqui quando anda junto com o da casa", async (t) => {
  const whole = (id, timezone, more = {}) => ev(id, "2026-12-29", "08:00", "09:00", { start: as("2026-12-29", "08:00", timezone), end: as("2026-12-29", "09:00", timezone), recurrence: ["RRULE:FREQ=DAILY;COUNT=2"], ...more });
  const { c, g } = await open(t, (x) => {
    x.put(LA, ev("recusado", "2026-12-29", "10:00", "11:00", { attendees: [{ self: true, responseStatus: "declined" }] }));
    x.put(LA, ev("aceito", "2026-12-29", "10:00", "11:00", { summary: undefined, attendees: [{ responseStatus: "declined" }, { self: true, responseStatus: "accepted" }] }));
    x.put(LA, ev("escritorio", "2026-12-29", "09:00", "18:00", { eventType: "workingLocation" }));
    x.put(LA, whole("bahia", "America/Bahia"));
    x.put(LA, whole("lisboa", "Europe/Lisbon"));
    x.put(LA, whole("marte", "Marte/Cratera"));
    x.put(LA, whole("avulsas", SP, { recurrence: ["RDATE;TZID=America/Sao_Paulo:20270105T080000"] }));
  });
  assert.deepEqual(c.view(CAL).sort(), [
    ...["avulsas", "bahia", "lisboa", "marte"].map((x) => ["2026-12-29T08:00", x]), ["2026-12-29T10:00", "Sem título"],
    ...["bahia", "lisboa", "marte"].map((x) => ["2026-12-30T08:00", x]), ["2027-01-05T08:00", "avulsas"],
  ].sort());
  // recusou depois: some na leitura seguinte
  Object.assign(g.agendas[LA].eventos.get("aceito").attendees[1], { responseStatus: "declined" });
  g.put(LA, g.agendas[LA].eventos.get("aceito"));
  g.vence = g.conta + 1; // a marca venceu: o site lê tudo de novo
  await c.passes();
  assert.ok(!c.view(CAL).some((x) => x[1] === "Sem título"));
  // quem conta: a da Bahia é daqui; as outras são as vezes que o Google disse
  assert.deepEqual([...new Set(g.pedidos.filter((p) => p.caminho.endsWith("/instances")).map((p) => p.caminho.split("/").at(-2)))].sort(), ["avulsas", "lisboa", "marte"]);
});

test("chamado só para um dia da série de outra pessoa: aquele dia aparece sozinho, e some quando é desmarcado", async (t) => {
  const one = (time) => ev("reuniao_20261230T130000Z", "2026-12-30", time, "11:30", { summary: "Reunião", recurringEventId: "reuniao", originalStartTime: as("2026-12-30", "10:00") });
  const { c, g } = await open(t, (x) => x.put(LA, one("10:00")));
  assert.deepEqual(c.view(CAL), [["2026-12-30T10:00", "Reunião"]]);
  g.put(LA, one("11:00"));
  await c.passes();
  assert.deepEqual(c.view(CAL), [["2026-12-30T11:00", "Reunião"]]);
  g.tira(LA, "reuniao_20261230T130000Z");
  await c.passes();
  assert.deepEqual(c.view(CAL), []);
});

test("a descrição do Google vira só o texto", () => {
  assert.equal(stripHTML("sem marca nenhuma, 2 < 3"), "sem marca nenhuma, 2 < 3");
  assert.equal(stripHTML('<p>Trazer:</p><ul><li>pão</li><li>café &amp; leite</li></ul><a href="https://exemplo.com/a">https://exemplo.com/a</a><br><a href="https://exemplo.com/b">o mapa</a>'),
    "Trazer:\n• pão\n• café & leite\n\nhttps://exemplo.com/a\no mapa (https://exemplo.com/b)");
});

test("mais de 40 agendas e listas escolhidas aparecem todas", async (t) => {
  const g = await connectGoogle();
  t.after(() => g.fechar());
  const many = Array.from({ length: 70 }, (_, i) => `c${i}@exemplo.com`);
  for (const id of many) g.agendas[id] = structuredClone(Object.values(g.agendas)[0] || {});
  const c = await openOutside(t, { enderecos: { google: { base: g.url, tarefas: g.url } }, contas: () => ({}) });
  await c.brings({ google: { acesso: g.acesso, vale: c.hora + 3000000, itens: many.map((la, i) => ({ la, tipo: "agenda", nome: `Agenda ${"x".repeat(100)} ${i}`, grava: false })) } });
  assert.equal(c.fora.itens.length, 70);
  assert.ok(c.fora.itens.every((x, i) => x.nome.endsWith(` ${i}`)), "nem o fim do nome se perde");
});
