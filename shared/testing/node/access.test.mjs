// Quem abre este app (o shared/access.js e este teste, iguais nos três apps em Node; os casos são os do test_access.py dos cinco em
// Python): quem pode, a escolha de quem administra, o Home Assistant fora do ar, as telas abertas, o nome no menu e o que os outros
// apps leem. Casa inventada; o Home Assistant é de mentira.
import { beforeEach, describe, it } from "node:test";
import assert from "node:assert/strict";
import { EventEmitter } from "node:events";
import fs from "./_source.mjs";
import os from "node:os";
import path from "node:path";
import { Readable } from "node:stream";

const A = await import(new URL("../rootfs/app/shared/access.js", import.meta.url));

const LOGINS = () => [
  { id: "u-ana", name: "ana", is_owner: true, is_active: true, group_ids: [] },
  { id: "u-beto", name: "beto", is_active: true, group_ids: ["system-users"] },
  { id: "u-carla", username: "carla", is_active: true, group_ids: ["system-admin"] },
  { id: "u-tablet", name: "Tablet da sala", is_active: true },
  { id: "u-velho", name: "Antigo", is_active: false, group_ids: ["system-admin"] },
  { id: "u-ha", name: "Supervisor", is_active: true, system_generated: true, group_ids: ["system-admin"] },
];
const PEOPLE_LIST = { storage: [{ id: "ana", name: "Ana", user_id: "u-ana" }, { id: "davi", name: "Davi" }], config: [{ name: "Beto", user_id: "u-beto" }] };

let dir, share, logins, panels, requests, outside;
beforeEach(() => {
  dir = fs.mkdtempSync(path.join(os.tmpdir(), "acesso-"));
  share = path.join(dir, "share");
  logins = LOGINS();
  panels = { a1b2_app: { require_admin: false } };
  requests = [];
  outside = false;
});
const ws = async (c) => {
  requests.push(c);
  if (outside) throw new Error("fora do ar");
  if (c.type === "frontend/update_panel") panels[c.url_path].require_admin = !!c.require_admin;
  return { "config/auth/list": logins, "person/list": PEOPLE_LIST, get_panels: panels }[c.type];
};
const access = (more = {}) => new A.Access({ nome: "App", dados: dir, share, app: "app", ws, todos: false, maquina: "a1b2-app", ...more });
const wasPublished = () => JSON.parse(fs.readFileSync(path.join(share, "app", "acesso.json"), "utf8"));
const theyCan = async (a, who) => Promise.all(who.map((x) => a.pode(x)));
const refusal = (fn, status, message) => assert.rejects(fn, (e) => (assert.deepEqual([e.status, e.message], [status, message ?? e.message]), true));

describe("Quem pode", () => {
  it("num app fechado, só quem administra", async () => {
    const who = ["u-ana", "u-carla", "u-beto", "u-tablet", "u-velho", "u-outro", ""];
    assert.deepEqual(await theyCan(access(), who), [true, true, false, false, false, false, false]);
    assert.equal(requests.filter((c) => c.type === "config/auth/list").length, 1, "os pedidos que chegam juntos esperam a mesma resposta");
  });

  it("num app de todos, qualquer um, sem perguntar nada ao Home Assistant", async () => {
    assert.deepEqual(await theyCan(access({ todos: true }), ["u-ana", "u-beto", "", undefined]), [true, true, true, true]);
    assert.deepEqual(requests, []);
  });

  it("a prévia e os testes, sem login", async () => assert.equal(await access({ dev: true }).pode(""), true));

  it("quem passou a administrar agora há pouco", async () => {
    const a = access();
    assert.equal(await a.pode("u-beto"), false);
    logins[1].group_ids = ["system-admin"];
    assert.equal(await a.pode("u-beto"), false, "a lista tem poucos segundos");
    a._em -= A.AGAIN + 1;
    assert.equal(await a.pode("u-beto"), true);
  });

  it("quem acabou de ser cadastrado entra logo", async () => {
    const a = access();
    assert.equal(await a.pode("u-beto"), false);
    logins.push({ id: "u-davi", name: "Davi", is_active: true, group_ids: ["system-admin"] });
    a._em -= A.NEWCOMER + 1;
    assert.equal(await a.pode("u-beto"), false, "de quem já está na lista, ela vale mais");
    assert.ok(!(await a.logins()).some((u) => u.id === "u-davi"));
    assert.equal(await a.pode("u-davi"), true, "um login que a lista não tem: lida de novo na hora");
  });

  it("com o Home Assistant fora do ar, quem administra e quem foi escolhido seguem entrando", async () => {
    await access().mudar("u-ana", { quem: ["u-beto"] });
    outside = true;
    const a = access();
    assert.deepEqual(await theyCan(a, ["u-ana", "u-beto", "u-tablet"]), [true, true, null]);
    await refusal(() => a.estado("u-ana"), 503, A.DONT_KNOW);
    await refusal(() => a.estado("u-tablet"), 503, A.DONT_KNOW);
  });

  it("cada pedido da tela; o próprio aparelho, sem passar pelo Ingress, não tem login", async () => {
    const a = access();
    const no = { status: 403, frase: A.CANNOT };
    assert.deepEqual([await a.barra("u-ana", A.INGRESS), await a.barra("u-beto", A.INGRESS), await a.barra("", `::ffff:${A.INGRESS}`)], [null, no, no]);
    assert.equal(await a.barra("", "127.0.0.1"), null);
    outside = true;
    assert.deepEqual(await access().barra("u-tablet", A.INGRESS), { status: 503, frase: A.DONT_KNOW });
  });

  it("um arquivo estragado vale como nenhum", async () => {
    for (const t of ["{", "[]", '{"todos": 3, "quem": "x"}']) {
      fs.writeFileSync(path.join(dir, "acesso.json"), t);
      assert.deepEqual(await theyCan(access(), ["u-ana", "u-beto"]), [true, false], t);
    }
  });
});

