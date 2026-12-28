// Quem abre este app (o shared/acesso.js e este teste, iguais nos três apps em Node; os casos são os do test_acesso.py dos cinco em
// Python): quem pode, a escolha de quem administra, o Home Assistant fora do ar, as telas abertas, o nome no menu e o que os outros
// apps leem. Casa inventada; o Home Assistant é de mentira.
import { beforeEach, describe, it } from "node:test";
import assert from "node:assert/strict";
import { EventEmitter } from "node:events";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { Readable } from "node:stream";

const app = ["memoria", "resolvia", "cronologia"].find((a) => fs.existsSync(new URL(`../${a}/rootfs/app/server.js`, import.meta.url)));
const A = await import(new URL(`../${app}/rootfs/app/shared/acesso.js`, import.meta.url));

const LOGINS = () => [
  { id: "u-ana", name: "ana", is_owner: true, is_active: true, group_ids: [] },
  { id: "u-beto", name: "beto", is_active: true, group_ids: ["system-users"] },
  { id: "u-carla", username: "carla", is_active: true, group_ids: ["system-admin"] },
  { id: "u-tablet", name: "Tablet da sala", is_active: true },
  { id: "u-velho", name: "Antigo", is_active: false, group_ids: ["system-admin"] },
  { id: "u-ha", name: "Supervisor", is_active: true, system_generated: true, group_ids: ["system-admin"] },
];
const PESSOAS = { storage: [{ id: "ana", name: "Ana", user_id: "u-ana" }, { id: "davi", name: "Davi" }], config: [{ name: "Beto", user_id: "u-beto" }] };

let dir, share, logins, paineis, pedidos, fora;
beforeEach(() => {
  dir = fs.mkdtempSync(path.join(os.tmpdir(), "acesso-"));
  share = path.join(dir, "share");
  logins = LOGINS();
  paineis = { a1b2_app: { require_admin: false } };
  pedidos = [];
  fora = false;
});
const ws = async (c) => {
  pedidos.push(c);
  if (fora) throw new Error("fora do ar");
  if (c.type === "frontend/update_panel") paineis[c.url_path].require_admin = !!c.require_admin;
  return { "config/auth/list": logins, "person/list": PESSOAS, get_panels: paineis }[c.type];
};
const acesso = (mais = {}) => new A.Acesso({ nome: "App", dados: dir, share, app: "app", ws, todos: false, maquina: "a1b2-app", ...mais });
const publicado = () => JSON.parse(fs.readFileSync(path.join(share, "app", "acesso.json"), "utf8"));
const podem = async (a, quem) => Promise.all(quem.map((x) => a.pode(x)));
const recusa = (fn, status, message) => assert.rejects(fn, (e) => (assert.deepEqual([e.status, e.message], [status, message ?? e.message]), true));

