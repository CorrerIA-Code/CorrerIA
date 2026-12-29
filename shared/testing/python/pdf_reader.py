"""Lê as marcas de acessibilidade de um PDF feito pelo pdf.py ou pelo pdf.js, como um leitor de tela: a árvore, com o texto de cada marca.

  read(bytes).tree        [("H1", "Relatório"), ("Table", [("TR", [("TH", "Item"), …]), …]), ("Figure", "o texto alternativo")]
  read(bytes).roles       {"H1", "P", "Table", …}: os papéis que aparecem
  read(bytes).loose       os textos que ninguém marcou nem disse que são enfeite (tem de ser [])
  read(bytes).catalog     o catálogo, em texto (a língua, o /Marked)
  problems(bytes)         o que o leitor de tela não teria: [] num relatório certo"""
import re
import types
import zlib

MARK = re.compile(rb"/(\w+) (?:<</MCID (\d+)>> BDC|BMC)|\bEMC\b|\(((?:[^()\\]|\\.)*)\) Tj")


def objects(data):
    return {int(m[1]): m[2] for m in re.finditer(rb"(?:^|\n)(\d+) 0 obj\n(.*?)\nendobj", data, re.S)}


def marked_text(body):
    """{número: texto} de uma página e os textos fora de qualquer marca."""
    start = body.index(b"stream\n") + 7
    stream = body[start:start + int(re.search(rb"/Length (\d+)", body)[1])]
    if b"/FlateDecode" in body[:start]:
        stream = zlib.decompress(stream)
    texts, loose, here = {}, [], None
    for m in MARK.finditer(stream):
        if m[0] == b"EMC":
            here = None
        elif m[1]:
            here = int(m[2]) if m[2] else "artifact"
        elif here is None:
            loose.append(m[3])
        elif here != "artifact":
            texts.setdefault(here, []).append(re.sub(rb"\\(.)", rb"\1", m[3]).decode("cp1252", "replace"))
    return {k: " ".join(v) for k, v in texts.items()}, loose


def read(data):
    objs, texts, loose = objects(data), {}, []
    for number, body in objs.items():
        if b"/Type /Page " in body:
            texts[number], more = marked_text(objs[int(re.search(rb"/Contents (\d+)", body)[1])])
            loose += more
    catalog = next(b for b in objs.values() if b"/Type /Catalog" in b)
    roles = set()

    def element(number):
        body = objs[number]
        role = re.search(rb"/S /(\w+)", body)[1].decode()
        roles.add(role)
        page = re.search(rb"/P \d+ 0 R /Pg (\d+)", body)
        alt = re.search(rb"/Alt <([0-9A-F]+)>", body)
        kids = []
        for m in re.finditer(rb"<< /Type /MCR /Pg (\d+) 0 R /MCID (\d+) >>|(\d+) 0 R|(\d+)", re.search(rb"/K \[(.*)\] >>$", body, re.S)[1]):
            if m[3]:
                kids.append(element(int(m[3])))
            else:
                kids.append(texts[int(m[1] or page[1])].get(int(m[2] or m[4]), ""))
        if alt:
            return role, bytes.fromhex(alt[1].decode()).decode("utf-16")
        if all(isinstance(k, str) for k in kids):
            return role, " ".join(k for k in kids if k)
        return role, kids

    root = re.search(rb"/StructTreeRoot (\d+)", catalog)
    tree = element(int(re.search(rb"/K \[(\d+)", objs[int(root[1])])[1]))[1] if root else []
    return types.SimpleNamespace(tree=tree if isinstance(tree, list) else [("P", tree)], roles=roles, loose=loose, catalog=catalog.decode("latin-1"))


def flat(tree):
    """As marcas de um nível só: [(papel, texto)], na ordem de leitura."""
    out = []
    for role, inside in tree:
        out += [(role, inside)] if isinstance(inside, str) else [(role, "")] + flat([k for k in inside if isinstance(k, tuple)])
    return out


def problems(data):
    got = read(data)
    out = [f"texto sem marca: {t}" for t in got.loose]
    if "/Lang (pt-BR)" not in got.catalog:
        out.append("sem a língua")
    levels = [int(role[1]) for role, _ in flat(got.tree) if re.fullmatch(r"H\d", role)]
    if levels.count(1) != 1 or levels[0] != 1:
        out.append("o título do documento (H1) não é um só, no começo")
    out += [f"do H{a} para o H{b}" for a, b in zip(levels, levels[1:]) if b > a + 1]

    def visit(tree):
        for role, inside in tree:
            if role == "Figure" and not (isinstance(inside, str) and inside.strip()):
                out.append("figura sem o texto alternativo")
            if role == "Table" and not any(r == "TH" for r, _ in flat([(role, inside)])):
                out.append("tabela sem cabeçalho")
            if not isinstance(inside, str):
                visit([k for k in inside if isinstance(k, tuple)])
    visit(got.tree)
    return out
