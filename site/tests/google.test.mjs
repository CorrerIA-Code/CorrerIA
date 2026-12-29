// O Google Agenda e o Google Tasks no site: os apps leem e mudam, e o Google de mentira guarda.
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { test } from "node:test";
import { semHTML } from "../app/lib/google.js";
import { abrirFora, ate } from "./_external.mjs";
import { ligarGoogle } from "./_google.mjs";

const SP = "America/Sao_Paulo", CAL = "calendar.google_familia", LISTA = "todo.google_mercado", LA = "familia@group.calendar.google.com";
const as = (dia, hora, fuso = SP) => ({ dateTime: `${dia}T${hora}:00-03:00`, timeZone: fuso });
const ev = (id, dia, de, ate_, mais = {}) => ({ id, summary: id, start: as(dia, de), end: as(dia, ate_), ...mais });
const conta = (g, mais = {}) => (c) => ({
  google: { acesso: g.acesso, vale: c.hora + 3000000, itens: [{ la: LA, tipo: "agenda", nome: "Família", grava: true }, { la: "L1", tipo: "lista", nome: "Mercado", grava: true }], ...mais },
});
async function abrir(t, antes = () => {}, mais = {}) {
  const g = await ligarGoogle(mais.google);
  t.after(() => g.fechar());
  g.agendas[LA] = { eventos: new Map(), pode: true };
  g.listas.L1 = [];
  antes(g);
  const c = await abrirFora(t, { enderecos: { google: { base: g.url, tarefas: g.url } }, contas: conta(g), ...mais });
  if (!mais.sem) await c.traz(), await c.parado();
  g.pedidos.length = 0;
  return { g, ...c, c };
}
const mudancas = (g) => g.pedidos.filter((p) => p.metodo !== "GET").map((p) => [p.metodo, p.caminho.split("/").at(-1)]);

test("as agendas do Google ao lado das do site, com o que cada uma deixa fazer", async (t) => {
  const { c, g } = await abrir(t, (x) => x.poe(LA, ev("jantar", "2026-12-29", "19:00", "21:00", { location: "Casa da Carla" })));
  c.casa.criar("agenda", "Família");
  await c.pede("subscribe_events", { event_type: "entity_registry_updated" });
  const r = await c.faz("config/entity_registry/list");
  assert.deepEqual(r.map((x) => [x.entity_id, x.platform, x.original_name]), [["calendar.site_familia", "local_calendar", "Família"], [CAL, "google", "Família"], [LISTA, "google_tasks", "Mercado"]]);
  assert.deepEqual((await c.faz("get_states")).map((e) => [e.entity_id, e.attributes.supported_features]), [["calendar.site_familia", 7], [CAL, 7], [LISTA, 95]]);
  const [, l] = await c.pedir("GET", `/calendars/${CAL}?start=2026-12-28T00:00:00-03:00&end=2026-12-31T00:00:00-03:00`);
  assert.deepEqual(l, [{ start: { dateTime: "2026-12-29T19:00:00-03:00" }, end: { dateTime: "2026-12-29T21:00:00-03:00" }, summary: "jantar", description: null, location: "Casa da Carla", uid: "jantar", recurrence_id: null, rrule: null }]);
  assert.deepEqual((await c.pedir("GET", "/calendars"))[1].map((x) => x.entity_id), ["calendar.site_familia", CAL]);
  assert.deepEqual(c.casa.resumo().map((x) => x.id), ["calendar.site_familia"], "Administrar o site mostra só as dele");
  // só para ver
  await c.traz({ google: { ...conta(g)(c).google, itens: [{ la: LA, tipo: "agenda", nome: "Casa toda", grava: false }] } });
  assert.deepEqual((await c.faz("get_states")).slice(1).map((e) => [e.entity_id, e.attributes.friendly_name, e.attributes.supported_features]), [[CAL, "Casa toda", 0]], "o nome acompanha o de lá, e o id fica");
  await assert.rejects(c.cria(CAL, { summary: "x", dtstart: "2026-12-30", dtend: "2026-12-31" }), { codigo: "not_supported", message: /só para ver/ });
  assert.deepEqual(mudancas(g), []);
  assert.deepEqual(c.veio.filter((x) => x.type === "event").map((x) => [x.event.data.action, x.event.data.entity_id]), [["remove", LISTA], ["update", CAL]]);
  // desmarcada: some daqui com a cópia, e lá fica como está
  await c.traz({});
  assert.deepEqual((await c.faz("get_states")).map((e) => e.entity_id), ["calendar.site_familia"]);
  assert.deepEqual(fs.readdirSync(path.join(c.pasta, "casa", "fora")), []);
  assert.equal(g.vivos(LA).length, 1);
});