describe("Quem pode", () => {
  it("num app fechado, só quem administra", async () => {
    const quem = ["u-ana", "u-carla", "u-beto", "u-tablet", "u-velho", "u-outro", ""];
    assert.deepEqual(await podem(acesso(), quem), [true, true, false, false, false, false, false]);
    assert.equal(pedidos.filter((c) => c.type === "config/auth/list").length, 1, "os pedidos que chegam juntos esperam a mesma resposta");
  });

  it("num app de todos, qualquer um, sem perguntar nada ao Home Assistant", async () => {
    assert.deepEqual(await podem(acesso({ todos: true }), ["u-ana", "u-beto", "", undefined]), [true, true, true, true]);
    assert.deepEqual(pedidos, []);
  });

  it("a prévia e os testes, sem login", async () => assert.equal(await acesso({ dev: true }).pode(""), true));

  it("quem passou a administrar agora há pouco", async () => {
    const a = acesso();
    assert.equal(await a.pode("u-beto"), false);
    logins[1].group_ids = ["system-admin"];
    assert.equal(await a.pode("u-beto"), false, "a lista tem poucos segundos");
    a._em -= A.DE_NOVO + 1;
    assert.equal(await a.pode("u-beto"), true);
  });

  it("quem acabou de ser cadastrado entra logo", async () => {
    const a = acesso();
    assert.equal(await a.pode("u-beto"), false);
    logins.push({ id: "u-davi", name: "Davi", is_active: true, group_ids: ["system-admin"] });
    a._em -= A.NOVATO + 1;
    assert.equal(await a.pode("u-beto"), false, "de quem já está na lista, ela vale mais");
    assert.ok(!(await a.logins()).some((u) => u.id === "u-davi"));
    assert.equal(await a.pode("u-davi"), true, "um login que a lista não tem: lida de novo na hora");
  });

  it("com o Home Assistant fora do ar, quem administra e quem foi escolhido seguem entrando", async () => {
    await acesso().mudar("u-ana", { quem: ["u-beto"] });
    fora = true;
    const a = acesso();
    assert.deepEqual(await podem(a, ["u-ana", "u-beto", "u-tablet"]), [true, true, null]);
    await recusa(() => a.estado("u-ana"), 503, A.NAO_SEI);
    await recusa(() => a.estado("u-tablet"), 503, A.NAO_SEI);
  });

  it("cada pedido da tela; o próprio aparelho, sem passar pelo Ingress, não tem login", async () => {
    const a = acesso();
    const nao = { status: 403, frase: A.NAO_PODE };
    assert.deepEqual([await a.barra("u-ana", A.INGRESS), await a.barra("u-beto", A.INGRESS), await a.barra("", `::ffff:${A.INGRESS}`)], [null, nao, nao]);
    assert.equal(await a.barra("", "127.0.0.1"), null);
    fora = true;
    assert.deepEqual(await acesso().barra("u-tablet", A.INGRESS), { status: 503, frase: A.NAO_SEI });
  });

  it("um arquivo estragado vale como nenhum", async () => {
    for (const t of ["{", "[]", '{"todos": 3, "quem": "x"}']) {
      fs.writeFileSync(path.join(dir, "acesso.json"), t);
      assert.deepEqual(await podem(acesso(), ["u-ana", "u-beto"]), [true, false], t);
    }
  });
});

describe("A escolha", () => {
  it("o que a tela mostra", async () => {
    const a = acesso();
    assert.deepEqual(await a.estado("u-beto"), { administra: false });
    assert.deepEqual(await a.estado("u-ana"), {
      administra: true,
      todos: false,
      logins: [
        { id: "u-ana", nome: "Ana", admin: true, pode: true },
        { id: "u-beto", nome: "Beto", admin: false, pode: false },
        { id: "u-carla", nome: "carla", admin: true, pode: true },
        { id: "u-tablet", nome: "Tablet da sala", admin: false, pode: false },
      ],
    });
    fora = true;
    assert.deepEqual(await acesso({ dev: true }).estado(""), { administra: true, todos: true, logins: [] });
  });

  it("mudar, e a escolha de antes volta com o Só alguns", async () => {
    const a = acesso();
    const e = await a.mudar("u-ana", { quem: ["u-beto", "u-beto"] });
    assert.deepEqual(e.logins.filter((u) => u.pode).map((u) => u.id), ["u-ana", "u-beto", "u-carla"]);
    assert.deepEqual(await podem(a, ["u-beto", "u-tablet"]), [true, false]);
    assert.deepEqual(await podem(acesso(), ["u-beto", "u-tablet"]), [true, false], "guardado");
    await a.mudar("u-ana", { todos: true });
    assert.equal(await acesso().pode("u-tablet"), true);
    assert.deepEqual(acesso().quem, ["u-beto"]);
  });

  it("as recusas", async () => {
    const a = acesso();
    for (const [quem, corpo, status] of [["u-beto", { todos: true }, 403], ["u-ana", { todos: "sim" }, 400], ["u-ana", { quem: ["u-outro"] }, 400], ["u-ana", { quem: "u-beto" }, 400], ["u-ana", { quem: [3] }, 400]])
      await recusa(() => a.mudar(quem, corpo), status);
    assert.equal((await a.mudar("u-ana", null)).todos, false);
    assert.deepEqual(a.quem, []);
  });

  it("um login que saiu da casa sai da escolha", async () => {
    await acesso().mudar("u-ana", { quem: ["u-beto"] });
    logins.splice(1, 1);
    const a = acesso();
    assert.equal((await a.mudar("u-ana", { quem: ["u-beto", "u-tablet"] })).logins.at(-1).pode, true);
    assert.deepEqual(a.quem, ["u-tablet"]);
  });

  it("pelo endereço da tela", async () => {
    const a = acesso();
    const vai = async (method, login, corpo = "") => {
      let r = null;
      await a.rota(Object.assign(Readable.from([Buffer.from(corpo)]), { method }), "res", login, (res, status, d) => (r = [status, d]));
      return r;
    };
    assert.equal((await vai("GET", "u-ana"))[1].administra, true);
    assert.equal((await vai("POST", "u-ana", '{"todos": true}'))[1].todos, true);
    assert.deepEqual(await vai("POST", "u-ana", "{"), [400, { error: "Escolha entre os logins da casa." }]);
    assert.deepEqual(await vai("POST", "u-beto", "{}"), [403, { error: A.SO }]);
    assert.deepEqual(await vai("PUT", "u-ana"), [405, { error: "Use GET ou POST." }]);
    a.estado = async () => Promise.reject(new TypeError("quebrou"));
    await assert.rejects(() => vai("GET", "u-ana"), TypeError);
  });
});

