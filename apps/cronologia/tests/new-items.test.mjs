// O que o + daqui cria vai no `novos` do share/cronologia/correria.json, na ordem do
// Tipo do Adicionar, e o CorrerIA abre a janela de cadastro de cada um (<tela>/?novo=<tipo>&janela=1).
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { NEW_ONES, newFromHere } from "../rootfs/app/services/kinds.js";
import { dialogOf, newFromPath } from "../frontend/src/core/routes.js";

const ITEM_LIST = { id: "todo.casa", name: "Casa", features: 1 | 2 | 4 | 16, unavailable: false };

describe("1.151.0: os novos do correria.json", () => {
  it("o contrato: tipo em [a-z_] (até 20), nome curto (até 30), o ícone, até 12, sem tipo repetido", () => {
    assert.ok(NEW_ONES.length >= 1 && NEW_ONES.length <= 12);
    for (const n of NEW_ONES) {
      assert.deepEqual(Object.keys(n), ["tipo", "nome", "ic"]);
      assert.match(n.tipo, /^[a-z_]{1,20}$/);
      assert.ok(n.nome.length > 0 && n.nome.length <= 30, n.nome);
      assert.match(n.ic, /^[a-z0-9-]+$/);
    }
    assert.equal(new Set(NEW_ONES.map((n) => n.tipo)).size, NEW_ONES.length);
  });

  it("na ordem do Tipo do Adicionar, com os nomes da tela", () => {
    assert.deepEqual(
      newFromHere([ITEM_LIST]).map((n) => `${n.tipo}:${n.nome}`),
      ["evento:Compromisso", "tarefa:Tarefa", "remedio:Remédio", "conta:Conta", "rotina:Rotina", "manutencao:Manutenção", "fora:Dias fora", "pessoa:Família"],
    );
  });

  it("1.209.0: Dias fora e Família sempre; o Demérito só com o placar ligado", () => {
    assert.deepEqual(newFromHere([ITEM_LIST]).slice(-2).map((n) => n.tipo), ["fora", "pessoa"]);
    assert.equal(newFromHere([ITEM_LIST], { recompensas: true }).at(-1).tipo, "demerito");
    assert.equal(newFromHere([ITEM_LIST], { recompensas: true }).at(-1).nome, "Demérito");
    assert.ok(!newFromHere([ITEM_LIST], { recompensas: false }).some((n) => n.tipo === "demerito"));
  });

  it("a Tarefa só com uma lista do Home Assistant que aceita tarefas novas", () => {
    const without = ["evento", "remedio", "conta", "rotina", "manutencao", "fora", "pessoa"];
    assert.deepEqual(newFromHere().map((n) => n.tipo), without, "sem o índice ainda");
    assert.deepEqual(newFromHere([]).map((n) => n.tipo), without, "o ResolvIA desligado: nenhuma lista");
    assert.deepEqual(newFromHere([{ ...ITEM_LIST, features: 16 }]).map((n) => n.tipo), without, "uma lista que não cria");
    assert.deepEqual(newFromHere([{ ...ITEM_LIST, unavailable: true }]).map((n) => n.tipo), without, "uma lista fora do ar");
    assert.deepEqual(newFromHere([null, { ...ITEM_LIST, unavailable: true }, ITEM_LIST]).map((n) => n.tipo)[1], "tarefa", "uma que cria basta");
  });

  it("cada chamada devolve uma cópia: quem grava não muda a lista daqui", () => {
    const a = newFromHere([ITEM_LIST]);
    a[0].nome = "Mudado";
    a.pop();
    assert.equal(newFromHere([ITEM_LIST])[0].nome, "Compromisso");
    assert.equal(newFromHere([ITEM_LIST]).length, 8);
    assert.equal(NEW_ONES[0].nome, "Compromisso");
  });
});

describe("1.151.0: o endereço da janela e o caminho /novo/<tipo> (frontend/src/core/routes.js)", () => {
  it("?novo=<tipo>&janela=1: o tipo como veio (até 20 letras); sem os dois, o app de sempre", () => {
    assert.deepEqual(dialogOf("?novo=rotina&janela=1"), { tipo: "rotina" });
    assert.deepEqual(dialogOf("?janela=1&novo=conta&outra=x"), { tipo: "conta" });
    assert.deepEqual(dialogOf("?novo=&janela=1"), { tipo: "" }, "vazio: o app responde que não tem");
    assert.deepEqual(dialogOf("?novo=um_tipo_comprido_demais_aqui&janela=1"), { tipo: "um_tipo_comprido_dem" });
    // O nome, o dia e a hora do que outro app já sabe; o que não vale fica de fora
    assert.deepEqual(dialogOf(`?novo=evento&janela=1&nome=${encodeURIComponent("Voltar na  consulta")}&data=2027-01-08&hora=15:30`), { tipo: "evento", nome: "Voltar na consulta", data: "2027-01-08", hora: "15:30" });
    assert.deepEqual(dialogOf("?novo=evento&janela=1&nome=%20&data=2027-02-30&hora=25:00"), { tipo: "evento" });
    for (const outside of ["", "?novo=rotina", "?janela=1", "?painel=1&conversa=1", null, undefined]) assert.equal(dialogOf(outside), null, String(outside));
  });

  it("1.183.0: ?editar=<calendário>|<uid>&janela=1, o Editar de um cadastro daqui (o uid pode ter outra barra)", () => {
    assert.deepEqual(dialogOf("?editar=calendar.casa%7Crot-1&janela=1"), { tipo: "editar", cal: "calendar.casa", uid: "rot-1" });
    assert.deepEqual(dialogOf("?janela=1&editar=calendar.casa|a|b"), { tipo: "editar", cal: "calendar.casa", uid: "a|b" });
    assert.deepEqual(dialogOf("?janela=1&editar=sem-barra"), { tipo: "editar", cal: "", uid: "" });
    assert.deepEqual(dialogOf("?janela=1&editar="), { tipo: "editar", cal: "", uid: "" });
    assert.equal(dialogOf("?editar=calendar.casa|x"), null, "sem o janela, o app de sempre");
  });

  it("/novo/<tipo> (a barra do fim não conta); outro caminho, nada", () => {
    assert.equal(newFromPath("/novo/remedio"), "remedio");
    assert.equal(newFromPath("/novo/manutencao/"), "manutencao");
    for (const outside of ["", "/novo", "/novo/", "/novo/a b", "/novo/Rotina", "/novo/rotina/x", "/mais/rotinas", null]) assert.equal(newFromPath(outside), "", String(outside));
  });

  it("cada tipo dos novos cabe no endereço e no caminho", () => {
    for (const n of NEW_ONES) {
      assert.deepEqual(dialogOf(`?novo=${n.tipo}&janela=1`), { tipo: n.tipo });
      assert.equal(newFromPath(`/novo/${n.tipo}`), n.tipo);
    }
  });
});