test("o acesso não fica no disco, nem volta, nem vai para o registro", async (t) => {
  const { c, g } = await abrir(t);
  g.falha(() => true, { codigo: 400 });
  await assert.rejects(c.cria(CAL, { summary: "Segredo da Ana", dtstart: "2026-12-30", dtend: "2026-12-31" }), { message: "O Google não aceitou esta mudança." });
  const tudo = [];
  const anda = (p) => fs.statSync(p).isDirectory() ? fs.readdirSync(p).forEach((x) => anda(path.join(p, x))) : tudo.push(fs.readFileSync(p, "utf8"));
  anda(c.pasta);
  const [, e] = await c.pedir("GET", "/correria/agendas");
  assert.equal(e.base, "site");
  assert.ok(![...tudo, JSON.stringify(e), ...c.registro].some((x) => x.includes(g.acesso) || x.includes("Segredo")), "nem o acesso, nem o nome do compromisso");
  assert.equal(c.registro.length, 1);
  assert.equal((await c.pedir("POST", "/correria/agendas", "nada"))[0], 400);
  assert.equal((await c.pedir("POST", "/correria/agendas", {}))[0], 400);
  assert.equal(c.fora.itens.length, 2, "um pedido estragado não tira nada");
});

test("com a base no Home Assistant, nada disto aparece; só com os aparelhos nele, aparece", async (t) => {
  const { c, g } = await abrir(t, () => {}, { sem: true });
  c.ponte.ligar("http://127.0.0.1:9", "x", "ha");
  assert.equal((await c.traz()).base, "ha");
  await c.parado();
  assert.deepEqual([c.casa.todas, g.pedidos], [[], []]);
  c.ponte.ligar("http://127.0.0.1:9", "x", "site");
  await c.passa();
  assert.deepEqual([c.ponte.modo(), c.casa.todas.map((x) => x.id)], ["aparelhos", [CAL, LISTA]]);
});

test("o que muda no Google chega aqui, só o que mudou, e quem acompanha recebe", async (t) => {
  const { c, g } = await abrir(t, (x) => {
    for (let i = 10; i < 20; i++) x.poe(LA, ev(`dia${i}`, `2026-12-${i}`, "08:00", "09:00"));
    x.poe(LA, ev("escritorio", "2026-12-28", "08:00", "18:00", { eventType: "workingLocation" }));
    x.poe(LA, ev("recusado", "2026-12-28", "08:00", "18:00", { attendees: [{ self: true, responseStatus: "declined" }] }));
    x.poe(LA, { id: "semnome", start: { date: "2026-12-30" }, end: { date: "2026-12-31" } });
  }, { google: { porPagina: 4 } });
  assert.equal(c.ver(CAL).length, 11, "em várias páginas; onde a pessoa trabalha e o que ela recusou não são compromissos");
  assert.deepEqual(c.ver(CAL).at(-1), ["2026-12-30", "Sem título"]);
  await c.pede("calendar/event/subscribe", { entity_id: CAL, start: "2026-12-01T00:00:00-03:00", end: "2027-01-01T00:00:00-03:00" });
  g.poe(LA, ev("novo", "2026-12-25", "12:00", "15:00", { description: "Levar a <b>sobremesa</b><br>e o suco &amp; gelo" }));
  g.tira(LA, "dia10");
  g.pedidos.length = 0;
  await c.passa();
  const veio = c.veio.filter((x) => x.type === "event" && x.event.events).at(-1).event.events;
  assert.deepEqual([veio.length, veio.find((x) => x.uid === "novo").description], [11, "Levar a sobremesa\ne o suco & gelo"]);
  assert.ok(g.pedidos.filter((p) => p.caminho.includes("calendar")).every((p) => p.q.syncToken), "não leu tudo de novo");
  // nada mudou: ninguém é avisado
  const antes = c.veio.length;
  await c.passa();
  assert.equal(c.veio.length, antes);
  // a marca venceu: lê inteira
  g.vence = g.conta + 1;
  g.poe(LA, ev("depois", "2026-12-26", "12:00", "15:00"));
  g.vence = g.conta;
  g.pedidos.length = 0;
  await c.passa();
  assert.ok(c.ver(CAL).some((x) => x[1] === "depois"));
  assert.deepEqual([...new Set(g.pedidos.filter((p) => p.caminho.includes("calendar")).map((p) => (p.q.syncToken ? "marca" : "inteira")))], ["marca", "inteira"]);
  // e uma vez por dia, para as vezes contadas andarem com o tempo
  g.pedidos.length = 0;
  c.hora += 1441 * 60000;
  await c.traz();
  await c.parado();
  assert.ok(g.pedidos.some((p) => p.q.timeMin), "inteira");
});

test("quem abre uma agenda parada há mais de um minuto faz ler de novo", async (t) => {
  const { c, g } = await abrir(t);
  g.poe(LA, ev("agora", "2026-12-29", "08:00", "09:00"));
  c.ver(CAL);
  await c.parado();
  assert.deepEqual(c.ver(CAL), [], "lida agora mesmo");
  c.hora += 61000;
  c.ver(CAL);
  await c.parado();
  assert.deepEqual(c.ver(CAL), [["2026-12-29T08:00", "agora"]]);
});

