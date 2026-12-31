// Mais › Relatório (rootfs/app/reports/report.js), os casos de canto: uma casa com muitas categorias e blocos (os gráficos dos Gráficos mostram as 8
// primeiras linhas e «e mais N»), um bloco sem folhas, cores que não são da paleta, um período que não existe e a escolha Sem categoria. Na página e
// no PDF. Uma casa inventada (Ana e Beto).
import { test } from "node:test";
import assert from "node:assert/strict";
import { annotations, reportHtml, reportPdf, charts, emojisOf, opensText } from "../rootfs/app/reports/report.js";

const NOW = new Date(2026, 10, 8, 10, 30).getTime();
const DAY = 86400000;

/** 9 categorias com um bloco cada (o bloco k com k folhas), um bloco sem categoria e um sem folhas. */
function bigHome() {
  const categories = [];
  const blocks = [];
  const pages = [];
  for (let k = 1; k <= 9; k++) {
    categories.push({ id: `categoria0${k}`, name: `Categoria ${k}`, color: k === 9 ? "cor-de-outro-app" : "azul", order: k });
    blocks.push({ id: `bloco00000${k}`, name: `Caderno ${k}`, color: k === 9 ? "cor-de-outro-app" : "verde", category: `categoria0${k}`, periods: [], times: [], order: k, created: NOW - 30 * DAY });
    for (let j = 1; j <= k; j++) pages.push({ id: `pg${k}x${String(j).padStart(8, "0")}`, block: `bloco00000${k}`, text: `Folha ${j} da Ana\nlinha`, times: [], created: NOW - j * DAY, updated: NOW - j * DAY });
  }
  blocks.push({ id: "semcat00001", name: "Solto do Beto", color: "lilas", periods: ["madrugada"], times: [], order: 20, created: NOW - DAY });
  pages.push({ id: "pgsolto0001", block: "semcat00001", text: "Recado", times: [], created: NOW - DAY, updated: NOW - DAY });
  blocks.push({ id: "vazio000001", name: "Vazio", color: "azul", periods: [], times: [], order: 21, created: NOW - DAY });
  return { periods: { manha: "05:00", tarde: "12:00", noite: "18:00" }, app: {}, categories, blocks, pages };
}

const AFTER = NOW + 100 * DAY; // 100 dias depois: todos os blocos parados

test("1.104.0: gráficos com mais de 8 linhas: as 8 primeiras e «e mais N»", () => {
  const rep = annotations(bigHome(), { now: AFTER });
  const idle = charts(rep).find((c) => c.id === "parados");
  assert.equal(idle.linhas.length, 8);
  assert.equal(idle.mais, 3, "os 11 blocos");
  assert.ok(idle.linhas.every((l) => l.ruim), "todos há mais de 60 dias");
  assert.equal(rep.numeros.find((n) => n.id === "parados").valor, "11");
});

