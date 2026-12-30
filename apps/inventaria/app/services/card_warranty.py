"""A garantia que o cartão dá a mais. Só contas, sem rede e sem IA. O GerencIA diz quais cartões têm o benefício e até quantos meses cada um
soma (o cartoes_garantia do integracao.json); o item guarda em qual foi comprado:

card: {id, nome, meses, em?, bilhete?, ate?}
em: o dia da compra; bilhete: o dia em que foi marcado como emitido; ate: até quando vai com a do cartão (gravado aqui, a cada mudança)

A regra comum: o cartão dobra a garantia do fabricante, até o limite dele, e só vale com o bilhete emitido antes do defeito. Ela muda com
o banco e o tipo de cartão: o app só avisa, quem confirma é o banco."""
import calendar
import re
from datetime import date, timedelta

MONTHS = 12       # sem o dia da compra, a garantia do fabricante conta como a comum, de 1 ano
MONTHS_MAX = 120
ID = re.compile(r"[A-Za-z0-9_-]{1,60}")


def _day(v):
    try:
        return date.fromisoformat(str(v or "")[:10])
    except ValueError:
        return None


def add_months(d, n: int):
    """O mesmo dia, n meses depois (31/01 mais 1 mês: 28/02)."""
    a, m = divmod(d.year * 12 + d.month - 1 + n, 12)
    return date(a, m + 1, min(d.day, calendar.monthrange(a, m + 1)[1]))


def card_list(item_list) -> list:
    """O cartoes_garantia do GerencIA, conferido: [{id, nome, meses}], com o nível no nome (Banco Azul · Ana · Black)."""
    out = {}
    for c in item_list if isinstance(item_list, list) else []:
        if not isinstance(c, dict) or not isinstance(c.get("id"), str) or not ID.fullmatch(c["id"]):
            continue
        name, months = " · ".join(x for x in (" ".join(str(c.get(k) or "").split()) for k in ("nome", "nivel")) if x)[:80], c.get("meses")
        if name and isinstance(months, int) and not isinstance(months, bool) and 1 <= months <= MONTHS_MAX:
            out[c["id"]] = {"id": c["id"], "nome": name, "meses": months}
    return list(out.values())


def clean(v, has=(), before=None, today=None) -> dict:
    """O card que o item guarda; vazio tira. v: o id do cartão ou {id, em, bilhete}; tem: os cartões do GerencIA; antes: o card de
    agora, que continua valendo quando o cartão saiu de lá. tem None (o Desfazer e um .json importado): o nome e os meses são os de v."""
    v = {"id": v} if isinstance(v, str) else v if isinstance(v, dict) else {}
    cid, before, today = str(v.get("id") or "").strip(), before if isinstance(before, dict) else {}, today or date.today()
    if not cid:
        return {}
    same = before if before.get("id") == cid else {}
    c = next(iter(card_list([{**v, "nivel": ""}])), None) if has is None else next((x for x in has if x["id"] == cid), None) or (same or None)
    if not c:
        raise ValueError("Este cartão não tem Garantia estendida no GerencIA, em Mais › Benefícios.")
    out = {"id": cid, "nome": c["nome"], "meses": c["meses"]}
    at = v["em"] if "em" in v else same.get("em")
    if at:
        d = _day(at)
        if not d or not date(2000, 1, 1) <= d <= today + timedelta(days=1):
            raise ValueError("Comprei no cartão: o dia da compra, até hoje, como 20/12/2026.")
        out["em"] = d.isoformat()
    b = v["bilhete"] if "bilhete" in v else same.get("bilhete")
    if b:
        out["bilhete"] = (_day(b) or today).isoformat() if b is not True else today.isoformat()
    return out


def until(warranty, c, bought="") -> str:
    """Até quando vai a garantia com a do cartão (AAAA-MM-DD): a do fabricante mais outro tanto, até o limite do cartão. comprado: o dia
    da compra que o app sabe por outro caminho (a nota, o Comprei pela internet). Vazio sem a garantia do fabricante."""
    g = _day(warranty)
    if not g or not c:
        return ""
    d = _day(c.get("em")) or _day(bought)
    original = round((g - d).days / 30.4375) if d else MONTHS
    n = min(c["meses"], original)
    return add_months(g, n).isoformat() if n > 0 else ""
