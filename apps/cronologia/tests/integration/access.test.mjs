// Opções › Quem abre este app, com o servidor de verdade: cada pedido da tela, a ligação /ws, os endereços com chave dos outros apps, e o que é de
// outro app só para quem o abre. O Davi administra; o Beto e o tablet da sala, não. As regras: tests/access.test.mjs. Tudo inventado.
import { startStack, waitFor, day } from "./harness.mjs";
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";
import fs from "../_source.mjs";
import http from "node:http";
import path from "node:path";
import { brand } from "../../rootfs/app/shared/access.js";

const NO = { error: "Este módulo não está liberado para você.", codigo: "sem_acesso" };
const HOME = "calendar.casa";
let stack;
let otherItems; // o GerencIA e o MemorIA de mentira
const paidItems = [];
const grab = (route, who, more = {}) => fetch(stack.url + route, { ...more, headers: { ...more.headers, "x-remote-user-id": who } });
const change = async (who, body) => {
  const r = await grab("/api/acesso", who, { method: "POST", body: JSON.stringify(body) });
  return [r.status, await r.json()];
};
const screen = (who) => stack.client({ "x-remote-user-id": who });
const noShare = (file, data) => (fs.mkdirSync(path.dirname(path.join(stack.dirs.share, file)), { recursive: true }), fs.writeFileSync(path.join(stack.dirs.share, file), JSON.stringify(data)));

before(async () => {
  otherItems = http.createServer((req, res) => {
    if (req.method === "POST") paidItems.push(req.url);
    const accounts = { versao: "1.222.0", contas: [{ id: "c1", descricao: "Mensalidade do judô", valor: 210, vencimento: day(2), pago: false }], categorias: ["Casa"], avisos: [{ id: "a1", tipo: "vence", titulo: "Investimento vence", texto: "Amanhã", valor: 5000, caminho: "/investimentos" }], cofrinhos: [{ nome: "Davi", saldo: 50, quer: "Bola", custa: 80, falta: 30 }] };
    const sheets = { versao: "1.141.0", pessoa: "Davi", trechos: [{ id: "t1", bloco: "Casa", inicio: "08:00", texto: "Regar as plantas", agora: true }] };
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify(req.method === "POST" ? { ok: true } : req.url.includes("/contas") ? accounts : req.url.includes("/folhas") ? { folhas: [{ id: "f1", titulo: "Limpar o filtro", bloco: "Casa" }] } : sheets));
  });
  await new Promise((r) => otherItems.listen(0, "127.0.0.1", r));
  const url = `http://127.0.0.1:${otherItems.address().port}`;
  stack = await startStack({
    env: { CRONOLOGIA_ACESSO_MS: "700" },
    data: { app: { gerencia_on: true, memoria_on: true, odisseia_on: true, resolvia_on: true, folhas_on: true, score: { enabled: true, participants: ["Davi", "Beto"], mesada: { on: true, pessoas: { Davi: { fixo: 5, ponto: 0.5 } } } } } },
    share: {
      "gerencia/integracao.json": { url, chave: "segredo", painel: "/app/a1b2c3d4_gerencia" },
      "memoria/integracao.json": { url, chave: "segredo", versao: "1.141.0", agora: "/api/integracao/agora", painel: "/app/a1b2c3d4_memoria", folhas: "/api/integracao/folhas", abre_folha: "/folha/" },
      "odisseia/integracao.json": { app: "odisseia", versao: "0.90.0", painel: "/app/a1b2c3d4_odisseia", saem: [{ id: "s1", tipo: "filme", titulo: "A casa da colina", dia: day(3), quem: ["Davi"] }] },
      "resolvia/integracao.json": { app: "ResolvIA", versao: "2.196.0", gravado_em: new Date().toISOString(), tela: "/api/hassio_ingress/resolvia00", pontos: {} },
    },
  });
});
after(async () => {
  if (stack) await stack.stop();
  if (otherItems) (otherItems.closeAllConnections(), otherItems.close());
});

