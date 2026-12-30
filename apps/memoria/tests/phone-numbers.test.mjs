// O que é um telefone do Brasil num texto (helpers/phone-numbers.js), e os botões Ligar e WhatsApp ao lado dele na folha e na resposta da Conversa
// (frontend/src/components/phone-number.js). O texto não muda. Só números inventados; os que não são telefone (CPF, código de barras) são montados aqui,
// aos pedaços.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";
import { controls, render, text } from "./_lit.mjs";
import { checkPhoneCodes, usePhones } from "../rootfs/app/shared/phone-codes.js";
import { phonesOf, hasPhone } from "../rootfs/app/helpers/phone-numbers.js";
import { hasLinks, parseLinks } from "../rootfs/app/helpers/links.js";
import { hasChecks, checkOf } from "../rootfs/app/helpers/writing.js";
import { hasFormat, parseFormat } from "../rootfs/app/helpers/format.js";
import { phoneButtons, withPhones } from "../frontend/src/components/phone-number.js";
import { html, nothing } from "../frontend/vendor/lit-all.min.js";

const CEL = "tel:+5551999991234", ZAP = "https://wa.me/5551999991234", RECURRING = "tel:+555133331234";
const tels = (t) => phonesOf(t).map((f) => f.tel);
const zaps = (t) => phonesOf(t).map((f) => f.zap);

const CODES = JSON.parse(readFileSync(new URL("../../../shared/tables/phone-codes.json", import.meta.url), "utf8")).data;
checkPhoneCodes(CODES);
const BRAZIL = { dial: "55", ddds: CODES.ddds, codigos: [...new Set(Object.values(CODES.paises))] };
usePhones(BRAZIL);

