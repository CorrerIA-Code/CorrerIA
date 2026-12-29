"""As lojas da internet e as assinaturas com frete grátis, da tabela que fica no GitHub (shared/tables/stores.json). Os três dicionários mudam no lugar quando a tabela muda:
quem os importou vê os de agora."""
import re

from shared.live_tables import is_page

MARKETPLACES, MKT_SITES, ASSINATURAS = {}, {}, {}  # {id da loja: o nome}, {id da loja: o site} e {id da assinatura: o nome}
IN_CODE = {"mercadolivre", "amazon", "shopee", "aliexpress", "magalu"}  # as que o código cita: a API de cada uma, o SerpApi e o nome da Magazine Luiza
IDENTIFIER, NICKNAME, BLANK = re.compile(r"[a-z0-9]{2,30}"), re.compile(r"[a-z0-9]+(?: [a-z0-9]+)*"), re.compile(r"\{q-?\}")
MAX_ROWS, MAX_NAME = 60, 40


def _is_named(row):
    return isinstance(row, dict) and isinstance(row.get("id"), str) and IDENTIFIER.fullmatch(row["id"]) is not None and isinstance(row.get("nome"), str) and 1 <= len(row["nome"].strip()) == len(row["nome"]) <= MAX_NAME


def check_table(data):
    """Confere a tabela inteira; levanta ValueError no primeiro erro."""
    stores, clubs = (data.get("lojas"), data.get("clubes")) if isinstance(data, dict) else (None, None)
    if not isinstance(stores, list) or not isinstance(clubs, list) or not 1 <= len(stores) <= MAX_ROWS or len(clubs) > MAX_ROWS or not all(map(_is_named, [*stores, *clubs])):
        raise ValueError("as lojas da internet: a forma")
    ids = [store["id"] for store in stores]
    if len(set(ids)) != len(ids) or len({club["id"] for club in clubs}) != len(clubs) or not set(ids) >= IN_CODE:
        raise ValueError("as lojas da internet: uma repetida ou que falta")
    for store in stores:
        nicknames, search = store.get("apelidos", []), store.get("busca")
        if not is_page(store.get("site")) or not isinstance(nicknames, list) or not all(isinstance(n, str) and len(n) <= MAX_NAME and NICKNAME.fullmatch(n) for n in nicknames) or type(store.get("no_meio", False)) is not bool:
            raise ValueError(f"as lojas da internet: {store['nome']}")
        if "busca" in store and (not isinstance(search, str) or len(BLANK.findall(search)) != 1 or not is_page(BLANK.sub("produto", search))):
            raise ValueError(f"as lojas da internet: a busca de {store['nome']}")
    if any(club.get("loja") not in ids for club in clubs):
        raise ValueError("as lojas da internet: a loja de uma assinatura")


def use_table(data):
    for current, new in ((MARKETPLACES, {s["id"]: s["nome"] for s in data["lojas"]}), (MKT_SITES, {s["id"]: s["site"] for s in data["lojas"]}), (ASSINATURAS, {c["id"]: c["nome"] for c in data["clubes"]})):
        current.update(new)
        for gone in current.keys() - new.keys():
            del current[gone]