test("criar, mudar e apagar um compromisso", async (t) => {
  const { c, g } = await abrir(t);
  await c.cria(CAL, { summary: "Dentista do Davi", dtstart: "2026-12-29T14:00:00", dtend: "2026-12-29T15:00:00", description: "Levar o exame", location: "Rua Um, 10" });
  const [e] = g.vivos(LA);
  assert.deepEqual([e.summary, e.description, e.location, e.start, e.end], ["Dentista do Davi", "Levar o exame", "Rua Um, 10", { dateTime: "2026-12-29T14:00:00-03:00", timeZone: SP }, { dateTime: "2026-12-29T15:00:00-03:00", timeZone: SP }]);
  assert.deepEqual(c.ver(CAL), [["2026-12-29T14:00", "Dentista do Davi"]], "os apps já veem");
  // só o que mudou vai
  const inteiro = { summary: "Dentista do Davi", dtstart: "2026-12-29T16:00:00", dtend: "2026-12-29T17:00:00", description: "Levar o exame", location: "Rua Um, 10" };
  await c.muda(CAL, e.id, inteiro);
  assert.deepEqual(Object.keys(g.pedidos.at(-1).corpo), ["start", "end"]);
  g.pedidos.length = 0;
  await c.muda(CAL, e.id, inteiro);
  assert.deepEqual(g.pedidos, [], "nada mudou: nada vai");
  // com hora → o dia todo → com hora
  await c.muda(CAL, e.id, { ...inteiro, dtstart: "2026-12-30", dtend: "2026-12-31" });
  assert.deepEqual(g.vivos(LA)[0].start, { date: "2026-12-30" });
  await c.muda(CAL, e.id, inteiro);
  assert.deepEqual(g.vivos(LA)[0].start, { dateTime: "2026-12-29T16:00:00-03:00", timeZone: SP });
  await c.passa();
  assert.deepEqual(c.ver(CAL), [["2026-12-29T16:00", "Dentista do Davi"]], "e a leitura diz o mesmo");
  await c.apaga(CAL, e.id);
  assert.deepEqual([g.vivos(LA), c.ver(CAL)], [[], []]);
  // apagado lá antes: aqui também some, sem erro
  g.poe(LA, ev("some", "2026-12-29", "08:00", "09:00"));
  await c.passa();
  g.tira(LA, "some");
  await c.apaga(CAL, "some");
  assert.deepEqual(c.ver(CAL), []);
  await assert.rejects(c.apaga(CAL, "nunca"), { codigo: "not_found" });
  // o que os apps não aceitam nem vai
  g.pedidos.length = 0;
  await assert.rejects(c.cria(CAL, { summary: "", dtstart: "2026-12-30", dtend: "2026-12-31" }), { codigo: "invalid_format" });
  assert.deepEqual(mudancas(g), []);
});

test("a descrição com as marcas do Google fica como estava quando a pessoa muda outra coisa", async (t) => {
  const html = 'Ver <a href="https://exemplo.com/x">o mapa</a><ul><li>pão</li><li>leite</li></ul>';
  const { c, g } = await abrir(t, (x) => x.poe(LA, ev("e", "2026-12-29", "08:00", "09:00", { description: html })));
  const [e] = c.entre(CAL, "2026-12-29", "2026-12-30");
  assert.equal(e.description, "Ver o mapa (https://exemplo.com/x)• pão\n• leite");
  await c.muda(CAL, "e", { summary: "outro nome", description: e.description, dtstart: "2026-12-29T08:00:00", dtend: "2026-12-29T09:00:00" });
  assert.deepEqual([g.vivos(LA)[0].description, g.vivos(LA)[0].summary], [html, "outro nome"]);
  assert.equal(semHTML("1 < 2 e 3 > 2"), "1 < 2 e 3 > 2", "um texto comum fica como está");
  assert.equal(semHTML('<a href="https://x.com">https://x.com</a>'), "https://x.com");
});

const SEMANA = { recurrence: ["RRULE:FREQ=WEEKLY;BYDAY=TU", "EXDATE;TZID=America/Sao_Paulo:20261215T190000"] };
const TERCAS = (x) => x.poe(LA, ev("ingles", "2026-12-01", "19:00", "20:00", { ...SEMANA, colorId: "5", attendees: [{ email: "beto@exemplo.com" }] }));
const dias = (l) => l.map((x) => x[0].slice(5));