describe("o que é um telefone", () => {
  it("o celular com DDD, de cada jeito que se escreve", () => {
    for (const t of ["(51) 99999-1234", "(51)99999-1234", "51 99999-1234", "51 99999 1234", "51999991234", "+55 51 99999-1234", "+5551999991234", "+55 (51) 99999-1234", "55 51 99999-1234", "51.99999.1234", "51 9 9999-1234", "(051) 99999-1234", "051 99999-1234", "51-99999-1234", "51\u00a099999\u20111234", "(51) 99999\u20131234"]) {
      assert.deepEqual([tels(t), zaps(t)], [[CEL], [ZAP]], t);
      const [f] = phonesOf(`Pediatra: ${t}, de manhã`);
      assert.deepEqual([f.start, f.end, f.texto, f.botao], [10, 10 + t.length, t, 11 + t.length], t);
    }
  });

  it("o fixo só com o Ligar; o 0800 e o 0300 também", () => {
    for (const t of ["(51) 3333-1234", "51 3333-1234", "5133331234", "+55 51 3333 1234"]) assert.deepEqual([tels(t), zaps(t)], [[RECURRING], [""]], t);
    for (const [t, tel] of [["0800 333 1234", "tel:08003331234"], ["0800-333-1234", "tel:08003331234"], ["0800 3333 123", "tel:08003333123"], ["08003331234", "tel:08003331234"], ["0300 333 1234", "tel:03003331234"]]) assert.deepEqual([tels(t), zaps(t)], [[tel], [""]], t);
  });

  it("dentro da frase, com a pontuação, e mais de um", () => {
    assert.deepEqual(tels("Ana 51 99999-1234 e portaria (51) 3333-1234."), [CEL, RECURRING]);
    assert.deepEqual(tels("fone:51 3333-1234/3333-1234"), [RECURRING], "o segundo não tem DDD");
    assert.deepEqual(tels("51 99999-1234/51 3333-1234"), [CEL, RECURRING]);
    assert.deepEqual(tels("51 99999-1234\n51 3333-1234"), [CEL, RECURRING]);
    for (const t of ["(51 99999-1234)", "“51 99999-1234”", "tel:51 99999-1234", "- 51 99999-1234", "11/12 51 99999-1234", "às 8:30, 51 99999-1234!"]) assert.deepEqual(tels(t), [CEL], t);
    assert.equal(phonesOf("(51) 99999-1234).")[0].botao, 17, "os botões depois da pontuação");
  });

  it("sem DDD, com um DDD que não existe ou com o começo errado: nada", () => {
    for (const t of ["99999-1234", "3333-1234", "(20) 99999-1234", "(23) 99999-1234", "00 99999-1234", "(51) 89999-1234", "(51) 1333-1234", "(51) 9999-1234", "51 6333-1234", "0900 333 1234", "190", "0800"]) assert.deepEqual(tels(t), [], t);
    for (const ddd of [11, 19, 21, 24, 27, 28, 31, 38, 41, 49, 51, 53, 54, 55, 61, 69, 71, 73, 75, 77, 79, 81, 89, 91, 99]) assert.equal(tels(`(${ddd}) 99999-1234`).length, 1, String(ddd));
    for (const ddd of [10, 20, 23, 25, 26, 29, 30, 36, 39, 40, 50, 52, 56, 57, 58, 59, 60, 70, 72, 76, 78, 80, 90]) assert.equal(tels(`(${ddd}) 99999-1234`).length, 0, String(ddd));
  });

  it("CPF, CNPJ, código de barras, conta, número maior e anos: nada", () => {
    // um CPF com a conta certa que também teria a cara de um celular com DDD
    const nine = [5, 1, 9, 8, 7, 6, 5, 4, 3];
    const digit = (l) => ((l.reduce((s, n, i) => s + n * (l.length + 1 - i), 0) * 10) % 11) % 10;
    const ten = [...nine, digit(nine)];
    const cpf = [...ten, digit(ten)].join("");
    assert.match(cpf, /^519\d{8}$/);
    assert.deepEqual(tels(cpf), []);
    assert.deepEqual(tels(`CPF ${cpf.slice(0, 3)}.${cpf.slice(3, 6)}.${cpf.slice(6, 9)}-${cpf.slice(9)}`), []);
    const cel = "5199999" + "1234", recurring = "513333" + "1234";
    for (const before of ["CPF ", "cpf: ", "CNPJ ", "RG nº ", "conta ", "Conta da Ana: ", "código do cliente ", "protocolo ", "pedido nº ", "nota fiscal ", "cartão ", "Matrícula: "]) assert.deepEqual(tels(before + cel), [], before);
    assert.deepEqual(tels(`Conta de luz\n${cel}`), [CEL], "a palavra em outra linha não conta");
    assert.deepEqual(tels("CPF da Ana, telefone (51) 99999-1234"), [CEL], "escrito como telefone, é telefone");
    // um código de barras e uma linha digitável
    const bars = "789" + cel + "05" + cel;
    for (const t of [bars, `1${cel}`, `${cel}1`, `a${cel}`, `${cel}a`, `${recurring}/0001-10`, `12.${recurring}`, `${cel}.10`, `${recurring},00`, `R$ ${recurring},00`, `x=${cel}`, `${cel}@casa`, `_${cel}`, `00190 50095 ${cel} 336 ${cel}`, `${recurring} 12345`]) assert.deepEqual(tels(t), [], t);
    for (const t of ["51 2025-2026", "+0 51 3333-1234"]) assert.deepEqual(tels(t), [], t);
    assert.deepEqual(tels(`+55${cel}00`), []);
    assert.deepEqual(tels(`55${cel}`), [], "treze números colados, sem o +: um código");
  });

  it("os de outro país, escritos com o +, em qualquer casa; fora do Brasil, só esses", () => {
    assert.deepEqual(tels("Hotel +351 912 345 678, Lisboa"), ["tel:+351912345678"]);
    assert.deepEqual(phonesOf("+1 (202) 555-0123")[0].zap, "https://wa.me/12025550123");
    assert.deepEqual(tels("+999 912 345 678"), [], "um código que não existe");
    try {
      usePhones({ dial: "351", ddds: CODES.ddds, codigos: [...new Set(Object.values(CODES.paises))] });
      assert.deepEqual([tels("51 99999-1234"), tels("+55 51 99999-1234"), tels("+351 912 345 678")], [[], [CEL], ["tel:+351912345678"]]);
    } finally {
      usePhones(BRAZIL);
    }
  });

  it("um texto vazio, sem número ou enorme", () => {
    for (const t of ["", null, undefined, "Leite", "R$ 12,50"]) assert.deepEqual([phonesOf(t), hasPhone(t)], [[], false]);
    assert.equal(hasPhone("51 99999-1234"), true);
    const beginning = performance.now();
    assert.equal(phonesOf(`${"9".repeat(20000)} ${"51 ".repeat(20000)} ${"conta ".repeat(5000)}(51) 99999-1234`).length, 1);
    assert.ok(performance.now() - beginning < 4000, "sem travar a tela");
  });
});

