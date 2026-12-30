"""O Relatório para o seguro (Relatório › Filtros › Tipo): num roubo ou incêndio, a seguradora pede a lista com a foto, o valor e a nota. Só
os itens da casa a partir de um valor, do mais caro para o mais barato; depois o total e, no fim, as notas anexadas em imagem, uma por
página (as que são PDF, só o nome). A tela mostra o mesmo (o view_safe), com as mesmas contas.

Num Home Assistant pequeno, com muitas fotos: o arquivo é gravado aos poucos, com uma imagem de cada vez na memória, e a foto do item é a
miniatura. Uma nota tem até 15 MB, e o servidor não mexe em imagem (só a biblioteca padrão): ela entra numa cópia menor, que a tela faz
antes de baixar e fica no tmp (o small_invoice do attachments.py). Sem a cópia, só o nome."""
from shared import pdf_parts
import os
import itertools
import re
import shutil
import zlib
from datetime import datetime

from shared import pdf
from shared.pdf_tags import catalog
from reports import report_inventaria as report
from reports.report_inventaria import FG, LIN, LIN2, M, MUT

MINIMUM, MAXIMUM = 500, 10_000_000  # a partir de quanto: o de início e o maior que se escolhe
PHOTO = 84  # o lado da foto de cada item, em pontos
LABEL = 66  # a coluna dos nomes (Marca, Modelo...)
TOTAL = 40  # a linha do total
IMAGE_LIST = 60 * 1024 * 1024  # as notas até aqui: um arquivo maior ninguém consegue mandar
# o que a leitura de uma nota escreve nos detalhes (Nota fiscal · EAN … · LOJA · DIA; nas antigas, Cupom fiscal ou NF-e) e o que o Ler com a
# IA de um anexo escreve
INVOICE_ROW = re.compile(r"^(?:Nota fiscal|Cupom fiscal|NF-e)(?: · EAN \d+)?(?: · (.+?))??(?: · (\d{2}/\d{2}/\d{4}))?\s*$", re.M)
STORE_ROW = re.compile(r"^Loja: (.+?)\s*$", re.M)
NO_STORE = "Estabelecimento"  # o que o nfce.py põe quando a nota não diz de quem é


def purchase(it) -> tuple:
    """(a loja, o dia) da compra, quando o app sabe. O dia é o da nota lida ou o do valor, se foi o Ler com a IA de um anexo
    que o gravou (à meia-noite); o valor digitado leva a hora em que foi digitado, que não é a da compra."""
    det, at = str(it.get("details") or ""), str(it.get("valueAt") or "")
    note, store = INVOICE_ROW.search(det), STORE_ROW.search(det)
    return ((note and note[1] != NO_STORE and note[1]) or (store and store[1]) or "",
            (note and note[2]) or (f"{at[8:10]}/{at[5:7]}/{at[:4]}" if at[11:19] == "00:00:00" else ""))


def data(items, where, minimum=MINIMUM, notes_list=lambda it: [], now=None, full=None, site=lambda url: ""):
    """O que vai no relatório. itens: os da casa, com o valor que conta (o de hoje, com a depreciação do GerencIA); onde(it):
    (o código, o cômodo); notas(it): os anexos que são nota; cheio: {id: o valor gravado}, só com a depreciação ligada."""
    now = now or datetime.now()
    item_list = sorted((i for i in items if (i.get("value") or 0) >= minimum), key=lambda i: (-i["value"], where(i)[0]))
    out, image_list = [], []
    for it in item_list:
        (code_id, living_room), (store, day), my_list, photo = where(it), purchase(it), notes_list(it), (it.get("photos") or [None])[0]
        was, at, q = (full or {}).get(it["id"], it["value"]), str(it.get("valueAt") or it.get("createdAt") or ""), report.qty_count(it.get("qty"))
        out.append({
            "nome": it.get("name") or "", "onde": f"{code_id} · {living_room}", "valor": it["value"], "foto": photo,
            "era": f"{report.brl(was)} em {at[8:10]}/{at[5:7]}/{at[:4]}" if abs(was - it["value"]) >= 0.005 and at else "",
            "pares": [(k, v) for k, v in (("Marca", it.get("brand")), ("Modelo", it.get("model")), ("Comprado em", day), ("Loja", store),
                                          ("Quantidade", "" if q == "1" else q)) if v],
            "notas": [a["nome"] for a in my_list],
            "ilustra": site((it.get("photoSrc") or {}).get(photo) or "") if photo else "",
        })
        image_list += [{"titulo": it.get("name") or "", "sub": f"{code_id} · {a['nome']}", "file": a["file"]} for a in my_list if a["tipo"] != "application/pdf"]
    total = sum(i["value"] for i in item_list)
    return {
        "dia": now.strftime("%Y-%m-%d"), "itens": out, "imagens": image_list, "total": total,
        "linha": f"Para o seguro · a partir de {report.brl(minimum)}" + (" · valor de hoje" if full is not None else "")
                 + f" · {now:%d/%m/%Y} às {now:%H:%M}",
        "numeros": [("Total", report.brl(total, False)), ("Itens", report._thousands(len(item_list)))],
        "vazio": f"Nenhum item a partir de {report.brl(minimum)}.",
    }


