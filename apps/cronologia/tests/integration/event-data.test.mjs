// Integração, 1.221.0: os remédios, as rotinas, as contas e as manutenções vão no backup, no .zip e no .json, e o Restaurar e o
// Importar põem de volta nos calendários os que faltam, com as marcações e os pontos deles (antes, só os ajustes voltavam). Com o
// Home Assistant fora, nada é trocado nem apagado pela metade; o calendário que não responde é dito.
import { startStack, day, isoAt, waitFor } from "./harness.mjs";
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";
import fs from "../_source.mjs";
import path from "node:path";
import { readZip, makeZip } from "../../rootfs/app/shared/zip.js";
import { parseKind } from "../../rootfs/app/services/kinds.js";
import { parseICS } from "../../frontend/src/screens/calendar/ics.js";

const HOME = "calendar.casa";
const SCOREBOARD = { score: { enabled: true, participants: ["Davi", "Aurora"], period: "semana" } };
const doImport = (stack, body, name) => fetch(`${stack.url}/api/import`, { method: "POST", body: body, headers: { "x-file-name": encodeURIComponent(name) } });
const exportData = async (stack, fmt) => Buffer.from(await (await fetch(`${stack.url}/api/export/${fmt}`)).arrayBuffer());
/** O que os calendários da casa mostram dos eventos do app: «dia nome», um por vez. */
const doApp = async (stack) => {
  const out = [];
  for (const cal of [HOME, "calendar.remedios", "calendar.pessoal"]) for (const e of await stack.events(cal, -60, 380)) if (parseKind(e.description)) out.push(`${cal} ${e.start} ${e.summary} ${e.rrule || ""}`);
  return out.sort();
};
const howMany = (cals) => cals.flatMap((c) => c.events).length;