test("uma série: só um dia muda ou some, e os outros ficam", async (t) => {
  const { c, g } = await abrir(t, (x) => {
    TERCAS(x);
    const v = x.vezes(LA, "ingles").find((y) => y.start.dateTime.startsWith("2026-12-22"));
    x.poe(LA, { ...v, summary: "inglês na casa do Beto", start: as("2026-12-23", "10:00"), end: as("2026-12-23", "11:00") });
  });
  assert.deepEqual(c.ver(CAL, "2026-12-01", "2027-01-13"), [["2026-12-01T19:00", "ingles"], ["2026-12-08T19:00", "ingles"], ["2026-12-23T10:00", "inglês na casa do Beto"], ["2026-12-29T19:00", "ingles"], ["2027-01-05T19:00", "ingles"], ["2027-01-12T19:00", "ingles"]]);
  const vez = "20261229T190000";
  assert.ok(c.entre(CAL, "2026-12-29", "2026-12-30").every((e) => e.recurrence_id === vez && e.rrule === "FREQ=WEEKLY;BYDAY=TU"));
  await c.muda(CAL, "ingles", { summary: "prova de inglês", dtstart: "2026-12-29T18:00:00", dtend: "2026-12-29T20:00:00" }, vez);
  assert.deepEqual(mudancas(g), [["PATCH", "ingles_20261229T220000Z"]]);
  await c.apaga(CAL, "ingles", "20270105T190000");
  await c.muda(CAL, "ingles", { summary: "na casa da Carla" }, "20261222T190000"); // já mudada: nem procura
  assert.deepEqual(g.pedidos.slice(-1).map((p) => [p.metodo, p.corpo]), [["PATCH", { summary: "na casa da Carla" }]]);
  const quer = [["2026-12-01T19:00", "ingles"], ["2026-12-08T19:00", "ingles"], ["2026-12-23T10:00", "na casa da Carla"], ["2026-12-29T18:00", "prova de inglês"], ["2027-01-12T19:00", "ingles"]];
  assert.deepEqual(c.ver(CAL, "2026-12-01", "2027-01-13"), quer);
  c.fora.itens.forEach((x) => (c.fora._vivo(x).d.marca = "")); // lida inteira de novo, diz o mesmo
  await c.passa();
  assert.deepEqual(c.ver(CAL, "2026-12-01", "2027-01-13"), quer);
  assert.equal(g.vivos(LA).length, 1);
  await assert.rejects(c.muda(CAL, "ingles", { summary: "x" }, "20261230T190000"), { codigo: "not_found" });
});

test("uma série: este e os seguintes viram outra, e a de antes acaba na véspera", async (t) => {
  const { c, g } = await abrir(t, (x) => {
    TERCAS(x);
    const v = x.vezes(LA, "ingles").find((y) => y.start.dateTime.startsWith("2027-01-19"));
    x.poe(LA, { ...v, summary: "prova", start: as("2027-01-20", "19:00"), end: as("2027-01-20", "20:00") });
  });
  await c.apaga(CAL, "ingles", "20270112T190000");
  await c.muda(CAL, "ingles", { summary: "inglês novo", description: null, location: null, dtstart: "2026-12-29T18:00:00", dtend: "2026-12-29T19:00:00", rrule: "FREQ=WEEKLY;BYDAY=TU" }, "20261229T190000", true);
  const [velha, nova] = g.vivos(LA);
  assert.deepEqual(velha.recurrence, ["RRULE:FREQ=WEEKLY;BYDAY=TU;UNTIL=20261229T215959Z", "EXDATE;TZID=America/Sao_Paulo:20261215T190000"]);
  assert.deepEqual([nova.summary, nova.recurrence, nova.colorId, nova.attendees], ["inglês novo", ["RRULE:FREQ=WEEKLY;BYDAY=TU", "EXDATE;TZID=America/Sao_Paulo:20270112T180000"], "5", [{ email: "beto@exemplo.com" }]]);
  const quer = [["2026-12-08T19:00", "ingles"], ["2026-12-22T19:00", "ingles"], ["2026-12-29T18:00", "inglês novo"], ["2027-01-05T18:00", "inglês novo"], ["2027-01-20T19:00", "prova"], ["2027-01-26T18:00", "inglês novo"]];
  await c.parado();
  assert.deepEqual(c.ver(CAL, "2026-12-02", "2027-01-31"), quer, "o dia tirado continua fora, e o mudado à mão continua mudado");
  await c.apaga(CAL, nova.id, "20270119T180000", true);
  await c.parado();
  assert.deepEqual(c.ver(CAL, "2026-12-02", "2027-01-31"), quer.slice(0, 4));
  // da primeira em diante é a série toda
  await c.apaga(CAL, nova.id, "20261229T180000", true);
  assert.deepEqual(g.vivos(LA).map((e) => e.id), ["ingles"]);
  await c.muda(CAL, "ingles", { summary: "Inglês", dtstart: "2026-12-01T17:00:00", dtend: "2026-12-01T18:00:00", rrule: "FREQ=WEEKLY;UNTIL=20261229T215959Z;BYDAY=TU" }, "20261201T190000", true);
  assert.equal(g.vivos(LA).length, 1);
  assert.match(g.vivos(LA)[0].recurrence[1], /^EXDATE;TZID=America\/Sao_Paulo:20261215T170000/, "os dias tirados acompanham a hora nova");
  await c.parado();
  assert.deepEqual(dias(c.ver(CAL)), ["12-01T17:00", "12-08T17:00", "12-22T17:00", "12-29T17:00"]);
});

test("dez vezes, mudado na quarta: a parte nova tem as que faltam; se a de antes não acaba, a nova sai", async (t) => {
  const { c, g } = await abrir(t, (x) => x.poe(LA, { id: "remedio", summary: "remédio", start: { date: "2026-12-20" }, end: { date: "2026-12-21" }, recurrence: ["RRULE:FREQ=DAILY;COUNT=10"] }));
  const muda = () => c.muda(CAL, "remedio", { summary: "remédio novo", dtstart: "2026-12-23", dtend: "2026-12-24", rrule: "FREQ=DAILY;COUNT=10" }, "20261223", true);
  g.falha((m, u, d) => m === "PATCH" && d.recurrence, { codigo: 403, razao: "forbidden" });
  await assert.rejects(muda(), { message: "O Google não deixa: só quem criou pode mudar." });
  assert.deepEqual(g.vivos(LA).map((e) => e.recurrence[0]), ["RRULE:FREQ=DAILY;COUNT=10"]);
  await c.parado();
  assert.equal(c.ver(CAL).length, 10);
  await muda();
  assert.deepEqual(g.vivos(LA).map((e) => e.recurrence[0]), ["RRULE:FREQ=DAILY;UNTIL=20261222", "RRULE:FREQ=DAILY;COUNT=7"]);
  await c.parado();
  assert.deepEqual(c.ver(CAL).map((x) => x[1]), [...Array(3).fill("remédio"), ...Array(7).fill("remédio novo")]);
});

