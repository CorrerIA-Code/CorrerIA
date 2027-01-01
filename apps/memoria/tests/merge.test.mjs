// Juntar o que duas pessoas escreveram na mesma folha (data/merge.js), marcar uma caixa pelo texto da linha e repartir um
// texto maior que uma folha (helpers/writing.js). Uma lista inventada, de Ana e Beto.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { doMerge, moveCursor } from "../rootfs/app/data/merge.js";
import { MAX_TEXT, splitText, setCheck, uncheckAll } from "../rootfs/app/helpers/writing.js";

describe("juntar: linhas diferentes ficam as duas", () => {
  // [o que é, o texto de antes, o de Ana, o de Beto, os dois juntos]
  for (const [name, before, ana, beto, together] of [
    ["ninguém mudou", "Pão", "Pão", "Pão", "Pão"],
    ["só Ana mudou", "Pão", "Pão\nLeite", "Pão", "Pão\nLeite"],
    ["só Beto mudou", "Pão", "Pão", "Pão\nOvos", "Pão\nOvos"],
    ["os dois escreveram o mesmo", "Pão", "Pão\nLeite", "Pão\nLeite", "Pão\nLeite"],
    ["cada um marcou uma caixa, uma do lado da outra", "☐ Pão\n☐ Leite", "☑ Pão\n☐ Leite", "☐ Pão\n☑ Leite", "☑ Pão\n☑ Leite"],
    ["Ana no começo, Beto no fim", "a\nb\nc", "a!\nb\nc", "a\nb\nc?", "a!\nb\nc?"],
    ["os dois puseram uma linha no fim: primeiro a de quem salvou antes", "a", "a\nda Ana", "a\ndo Beto", "a\ndo Beto\nda Ana"],
    ["os dois puseram a mesma linha, e Beto mais uma", "a", "a\nLeite", "a\nLeite\nOvos", "a\nLeite\nOvos"],
    ["os dois encheram a mesma caixa em branco", "☐ Pão\n☐ ", "☐ Pão\n☐ Leite", "☐ Pão\n☐ Ovos", "☐ Pão\n☐ Ovos\n☐ Leite"],
    ["os dois escreveram na folha em branco", "", "da Ana", "do Beto", "do Beto\nda Ana"],
    ["na mesma linha, um marcou a caixa e o outro escreveu", "☐ Leite", "☐ Leite integral", "☑ Leite", "☑ Leite integral"],
    ["e ao contrário", "☐ Leite", "☑ Leite", "☐ Leite integral", "☑ Leite integral"],
    ["os dois marcaram a mesma caixa", "☐ Leite", "☑ Leite", "☑ Leite", "☑ Leite"],
    ["Ana corrigiu a linha e pôs outra embaixo; Beto marcou a caixa", "☐ Pao", "☐ Pão\n☐ Leite", "☑ Pao", "☑ Pão\n☐ Leite"],
    ["Ana pôs uma linha antes da que Beto mudou", "☐ Pão", "Compras\n☐ Pão", "☑ Pão", "Compras\n☑ Pão"],
    ["Ana tirou a linha que Beto só tinha marcado", "☐ a\n☐ b", "☐ b", "☑ a\n☐ b", "☐ b"],
    ["Ana tirou uma, Beto mudou outra", "a\nb\nc", "b\nc", "a\nb\nc!", "b\nc!"],
    ["Ana tirou a linha em branco que Beto encheu", "x\n\ny", "x\ny", "x\nescrita\ny", "x\nescrita\ny"],
  ])
    it(name, () => assert.equal(doMerge(before, ana, beto), together));

  it("a mesma linha com dois textos: não escolhe (ficam as duas versões da folha)", () => {
    assert.equal(doMerge("texto", "texto da Ana", "texto do Beto"), null);
    assert.equal(doMerge("a\nb\nc", "a\nc", "a\nb com mais\nc"), null, "Ana tirou a linha em que Beto escreveu");
    assert.equal(doMerge("☐ Pão", "☐ Pão francês", "☑ Leite"), null, "Beto marcou e trocou a linha toda");
    for (const [ana, beto] of [["☑ Pão", "☐ Leite"], ["☐ Leite", "☑ Pão"]]) assert.equal(doMerge("☐ Pão", ana, beto), null, "um marcou o Pão e o outro o trocou por Leite: o Leite não nasce marcado");
    assert.equal(doMerge("a\nb", "um texto só no lugar", "a!\nb"), null, "Ana trocou tudo");
  });

  it("4 mil mudanças ao acaso dos dois lados: nenhuma linha escrita se perde, e a ordem de quem salva não muda o que fica", () => {
    let x = 7;
    const r = (n) => ((x = (x * 1103515245 + 12345) & 0x7fffffff) >> 8) % n;
    let seq = 0;
    const newOne = () => `${["☐ ", "☑ ", "- ", ""][r(4)]}item ${++seq}`;
    const touches = (t) => {
      const l = t.split("\n");
      for (let i = 0; i <= r(3); i++) {
        const at = r(l.length);
        const op = r(4);
        if (op === 0) l.splice(at, 0, newOne());
        else if (op === 1 && l.length > 1) l.splice(at, 1);
        else if (op === 2) l[at] = /^☐/.test(l[at]) ? l[at].replace("☐", "☑") : l[at].replace("☑", "☐");
        else l[at] += ` mais ${++seq}`;
      }
      return l.join("\n");
    };
    const rows = (t) => t.split("\n").map((l) => l.replace(/^[☐☑] /, ""));
    let togetherList = 0;
    for (let n = 0; n < 4000; n++) {
      const before = Array.from({ length: 1 + r(7) }, () => (r(9) ? newOne() : "")).join("\n");
      const [ana, beto] = [touches(before), touches(before)];
      const j = doMerge(before, ana, beto);
      const k = doMerge(before, beto, ana);
      assert.equal(j == null, k == null);
      if (j == null) continue;
      togetherList++;
      assert.deepEqual(rows(j).sort(), rows(k).sort());
      const had = new Set(rows(before));
      const stayed = new Set(rows(j));
      for (const l of [...rows(ana), ...rows(beto)]) assert.ok(had.has(l) || stayed.has(l), JSON.stringify({ antes: before, ana, beto, j, l }));
    }
    assert.ok(togetherList > 2500, String(togetherList));
  });

  it("cada um mexe nas suas linhas, com uma intacta entre elas: o que fica é a folha com as mudanças dos dois, e o cursor não sai do lugar", () => {
    let x = 5;
    const any = (n) => ((x = (x * 1103515245 + 12345) & 0x7fffffff) >> 8) % n;
    let seq = 0;
    const row = () => (any(5) ? `${["", "☐ ", "☑ "][any(3)]}item ${++seq}` : ["", "Leite"][any(2)]);
    /** O que vira a linha: apagada, com outra embaixo, com outra em cima, aumentada ou com a caixa trocada. */
    const change = (l) => [() => [], () => [l, `nova ${++seq}`], () => [`nova ${++seq}`, l], () => [`${l} e mais`], () => [l.startsWith("☐") ? l.replace("☐", "☑") : l.replace("☑", "☐")]][any(5)]();
    for (let n = 0; n < 2500; n++) {
      const before = Array.from({ length: 1 + any(12) }, row);
      const sheets = { ana: [], beto: [], both: [] };
      const moved = []; // [onde a letra estava, onde ela tem de ficar]
      const size = (l) => l.join("\n").length + (l.length ? 1 : 0);
      let intact = any(3);
      before.forEach((l, i) => {
        const who = any(2) ? "ana" : "beto";
        const now = intact-- > 0 ? [l] : change(l);
        if (now.length !== 1 || now[0] !== l) intact = 1 + any(3);
        else {
          const col = any(l.length + 1);
          moved.push([size(before.slice(0, i)) + col, size(sheets.both) + col]);
        }
        for (const k of ["ana", "beto"]) sheets[k].push(...(k === who ? now : [l]));
        sheets.both.push(...now);
      });
      const [t, ana, beto, both] = [before, sheets.ana, sheets.beto, sheets.both].map((l) => l.join("\n"));
      const why = JSON.stringify({ t, ana, beto });
      assert.deepEqual([doMerge(t, ana, beto), doMerge(t, beto, ana)], [both, both], why);
      // com linhas iguais na folha, a letra pode ficar na outra igual
      if (new Set(before).size === before.length) for (const [src, to] of moved) assert.equal(moveCursor(t, both, src), to, `${why} ${src}`);
    }
  });

  it("uma folha enorme mudada dos dois lados não prende o app", () => {
    const g = Array.from({ length: 6000 }, (_, i) => `linha ${i}`);
    const t0 = performance.now();
    const j = doMerge(g.join("\n"), g.map((l, i) => (i % 7 ? l : `${l}!`)).join("\n"), g.map((l, i) => (i % 7 === 3 ? `${l}?` : l)).join("\n"));
    assert.equal(j.split("\n").filter((l) => /[!?]$/.test(l)).length, 858 + 857);
    // tudo trocado dos dois lados: acima do teto, uma mudança só, sem comparar linha com linha
    assert.equal(doMerge(g.join("\n"), g.map((l) => `Ana ${l}`).join("\n"), `${g.join("\n")}\nBeto`).split("\n").length, 6001);
    assert.ok(performance.now() - t0 < 2000);
  });
});

