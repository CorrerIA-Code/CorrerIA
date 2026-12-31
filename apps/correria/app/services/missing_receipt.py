"""A nota que falta num item do InventarIA, procurada no Gmail de quem pediu. Aqui, sem rede: as procuras (da mais certa para a mais larga),
o que serve de cada e-mail e a ordem dos achados. Quem lê o Gmail é o gov_mailbox.py, e só quando a pessoa toca em Procurar no e-mail.
Nenhuma IA lê a lista: ela mostra só quem mandou, o assunto, o dia e os arquivos."""
import base64
import re
from datetime import date, timedelta

from shared.text import fold_keep_spaces

EACH_QUERY = 40  # os mais novos de cada procura
MAX_READ = 80  # e-mails abertos em cada vez: a procura vai da mais certa para a mais larga, e o que serve vem antes
MAX_BYTES = 10 * 1024 * 1024  # os arquivos de um e-mail, juntos
NOTE_SPEECH = '{"nota fiscal" danfe "nf-e" nfe "cupom fiscal" pedido compra recibo invoice}'
OUT_MARK = "-in:sent -in:chats -in:drafts -category:promotions"
# as palavras que não dizem qual é o produto
BLANKS = set("a o e de da do das dos com sem para por em no na um uma the and for of novo nova kit cor preto preta branco branca cinza azul polegadas litros watts volts bivolt "
             "modelo linha tipo un und".split())
NOTE_RE = re.compile(r"nota\s*fiscal|danfe|\bnf-?e?\b|cupom\s*fiscal|recibo|invoice", re.I)
REQUEST_RE = re.compile(r"pedido|compra|order", re.I)


def words(name, maximum=5):
    """As do nome que servem para procurar: as de letras primeiro (a marca, o que é), sem repetir; as medidas ficam de fora."""
    every_one = [p for p in re.findall(r"[a-z0-9][a-z0-9-]*[a-z0-9]", fold_keep_spaces(name)) if p not in BLANKS]
    letters = [p for p in every_one if len(p) >= 3 and p.isalpha()]
    model_list = [p for p in every_one if len(p) >= 4 and not p.isalpha() and not re.fullmatch(r"\d+(?:[a-z]{1,3})?", p)]  # KD-55X80 sim, 375l não
    return list(dict.fromkeys(letters[:maximum - 1] + model_list[:1] + letters[maximum - 1:]))[:maximum]


def queries(name, store="", day=""):
    """As procuras do Gmail, da mais certa para a mais larga."""
    ps, stores = words(name), words(store, 2)
    try:
        d = date.fromisoformat(str(day or ""))
        near = f"after:{(d - timedelta(days=10)).strftime('%Y/%m/%d')} before:{(d + timedelta(days=45)).strftime('%Y/%m/%d')}"
    except ValueError:
        near = ""
    q = []
    if ps:
        q.append(f"{' '.join(ps[:2])} has:attachment {{filename:pdf filename:xml}}")
        q.append(f"{' '.join(ps[:2])} {NOTE_SPEECH}")
    if stores and near:
        q.append(f"{' '.join(stores)} {near} {NOTE_SPEECH}")
    if ps and near:
        q.append(f"{{{' '.join(ps)}}} {near} {NOTE_SPEECH}")
    if stores and ps:
        q.append(f"{' '.join(stores)} {{{' '.join(ps)}}} {NOTE_SPEECH}")
    if len(ps) > 2:
        q.append(f"{ps[0]} {{{' '.join(ps[1:])}}} {NOTE_SPEECH}")
    return [f"{x} {OUT_MARK}" for x in dict.fromkeys(q)]


def files(msg):
    """Os que servem num e-mail: [{id, nome, tipo: pdf|xml, tam, dado}] (id: pedido à parte ao Gmail; dado: já veio junto)."""
    out = []

    def goes_down(p, background=0):
        if not isinstance(p, dict) or background > 12:
            return
        name, body = str(p.get("filename") or ""), p.get("body") if isinstance(p.get("body"), dict) else {}
        end = name.lower().rsplit(".", 1)[-1] if "." in name else ""
        kind = {"application/pdf": "pdf", "application/xml": "xml", "text/xml": "xml"}.get(str(p.get("mimeType") or "").lower()) or (end if end in ("pdf", "xml") else "")
        size = body.get("size") if isinstance(body.get("size"), int) else 0
        if kind and name and (body.get("attachmentId") or body.get("data")) and size <= MAX_BYTES:
            out.append({"id": str(body.get("attachmentId") or ""), "nome": " ".join(re.sub(r"[\x00-\x1f\x7f/\\]+", " ", name).split())[:80], "tipo": kind, "tam": size, "dado": body.get("data") or ""})
        for f in p.get("parts") or []:
            goes_down(f, background + 1)
    goes_down((msg or {}).get("payload"))
    note = lambda a: (not NOTE_RE.search(a["nome"]), a["tipo"] != "xml")  # noqa: E731 - a nota antes do manual e do boleto
    return sorted(out, key=note)


def opens(datum):
    """Os bytes de um arquivo do Gmail (base64 de URL)."""
    s = str(datum or "")
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def serve(kind, datum):
    """O arquivo é mesmo o que diz ser: o PDF pelo começo; o XML, uma nota e sem declaração externa."""
    if kind == "pdf":
        return datum[:1024].lstrip()[:5] == b"%PDF-"
    early = datum[:4096].lstrip(b"\xef\xbb\xbf \r\n\t")
    return early[:1] == b"<" and b"<infNFe" in datum and b"<!DOCTYPE" not in datum.upper() and b"<!ENTITY" not in datum.upper()


def point_list(subject, text, attachments, ps, stores):
    """Quanto um e-mail parece ser o da nota deste item."""
    a, t = fold_keep_spaces(subject), fold_keep_spaces(text)
    has = [p for p in ps if p in a or p in t]
    n = 3 * len(has) + 2 * sum(p in a for p in ps) + 2 * any(p in a or p in t for p in stores)
    if attachments:
        n += 4 + 3 * any(x["tipo"] == "xml" or NOTE_RE.search(x["nome"]) for x in attachments)
    n += 3 * bool(NOTE_RE.search(subject)) + bool(REQUEST_RE.search(subject))
    return n if has or (stores and n >= 6) else 0