def file_name(d):
    return f"inventario-seguro-{d['dia']}.pdf"


class FileDocument(pdf.Document):
    """O Documento do pdf.py (igual nos apps) gravado direto num arquivo: de cada imagem fica só o caminho, e ela é lida na hora
    de gravar. O arquivo sai marcado para o leitor de tela, como o do pdf.py (pdf_tags.py)."""

    def photo(self, x, y, w, h, full_path, radius=0) -> bool:
        """O imagem do Documento com um arquivo; False se ele não for um JPG."""
        with open(full_path, "rb") as f:
            if not self.image(x, y, w, h, f.read(), radius):
                return False
        if isinstance(self.image_list[-1][0], bytes):  # uma nova (a mesma imagem duas vezes entra uma vez só)
            self.image_list[-1] = (full_path, self.image_list[-1][1])
        return True

    def writes(self, f):
        """O mesmo arquivo do bytes, um objeto de cada vez; o 1 (o catálogo) e o 2 (a lista das páginas) vão depois delas."""
        where = {}

        def obj(n, *parts):
            where[n] = f.tell()
            f.write(b"%d 0 obj\n" % n)
            for p in parts:
                if isinstance(p, str):
                    with open(p, "rb") as im:
                        shutil.copyfileobj(im, f)
                else:
                    f.write(p)
            f.write(b"\nendobj\n")
            return n
        f.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        for n, source in ((3, b"Helvetica /Encoding /WinAnsiEncoding"), (4, b"Helvetica-Bold /Encoding /WinAnsiEncoding"), (5, b"Symbol")):
            obj(n, b"<< /Type /Font /Subtype /Type1 /BaseFont /" + source + b" >>")
        n = 5
        for full_path, (iw, ih, comp) in self.image_list:
            n += 1
            cs = {1: "/DeviceGray", 3: "/DeviceRGB", 4: "/DeviceCMYK /Decode [1 0 1 0 1 0 1 0]"}[comp]
            obj(n, (f"<< /Type /XObject /Subtype /Image /Width {iw} /Height {ih} /ColorSpace {cs} /BitsPerComponent 8 "
                    f"/Filter /DCTDecode /Length {os.path.getsize(full_path)} >>\nstream\n").encode("ascii"), full_path, b"\nendstream")
        xobj = (" /XObject << " + " ".join(f"/Im{k + 1} {k + 6} 0 R" for k in range(len(self.image_list))) + " >>") if self.image_list else ""
        child_list = []
        for k, ops in enumerate(self.pages):
            content = zlib.compress(self.tags.content(k, ops))
            obj(n + 1, b"<< /Length %d /Filter /FlateDecode >>\nstream\n" % len(content), content, b"\nendstream")
            obj(n + 2, (f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {self.dimension[0]:.2f} {self.dimension[1]:.2f}] /Resources << /Font "
                        f"<< /F1 3 0 R /F2 4 0 R /F3 5 0 R >>{xobj} >> /Contents {n + 1} 0 R /StructParents {k} /Tabs /S >>").encode("ascii"))
            n += 2
            child_list.append(n)
        obj(2, f"<< /Type /Pages /Kids [{' '.join(f'{k} 0 R' for k in child_list)}] /Count {len(child_list)} >>".encode("ascii"))
        numbers = itertools.count(n + 1)
        obj(1, catalog(self.tags.write(lambda: next(numbers), obj, child_list)))
        n = obj(next(numbers), b"<< /Title (" + pdf._text_of_pdf(self.title) + b") /Producer (" + pdf._text_of_pdf(self.author) + b") >>")
        xref = f.tell()
        f.write(b"xref\n0 %d\n0000000000 65535 f \n" % (n + 1) + b"".join(b"%010d 00000 n \n" % where[k] for k in range(1, n + 1)))
        f.write(b"trailer\n<< /Size %d /Root 1 0 R /Info %d 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (n + 1, n, xref))


def rows(text, wid, letter, strong=False, until=0) -> list:
    """O quebrar do pdf.py, com a palavra maior que a linha partida (o nome de um arquivo, um modelo) e, com ate, no máximo esse
    número de linhas (a última com "…")."""
    out = []
    for t in pdf.break_text(text, wid, letter, strong):
        while len(t) > 1 and pdf.width(t, letter, strong) > wid:
            n = next((n for n in range(len(t) - 1, 1, -1) if pdf.width(t[:n], letter, strong) <= wid), 1)
            out.append(t[:n])
            t = t[n:]
        out.append(t)
    return out if not until or len(out) <= until else [*out[:until - 1], pdf.cut(" ".join(out[until - 1:]), wid, letter, strong)]


def block(it, wid) -> tuple:
    """O texto de um item, ao lado da foto: [(x, y, texto, letra, negrito, cor, alinhar)], a contar do alto à esquerda, e a altura."""
    value = report.brl(it["valor"])
    ops = [(wid, 12, value, 13, True, FG, "direita")] + ([(wid, 25, it["era"], 8, False, MUT, "direita")] if it["era"] else [])
    y = 12
    for t in rows(it["nome"], wid - 14 - max(pdf.width(value, 13, True), pdf.width(it["era"], 8)), 12, True, 3):
        ops.append((0, y, t, 12, True, FG, "esquerda"))
        y += 14.5
    ops.append((0, y, it["onde"], 9, False, MUT, "esquerda"))
    y += 17
    half_hour = (wid - 16) / 2
    pairs = [[(c * (half_hour + 16), k, v, half_hour, 4) for c, (k, v) in enumerate(it["pares"][i:i + 2])] for i in range(0, len(it["pares"]), 2)]
    if it["notas"]:
        pairs.append([(0, "Nota" if len(it["notas"]) == 1 else "Notas", ", ".join(it["notas"]), wid, 0)])
    for pair in pairs:
        top_edge = 1
        for x, name, text, w, until in pair:
            ops.append((x, y, name, 9, False, MUT, "esquerda"))
            broken = rows(text, w - LABEL, 9.5, until=until)
            ops += [(x + LABEL, y + k * 12, t, 9.5, False, FG, "esquerda") for k, t in enumerate(broken)]
            top_edge = max(top_edge, len(broken))
        y += top_edge * 12 + 3
    if it["ilustra"]:
        ops.append((0, y, f"Foto ilustrativa, de {it['ilustra']}", 8.5, False, MUT, "esquerda"))
        y += 14
    return ops, max(PHOTO, y - 10)


def write(f, d, color="", ink=None, photo=lambda name: None, note=lambda file: None):
    """O PDF, gravado em f. foto(nome) e nota(arquivo): o caminho do JPG, ou None (sem a foto, o quadro cinza; sem a nota, só o
    nome dela no item)."""
    A, T = report.app_colors(color, ink)
    doc = FileDocument("Relatório para o seguro · InventarIA", "InventarIA")
    W, end = doc.page_width - 2 * M, report.page_end(doc)
    y = report.header(doc, d["linha"], A, T)
    if d["itens"]:
        y = report.boards(doc, y, d["numeros"], A, T)
    else:
        doc.text(M, y + 12, d["vazio"], 11, False, MUT)
    for k, it in enumerate(d["itens"]):
        ops, h = block(it, W - PHOTO - 14)
        name = [op for op in ops if op[3] == 12]  # o nome do item é o título; o resto, uma frase só
        if y + h + 22 + (TOTAL if k == len(d["itens"]) - 1 else 0) > end:  # o total fica com o último item
            y = report.new_page(doc)
        p = photo(it["foto"]) if it["foto"] else None
        doc.begin("Figure", alt=f"Foto de {it['nome']}")
        with_photo = p and doc.photo(M, y, PHOTO, PHOTO, p, 8)
        doc.end()
        if not with_photo:
            doc.rectangle(M, y, PHOTO, PHOTO, background=LIN2, radius=8)
            doc.icon_name(M + PHOTO / 2 - 13, y + PHOTO / 2 - 13, 26, report.ICON_SET["image"], MUT)
        for tag, parts in (("H2", name), ("P", [op for op in ops if op not in name])):
            with doc.tag(tag):
                for dx, dy, t, letter, strong, color_t, align in parts:
                    doc.text(M + PHOTO + 14 + dx, y + dy, t, letter, strong, color_t, align)
        y += h + 11
        doc.row(M, y, M + W, y, LIN, 0.8)
        y += 11
    if d["itens"]:
        with doc.tag("P"):
            doc.text(M, y + 14, "Total", 13, True, FG)
            doc.text(M + W, y + 14, report.brl(d["total"]), 15, True, FG, "direita")

    # as notas em imagem: uma por página, inteira, com o nome do item
    weight, outside = 0, 0
    for n in d["imagens"]:
        p = note(n["file"])
        if not p:
            continue
        weight += os.path.getsize(p)
        if weight > IMAGE_LIST:
            outside += 1
            continue
        with open(p, "rb") as im:
            info = pdf.jpeg_info(im.read())
        if not info:
            continue
        y = report.new_page(doc)
        doc.text(M, y + 12, pdf.cut(n["titulo"], W, 14, True), 14, True, FG, tag="H2")
        doc.text(M, y + 27, pdf.cut(n["sub"], W, 9), 9, False, MUT)
        y += 38
        esc = min(W / info[0], (end - y) / info[1], 1)  # sem aumentar uma imagem pequena
        w, h = info[0] * esc, info[1] * esc
        with doc.tag("Figure", alt=f"A nota em imagem: {n['titulo']}"):
            doc.photo(M + (W - w) / 2, y, w, h, p)
        doc.rectangle(M + (W - w) / 2, y, w, h, border=LIN)
    if outside:
        y = report.new_page(doc)
        doc.text(M, y + 12, report.plural(outside, "nota não coube", "notas não couberam") + " neste arquivo. O nome de cada uma está no item.", 11, False, MUT)
    pdf_parts.foot(doc, report.M, doc.page_width - report.M, A, T)
    doc.writes(f)
