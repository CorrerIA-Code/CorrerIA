"""A nota que falta num item do InventarIA, procurada no Gmail de quem pediu. Aqui, sem rede: as palavras do nome, as
procuras (da mais certa para a mais larga), o que serve de cada e-mail e a ordem dos achados. Quem lê o Gmail é o emails_gov.py, e só
quando a pessoa toca em Procurar no e-mail. Nenhuma IA lê a lista: ela mostra só quem mandou, o assunto, o dia e os arquivos."""
import base64
import re
import unicodedata
from datetime import date, timedelta

MAX_ACHADOS = 12  # na lista
MAX_LIDOS = 24  # e-mails abertos em cada procura
MAX_ARQUIVOS = 3
MAX_BYTES = 10 * 1024 * 1024  # os arquivos de um e-mail, juntos
FALA_DE_NOTA = '{"nota fiscal" danfe "nf-e" nfe "cupom fiscal" pedido compra recibo invoice}'
FORA = "-in:sent -in:chats -in:drafts -category:promotions"
# as palavras que não dizem qual é o produto
VAZIAS = set("a o e de da do das dos com sem para por em no na um uma the and for of novo nova kit cor preto preta branco branca cinza azul polegadas litros watts volts bivolt "
             "modelo linha tipo un und".split())
NOTA_RE = re.compile(r"nota\s*fiscal|danfe|\bnf-?e?\b|cupom\s*fiscal|recibo|invoice", re.I)
PEDIDO_RE = re.compile(r"pedido|compra|order", re.I)


def liso(t):
    return "".join(c for c in unicodedata.normalize("NFD", str(t or "").lower()) if not unicodedata.combining(c))


def palavras(nome, maximo=5):
    """As do nome que servem para procurar: as de letras primeiro (a marca, o que é), sem repetir; as medidas ficam de fora."""
    todas = [p for p in re.findall(r"[a-z0-9][a-z0-9-]*[a-z0-9]", liso(nome)) if p not in VAZIAS]
    letras = [p for p in todas if len(p) >= 3 and p.isalpha()]
    modelos = [p for p in todas if len(p) >= 4 and not p.isalpha() and not re.fullmatch(r"\d+(?:[a-z]{1,3})?", p)]  # KD-55X80 sim, 375l não
    return list(dict.fromkeys(letras[:maximo - 1] + modelos[:1] + letras[maximo - 1:]))[:maximo]


def consultas(nome, loja="", dia=""):
    """As procuras do Gmail, da mais certa para a mais larga."""
    ps, lojas = palavras(nome), palavras(loja, 2)
    try:
        d = date.fromisoformat(str(dia or ""))
        perto = f"after:{(d - timedelta(days=10)).strftime('%Y/%m/%d')} before:{(d + timedelta(days=45)).strftime('%Y/%m/%d')}"
    except ValueError:
        perto = ""
    q = []
    if ps:
        q.append(f"{' '.join(ps[:2])} has:attachment {{filename:pdf filename:xml}}")
        q.append(f"{' '.join(ps[:2])} {FALA_DE_NOTA}")
    if lojas and perto:
        q.append(f"{' '.join(lojas)} {perto} {FALA_DE_NOTA}")
    if ps and perto:
        q.append(f"{{{' '.join(ps)}}} {perto} {FALA_DE_NOTA}")
    if lojas and ps:
        q.append(f"{' '.join(lojas)} {{{' '.join(ps)}}} {FALA_DE_NOTA}")
    if len(ps) > 2:
        q.append(f"{ps[0]} {{{' '.join(ps[1:])}}} {FALA_DE_NOTA}")
    return [f"{x} {FORA}" for x in dict.fromkeys(q)]


def arquivos(msg):
    """Os que servem num e-mail: [{id, nome, tipo: pdf|xml, tam, dado}] (id: pedido à parte ao Gmail; dado: já veio junto)."""
    out = []

    def desce(p, fundo=0):
        if not isinstance(p, dict) or fundo > 12:
            return
        nome, corpo = str(p.get("filename") or ""), p.get("body") if isinstance(p.get("body"), dict) else {}
        fim = nome.lower().rsplit(".", 1)[-1] if "." in nome else ""
        tipo = {"application/pdf": "pdf", "application/xml": "xml", "text/xml": "xml"}.get(str(p.get("mimeType") or "").lower()) or (fim if fim in ("pdf", "xml") else "")
        tam = corpo.get("size") if isinstance(corpo.get("size"), int) else 0
        if tipo and nome and (corpo.get("attachmentId") or corpo.get("data")) and tam <= MAX_BYTES:
            out.append({"id": str(corpo.get("attachmentId") or ""), "nome": " ".join(re.sub(r"[\x00-\x1f\x7f/\\]+", " ", nome).split())[:80], "tipo": tipo, "tam": tam, "dado": corpo.get("data") or ""})
        for f in p.get("parts") or []:
            desce(f, fundo + 1)
    desce((msg or {}).get("payload"))
    nota = lambda a: (not NOTA_RE.search(a["nome"]), a["tipo"] != "xml")  # noqa: E731 - a nota antes do manual e do boleto
    return sorted(out, key=nota)


def abre(dado):
    """Os bytes de um arquivo do Gmail (base64 de URL)."""
    s = str(dado or "")
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def serve(tipo, dado):
    """O arquivo é mesmo o que diz ser: o PDF pelo começo; o XML, uma nota e sem declaração externa."""
    if tipo == "pdf":
        return dado[:1024].lstrip()[:5] == b"%PDF-"
    cedo = dado[:4096].lstrip(b"\xef\xbb\xbf \r\n\t")
    return cedo[:1] == b"<" and b"<infNFe" in dado and b"<!DOCTYPE" not in dado.upper() and b"<!ENTITY" not in dado.upper()


def pontos(assunto, texto, anexos, ps, lojas):
    """Quanto um e-mail parece ser o da nota deste item."""
    a, t = liso(assunto), liso(texto)
    tem = [p for p in ps if p in a or p in t]
    n = 3 * len(tem) + 2 * sum(p in a for p in ps) + 2 * any(p in a or p in t for p in lojas)
    if anexos:
        n += 4 + 3 * any(x["tipo"] == "xml" or NOTA_RE.search(x["nome"]) for x in anexos)
    n += 3 * bool(NOTA_RE.search(assunto)) + bool(PEDIDO_RE.search(assunto))
    return n if tem or (lojas and n >= 6) else 0
