"""As milhas lidas pela IA, de um print ou uma foto da conta do programa (o saldo, o nível, as qualificáveis e as que vencem), de um texto
colado ou da página oficial (os benefícios do nível, o que o próximo pede, como trocar e a tabela de resgate).

Da página e do texto, cada coisa só vale se o trecho citado estiver escrito lá, com o número no trecho; do print e da foto não há texto
para conferir. A conta (o saldo de hoje, quanto falta para o próximo nível, o que dá para trocar) é a miles_of, do calc.py."""
import re

from services import subscription_tips
from services import benefit_reading
from services import calc

MAX_PERKS = 15
MAX_REDEMPTIONS = 15
MAX_HOW = 5
MAX_BATCHES = 6

PROMPT = """Você lê {fonte} sobre um programa de milhas ou pontos{de}. Responda só com um JSON assim:
{{"programa": "nome do programa", "saldo": 12300, "nivel": "nível de agora", "qualificaveis": 3200,
 "proximo": {{"nivel": "o nível acima", "pede": 25000, "unidade": "milhas", "trecho": "..."}},
 "vencem": [{{"qtd": 2000, "data": "AAAA-MM-DD"}}],
 "vantagens": [{{"nome": "Bagagem extra", "trecho": "..."}}],
 "resgates": [{{"nome": "Cidade A – Cidade B, econômica, só ida", "milhas": 12500, "trecho": "..."}}],
 "como": [{{"texto": "como trocar, numa frase curta", "trecho": "..."}}]}}
Regras:
- saldo, nivel, qualificaveis (as milhas ou os trechos que contam para subir de nível) e vencem (as milhas que vencem e quando): da tela ou do extrato da conta. Numa página de regras, deixe 0, "" e [].
- vantagens: os benefícios do nível {nivel} (até {max_v}).
- proximo: o nível logo acima de {nivel} e quanto ele pede ("unidade": "milhas" ou "trechos"); sem isso escrito{onde}, deixe {{}}.
- resgates: o que dá para trocar e por quantas milhas, como está na tabela (o trecho ou o produto, a classe, ida ou ida e volta), do mais barato para o mais caro (até {max_r}).
- como: como trocar as milhas, em frases curtas (até {max_c}).
- "trecho": copie exatamente o pedaço{onde} de onde tirou, com o número. Não invente nada que não esteja{onde}.{texto}"""


def prompt(program="", level="", url="", text="", attachment=False):
    if url:
        source, where = f"a página {url}", " na página"
    elif attachment:
        source, where = "a imagem ou o PDF anexado" + (" e o texto abaixo" if text else ""), " ali"
    else:
        source, where = "o texto abaixo", " no texto"
    body = f"\n\n{'Trechos da página' if url else 'Texto'}:\n<<<\n{text}\n>>>" if text else ""
    return PROMPT.format(fonte=source, de=f" ({program})" if program else "", nivel=f'"{level}"' if level else "de agora (ou o básico)",
                         onde=where, texto=body, max_v=MAX_PERKS, max_r=MAX_REDEMPTIONS, max_c=MAX_HOW)


# as partes da página que falam de milhas (para mandar pouco texto à IA)
_KEY = re.compile(r"milha|ponto|miles|points|n[ií]vel|categoria|status|elite|qualific|trecho|resgat|troc|emiss|"
                    r"passag|upgrade|bagagem|sala vip|lounge|prioridade|vencim|expira|validade|tier|award|redeem", re.I)


def excerpts(text, limit=14000):
    t = subscription_tips.price_excerpts(text, limit=limit, margin=300, default_value=_KEY)
    return t or str(text or "")[:limit]


def _row(v, n=80):
    return re.sub(r"\s+", " ", str(v or "")).strip()[:n]


