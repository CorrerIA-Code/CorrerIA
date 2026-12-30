// Integração: os Apagados dos últimos 30 dias, o último dia e o último dia útil do mês e as cópias antigas de rotinas no Google, no servidor de
// verdade contra o Home Assistant de mentira. O calendar.casa só cria e apaga, como o do Google.
import { startStack, day, isoAt, ymd, waitFor } from "./harness.mjs";
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";
import fs from "../_source.mjs";
import http from "node:http";
import path from "node:path";
import { readZip } from "../../rootfs/app/shared/zip.js";

const HOME = "calendar.casa";
const PERSONAL = "calendar.pessoal";
const PDF = Buffer.concat([Buffer.from("%PDF-1.4\n"), Buffer.alloc(200)]);
const NO_CONNECTION = "Sem conexão com o Home Assistant. Tente de novo.";
const br = (d) => d.split("-").reverse().join("/");

describe("CR-R43: os Apagados dos últimos 30 dias", () => {
  let stack;
  let c;
  let h;
  const open = async () => {
    c = await stack.client();
    h = await stack.home(c);
    await h.wait((x) => x.maint.length >= 4, "a casa de mentira");
  };
  before(async () => {
    stack = await startStack({ env: { CRONOLOGIA_ESPERA_MS: "2500" }, fakeEnv: { FAKE_NO_UPDATE: HOME } });
    await open();
    await c.call("cronologia/prefs/set_app", { prefs: { score: { enabled: true, participants: ["Ana", "Beto"], period: "week", start: 1 } } });
  });
  after(async () => {
    if (stack) await stack.stop();
  });
  const creates = (event, cal = HOME) => c.call("calendar/event/create", { entity_id: cal, event });
  const ofName = async (name, cal = HOME) => (await stack.events(cal, -30, 20)).filter((e) => e.summary === name);
  const finds = (name, cal) => waitFor(async () => (await ofName(name, cal))[0], { what: name });
  const days = async (name, cal) => (await ofName(name, cal)).map((e) => e.start.slice(0, 10));
  const deletes = (e, cal = HOME, more = {}) => c.call("calendar/event/delete", { entity_id: cal, uid: e.uid, antes: e, ...more });
  const itemList = () => c.call("cronologia/apagados/list");
  const back = (ids, entity_id) => c.call("cronologia/apagados/voltar", { ids, ...(entity_id ? { entity_id } : {}) });
  const stored = () => (fs.existsSync(path.join(stack.dirs.data, "apagados")) ? fs.readdirSync(path.join(stack.dirs.data, "apagados")) : []);
  const attachmentsOf = async (key) => (await (await fetch(`${stack.url}/api/anexos?${new URLSearchParams({ chave: key })}`)).json()).anexos;

  it("a rotina feita e o remédio tomado voltam inteiros, com a repetição, as notas, os pontos e o anexo, também depois de o app reabrir", async () => {
    const [ROUTINE, MEDICINE] = ["Varrer a varanda", "Remédio X"];
    const descriptions = { [ROUTINE]: "#rotina\nQuem faz: Ana\nPontos: 5\nUsar a vassoura nova", [MEDICINE]: "#remédio\nDose: 1 comprimido\nQuem toma: Ana\nTomar com água" };
    await creates({ summary: ROUTINE, start: day(-3), end: day(-2), rrule: "FREQ=DAILY", description: descriptions[ROUTINE] });
    await creates({ summary: MEDICINE, start: isoAt(-3, 0, 30), end: isoAt(-3, 0, 45), rrule: "FREQ=DAILY", description: descriptions[MEDICINE] });
    const grab = (x) => [x.routines.find((r) => r.summary === ROUTINE && !r.yesterday), x.meds.find((m) => m.summary === MEDICINE)];
    const done = (x) => grab(x).every((o) => o && (o.done || o.taken));
    const [labelText, med] = grab(await h.wait((x) => grab(x).every(Boolean), "os dois no Agora"));
    await c.call("cronologia/check/set", { key: labelText.key, done: true, kind: "rotina", who: "Ana" });
    await c.call("cronologia/check/set", { key: med.key, done: true, kind: "remedio" });
    await h.wait(done, "feita e tomado");
    const { anexo: attachment } = await (await fetch(`${stack.url}/api/anexos?${new URLSearchParams({ chave: `${HOME}|${med.uid}`, tipo: "remedio", nome: "receita.pdf", titulo: MEDICINE, dia: day(0) })}`, { method: "POST", body: PDF })).json();
    const ids = [];
    for (const name of [ROUTINE, MEDICINE]) ids.push((await deletes(await finds(name))).apagado);
    assert.ok(ids.every((id) => /^[0-9a-f]{12}$/.test(id)), ids.join());
    assert.deepEqual([await ofName(ROUTINE), await ofName(MEDICINE), await attachmentsOf(`${HOME}|${med.uid}`), stored()], [[], [], [], [ids[1]]]);
    await stack.reabrirApp();
    await open();
    const l = await itemList();
    assert.deepEqual(l.map((x) => [x.id, x.summary, x.tipo, x.calendario, x.rrule]), [[ids[1], MEDICINE, "remedio", "Casa", "FREQ=DAILY"], [ids[0], ROUTINE, "rotina", "Casa", "FREQ=DAILY"]]);
    assert.ok(l.every((x) => !("sem" in x || "escopo" in x)), JSON.stringify(l));
    if (process.platform !== "win32") assert.equal(fs.statSync(path.join(stack.dirs.data, "cronologia.db")).mode & 0o777, 0o600);
    assert.deepEqual(await back(ids), { voltaram: 2, haviam: 0, calendario: "Casa", cals: [HOME], falhas: [], faltou: [] });
    const newOnes = grab(await h.wait(done, "de volta, feita e tomado"));
    assert.ok(newOnes[0].uid !== labelText.uid && newOnes[1].uid !== med.uid);
    assert.deepEqual(h.latest.score.entries.filter((e) => e.title === ROUTINE).map((e) => e.points), [5]);
    for (const name of [ROUTINE, MEDICINE]) {
      const [e] = await ofName(name);
      assert.deepEqual([e.start.slice(0, 10), e.rrule, e.description], [day(-3), "FREQ=DAILY", descriptions[name]]);
    }
    assert.deepEqual((await attachmentsOf(`${HOME}|${newOnes[1].uid}`)).map((a) => a.id), [attachment.id]);
    assert.ok(Buffer.from(await (await fetch(`${stack.url}/api/anexos/${attachment.hash}/${attachment.id}`)).arrayBuffer()).equals(PDF));
    assert.deepEqual([await itemList(), stored()], [[], []]);
    await assert.rejects(back(ids), { message: "Já voltou, ou passou dos 30 dias." });
  });

  it("só este dia, e este e os próximos: cada um volta como era, de uma vez, como no Selecionar", async () => {
    await creates({ summary: "Natação", start: isoAt(1, 7), end: isoAt(1, 8), rrule: "FREQ=DAILY;COUNT=6", location: "Clube" }, PERSONAL);
    const allItems = [1, 2, 3, 4, 5, 6].map(day);
    await waitFor(async () => (await days("Natação", PERSONAL)).length === 6, { what: "a série" });
    const occasion = async (n) => (await ofName("Natação", PERSONAL)).find((e) => e.start.startsWith(day(n)));
    const so = await occasion(2);
    const one = await deletes(so, PERSONAL, { recurrence_id: so.recurrence_id });
    const fromThere = await occasion(4);
    const rest = await deletes(fromThere, PERSONAL, { recurrence_id: fromThere.recurrence_id, recurrence_range: "THISANDFUTURE" });
    assert.deepEqual(await days("Natação", PERSONAL), [day(1), day(3)]);
    assert.deepEqual((await itemList()).map((x) => [x.summary, x.escopo, x.start.slice(0, 10)]), [["Natação", "proximos", day(4)], ["Natação", "vez", day(2)]]);
    const r = await back([one.apagado, rest.apagado]);
    assert.deepEqual([r.voltaram, r.falhas, r.faltou, r.calendario], [2, [], [], "Pessoal"]);
    const now = await ofName("Natação", PERSONAL);
    assert.deepEqual(now.map((e) => e.start.slice(0, 10)), allItems);
    assert.ok(now.every((e) => e.location === "Clube" && e.start.includes("T07:00")));
  });

  it("o calendário não existe mais: diz qual era, e volta no que a pessoa escolher", async () => {
    await creates({ summary: "Podar a cerca viva", start: day(2), end: day(3), description: "#manutenção\nA cada: 3 meses" });
    const { apagado: deleted } = await deletes(await finds("Podar a cerca viva"));
    await stack.reabrirApp(() => {
      const j = stack.guardado("apagados");
      Object.assign(j.itens[0], { cal: "calendar.clube", nome: "Clube" });
      stack.guarda("apagados", j);
    });
    await open();
    const [x] = await itemList();
    assert.deepEqual([x.calendario, x.sem, x.tipo], ["Clube", true, "manutencao"]);
    assert.deepEqual((await back([deleted])).falhas, [{ nome: "Podar a cerca viva", erro: "O calendário Clube não está mais aqui. Escolha outro." }]);
    await assert.rejects(back([deleted], "light.sala"), { code: "invalid_format" });
    assert.equal((await back([deleted], PERSONAL)).calendario, "Pessoal");
    assert.deepEqual([await days("Podar a cerca viva", PERSONAL), await itemList()], [[day(2)], []]);
  });

  it("não entra o que o app apaga por conta própria nem o que não saiu; o Home Assistant fora: nada se perde", async () => {
    await creates({ summary: "Consulta", start: isoAt(3, 15), end: isoAt(3, 16) });
    const e = await finds("Consulta");
    // mudar, aqui, cria outro e apaga o de antes
    await c.call("calendar/event/update", { entity_id: HOME, uid: e.uid, antes: e, event: { summary: e.summary, start: e.start, end: e.end, location: "Clínica" } });
    const newItem = await waitFor(async () => (await ofName("Consulta")).find((x) => x.location === "Clínica"), { what: "mudada" });
    assert.deepEqual(await itemList(), []);
    await stack.falhas({ ws: ["calendar/event/delete"] });
    await assert.rejects(deletes(newItem));
    await stack.falhas({});
    assert.deepEqual([await itemList(), (await ofName("Consulta")).length], [[], 1]);
    const { apagado: deleted } = await deletes(newItem);
    await stack.falhas({ como: { "calendar/event/create": "cai" } });
    const r = await back([deleted]);
    assert.deepEqual([r.voltaram, r.falhas], [0, [{ nome: "Consulta", erro: NO_CONNECTION }]]);
    assert.equal((await itemList()).length, 1, "continua à espera");
    await stack.falhas({});
    await c.call("cronologia/registry");
    assert.equal((await waitFor(() => back([deleted]).catch(() => null), { what: "o Home Assistant de volta", timeout: 40000 })).voltaram, 1);
    assert.equal((await ofName("Consulta")).length, 1);
  });

  it("fora do backup; o Restaurar tira da lista o que trouxe; o Começar do zero esvazia", async () => {
    const account = { summary: "Conta do gás", start: day(4), end: day(5), rrule: `FREQ=MONTHLY;BYMONTHDAY=${Number(day(4).slice(8))}`, description: "#conta\nValor: R$ 80,00" };
    await creates(account);
    await waitFor(async () => (await ofName("Conta do gás")).length, { what: "a conta" });
    const { name } = await c.call("cronologia/backups/create");
    await deletes(await finds("Conta do gás"));
    assert.equal((await itemList()).length, 1);
    const other = await c.call("cronologia/backups/create");
    const zip = readZip(fs.readFileSync(path.join(stack.dirs.share, "cronologia", other.name)));
    assert.ok(!zip.some((f) => /apagad/i.test(f.name) || /Conta do gás/.test(f.data.toString("utf8"))), "o backup não leva o que foi apagado");
    await c.call("cronologia/backups/restore", { name });
    assert.deepEqual([(await ofName("Conta do gás")).length > 0, await itemList()], [true, []]);
    await deletes(await finds("Conta do gás"));
    assert.equal((await itemList()).length, 1);
    const z = await c.call("cronologia/data/reset");
    assert.deepEqual([z.ficou, await itemList(), stored()], [[], [], []]);
  });
});