describe("o backup traz os eventos do app de volta", () => {
  let stack;
  let c;
  let h;
  let earlier;
  let total;
  before(async () => {
    stack = await startStack();
    c = await stack.client();
    h = await stack.home(c);
    await h.wait((x) => x.tracked.length >= 2 && x.maint.length >= 4, "a casa de mentira");
    await c.call("cronologia/prefs/set_app", { prefs: SCOREBOARD });
    await h.wait((x) => x.score.enabled, "o placar");
    const dishes = h.latest.routines.find((r) => r.summary === "Lavar a louça" && !r.yesterday);
    await c.call("cronologia/check/set", { key: dishes.key, done: true, kind: "rotina", who: "Davi" });
    earlier = await doApp(stack);
    total = howMany(JSON.parse(await exportData(stack, "json")).events);
    assert.ok(total >= 15 && earlier.length > 60, `${total} cadastros, ${earlier.length} vezes`);
  });
  after(async () => {
    if (stack) await stack.stop();
  });
  /** Os do app e a louça de hoje feita por Davi, com os pontos dela. */
  const cameBack = async () => {
    assert.deepEqual(await doApp(stack), earlier);
    // (a louça na espera, e não depois dela: com o computador cheio, o índice de um instante antes da troca ainda chegava)
    const done = (x) => x.routines.some((r) => r.summary === "Lavar a louça" && !r.yesterday && r.done);
    await h.wait((x) => done(x) && x.score.rows.some((r) => r.name === "Davi" && r.points > 0) && x.maint.length >= 4, "a louça de hoje feita e o placar de volta");
    const j = JSON.parse(await exportData(stack, "json"));
    const [k] = Object.keys(j.checks);
    const uids = new Set(j.events.flatMap((x) => x.events.map((e) => `${x.entity_id}|${e.uid}`)));
    assert.ok(uids.has(k.split("|").slice(0, 2).join("|")), "a marcação é a do evento que está no calendário agora");
    assert.equal(j.score.entries.find((e) => e.title === "Lavar a louça").key, k);
  };
  const reset = async () => {
    const z = await c.call("cronologia/data/reset");
    assert.deepEqual([z.events, z.ficou], [total, []]);
    assert.deepEqual(await doApp(stack), []);
  };

  it("Criar backup, Começar do zero, Restaurar: tudo volta uma vez; restaurar de novo não cria nada", async () => {
    const done = await c.call("cronologia/backups/create");
    assert.deepEqual(done.fora, []);
    await reset();
    const r = await c.call("cronologia/backups/restore", { name: done.name });
    assert.deepEqual([r.events, r.haviam, r.faltou, r.traz_eventos], [total, 0, [], true]);
    await cameBack();
    const onceMore = await c.call("cronologia/backups/restore", { name: done.name });
    assert.deepEqual([onceMore.events, onceMore.haviam], [0, total]);
    await cameBack();
  });
  it("Exportar e Importar: o .zip e o .json também, e só o que falta", async () => {
    const zip = await exportData(stack, "zip");
    const json = await exportData(stack, "json");
    await reset();
    const r = await (await doImport(stack, zip, "tudo.zip")).json();
    assert.deepEqual([r.events, r.faltou, r.traz_eventos], [total, [], true]);
    await cameBack();
    const filterSel = (await stack.events(HOME)).find((e) => e.summary === "Trocar o filtro de água");
    await c.call("calendar/event/delete", { entity_id: HOME, uid: filterSel.uid });
    const s = await (await doImport(stack, json, "dados.json")).json();
    assert.deepEqual([s.events, s.haviam], [1, total - 1]);
    await cameBack();
  });
  it("um backup de antes da 1.221.0 não traz os eventos, e a resposta diz", async () => {
    const { events, ...stale } = JSON.parse(await exportData(stack, "json"));
    const r = await (await doImport(stack, JSON.stringify(stale), "velho.json")).json();
    assert.deepEqual([r.traz_eventos, r.events, r.faltou], [false, 0, []]);
    await cameBack();
  });
  it("o calendário que não existe mais: o de mesmo nome, com as marcações; sem ele, a resposta diz", async () => {
    const j = JSON.parse(await exportData(stack, "json"));
    const s = JSON.stringify(j).replaceAll("calendar.casa", "calendar.casa_antiga");
    const r = await (await doImport(stack, s, "outra-casa.json")).json();
    assert.deepEqual([r.events, r.haviam, r.faltou], [0, total, []]);
    await cameBack();
    const without = JSON.parse(s.replaceAll("calendar.casa_antiga", "calendar.sitio"));
    without.events = without.events.filter((x) => x.entity_id === "calendar.sitio").map((x) => ({ ...x, name: "Sítio" }));
    const t = await (await doImport(stack, JSON.stringify(without), "sitio.json")).json();
    assert.deepEqual([t.events, t.faltou.map((x) => [x.nome, x.eventos, x.motivo])], [0, [["Sítio", howMany(without.events), "sem_calendario"]]]);
    await doImport(stack, JSON.stringify(j), "volta.json");
    await cameBack();
  });
  it("dois toques em Restaurar não criam em dobro: o segundo espera a vez", async () => {
    const done = (await c.call("cronologia/backups/list")).backups[0];
    await reset();
    const [a, b] = await Promise.allSettled([1, 2].map(() => c.call("cronologia/backups/restore", { name: done.name })));
    assert.equal(a.status, "fulfilled");
    assert.deepEqual([b.status, b.reason.code, b.reason.message], ["rejected", "busy", "Os dados já estão sendo trocados. Espere terminar."]);
    await cameBack();
  });
  it("o integracao.json, que fica na mesma pasta dos backups, é recusado e nada muda", async () => {
    const ugly = fs.readFileSync(path.join(stack.dirs.share, "cronologia", "integracao.json"));
    const res = await doImport(stack, ugly, "integracao.json");
    assert.equal(res.status, 400);
    assert.deepEqual(await res.json(), { error: "Este arquivo não é um backup do CronologIA. Escolha o arquivo de um Exportar ou de um backup.", code: "invalid_format" });
    await cameBack();
  });
  it("Começar do zero diz o que ficou: o evento que o calendário não deixou apagar", async () => {
    await stack.falhas({ ws: ["calendar/event/delete"] });
    const z = await c.call("cronologia/data/reset");
    await stack.falhas({});
    assert.equal(z.events, 0);
    assert.deepEqual(z.ficou.map((x) => x.motivo), z.ficou.map(() => "ficou"));
    assert.equal(z.ficou.reduce((n, x) => n + x.eventos, 0), total);
    assert.ok(z.ficou.every((x) => x.quais.length && x.quais.length <= 3), JSON.stringify(z.ficou));
    assert.deepEqual(await doApp(stack), earlier);
    const v = (await c.call("cronologia/versions/list")).find((x) => x.reason === "antes-de-zerar");
    await c.call("cronologia/versions/restore", { name: v.name });
    await cameBack();
  });
});

