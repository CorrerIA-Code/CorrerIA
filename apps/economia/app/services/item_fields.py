"""O que um item da lista pode levar além do nome e da quantidade: quanto (1,5 kg), o recado, quando entra, o sem pressa, quem pôs. Da tela e das ferramentas da IA."""
import math
import re

from data import config
from helpers import dates, money, text_economia as text
from services import item_wait
from shared.text import fold_keep_spaces
from shared.text_sizes import NAME

NOTE = 200
_MUCH = re.compile(r"(\d+(?:[.,]\d+)?|mei[oa])\s*(kg|quilos?|kilos?|g|gr|gramas?|l|lts?|litros?|ml|m|metros?|duzias?|pacotes?|caixas?|latas?|garrafas?|macos?|pes|pe|cabecas?|bandejas?|potes?|sacos?)(?:\s+e\s+(mei[oa]))?")
_SHOWN = {"quilo": "kg", "quilos": "kg", "kilo": "kg", "kilos": "kg", "gr": "g", "grama": "g", "gramas": "g", "l": "L", "lt": "L", "lts": "L", "litro": "L", "litros": "L", "metro": "m", "metros": "m",
          "duzia": "dúzia", "duzias": "dúzias", "maco": "maço", "macos": "maços", "pe": "pé", "pes": "pés", "cabeca": "cabeça", "cabecas": "cabeças"}
MONTHS = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro")
FAIR = "feira"


def read_much(said):
    """{"txt": «1,5 kg», "q": 1.5, "u": "kg"}, do jeito que a pessoa escreveu: «meio quilo», «600g», «2 dúzias». None sem entender."""
    found = _MUCH.fullmatch(" ".join(fold_keep_spaces(said).split())) if said else None
    if not found:
        return None
    q = 0.5 if found[1].startswith("mei") else float(found[1].replace(",", "."))
    q += 0.5 if found[3] else 0
    if not 0 < q <= 999:
        return None
    unit = _SHOWN.get(found[2], found[2])
    return {"txt": f"{q:g}".replace(".", ",") + " " + unit, "q": q, "u": unit}


def price_times(item, base=None):
    """Quantas vezes o preço da loja o item leva. Com um quanto: no que é vendido por quilo, o peso (1,5); no que vem embalado, quantas embalagens dão para ele (1 pacote de 5 kg para os 2 kg)."""
    wanted = read_much(item.get("quanto")) if isinstance(item, dict) else None
    need = money.measurement(wanted["q"], wanted["u"]) if wanted else None
    size = money.measurement((base or {}).get("quantidade"), (base or {}).get("unidade")) if need else None
    if not size or size[1] != need[1]:
        return config.item_qty(item)
    times = need[0] / size[0]
    return round(times, 3) if size[1] == "kg" and size[0] == 1 else max(1, math.ceil(times - 0.001))


def when_txt(item, today=None):
    """«em dezembro, todo ano» ou «em 20/11/2026», quando o item só entra mais tarde."""
    when = str(item.get("a_partir") or "")
    return f"em {MONTHS[int(when) - 1]}, todo ano" if item_wait.MONTH.fullmatch(when) else f"em {dates.br_date(when)}" if dates.data_ok(when) else ""


def read_when(said):
    """O a_partir do que a pessoa disse: AAAA-MM-DD, o nome ou o número do mês. None sem entender."""
    said = str(said or "").strip()
    if dates.data_ok(said):
        return said
    if said.isdigit() and 1 <= int(said) <= 12:
        return f"{int(said):02d}"
    return next((f"{k:02d}" for k, m in enumerate(MONTHS, 1) if text.norm(m) == text.norm(said)), None)


def fields_beside(item, wait=""):
    """O que vai com o item no Exportar e nas ferramentas: {quanto, recado, espera}, só o que há."""
    if not isinstance(item, dict):
        return {}
    return {k: v for k, v in (("quanto", item.get("quanto")), ("recado", item.get("recado")), ("espera", wait), ("onde", FAIR if item.get("setor") == FAIR else "")) if v}


def tell_fields(i, raw):
    """As partes do item que a ferramenta da lista diz: o quanto, o recado e por que ele não é para comprar agora."""
    parts = [i["quanto"]] if i.get("quanto") else []
    if i.get("recado"):
        parts.append(f"recado: «{i['recado']}»")
    if i.get("onde") == FAIR:
        parts.append("compra na feira, sem preço")
    wait = i.get("espera")
    if wait:
        parts.append({item_wait.ASKED: f"pedido de {(raw.get('pedido') or {}).get('por') or 'alguém'}, espera um sim", item_wait.LATER: f"só entra {when_txt(raw)}",
                      item_wait.CALM: "sem pressa, fora do total", item_wait.HOME: "já comprado, está em casa"}[wait])
    return parts


def note_posted(item, who="", via=""):
    """Quem pôs, e por onde: «Posto pela Aurora na terça, pela Conversa»."""
    item["posto"] = {"em": dates.now(), **({"por": str(who)[:NAME]} if who else {}), **({"via": via} if via else {})}
    return item


def from_tool(a, error):
    """(os campos, o que dizer) do quanto, recado, a_partir, sem_pressa e acabou de uma ferramenta. error: a exceção do que não deu para entender."""
    fields, said = {}, []
    if a.get("quanto") is not None:
        wanted = read_much(a["quanto"])
        if a["quanto"] and not wanted:
            raise error("quanto: um número e a medida, como «1,5 kg», «600 g» ou «2 dúzias».")
        fields["quanto"] = wanted["txt"] if wanted else None
        said.append(wanted["txt"] if wanted else "sem o quanto")
    if a.get("recado") is not None:
        note = " ".join(str(a["recado"]).split())[:NOTE]
        fields["recado"] = note or None
        said.append(f"com o recado «{note}»" if note else "sem o recado")
    if a.get("a_partir") is not None:
        when = read_when(a["a_partir"])
        if a["a_partir"] and not when:
            raise error("a_partir: uma data (AAAA-MM-DD) ou um mês, como «dezembro».")
        fields["a_partir"] = when
        said.append(f"só entra na lista {when_txt({'a_partir': when})}" if when else "entra já na lista")
    if a.get("sem_pressa") is not None:
        fields["calma"] = True if a["sem_pressa"] is True else None
        said.append("sem pressa: fora do total e do Roteiro" if fields["calma"] else "é para comprar agora")
    return fields, said