test("a página: os gráficos com «e mais 3», o bloco sem folhas, a escolha Sem categoria, cores de fora da paleta", () => {
  const rep = annotations(bigHome(), { now: AFTER });
  const html = reportHtml(rep);
  assert.match(html, /<p class="gpe">e mais <b>3<\/b><\/p>/);
  assert.match(html, /<div class="late" data-n="parados"><span class="hic">/, "o número ruim em vermelho");
  assert.match(html, /Nenhuma folha escrita neste bloco\./);
  assert.match(html, /<option value="sem">Sem categoria<\/option>/);
  const nine = rep.sections.find((s) => s.name === "Caderno 9");
  assert.match(nine.color, /^#[0-9a-f]{6}$/i, "uma cor que não é da paleta: a do app");
  assert.match(rep.categories.find((c) => c.name === "Categoria 9").color, /^#[0-9a-f]{6}$/i);
  // o período que não existe aparece pelo nome que veio
  assert.equal(rep.sections.find((s) => s.name === "Solto do Beto").opens, "abre à madrugada");
  const without = reportHtml(annotations(bigHome(), { categoria: "sem", now: NOW }));
  assert.match(without, /<option value="sem" selected>Sem categoria<\/option>/);
});

test("o PDF: os gráficos com «e mais N», o bloco sem folhas e muitas folhas em várias páginas", () => {
  const s = reportPdf(annotations(bigHome(), { now: AFTER })).toString("latin1");
  assert.ok(s.startsWith("%PDF-"));
  assert.match(s, /\(e mais 3\)/);
  assert.match(s, /\(Nenhuma folha escrita neste bloco\.\)/);
  assert.ok((s.match(/\/Type \/Page\b/g) || []).length > 1, "mais de uma página");
});

test("quando abre: sem os horários da casa, o período sem a hora", () => {
  assert.equal(opensText({ periods: ["manha", "noite"], times: ["21:00"] }, undefined), "abre de manhã, à noite e às 21:00");
  assert.equal(opensText({}, undefined), "");
});

test("uma casa sem as listas (um arquivo antigo): o relatório vazio, sem quebrar", () => {
  const rep = annotations({}, { now: NOW });
  assert.deepEqual([rep.sections, rep.categories, rep.blocks, rep.total], [[], [], [], 0]);
  assert.match(reportHtml(rep), /<p class="empty-text">O relatório aparece quando houver folhas escritas\.<\/p>/); // Era «Nenhum bloco.»
  assert.deepEqual(emojisOf({ sections: [{ name: "Ana", pages: [{}] }] }), []);
  assert.deepEqual(emojisOf({ sections: [{ name: "Ana 🍕", pages: [{ title: "☕", text: null, body: ["🎉"] }] }] }).sort(), ["☕", "🍕", "🎉"].sort());
});

/** O que está escrito no PDF, com a altura de cada pedaço: [{y, x, texto}]. */
const written = (rep) => [...reportPdf(rep).toString("latin1").matchAll(/ ([\d.-]+) ([\d.-]+) Td \(((?:[^()\\]|\\.)*)\) Tj/g)].map((m) => ({ x: Number(m[1]), y: Number(m[2]), texto: m[3] }));

test("no PDF, a folha escrita num parágrafo só passa para a página seguinte, sem perder o fim", () => {
  const text = Array.from({ length: 1500 }, (_, i) => `palavra${i}`).join(" ");
  const data = { blocks: [{ id: "diario00001", name: "Diário", color: "azul", order: 0, created: NOW, updated: NOW }], pages: [{ id: "pg000000001", block: "diario00001", text, created: NOW, updated: NOW }] };
  const lines = written(annotations(data, { now: NOW, ordem: ["blocos"] })).filter((l) => l.texto.includes("palavra"));
  assert.equal(lines.map((l) => l.texto).join(" ").split(" ").length, 1500);
  assert.deepEqual(lines.filter((l) => l.y < 64), [], "nada embaixo do pé da página");
});

test("no PDF, o nome comprido do bloco e o que se diz dele saem inteiros, dentro da folha", () => {
  const name = `Obra do apartamento da praia: ${"orçamentos, prazos e fornecedores, ".repeat(4)}fim`;
  const block = { id: "obrapraia01", name, color: "azul", owner: "Ana", category: "casa000001", periods: ["manha", "tarde", "noite"], times: ["07:00", "09:30", "15:00"], order: 0, created: NOW, updated: NOW };
  const data = { categories: [{ id: "casa000001", name: "Reformas e manutenção da casa", color: "azul", order: 0 }], blocks: [block], pages: [] };
  const lines = written(annotations(data, { now: NOW, ordem: ["blocos"] }));
  const text = lines.map((l) => l.texto).join(" ");
  assert.match(text, /Obra do apartamento.*fornecedores, fim/);
  assert.match(text, /de Ana .*\\340 noite, .*07:00, .*15:00/);
  assert.ok(!lines.some((l) => /Obra.*fim/.test(l.texto)), "em mais de uma linha: numa só, passava da margem");
});