describe("um item mudado depois do backup, num calendário que não edita (o Google): Restaurar não o põe em dobro", () => {
  let stack;
  let c;
  let h;
  before(async () => {
    stack = await startStack({ fakeEnv: { FAKE_NO_UPDATE: HOME } });
    c = await stack.client();
    h = await stack.home(c);
    await h.wait((x) => x.tracked.length >= 2 && x.maint.length >= 4, "a casa de mentira");
  });
  after(async () => {
    if (stack) await stack.stop();
  });
  const dose = (time) => ({ summary: "Vitamina K", start: isoAt(0, time), end: isoAt(0, time, 15), rrule: "FREQ=DAILY", description: "#remédio\nDose: 1 comprimido\nQuem toma: Ana" });
  const todayIn = async (name) => (await stack.events(HOME, 0, 1)).filter((e) => e.summary === name);
  it("o remédio das 8 que passou para as 9 fica só às 9, e a resposta traz os dois horários; o Adicionar põe também o das 8, com o Tomei dele", async () => {
    await c.call("calendar/event/create", { entity_id: HOME, event: dose(8) });
    const [from8] = await todayIn("Vitamina K");
    const outlet = `${HOME}|${from8.uid}|${from8.recurrence_id}`;
    await c.call("cronologia/check/set", { key: outlet, done: true, kind: "remedio", who: "Ana" });
    const done = await c.call("cronologia/backups/create");
    // o Salvar da tela no Google: apaga e cria, e o evento ganha outro uid
    await c.call("calendar/event/delete", { entity_id: HOME, uid: from8.uid });
    await c.call("calendar/event/create", { entity_id: HOME, event: dose(9) });
    const hourList = async () => (await todayIn("Vitamina K")).map((e) => e.start.slice(11, 16)).sort();
    for (let i = 0; i < 2; i++) {
      const r = await c.call("cronologia/backups/restore", { name: done.name });
      assert.deepEqual([r.events, r.faltou, r.parecidos.map((x) => [x.name, x.serie.uid, x.serie.start, x.la.start])], [0, [], [["Casa", from8.uid, dose(8).start, dose(9).start]]]);
      assert.deepEqual(await hourList(), ["09:00"]);
    }
    const [p] = (await c.call("cronologia/backups/restore", { name: done.name })).parecidos;
    const yes = await c.call("cronologia/data/bring", { events: [{ entity_id: p.entity_id, name: p.name, events: [p.serie] }] });
    assert.deepEqual([yes.events, yes.faltou, await hourList()], [1, [], ["08:00", "09:00"]]);
    const newItem = (await todayIn("Vitamina K")).find((e) => e.start === dose(8).start);
    assert.notEqual(newItem.uid, from8.uid);
    const { checks } = JSON.parse(await exportData(stack, "json"));
    assert.equal(checks[`${HOME}|${newItem.uid}|${newItem.recurrence_id}`].by, "Ana", JSON.stringify(checks));
    assert.equal(outlet in checks, false);
    // dois toques: o segundo acha o primeiro
    assert.deepEqual([(await c.call("cronologia/data/bring", { events: [{ entity_id: p.entity_id, name: p.name, events: [p.serie] }] })).haviam, await hourList()], [1, ["08:00", "09:00"]]);
    await assert.rejects(c.call("cronologia/data/bring", { events: [{ entity_id: "light.sala", events: [p.serie] }] }), { code: "invalid_format", message: "Compromisso inválido" });
  });
  it("um backup de meses atrás, com o que já passou de um ano: nada volta em dobro", async () => {
    const loose = [["Conta de luz", -390, "#conta\nValor: R$ 210,00"], ["Conta de luz", -370, "#conta\nValor: R$ 198,40"], ["Limpar a caixa d'água", -1300, "#rotina\nQuem faz: Beto"]];
    for (const [summary, n, description] of loose) await c.call("calendar/event/create", { entity_id: HOME, event: { summary, start: day(n), end: day(n + 1), description } });
    const staleList = async () => [...(await stack.events(HOME, -1400, -1200)), ...(await stack.events(HOME, -400, -369))].filter((e) => loose.some(([s]) => s === e.summary)).map((e) => ({ uid: e.uid, summary: e.summary, start: e.start, end: e.end, description: e.description }));
    const data = JSON.parse(await exportData(stack, "json"));
    const home = data.events.find((x) => x.entity_id === HOME);
    const before = await staleList();
    assert.equal(before.length, 3);
    home.events.push(...before);
    for (let i = 0; i < 2; i++) {
      const r = await (await doImport(stack, JSON.stringify(data), "casa.json")).json();
      assert.deepEqual([r.events, r.faltou, r.parecidos], [0, [], []]);
      assert.deepEqual(await staleList(), before);
    }
  });
});

