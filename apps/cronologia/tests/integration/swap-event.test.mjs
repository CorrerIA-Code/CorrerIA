// Integração, 1.222.0: mudar e adicionar num calendário que só cria e apaga (o do Google), pela mesma ordem da tela, com o Home
// Assistant que cai no meio, demora ou reinicia junto com o app. No fim cada evento está uma vez só, com os anexos e com o que já
// foi tomado, feito e pago.
import { startStack, day, isoAt, waitFor } from "./harness.mjs";
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";

const HOME = "calendar.casa";
const ENDS = "O Home Assistant não respondeu. Quando ele voltar, o CronologIA termina a mudança.";
const PDF = Buffer.concat([Buffer.from("%PDF-1.4\n"), Buffer.alloc(200)]);

describe("1.222.0: mudar um evento no calendário do Google", () => {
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
  const creates = (event, more = {}) => c.call("calendar/event/create", { entity_id: HOME, event, ...more });
  /** Um por evento: do que se repete, a primeira vez que ainda vem. */
  const ofName = async (name, cal = HOME) => [...new Map((await stack.events(cal, 0, 12)).filter((e) => e.summary === name).reverse().map((e) => [e.uid, e])).values()];
  const one = (name, cal) => waitFor(async () => { const l = await ofName(name, cal); return l.length === 1 && l[0]; }, { what: `um só: ${name}`, timeout: 40000 });
  /** O Salvar da janela: o evento como ela o abriu, e como a pessoa o deixou. */
  const save = (e, change, more = {}) => c.call("calendar/event/update", { entity_id: HOME, uid: e.uid, antes: e, event: { summary: e.summary, start: e.start, end: e.end, ...(e.rrule ? { rrule: e.rrule } : {}), description: e.description, ...change }, ...more });
  /** Ler espera a conexão com o Home Assistant voltar. */
  const isEnabled = () => c.call("cronologia/registry");
  const listOf = async (key) => (await (await fetch(`${stack.url}/api/anexos?${new URLSearchParams({ chave: key })}`)).json()).anexos;

  it("a dose tomada, a rotina feita e a conta paga, com o boleto: mudar cada uma não desfaz nada nem dobra os pontos", async () => {
    await creates({ summary: "Remédio X", start: isoAt(0, 0, 30), end: isoAt(0, 0, 45), rrule: "FREQ=DAILY", description: "#remédio\nDose: 1 comprimido\nQuem toma: Ana" });
    await creates({ summary: "Varrer a varanda", start: day(0), end: day(1), rrule: "FREQ=DAILY", description: "#rotina\nQuem faz: Ana\nPontos: 5" });
    await creates({ summary: "Conta do gás", start: day(0), end: day(1), rrule: `FREQ=MONTHLY;BYMONTHDAY=${Number(day(0).slice(8))}`, description: "#conta\nValor: R$ 80,00" });
    const grab = (ix) => ({ med: ix.meds.find((x) => x.summary === "Remédio X"), rot: ix.routines.find((x) => x.summary === "Varrer a varanda"), conta: ix.bills.find((x) => x.summary === "Conta do gás") });
    const p = grab(await h.wait((x) => grab(x).med && grab(x).rot && grab(x).conta, "os três"));
    await c.call("cronologia/check/set", { key: p.med.key, done: true, kind: "remedio" });
    await c.call("cronologia/check/set", { key: p.rot.key, done: true, kind: "rotina", who: "Ana" });
    await c.call("cronologia/check/set", { key: p.conta.key, done: true, kind: "conta" });
    const done = (ix) => grab(ix).med.taken && grab(ix).rot.done && grab(ix).conta.paid;
    await h.wait(done, "tomado, feita e paga");
    const [account] = await ofName("Conta do gás");
    const { anexo: attachment } = await (await fetch(`${stack.url}/api/anexos?${new URLSearchParams({ chave: `${HOME}|${account.uid}`, tipo: "conta", nome: "boleto.pdf", titulo: "Conta do gás", dia: day(0) })}`, { method: "POST", body: PDF })).json();
    for (const [name, change] of [["Remédio X", (d) => `${d}\nTomar com água`], ["Varrer a varanda", (d) => `${d}\nUsar a vassoura nova`], ["Conta do gás", (d) => d.replace("80,00", "82,50")]]) {
      const [e] = await ofName(name);
      const r = await save(e, { description: change(e.description) });
      assert.deepEqual([r.entity_id, r.uid === e.uid], [HOME, false]);
      assert.equal((await one(name)).description, change(e.description));
    }
    await h.wait((x) => done(x) && !Object.values(grab(x)).some((o) => Object.values(p).some((q) => q.uid === o.uid)), "tudo como estava, com os uids novos");
    assert.deepEqual(h.latest.score.entries.filter((x) => x.title === "Varrer a varanda").map((x) => x.points), [5]);
    // o boleto foi junto, e o endereço dele de antes (a janela aberta no outro aparelho) ainda abre
    const now = await one("Conta do gás");
    assert.deepEqual((await listOf(`${HOME}|${now.uid}`)).map((a) => a.id), [attachment.id]);
    assert.deepEqual((await listOf(`${HOME}|${account.uid}`)).map((a) => a.id), [attachment.id]);
    assert.ok(Buffer.from(await (await fetch(`${stack.url}/api/anexos/${attachment.hash}/${attachment.id}`)).arrayBuffer()).equals(PDF));
    assert.deepEqual(await c.call("cronologia/event/atual", { entity_id: HOME, uid: account.uid }), { entity_id: HOME, uid: now.uid, recurrence_id: null });
    await assert.rejects(c.call("cronologia/event/atual", { entity_id: "light.sala", uid: "x" }), { code: "invalid_format" });
  });

  it("o Home Assistant cai no meio, em cada ponto: quando ele volta, o app termina a mudança, também se ele reiniciou junto", async () => {
    for (const [n, [command, how, reopens]] of [["calendar/event/create", "cai", false], ["calendar/event/create", "cai_depois", true], ["calendar/event/delete", "cai", true], ["calendar/event/delete", "cai_depois", false]].entries()) {
      const name = `Consulta ${n}`;
      await creates({ summary: name, start: isoAt(3, 15), end: isoAt(3, 16) });
      const e = await one(name);
      await stack.falhas({ como: { [command]: how } });
      const r = await save(e, { location: "Clínica" }).then(() => null, (err) => err);
      if (r) assert.equal(r.message, ENDS);
      else assert.equal(command, "calendar/event/delete", "criado: o de antes sai depois");
      await stack.falhas({});
      if (reopens) {
        await stack.reabrirApp();
        await open();
      }
      const stays = await waitFor(async () => { const l = await ofName(name).catch(() => []); return l.length === 1 && l[0].location === "Clínica" && l[0]; }, { what: `um só, mudado (${command}, ${how})`, timeout: 40000 });
      assert.notEqual(stays.uid, e.uid);
      // o segundo Salvar da mesma janela, que ainda diz o uid de antes
      assert.deepEqual(await save(e, { location: "Clínica" }), { entity_id: HOME, uid: stays.uid });
      assert.equal((await ofName(name)).length, 1);
      await isEnabled();
    }
  });

  it("para outro calendário, e o apagar de quem ainda tem o uid de antes", async () => {
    await creates({ summary: "Revisar o aquecedor", start: day(3), end: day(4), description: "#manutenção\nA cada: 1 ano" });
    const e = await one("Revisar o aquecedor");
    const r = await save(e, {}, { para: "calendar.pessoal" });
    assert.equal((await one("Revisar o aquecedor", "calendar.pessoal")).uid, r.uid);
    assert.deepEqual(await ofName("Revisar o aquecedor"), []);
    await c.call("calendar/event/delete", { entity_id: HOME, uid: e.uid });
    assert.deepEqual(await ofName("Revisar o aquecedor", "calendar.pessoal"), []);
    await assert.rejects(save(e, {}, { para: "light.sala" }), { code: "invalid_format" });
  });

  it("o Adicionar sem resposta: a pessoa lê por quê, toca de novo, e fica um só", async () => {
    const fair = { summary: "Feira do livro", start: isoAt(5, 10), end: isoAt(5, 12) };
    await stack.falhas({ como: { "calendar/event/create": "demora" } });
    await assert.rejects(creates(fair, { pedido: "janela-1" }), { message: "O Home Assistant não respondeu. Espere um pouco e tente de novo." });
    await creates(fair, { pedido: "janela-1", de_novo: true });
    assert.equal((await ofName("Feira do livro")).length, 1);
    await stack.falhas({ como: { "calendar/event/create": "cai_depois" } });
    await assert.rejects(creates({ ...fair, summary: "Feira de troca" }, { pedido: "janela-2" }));
    await stack.falhas({});
    await waitFor(() => creates({ ...fair, summary: "Feira de troca" }, { pedido: "janela-2", de_novo: true }).then(() => true, () => false), { what: "a conexão de volta", timeout: 40000 });
    assert.equal((await ofName("Feira de troca")).length, 1);
  });
});
