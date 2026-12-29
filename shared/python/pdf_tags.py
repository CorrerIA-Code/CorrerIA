"""As marcas de acessibilidade do PDF: a árvore que o leitor de tela lê (títulos em níveis, parágrafos, tabelas com cabeçalho, figuras com texto) e
o que é só enfeite. Nada disto muda o desenho: cada pedaço da página ganha um número, e a árvore diz a que ele pertence.

O pdf.Documento usa sozinho: o texto sem marca é um parágrafo; as linhas, os retângulos e os ícones são enfeite. Quem desenha diz o resto:

    doc.texto(x, y, "Gastos", 14, True, tag="H2")
    with doc.tag("Table"):
        with doc.tag("TR", cell="TH"):   # cada texto vira uma célula de cabeçalho
            …
        with doc.tag("TR"):              # aqui, uma célula comum
            …
    with doc.tag("Figure", alt="Saldo: janeiro, R$ 100; fevereiro, R$ 120"):
        …                                # o desenho todo, com as letras dele
    with doc.artifact():                 # o pé da página: o leitor de tela pula
    doc.begin("LI"); …; doc.end()        # o mesmo que o with, num laço comprido

Só biblioteca padrão."""
import contextlib

GROUPS = {"Document", "Sect", "Table", "TR", "L", "LI"}  # o que só junta outras marcas: um texto solto aqui ganha a dele
ARTIFACT = None


class Element:
    """Uma marca da árvore: o papel, os filhos (outras marcas ou (página, número)) e o que ela diz (o texto alternativo, as colunas)."""

    def __init__(self, role, alt="", cell="TD"):
        self.role, self.alt, self.cell, self.kids = role, alt, cell, []
        self.blank = False  # uma célula sem texto: fica, para as colunas não andarem

    def full(self):
        """Tem alguma coisa desenhada dentro dela."""
        return self.blank or any(isinstance(k, tuple) or k.full() for k in self.kids)


class Tags:
    """A árvore de um documento e a marca de cada pedaço das páginas."""

    def __init__(self):
        self.root = Element("Document")
        self.open = [self.root]  # as marcas abertas, da raiz para dentro
        self.pages = []  # em cada página: [(marca ou ARTIFACT, número)], um por pedaço desenhado
        self.owners = []  # em cada página: a marca de cada número

    def new_page(self):
        self.pages.append([])
        self.owners.append([])

    def begin(self, *roles, alt="", cell="TD"):
        """Abre uma marca, ou uma dentro da outra («L», «LI»…); None: enfeite."""
        for role in roles:
            element = ARTIFACT if role is None or self.open[-1] is ARTIFACT else Element(role, alt, cell)
            if element:
                self.open[-1].kids.append(element)
            self.open.append(element)

    def end(self, count=1):
        del self.open[-count:]

    @contextlib.contextmanager
    def tag(self, *roles, alt="", cell="TD"):
        self.begin(*roles, alt=alt, cell=cell)
        try:
            yield
        finally:
            self.end(len(roles))

    def artifact(self):
        return self.tag(None)

    def blank_cell(self):
        """O lugar de uma célula sem texto, dentro de uma linha da tabela."""
        here = self.open[-1]
        if here is not ARTIFACT and here.role == "TR":
            cell = Element(here.cell)
            cell.blank = True
            here.kids.append(cell)

    def put(self, page, is_text, role=None):
        """A marca do pedaço que acaba de entrar na página (role: a dele, quando não é a de um parágrafo)."""
        here = self.open[-1]
        if here is ARTIFACT or not (is_text or here.role == "Figure"):
            self.pages[page].append((ARTIFACT, None))
            return
        if here.role != "Figure" and (here.role in GROUPS or role):
            element = Element(role or (here.cell if here.role == "TR" else "P"))
            here.kids.append(element)
        else:
            element = here
        last = self.pages[page][-1] if self.pages[page] else (ARTIFACT, None)
        if last[0] is not element:
            last = (element, len(self.owners[page]))
            self.owners[page].append(element)
            element.kids.append((page, last[1]))
        self.pages[page].append(last)

    def content(self, page, ops):
        """O conteúdo da página, com cada pedaço dentro da marca dele."""
        out, before = [], ()
        for mark, op in zip(self.pages[page], ops):
            if mark != before:
                if before:
                    out.append(b"EMC")
                out.append(b"/Artifact BMC" if mark[0] is ARTIFACT else b"/%s <</MCID %d>> BDC" % (mark[0].role.encode("ascii"), mark[1]))
                before = mark
            out.append(op)
        return b"\n".join([*out, b"EMC"] if before else out)

    def write(self, reserve, fill, pages):
        """Os objetos da árvore: reserve() guarda um número, fill(número, conteúdo) o preenche e pages são os números das páginas. Devolve o da raiz."""
        root, numbers = reserve(), {}

        def number(element):
            numbers[id(element)] = reserve()
            for k in element.kids:
                if isinstance(k, Element) and k.full():
                    number(k)

        def write(element, parent):
            home = next((k[0] for k in element.kids if isinstance(k, tuple)), None)
            kids = []
            for k in element.kids:
                if isinstance(k, Element):
                    if k.full():
                        kids.append(f"{numbers[id(k)]} 0 R")
                        write(k, numbers[id(element)])
                else:
                    kids.append(str(k[1]) if k[0] == home else f"<< /Type /MCR /Pg {pages[k[0]]} 0 R /MCID {k[1]} >>")
            extra = f" /Pg {pages[home]} 0 R" if home is not None else ""
            if element.alt:
                extra += " /Alt " + unicode_string(element.alt)
            if element.role == "TH":
                extra += " /A << /O /Table /Scope /Column >>"
            fill(numbers[id(element)], f"<< /Type /StructElem /S /{element.role} /P {parent} 0 R{extra} /K [{' '.join(kids)}] >>".encode("ascii"))

        number(self.root)
        write(self.root, root)
        lists = []
        for owners in self.owners:
            lists.append(reserve())
            fill(lists[-1], ("[" + " ".join(f"{numbers[id(e)]} 0 R" for e in owners) + "]").encode("ascii"))
        nums = " ".join(f"{i} {n} 0 R" for i, n in enumerate(lists))
        fill(root, f"<< /Type /StructTreeRoot /K [{numbers[id(self.root)]} 0 R] /ParentTree << /Nums [{nums}] >> /ParentTreeNextKey {len(lists)} >>".encode("ascii"))
        return root


def catalog(root):
    """O catálogo do arquivo, com a língua e a árvore de número root."""
    return (f"<< /Type /Catalog /Pages 2 0 R /Lang (pt-BR) /MarkInfo << /Marked true >> /StructTreeRoot {root} 0 R "
            "/ViewerPreferences << /DisplayDocTitle true >> >>").encode("ascii")


def unicode_string(text):
    """Um texto do PDF em UTF-16, para as letras que a página não precisa desenhar."""
    return "<" + (b"\xfe\xff" + str(text).encode("utf-16-be")).hex().upper() + ">"