describe("Quem abre este módulo, no servidor", () => {
  it("nasce para a casa toda; fechado, quem não pode não recebe nada, e a tela aberta dele fecha na hora", async () => {
    const [tablet, beto] = [await screen("u-tablet"), await screen("u-beto")];
    const h = await stack.home(beto);
    await stack.home(tablet);
    assert.deepEqual(await (await grab("/api/acesso", "u-beto")).json(), { administra: false });
    assert.equal((await change("u-beto", { todos: false }))[0], 403);

    const heard = [];
    tablet.ws.addEventListener("message", (m) => heard.push(JSON.parse(m.data)));
    const didClose = new Promise((ok) => tablet.ws.addEventListener("close", ok));
    const [st, e] = await change("u-davi", { todos: false, quem: ["u-beto"] });
    const can = Object.fromEntries(e.logins.map((u) => [u.id, u.pode]));
    assert.deepEqual([st, e.todos, can], [200, false, { "u-ana": true, "u-davi": true, "u-beto": true, "u-tablet": false }]);
    await didClose;
    assert.deepEqual(heard.at(-1), { type: "sem_acesso" });
    const before = heard.length;

    const post = (body) => ({ method: "POST", body });
    for (const [route, more] of [["/cronologia.js"], ["/api/export/json"], ["/api/export/ics"], ["/api/relatorio"], ["/api/relatorio.pdf"], ["/api/folha-medica"], ["/api/anexos?chave=x"], ["/api/acesso"], ["/api/etiqueta/toque", post("{}")], ["/api/import", post("{}")], ["/api/chat", post("{}")], ["/api/extract", post("{}")], ["/api/acesso", post('{"todos":true}')]]) {
      const r = await grab(route, "u-tablet", more);
      assert.deepEqual([r.status, await r.json()], [403, NO], route);
    }
    const r = await grab("/", "u-tablet");
    const t = await r.text();
    assert.deepEqual([r.status, t.includes(NO.error), t.includes("cronologia.js")], [403, true, false]);
    await assert.rejects(() => screen("u-tablet"), "a ligação é recusada");
    for (const who of ["u-davi", "u-beto"]) assert.equal((await grab("/api/export/json", who)).status, 200, who);

    const davi = await screen("u-davi");
    const n = h.count;
    await davi.call("calendar/event/create", { entity_id: HOME, event: { summary: "Trocar a senha do portão", start: day(0), end: day(1), description: "#rotina\nQuem faz: Davi" } });
    await h.wait((x) => h.count > n && x.routines.some((y) => y.summary === "Trocar a senha do portão"), "o Beto vê a rotina nova", 20000);
    assert.equal(heard.length, before, "o tablet não ouve mais nada");
  });

  it("os endereços com chave dos outros apps continuam, e eles sabem quem abre", async () => {
    const davi = await screen("u-davi");
    await davi.call("cronologia/prefs/set_app", { prefs: { correria_on: true } });
    const file = path.join(stack.dirs.share, "cronologia", "correria.json");
    await waitFor(() => fs.existsSync(file), { what: "correria.json" });
    const { chave: key } = JSON.parse(fs.readFileSync(file, "utf8"));
    const r = await grab("/api/integracao/ferramentas", "u-tablet", { headers: { authorization: `Bearer ${key}` } });
    assert.equal(r.status, 200);
    assert.deepEqual(JSON.parse(fs.readFileSync(path.join(stack.dirs.share, "cronologia", "acesso.json"), "utf8")), { versao: 1, todos: false, quem: ["u-ana", "u-beto", "u-davi"].map(brand).sort() });
  });

  it("as contas, os avisos e o cofrinho do GerencIA, a folha do MemorIA, o que sai no OdisseIA e os caminhos: só para quem abre cada um", async () => {
    const [davi, beto] = [await screen("u-davi"), await screen("u-beto")];
    const [hd, hb] = [await stack.home(davi), await stack.home(beto)];
    const has = (x) => x.gerencia.ligado && x.gerencia.contas.length === 1 && x.odisseia.saem.length === 1 && x.todos.app && x.todos.app.tela && x.score.mesada_agora[0].saldo === 50;
    for (const h of [hd, hb]) await h.wait(has, "tudo, com os outros apps abertos para a casa toda", 20000);
    assert.equal((await beto.call("cronologia/memoria/agora", {})).trechos.length, 1);

    // quem administra os outros apps fecha para o Beto lá; a tela aberta dele aqui acompanha, sem nada mudar na agenda
    for (const app of ["gerencia", "memoria", "odisseia", "resolvia"]) noShare(`${app}/acesso.json`, { versao: 1, todos: false, quem: [brand("u-davi")] });
    const x = await hb.wait((y) => y.gerencia.fechado, "o Beto sem o GerencIA");
    assert.deepEqual([x.gerencia.contas, x.gerencia.avisos, x.gerencia.cofrinhos, x.odisseia.saem, x.odisseia.painel, x.todos.app.tela], [[], undefined, undefined, [], null, null]);
    assert.deepEqual(x.score.mesada_agora.map((m) => Object.keys(m)), [["nome", "valor"]]);
    assert.ok(x.todos.lists.length && x.routines.length, "as tarefas e as rotinas da casa ficam");
    assert.ok(!/Mensalidade do judô|Investimento|A casa da colina/.test(JSON.stringify(x)));
    assert.ok(has(hd.latest), "o Davi segue vendo tudo");

    assert.deepEqual(await beto.call("cronologia/memoria/agora", {}), { ligado: true, encontrado: true, fechado: true, erro: null, trechos: [] });
    assert.deepEqual(await beto.call("cronologia/folhas/get", { lista: true }), { tem: true, abre: null, erro: "", fechado: true });
    assert.equal((await davi.call("cronologia/folhas/get", { lista: true })).folhas.length, 1);
    for (const [kind, data] of [["pagar", { conta: "c1" }], ["desfazer", { conta: "c1" }], ["nova", { conta: { descricao: "Água", valor: 80, vencimento: day(5) } }]]) {
      await assert.rejects(() => beto.call(`cronologia/contas/${kind}`, data), { code: "gerencia_off", message: "O GerencIA não está liberado para você." }, kind);
    }
    assert.deepEqual(paidItems, []);
    await davi.call("cronologia/contas/pagar", { conta: "c1" });
    assert.deepEqual(paidItems, ["/api/integracao/pagar"]);

    // de volta para a casa toda, volta para a tela dele
    for (const app of ["gerencia", "odisseia", "resolvia"]) noShare(`${app}/acesso.json`, { versao: 1, todos: true, quem: [] });
    await hb.wait(has, "o Beto de novo com tudo");
  });

  it("com o Home Assistant fora do ar, quem já podia segue entrando; a escolha fica fora do Exportar", async () => {
    assert.ok(!(await (await grab("/api/export/json", "u-davi")).text()).includes("u-beto"));
    await stack.derrubarHa();
    for (const who of ["u-davi", "u-beto"]) assert.equal((await grab("/", who)).status, 200, who);
    assert.equal((await grab("/", "u-tablet")).status, 403);
    assert.ok(await screen("u-beto"));
  });
});
