"""As lojas da internet e as assinaturas com frete grátis, da tabela que fica no GitHub (shared/tables/stores.json). Os dicionários mudam no lugar quando a tabela muda:
quem os importou vê os de agora."""
import json
import os
import re

from shared.live_tables import is_page
from stores import names

MARKETPLACES, MKT_SITES, SUBSCRIPTIONS = {}, {}, {}  # {id da loja: o nome}, {id da loja: o site} e {id da assinatura: o nome}
CHAIN_KINDS = {}  # {a rede de rua: o tipo de loja, como "farmacias"}
CHAINS = {}  # {a rede de rua, como o names.chave_loja a escreve: (o site, o nome vem com o da filial)}
KINDS = ("farmacias", "mercados", "petshops")
IN_CODE = {"mercadolivre", "amazon", "shopee", "aliexpress", "magalu"}  # as que o código cita: a API de cada uma, o SerpApi e o nome da Magazine Luiza
IDENTIFIER, NICKNAME, BLANK = re.compile(r"[a-z0-9]{2,30}"), re.compile(r"[a-z0-9]+(?: [a-z0-9]+)*"), re.compile(r"\{q-?\}")
MAX_ROWS, MAX_CHAINS, MAX_NAME = 60, 500, 40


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
    _check_chains(data.get("redes", []))  # a tabela de antes não tem
    if any(club.get("loja") not in ids for club in clubs):
        raise ValueError("as lojas da internet: a loja de uma assinatura")


def _check_chains(rows):
    if not isinstance(rows, list) or len(rows) > MAX_CHAINS:
        raise ValueError("as redes: a forma")
    seen = set()
    for row in rows:
        name, nicknames = (row.get("nome"), row.get("apelidos", [])) if isinstance(row, dict) else (None, None)
        if not isinstance(name, str) or not 1 <= len(name.strip()) == len(name) <= MAX_NAME or not is_page(row.get("site")) or type(row.get("com_filial", False)) is not bool or row.get("tipo", KINDS[0]) not in KINDS \
                or not isinstance(nicknames, list) or not all(isinstance(n, str) and len(n) <= MAX_NAME and NICKNAME.fullmatch(n) for n in nicknames):
            raise ValueError(f"as redes: {str(name)[:MAX_NAME]}")
        keys = {names.store_key(name), *nicknames}
        if keys & seen:
            raise ValueError(f"as redes: {name} repetida")
        seen |= keys


def _bundled_chains():
    with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tables", "stores.json"), encoding="utf-8") as f:
        return json.load(f)["data"]["redes"]


def _chains(rows):
    return {key: (row["site"], row.get("com_filial") is True) for row in rows for key in (names.store_key(row["nome"]), *row.get("apelidos", []))}


def _kinds(rows):
    return {key: row["tipo"] for row in rows if row.get("tipo") for key in (names.store_key(row["nome"]), *row.get("apelidos", []))}


def chain_kind(name):
    """O tipo de uma rede conhecida («Raia Centro» → "farmacias"), ou None."""
    key = names.store_key(name)
    return next((kind for chain, kind in CHAIN_KINDS.items() if f"{key} ".startswith(f"{chain} ")), None)


def use_table(data):
    for current, new in ((MARKETPLACES, {s["id"]: s["nome"] for s in data["lojas"]}), (MKT_SITES, {s["id"]: s["site"] for s in data["lojas"]}), (SUBSCRIPTIONS, {c["id"]: c["nome"] for c in data["clubes"]}),
                         (CHAINS, _chains(data["redes"] if "redes" in data else _bundled_chains())), (CHAIN_KINDS, {**_kinds(_bundled_chains()), **_kinds(data.get("redes", []))})):
        current.update(new)
        for gone in current.keys() - new.keys():
            del current[gone]