describe("CR-R41: o último dia e o último dia útil do mês", () => {
  let stack;
  let c;
  let server;
  const requests = [];
  let knows = ["ultimo_dia", "ultimo_dia_util"];
  before(async () => {
    // GerencIA de mentira, que diz o que a conta de lá aceita
    server = http.createServer((req, res) => {
      const parts = [];
      req.on("data", (d) => parts.push(d));
      req.on("end", () => {
        if (req.method === "POST") requests.push(JSON.parse(Buffer.concat(parts).toString()));
        res.writeHead(200, { "content-type": "application/json" });
        res.end(JSON.stringify(req.url.startsWith("/api/integracao/contas") && req.method === "GET" ? { versao: "1.205.0", contas: [], categorias: [], repete: ["mensal", "anual", "meses"], no_mes: knows } : { ok: true }));
      });
    });
    await new Promise((r) => server.listen(0, "127.0.0.1", r));
    stack = await startStack({ fakeEnv: { FAKE_NO_UPDATE: HOME }, share: { "gerencia/integracao.json": { url: `http://127.0.0.1:${server.address().port}`, chave: "segredo" } }, data: { app: { gerencia_on: true } } });
    c = await stack.client();
  });
  after(async () => {
    if (stack) await stack.stop();
    if (server) server.close();
  });
  /** O último dia (ou o último de segunda a sexta) do mês que vem daqui a n. */
  const end = (n, util) => {
    const d = new Date();
    const f = new Date(d.getFullYear(), d.getMonth() + n + 1, 0);
    if (util) while (f.getDay() % 6 === 0) f.setDate(f.getDate() - 1);
    return ymd(f);
  };

  it("no calendário: cada mês no dia certo, também depois de mudar o valor (no Google, um evento novo)", async () => {
    for (const [name, ruleDef, util] of [["Aluguel", "FREQ=MONTHLY;BYDAY=MO,TU,WE,TH,FR;BYSETPOS=-1", true], ["Condomínio", "FREQ=MONTHLY;BYMONTHDAY=-1", false]]) {
      const [first, second, third] = [1, 2, 3].map((n) => end(n, util));
      await c.call("calendar/event/create", { entity_id: HOME, event: { summary: name, start: first, end: ymd(new Date(+first.slice(0, 4), +first.slice(5, 7) - 1, +first.slice(8) + 1)), rrule: ruleDef, description: "#conta\nValor: R$ 900,00" } });
      const ofName = async () => (await stack.events(HOME, 0, 130)).filter((e) => e.summary === name);
      const [e] = await waitFor(async () => { const l = await ofName(); return l.length && l; }, { what: name });
      assert.deepEqual((await ofName()).slice(0, 3).map((x) => x.start), [first, second, third], name);
      const r = await c.call("calendar/event/update", { entity_id: HOME, uid: e.uid, antes: e, event: { summary: name, start: e.start, end: e.end, rrule: e.rrule, description: "#conta\nValor: R$ 950,00" } });
      assert.notEqual(r.uid, e.uid);
      const after = await ofName();
      assert.deepEqual(after.slice(0, 3).map((x) => [x.start, x.rrule, x.description, x.uid]), [first, second, third].map((d) => [d, ruleDef, "#conta\nValor: R$ 950,00", r.uid]), name);
    }
  });

  it("a conta que vai para o GerencIA leva a escolha, quando ele diz que sabe", async () => {
    const h = await stack.home(c);
    const ix = await h.wait((x) => x.gerencia && x.gerencia.ligado, "o GerencIA");
    assert.deepEqual(ix.gerencia.no_mes, ["ultimo_dia", "ultimo_dia_util"]);
    const newOne = async (account) => {
      await c.call("cronologia/contas/nova", { conta: { descricao: "Aluguel", valor: 900, vencimento: end(1, true), ...account } });
      return requests.at(-1);
    };
    assert.deepEqual(await newOne({ repete: "mensal", no_mes: "ultimo_dia_util" }), { descricao: "Aluguel", valor: 900, vencimento: end(1, true), repete: "mensal", no_mes: "ultimo_dia_util" });
    assert.equal((await newOne({ repete: "meses", cada: 3, no_mes: "ultimo_dia" })).no_mes, "ultimo_dia");
    for (const account of [{ repete: "nao", no_mes: "ultimo_dia" }, { repete: "anual", no_mes: "ultimo_dia" }, { repete: "mensal", no_mes: "primeiro" }, { repete: "mensal" }]) assert.equal("no_mes" in (await newOne(account)), false, JSON.stringify(account));
    knows = undefined; // o GerencIA de antes
    await stack.reabrirApp();
    c = await stack.client();
    const other = await (await stack.home(c)).wait((x) => x.gerencia && x.gerencia.ligado, "o GerencIA de antes");
    assert.equal((other.gerencia.no_mes || []).length, 0);
    assert.equal("no_mes" in (await newOne({ repete: "mensal", no_mes: "ultimo_dia" })), false);
  });
});

