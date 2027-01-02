// O que vai para a IA e o que volta dela (ai/chat.js, ai.js, conversation-page.js, look-at-photos.js, field-values.js), nos cantos: a folha sem número, o
// que não cabe na conversa, o bloco dito pela metade e a linha que se repete. Nenhuma IA é chamada; uma casa inventada.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { chatInstructions, cleanChat, parseChatActions } from "../rootfs/app/ai/chat.js";
import { readSaved } from "../rootfs/app/ai/ai.js";
import { rowWent } from "../rootfs/app/ai/conversation-page.js";
import { PhotoReader } from "../rootfs/app/ai/look-at-photos.js";
import { day } from "../rootfs/app/ai/field-values.js";

const GROCERY = "mercado0001";
const talk = [{ role: "user", text: "O que falta comprar?" }];
/** A conversa com um bloco aberto e estas folhas, como a tela manda. */
const sheets = (folhas, extra = {}) => cleanChat({ messages: talk, context: { blocos: [{ id: GROCERY, nome: "Mercado", aberto: true, folhas, ...extra }] } }).context.blocos[0];

describe("o que a tela manda para a Conversa", () => {
  it("sem contar onde a pessoa está, a conversa vai só com o que ela disse", () => {
    for (const context of [undefined, null, "texto"]) {
      const c = cleanChat({ messages: talk, context });
      assert.deepEqual([c.messages.map((m) => m.text), c.context.blocos], [["O que falta comprar?"], []], String(context));
    }
  });

  it("a folha leva o número dela; sem um que sirva, o lugar em que está", () => {
    const got = sheets([null, { n: 7, titulo: "Feira", texto: "Feira\nBanana" }, { titulo: "Padaria", texto: "Padaria" }, { n: 1, titulo: "Açougue", texto: "Açougue" }, { n: 0, titulo: "Farmácia", texto: "Farmácia" }, { n: "3", titulo: "Limpeza", texto: "Limpeza" }]);
    assert.deepEqual(got.folhas.map((f) => [f.n, f.titulo]), [[7, "Feira"], [2, "Padaria"], [1, "Açougue"], [4, "Farmácia"], [5, "Limpeza"]]);
  });

  it("a folha só com o título vai, e a sem nada não; o título é o que a tela disse, ou a primeira linha", () => {
    const got = sheets([{ titulo: "Feira", texto: "" }, { titulo: "", texto: "" }, { texto: "Padaria\nPão" }, { titulo: "Sítio (foto)", texto: "Ver a foto" }]);
    assert.deepEqual(got.folhas.map((f) => [f.titulo, f.texto]), [["Feira", ""], ["Padaria", "Padaria\nPão"], ["Sítio (foto)", "Ver a foto"]]);
  });

  it("o dia em que foi escrita só vai se é um dia", () => {
    assert.deepEqual(sheets([{ texto: "a", escrita: "2026-12-20" }, { texto: "b", escrita: "ontem" }, { texto: "c", escrita: 20261220 }]).folhas.map((f) => f.escrita), ["2026-12-20", null, null]);
  });

  it("vão até 300 folhas e até 40 mil letras: a folha que não cabe não vai nem pelo título", () => {
    const many = (n, text) => Array.from({ length: n }, (_, i) => ({ n: i + 1, titulo: `Folha ${i + 1}`, texto: text }));
    assert.equal(sheets(many(305, "x")).folhas.length, 300);
    const long = sheets(many(25, "x".repeat(2500)));
    assert.deepEqual([long.folhas.length, long.folhas[19].texto.length, long.folhas[19].cortada], [20, 2000, true], "2 mil de cada, no bloco aberto");
  });

  it("a IA só ouve que há mais folhas quando há", () => {
    const text = (total) => chatInstructions(cleanChat({ messages: talk, context: { blocos: [{ id: GROCERY, nome: "Mercado", total, folhas: [{ n: 1, titulo: "Feira", texto: "Feira" }] }] } }), new Date(2026, 11, 20));
    assert.equal(text(1).includes("… e mais"), false);
    assert.match(text(4), /… e mais 3 folhas, que não couberam aqui/);
  });
});

