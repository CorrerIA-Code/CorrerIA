"""Textos: sem acento, sem número de série, o valor em reais."""
from shared import sem_ids as sem_ids_mod
import re
import unicodedata

import settings


def slug(text: str) -> str:
    t = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    t = re.sub(r"[^a-zA-Z0-9]+", "-", t).strip("-").lower()
    return t[:40] or "comodo"


def room_code(wanted) -> str:
    """Código do cômodo: letras sem acento e números, de 1 a 4."""
    return re.sub(r"[^A-Z0-9]", "", unicodedata.normalize("NFKD", str(wanted or "")).encode("ascii", "ignore").decode().upper())[:4]


def cat_pedida(body) -> None:
    """A revisão: a categoria do pedido é um texto (o id); uma lista ou um objeto ali dava erro 500 (não vira chave)."""
    if isinstance(body, dict) and isinstance(body.get("cat"), (list, dict)):  # um número continua virando Outros
        raise settings.ApiError(400, "Escolha uma categoria que exista.")


def num_pos(v) -> int:
    """Um inteiro maior que zero (o lastSeq de um cômodo), ou 0: um texto ou um número estranho num arquivo importado não
    derruba a conta do próximo número."""
    return v if isinstance(v, int) and not isinstance(v, bool) and v > 0 else 0


def fold(t: str) -> str:
    return unicodedata.normalize("NFKD", str(t)).encode("ascii", "ignore").decode().lower().strip()


def parse_value(v) -> float | int:
    if v is None or v == "":
        return 0
    try:
        if isinstance(v, bool):
            raise ValueError
        if isinstance(v, (int, float)):
            x = float(v)
        else:
            s = str(v).strip().replace("R$", "").replace(" ", "").replace(" ", "")
            if "," in s:
                s = s.replace(".", "").replace(",", ".")
            elif re.fullmatch(r"\d{1,3}(\.\d{3})+", s):  # "1.200" é mil e duzentos, como na tela (não 1,2)
                s = s.replace(".", "")
            x = float(s)
    except OverflowError:
        raise settings.ApiError(400, "Valor fora do intervalo permitido.") from None
    except (TypeError, ValueError):
        raise settings.ApiError(400, "Valor inválido. Use só números, como 1200 ou 1.200,50.") from None
    if x != x or x < 0 or x > 1e9:
        raise settings.ApiError(400, "Valor fora do intervalo permitido.")
    x = round(x, 2)
    return int(x) if x.is_integer() else x


CAMPOS_SEM_IDS = {"name": "do nome", "details": "dos detalhes", "zone": "da zona", "flag": "da observação", "lentTo": "do Emprestado para"}


def sem_ids(v) -> str:
    """O texto sem IMEI, número de série nem telefone (busca.sem_ids)."""
    return sem_ids_mod.sem_ids(v)[0]


def lista_e(partes) -> str:
    """«o IMEI», «o IMEI e o telefone», «a, b e c», sem repetir."""
    p = list(dict.fromkeys(partes))
    return " e ".join(x for x in (", ".join(p[:-1]), p[-1] if p else "") if x)


def frase_tirei(saiu, campos=()) -> str:
    """«Tirei o IMEI do nome.»; nada saiu: ""."""
    return f"Tirei {' '.join(x for x in (lista_e(saiu), lista_e(campos)) if x)}." if saiu else ""


def tirar_ids(corpos, antes=None) -> str:
    """
    tira os três dos corpos de itens (no lugar), venham da nota fiscal, da IA, do CorrerIA ou de quem digitou, e devolve a
    frase para a tela. O que já estava gravado igual no item (antes) fica como está: só muda quando a pessoa mexe nele."""
    saiu, campos = [], []
    for c in corpos:
        for k, onde in CAMPOS_SEM_IDS.items():
            v = c.get(k)
            if not isinstance(v, str) or (antes and v.strip() == str(antes.get(k) or "").strip()):
                continue
            limpo, tipos = sem_ids_mod.sem_ids(v)
            if not tipos:
                continue
            if k == "name" and not limpo:
                raise settings.ApiError(400, f"O nome só tinha {lista_e(tipos)}. Escreva o que é o item.")
            if k == "lentTo" and not limpo:
                raise settings.ApiError(400, f"O Emprestado para só tinha {lista_e(tipos)}. Escreva o nome.")
            c[k] = limpo
            saiu += tipos
            campos.append(onde)
        venda = c.get("sale")  # a observação de uma venda (o contato de quem compra)
        if isinstance(venda, dict) and not venda.get("at") and str(venda.get("note") or "").strip() != str(((antes or {}).get("sale") or {}).get("note") or "").strip():
            limpo, tipos = sem_ids_mod.sem_ids(venda.get("note"))
            if tipos:
                c["sale"] = dict(venda, note=limpo)
                saiu += tipos
                campos.append("da observação")
    return frase_tirei(saiu, campos)


def inteiro_de(v, menor: int, maior: int) -> int | None:
    """O número inteiro v (7 ou 7.0), se está de menor a maior; None no resto (também em verdadeiro e falso)."""
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not (menor <= v <= maior) or v != int(v):
        return None
    return int(v)