test("um compromisso que passa a repetir, e um que deixa de repetir", async (t) => {
  const { c, g } = await abrir(t);
  const base = { summary: "Feira", dtstart: "2026-12-26T08:00:00", dtend: "2026-12-26T09:00:00" };
  await c.cria(CAL, base);
  const { id } = g.vivos(LA)[0];
  await c.muda(CAL, id, { ...base, rrule: "FREQ=WEEKLY;UNTIL=20270110" });
  assert.deepEqual(g.vivos(LA)[0].recurrence, ["RRULE:FREQ=WEEKLY;UNTIL=20270111T025959Z"], "o fim vai na hora de Greenwich");
  await c.parado();
  assert.deepEqual(dias(c.ver(CAL)), ["12-26T08:00", "01-02T08:00", "01-09T08:00"]);
  await c.muda(CAL, id, { ...base, rrule: "" });
  assert.equal(g.vivos(LA)[0].recurrence, undefined);
  await c.cria(CAL, { ...base, summary: "Academia", rrule: "FREQ=MONTHLY;BYDAY=1SA" });
  await c.parado();
  assert.deepEqual(c.ver(CAL), [["2026-12-26T08:00", "Feira"], ["2026-12-26T08:00", "Academia"], ["2027-01-02T08:00", "Academia"]].filter((x) => x[0] !== "2026-12-26T08:00" || x[1] === "Feira"));
});

test("a série que o site não sabe contar: valem as vezes que o Google conta", async (t) => {
  const { c } = await abrir(t, (x) => {
    x.poe(LA, { id: "reuniao", summary: "reunião de Lisboa", start: { dateTime: "2026-12-07T09:00:00Z", timeZone: "Europe/Lisbon" }, end: { dateTime: "2026-12-07T10:00:00Z", timeZone: "Europe/Lisbon" }, recurrence: ["RRULE:FREQ=WEEKLY;UNTIL=20270104T100000Z"] });
    x.poe(LA, ev("datas", "2026-12-10", "08:00", "09:00", { recurrence: ["RDATE;TZID=America/Sao_Paulo:20261224T080000"] }));
  });
  assert.deepEqual(c.ver(CAL).filter((x) => x[1] === "datas"), [["2026-12-10T08:00", "datas"], ["2026-12-24T08:00", "datas"]]);
  assert.deepEqual(dias(c.ver(CAL).filter((x) => x[1] !== "datas")), ["12-07T06:00", "12-14T06:00", "12-21T06:00", "12-28T06:00", "01-04T06:00"]);
  const igual = { dtstart: "2026-12-07T06:00:00", dtend: "2026-12-07T07:00:00", rrule: "FREQ=WEEKLY;UNTIL=20270104T100000Z" };
  await c.muda(CAL, "reuniao", { summary: "Lisboa", ...igual });
  await c.muda(CAL, "reuniao", { summary: "Lisboa cedo", dtstart: "2026-12-21T05:00:00", dtend: "2026-12-21T06:00:00" }, "20261221T060000");
  await c.apaga(CAL, "reuniao", "20261228T060000");
  await assert.rejects(c.muda(CAL, "reuniao", { summary: "Lisboa", ...igual, dtstart: "2026-12-07T07:00:00", dtend: "2026-12-07T08:00:00" }), { codigo: "not_supported", message: /mude a hora e a repetição lá/ });
  await assert.rejects(c.muda(CAL, "reuniao", { summary: "Lisboa", ...igual }, "20261221T060000", true), { codigo: "not_supported" });
  await c.apaga(CAL, "reuniao", "20270104T060000", true);
  await c.parado();
  const quer = [["2026-12-07T06:00", "Lisboa"], ["2026-12-14T06:00", "Lisboa"], ["2026-12-21T05:00", "Lisboa cedo"]];
  assert.deepEqual(c.ver(CAL).filter((x) => x[1] !== "datas"), quer);
});