describe("CR-R48: as cópias antigas de rotinas no Google", () => {
  let stack;
  let c;
  let h;
  const NAME = "Trocar as toalhas";
  const done = [-2, -5, -8, -11];
  const routine = (n, days, name = NAME) => ({ summary: name, dtstart: day(n), dtend: day(n + 1), description: `#rotina\nQuem faz: Ana\nPontos: 5\nVolta: 3 dias depois de feita\nFeito em: ${days.map((d) => br(day(d))).join(", ")}` });
  before(async () => {
    stack = await startStack({ env: { CRONOLOGIA_ESPERA_MS: "2500" }, fakeEnv: { FAKE_NO_UPDATE: HOME } });
    // no Google, antes de o app reparar: a de verdade e três cópias, cada uma no dia em que foi feita
    for (const [n, days] of [[1, done], [-2, done.slice(1)], [-5, done.slice(2)], [-8, done.slice(3)]]) await stack.fromOutside("calendar/event/create", { entity_id: HOME, event: routine(n, days) });
    await stack.fromOutside("calendar/event/create", { entity_id: HOME, event: routine(-5, [-8], "Regar a horta") });
    c = await stack.client();
    // as marcações da cópia de anteontem e da de cinco dias atrás, como o app as guarda quando a rotina muda de dia
    const evs = (await stack.events(HOME, -30, 20)).filter((e) => e.summary === NAME);
    await stack.reabrirApp((data) => {
      for (const n of [-2, -5]) {
        const { uid } = evs.find((e) => e.start === day(n));
        data.checks[`${HOME}|${uid}|${day(n)}`] = { at: isoAt(n, 10), by: "Ana", kind: "rotina", moved: { cal: HOME, uid, start: day(n), end: day(n + 1), day: day(n), summary: NAME, recreated: true, next: day(n + 3), who: "Ana", onde: "" } };
      }
    });
    c = await stack.client();
    h = await stack.home(c);
    await h.wait((x) => (x.copias || []).length === 3, "as cópias escondidas");
  });
  after(async () => {
    if (stack) await stack.stop();
  });
  const days = async (name = NAME) => (await stack.events(HOME, -30, 20)).filter((e) => e.summary === name).map((e) => e.start);
  const itemList = () => c.call("cronologia/copias/list");
  const strip = (keys) => c.call("cronologia/copias/tirar", { keys });
  const inReport = async () => {
    const r = await (await fetch(`${stack.url}/api/relatorio?periodo=30d`)).json();
    return [r.rotinas.find((x) => x.nome === NAME).feitas, r.resumo.rotinasFeitas, r.resumo.rotinasTotal];
  };

  it("a lista diz o nome e o dia; o Home Assistant caiu no meio: diz quantas faltam, e nada de verdade sai", async () => {
    const l = await itemList();
    assert.deepEqual(l.map((x) => [x.cal, x.summary, x.dia]), [-8, -5, -2].map((n) => [HOME, NAME, day(n)]));
    assert.deepEqual(l.map((x) => x.key).sort(), [...h.latest.copias].sort());
    await stack.falhas({ como: { "calendar/event/delete": "cai" } });
    assert.deepEqual(await strip(l.map((x) => x.key)), { sairam: 0, faltam: 3, erro: NO_CONNECTION });
    await stack.falhas({});
    await c.call("cronologia/registry");
    await waitFor(async () => (await days()).length === 4, { what: "o Home Assistant de volta", timeout: 40000 });
  });

  it("tirar: saem as três do calendário, e só elas; o Relatório conta o mesmo; de novo, nada mais sai", async () => {
    const l = await itemList();
    const before = await inReport();
    const brands = JSON.stringify(h.latest.checks);
    assert.deepEqual(before.slice(0, 2), [2, 2]);
    assert.deepEqual(await strip([...l.map((x) => x.key), `${HOME}|outra|${day(0)}`]), { sairam: 3, faltam: 0, erro: "" });
    assert.deepEqual([await days(), await days("Regar a horta")], [[day(1)], [day(-5)]]);
    await h.wait((x) => !x.copias, "sem cópias no índice");
    assert.deepEqual([await itemList(), await inReport(), JSON.stringify(h.latest.checks)], [[], before, brands]);
    assert.deepEqual(await strip(l.map((x) => x.key)), { sairam: 0, faltam: 0, erro: "" });
    assert.deepEqual(await c.call("cronologia/apagados/list"), [], "não vão para os Apagados");
  });
});
