// Começar do zero e Restaurar combinam: o que a cópia guarda é o que volta. Antes, os Gráficos continuavam contando o que foi feito antes do Apagar
// tudo e o histórico não ia em cópia nenhuma; a lista que deixa apagar e não aceita itens novos perdia os dela para sempre; e a foto com mais de 30
// dias saía do disco ao reiniciar, antes de alguém restaurar. O FAKE_HA_EXTRA põe na casa de mentira os Chamados (só mudar e apagar) e os Avisos (só
// ler).
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { Stack, items, waitFor } from "./_harness.mjs";
import { readZip } from "../../rootfs/app/shared/zip.js";

const HOME = "todo.casa";
const TICKETS = "todo.sem_novos";
const NOTICES = "todo.avisos";
const DAY = 86400000;
const JPG = Buffer.concat([Buffer.from([0xff, 0xd8, 0xff, 0xe0]), Buffer.alloc(200, 3), Buffer.from([0xff, 0xd9])]);
const ymd = (ms) => new Date(ms - new Date(ms).getTimezoneOffset() * 60000).toISOString().slice(0, 10);

describe("Começar do zero e Restaurar combinam", () => {
  let stack;
  let c;
  let photo;
  let stale; // a pendente com 40 dias na lista
  const file = (name) => path.join(stack.dirs.data, name);
  const charts = () => c.call("resolvia/historico/get", {});
  const names = async (id) => (await items(c, id)).map((i) => i.summary).sort();
  const done = (item, id = HOME) => c.call("call_service", { domain: "todo", service: "update_item", service_data: { item, status: "completed" }, target: { entity_id: id } });

  before(async () => {
    stack = await new Stack({ fakeEnv: { FAKE_HA_EXTRA: "1" } }).start();
    c = await stack.client({ "x-remote-user-id": "u-ana" });
    const openOnes = (await items(c, HOME)).filter((i) => i.status === "needs_action");
    stale = openOnes[0];
    photo = (await (await fetch(`${stack.appUrl}/api/photo`, { method: "POST", body: JPG, headers: { "content-type": "image/jpeg" } })).json()).file;
    await c.call("resolvia/photos/set", { entity_id: HOME, summary: stale.summary, photos: [photo] });
    for (const i of openOnes.slice(1, 3)) await done(i.uid);
    await waitFor(async () => (await charts()).feitas7 === 2, { what: "as duas conclusões" });
    // a casa já usa o app há 40 dias: a pendente é de lá, há uma conclusão de 10 dias atrás, e a foto tem 60 dias
    await new Promise((ok) => setTimeout(ok, 3500));
    for (const x of stack.clients.splice(0)) x.close();
    await stack.app.stop();
    const ages = stack.guardado("idades");
    ages.inicio = Date.now() - 40 * DAY;
    ages.itens[HOME][stale.uid] = ages.inicio;
    stack.guarda("idades", ages);
    const days = stack.guardado("historico_dias");
    const ha10 = ymd(Date.now() - 10 * DAY);
    days.inicio = ymd(Date.now() - 40 * DAY);
    days.dias[ha10] = { l: { [HOME]: { p: 5, a: 2, h: 0, c: 1, f: 1 } }, q: { Ana: { p: 5, a: 2, f: 1 } } };
    stack.guarda("historico_dias", days);
    const entries = stack.guardado("historico_itens");
    entries.feitas.unshift({ em: Date.now() - 10 * DAY, l: HOME, u: "antiga", q: "Ana", ok: true });
    stack.guarda("historico_itens", entries);
    const t60 = new Date(Date.now() - 60 * DAY);
    fs.utimesSync(file(`fotos/${photo}`), t60, t60);
    const data = stack.guardado("dados");
    data.anexos = {}; // uma foto de antes de o app guardar o dia dela
    stack.guarda("dados", data);
    await stack.startApp();
    c = await stack.client({ "x-remote-user-id": "u-ana" });
  });
  after(() => stack && stack.stop());

  let earlier;
  it("a cópia (Exportar, backup) leva o histórico dos Gráficos e desde quando cada pendente está na lista", async () => {
    earlier = await charts();
    assert.deepEqual([earlier.historico, earlier.feitas7, earlier.idades.paradas, earlier.pessoas.linhas.length], [41, 2, 1, 1], JSON.stringify(earlier.pessoas));
    const snap = await (await fetch(`${stack.appUrl}/api/export/json`)).json();
    assert.equal(snap.historico.inicio, earlier.inicio);
    assert.equal(snap.historico.feitas.length, 3);
    const l = snap.lists.find((x) => x.entity_id === HOME);
    assert.equal(ymd(Date.parse(l.items.find((i) => i.uid === stale.uid).desde)), ymd(Date.now() - 40 * DAY));
    const zip = readZip(Buffer.from(await (await fetch(`${stack.appUrl}/api/export/zip`)).arrayBuffer()));
    const text = (name) => zip.find((e) => e.name === name).data.toString("utf8");
    assert.equal(JSON.parse(text("resolvia.json")).historico.feitas.length, 3);
    assert.match(text("README.txt"), /o histórico dos Gráficos/);
  });

  it("apagar tudo: os Gráficos começam do zero, e a lista que não aceita itens novos fica como está", async () => {
    const ticketsList = await names(TICKETS);
    const notices = await names(NOTICES);
    assert.ok(ticketsList.length && notices.length);
    await c.call("resolvia/data/erase");
    await waitFor(async () => !(await names(HOME)).length, { what: "a lista da casa vazia" });
    assert.deepEqual([await names(TICKETS), await names(NOTICES)], [ticketsList, notices], "a cópia não teria como devolver os itens dessas");
    const g = await charts();
    assert.deepEqual([g.historico, g.feitas7, g.criadas7, g.pessoas.linhas], [1, 0, 0, []], JSON.stringify(g));
    assert.deepEqual(stack.guardado("historico_itens").feitas, []);
    assert.deepEqual(Object.keys(stack.guardado("historico_dias").dias).filter((d) => d !== ymd(Date.now())), []);
  });

  it("a foto com mais de 30 dias espera mais 30 no disco, também depois de reiniciar", async () => {
    await stack.restartApp();
    c = await stack.client({ "x-remote-user-id": "u-ana" });
    assert.ok(fs.existsSync(file(`fotos/${photo}`)));
  });

  it("restaurar devolve tudo: os itens com a idade, os Gráficos, a foto com o dia dela; nada fica de fora nem conta como criado agora", async () => {
    const v = (await c.call("resolvia/versions/list")).find((x) => x.reason === "antes-de-apagar");
    const back = await c.call("resolvia/versions/restore", { name: v.name });
    assert.deepEqual([back.unsupported, back.failed, back.missing], [0, 0, []]);
    assert.equal(back.added, v.items);
    await waitFor(async () => (await items(c, HOME)).some((i) => i.summary === stale.summary), { what: "os itens de volta" });
    const g = await waitFor(async () => {
      const x = await charts();
      return x.idades.paradas === 1 && x;
    }, { what: "a idade da pendente antiga" });
    assert.deepEqual([g.historico, g.inicio, g.feitas7, g.criadas7], [earlier.historico, earlier.inicio, earlier.feitas7, earlier.criadas7]);
    assert.deepEqual(g.pessoas.linhas, earlier.pessoas.linhas);
    assert.deepEqual(g.idades.desde, earlier.idades.desde && { ...earlier.idades.desde, n: 1 }, "só ela é de quando o app começou a anotar");
    const p = await c.call("resolvia/photos/get");
    assert.deepEqual(p.photos[HOME][Object.keys(p.photos[HOME])[0]], [photo]);
    assert.equal((await fetch(`${stack.appUrl}/api/photo/${photo}`)).status, 200);
    assert.equal(ymd(p.info[photo].em), ymd(Date.now() - 60 * DAY), "o dia em que ela entrou, não o de agora");
  });
});