test("o Google não responde: vale a última cópia, e a mudança é recusada na hora", async (t) => {
  const { c, g } = await abrir(t, (x) => x.poe(LA, ev("a", "2026-12-29", "08:00", "09:00")));
  const caiu = () => true;
  for (let i = 0; i < 6; i++) g.falha(caiu, i % 2 ? { mudo: true } : { codigo: 503 });
  await c.passa(); // cada leitura tenta duas vezes: a da agenda e as duas da lista
  assert.equal(c.estado(CAL).erro, "O Google não respondeu. Tente de novo daqui a pouco.");
  assert.deepEqual(c.ver(CAL), [["2026-12-29T08:00", "a"]]);
  g.falhas.length = 0;
  g.falha((m) => m === "PATCH", { mudo: true });
  g.falha((m) => m === "PATCH", { mudo: true });
  await assert.rejects(c.muda(CAL, "a", { summary: "b" }), { codigo: "fora_mudo", message: "O Google não respondeu. Tente de novo daqui a pouco." });
  await c.parado();
  assert.deepEqual([c.ver(CAL), c.estado(CAL).erro], [[["2026-12-29T08:00", "a"]], ""]);
  // criou, e a resposta se perdeu: o segundo pedido não cria outro
  g.falha((m) => m === "POST", { mudo: true, depois: true });
  await c.cria(CAL, { summary: "uma vez", dtstart: "2026-12-30", dtend: "2026-12-31" });
  assert.equal(g.vivos(LA).filter((e) => e.summary === "uma vez").length, 1);
  // desligado e ligado de novo: a cópia está no disco
  const { Fora } = await import("../app/lib/external.js");
  const f = new Fora(c.pasta);
  t.after(() => f.fechar());
  assert.equal(f.lista.length, 2);
  assert.equal(Object.keys(f.dentro(CAL).eventos).length, 2);
});

test("o acesso venceu, o Google pediu para esperar, a permissão falta", async (t) => {
  const { c, g } = await abrir(t, (x) => x.poe(LA, ev("a", "2026-12-29", "08:00", "09:00")));
  g.acesso = "outro";
  await assert.rejects(c.muda(CAL, "a", { summary: "b" }), { codigo: "fora_sem_acesso", message: "O Google está sem acesso agora. Tente de novo em um minuto." });
  assert.deepEqual((await c.pedir("GET", "/correria/agendas"))[1].pede, ["google"]);
  const r = await c.traz({ google: { ...conta(g)(c).google, acesso: "", parou: true } });
  assert.deepEqual([r.pede, r.itens.length], [["google"], 2]);
  await assert.rejects(c.muda(CAL, "a", { summary: "b" }), { message: "O Google pede para entrar de novo: no CorrerIA, em Configurações › Integrações › Conta do Google." });
  assert.deepEqual(c.ver(CAL), [["2026-12-29T08:00", "a"]], "a cópia continua à vista");
  assert.deepEqual((await c.traz()).pede, []);
  await c.muda(CAL, "a", { summary: "b" });
  g.falha((m) => m === "PATCH", { codigo: 403, razao: "rateLimitExceeded" });
  await assert.rejects(c.muda(CAL, "a", { summary: "c" }), { codigo: "fora_espera" });
  g.pedidos.length = 0;
  await assert.rejects(c.muda(CAL, "a", { summary: "c" }), { codigo: "fora_espera" });
  assert.deepEqual(g.pedidos, [], "espera de verdade");
  c.hora += 61000;
  await c.muda(CAL, "a", { summary: "c" });
  for (const [falha, frase] of [
    [{ codigo: 403, razao: "accessNotConfigured" }, /Falta ativar isto no Google/],
    [{ codigo: 403, razao: "x", mais: { details: [{ reason: "SERVICE_DISABLED" }] } }, /Falta ativar isto no Google/],
    [{ codigo: 403, razao: "insufficientPermissions" }, /Falta permitir isto/],
    [{ codigo: 403, razao: "forbidden" }, /só quem criou pode mudar/],
  ]) {
    g.falha((m) => m === "PATCH", falha);
    await assert.rejects(c.muda(CAL, "a", { summary: "d" }), { message: frase });
  }
  g.falha((m) => m === "PATCH", { codigo: 429 });
  await assert.rejects(c.pedir("POST", "/services/todo/add_item", { entity_id: LISTA, item: "x" }).then(() => c.muda(CAL, "a", { summary: "d" })), { codigo: "fora_espera" });
  assert.deepEqual(await c.pedir("POST", "/services/todo/add_item", { entity_id: LISTA, item: "y" }), [503, { message: "O Google pediu para esperar. Tente de novo em um minuto." }]);
});

test("voltou vazia, ou com muito menos: só vale na terceira leitura, e nada é apagado lá", async (t) => {
  const { c, g } = await abrir(t, (x) => {
    for (let i = 0; i < 6; i++) x.tarefa("L1", { title: `item ${i}` });
  });
  const itens = () => c.casa.dentro(LISTA).itens.length, todas = g.listas.L1;
  g.listas.L1 = todas.slice(0, 2);
  await c.passa();
  await c.passa(1);
  assert.equal(itens(), 6);
  await c.passa(1);
  assert.equal(itens(), 2);
  g.listas.L1 = [];
  await c.passa();
  assert.equal(itens(), 2);
  g.listas.L1 = todas;
  await c.passa(1);
  assert.equal(itens(), 6, "era um engano: voltou");
  assert.deepEqual(mudancas(g), []);
});