def clear(parsed, text=None):
    """O que a IA devolveu, limpo. Com texto (a página ou o que foi colado), só fica o que está escrito lá, com o número
    no trecho (ou no texto, para o saldo e o que vence). Devolve (dados, recusados)."""
    p = parsed if isinstance(parsed, dict) else {}
    cmp = subscription_tips.to_compare(text) if text else None
    refused_items = 0

    def written_text(excerpt):
        if cmp is None:
            return True
        tc = subscription_tips.to_compare(excerpt)
        return len(tc) >= 3 and tc in cmp

    out = {}
    program = _row(p.get("programa"), 40)
    if program:
        out["programa"] = program
    for k in ("saldo", "qualificaveis"):
        v = round(calc.num_br(p.get(k)))
        if v > 0:
            if text and not benefit_reading.has_value(text, v):
                refused_items += 1
            else:
                out[k] = v
    level = _row(p.get("nivel"), 30)
    if level and (cmp is None or subscription_tips.to_compare(level) in cmp):
        out["nivel"] = level
    batches = []
    for v in (p.get("vencem") if isinstance(p.get("vencem"), list) else [])[:20]:
        if not isinstance(v, dict):
            continue
        q, d = round(calc.num_br(v.get("qtd"))), calc.parse_data(str(v.get("data") or "")[:10])
        if q <= 0 or not d:
            continue
        if text and not benefit_reading.has_value(text, q):
            refused_items += 1
            continue
        batches.append({"qtd": q, "data": d.isoformat()})
    if batches:
        out["vencem"] = sorted(batches, key=lambda x: x["data"])[:MAX_BATCHES]
    pr = p.get("proximo") if isinstance(p.get("proximo"), dict) else {}
    pn, asks, pt = _row(pr.get("nivel"), 30), round(calc.num_br(pr.get("pede"))), _row(pr.get("trecho"), 160)
    if pn and asks > 0:
        if written_text(pt) and (not pt or benefit_reading.has_value(pt, asks)):
            out["proximo"] = {"nivel": pn, "pede": asks, "unidade": "trechos" if pr.get("unidade") == "trechos" else "milhas"}
            if pt:
                out["proximo"]["trecho"] = pt
        else:
            refused_items += 1
    advantage, seen_items = [], set()
    for v in (p.get("vantagens") if isinstance(p.get("vantagens"), list) else [])[:40]:
        name = _row(v.get("nome") if isinstance(v, dict) else v, 60)
        excerpt = _row(v.get("trecho"), 160) if isinstance(v, dict) else ""
        if not name or subscription_tips.normal(name) in seen_items:
            continue
        if not written_text(excerpt):
            refused_items += 1
            continue
        seen_items.add(subscription_tips.normal(name))
        advantage.append(dict({"nome": name}, **({"trecho": excerpt} if excerpt else {})))
    if advantage:
        out["vantagens"] = advantage[:MAX_PERKS]
    res, seen_items = [], set()
    for r in (p.get("resgates") if isinstance(p.get("resgates"), list) else [])[:40]:
        if not isinstance(r, dict):
            continue
        name, thousand, excerpt = _row(r.get("nome"), 70), round(calc.num_br(r.get("milhas"))), _row(r.get("trecho"), 160)
        if not name or thousand <= 0 or (subscription_tips.normal(name), thousand) in seen_items:
            continue
        if not written_text(excerpt) or (excerpt and not benefit_reading.has_value(excerpt, thousand)):
            refused_items += 1
            continue
        seen_items.add((subscription_tips.normal(name), thousand))
        res.append(dict({"nome": name, "milhas": thousand}, **({"trecho": excerpt} if excerpt else {})))
    if res:
        out["resgates"] = sorted(res, key=lambda x: x["milhas"])[:MAX_REDEMPTIONS]
    how = []
    for c in (p.get("como") if isinstance(p.get("como"), list) else [])[:10]:
        t = _row(c.get("texto") if isinstance(c, dict) else c, 120)
        excerpt = _row(c.get("trecho"), 160) if isinstance(c, dict) else ""
        if not t:
            continue
        if not written_text(excerpt):
            refused_items += 1
            continue
        how.append(t)
    if how:
        out["como"] = how[:MAX_HOW]
    return out, refused_items


# ---------------------------------------------------------------- a IA simulada (testes e desenvolvimento)

SAMPLE_ATTACHMENT = ("Programa Voa Mais\nSaldo: 12.300 milhas\nNível: Prata\nMilhas qualificáveis: 3.200\n"
                 "2.000 milhas vencem em 30/06/2027")


def mocked(text):
    """O que a IA simulada acha, uma coisa por linha: o saldo, o nível, as qualificáveis, o que vence, o próximo nível
    ("Ouro: 25.000 milhas qualificáveis"), os resgates ("Cidade A – Cidade B: 12.500 milhas"), as vantagens e o como."""
    out = {"vantagens": [], "resgates": [], "como": [], "vencem": []}
    for ln in re.split(r"[\n;•]+", str(text or "")):
        ln = ln.strip()
        n = subscription_tips.normal(ln)
        num = re.search(r"(\d{1,3}(?:\.\d{3})+|\d+)", ln)
        v = calc.num_br(num.group(1).replace(".", "")) if num else 0
        if not n:
            continue
        if n.startswith("programa "):
            out["programa"] = ln.split(" ", 1)[1].strip()
        elif n.startswith("saldo") and v:
            out["saldo"] = v
        elif n.startswith("nivel"):
            out["nivel"] = ln.split(":", 1)[-1].strip()
        elif "qualificav" in n and ":" in ln and n.startswith("milhas qualificav") and v:
            out["qualificaveis"] = v
        elif "vencem" in n and v:
            d = re.search(r"(\d{2})/(\d{2})/(\d{4})", ln)
            if d:
                out["vencem"].append({"qtd": v, "data": f"{d.group(3)}-{d.group(2)}-{d.group(1)}"})
        elif "qualificav" in n and ":" in ln and v:
            out["proximo"] = {"nivel": ln.split(":", 1)[0].strip(), "pede": v, "unidade": "trechos" if "trecho" in n else "milhas", "trecho": ln[:120]}
        elif re.search(r"\bmilhas\b", n) and ":" in ln and v:
            out["resgates"].append({"nome": ln.split(":", 1)[0].strip(), "milhas": v, "trecho": ln[:120]})
        elif n.startswith(("resgate", "troque", "para trocar")):
            out["como"].append({"texto": ln, "trecho": ln[:120]})
        elif re.search(r"bagagem|prioridade|sala vip|upgrade|assento|embarque", n):
            out["vantagens"].append({"nome": ln[:60], "trecho": ln[:120]})
    return out