describe("Na tela", () => {
  const pedido = async (a, login, method, url) => {
    const r = { jogou: false };
    const res = { writeHead: (status, h) => Object.assign(r, { status, h }), end: (corpo) => (r.corpo = corpo) };
    await a.entrar({ method, url, socket: { remoteAddress: A.INGRESS }, resume: () => (r.jogou = true) }, res, login, { "X-De": "app" }, () => (r.entrou = true));
    return r;
  };

  it("quem não pode recebe a página com o aviso ou a recusa, e nenhum dado", async () => {
    const a = acesso();
    assert.deepEqual(await pedido(a, "u-ana", "GET", "/"), { jogou: false, entrou: true });
    const pagina = await pedido(a, "u-beto", "GET", "/?x=1");
    assert.deepEqual([pagina.status, pagina.h["Content-Type"], pagina.h["X-De"], pagina.entrou], [403, "text/html; charset=utf-8", "app", undefined]);
    assert.match(pagina.corpo, /<h1>App<\/h1><p>Este app não está liberado para você\.<\/p>/);
    assert.equal(pagina.h["Content-Length"], Buffer.byteLength(pagina.corpo));
    assert.equal((await pedido(a, "u-beto", "HEAD", "/index.html")).corpo, undefined);
    const api = await pedido(a, "u-beto", "POST", "/api/import");
    assert.deepEqual([api.status, JSON.parse(api.corpo), api.jogou], [403, { error: A.NAO_PODE, codigo: "sem_acesso" }, true]);
  });

  it("a página de quem não pode", () => {
    const t = A.pagina("App <b>");
    assert.ok(t.includes(A.NAO_PODE) && t.includes("nas Opções do app") && !t.includes("<b>"));
    assert.ok(!A.pagina("App", A.NAO_SEI).includes("nas Opções do app"));
  });

  const tela = (a, login) => {
    const socket = Object.assign(new EventEmitter(), { remoteAddress: A.INGRESS, destroy: () => (socket.caiu = true), end: (t) => (socket.disse = t) });
    const ws = Object.assign(new EventEmitter(), { avisos: [], send: (t) => ws.avisos.push(JSON.parse(t)), close: () => ws.emit("close") });
    return a.ligar(socket, login, () => (login === "u-carla" ? null : ws)).then(() => ({ socket, ws }));
  };

  it("a ligação de quem não pode nem abre; a de quem perde o acesso fecha na hora, e a dos outros fica", async () => {
    const a = acesso();
    const beto = await tela(a, "u-beto");
    assert.match(beto.socket.disse, /^HTTP\/1\.1 403 /);
    beto.socket.emit("error", new Error("caiu"));
    assert.equal(beto.socket.caiu, true, "um erro antes de abrir não derruba o app");
    await tela(a, "u-carla"); // o aperto de mão que não deu certo
    assert.equal(a.ligacoes.size, 0);
    await a.mudar("u-ana", { quem: ["u-beto", "u-tablet"] });
    const [ana, b, t] = [await tela(a, "u-ana"), await tela(a, "u-beto"), await tela(a, "u-tablet")];
    assert.equal(a.ligacoes.size, 3);
    await a.mudar("u-ana", { quem: ["u-tablet"] });
    assert.deepEqual([ana.ws.avisos, b.ws.avisos, t.ws.avisos], [[], [{ type: "sem_acesso" }], []]);
    assert.equal(a.ligacoes.size, 2);
    fora = true;
    a._lista = null;
    await a.conferir(0);
    assert.equal(a.ligacoes.size, 2, "sem o Home Assistant para dizer, ninguém cai");
  });

  it("quem deixou de administrar cai na conferida", async () => {
    const a = acesso();
    logins[1].group_ids = ["system-admin"];
    const { ws: b } = await tela(a, "u-beto");
    logins[1].group_ids = [];
    await a.conferir(0);
    assert.deepEqual(b.avisos, [{ type: "sem_acesso" }]);
  });
});

