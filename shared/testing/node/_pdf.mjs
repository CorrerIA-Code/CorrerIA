// Lê as marcas de acessibilidade de um PDF feito pelo pdf.js, como um leitor de tela (não é um arquivo de teste; o par do pdf_reader.py):
//
//   readTags(buffer) → { tree: [["H1", "Relatório"], ["Table", [["TR", [["TH", "Item"], …]], …]], ["Figure", "o texto alternativo"]],
//                        flat: [["H1", "Relatório"], …], roles: Set, loose: [], catalog }
//   problems(buffer) → o que o leitor de tela não teria: [] num relatório certo
//   drawing(buffer)  → o arquivo em texto, sem as marcas: só os comandos do desenho
const MARK = /\/(\w+) (?:<<\/MCID (\d+)>> BDC|BMC)|\bEMC\b|\(((?:[^()\\]|\\.)*)\) Tj/g;

function markedText(body) {
  const start = body.indexOf("stream\n") + 7;
  const stream = body.slice(start, start + Number(/\/Length (\d+)/.exec(body)[1]));
  const texts = new Map(), loose = [];
  let here = null;
  for (const m of stream.matchAll(MARK)) {
    if (m[0] === "EMC") here = null;
    else if (m[1]) here = m[2] === undefined ? "artifact" : Number(m[2]);
    else if (here === null) loose.push(m[3]);
    else if (here !== "artifact") texts.set(here, [...(texts.get(here) || []), m[3].replace(/\\([0-7]{3})|\\(.)/g, (_, octal, c) => (octal ? Buffer.from([parseInt(octal, 8)]).toString("latin1") : c))]);
  }
  return { texts: new Map([...texts].map(([k, v]) => [k, v.join(" ")])), loose };
}

const flatten = (tree) => tree.flatMap(([role, inside]) => (typeof inside === "string" ? [[role, inside]] : [[role, ""], ...flatten(inside.filter(Array.isArray))]));

export function readTags(buffer) {
  const objects = new Map([...buffer.toString("latin1").matchAll(/(?:^|\n)(\d+) 0 obj\n([^]*?)\nendobj/g)].map((m) => [Number(m[1]), m[2]]));
  const pages = new Map(), loose = [], roles = new Set();
  for (const [id, body] of objects) {
    if (!/\/Type \/Page /.test(body)) continue;
    const page = markedText(objects.get(Number(/\/Contents (\d+)/.exec(body)[1])));
    pages.set(id, page.texts);
    loose.push(...page.loose);
  }
  const catalog = [...objects.values()].find((b) => b.includes("/Type /Catalog"));
  const element = (id) => {
    const body = objects.get(id), role = /\/S \/(\w+)/.exec(body)[1];
    roles.add(role);
    const alt = /\/Alt <([0-9A-F]+)>/.exec(body);
    if (alt) return [role, Buffer.from(alt[1], "hex").swap16().toString("utf16le").slice(1)];
    const home = Number(/\/P \d+ 0 R \/Pg (\d+)/.exec(body)?.[1]);
    const kids = [...(/\/K \[([^]*)\] >>$/.exec(body)[1]).matchAll(/<< \/Type \/MCR \/Pg (\d+) 0 R \/MCID (\d+) >>|(\d+) 0 R|(\d+)/g)]
      .map((m) => (m[3] ? element(Number(m[3])) : pages.get(Number(m[1] || home)).get(Number(m[2] || m[4])) || ""));
    return [role, kids.every((k) => typeof k === "string") ? kids.filter(Boolean).join(" ") : kids];
  };
  const [, tree] = element(Number(/\/K \[(\d+)/.exec(objects.get(Number(/\/StructTreeRoot (\d+)/.exec(catalog)[1])))[1]));
  const list = typeof tree === "string" ? [["P", tree]] : tree;
  return { tree: list, flat: flatten(list), roles, loose, catalog };
}

export function problems(buffer) {
  const { tree, flat, loose, catalog } = readTags(buffer);
  const out = loose.map((t) => `texto sem marca: ${t}`);
  if (!catalog.includes("/Lang (pt-BR)")) out.push("sem a língua");
  const levels = flat.filter(([role]) => /^H\d$/.test(role)).map(([role]) => Number(role[1]));
  if (levels.filter((n) => n === 1).length !== 1 || levels[0] !== 1) out.push("o título do documento (H1) não é um só, no começo");
  levels.forEach((n, i) => i && n > levels[i - 1] + 1 && out.push(`do H${levels[i - 1]} para o H${n}`));
  const visit = (nodes) => nodes.forEach(([role, inside]) => {
    if (role === "Figure" && !(typeof inside === "string" && inside.trim())) out.push("figura sem o texto alternativo");
    if (role === "Table" && !flatten([[role, inside]]).some(([r]) => r === "TH")) out.push("tabela sem cabeçalho");
    if (Array.isArray(inside)) visit(inside.filter(Array.isArray));
  });
  visit(tree);
  return out;
}

export const drawing = (buffer) => buffer.toString("latin1").split("\n").filter((l) => !/^(EMC|\/\w+ (BMC|<<\/MCID \d+>> BDC))$/.test(l)).join("\n");
