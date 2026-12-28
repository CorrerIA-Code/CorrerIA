"""A nota que falta num item, procurada no Gmail pelo CorrerIA (as rotas /api/central/nota/* dele) quando a pessoa toca em
Procurar no e-mail. Aqui, sem rede: o que se manda procurar, a lista que a tela mostra e o que o XML da nota diz do item. Só biblioteca
padrão."""
import base64
import hashlib
import re
import unicodedata

from shared import nfce

MAX_EMAILS = 12
E_NOTA = re.compile(r"\b(nota[a-z]*|nf[ce]{0,2}\d*|danfe\d*|cupo[mn]s?|recibos?|faturas?|comprovantes?|invoice)\b")  # igual ao do app.js


def _liso(t):
    s = "".join(c for c in unicodedata.normalize("NFD", str(t or "").lower()) if not unicodedata.combining(c))
    return " ".join(re.findall(r"[a-z0-9]+", s))


def _linha(v, n):
    return " ".join(re.sub(r"[\x00-\x1f\x7f]+", " ", str(v or "")).split())[:n]


def login(quem):
    """O login como o chrome.json do CorrerIA escreve (a pasta share é de todos os add-ons)."""
    return hashlib.sha256(str(quem).encode()).hexdigest()[:16] if quem else ""


def termos(it):
    """O que se procura de início: o nome, com a marca se ela não está nele."""
    nome, marca = _linha(it.get("name"), 120), _linha(it.get("brand"), 40)
    return nome if not marca or _liso(marca) in _liso(nome) else f"{nome} {marca}"


def lista(r):
    """Os e-mails da resposta do CorrerIA, conferidos: [{id, de, assunto, dia, arquivos}]."""
    out = []
    for x in r.get("emails") if isinstance(r, dict) and isinstance(r.get("emails"), list) else []:
        if isinstance(x, dict) and re.fullmatch(r"[\w-]{1,80}", str(x.get("id") or "")):
            arqs = x.get("arquivos") if isinstance(x.get("arquivos"), list) else []
            out.append({"id": str(x["id"]), "de": _linha(x.get("de"), 120), "assunto": _linha(x.get("assunto"), 140),
                        "dia": x["dia"] if re.fullmatch(r"\d{4}-\d\d-\d\d", str(x.get("dia") or "")) else "", "arquivos": [_linha(a, 80) for a in arqs[:3]]})
    return out[:MAX_EMAILS]


def arquivos(r, tipo):
    """[(nome, bytes)] dos arquivos desse tipo (pdf ou xml) na resposta."""
    out = []
    for a in r.get("arquivos") if isinstance(r.get("arquivos"), list) else []:
        if isinstance(a, dict) and a.get("tipo") == tipo and isinstance(a.get("b64"), str):
            try:
                out.append((_linha(a.get("nome"), 80), base64.b64decode(a["b64"], validate=True)))
            except ValueError:
                continue
    return out


def nome_do_pdf(nome, loja):
    """Com que nome o PDF fica nos Anexos: diz que é a nota (o filtro Sem nota olha o nome)."""
    nome = nome or "nota.pdf"
    if E_NOTA.search(_liso(nome)):
        return nome
    return f"Nota fiscal {loja}.pdf"[:80] if loja else f"Nota fiscal {nome}"[:80]


def do_xml(dado, it):
    """O que a nota em XML diz deste item: {comprado_em, loja, valor}. O valor é o da linha que parece com o item (a única, se só há uma);
    sem ela, fica de fora."""
    try:
        n = nfce.parse_xml(dado.decode("utf-8-sig", "replace"))
    except ValueError:
        return {}
    out = {}
    m = re.fullmatch(r"(\d\d)/(\d\d)/(\d{4})", n.get("data") or "")
    if m:
        out["comprado_em"] = f"{m[3]}-{m[2]}-{m[1]}"
    if n.get("emitente") and n["emitente"] != "Estabelecimento":
        out["loja"] = n["emitente"]
    dele = {p for p in _liso(f"{it.get('name') or ''} {it.get('brand') or ''} {it.get('model') or ''}").split() if len(p) > 2}
    linhas = [(len(dele & set(_liso(f"{x.get('nome') or ''} {x.get('nome_original') or ''}").split())), x) for x in n["itens"]]
    boa = max(linhas, key=lambda x: x[0])
    x = boa[1] if boa[0] or len(linhas) == 1 else None
    if x:
        valor = x.get("preco_unit") or (x.get("preco_total") or 0) / (x.get("qtd") or 1)
        if valor > 0:
            out["valor"] = round(valor, 2)
    return out