describe("A escolha", () => {
  it("o que a tela mostra", async () => {
    const a = access();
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
    outside = true;
    assert.deepEqual(await access({ dev: true }).estado(""), { administra: true, todos: true, logins: [] });
  });

  it("mudar, e a escolha de antes volta com o Só alguns", async () => {
    const a = access();
    const e = await a.mudar("u-ana", { quem: ["u-beto", "u-beto"] });
    assert.deepEqual(e.logins.filter((u) => u.pode).map((u) => u.id), ["u-ana", "u-beto", "u-carla"]);
    assert.deepEqual(await theyCan(a, ["u-beto", "u-tablet"]), [true, false]);
    assert.deepEqual(await theyCan(access(), ["u-beto", "u-tablet"]), [true, false], "guardado");
    await a.mudar("u-ana", { todos: true });
    assert.equal(await access().pode("u-tablet"), true);
    assert.deepEqual(access().quem, ["u-beto"]);
  });

  it("as recusas", async () => {
    const a = access();
    for (const [who, body, status] of [["u-beto", { todos: true }, 403], ["u-ana", { todos: "sim" }, 400], ["u-ana", { quem: ["u-outro"] }, 400], ["u-ana", { quem: "u-beto" }, 400], ["u-ana", { quem: [3] }, 400]])
      await refusal(() => a.mudar(who, body), status);
    assert.equal((await a.mudar("u-ana", null)).todos, false);
    assert.deepEqual(a.quem, []);
  });

  it("um login que saiu da casa sai da escolha", async () => {
    await access().mudar("u-ana", { quem: ["u-beto"] });
    logins.splice(1, 1);
    const a = access();
    assert.equal((await a.mudar("u-ana", { quem: ["u-beto", "u-tablet"] })).logins.at(-1).pode, true);
    assert.deepEqual(a.quem, ["u-tablet"]);
  });

  it("pelo endereço da tela", async () => {
    const a = access();
    const goes = async (method, login, body = "") => {
      let r = null;
      await a.rota(Object.assign(Readable.from([Buffer.from(body)]), { method }), "res", login, (res, status, d) => (r = [status, d]));
      return r;
    };
    assert.equal((await goes("GET", "u-ana"))[1].administra, true);
    assert.equal((await goes("POST", "u-ana", '{"todos": true}'))[1].todos, true);
    assert.deepEqual(await goes("POST", "u-ana", "{"), [400, { error: "Escolha entre os logins da casa." }]);
    assert.deepEqual(await goes("POST", "u-beto", "{}"), [403, { error: A.SO }]);
    assert.deepEqual(await goes("PUT", "u-ana"), [405, { error: "Use GET ou POST." }]);
    a.estado = async () => Promise.reject(new TypeError("quebrou"));
    await assert.rejects(() => goes("GET", "u-ana"), TypeError);
  });
});

