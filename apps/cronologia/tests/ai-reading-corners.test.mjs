// O que a IA devolve e o que a Conversa manda para ela, nas beiradas: o JSON com texto em volta, a data de hoje, o valor de centavos, os números tirados e
// os limites.
import { afterEach, beforeEach, describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import { at } from "./helpers.mjs";
import { cleanEvents, cleanItem, extractJson, instructions, itemInstructions, joinItems, stripNumbers } from "../rootfs/app/ai/ai.js";
import { chatInstructions, cleanChat, parseChatActions } from "../rootfs/app/ai/chat.js";

const NOW = at(2026, 11, 3, 10, 0);
beforeEach(() => mock.timers.enable({ apis: ["Date"], now: NOW.getTime() }));
afterEach(() => mock.timers.reset());

describe("O JSON no meio da resposta", () => {
  it("acha o de fora, com texto antes, depois e sem nada em volta", () => {
    assert.deepEqual(extractJson('Achei: {"a":[1,2]} pronto'), { a: [1, 2] });
    assert.deepEqual(extractJson('Achei: [{"a":1},{"a":2}] pronto'), [{ a: 1 }, { a: 2 }]);
    assert.deepEqual(extractJson('Achei: [1, 2, 3] pronto'), [1, 2, 3]);
    assert.deepEqual(extractJson('{"a":1} pronto'), { a: 1 });
    assert.deepEqual(extractJson('[{"a":1}] pronto'), [{ a: 1 }]);
  });
  it("o que não é JSON dá nada, sem erro", () => {
    for (const s of ["não achei nada", "} ao contrário {", "{ pela metade", "[", ""]) assert.equal(extractJson(s), null);
  });
});

describe("O que se pede à IA", () => {
  it("uma foto é esta foto, duas são estas fotos, e nenhuma é a mensagem", () => {
    const first = (images) => instructions({ text: "oi", images, now: NOW }).split("\n")[0];
    assert.match(first(1), /^Leia esta foto /);
    assert.match(first(2), /^Leia estas fotos /);
    assert.match(first(0), /^Leia a mensagem abaixo /);
  });
  it("o item pede um só; a caderneta tem o começo dela", () => {
    const one = "Devolva um item só, o principal, em português do Brasil:";
    assert.ok(itemInstructions({ tipo: "conta", text: "", images: 1, now: NOW }).includes(one));
    const booklet = itemInstructions({ tipo: "caderneta", text: "", images: 1, now: NOW });
    assert.equal(booklet.includes(one), false);
    assert.equal(booklet.includes("undefined"), false);
  });
});

describe("O que se aproveita da leitura", () => {
  it("a conta de centavos, de um real e sem valor", () => {
    const value = (v) => cleanItem({ item: { title: "Tarifa", value: v } }, "conta").value;
    assert.deepEqual([0.5, 1, "R$ 0,75", 0, -3].map(value), [0.5, 1, 0.75, 0, 0]);
  });
  it("os dias da semana vão de domingo (0) a sábado (6)", () => {
    assert.deepEqual(cleanItem({ title: "Lixo", repeat: "weekly", weekdays: [7, 6, 0, -1, 3] }, "rotina").weekdays, [0, 3, 6]);
  });
  it("a manutenção de uma em uma vez vale; só o número, ou só a unidade, não", () => {
    const every = (n, unit) => (({ every_n: a, every_unit: b }) => [a, b])(cleanItem({ title: "Filtro", every_n: n, every_unit: unit }, "manutencao"));
    assert.deepEqual(every(1, "anos"), [1, "anos"]);
    assert.deepEqual(every(6, ""), [0, ""]);
    assert.deepEqual(every(0, "meses"), [0, ""]);
  });
  it("da caderneta entra a dose de hoje, e não a de amanhã nem a repetida; só as de fora da lista também valem", () => {
    const read = cleanItem({ outras: [{ nome: "Raiva", data: "2026-11-03" }, { nome: "Raiva", data: "2026-11-04" }, { nome: "Raiva", data: "2026-11-03" }, { nome: "Dengue", data: "2026-01-10" }] }, "caderneta");
    assert.deepEqual(read, { doses: [], outras: [{ nome: "Raiva", data: "2026-11-03" }, { nome: "Dengue", data: "2026-01-10" }] });
    assert.equal(cleanItem({ doses: [], outras: [] }, "caderneta"), null);
  });
  it("os números de oito dígitos saem do texto, e os de sete ficam", () => {
    assert.equal(stripNumbers("Protocolo 123 45 67 anotado"), "Protocolo 123 45 67 anotado");
    assert.equal(stripNumbers("Ligar 1234-5678 hoje"), "Ligar hoje");
    assert.equal(stripNumbers("De 01/12/2026 a 31/12/2026"), "De 01/12/2026 a 31/12/2026");
  });
  it("o item lido em partes junta as listas, também a que só aparece na segunda", () => {
    assert.deepEqual(joinItems([{ title: "Dipirona" }, { title: "Outro", times: ["08:00"] }, { times: ["08:00", "20:00"] }]), { title: "Dipirona", times: ["08:00", "20:00"] });
  });
  it("mil compromissos é o limite", () => {
    const many = Array.from({ length: 1001 }, (_, i) => ({ title: `C${i}`, date: "2026-11-05" }));
    assert.equal(cleanEvents({ events: many }).length, 1000);
  });
});

describe("A Conversa", () => {
  const ask = (context) => cleanChat({ messages: [{ role: "user", text: "o que tem hoje?" }], context });
  const agenda = (n, more = {}) => Array.from({ length: n }, (_, i) => ({ id: `e${i}`, titulo: `Consulta ${i}`, data: "2026-11-03", inicio: "22:00", fim: "02:00", ...more }));

  it("sem nada da tela, ou sem recompensas, ainda responde", () => {
    for (const c of [undefined, null, {}, { recompensas: null }]) assert.equal(ask(c).context.recompensas, null);
  });
  it("o total só vai quando a tela tem mais do que mandou", () => {
    const total = (n, all) => ask({ agenda: agenda(n), agenda_total: all }).context.agenda_total;
    assert.equal(total(2, 3), 3);
    assert.equal(total(2, 2), undefined);
    assert.equal(total(2, 1), undefined);
    assert.equal(total(2, 100000), undefined);
  });
  it("a IA lê quantos não couberam, e nada quando todos couberam", () => {
    const text = (n, all) => {
      const { messages, context } = ask({ agenda: agenda(n), agenda_total: all });
      return chatInstructions({ messages, context, now: NOW });
    };
    assert.match(text(2, 5), /e mais 3 que não couberam aqui \(são 5 ao todo\)/);
    assert.doesNotMatch(text(2, 2), /não couberam aqui/);
  });
  it("os botões: no máximo 500, e Remédio: vale tanto quanto Tomei:", () => {
    const events = Array.from({ length: 501 }, (_, i) => `Evento | Aula ${i} | 2026-11-05 | 10:00 | 11:00`);
    assert.equal(parseChatActions(events, { criar: true, rotinas: [], remedios: [] }).length, 500);
    const medicines = [{ id: "calendar.ana|u1|2026-11-03", nome: "Dipirona", hora: "08:00", estado: "pendente" }];
    for (const word of ["Tomei", "Remédio", "Tomado"]) assert.deepEqual(parseChatActions([`${word} | Dipirona | 08:00`], { rotinas: [], remedios: medicines }).map((x) => x.nome), ["Dipirona"]);
  });
});