describe("levaCursor: quem está escrevendo continua na mesma palavra", () => {
  // o | é o cursor
  for (const [name, before, after] of [
    ["uma linha nova em cima", "a\n☐ Lei|te", "a\n☐ Ovos\n☐ Lei|te"],
    ["uma linha a menos em cima", "a\nb\nc|", "a\nc|"],
    ["uma linha nova embaixo", "oi|", "oi|\nmais"],
    ["outra pessoa marcou a caixa da linha", "☐ Lei|te", "☑ Lei|te"],
    ["a linha ganhou um começo", "bc| d", "xbc| d"],
    ["a linha dele saiu: a que ficou no lugar", "a\nb|\nc", "a\n|c"],
    ["saiu, e era a última", "a\nb|", "a|"],
    ["outra pessoa trocou três linhas por duas, e a dele era a primeira", "a\nb|\nc\nd\ne", "a\nb| mais\noutra\ne"],
    ["a mesma troca, e a dele era a última: a que ficou no lugar", "a\nb\nc\nd|\ne", "a\nb mais\noutra|\ne"],
    ["nada mudou", "a\n|b", "a\n|b"],
  ])
    it(name, () => {
      const [t, d] = [before, after].map((s) => s.split("|").join(""));
      assert.equal(moveCursor(t, d, before.indexOf("|")), after.indexOf("|"));
    });
});