describe("a agenda (.ics): o que se repete vai uma vez, e volta sem dobrar", () => {
  let stack;
  let c;
  before(async () => {
    stack = await startStack({ fakeEnv: { FAKE_NO_UPDATE: "calendar.casa" } });
    c = await stack.client();
  });
  after(async () => {
    if (stack) await stack.stop();
  });
  const ics = async (src, until) => parseICS(await (await fetch(`${stack.url}/api/export/ics?calendars=${HOME}&start=${encodeURIComponent(isoAt(src, 0))}&end=${encodeURIComponent(isoAt(until, 0))}`)).text());

  it("30 dias da Casa: um evento por cadastro, com a repetição, o dia tirado e o mudado", async () => {
    const dishes = (await stack.events(HOME, 0, 9)).filter((e) => e.summary === "Lavar a louça");
    await c.call("calendar/event/delete", { entity_id: HOME, uid: dishes[2].uid, recurrence_id: dishes[2].recurrence_id });
    const items = await ics(0, 30);
    const times = await stack.events(HOME, 0, 30);
    assert.equal(items.length, new Set(times.map((e) => e.uid)).size);
    assert.ok(times.length > items.length * 3, `${times.length} vezes de ${items.length} cadastros`);
    const [l] = items.filter((i) => i.title === "Lavar a louça");
    assert.match(l.rrule, /^FREQ=/);
    assert.deepEqual(l.fora, [dishes[2].start]);
  });
  it("o que não se repete só vai se cai no período", async () => {
    const [near, far] = [await ics(0, 2), await ics(0, 200)];
    const loose = (x) => x.filter((i) => !i.rrule).map((i) => i.title);
    assert.ok(loose(far).includes("Trocar o filtro de água") && !loose(near).includes("Trocar o filtro de água"), `${loose(near)} / ${loose(far)}`);
  });
  it("Escolher .ics: a série com o dia tirado e o mudado entra assim no calendário", async () => {
    const series = { summary: "Regar a horta", start: day(1), end: day(2), rrule: "FREQ=DAILY", fora: [day(2)], mudadas: [{ de: day(3), summary: "Regar a horta", start: isoAt(3, 18), end: isoAt(3, 19) }] };
    await c.call("calendar/event/create", { entity_id: HOME, event: series });
    const vegGarden = (await stack.events(HOME, 0, 6)).filter((e) => e.summary === "Regar a horta");
    assert.deepEqual(vegGarden.map((e) => e.start.slice(0, 16)).sort(), [day(1), `${day(3)}T18:00`, day(4), day(5)]);
    await assert.rejects(c.call("calendar/event/create", { entity_id: HOME, event: { ...series, rrule: "FREQ=SEMPRE" } }), { code: "invalid_format" });
  });
});