describe("o que a IA responde", () => {
  it("o bloco é achado pelo código, pelo nome, pelo começo do nome ou por um nome mais comprido; senão, nada é feito", () => {
    const context = cleanChat({ messages: talk, context: { blocos: [{ id: "reforma0001", nome: "Reforma da cozinha", folhas: [] }, { id: GROCERY, nome: "Mercado", folhas: [] }] } }).context;
    const target = (name) => parseChatActions([`criar | ${name} | Pão`], context).map((a) => a.bloco)[0];
    assert.deepEqual(["reforma0001", GROCERY, "mercado", "Reforma", "Mercado da semana", "Viagem", " "].map(target), ["reforma0001", GROCERY, GROCERY, "reforma0001", GROCERY, undefined, undefined]);
  });

  it("o resumo de uma conversa: as vozes numa lista ou num texto só, e a linha sem a voz ou sem o nome fica de fora", () => {
    const names = (vozes) => readSaved({ titulo: "Consulta", resumo: "Tudo bem", vozes }).nomes;
    const lines = ["1 | 0 | Médica", "1 | ? | Davi", "? | 1 | Beto", "1 | 2 |", "2 | 1 | Ana"];
    for (const v of [lines, lines.join("\n"), [...lines, 7, null]]) assert.deepEqual(names(v), { "1|0": "Médica", "2|1": "Ana" });
    for (const none of [undefined, null, 7, {}]) assert.deepEqual(names(none), {});
  });
});

it("a linha que foi para outro app, com outras iguais na folha: a que a pessoa tocou é a que diz para onde foi", () => {
  const list = (touched) => ["☑ Ligar", "Recados", "Feira", "☑ Ligar", "Açougue", "Farmácia", "☑ Ligar"].map((l, i) => (i === touched ? `${l} (na agenda)` : l)).join("\n");
  for (const n of [0, 3, 6]) assert.equal(rowWent(list(-1), n, "Ligar", "evento"), list(n), `linha ${n}`);
  assert.equal(rowWent("☐ Ligar\n☐ Pagar", 1, "Pagar", "item"), "☐ Ligar\n☑ Pagar (nas tarefas)");
});

it("as fotos que vão à IA: as postas desde que a chave foi ligada e, com o Ler as de antes, as que já estavam, com o próprio instante", () => {
  const T = 1_800_000_000_000;
  const same = "ab12cd3h";
  const missing = (key, arrived, updated = T + 5000) =>
    new PhotoReader({ store: { data: { pages: [{ id: "p1", text: `[Foto ${same}]`, updated }] } }, fotos: { quando: () => arrived }, chave: () => key, log: null }).faltam();
  assert.deepEqual([missing({ desde: T }, T), missing({ desde: T }, T - 1), missing({ desde: T }, 0)], [[same], [], [same]], "a que não está mais no disco entra na fila para ficar sem descrição");
  assert.deepEqual([missing({ desde: T, ate: T - 10 }, T - 10), missing({ desde: T, ate: T - 10 }, T - 9)], [[same], []]);
  assert.deepEqual([missing({ desde: T }, T + 3000, T + 2000), missing({ desde: T }, T + 3001, T + 2000)], [[same], []], "a foto mais nova que a folha voltou de um backup");
});

it("um dia que não existe não vale, nem quando o mês é que não existe", () => {
  const now = new Date(2026, 11, 20, 10);
  for (const bad of ["2026-02-30", "2026-13-05", "2026-00-10", "32/01/2026", "05/13/2026"]) assert.throws(() => day(bad, now, "de"), /de: data inválida/, bad);
  assert.equal(day("05/01/2027", now, "de").getTime(), new Date(2027, 0, 5).getTime());
});