test("quem muda no meio de uma leitura: vale a mudança", async (t) => {
  const { c, g } = await abrir(t, (x) => x.poe(LA, ev("a", "2026-12-29", "08:00", "09:00")));
  let solta;
  const presa = new Promise((ok) => (solta = ok));
  g.antes = async (m, u) => {
    if (m === "GET" && u.searchParams.has("syncToken") && !g.presa) {
      g.presa = true;
      await presa;
    }
  };
  g.poe(LA, ev("b", "2026-12-30", "08:00", "09:00"));
  c.hora += 6 * 60000;
  c.fora.minuto();
  await ate(() => g.presa);
  await c.muda(CAL, "a", { summary: "mudado aqui" });
  solta();
  await c.parado();
  assert.deepEqual(c.ver(CAL), [["2026-12-29T08:00", "mudado aqui"]]);
  await c.passa(1);
  assert.deepEqual(c.ver(CAL), [["2026-12-29T08:00", "mudado aqui"], ["2026-12-30T08:00", "b"]]);
});

const ler = async (c) => (await c.faz("todo/item/list", { entity_id: LISTA })).items;
const nomes = (l) => l.map((x) => x.summary ?? x.title);

test("Google Tasks: a lista na ordem de lá, com as de dentro e as concluídas de pouco tempo", async (t) => {
  const { c, g } = await abrir(t, (x) => {
    x.tarefa("L1", { title: "pão", notes: "integral", due: "2026-12-30T00:00:00.000Z" });
    const festa = x.tarefa("L1", { title: "festa" });
    x.tarefa("L1", { title: "leite" });
    x.tarefa("L1", { title: "bolo", parent: festa });
    x.tarefa("L1", { title: " " });
    x.tarefa("L1", { title: "ovos", status: "completed", completed: "2026-12-27T10:00:00.000Z", hidden: true });
    x.tarefa("L1", { title: "de 2020", status: "completed", completed: "2020-12-27T10:00:00.000Z", hidden: true });
  }, { google: { porPagina: 2 } });
  const l = await ler(c);
  assert.deepEqual(nomes(l), ["pão", "festa", "bolo", "leite", "ovos"]);
  assert.deepEqual(l[0], { summary: "pão", uid: l[0].uid, status: "needs_action", due: "2026-12-30", description: "integral" });
  assert.equal(l[4].status, "completed");
  assert.equal(c.casa.estado(LISTA).state, "4");
  g.tarefa("L1", { title: "café" });
  await c.passa();
  assert.equal((await ler(c)).length, 6);
});

test("Google Tasks: pôr, mudar, concluir, tirar e mover", async (t) => {
  const { c, g } = await abrir(t);
  for (const item of ["pão", "leite", "ovos"]) await c.servico("add_item", LISTA, { item });
  assert.deepEqual([nomes(await ler(c)), nomes(g.listas.L1)], [["pão", "leite", "ovos"], ["pão", "leite", "ovos"]], "no fim da lista, como nas do site");
  await c.servico("update_item", LISTA, { item: "leite", rename: "leite sem lactose", description: "dois", due_datetime: "2026-12-31T18:00:00-03:00" });
  let la = g.listas.L1[1];
  assert.deepEqual([la.title, la.notes, la.due], ["leite sem lactose", "dois", "2026-12-31T00:00:00.000Z"]);
  assert.equal((await ler(c))[1].due, "2026-12-31", "o Google só guarda o dia");
  g.pedidos.length = 0;
  await c.servico("update_item", LISTA, { item: la.id, rename: "leite sem lactose", description: "dois", due_date: "2026-12-31", status: "needs_action" });
  assert.deepEqual(mudancas(g), [], "nada mudou");
  await c.servico("update_item", LISTA, { item: la.id, description: null, due_date: null });
  la = g.listas.L1[1];
  assert.deepEqual([la.notes, la.due], [undefined, undefined]);
  await c.servico("update_item", LISTA, { item: "pão", status: "completed" });
  assert.equal(g.listas.L1[0].status, "completed");
  await c.passa();
  assert.deepEqual((await ler(c)).map((x) => [x.summary, x.status]), [["pão", "completed"], ["leite sem lactose", "needs_action"], ["ovos", "needs_action"]]);
  await c.servico("update_item", LISTA, { item: "pão", status: "needs_action" });
  assert.deepEqual([g.listas.L1[0].status, g.listas.L1[0].completed], ["needsAction", undefined]);
  const [pao, leite, ovos] = g.listas.L1.map((x) => x.id);
  await c.faz("todo/item/move", { entity_id: LISTA, uid: pao, previous_uid: ovos });
  await c.faz("todo/item/move", { entity_id: LISTA, uid: ovos });
  assert.deepEqual([g.listas.L1.map((x) => x.id), (await ler(c)).map((x) => x.uid)], [[ovos, leite, pao], [ovos, leite, pao]]);
  await c.servico("update_item", LISTA, { item: leite, status: "completed" });
  await c.servico("update_item", LISTA, { item: ovos, status: "completed" });
  await c.servico("remove_completed_items", LISTA);
  assert.deepEqual([nomes(g.listas.L1), nomes(await ler(c))], [["pão"], ["pão"]]);
  await c.servico("remove_item", LISTA, { item: ["pão"] });
  assert.deepEqual([g.listas.L1, await ler(c)], [[], []]);
  await assert.rejects(c.servico("remove_item", LISTA, { item: ["pão"] }), { codigo: "not_found" });
});

