// As marcas de acessibilidade do PDF: a árvore que o leitor de tela lê (títulos em níveis, parágrafos, tabelas com cabeçalho, figuras com texto) e o que é
// só enfeite. Nada disto muda o desenho. É o par do shared/python/pdf_tags.py; quem usa é o pdf.js: o texto sem marca é um parágrafo, e as linhas, os
// retângulos e os ícones são enfeite. Quem desenha diz o resto:
//
//   pdf.text(x, y, "Gastos", { tag: "H2" });
//   pdf.tag("Table", () => { pdf.tag("TR", { cell: "TH" }, () => …); pdf.tag("TR", () => …); });   cada texto do TR vira uma célula
//   pdf.tag("Figure", { alt: "Saldo: janeiro, R$ 100" }, () => …);                                  o desenho todo, com as letras dele
//   pdf.begin("LI"); … pdf.end();                                                                    o mesmo, num laço comprido
//   pdf.artifact(() => …);                                                                         o pé da página: o leitor de tela pula

const GROUPS = new Set(["Document", "Sect", "Table", "TR", "L", "LI"]); // o que só junta outras marcas: um texto solto aqui ganha a dele
const ARTIFACT = null;

const element = (role, { alt = "", cell = "TD" } = {}) => ({ role, alt, cell, kids: [] });
/** Tem alguma coisa desenhada dentro dela: um filho é outra marca ou {page, id}. */
const isFull = (e) => e.kids.some((k) => (k.role ? isFull(k) : true));

/** Um texto do PDF em UTF-16, para as letras que a página não precisa desenhar. */
export function unicodeString(text) {
  const b = Buffer.from(`\ufeff${text}`, "utf16le");
  return `<${b.swap16().toString("hex").toUpperCase()}>`;
}

export class Tags {
  constructor() {
    this.root = element("Document");
    this.open = [this.root]; // as marcas abertas, da raiz para dentro
    this.pages = new Map(); // em cada página (a lista dos pedaços dela): a marca de cada pedaço e a dona de cada número
  }

  newPage(ops) {
    this.pages.set(ops, { marks: [], owners: [], index: this.pages.size });
  }

  begin(role, options = {}) {
    const here = this.open.at(-1);
    const e = here === ARTIFACT || role === ARTIFACT ? ARTIFACT : element(role, options);
    if (e) here.kids.push(e);
    this.open.push(e);
  }

  end() {
    this.open.pop();
  }

  tag(role, options, draw) {
    const [opts, run] = typeof options === "function" ? [{}, options] : [options, draw];
    this.begin(role, opts);
    try {
      run();
    } finally {
      this.end();
    }
  }

  /** O texto daqui já tem a marca dele (um P, uma célula aberta, uma figura), ou é enfeite. */
  isLeaf() {
    const here = this.open.at(-1);
    return here === ARTIFACT || !GROUPS.has(here.role);
  }

  /** A marca que um texto solto ganha aqui. */
  leafRole() {
    const here = this.open.at(-1);
    return here.role === "TR" ? here.cell : "P";
  }

  /** A marca do pedaço que acaba de entrar na página (role: a dele, quando não é a de um parágrafo). */
  put(ops, isText, role = "") {
    const page = this.pages.get(ops);
    const here = this.open.at(-1);
    if (here === ARTIFACT || !(isText || here.role === "Figure")) return void page.marks.push({ of: ARTIFACT });
    let owner = here;
    if (here.role !== "Figure" && (GROUPS.has(here.role) || role)) {
      owner = element(role || this.leafRole());
      here.kids.push(owner);
    }
    let mark = page.marks.at(-1);
    if (!mark || mark.of !== owner) {
      mark = { of: owner, id: page.owners.length };
      page.owners.push(owner);
      owner.kids.push({ page: page.index, id: mark.id });
    }
    page.marks.push(mark);
  }

  /** O conteúdo da página, com cada pedaço dentro da marca dele. */
  content(ops) {
    const out = [];
    let before = null;
    const { marks } = this.pages.get(ops);
    ops.forEach((op, i) => {
      const mark = marks[i];
      if (!before || mark.of !== before.of || mark.id !== before.id) {
        if (before) out.push("EMC");
        out.push(mark.of === ARTIFACT ? "/Artifact BMC" : `/${mark.of.role} <</MCID ${mark.id}>> BDC`);
        before = mark;
      }
      out.push(op);
    });
    if (before) out.push("EMC");
    return out.join("\n");
  }

  /** Os objetos da árvore: reserve() guarda um número, fill(número, texto) o preenche e pages são os números das páginas. Devolve o da raiz. */
  write(reserve, fill, pages) {
    const root = reserve();
    const numbers = new Map();
    const number = (e) => {
      numbers.set(e, reserve());
      for (const k of e.kids) if (k.role && isFull(k)) number(k);
    };
    const write = (e, parent) => {
      const home = e.kids.find((k) => !k.role)?.page;
      const kids = e.kids.filter((k) => !k.role || isFull(k)).map((k) => {
        if (!k.role) return k.page === home ? String(k.id) : `<< /Type /MCR /Pg ${pages[k.page]} 0 R /MCID ${k.id} >>`;
        write(k, numbers.get(e));
        return `${numbers.get(k)} 0 R`;
      });
      const extra = [home === undefined ? "" : ` /Pg ${pages[home]} 0 R`, e.alt ? ` /Alt ${unicodeString(e.alt)}` : "", e.role === "TH" ? " /A << /O /Table /Scope /Column >>" : ""].join("");
      fill(numbers.get(e), `<< /Type /StructElem /S /${e.role} /P ${parent} 0 R${extra} /K [${kids.join(" ")}] >>`);
    };
    number(this.root);
    write(this.root, root);
    const lists = [...this.pages.values()].map(({ owners }) => {
      const list = reserve();
      fill(list, `[${owners.map((e) => `${numbers.get(e)} 0 R`).join(" ")}]`);
      return list;
    });
    fill(root, `<< /Type /StructTreeRoot /K [${numbers.get(this.root)} 0 R] /ParentTree << /Nums [${lists.map((l, i) => `${i} ${l} 0 R`).join(" ")}] >> /ParentTreeNextKey ${lists.length} >>`);
    return root;
  }
}
