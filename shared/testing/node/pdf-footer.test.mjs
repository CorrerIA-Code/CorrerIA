// O pé do PDF (shared/pdf-footer.js): a marca no meio e, com mais de uma página, o número dela; o leitor de tela pula.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { Pdf } from "../rootfs/app/shared/pdf.js";
import { drawFooter } from "../rootfs/app/shared/pdf-footer.js";

const LOOK = { M: 40, W: 500, A: "#62B5FF", AT: "#1F6FB5", C: { line: "#E2E6EC", fg: "#151922", mut: "#667085" } };
/** O que o pé escreve em cada página de um PDF com tantas páginas: [textos, linhas]. */
function footers(pages, look = LOOK) {
  const pdf = new Pdf({ producer: "teste" });
  while (pdf.pages.length < pages) pdf.addPage();
  const texts = pdf.pages.map(() => []);
  const lines = [];
  const at = () => pdf.pages.indexOf(pdf.ops);
  pdf.text = (x, y, t, o) => (texts[at()].push([t, o.color]), pdf);
  pdf.line = (x1, y1, x2, y2, o) => (lines.push([x1, x2, o]), pdf);
  const marks = [];
  pdf.begin = (tag) => marks.push(tag);
  pdf.end = () => marks.push("end");
  drawFooter(pdf, look);
  return { texts, lines, marks };
}

describe("the foot of the PDF", () => {
  it("has the brand in the colors of the app, and no number with a single page", () => {
    const { texts, lines, marks } = footers(1);
    assert.deepEqual(texts, [[["Correr", "#151922"], ["IA", "#1F6FB5"], [" Code", "#151922"], ["DESENVOLVIMENTO DE SOFTWARES", "#667085"]]]);
    assert.deepEqual(lines, [[40, 540, { color: "#E2E6EC", width: 0.8 }]]);
    assert.deepEqual(marks, [null, "end"], "o leitor de tela pula");
  });

  it("numbers the pages when there is more than one", () => {
    const { texts, lines } = footers(3, { ...LOOK, rule: 0.6 });
    assert.deepEqual(texts.map((t) => t.at(-1)[0]), ["página 1 de 3", "página 2 de 3", "página 3 de 3"]);
    assert.equal(lines[0][2].width, 0.6);
  });
});
