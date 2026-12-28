// O que vai para a tela de cada pessoa (services/por-pessoa.js) e o evento pelo id das ferramentas (/evento/<id>, o eventoDoId do events.js). Tudo
// inventado.
import "./_lit.mjs";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { tmpDir } from "./helpers.mjs";
import { marca } from "../rootfs/app/shared/acesso.js";
import { naoAbre, paraQuem } from "../rootfs/app/services/por-pessoa.js";
import { eventoDoId } from "../frontend/src/core/events.js";

const IX = Object.freeze({
  meds: [{ key: "calendar.casa|m1|2026-12-27" }],
  bills: [{ summary: "Conta do calendário", value: 90 }],
  folhas: { "calendar.casa|r1": { id: "f1", titulo: "Limpar o filtro" } },
  gerencia: { ligado: true, versao: "1.222.0", painel: "/app/a1b2c3d4_gerencia", contas: [{ id: "c1", valor: 120 }], avisos: [{ id: "a1" }], categorias: ["Casa"], cofrinhos: [{ nome: "Davi", saldo: 50 }] },
  odisseia: { ligado: true, encontrado: true, versao: "0.90.0", painel: "/app/a1b2c3d4_odisseia", saem: [{ id: "s1", titulo: "A casa da colina" }] },
  todos: { lists: [{ id: "todo.casa" }], items: [{ key: "todo.casa:1" }], app: { versao: "2.196.0", tela: "/api/hassio_ingress/resolvia00", equipamentos: [{ id: "g1" }] } },
  score: { enabled: true, rows: [{ name: "Davi", points: 12 }], mesada_agora: [{ nome: "Davi", valor: 6, saldo: 50, quer: "Bola", custa: 80, falta: 30 }, { nome: "Ana", valor: 0 }] },
});

describe("o índice do Agora, para cada pessoa", () => {
  it("quem abre os outros apps recebe o mesmo índice da casa", () => {
    assert.equal(paraQuem(IX, []), IX);
  });

  it("sem o GerencIA: nem as contas, nem os avisos, nem o cofrinho; o que é daqui fica, e o da casa não muda", () => {
    const antes = JSON.stringify(IX);
    const x = paraQuem(IX, ["gerencia"]);
    assert.deepEqual(x.gerencia, { ligado: false, fechado: true, contas: [], categorias: [], erro: null, versao: null, at: null });
    assert.deepEqual(x.score, { ...IX.score, mesada_agora: [{ nome: "Davi", valor: 6 }, { nome: "Ana", valor: 0 }] });
    for (const k of ["meds", "bills", "folhas", "odisseia", "todos"]) assert.equal(x[k], IX[k], k);
    assert.equal(JSON.stringify(IX), antes);
  });

  it("sem o OdisseIA, nada do que sai; sem o ResolvIA, as tarefas ficam e o caminho para lá, não", () => {
    const x = paraQuem(IX, ["odisseia", "resolvia"]);
    assert.deepEqual(x.odisseia, { ligado: true, encontrado: true, versao: "0.90.0", painel: null, fechado: true, saem: [] });
    assert.deepEqual(x.todos, { ...IX.todos, app: { ...IX.todos.app, tela: null } });
    assert.equal(x.gerencia, IX.gerencia);
  });

  it("com a integração desligada, ou sem o app, não há o que tirar", () => {
    const off = { gerencia: { ligado: false, desligado: true, contas: [] }, odisseia: { ligado: false, saem: [] }, todos: { lists: [], items: [], app: null } };
    assert.deepEqual(paraQuem(off, ["gerencia", "odisseia", "resolvia"]), off);
    assert.deepEqual(paraQuem({}, ["gerencia", "odisseia", "resolvia"]), {});
  });

  it("naoAbre: os que não a deixam entrar; um app de antes, sem o arquivo, deixa", () => {
    const share = tmpDir("cronologia-share-");
    const fecha = (app, quem) => (fs.mkdirSync(path.join(share, app)), fs.writeFileSync(path.join(share, app, "acesso.json"), JSON.stringify({ versao: 1, todos: false, quem: quem.map(marca) })));
    fecha("gerencia", ["u-ana"]);
    fecha("resolvia", ["u-ana", "u-beto"]);
    assert.deepEqual([naoAbre(share, "u-ana"), naoAbre(share, "u-beto"), naoAbre(share, "")], [[], ["gerencia"], ["gerencia", "resolvia"]]);
    fs.rmSync(share, { recursive: true, force: true });
  });
});

