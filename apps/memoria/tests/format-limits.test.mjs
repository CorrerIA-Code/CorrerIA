// O negrito, o maior e a cor postos pelo cursor (helpers/format.js) e os telefones num texto (helpers/phone-numbers.js), nos cantos: a parte no meio da
// frase, o cursor bem na borda, o número que é um CPF. Só números inventados, e o CPF é montado aqui.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { formatAt, formatText } from "../rootfs/app/helpers/format.js";
import { phonesOf } from "../rootfs/app/helpers/phone-numbers.js";
import { usePhones } from "../rootfs/app/shared/phone-codes.js";

/** O texto depois, com a seleção entre [ e ] (ou | com só o cursor). */
const shows = ({ text, s, e }) => (s === e ? `${text.slice(0, s)}|${text.slice(s)}` : `${text.slice(0, s)}[${text.slice(s, e)}]${text.slice(e)}`);
/** O mesmo jeito de escrever, na entrada. */
function read(t) {
  const s = t.search(/[[|]/);
  return t[s] === "|" ? [t.replace("|", ""), s, s] : [t.replace(/[[\]]/g, ""), s, t.indexOf("]") - 1];
}
const select = (t, kind) => shows(formatText(...read(t), kind));
const tap = (t, kind) => {
  const [text, pos] = read(t);
  return shows(formatAt(text, pos, kind));
};

describe("com uma parte selecionada", () => {
  it("tirar o negrito ou a cor no meio da frase não leva nenhuma letra do que vem depois", () => {
    assert.equal(select("Falar com **[Ana]** hoje", "negrito"), "Falar com [Ana] hoje");
    assert.equal(select("Falar com {azul:[Ana]} hoje", "azul"), "Falar com [Ana] hoje");
    assert.equal(select("Falar com {azul:[Ana]} hoje", "sem-cor"), "Falar com [Ana] hoje");
    assert.equal(select("Falar com {azul:[Ana]} hoje", "verde"), "Falar com {verde:[Ana]} hoje");
  });

  it("uma chave do próprio texto não é uma cor", () => {
    assert.equal(formatText("{x}", 1, 2, "azul").text, "{{azul:x}}");
  });
});

describe("só com o cursor", () => {
  it("na borda de uma parte, no começo ou no fim do texto, ela é a escolhida", () => {
    for (const t of ["|**Ana** foi", "**Ana**| foi"]) assert.equal(tap(t, "negrito").replace("|", ""), "Ana foi", t);
    for (const t of ["Falar com **Ana**|", "|**Ana**"]) assert.equal(tap(t, "negrito").replace("|", ""), t.replace(/[*|]/g, ""), t);
  });

  it("dentro da parte, vale a parte, mesmo com uma letra colada depois; longe dela, a palavra do cursor", () => {
    assert.equal(tap("**A|na**s", "negrito").replace("|", ""), "Anas");
    assert.equal(tap("**Ana** e Be|to", "negrito"), "**Ana** e **Be|to**");
    assert.equal(tap("Be|to e **Ana**", "negrito"), "**Be|to** e **Ana**");
  });

  it("o maior é da linha inteira do cursor, e de nenhuma outra", () => {
    assert.equal(tap("Feira|\nBanana", "maior"), "++Feira|++\nBanana");
    assert.equal(tap("Feira\n|Banana\nMaçã", "maior"), "Feira\n++|Banana++\nMaçã");
    assert.equal(tap("|\nFeira", "maior"), "++|++\nFeira", "a linha vazia de cima");
  });
});

describe("os telefones", () => {
  const CODES = JSON.parse(fs.readFileSync(new URL("../../../shared/tables/phone-codes.json", import.meta.url), "utf8")).data;
  usePhones({ dial: "55", ddds: CODES.ddds, codigos: [...new Set(Object.values(CODES.paises))] });
  const tels = (t) => phonesOf(t).map((p) => p.tel);

  /** Os dois números do fim de um CPF, pela regra escrita: a soma com os pesos; resto 0 ou 1 dá 0, senão 11 menos o resto. */
  function ends(base) {
    const sum = (n) => [...n].reduce((t, c, i) => t + Number(c) * (n.length + 1 - i), 0) % 11;
    const one = (n) => (sum(n) < 2 ? 0 : 11 - sum(n));
    return { first: one(base), second: one(base + one(base)), rest: [sum(base), sum(base + one(base))] };
  }

  it("onze números juntos que fecham a conta do CPF não são um celular, também quando a conta acaba em zero", () => {
    const kinds = new Set();
    for (let i = 0; i < 400; i++) {
      const base = `519${String(123000 + i * 37).padStart(6, "0")}`;
      const { first, second, rest } = ends(base);
      assert.deepEqual(tels(`${base}${first}${second}`), [], "fecha a conta");
      assert.equal(tels(`${base}${first}${(second + 1) % 10}`).length, 1, "só o primeiro confere");
      const wrong = `${base}${(first + 1) % 10}`;
      const last = [...wrong].reduce((t, c, k) => t + Number(c) * (11 - k), 0) % 11;
      assert.equal(tels(`${wrong}${last < 2 ? 0 : 11 - last}`).length, 1, "só o segundo confere");
      if (rest.includes(1)) kinds.add("resto 1");
    }
    assert.ok(kinds.has("resto 1"), "a conta que acaba em zero apareceu");
  });

  it("depois de uma palavra como pedido, só vale o que está escrito como telefone: com o +55, os parênteses ou o traço", () => {
    for (const t of ["Pedido: +55 51 99999 1234", "Pedido: (51) 99999 1234", "Pedido: 51 99999-1234"]) assert.deepEqual(tels(t), ["tel:+5551999991234"], t);
    assert.deepEqual(tels("Pedido: 51 99999 1234"), []);
  });

  it("o pedaço de uma conta ou de uma hora não é um telefone", () => {
    for (const t of ["1.51 99999-1234", "3,51 99999-1234", "8:51 99999-1234", "2-51 99999-1234"]) assert.deepEqual(tels(t), [], t);
  });
});
