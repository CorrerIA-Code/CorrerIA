// As marcas de acessibilidade do PDF (pdf-tags.js): a língua, o título, os títulos em níveis, as tabelas com cabeçalho, as figuras com texto e o que é
// enfeite. O desenho continua o mesmo. Textos inventados.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { Pdf } from "../rootfs/app/shared/pdf.js";
import { readTags } from "./_pdf.mjs";

function report() {
  const pdf = new Pdf({ title: "Relatório" });
  pdf.rect(30, 30, 500, 60, { fill: "#ffffff" });
  pdf.text(40, 60, "Relatório", { size: 22, bold: true, tag: "H1" }).text(40, 80, "Dezembro de 2026");
  pdf.text(40, 110, "Compras", { tag: "H2" });
  pdf.tag("Table", () => {
    pdf.tag("TR", { cell: "TH" }, () => pdf.text(40, 130, "Item").text(300, 130, "Valor"));
    pdf.line(40, 134, 400, 134);
    pdf.tag("TR", () => {
      pdf.tag("TD", () => pdf.text(40, 150, "Café").text(80, 150, "(500 g)"));
      pdf.text(300, 150, "R$ 20");
    });
    pdf.addPage();
    pdf.tag("TR", () => pdf.text(40, 60, "Leite").text(300, 60, "R$ 6"));
  });
  pdf.tag("Figure", { alt: "Gastos: novembro, R$ 10" }, () => pdf.rect(40, 80, 10, 60, { fill: "#000000" }).text(40, 150, "nov"));
  pdf.artifact(() => { pdf.text(500, 800, "página 2 de 2"); pdf.tag("P", () => pdf.text(400, 800, "marca")); });
  return pdf;
}

describe("pdf-tags: o relatório para o leitor de tela", () => {
  it("a árvore na ordem de leitura, sem nada solto", () => {
    const { tree, loose } = readTags(report().build());
    assert.deepEqual(tree, [
      ["H1", "Relatório"], ["P", "Dezembro de 2026"], ["H2", "Compras"],
      ["Table", [["TR", [["TH", "Item"], ["TH", "Valor"]]], ["TR", [["TD", "Café (500 g)"], ["TD", "R$ 20"]]], ["TR", [["TD", "Leite"], ["TD", "R$ 6"]]]]],
      ["Figure", "Gastos: novembro, R$ 10"],
    ]);
    assert.deepEqual(loose, []);
  });
  it("a língua, o título e o cabeçalho da coluna", () => {
    const file = report().build();
    const { catalog } = readTags(file);
    for (const piece of ["/Lang (pt-BR)", "/Marked true", "/DisplayDocTitle true"]) assert.ok(catalog.includes(piece), piece);
    assert.equal(file.toString("latin1").match(/\/S \/TH .*?\/Scope \/Column/g).length, 2);
    assert.match(file.toString("latin1"), /\/ParentTree << \/Nums \[0 \d+ 0 R 1 \d+ 0 R\] >>/);
  });
  it("o desenho é o mesmo: sem as marcas, sobram os mesmos comandos", () => {
    const pdf = report();
    for (const ops of pdf.pages) {
      const drawn = pdf.tags.content(ops).split("\n").filter((l) => !/^(EMC|\/\w+ (BMC|<<\/MCID \d+>> BDC))$/.test(l));
      assert.equal(drawn.join("\n"), ops.join("\n"));
    }
  });
  it("o emoji (uma figura no meio do texto) não parte a célula nem o parágrafo", () => {
    const pdf = new Pdf({ title: "Blocos" });
    pdf.setGlyph("\ue000", { w: 1, h: 1, rgba: Buffer.alloc(4) });
    pdf.text(40, 60, "Festa \ue000 da Ana", { tag: "H2" }).text(40, 80, "Bolo \ue000 e suco");
    pdf.tag("Table", () => pdf.tag("TR", () => pdf.text(40, 100, "Vela \ue000 1").text(200, 100, "R$ 5")));
    assert.deepEqual(readTags(pdf.build()).flat, [["H2", "Festa   da Ana"], ["P", "Bolo   e suco"], ["Table", ""], ["TR", ""], ["TD", "Vela   1"], ["TD", "R$ 5"]]);
  });
  it("um arquivo sem nada, e uma marca sem nada dentro", () => {
    const pdf = new Pdf();
    pdf.tag("Table", () => {});
    assert.deepEqual(readTags(pdf.build()).tree, [["P", ""]]);
  });
});
