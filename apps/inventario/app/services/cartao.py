"""A garantia que o cartão dá a mais. Só contas, sem rede e sem IA. O GerencIA diz quais cartões têm o
benefício e até quantos meses cada um soma (o cartoes_garantia do integracao.json); o item guarda em qual foi comprado:

card: {id, nome, meses, em?, bilhete?, ate?} em: o dia da compra; bilhete: o dia em que foi marcado como emitido;
                                                   ate: até quando vai com a do cartão (gravado aqui, a cada mudança)

A regra comum: o cartão dobra a garantia do fabricante, até o limite dele, e só vale com o bilhete emitido antes do defeito. Ela muda com o banco e o
tipo de cartão: o app só avisa, quem confirma é o banco."""
import calendar
import re
from datetime import date, timedelta

MESES = 12       # sem o dia da compra, a garantia do fabricante conta como a comum, de 1 ano
MESES_MAX = 120
ID = re.compile(r"[A-Za-z0-9_-]{1,60}")


def _dia(v):
    try:
        return date.fromisoformat(str(v or "")[:10])
    except ValueError:
        return None


def mais_meses(d, n: int):
    """O mesmo dia, n meses depois (31/01 mais 1 mês: 28/02)."""
    a, m = divmod(d.year * 12 + d.month - 1 + n, 12)
    return date(a, m + 1, min(d.day, calendar.monthrange(a, m + 1)[1]))


def cartoes(lista) -> list:
    """O cartoes_garantia do GerencIA, conferido: [{id, nome, meses}], com o nível no nome (Banco Azul · Ana · Black)."""
    out = {}
    for c in lista if isinstance(lista, list) else []:
        if not isinstance(c, dict) or not isinstance(c.get("id"), str) or not ID.fullmatch(c["id"]):
            continue
        nome, meses = " · ".join(x for x in (" ".join(str(c.get(k) or "").split()) for k in ("nome", "nivel")) if x)[:80], c.get("meses")
        if nome and isinstance(meses, int) and not isinstance(meses, bool) and 1 <= meses <= MESES_MAX:
            out[c["id"]] = {"id": c["id"], "nome": nome, "meses": meses}
    return list(out.values())


def limpa(v, tem=(), antes=None, hoje=None) -> dict:
    """O card que o item guarda; vazio tira. v: o id do cartão ou {id, em, bilhete}; tem: os cartões do GerencIA; antes: o card de
    agora, que continua valendo quando o cartão saiu de lá. tem None (o Desfazer e um .json importado): o nome e os meses são os de v."""
    v = {"id": v} if isinstance(v, str) else v if isinstance(v, dict) else {}
    cid, antes, hoje = str(v.get("id") or "").strip(), antes if isinstance(antes, dict) else {}, hoje or date.today()
    if not cid:
        return {}
    mesmo = antes if antes.get("id") == cid else {}
    c = next(iter(cartoes([{**v, "nivel": ""}])), None) if tem is None else next((x for x in tem if x["id"] == cid), None) or (mesmo or None)
    if not c:
        raise ValueError("Este cartão não tem Garantia estendida no GerencIA, em Mais › Benefícios.")
    out = {"id": cid, "nome": c["nome"], "meses": c["meses"]}
    em = v["em"] if "em" in v else mesmo.get("em")
    if em:
        d = _dia(em)
        if not d or not date(2000, 1, 1) <= d <= hoje + timedelta(days=1):
            raise ValueError("Comprei no cartão: o dia da compra, até hoje, como 20/12/2026.")
        out["em"] = d.isoformat()
    b = v["bilhete"] if "bilhete" in v else mesmo.get("bilhete")
    if b:
        out["bilhete"] = (_dia(b) or hoje).isoformat() if b is not True else hoje.isoformat()
    return out


def ate(garantia, c, comprado="") -> str:
    """Até quando vai a garantia com a do cartão (AAAA-MM-DD): a do fabricante mais outro tanto, até o limite do cartão. comprado: o dia
    da compra que o app sabe por outro caminho (a nota, o Comprei pela internet). Vazio sem a garantia do fabricante."""
    g = _dia(garantia)
    if not g or not c:
        return ""
    d = _dia(c.get("em")) or _dia(comprado)
    original = round((g - d).days / 30.4375) if d else MESES
    n = min(c["meses"], original)
    return mais_meses(g, n).isoformat() if n > 0 else ""