describe("Fora daqui", () => {
  it("os outros apps leem quem abre: só o começo do sha256 de cada login", async () => {
    assert.equal(A.abre(share, "app", "u-beto"), true, "um app de antes: sim");
    const a = acesso();
    await a.mudar("u-ana", { quem: ["u-beto"] });
    assert.ok(!JSON.stringify(publicado()).includes("u-beto"));
    assert.equal(A.marca("u-beto"), "f6e7b5564875054e", "a mesma dos apps em Python");
    assert.deepEqual(["u-ana", "u-beto", "u-carla", "u-tablet", "", undefined].map((x) => A.abre(share, "app", x)), [true, true, true, false, false, false]);
    await a.mudar("u-ana", { todos: true });
    assert.deepEqual(publicado(), { versao: 1, todos: true, quem: [] });
    assert.equal(A.abre(share, "app", "u-tablet"), true);
  });

  it("o nome no menu: só para quem administra, enquanto ninguém mais abre", async () => {
    const a = acesso();
    await a.conferir();
    assert.equal(paineis.a1b2_app.require_admin, true);
    await a.mudar("u-ana", { quem: ["u-beto"] });
    assert.equal(paineis.a1b2_app.require_admin, false);
    await a.mudar("u-ana", { quem: ["u-carla"] });
    assert.equal(paineis.a1b2_app.require_admin, true, "quem administra não conta");
    const n = pedidos.length;
    await a.conferir();
    assert.equal(pedidos.length, n, "só de tempos em tempos");
  });

  it("num app de todos em que ninguém mexeu, o menu fica como está no Home Assistant", async () => {
    paineis.a1b2_app.require_admin = true;
    const a = acesso({ todos: true });
    await a.conferir();
    assert.equal(paineis.a1b2_app.require_admin, true);
    assert.equal(publicado().todos, true);
    await a.mudar("u-ana", { todos: true });
    assert.equal(paineis.a1b2_app.require_admin, false);
  });

  it("sem o painel, num Home Assistant de antes e fora dele", async () => {
    paineis = {};
    await acesso().conferir();
    await acesso({ ws: async () => Promise.reject(new Error("comando desconhecido")) }).painel();
    await acesso({ maquina: "localhost" }).painel();
    assert.ok(!pedidos.some((c) => c.type === "frontend/update_panel"));
  });

  it("sem a pasta share, segue", () => {
    fs.writeFileSync(share, "");
    acesso().publicar();
    assert.equal(fs.readFileSync(share, "utf8"), "");
  });

  it("a proteção do app deixa ler o dos outros: o Home Assistant barra o que não está no apparmor.txt", () => {
    const perfil = fs.readFileSync(new URL(`../${app}/apparmor.txt`, import.meta.url), "utf8");
    assert.match(perfil, /\/share\/\*\/\{acesso,integracao\}\.json r,/);
  });
});