describe("setCheck e uncheckAll: a caixa pelo texto da linha", () => {
  it("marca e desmarca a linha pedida, também a escrita como [ ] e [x]", () => {
    assert.equal(setCheck("Compras\n☐ Pão\n☐ Leite", 1, "Pão", true), "Compras\n☑ Pão\n☐ Leite");
    assert.equal(setCheck("Compras\n☑ Pão\n☐ Leite", 1, "Pão", false), "Compras\n☐ Pão\n☐ Leite");
    assert.equal(setCheck("[ ] Pão", 0, "Pão", true), "☑ Pão");
    assert.equal(setCheck("[x] Pão", 0, "Pão", true), "[x] Pão", "já estava");
  });
  it("com linhas novas em cima, acha a linha; duas iguais, a mais perto; mudou de texto, não marca", () => {
    assert.equal(setCheck("☐ Ovos\n☐ Pão", 0, "Pão", true), "☐ Ovos\n☑ Pão");
    assert.equal(setCheck("☐ Pão\na\nb\n☐ Pão", 3, "Pão", true), "☐ Pão\na\nb\n☑ Pão");
    assert.equal(setCheck("☐ Pão francês", 0, "Pão", true), null);
    assert.equal(setCheck("Pão", 0, "Pão", true), null, "sem caixa");
  });
  it("uncheckAll: o mesmo texto com as caixas por marcar", () => {
    assert.equal(uncheckAll("☑ Pão\n[x] Leite\n  ☐ Ovos\nnada"), "☐ Pão\n☐ Leite\n  ☐ Ovos\nnada");
    assert.equal(uncheckAll(undefined), "");
  });
});

describe("dividirTexto: o que passa de uma folha segue em outras", () => {
  const merge = (t, parts) => parts.forEach((p, i) => assert.equal(t.slice(p.de, p.de + p.texto.length), p.texto, `parte ${i}`));
  it("cabe: um pedaço só, como veio", () => {
    assert.deepEqual(splitText("Pão\nLeite", 20), [{ de: 0, texto: "Pão\nLeite" }]);
    assert.deepEqual(splitText(""), [{ de: 0, texto: "" }]);
    assert.equal(MAX_TEXT, 50000);
  });
  it("no fim de uma linha; nenhuma linha se perde nem se parte", () => {
    const t = Array.from({ length: 40 }, (_, i) => `linha ${i}`).join("\n");
    const parts = splitText(t, 50);
    assert.ok(parts.length > 5 && parts.every((p) => p.texto.length <= 50));
    assert.equal(parts.map((p) => p.texto).join("\n"), t);
    merge(t, parts);
    assert.deepEqual(splitText("aaaa\nbbbb", 4).map((p) => p.texto), ["aaaa", "bbbb"], "a linha do tamanho exato");
  });
  it("uma linha maior que a folha: entre duas palavras; uma palavra maior que a folha: no limite, sem partir um emoji", () => {
    assert.deepEqual(splitText("um dois tres", 6).map((p) => p.texto), ["um", "dois", "tres"]);
    assert.deepEqual(splitText("abcdefgh", 3).map((p) => p.texto), ["abc", "def", "gh"]);
    assert.deepEqual(splitText("ab😀cd", 3).map((p) => p.texto), ["ab", "😀c", "d"]);
  });
  it("sobrou só espaço no fim: não vira uma folha em branco", () => {
    assert.deepEqual(splitText("aaaa\n\n  \n", 4), [{ de: 0, texto: "aaaa" }]);
  });
});
