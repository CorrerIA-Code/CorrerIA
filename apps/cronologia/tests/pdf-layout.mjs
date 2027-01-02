// O desenho de um PDF (shared/pdf.js) como uma lista do que foi desenhado e onde, para conferir o que se vê: nenhum texto em cima do outro nem fora da
// página, e cada coisa dentro da caixa dela. watchPdf() no beforeEach e stopPdf() no afterEach.
import assert from "node:assert/strict";
import { Pdf, textWidth } from "../rootfs/app/shared/pdf.js";

export const LEFT = 42;
export const RIGHT = 595.28 - 42; // a folha A4 menos a margem
export const WIDTH = RIGHT - LEFT; // 511,28
export const BOTTOM = 780; // daqui para baixo é o pé da página
const ORIGINAL = {};
let marks, page, depth, outside;

/** Cada coisa desenhada, com a página e a caixa dela: {op, page, x, y, w, h, …}. */
export const watchPdf = () => {
  [marks, page, depth, outside] = [[], 1, 0, 0];
  const P = Pdf.prototype;
  const wrapped = (name, note) => {
    ORIGINAL[name] = P[name];
    P[name] = function (...args) {
      if (!depth) note(...args);
      depth += 1;
      try {
        return ORIGINAL[name].apply(this, args);
      } finally {
        depth -= 1;
      }
    };
  };
  const add = (o) => marks.push({ page, outside: outside > 0, ...o });
  wrapped("text", (x, y, text, { size = 11, bold = false, align = "left" } = {}) => {
    const w = textWidth(String(text), size, bold);
    add({ op: "text", text: String(text), size, bold, align, base: y, at: x, x: align === "right" ? x - w : align === "center" ? x - w / 2 : x, y: y - size * 0.72, w, h: size * 0.92 });
  });
  wrapped("rect", (x, y, w, h, { fill } = {}) => add({ op: "rect", x, y, w, h, fill }));
  wrapped("line", (x1, y1, x2, y2, { width } = {}) => add({ op: "line", width, x: x1, y: y1, w: x2 - x1, h: y2 - y1 }));
  wrapped("iconBox", (x, y, side, _svg, { fill } = {}) => add({ op: "icon", x, y, w: side, h: side, fill }));
  ORIGINAL.begin = P.begin;
  P.begin = function (role, options = {}) {
    if (options.alt) marks.push({ op: "alt", text: options.alt, page, outside: true, x: 0, y: 0, w: 0, h: 0 });
    return ORIGINAL.begin.call(this, role, options);
  };
  wrapped("path", (points) => add({ op: "path", points }));
  ORIGINAL.addPage = P.addPage;
  P.addPage = function (...args) {
    if (marks.length) page += 1;
    return ORIGINAL.addPage.apply(this, args);
  };
  ORIGINAL.artifact = P.artifact;
  P.artifact = function (run) {
    outside += 1;
    try {
      return ORIGINAL.artifact.call(this, run);
    } finally {
      outside -= 1;
    }
  };
};
export const stopPdf = () => Object.assign(Pdf.prototype, ORIGINAL);
/** Outro PDF no mesmo teste: esquece o que já foi desenhado. */
export const forget = () => {
  marks.length = 0;
  page = 1;
};
export const drawn = () => marks;
export const pages = () => page;

export const texts = () => marks.filter((m) => m.op === "text");
export const body = () => marks.filter((m) => !m.outside && m.y < BOTTOM);
export const said = (t) => texts().find((m) => m.text === t) || assert.fail(`não achei «${t}» em ${texts().map((m) => m.text).join(" / ")}`);
export const alt = () => marks.find((m) => m.op === "alt").text;
export const near = (a, b, why = "", slack = 0.6) => assert.ok(Math.abs(a - b) <= slack, `${why}: ${a} e ${b}`);
export const inside = (a, b) => a.x >= b.x && a.x + a.w <= b.x + b.w + 0.1 && a.y >= b.y && a.y + a.h <= b.y + b.h;
export const touches = (a, b) => a.page === b.page && a.x < b.x + b.w - 0.1 && b.x < a.x + a.w - 0.1 && a.y < b.y + b.h - 0.1 && b.y < a.y + a.h - 0.1;

/** O que vale em toda página: dentro da margem, um texto fora do outro e fora das barras, e nada no pé. */
export function tidy() {
  const list = body();
  for (const m of list) {
    if (m.op === "path") continue;
    assert.ok(m.x >= LEFT - 0.1 && m.x + m.w <= RIGHT + 0.1, `fora da margem: ${m.text || m.op} ${m.x} a ${m.x + m.w}`);
    assert.ok(m.y >= LEFT - 0.1 && m.y + m.h <= BOTTOM + 1, `fora da altura: ${m.text || m.op} ${m.y}`);
  }
  const words = list.filter((m) => m.op === "text");
  const bars = list.filter((m) => m.op === "rect" && m.h < 70); // (as de 74 e 76 são as caixas, com texto dentro)
  const icons = list.filter((m) => m.op === "icon");
  const lines = list.filter((m) => m.op === "line" && m.w > 100); // (o traço da esquecida fica dentro do quadrado)
  words.forEach((a, i) => {
    for (const b of words.slice(i + 1)) assert.ok(!touches(a, b), `«${a.text}» em cima de «${b.text}»`);
    for (const b of [...bars, ...icons, ...lines.map((l) => ({ ...l, h: 0.5 }))]) assert.ok(!touches(a, b), `«${a.text}» em cima de ${b.op} (${b.x}, ${b.y})`);
  });
  for (const b of bars) for (const o of [...icons, ...lines]) assert.ok(!touches(b, { ...o, h: Math.max(o.h, 0.5) }), `${b.op} em cima de ${o.op}`);
  // e sem buraco: numa página, entre uma linha e a seguinte nunca sobra um quarto de página
  for (const p of new Set(list.map((m) => m.page))) {
    const tops = list.filter((m) => m.page === p && m.op !== "path").sort((a, b) => a.y - b.y);
    let end = tops[0].y;
    for (const m of tops) {
      assert.ok(m.y - end < 60, `buraco de ${m.y - end} antes de ${m.text || m.op}`);
      end = Math.max(end, m.y + m.h);
    }
  }
}
