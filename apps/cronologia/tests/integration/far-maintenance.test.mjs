// Integração, 1.221.0: a manutenção e a rotina que volta depois de feita fora dos dias que o app acompanha (de 200 atrás a 800 à
// frente) seguem na lista: a de 3 em 3 anos depois do Feito (também num calendário como o do Google), a vencida há mais de 200
// dias, com o app reaberto e no backup. Antes sumiam, e os anexos delas saíam 30 dias depois.
import { startStack, day, waitFor } from "./harness.mjs";
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

const HOME = "calendar.casa";
const EXTINGUISHER = "#manutenção\nA cada: 3 anos\nAvisar: 30 dias antes\nPontos: 20";
const in3Years = () => {
  const [a, m, d] = day(0).split("-");
  return `${+a + 3}-${m}-${m === "02" && d === "29" ? "28" : d}`;
};
const extinguisher = (h) => (h.latest.maint || []).find((m) => m.summary === "Trocar extintor");

for (const [name, fakeEnv] of [["um calendário que deixa mudar compromissos", {}], ["um calendário como o do Google (apaga e cria)", { FAKE_NO_UPDATE: HOME }]]) {
  describe(`1.221.0: a manutenção de 3 em 3 anos, em ${name}`, () => {
    let stack;
    let c;
    let h;
    const open = async () => {
      c = await stack.client();
      h = await stack.home(c);
      await h.wait((x) => x.maint.length >= 4, "a casa de mentira");
    };
    before(async () => {
      stack = await startStack({ env: { CRONOLOGIA_LONGE_MS: "1" }, fakeEnv });
      await open();
    });
    after(async () => {
      if (stack) await stack.stop();
    });

    it("Feito: vai para daqui a 3 anos e continua na lista, com os anexos", async () => {
      await c.call("calendar/event/create", { entity_id: HOME, event: { summary: "Trocar extintor", start: day(0), end: day(1), description: EXTINGUISHER } });
      await h.wait(() => extinguisher(h), "a manutenção nova");
      const note = await fetch(`${stack.url}/api/anexos?${new URLSearchParams({ chave: `${HOME}|${extinguisher(h).uid}`, tipo: "manutencao", rotulo: "nota", titulo: "Trocar extintor" })}`, { method: "POST", body: "%PDF-1.4 nota", headers: { "x-file-name": "nota.pdf" } });
      assert.equal(note.status, 200, await note.text());
      const r = await c.call("cronologia/maint/done", { entity_id: HOME, uid: extinguisher(h).uid, who: "Davi" });
      assert.deepEqual([r.moved, r.next], [true, in3Years()]);
      await h.wait(() => (extinguisher(h) || {}).due === in3Years(), "a próxima vez, em 3 anos");
      const { uid } = extinguisher(h);
      await new Promise((ok) => setTimeout(ok, 4000)); // o calendário avisou da mudança, e a faxina dos anexos passou (3 s)
      assert.deepEqual([extinguisher(h).due, extinguisher(h).state, extinguisher(h).uid], [in3Years(), "ok", uid]);
      const attachments = () => Object.values(JSON.parse(fs.readFileSync(path.join(stack.dirs.data, "anexos", "indice.json"), "utf8")).itens);
      await waitFor(() => attachments().every((i) => i.ultimo_dia), { timeout: 20000, what: "a faxina dos anexos, numa máquina lenta" });
      assert.deepEqual(attachments().map((i) => [i.titulo, i.chave, i.ultimo_dia, i.sumiu_em]), [["Trocar extintor", `${HOME}|${uid}`, in3Years(), undefined]]);
      assert.equal(h.latest.catalog.filter((x) => x.summary === "Trocar extintor").length, 1);
    });

    it("com o app reaberto e no backup; e o Fazer hoje a traz de volta", async () => {
      const data = await (await fetch(`${stack.url}/api/export/json`)).json();
      assert.deepEqual(data.events.flatMap((x) => x.events).filter((e) => e.summary === "Trocar extintor").map((e) => e.start), [in3Years()]);
      assert.equal("longe" in data, false, "os dias anotados são desta casa");
      await stack.reabrirApp();
      await open();
      await h.wait(() => (extinguisher(h) || {}).due === in3Years(), "a de longe, no app reaberto");
      const r = await c.call("cronologia/event/tomorrow", { entity_id: HOME, uid: extinguisher(h).uid, para: "hoje" });
      assert.equal(r.next, day(0));
      await h.wait(() => extinguisher(h).due === day(0), "Fazer hoje");
    });
  });
}

describe("1.221.0: as que já tinham sumido", () => {
  let stack;
  let c;
  let h;
  before(async () => {
    stack = await startStack({ env: { CRONOLOGIA_LONGE_MS: "1" } });
  });
  after(async () => {
    if (stack) await stack.stop();
  });

  it("a vencida há 210 dias e a de daqui a 5 anos voltam à lista na atualização; a que outro app apaga sai", async () => {
    await stack.fromOutside("calendar/event/create", { entity_id: HOME, event: { summary: "Limpar a caixa d'água", dtstart: day(-210), dtend: day(-209), description: "#manutenção\nA cada: 6 meses" } });
    await stack.fromOutside("calendar/event/create", { entity_id: HOME, event: { summary: "Reformar o sofá", dtstart: day(1800), dtend: day(1801), description: "#rotina\nVolta: 5 anos depois de feita" } });
    // como a 1.220 deixou o arquivo: sem os dias anotados
    await stack.reabrirApp((data) => delete data.longe);
    c = await stack.client();
    h = await stack.home(c);
    await h.wait((x) => x.maint.some((m) => m.summary === "Limpar a caixa d'água") && x.catalog.some((m) => m.summary === "Reformar o sofá"), "as duas de volta", 20000);
    const box = h.latest.maint.find((m) => m.summary === "Limpar a caixa d'água");
    assert.deepEqual([box.state, box.days], ["vencida", -210]);
    await waitFor(() => /"varrido":"\d{4}/.test(JSON.stringify(stack.guardado())), { what: "a procura anotada" });
    await c.call("cronologia/maint/done", { entity_id: HOME, uid: box.uid, who: "Davi" });
    const done = await h.wait((x) => x.maint.some((m) => m.uid === box.uid && m.state === "ok"), "feita");
    assert.equal(done.maint.filter((m) => m.uid === box.uid).length, 1);
    // Desfazer: volta para a data vencida
    await c.call("cronologia/maint/undo", { entity_id: HOME, uid: box.uid });
    await h.wait((x) => x.maint.some((m) => m.uid === box.uid && m.days === -210), "desfeita");
    await c.call("calendar/event/delete", { entity_id: HOME, uid: box.uid });
    await h.wait((x) => !x.maint.some((m) => m.uid === box.uid), "apagada");
  });

  it("o Começar do zero apaga também as de longe", async () => {
    const z = await c.call("cronologia/data/reset");
    assert.deepEqual(z.ficou, []);
    await h.wait((x) => !x.catalog.some((m) => m.summary === "Reformar o sofá"), "a casa zerada");
    assert.deepEqual((await stack.events(HOME, 1700, 1900)).filter((e) => e.summary === "Reformar o sofá"), []);
  });
});