describe("o evento pelo id das ferramentas", () => {
  const CASA = "calendar.casa";
  const ev = (uid, start, mais = {}) => ({ uid, summary: "Dentista", start, end: start, ...mais });
  /** Um calendário de mentira: lidos guarda cada período pedido. */
  const api = (eventos, trocado = {}) => ({
    lidos: [],
    async eventoAtual(cal, uid) {
      return { entity_id: cal, uid, recurrence_id: null, ...trocado };
    },
    async listEvents(cal, de, ate) {
      this.lidos.push([cal, de.slice(0, 10), ate.slice(0, 10)]);
      return { events: eventos.filter((e) => e.start.slice(0, 10) >= de.slice(0, 10) && e.start.slice(0, 10) < ate.slice(0, 10)) };
    },
  });
  const acha = async (a, id) => {
    const e = await eventoDoId(a, id, new Date(2026, 11, 27));
    return e && [e.cal, e.uid || e.summary, e.raw.start];
  };

  it("o compromisso, no dia dele: um pedido só", async () => {
    const a = api([ev("u1", "2026-12-30T15:00:00-03:00"), ev("u2", "2026-12-30T16:00:00-03:00")]);
    assert.deepEqual(await acha(a, `${CASA}|u2|2026-12-30T16:00:00-03:00`), [CASA, "u2", "2026-12-30T16:00:00-03:00"]);
    assert.deepEqual(a.lidos, [[CASA, "2026-12-29", "2027-01-01"]]);
  });

  it("a vez certa da série, no jeito do calendário local e no do Google", async () => {
    for (const vez of ["20261230T080000", "serie9_20261230T110000Z", "20261230", "serie9_20261230"]) {
      const a = api([["2026-12-29", "antes"], ["2026-12-30", vez], ["2026-12-31", "depois"]].map(([d, rid]) => ev("serie", `${d}T08:00:00-03:00`, { recurrence_id: rid })));
      assert.deepEqual(await acha(a, `${CASA}|serie|${vez}`), [CASA, "serie", "2026-12-30T08:00:00-03:00"], vez);
      assert.equal(a.lidos.length, 1, vez);
    }
  });

  it("mudou de hora, de dia, de calendário ou de uid: o mesmo, onde está agora", async () => {
    const a = api([ev("u1", "2026-12-30T17:00:00-03:00")]);
    assert.deepEqual(await acha(a, `${CASA}|u1|2026-12-30T15:00:00-03:00`), [CASA, "u1", "2026-12-30T17:00:00-03:00"]);
    const b = api([ev("u1", "2027-03-02"), ev("u1", "2027-02-01")]);
    assert.deepEqual(await acha(b, `${CASA}|u1|2026-12-30`), [CASA, "u1", "2027-02-01"], "o mais perto");
    assert.equal(b.lidos.length, 2);
    const c = api([ev("novo", "2026-12-30")], { entity_id: "calendar.familia", uid: "novo" });
    assert.deepEqual(await acha(c, `${CASA}|velho|2026-12-30`), ["calendar.familia", "novo", "2026-12-30"]);
  });

  it("um calendário sem uid (o id leva o nome, também com a barra)", async () => {
    const a = api([{ summary: "Pão | leite", start: "2026-12-28", end: "2026-12-29" }]);
    assert.deepEqual(await acha(a, `${CASA}|Pão | leite|2026-12-28`), [CASA, "Pão | leite", "2026-12-28"]);
    assert.deepEqual(await acha(a, `${CASA}|Pão | leite|sem data`), [CASA, "Pão | leite", "2026-12-28"], "sem a data no id, perto de hoje");
  });

  it("não está mais lá, ou não é um id: nada", async () => {
    assert.equal(await acha(api([ev("u1", "2026-12-30")]), `${CASA}|u9|2026-12-30`), null);
    for (const id of ["", "calendar.casa", "calendar.casa|2026-12-30", "|u1|2026-12-30"]) {
      const a = api([]);
      assert.equal(await acha(a, id), null, id);
      assert.equal(a.lidos.length, 0);
    }
  });
});