describe("1.221.0: salvar com o Home Assistant fora", () => {
  let stack;
  let c;
  before(async () => {
    stack = await startStack();
    c = await stack.client();
  });
  after(async () => {
    if (stack) await stack.stop();
  });
  it("falha na hora, com a frase da família, e nada é criado sozinho quando ele volta; a leitura espera por ele", async () => {
    const newItem = () => c.call("calendar/event/create", { entity_id: HOME, event: { summary: "Dentista na queda", start: isoAt(1, 10), end: isoAt(1, 11) } }).then(() => "criado", (e) => e.message);
    const fromDrop = async () => (await stack.events(HOME, 0, 3)).filter((e) => e.summary === "Dentista na queda").length;
    await stack.derrubarHa();
    // quem via «Salvando…» fechava a janela e tentava de novo: os dois esperavam, e os dois entravam
    const attempts = [newItem(), newItem()];
    const notice = c.call("cronologia/todo/add", { entity_id: "todo.casa", task: { summary: "Comprar pilhas" } }).then(() => "criada", (e) => e.message);
    const itemList = c.call("cronologia/registry");
    const first = await Promise.race([...attempts, itemList.then(() => "leu"), new Promise((r) => setTimeout(() => r("esperando"), 2500))]);
    assert.equal(first, "Sem conexão com o Home Assistant. Tente de novo.");
    await stack.levantarHa();
    assert.deepEqual([...(await Promise.all(attempts)), await notice], Array(3).fill("Sem conexão com o Home Assistant. Tente de novo."));
    assert.equal(await fromDrop(), 0);
    assert.equal(await newItem(), "criado");
    assert.equal(await fromDrop(), 1);
    assert.ok(await itemList);
  });
});

describe("com o Home Assistant fora, nada é trocado nem apagado pela metade", () => {
  let stack;
  let c;
  const WITHOUT = "Sem conexão com o Home Assistant. Tente de novo.";
  before(async () => {
    stack = await startStack({ data: { app: SCOREBOARD, checks: { "calendar.casa|x|2026-01-01": { at: new Date().toISOString(), by: "Davi" } } } });
    c = await stack.client();
  });
  after(async () => {
    if (stack) await stack.stop();
  });
  it("Começar do zero, Restaurar, Importar, Criar backup e Exportar dizem que não há conexão, e os dados ficam como estavam", async () => {
    // ao ligar, o app diz de cada calendário se ele já avisa sozinho, e grava um pouco depois: a foto de «antes» espera isso
    await waitFor(() => Object.keys(stack.guardado().calendars || {}).length, { what: "os calendários gravados" });
    const done = await c.call("cronologia/backups/create");
    const json = await exportData(stack, "json");
    await stack.derrubarHa();
    const kept = () => {
      const { calendars, checks, score, app } = stack.guardado();
      return { calendars, checks, entries: (score || {}).entries || [], accent: app.accent };
    };
    const before = kept();
    const requests = await Promise.all([
      c.call("cronologia/data/reset").catch((e) => e),
      c.call("cronologia/backups/create").catch((e) => e),
      fetch(`${stack.url}/api/export/json`).then((r) => r.json()),
      fetch(`${stack.url}/api/export/zip`).then((r) => r.json()),
    ]);
    assert.deepEqual(requests.map((x) => x.message || x.error), [WITHOUT, WITHOUT, WITHOUT, WITHOUT]);
    const after = await Promise.all([c.call("cronologia/backups/restore", { name: done.name }).catch((e) => e)]);
    assert.deepEqual([after[0].code, after[0].message], ["ha_fora", WITHOUT]);
    const res = await doImport(stack, json, "dados.json");
    assert.deepEqual([res.status, await res.json()], [400, { error: WITHOUT, code: "ha_fora" }]);
    assert.deepEqual(kept(), before);
    assert.equal(fs.existsSync(path.join(stack.dirs.data, "versoes")) && fs.readdirSync(path.join(stack.dirs.data, "versoes")).some((n) => /antes-de/.test(n)), false, "nem a cópia de antes");
    // Nem um arquivo sem eventos entra: sem o Home Assistant não há como conferir quem administra
    const { events, ...stale } = JSON.parse(json);
    assert.equal((await doImport(stack, JSON.stringify(stale), "velho.json")).status, 400);
  });
});