describe("os botões", () => {
  it("Ligar e WhatsApp, com o número no nome falado; o toque não abre a folha", () => {
    const v = phoneButtons(phonesOf("(51) 99999-1234")[0]);
    const h = render(v).html;
    assert.equal(text(v), "Ligar WhatsApp");
    assert.ok(h.includes(`href="${CEL}"`) && h.includes(`href="${ZAP}"`) && h.includes('target="_blank" rel="noopener noreferrer"'));
    const c = controls(v);
    assert.deepEqual(c.map((x) => x.aria), ["Ligar para (51) 99999-1234", "WhatsApp de (51) 99999-1234"]);
    let hasStopped = 0;
    for (const x of c) x.on.click({ stopPropagation: () => hasStopped++ });
    assert.equal(hasStopped, 2);
    assert.match(render(phoneButtons(phonesOf("0800 333 1234")[0], false)).html, /tabindex="-1"/);
    assert.equal(text(phoneButtons(phonesOf("51 3333-1234")[0])), "Ligar");
  });

  it("na resposta da Conversa", () => {
    assert.equal(withPhones("Sem telefone"), "Sem telefone");
    assert.equal(text(withPhones("A pediatra: (51) 99999-1234. A portaria: 51 3333-1234, dia todo")), "A pediatra: (51) 99999-1234. Ligar WhatsApp A portaria: 51 3333-1234, Ligar dia todo");
    const src = readFileSync(new URL("../frontend/src/screens/chat-panel.js", import.meta.url), "utf8");
    assert.match(src, /m\.role === "ia" && hasPhone\(m\.text\) \? \{ \.\.\.m, text: withPhones\(m\.text\) \} : m/);
  });
});

describe("na folha", () => {
  const app = readFileSync(new URL("../frontend/src/core/memoria-app.js", import.meta.url), "utf8").replace(/\r\n/g, "\n");
  const i = app.indexOf("\n  _inkParts(");
  const names = { html, nothing, hasLinks, parseLinks, hasChecks, checkOf, hasFormat, parseFormat, hasPhone, phonesOf, phoneButtons, icon: () => html`<svg/>` };
  const screen = new Function(...Object.keys(names), `return ({${app.slice(i + 1, app.indexOf("\n  }\n", i) + 4)}});`)(...Object.values(names));
  /** Os pedaços de texto da folha com onde cada um começa: juntos, têm de dar o texto inteiro, no lugar certo. */
  const chunks = (t, base = 0) => {
    const h = render(screen._inkParts(t, true, null, null, base)).html.replace(/<span class="tels">[\s\S]*?<\/a><\/span><\/span>/g, "");
    return [...h.matchAll(/<span data-o="(\d+)"[^>]*>([^<]*)<\/span>/g)].map((m) => [+m[1], m[2]]);
  };

  it("o número continua texto, cada pedaço com o lugar certo na folha, e os botões entram depois dele", () => {
    for (const t of ["(51) 99999-1234", "Pediatra: (51) 99999-1234, de manhã\nPortaria 51 3333-1234", "☐ Ligar 51 99999-1234\n☑ 0800 333 1234 feito", "**Portaria 51 3333-1234** e mais", "Ana 51 99999-1234, Beto 51 99999-1234."])
      for (const base of [0, 40]) for (const [o, s] of chunks(t, base)) assert.equal(t.slice(o - base, o - base + s.length), s, `${t} em ${o}`);
    assert.equal(text(screen._inkParts("Pediatra: (51) 99999-1234, de manhã", true)), "Pediatra: (51) 99999-1234, Ligar WhatsApp de manhã");
    const bold = render(screen._inkParts("**Portaria 51 3333-1234** e mais", true)).html;
    assert.match(bold, /class="fmt b[^"]*">Portaria 51 3333-1234<\/span><span class="tels">/);
  });

  it("sem telefone nenhum, o texto puro; dentro de um link, nada; o número cortado por um formato, nada", () => {
    assert.equal(screen._inkParts("Leite e pão"), "Leite e pão");
    const inside = render(screen._inkParts("https://exemplo.com/51999991234 e [51 99999-1234](https://exemplo.com)", true)).html;
    assert.equal(inside.includes("Ligar"), false);
    assert.equal(render(screen._inkParts("51 **99999**-1234")).html.includes("Ligar"), false);
  });

  it("no espelho e na medida, fora do Tab; o editor não tem botões", () => {
    assert.match(render(screen._inkParts("51 99999-1234", false)).html, /href="tel:\+5551999991234" tabindex="-1"/);
    const n = app.indexOf("\n  _renderRuns(");
    assert.equal(app.slice(n, app.indexOf("\n  }\n", n)).includes("Telefone"), false);
  });
});