test("Google Tasks: mover com as de dentro, e a que não respondeu não é posta duas vezes", async (t) => {
  const { c, g } = await abrir(t, (x) => {
    const festa = x.tarefa("L1", { title: "festa" });
    x.tarefa("L1", { title: "bolo", parent: festa });
    x.tarefa("L1", { title: "pão" });
    x.tarefa("L1", { title: "leite" });
  });
  const uid = Object.fromEntries((await ler(c)).map((x) => [x.summary, x.uid])), move = (de, para) => c.faz("todo/item/move", { entity_id: LISTA, uid: uid[de], previous_uid: uid[para] });
  await move("pão", "bolo");
  assert.equal(g.listas.L1.find((x) => x.title === "pão").parent, uid.festa, "depois de uma de dentro, entra junto");
  await move("festa", "leite");
  await c.parado();
  assert.deepEqual(nomes(await ler(c)), ["leite", "festa", "bolo", "pão"]);
  g.falha((m) => m === "POST", { mudo: true, depois: true });
  await assert.rejects(c.servico("add_item", LISTA, { item: "suco" }), { message: /Veja se o item entrou na lista/ });
  await c.parado();
  assert.deepEqual([g.listas.L1.filter((x) => x.title === "suco").length, nomes(await ler(c)).includes("suco")], [1, true]);
});

test("o convite recusado e o lugar de trabalho não aparecem; o fuso de outro lugar só conta aqui quando anda junto com o da casa", async (t) => {
  const toda = (id, fuso, mais = {}) => ev(id, "2026-12-29", "08:00", "09:00", { start: as("2026-12-29", "08:00", fuso), end: as("2026-12-29", "09:00", fuso), recurrence: ["RRULE:FREQ=DAILY;COUNT=2"], ...mais });
  const { c, g } = await abrir(t, (x) => {
    x.poe(LA, ev("recusado", "2026-12-29", "10:00", "11:00", { attendees: [{ self: true, responseStatus: "declined" }] }));
    x.poe(LA, ev("aceito", "2026-12-29", "10:00", "11:00", { summary: undefined, attendees: [{ responseStatus: "declined" }, { self: true, responseStatus: "accepted" }] }));
    x.poe(LA, ev("escritorio", "2026-12-29", "09:00", "18:00", { eventType: "workingLocation" }));
    x.poe(LA, toda("bahia", "America/Bahia"));
    x.poe(LA, toda("lisboa", "Europe/Lisbon"));
    x.poe(LA, toda("marte", "Marte/Cratera"));
    x.poe(LA, toda("avulsas", SP, { recurrence: ["RDATE;TZID=America/Sao_Paulo:20270105T080000"] }));
  });
  assert.deepEqual(c.ver(CAL).sort(), [
    ...["avulsas", "bahia", "lisboa", "marte"].map((x) => ["2026-12-29T08:00", x]), ["2026-12-29T10:00", "Sem título"],
    ...["bahia", "lisboa", "marte"].map((x) => ["2026-12-30T08:00", x]), ["2027-01-05T08:00", "avulsas"],
  ].sort());
  // recusou depois: some na leitura seguinte
  Object.assign(g.agendas[LA].eventos.get("aceito").attendees[1], { responseStatus: "declined" });
  g.poe(LA, g.agendas[LA].eventos.get("aceito"));
  g.vence = g.conta + 1; // a marca venceu: o site lê tudo de novo
  await c.passa();
  assert.ok(!c.ver(CAL).some((x) => x[1] === "Sem título"));
  // quem conta: a da Bahia é daqui; as outras são as vezes que o Google disse
  assert.deepEqual([...new Set(g.pedidos.filter((p) => p.caminho.endsWith("/instances")).map((p) => p.caminho.split("/").at(-2)))].sort(), ["avulsas", "lisboa", "marte"]);
});

test("chamado só para um dia da série de outra pessoa: aquele dia aparece sozinho, e some quando é desmarcado", async (t) => {
  const um = (hora) => ev("reuniao_20261230T130000Z", "2026-12-30", hora, "11:30", { summary: "Reunião", recurringEventId: "reuniao", originalStartTime: as("2026-12-30", "10:00") });
  const { c, g } = await abrir(t, (x) => x.poe(LA, um("10:00")));
  assert.deepEqual(c.ver(CAL), [["2026-12-30T10:00", "Reunião"]]);
  g.poe(LA, um("11:00"));
  await c.passa();
  assert.deepEqual(c.ver(CAL), [["2026-12-30T11:00", "Reunião"]]);
  g.tira(LA, "reuniao_20261230T130000Z");
  await c.passa();
  assert.deepEqual(c.ver(CAL), []);
});

test("a descrição do Google vira só o texto", () => {
  assert.equal(semHTML("sem marca nenhuma, 2 < 3"), "sem marca nenhuma, 2 < 3");
  assert.equal(semHTML('<p>Trazer:</p><ul><li>pão</li><li>café &amp; leite</li></ul><a href="https://exemplo.com/a">https://exemplo.com/a</a><br><a href="https://exemplo.com/b">o mapa</a>'),
    "Trazer:\n• pão\n• café & leite\n\nhttps://exemplo.com/a\no mapa (https://exemplo.com/b)");
});