describe("Na tela", () => {
  const request = async (a, login, method, url) => {
    const r = { jogou: false };
    const res = { writeHead: (status, h) => Object.assign(r, { status, h }), end: (body) => (r.corpo = body) };
    await a.entrar({ method, url, socket: { remoteAddress: A.INGRESS }, resume: () => (r.jogou = true) }, res, login, { "X-De": "app" }, () => (r.entrou = true));
    return r;
  };

  it("quem não pode recebe a página com o aviso ou a recusa, e nenhum dado", async () => {
    const a = access();
    assert.deepEqual(await request(a, "u-ana", "GET", "/"), { jogou: false, entrou: true });
    const page = await request(a, "u-beto", "GET", "/?x=1");
    assert.deepEqual([page.status, page.h["Content-Type"], page.h["X-De"], page.entrou], [403, "text/html; charset=utf-8", "app", undefined]);
    assert.match(page.corpo, /<h1>App<\/h1><p>Este módulo não está liberado para você\.<\/p>/);
    assert.equal(page.h["Content-Length"], Buffer.byteLength(page.corpo));
    assert.equal((await request(a, "u-beto", "HEAD", "/index.html")).corpo, undefined);
    const api = await request(a, "u-beto", "POST", "/api/import");
    assert.deepEqual([api.status, JSON.parse(api.corpo), api.jogou], [403, { error: A.CANNOT, codigo: "sem_acesso" }, true]);
  });

  it("a página de quem não pode", () => {
    const t = A.page("App <b>");
    assert.ok(t.includes(A.CANNOT) && t.includes("nas Opções do módulo") && !t.includes("<b>"));
    assert.ok(!A.page("App", A.DONT_KNOW).includes("nas Opções do módulo"));
  });

  const screen = (a, login) => {
    const socket = Object.assign(new EventEmitter(), { remoteAddress: A.INGRESS, destroy: () => (socket.caiu = true), end: (t) => (socket.disse = t) });
    const ws = Object.assign(new EventEmitter(), { avisos: [], send: (t) => ws.avisos.push(JSON.parse(t)), close: () => ws.emit("close") });
    return a.ligar(socket, login, () => (login === "u-carla" ? null : ws)).then(() => ({ socket, ws }));
  };

  it("a ligação de quem não pode nem abre; a de quem perde o acesso fecha na hora, e a dos outros fica", async () => {
    const a = access();
    const beto = await screen(a, "u-beto");
    assert.match(beto.socket.disse, /^HTTP\/1\.1 403 /);
    beto.socket.emit("error", new Error("caiu"));
    assert.equal(beto.socket.caiu, true, "um erro antes de abrir não derruba o app");
    await screen(a, "u-carla"); // o aperto de mão que não deu certo
    assert.equal(a.ligacoes.size, 0);
    await a.mudar("u-ana", { quem: ["u-beto", "u-tablet"] });
    const [ana, b, t] = [await screen(a, "u-ana"), await screen(a, "u-beto"), await screen(a, "u-tablet")];
    assert.equal(a.ligacoes.size, 3);
    await a.mudar("u-ana", { quem: ["u-tablet"] });
    assert.deepEqual([ana.ws.avisos, b.ws.avisos, t.ws.avisos], [[], [{ type: "sem_acesso" }], []]);
    assert.equal(a.ligacoes.size, 2);
    outside = true;
    a._lista = null;
    await a.conferir(0);
    assert.equal(a.ligacoes.size, 2, "sem o Home Assistant para dizer, ninguém cai");
  });

  it("quem deixou de administrar cai na conferida", async () => {
    const a = access();
    logins[1].group_ids = ["system-admin"];
    const { ws: b } = await screen(a, "u-beto");
    logins[1].group_ids = [];
    await a.conferir(0);
    assert.deepEqual(b.avisos, [{ type: "sem_acesso" }]);
  });
});

describe("Fora daqui", () => {
  it("os outros apps leem quem abre: só o começo do sha256 de cada login", async () => {
    assert.equal(A.opens(share, "app", "u-beto"), true, "um app de antes: sim");
    const a = access();
    await a.mudar("u-ana", { quem: ["u-beto"] });
    assert.ok(!JSON.stringify(wasPublished()).includes("u-beto"));
    assert.equal(A.brand("u-beto"), "f6e7b5564875054e", "a mesma dos apps em Python");
    assert.deepEqual(["u-ana", "u-beto", "u-carla", "u-tablet", "", undefined].map((x) => A.opens(share, "app", x)), [true, true, true, false, false, false]);
    await a.mudar("u-ana", { todos: true });
    assert.deepEqual(wasPublished(), { versao: 1, todos: true, quem: [] });
    assert.equal(A.opens(share, "app", "u-tablet"), true);
  });

  it("o nome no menu: só para quem administra, enquanto ninguém mais abre", async () => {
    const a = access();
    await a.conferir();
    assert.equal(panels.a1b2_app.require_admin, true);
    await a.mudar("u-ana", { quem: ["u-beto"] });
    assert.equal(panels.a1b2_app.require_admin, false);
    await a.mudar("u-ana", { quem: ["u-carla"] });
    assert.equal(panels.a1b2_app.require_admin, true, "quem administra não conta");
    const n = requests.length;
    await a.conferir();
    assert.equal(requests.length, n, "só de tempos em tempos");
  });

  it("num app de todos em que ninguém mexeu, o menu fica como está no Home Assistant", async () => {
    panels.a1b2_app.require_admin = true;
    const a = access({ todos: true });
    await a.conferir();
    assert.equal(panels.a1b2_app.require_admin, true);
    assert.equal(wasPublished().todos, true);
    await a.mudar("u-ana", { todos: true });
    assert.equal(panels.a1b2_app.require_admin, false);
  });

  it("sem o painel, num Home Assistant de antes e fora dele", async () => {
    panels = {};
    await access().conferir();
    await access({ ws: async () => Promise.reject(new Error("comando desconhecido")) }).painel();
    await access({ maquina: "localhost" }).painel();
    assert.ok(!requests.some((c) => c.type === "frontend/update_panel"));
  });

  it("sem a pasta share, segue", () => {
    fs.writeFileSync(share, "");
    access().publish();
    assert.equal(fs.readFileSync(share, "utf8"), "");
  });

  it("a proteção do app deixa ler o dos outros: o Home Assistant barra o que não está no apparmor.txt", () => {
    const profile = fs.readFileSync(new URL("../apparmor.txt", import.meta.url), "utf8");
    assert.match(profile, /\/share\/\*\/\{acesso,integracao\}\.json r,/);
  });
});
