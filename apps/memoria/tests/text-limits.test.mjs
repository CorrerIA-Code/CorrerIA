// Os limites do que se lê e se escreve num texto: o cursor na ponta de uma parte em negrito, o telefone ao lado de um número, a linha de uma conversa que
// foi para outro app, o ano da casa e os nomes que vão ao EconomIA. Só números e nomes inventados.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { formatText, formatAt } from "../rootfs/app/helpers/format.js";
import { phonesOf } from "../rootfs/app/helpers/phone-numbers.js";
import { rowWent } from "../rootfs/app/ai/conversation-page.js";
import { homeYear } from "../rootfs/app/services/year.js";
import { itemKey } from "../rootfs/app/services/chart-data.js";
import { Shopping } from "../rootfs/app/integrations/shopping-list.js";
import { tmpDir } from "./_helpers.mjs";

/** O texto com a seleção entre ‹ e ›: «um ‹dois› três» (ou só | para o cursor). */
const at = (marked) => {
  const s = marked.indexOf(marked.includes("|") ? "|" : "‹");
  const text = marked.replace(/[‹›|]/g, "");
  return marked.includes("|") ? [text, s] : [text, s, marked.indexOf("›") - 1];
};
const shown = ({ text, s, e }) => (s === e ? `${text.slice(0, s)}|${text.slice(s)}` : `${text.slice(0, s)}‹${text.slice(s, e)}›${text.slice(e)}`);
const select = (marked, kind) => shown(formatText(...at(marked), kind));
const cursor = (marked, kind) => shown(formatAt(...at(marked), kind));

describe("o negrito, o maior e a cor", () => {
  it("o trecho selecionado dentro das marcas as perde, e o que vem depois fica", () => {
    assert.equal(select("**‹sol›** e mar", "negrito"), "‹sol› e mar");
    assert.equal(select("{azul:‹sol›} e mar", "azul"), "‹sol› e mar");
    assert.equal(select("{azul:‹sol›} e mar", "verde"), "{verde:‹sol›} e mar");
    assert.equal(select("{rosa:‹sol›}", "azul"), "{rosa:‹{azul:sol}›}", "rosa não é uma cor da folha: é texto");
  });

  it("o cursor na ponta de uma parte ainda é dela", () => {
    for (const marked of ["|**sol**", "**sol**|", "**so|l**"]) assert.equal(cursor(marked, "negrito").replace("|", ""), "sol", marked);
    assert.equal(cursor("**so|l**x", "negrito").replace("|", ""), "solx", "o cursor está dentro, e não na palavra colada");
    assert.equal(cursor("**sol** mar|es", "negrito").replace("|", ""), "**sol** **mares**", "longe da parte, vale a palavra do cursor");
  });

  it("o Maior pega a linha do cursor, também no fim e no começo dela", () => {
    assert.equal(cursor("Um|\nDois", "maior"), "++Um|++\nDois");
    assert.equal(cursor("|Um\nDois", "maior"), "++|Um++\nDois");
    assert.equal(cursor("Um\n|Dois", "maior"), "Um\n++|Dois++");
    assert.equal(cursor("|\nDois", "maior"), "++|++\nDois", "numa linha em branco, as marcas esperam o texto");
  });
});

describe("os telefones", () => {
  const found = (text) => phonesOf(text).map((p) => p.texto.trim());
  /** O número com a conta do CPF certa, montado aqui: resto menor que 2 dá 0; senão, 11 menos o resto. */
  const withDigits = (nine) => {
    const digit = (n) => {
      const rest = [...n].reduce((sum, c, i) => sum + Number(c) * (n.length + 1 - i), 0) % 11;
      return rest < 2 ? 0 : 11 - rest;
    };
    const ten = nine + digit(nine);
    return ten + digit(ten);
  };

  it("um CPF com a cara de celular não é telefone; com só um dos dígitos certo, é", () => {
    const cpf = withDigits("319123456"); // o primeiro dígito desta conta é o 0 do resto 1
    assert.equal(cpf[9], "0");
    assert.deepEqual(found(cpf), []);
    const other = `${cpf.slice(0, 10)}${(Number(cpf[10]) + 1) % 10}`;
    assert.deepEqual(found(other), [other]);
  });

  it("o escrito como telefone vale mesmo depois de «pedido»; o colado noutro número, não", () => {
    for (const phone of ["+55 31 912345678", "(31) 912345678", "31 91234-5678"]) assert.deepEqual(found(`pedido ${phone}`), [phone]);
    assert.deepEqual(found("pedido 31 912345678"), []);
    for (const text of ["12/(31) 91234-5678", "3,(31) 91234-5678", "7.(31) 91234-5678"]) assert.deepEqual(found(text), [], text);
  });
});