describe("um calendário que não responde", () => {
  let stack;
  let c;
  before(async () => {
    stack = await startStack();
    c = await stack.client();
    const h = await stack.home(c);
    await h.wait((x) => x.tracked.length >= 2 && x.maint.length >= 4, "a casa de mentira");
  });
  after(async () => {
    if (stack) await stack.stop();
  });
  it("o backup diz quais ficaram de fora; Restaurar não cria nada às cegas nele; Começar do zero não mexe nele e diz", async () => {
    const integer = await exportData(stack, "zip");
    const before = await doApp(stack);
    const events = JSON.parse(await exportData(stack, "json")).events;
    const ofHome = howMany(events.filter((x) => x.entity_id === HOME));
    await stack.falhas({ rest: [HOME] });
    const done = await c.call("cronologia/backups/create");
    assert.deepEqual(done.fora, ["Casa"]);
    const zip = readZip(fs.readFileSync(path.join(stack.dirs.share, "cronologia", done.name)));
    assert.deepEqual(JSON.parse(zip.find((f) => f.name === "cronologia.json").data).calendarios_fora, ["Casa"]);
    assert.match(zip.find((f) => f.name === "README.txt").data.toString(), /fora dele: Casa\./);
    const r = await (await doImport(stack, integer, "tudo.zip")).json();
    assert.deepEqual([r.events, r.faltou.map((x) => [x.nome, x.eventos, x.motivo])], [0, [["Casa", ofHome, "sem_resposta"]]]);
    const z = await c.call("cronologia/data/reset");
    assert.deepEqual([z.events, z.ficou], [howMany(events) - ofHome, [{ nome: "Casa", eventos: 0, motivo: "sem_resposta", quais: [] }]]);
    await stack.falhas({});
    assert.deepEqual(await doApp(stack), before.filter((x) => x.startsWith(HOME)), "a Casa ficou como estava");
    const v = await (await doImport(stack, integer, "tudo.zip")).json();
    assert.deepEqual([v.events, v.haviam, v.faltou], [howMany(events) - ofHome, ofHome, []]);
    assert.deepEqual(await doApp(stack), before);
  });
  it("um .zip refeito no Mac também traz os eventos", async () => {
    const json = readZip(await exportData(stack, "zip")).find((f) => f.name === "cronologia.json").data.toString();
    const mac = makeZip([{ name: "__MACOSX/Backup/._cronologia.json", data: "junk" }, { name: "Backup/cronologia.json", data: json }]);
    const r = await (await doImport(stack, mac, "Backup.zip")).json();
    assert.deepEqual([r.events, r.traz_eventos, r.haviam > 0], [0, true, true]);
  });
});