describe("a linha da conversa que foi para outro app", () => {
  const rows = (text) => text.split("\n").map((l) => l.replace("☑ Ligar (na agenda)", "FOI"));
  it("é a mais perto de onde a pessoa tocou", () => {
    for (const [text, n, went] of [
      ["☑ Ligar\nx\ny\n☐ Ligar", 3, 3], ["x\n☐ Ligar\ny\nz\n☑ Ligar", 2, 1], ["☐ Ligar\n☑ Ligar", 0, 0], ["☐ Ligar\nx\n☑ Ligar", 1, 0], ["☑ Outra\n☐ Ligar\n☑ Outra\nfim", 1, 1],
    ]) assert.equal(rows(rowWent(text, n, "Ligar", "evento")).indexOf("FOI"), went, text);
    assert.equal(rowWent("☐ Outra", 0, "Ligar", "evento"), null);
  });
});

describe("o ano da casa", () => {
  const NOW = new Date(2026, 11, 26, 12).getTime();
  const page = (id, block, year = 2026, text = "x") => ({ id, block, text, created: new Date(year, 5, 1).getTime() });
  const of = (pages, hist = null) => homeYear({ blocks: [["b1", "Mercado"], ["b2", "Casa"], ["b3", "Água"]].map(([id, name]) => ({ id, name })), pages }, hist, { ano: 2026, now: NOW });

  it("o bloco que mais cresceu, quando há mais de um", () => {
    assert.deepEqual(of([page("p1", "b1"), page("p2", "b2"), page("p3", "b2"), page("p4", "b3")]).mais, ["O bloco que mais cresceu foi Casa, com 2 folhas."]);
    assert.deepEqual(of([page("p1", "b1"), page("p2", "b3")]).mais, ["O bloco que mais cresceu foi Água, com 1 folha."], "no empate, pelo nome");
    assert.deepEqual(of([page("p1", "b1"), page("p2", "b1")]).mais, []);
  });

  it("só os itens marcados neste ano", () => {
    const pages = [page("p1", "b1", 2025, "☑ Pão\n☑ Leite\n☑ Café\n☐ Ovos")];
    const checks = { [itemKey("p1", "Pão")]: ["2025-12-01", "2026-01-02"], [itemKey("p1", "Leite")]: ["2025-12-01", "2025-12-03"], [itemKey("p1", "Café")]: ["2025-12-01", "2026-12-26"] };
    assert.deepEqual(of(pages, { checks }).mais, ["2 itens marcados nas listas."]);
  });
});

describe("os nomes que vão ao EconomIA", () => {
  it("de duas letras ou mais; e da resposta só vale o que tem nome", async () => {
    const shop = new Shopping({ shareDir: tmpDir() });
    const asked = [];
    shop.pedir = async (body) => (asked.push(body.nomes), { itens: [null, { nome: 5 }, { nome: "Pó", item: "Café em pó" }] });
    const r = await shop.saber(["Pó", "x", " ", null, "Pó"]);
    assert.deepEqual(asked, [["Pó"]]);
    assert.deepEqual(r.itens.map((x) => [x.nome, x.item]), [["Pó", "Café em pó"]]);
    assert.deepEqual(await shop.saber(["x"]), { itens: [] });
    assert.equal(asked.length, 1, "sem nome nenhum, nem pergunta");
  });
});
